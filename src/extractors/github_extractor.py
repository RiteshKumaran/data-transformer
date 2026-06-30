import logging
import os
from collections import Counter
from typing import Optional

import requests

from src.extractors.base import BaseExtractor
from src.models import (
    RawField, RawRecord,
    SOURCE_GITHUB, METHOD_API, METHOD_INFERRED,
)

logger = logging.getLogger(__name__)

_GITHUB_API = "https://api.github.com"
_GITHUB_CONFIDENCE = 0.80
_SKILL_INFERRED_CONFIDENCE = 0.75

_MIN_REPOS_FOR_SKILL = 1


def _rf(value, method=METHOD_API, confidence=_GITHUB_CONFIDENCE) -> RawField:
    return RawField(value=value, source=SOURCE_GITHUB, method=method, confidence=confidence)


class GitHubExtractor(BaseExtractor):

    SOURCE_NAME = SOURCE_GITHUB

    def __init__(self, token: Optional[str] = None):
        self._token = token or os.environ.get("GITHUB_TOKEN")
        self._session = self._build_session()

    def extract(self, source: str) -> RawRecord:
       
        username = self._parse_username(source)
        if not username:
            logger.warning("[github] Could not parse username from: %r", source)
            return RawRecord(source_name=SOURCE_GITHUB)

        profile = self._fetch_profile(username)
        if not profile:
            return RawRecord(source_name=SOURCE_GITHUB)

        repos = self._fetch_repos(username)
        return self._build_record(profile, repos)


    def _build_session(self) -> requests.Session:
        session = requests.Session()
        session.headers.update({
            "Accept": "application/vnd.github+json",
            "User-Agent": "candidate-data-transformer/1.0",
        })
        if self._token:
            session.headers["Authorization"] = f"Bearer {self._token}"
            logger.debug("[github] Using authenticated GitHub session.")
        else:
            logger.debug("[github] Using unauthenticated GitHub session (60 req/hr limit).")
        return session

    def _parse_username(self, source: str) -> str:
        source = source.strip().rstrip("/")
        if "/" in source:
            return source.split("/")[-1]
        return source

    def _fetch_profile(self, username: str) -> Optional[dict]:
        url = f"{_GITHUB_API}/users/{username}"
        try:
            resp = self._session.get(url, timeout=10)
            if resp.status_code == 401 and self._token:
                logger.warning("[github] Token auth failed for %s; retrying unauthenticated.", username)
                unauth_resp = requests.get(
                    url, timeout=10,
                    headers={"Accept": "application/vnd.github+json", "User-Agent": "candidate-data-transformer/1.0"}
                )
                resp = unauth_resp
            if resp.status_code == 401:
                logger.warning("[github] Unauthorized for %s. Set GITHUB_TOKEN env var for authenticated access.", username)
                return None
            if resp.status_code == 404:
                logger.warning("[github] User not found: %s", username)
                return None
            if resp.status_code == 403:
                logger.warning("[github] Rate limit hit or access forbidden for %s.", username)
                return None
            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.RequestException as exc:
            logger.error("[github] Network error fetching profile for %s: %s", username, exc)
            return None

    def _fetch_repos(self, username: str) -> list[dict]:
        url = f"{_GITHUB_API}/users/{username}/repos"
        params = {"per_page": 100, "sort": "updated"}
        try:
            resp = self._session.get(url, params=params, timeout=10)
            if resp.status_code == 401 and self._token:
                logger.warning("[github] Token auth failed for repos %s; retrying unauthenticated.", username)
                resp = requests.get(
                    url, params=params, timeout=10,
                    headers={"Accept": "application/vnd.github+json", "User-Agent": "candidate-data-transformer/1.0"}
                )
            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.RequestException as exc:
            logger.warning("[github] Could not fetch repos for %s: %s", username, exc)
            return []

    def _build_record(self, profile: dict, repos: list[dict]) -> RawRecord:
        record = RawRecord(source_name=SOURCE_GITHUB)

       
        name = (profile.get("name") or "").strip()
        if name:
            record.full_name = _rf(name)

       
        bio = (profile.get("bio") or "").strip()
        if bio:
            record.headline = _rf(bio)
            record.bio = _rf(bio)

       
        location = (profile.get("location") or "").strip()
        if location:
            record.location_raw = _rf(location)

       
        html_url = (profile.get("html_url") or "").strip()
        if html_url:
            record.github_url = _rf(html_url)

       
        blog = (profile.get("blog") or "").strip()
        if blog:
            
            if blog and not blog.startswith("http"):
                blog = "https://" + blog
            record.portfolio_url = _rf(blog)

       
        email = (profile.get("email") or "").strip()
        if email:
            record.emails.append(_rf(email))

        lang_counts = self._aggregate_languages(repos)
        total_repos = sum(lang_counts.values()) or 1

        for lang, count in lang_counts.most_common():
           
            freq_ratio = count / total_repos
            conf = round(min(_SKILL_INFERRED_CONFIDENCE + freq_ratio * 0.10, 0.90), 4)
            record.skills_raw.append(
                RawField(
                    value=lang,
                    source=SOURCE_GITHUB,
                    method=METHOD_INFERRED,
                    confidence=conf,
                )
            )

        logger.info(
            "[github] Extracted profile for %s | skills: %s",
            profile.get("login"),
            [s.value for s in record.skills_raw],
        )
        return record

    def _aggregate_languages(self, repos: list[dict]) -> Counter:
        counts: Counter = Counter()
        for repo in repos:
            if repo.get("fork"):
                continue  
            lang = repo.get("language")
            if lang:
                counts[lang] += 1
        return counts
