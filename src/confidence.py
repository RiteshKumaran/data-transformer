

import logging
from typing import Optional

logger = logging.getLogger(__name__)


def compute_overall(profile: dict) -> float:
   
    confidences: list[float] = []

   
    for skill in profile.get("skills", []):
        c = skill.get("confidence")
        if c is not None:
            confidences.append(float(c))

  
    scalar_fields = [
        ("full_name",        0.85, 0.80), 
        ("headline",         0.80, 0.80),
        ("years_experience", 0.85, 0.75),
    ]

    for field_name, csv_conf, gh_conf in scalar_fields:
        val = profile.get(field_name)
        if val is not None:
           
            source = _field_source(profile, field_name)
            conf = csv_conf if source == "csv" else (gh_conf if source == "github" else 0.75)
            confidences.append(conf)

    if profile.get("emails"):
        confidences.append(0.85)

    if profile.get("phones"):
        confidences.append(0.88)  

    loc = profile.get("location", {})
    if any(loc.values()):
        confidences.append(0.80)

    links = profile.get("links", {})
    if links.get("github"):
        confidences.append(0.80)
    if links.get("linkedin"):
        confidences.append(0.85)

    if not confidences:
        return 0.0

    overall = round(sum(confidences) / len(confidences), 4)
    logger.debug("overall_confidence = %.4f (from %d data points)", overall, len(confidences))
    return overall


def _field_source(profile: dict, field_name: str) -> Optional[str]:
    for prov in profile.get("provenance", []):
        if prov.get("field") == field_name:
            return prov.get("source")
    return None
