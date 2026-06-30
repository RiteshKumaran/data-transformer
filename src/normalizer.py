import json
import logging
import os
import re
from typing import Optional

logger = logging.getLogger(__name__)

_ALIASES_PATH = os.path.join(
    os.path.dirname(__file__), "..", "data", "skill_aliases.json"
)
_SKILL_ALIASES: dict[str, list[str]] = {}
_SKILL_LOWER_MAP: dict[str, str] = {} 

try:
    with open(_ALIASES_PATH, encoding="utf-8") as _f:
        _SKILL_ALIASES = json.load(_f)
    for _canonical, _aliases in _SKILL_ALIASES.items():
        _SKILL_LOWER_MAP[_canonical.lower()] = _canonical
        for _alias in _aliases:
            _SKILL_LOWER_MAP[_alias.lower()] = _canonical
except FileNotFoundError:
    logger.warning("skill_aliases.json not found at %s; skill canonicalization disabled.", _ALIASES_PATH)


def normalize_phone(raw: str, default_region: str = "IN") -> Optional[str]:
   
    try:
        import phonenumbers  
    except ImportError:
        logger.warning("phonenumbers library not installed; returning raw phone.")
        return raw.strip() if raw else None

    if not raw or not raw.strip():
        return None

    cleaned = raw.strip()
    try:
        parsed = phonenumbers.parse(cleaned, default_region)
        if phonenumbers.is_valid_number(parsed):
            return phonenumbers.format_number(
                parsed, phonenumbers.PhoneNumberFormat.E164
            )
        logger.debug("Phone number is syntactically valid but failed validity check: %r", raw)
        return None
    except Exception as exc: 
        logger.debug("Could not parse phone %r: %s", raw, exc)
        return None


def normalize_date(raw: str) -> Optional[str]:
 
    if not raw or not raw.strip():
        return None

    raw = raw.strip()

    if re.fullmatch(r"\d{4}-\d{2}", raw):
        return raw

    if re.fullmatch(r"\d{4}", raw):
        return f"{raw}-01" 

    try:
        from dateutil import parser as dparser
        from dateutil.parser import ParserError

        dt = dparser.parse(raw, default=dparser.parse("2000-01-01"))
        return dt.strftime("%Y-%m")
    except Exception as exc:  
        logger.debug("Could not parse date %r: %s", raw, exc)
        return None


def normalize_country(raw: str) -> Optional[str]:
   
    if not raw or not raw.strip():
        return None

    raw = raw.strip()

    try:
        import pycountry 

        if len(raw) == 2:
            c = pycountry.countries.get(alpha_2=raw.upper())
            if c:
                return c.alpha_2

        if len(raw) == 3:
            c = pycountry.countries.get(alpha_3=raw.upper())
            if c:
                return c.alpha_2

        c = pycountry.countries.get(name=raw)
        if c:
            return c.alpha_2

        results = pycountry.countries.search_fuzzy(raw)
        if results:
            return results[0].alpha_2

    except Exception as exc:
        logger.debug("Country lookup failed for %r: %s", raw, exc)

    return None


def parse_location(raw: str) -> dict:
    result = {"city": None, "region": None, "country": None}
    if not raw or not raw.strip():
        return result

    parts = [p.strip() for p in raw.split(",") if p.strip()]

    if len(parts) == 1:
        country_code = normalize_country(parts[0])
        if country_code:
            result["country"] = country_code
        else:
            result["city"] = parts[0]

    elif len(parts) == 2:
        result["city"] = parts[0]
        country_code = normalize_country(parts[1])
        if country_code:
            result["country"] = country_code
        else:
            result["region"] = parts[1]

    elif len(parts) >= 3:
        result["city"] = parts[0]
        result["region"] = parts[1]
        country_code = normalize_country(parts[-1])
        if country_code:
            result["country"] = country_code
        else:
            result["region"] = parts[-1]

    return result


def canonicalize_skill(raw: str) -> str:
   
    if not raw or not raw.strip():
        return raw

    normalized = raw.strip()

    lookup = normalized.lower()
    if lookup in _SKILL_LOWER_MAP:
        return _SKILL_LOWER_MAP[lookup]

    try:
        from thefuzz import process  
        choices = list(_SKILL_LOWER_MAP.keys())
        if choices:
            best, score = process.extractOne(lookup, choices)
            if score >= 80:
                return _SKILL_LOWER_MAP[best]
    except ImportError:
        pass

    return normalized.title()
