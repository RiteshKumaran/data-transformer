import logging
import re
from typing import Any, Optional

from src import normalizer as _norm

logger = logging.getLogger(__name__)


class MissingRequiredFieldError(ValueError):
    """Raised when a required field is missing and on_missing='error'."""


def project(canonical: dict, config: dict) -> dict:
    
    on_missing = config.get("on_missing", "null")      
    include_confidence = config.get("include_confidence", True)
    include_provenance = config.get("include_provenance", True)

    fields_config = config.get("fields")

    if not fields_config:
        output = _copy_canonical(canonical, include_confidence, include_provenance)
        return output

    output: dict = {}

    for field_spec in fields_config:
        out_path = field_spec.get("path")
        if not out_path:
            continue

        from_path = field_spec.get("from", out_path)   
        required = field_spec.get("required", False)
        normalize_hint = field_spec.get("normalize")

        value = _resolve_path(canonical, from_path)

        if value is not None and normalize_hint:
            value = _apply_normalize(value, normalize_hint)

        if value is None:
            if required and on_missing == "error":
                raise MissingRequiredFieldError(
                    f"Required field '{out_path}' (from '{from_path}') is missing."
                )
            if on_missing == "omit":
                continue  
            output[out_path] = None
        else:
            output[out_path] = value

    if include_confidence:
        output["overall_confidence"] = canonical.get("overall_confidence")

    if include_provenance:
        output["provenance"] = canonical.get("provenance", [])

    return output

def _resolve_path(obj: Any, path: str) -> Any:

    if not path:
        return None

    if "[]." in path:
        left, _, right = path.partition("[].")
        array = _resolve_path(obj, left)
        if not isinstance(array, list):
            return None
        result = []
        for item in array:
            val = _resolve_path(item, right)
            if val is not None:
                result.append(val)
        return result if result else None

    parts = path.split(".")
    current = obj
    for part in parts:
        if current is None:
            return None
        m = re.fullmatch(r"(\w+)\[(\d+)\]", part)
        if m:
            key, idx = m.group(1), int(m.group(2))
            arr = current.get(key) if isinstance(current, dict) else None
            if isinstance(arr, list) and idx < len(arr):
                current = arr[idx]
            else:
                return None
        else:
            current = current.get(part) if isinstance(current, dict) else None

    return current


def _apply_normalize(value: Any, hint: str) -> Any:

    hint = hint.upper()

    if hint == "E164":
        if isinstance(value, str):
            return _norm.normalize_phone(value) or value
        return value

    if hint == "CANONICAL":
        if isinstance(value, str):
            return _norm.canonicalize_skill(value)
        if isinstance(value, list):
            return [_norm.canonicalize_skill(v) if isinstance(v, str) else v for v in value]
        return value

    return value


def _copy_canonical(canonical: dict, include_confidence: bool, include_provenance: bool) -> dict:
   
    import copy
    output = copy.deepcopy(canonical)
    if not include_confidence:
        output.pop("overall_confidence", None)
    if not include_provenance:
        output.pop("provenance", None)
    return output
