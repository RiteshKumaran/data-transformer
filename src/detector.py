import os
from typing import Tuple


def detect(source: str) -> Tuple[str, str]:
 
    source = source.strip()

  
    if source.lower().endswith(".csv") or (os.path.isfile(source) and _looks_like_csv(source)):
        return ("csv", source)

    
    if "github.com" in source.lower() or "api.github.com" in source.lower():
        username = source.rstrip("/").split("/")[-1]
        return ("github", username)

   
    if _looks_like_github_username(source):
        return ("github", source)

   
    if source.lower().endswith(".txt") and os.path.isfile(source):
        content = open(source).read().strip()
        if _looks_like_github_username(content):
            return ("github", content)

    raise ValueError(f"Cannot determine source type for: {source!r}")


def _looks_like_csv(path: str) -> bool:
    
    try:
        with open(path, "r", encoding="utf-8-sig") as fh:
            first_line = fh.readline()
        return "," in first_line
    except Exception:
        return False


def _looks_like_github_username(s: str) -> bool:
    import re
    return bool(re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?", s))
