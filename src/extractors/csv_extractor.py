import csv
import logging
import os
from typing import Optional

from src.extractors.base import BaseExtractor
from src.models import (
    RawField, RawRecord,
    SOURCE_CSV, METHOD_DIRECT, METHOD_SPLIT,
)

logger = logging.getLogger(__name__)

_CSV_CONFIDENCE = 0.85

def _rf(value, method=METHOD_DIRECT) -> RawField:
    return RawField(value=value, source=SOURCE_CSV, method=method, confidence=_CSV_CONFIDENCE)

class CSVExtractor(BaseExtractor):

    SOURCE_NAME = SOURCE_CSV

    def __init__(self, candidate_name: Optional[str] = None):
        self.candidate_name = candidate_name

    def extract(self, source: str) -> RawRecord:
       
        if not os.path.isfile(source):
            logger.warning("[csv] File not found: %s", source)
            return RawRecord(source_name=SOURCE_CSV)

        rows = self._read_csv(source)
        if not rows:
            logger.warning("[csv] CSV is empty or has no data rows: %s", source)
            return RawRecord(source_name=SOURCE_CSV)

        row = self._find_row(rows)
        if row is None:
            logger.warning("[csv] No matching candidate row found in CSV.")
            return RawRecord(source_name=SOURCE_CSV)

        return self._row_to_record(row)


    def _read_csv(self, path: str) -> list[dict]:
        rows = []
        try:
            with open(path, newline="", encoding="utf-8-sig") as fh:
                reader = csv.DictReader(fh)
                for row in reader:
                    rows.append({k.strip().lower(): (v or "").strip() for k, v in row.items()})
        except Exception as exc:  
            logger.error("[csv] Failed to read %s: %s", path, exc)
        return rows

    def _find_row(self, rows: list[dict]) -> Optional[dict]:
        if not self.candidate_name:
            return rows[0]

        target = self.candidate_name.lower()

       
        for row in rows:
            if row.get("name", "").lower() == target:
                return row

       
        for row in rows:
            name = row.get("name", "").lower()
            if target in name or name in target:
                return row

        
        try:
            from thefuzz import process  
            names = [r.get("name", "") for r in rows]
            best, score = process.extractOne(self.candidate_name, names)
            if score >= 70:
                for row in rows:
                    if row.get("name", "") == best:
                        return row
        except ImportError:
            pass

        
        logger.warning("[csv] No fuzzy name match; falling back to first row.")
        return rows[0]

    def _row_to_record(self, row: dict) -> RawRecord:
        record = RawRecord(source_name=SOURCE_CSV)

        name = row.get("name", "")
        if name:
            record.full_name = _rf(name)

        
        email = row.get("email", "")
        if email:
            record.emails.append(_rf(email))

       
        phone = row.get("phone", "")
        if phone:
            record.phones.append(_rf(phone))

      
        location = row.get("location", "")
        if location:
            record.location_raw = _rf(location)

       
        linkedin = row.get("linkedin_url", "")
        if linkedin:
            record.linkedin_url = _rf(linkedin)

      
        title = row.get("title", "")
        company = row.get("current_company", "")
        if title or company:
            parts = [p for p in [title, company] if p]
            headline_str = " at ".join(parts) if len(parts) == 2 else parts[0]
            record.headline = _rf(headline_str)

            
            if title and company:
                record.experience.append({
                    "company": company,
                    "title": title,
                    "start": None,
                    "end": None,
                    "summary": None,
                    "_source": SOURCE_CSV,
                    "_method": METHOD_DIRECT,
                    "_confidence": _CSV_CONFIDENCE,
                })

      
        yoe = row.get("years_experience", "")
        if yoe:
            try:
                record.years_experience = _rf(float(yoe))
            except ValueError:
                logger.debug("[csv] Could not parse years_experience: %r", yoe)

        skills_str = row.get("skills", "")
        if skills_str:
            for skill in skills_str.split(","):
                skill = skill.strip()
                if skill:
                    record.skills_raw.append(
                        RawField(
                            value=skill,
                            source=SOURCE_CSV,
                            method=METHOD_SPLIT,
                            confidence=_CSV_CONFIDENCE,
                        )
                    )

        return record
