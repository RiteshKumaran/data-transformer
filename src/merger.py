import logging
import uuid
from typing import Optional

from src.models import RawRecord, SOURCE_CSV, SOURCE_GITHUB
from src import normalizer
from src import conflict_reporter

logger = logging.getLogger(__name__)

_PRIORITY: dict[str, int] = {
    SOURCE_CSV: 1,
    SOURCE_GITHUB: 2,
}


def merge(records: list[RawRecord]) -> dict:
  
    records = sorted(records, key=lambda r: _PRIORITY.get(r.source_name, 99))

    profile: dict = {
        "candidate_id": None,
        "full_name": None,
        "emails": [],
        "phones": [],
        "location": {"city": None, "region": None, "country": None},
        "links": {"linkedin": None, "github": None, "portfolio": None, "other": []},
        "headline": None,
        "years_experience": None,
        "skills": [],
        "experience": [],
        "education": [],  
        "provenance": [],
        "conflicts": [],
        "overall_confidence": 0.0,
    }

    profile["conflicts"] = conflict_reporter.detect_conflicts(records)

    field_confidences: list[float] = []

    profile["full_name"], prov = _pick_scalar(records, "full_name")
    if prov:
        field_confidences.append(prov["_confidence"])
        profile["provenance"].append({
            "field": "full_name", "source": prov["_source"], "method": prov["_method"]
        })

    seen_emails: set[str] = set()
    for rec in records:
        for rf in rec.emails:
            email = (rf.value or "").strip().lower()
            if email and email not in seen_emails:
                seen_emails.add(email)
                profile["emails"].append(email)
                field_confidences.append(rf.confidence)
                profile["provenance"].append({
                    "field": "emails", "source": rf.source, "method": rf.method
                })

    seen_phones: set[str] = set()
    for rec in records:
        for rf in rec.phones:
            raw_phone = (rf.value or "").strip()
            e164 = normalizer.normalize_phone(raw_phone)
            if e164 and e164 not in seen_phones:
                seen_phones.add(e164)
                conf = rf.confidence + (0.05 if e164 else 0.0)  
                profile["phones"].append(e164)
                field_confidences.append(conf)
                profile["provenance"].append({
                    "field": "phones", "source": rf.source, "method": rf.method
                })
            elif raw_phone and not e164:
                logger.debug("Phone %r failed E.164 normalization - omitted.", raw_phone)

    location_filled = False
    for rec in records:
        if rec.location_raw and not location_filled:
            parsed = normalizer.parse_location(rec.location_raw.value or "")
            for key in ("city", "region", "country"):
                if parsed.get(key) and not profile["location"][key]:
                    profile["location"][key] = parsed[key]
            if any(profile["location"].values()):
                location_filled = True
                conf = rec.location_raw.confidence
                field_confidences.append(conf)
                profile["provenance"].append({
                    "field": "location",
                    "source": rec.location_raw.source,
                    "method": rec.location_raw.method,
                })

    for rec in records:
        if rec.linkedin_url and not profile["links"]["linkedin"]:
            profile["links"]["linkedin"] = rec.linkedin_url.value
            field_confidences.append(rec.linkedin_url.confidence)
            profile["provenance"].append({
                "field": "links.linkedin",
                "source": rec.linkedin_url.source,
                "method": rec.linkedin_url.method,
            })
        if rec.github_url and not profile["links"]["github"]:
            profile["links"]["github"] = rec.github_url.value
            field_confidences.append(rec.github_url.confidence)
            profile["provenance"].append({
                "field": "links.github",
                "source": rec.github_url.source,
                "method": rec.github_url.method,
            })
        if rec.portfolio_url and not profile["links"]["portfolio"]:
            profile["links"]["portfolio"] = rec.portfolio_url.value
            field_confidences.append(rec.portfolio_url.confidence)
            profile["provenance"].append({
                "field": "links.portfolio",
                "source": rec.portfolio_url.source,
                "method": rec.portfolio_url.method,
            })

    profile["headline"], prov = _pick_scalar(records, "headline")
    if prov:
        field_confidences.append(prov["_confidence"])
        profile["provenance"].append({
            "field": "headline", "source": prov["_source"], "method": prov["_method"]
        })

    profile["years_experience"], prov = _pick_scalar(records, "years_experience")
    if prov:
        field_confidences.append(prov["_confidence"])
        profile["provenance"].append({
            "field": "years_experience", "source": prov["_source"], "method": prov["_method"]
        })

    skill_map: dict[str, dict] = {} 

    for rec in records:
        for rf in rec.skills_raw:
            canonical = normalizer.canonicalize_skill(rf.value or "")
            if not canonical:
                continue
            if canonical not in skill_map:
                skill_map[canonical] = {
                    "name": canonical,
                    "confidence": rf.confidence,
                    "sources": [rf.source],
                    "_conf_sum": rf.confidence,
                    "_count": 1,
                }
            else:
                entry = skill_map[canonical]
                entry["_conf_sum"] += rf.confidence
                entry["_count"] += 1
                entry["confidence"] = round(entry["_conf_sum"] / entry["_count"], 4)
                if rf.source not in entry["sources"]:
                    entry["sources"].append(rf.source)

    for skill_entry in skill_map.values():
       
        profile["skills"].append({
            "name": skill_entry["name"],
            "confidence": round(skill_entry["confidence"], 4),
            "sources": skill_entry["sources"],
        })
        field_confidences.append(skill_entry["confidence"])

    
    profile["skills"].sort(key=lambda s: s["confidence"], reverse=True)

    if skill_map:
        profile["provenance"].append({
            "field": "skills",
            "source": "multi",
            "method": "union+canonicalize",
        })

    seen_exp: set[str] = set()
    for rec in records:
        for exp in rec.experience:
            key = f"{(exp.get('company') or '').lower()}|{(exp.get('title') or '').lower()}"
            if key not in seen_exp:
                seen_exp.add(key)
                exp_clean = {
                    "company": exp.get("company"),
                    "title": exp.get("title"),
                    "start": normalizer.normalize_date(exp.get("start") or ""),
                    "end": normalizer.normalize_date(exp.get("end") or ""),
                    "summary": exp.get("summary"),
                }
                profile["experience"].append(exp_clean)
                profile["provenance"].append({
                    "field": "experience",
                    "source": exp.get("_source", "unknown"),
                    "method": exp.get("_method", "direct"),
                })

    seen_edu: set[str] = set()
    for rec in records:
        for edu in rec.education:
            key = f"{(edu.get('institution') or '').lower()}|{(edu.get('degree') or '').lower()}"
            if key not in seen_edu:
                seen_edu.add(key)
                profile["education"].append({
                    "institution": edu.get("institution"),
                    "degree": edu.get("degree"),
                    "field": edu.get("field"),
                    "end_year": edu.get("end_year"),
                })
                profile["provenance"].append({
                    "field": "education",
                    "source": edu.get("_source", "unknown"),
                    "method": edu.get("_method", "direct"),
                })

    profile["candidate_id"] = _generate_candidate_id(records, profile)

    if field_confidences:
        profile["overall_confidence"] = round(
            sum(field_confidences) / len(field_confidences), 4
        )

    return profile

