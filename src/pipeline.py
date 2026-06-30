import json
import logging
import os
from typing import Optional

from src import normalizer
from src.detector import detect
from src.extractors.csv_extractor import CSVExtractor
from src.extractors.github_extractor import GitHubExtractor
from src.models import RawRecord
from src import merger, confidence, projector, validator

logger = logging.getLogger(__name__)


def run(
    csv_path: Optional[str] = None,
    github_username: Optional[str] = None,
    candidate_name: Optional[str] = None,
    config_path: Optional[str] = None,
    output_path: Optional[str] = None,
    github_token: Optional[str] = None,
) -> dict:
    
    raw_records: list[RawRecord] = []

    if csv_path:
        logger.info("[pipeline] Extracting from CSV: %s", csv_path)
        extractor = CSVExtractor(candidate_name=candidate_name)
        record = extractor.safe_extract(csv_path)
        raw_records.append(record)
        logger.info("[pipeline] CSV extraction complete. fields populated: %s",
                    _record_summary(record))

    if github_username:
       
        if github_username.endswith(".txt") and os.path.isfile(github_username):
            with open(github_username) as f:
                github_username = f.read().strip()

        logger.info("[pipeline] Extracting from GitHub: %s", github_username)
        gh_extractor = GitHubExtractor(token=github_token)
        gh_record = gh_extractor.safe_extract(github_username)
        raw_records.append(gh_record)
        logger.info("[pipeline] GitHub extraction complete. fields populated: %s",
                    _record_summary(gh_record))

    if not raw_records:
        raise ValueError("No sources provided. Pass at least --csv or --github.")

    logger.info("[pipeline] Merging %d source(s)…", len(raw_records))
    canonical = merger.merge(raw_records)

    n_conflicts = len(canonical.get("conflicts", []))
    if n_conflicts:
        logger.warning(
            "[pipeline] ⚠ %d field conflict(s) detected - see 'conflicts' in output.",
            n_conflicts,
        )
    else:
        logger.info("[pipeline] No field conflicts detected ✓")

    canonical["overall_confidence"] = confidence.compute_overall(canonical)
    logger.info("[pipeline] overall_confidence = %.4f", canonical["overall_confidence"])

    cfg = _load_config(config_path)
    logger.info("[pipeline] Projecting output with config…")
    try:
        output = projector.project(canonical, cfg)
    except projector.MissingRequiredFieldError as exc:
        logger.error("[pipeline] Projection failed: %s", exc)
        raise

    if not config_path:   
        is_valid, errors = validator.validate(output)
        if not is_valid:
            for err in errors:
                logger.warning("[pipeline] Schema validation warning: %s", err)
        else:
            logger.info("[pipeline] Output validated against canonical schema ✓")

    if output_path:
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as fh:
            json.dump(output, fh, indent=2, ensure_ascii=False)
        logger.info("[pipeline] Output written to %s", output_path)
    else:
        print(json.dumps(output, indent=2, ensure_ascii=False))

    return output


def _load_config(config_path: Optional[str]) -> dict:
    default_path = os.path.join(
        os.path.dirname(__file__), "..", "configs", "default_config.json"
    )
    path = config_path or default_path

    if not os.path.isfile(path):
        logger.warning("Config file not found: %s; using empty config.", path)
        return {}

    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception as exc:  
        logger.error("Failed to load config %s: %s; using empty config.", path, exc)
        return {}


def _record_summary(record: RawRecord) -> dict:
    return {
        "full_name": record.full_name is not None,
        "emails": len(record.emails),
        "phones": len(record.phones),
        "skills": len(record.skills_raw),
        "headline": record.headline is not None,
        "location": record.location_raw is not None,
        "links": {
            "github": record.github_url is not None,
            "linkedin": record.linkedin_url is not None,
            "portfolio": record.portfolio_url is not None,
        },
    }
