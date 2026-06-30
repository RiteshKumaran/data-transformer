import logging
from typing import Any

from src.models import RawRecord, SOURCE_CSV, SOURCE_GITHUB

logger = logging.getLogger(__name__)

_PRIORITY: dict[str, int] = {
    SOURCE_CSV: 1,
    SOURCE_GITHUB: 2,
}

_SCALAR_FIELDS: list[tuple[str, str]] = [
    ("full_name",        "Full name"),
    ("headline",         "Headline / bio"),
    ("location_raw",     "Location"),
    ("years_experience", "Years of experience"),
]


def detect_conflicts(records: list[RawRecord]) -> list[dict]:
   
    if len(records) < 2:
        return []

    conflicts: list[dict] = []

    for field_name, field_label in _SCALAR_FIELDS:
        source_values: dict[str, dict] = {}

        for rec in records:
            rf = getattr(rec, field_name, None)
            if rf is None or rf.value is None:
                continue
            val = str(rf.value).strip()
            if not val:
                continue
            source_values[rf.source] = {
                "value": rf.value,
                "str_value": val,
                "confidence": rf.confidence,
                "method": rf.method,
            }

       
        if len(source_values) < 2:
            continue

       
        unique_str_values = {v["str_value"] for v in source_values.values()}
        if len(unique_str_values) == 1:
          
            continue

      
        sorted_sources = sorted(source_values.keys(), key=lambda s: _PRIORITY.get(s, 99))
        winner_source = sorted_sources[0]
        loser_sources = sorted_sources[1:]

        winner_info = source_values[winner_source]
        loser_info = source_values[loser_sources[0]]  
      
        similarity = _fuzzy_similarity(winner_info["str_value"], loser_info["str_value"])

      
        conf_delta = round(winner_info["confidence"] - loser_info["confidence"], 4)

        priority_str = " > ".join(
            f"{s}({_PRIORITY.get(s, '?')})" for s in sorted_sources
        )

        entry: dict = {
            "field": field_name,
            "label": field_label,
            "values": {src: info["value"] for src, info in source_values.items()},
            "similarity": similarity,
            "resolution": f"{winner_source}_wins",
            "resolution_reason": f"Source priority: {priority_str}",
            "winner": winner_info["value"],
            "confidence_delta": conf_delta,
        }

       
        if conf_delta < 0:
            entry["warning"] = (
                f"Winner ({winner_source}) has lower confidence than "
                f"{loser_sources[0]} by {abs(conf_delta):.3f}; "
                f"consider manual review."
            )

        conflicts.append(entry)
        logger.info(
            "[conflict] Field '%s': %s=%r vs %s=%r → %s wins (similarity=%.2f)",
            field_name,
            sorted_sources[0], winner_info["str_value"],
            sorted_sources[1], source_values[sorted_sources[1]]["str_value"],
            winner_source,
            similarity,
        )

    return conflicts


def _fuzzy_similarity(a: str, b: str) -> float:
    
    if not a or not b:
        return 0.0
    if a.lower() == b.lower():
        return 1.0

    try:
        from thefuzz import fuzz 
       
        score = fuzz.token_sort_ratio(a.lower(), b.lower())
        return round(score / 100.0, 4)
    except ImportError:
        
        def bigrams(s: str) -> set:
            s = s.lower()
            return {s[i:i+2] for i in range(len(s) - 1)}
        bg_a, bg_b = bigrams(a), bigrams(b)
        if not bg_a and not bg_b:
            return 1.0
        union = bg_a | bg_b
        return round(len(bg_a & bg_b) / len(union), 4) if union else 0.0
