
import pytest
from src.merger import merge
from src.models import RawField, RawRecord, SOURCE_CSV, SOURCE_GITHUB


def _csv_field(value, method="direct", confidence=0.85):
    return RawField(value=value, source=SOURCE_CSV, method=method, confidence=confidence)


def _gh_field(value, method="api", confidence=0.80):
    return RawField(value=value, source=SOURCE_GITHUB, method=method, confidence=confidence)


class TestMergerScalars:
    def test_csv_name_wins_over_github(self):
     
        csv_rec = RawRecord(source_name=SOURCE_CSV, full_name=_csv_field("Ritesh K"))
        gh_rec = RawRecord(source_name=SOURCE_GITHUB, full_name=_gh_field("Ritesh Kumaran"))
        profile = merge([csv_rec, gh_rec])
        assert profile["full_name"] == "Ritesh K"

    def test_github_fills_missing_name(self):
       
        csv_rec = RawRecord(source_name=SOURCE_CSV)
        gh_rec = RawRecord(source_name=SOURCE_GITHUB, full_name=_gh_field("Ritesh Kumaran"))
        profile = merge([csv_rec, gh_rec])
        assert profile["full_name"] == "Ritesh Kumaran"

    def test_null_if_no_name(self):
       
        csv_rec = RawRecord(source_name=SOURCE_CSV)
        profile = merge([csv_rec])
        assert profile["full_name"] is None

    def test_headline_csv_priority(self):
        csv_rec = RawRecord(source_name=SOURCE_CSV, headline=_csv_field("Engineer at Acme"))
        gh_rec = RawRecord(source_name=SOURCE_GITHUB, headline=_gh_field("GitHub bio here"))
        profile = merge([csv_rec, gh_rec])
        assert profile["headline"] == "Engineer at Acme"


class TestMergerArrays:
    def test_email_union(self):
      
        csv_rec = RawRecord(source_name=SOURCE_CSV)
        csv_rec.emails.append(_csv_field("ritesh@example.com"))
        gh_rec = RawRecord(source_name=SOURCE_GITHUB)
        gh_rec.emails.append(_gh_field("ritesh@github.com"))
        profile = merge([csv_rec, gh_rec])
        assert len(profile["emails"]) == 2
        assert "ritesh@example.com" in profile["emails"]
        assert "ritesh@github.com" in profile["emails"]

    def test_email_deduplication(self):
       
        csv_rec = RawRecord(source_name=SOURCE_CSV)
        csv_rec.emails.append(_csv_field("Ritesh@Example.com"))
        gh_rec = RawRecord(source_name=SOURCE_GITHUB)
        gh_rec.emails.append(_gh_field("ritesh@example.com"))
        profile = merge([csv_rec, gh_rec])
        assert len(profile["emails"]) == 1

    def test_phone_e164_normalization(self):
      
        csv_rec = RawRecord(source_name=SOURCE_CSV)
        csv_rec.phones.append(_csv_field("+91 98765 43210"))
        profile = merge([csv_rec])
        assert profile["phones"] == ["+919876543210"]

    def test_phone_deduplication_after_normalization(self):
       
        csv_rec = RawRecord(source_name=SOURCE_CSV)
        csv_rec.phones.append(_csv_field("+91 98765 43210"))
        gh_rec = RawRecord(source_name=SOURCE_GITHUB)
        gh_rec.phones.append(_gh_field("+919876543210"))
        profile = merge([csv_rec, gh_rec])
        assert len(profile["phones"]) == 1
        assert profile["phones"][0] == "+919876543210"

    def test_invalid_phone_omitted(self):
        
        csv_rec = RawRecord(source_name=SOURCE_CSV)
        csv_rec.phones.append(_csv_field("not-a-phone"))
        profile = merge([csv_rec])
        assert profile["phones"] == []


class TestMergerSkills:
    def test_skill_union_by_canonical_name(self):
       
        csv_rec = RawRecord(source_name=SOURCE_CSV)
        csv_rec.skills_raw.append(RawField("javascript", SOURCE_CSV, "split", 0.85))

        gh_rec = RawRecord(source_name=SOURCE_GITHUB)
        gh_rec.skills_raw.append(RawField("JavaScript", SOURCE_GITHUB, "inferred", 0.75))

        profile = merge([csv_rec, gh_rec])
        js_skill = next((s for s in profile["skills"] if s["name"] == "JavaScript"), None)
        assert js_skill is not None
        assert "csv" in js_skill["sources"]
        assert "github" in js_skill["sources"]
      
        assert abs(js_skill["confidence"] - 0.80) < 0.01

    def test_different_skills_merged(self):
       
        csv_rec = RawRecord(source_name=SOURCE_CSV)
        csv_rec.skills_raw.append(RawField("react", SOURCE_CSV, "split", 0.85))

        gh_rec = RawRecord(source_name=SOURCE_GITHUB)
        gh_rec.skills_raw.append(RawField("TypeScript", SOURCE_GITHUB, "inferred", 0.80))

        profile = merge([csv_rec, gh_rec])
        names = [s["name"] for s in profile["skills"]]
        assert "React" in names
        assert "TypeScript" in names

    def test_no_skills(self):
        
        profile = merge([RawRecord(source_name=SOURCE_CSV)])
        assert profile["skills"] == []


class TestMergerLinks:
    def test_linkedin_from_csv(self):
        csv_rec = RawRecord(source_name=SOURCE_CSV,
                            linkedin_url=_csv_field("https://linkedin.com/in/ritesh"))
        profile = merge([csv_rec])
        assert profile["links"]["linkedin"] == "https://linkedin.com/in/ritesh"

    def test_github_url_from_github_source(self):
        gh_rec = RawRecord(source_name=SOURCE_GITHUB,
                           github_url=_gh_field("https://github.com/RiteshKumaran"))
        profile = merge([gh_rec])
        assert profile["links"]["github"] == "https://github.com/RiteshKumaran"


class TestCandidateId:
    def test_uuid5_from_github_login(self):
      
        gh_rec = RawRecord(source_name=SOURCE_GITHUB,
                           github_url=_gh_field("https://github.com/RiteshKumaran"))
        profile1 = merge([gh_rec])
        profile2 = merge([gh_rec])
        assert profile1["candidate_id"] == profile2["candidate_id"]
        assert len(profile1["candidate_id"]) == 36  

    def test_uuid5_from_email_fallback(self):
        csv_rec = RawRecord(source_name=SOURCE_CSV)
        csv_rec.emails.append(_csv_field("ritesh@example.com"))
        profile1 = merge([csv_rec])
        profile2 = merge([csv_rec])
        assert profile1["candidate_id"] == profile2["candidate_id"]

    def test_single_source_csv(self):
       
        csv_rec = RawRecord(source_name=SOURCE_CSV, full_name=_csv_field("Jane Smith"))
        profile = merge([csv_rec])
        assert profile["full_name"] == "Jane Smith"
        assert profile["candidate_id"] is not None

    def test_empty_sources_no_crash(self):
      
        profile = merge([RawRecord(source_name=SOURCE_CSV)])
        assert "candidate_id" in profile
        assert profile["emails"] == []
        assert profile["phones"] == []
