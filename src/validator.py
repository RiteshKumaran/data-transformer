import json
import logging
import os
from typing import Tuple

logger = logging.getLogger(__name__)

_SCHEMA_PATH = os.path.join(
    os.path.dirname(__file__), "..", "schemas", "canonical_schema.json"
)
_SCHEMA: dict = {}

try:
    with open(_SCHEMA_PATH, encoding="utf-8") as _f:
        _SCHEMA = json.load(_f)
except FileNotFoundError:
    logger.warning("canonical_schema.json not found at %s; validation disabled.", _SCHEMA_PATH)


def validate(output: dict, schema: dict = None) -> Tuple[bool, list[str]]:
    schema = schema or _SCHEMA
    if not schema:
        logger.warning("No schema available; skipping validation.")
        return True, []

    try:
        import jsonschema  
        validator = jsonschema.Draft7Validator(schema)
        errors = sorted(validator.iter_errors(output), key=lambda e: list(e.path))
        if errors:
            msgs = [f"{'.'.join(str(p) for p in e.path) or '<root>'}: {e.message}" for e in errors]
            return False, msgs
        return True, []
    except ImportError:
        logger.warning("jsonschema not installed; skipping validation.")
        return True, []
    except Exception as exc: 
        logger.error("Validation error: %s", exc)
        return False, [str(exc)]