def _pick_scalar(records: list[RawRecord], field_name: str):
    for rec in records:
        rf = getattr(rec, field_name, None)
        if rf is not None and rf.value is not None:
            val = rf.value
            if isinstance(val, str):
                val = val.strip()
                if not val:
                    continue
            return val, {
                "_source": rf.source,
                "_method": rf.method,
                "_confidence": rf.confidence,
            }
    return None, None


def _generate_candidate_id(records: list[RawRecord], profile: dict) -> str:
    _DNS = uuid.NAMESPACE_DNS

    for rec in records:
        if rec.source_name == SOURCE_GITHUB and rec.github_url:
            github_url = rec.github_url.value or ""
            login = github_url.rstrip("/").split("/")[-1]
            if login:
                logger.debug("candidate_id: UUID5 from github login %r", login)
                return str(uuid.uuid5(_DNS, f"github:{login.lower()}"))

    emails = profile.get("emails", [])
    if emails:
        logger.debug("candidate_id: UUID5 from email %r", emails[0])
        return str(uuid.uuid5(_DNS, f"email:{emails[0].lower()}"))
    name = profile.get("full_name") or ""
    if name:
        logger.debug("candidate_id: UUID5 from name %r", name)
        return str(uuid.uuid5(_DNS, f"name:{name.lower()}"))

    logger.warning("candidate_id: no stable identifier found; using UUID4.")
    return str(uuid.uuid4())
