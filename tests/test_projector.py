
import pytest
from src.projector import project, MissingRequiredFieldError

CANONICAL = {
    "candidate_id": "test-uuid-1234",
    "full_name": "Ritesh Kumaran",
    "emails": ["ritesh@example.com", "ritesh@work.com"],
    "phones": ["+919876543210"],
    "location": {"city": "Chennai", "region": None, "country": "IN"},
    "links": {
        "linkedin": "https://linkedin.com/in/ritesh",
        "github": "https://github.com/RiteshKumaran",
        "portfolio": None,
        "other": [],
    },
    "headline": "Software Engineer at Acme",
    "years_experience": 2.0,
    "skills": [
        {"name": "JavaScript", "confidence": 0.85, "sources": ["csv", "github"]},
        {"name": "React", "confidence": 0.85, "sources": ["csv"]},
        {"name": "TypeScript", "confidence": 0.80, "sources": ["github"]},
    ],
    "experience": [{"company": "Acme", "title": "Engineer", "start": "2022-01", "end": None, "summary": None}],
    "education": [],
    "provenance": [{"field": "full_name", "source": "csv", "method": "direct"}],
    "overall_confidence": 0.83,
}


class TestDirectFieldAccess:
    def test_full_name(self):
        cfg = {"fields": [{"path": "full_name", "type": "string"}]}
        output = project(CANONICAL, cfg)
        assert output["full_name"] == "Ritesh Kumaran"

    def test_years_experience(self):
        cfg = {"fields": [{"path": "years_experience", "type": "number"}]}
        output = project(CANONICAL, cfg)
        assert output["years_experience"] == 2.0


class TestArrayIndexAccess:
    def test_emails_first(self):
        cfg = {"fields": [{"path": "primary_email", "from": "emails[0]", "type": "string"}]}
        output = project(CANONICAL, cfg)
        assert output["primary_email"] == "ritesh@example.com"

    def test_phones_first(self):
        cfg = {"fields": [{"path": "phone", "from": "phones[0]", "type": "string"}]}
        output = project(CANONICAL, cfg)
        assert output["phone"] == "+919876543210"

    def test_index_out_of_range(self):
        cfg = {
            "fields": [{"path": "third_email", "from": "emails[5]", "type": "string"}],
            "on_missing": "null",
        }
        output = project(CANONICAL, cfg)
        assert output["third_email"] is None


class TestNestedAccess:
    def test_links_github(self):
        cfg = {"fields": [{"path": "github_url", "from": "links.github", "type": "string"}]}
        output = project(CANONICAL, cfg)
        assert output["github_url"] == "https://github.com/RiteshKumaran"

    def test_links_portfolio_null(self):
        cfg = {
            "fields": [{"path": "portfolio", "from": "links.portfolio", "type": "string"}],
            "on_missing": "null",
        }
        output = project(CANONICAL, cfg)
        assert output["portfolio"] is None

    def test_location_country(self):
        cfg = {"fields": [{"path": "country", "from": "location.country", "type": "string"}]}
        output = project(CANONICAL, cfg)
        assert output["country"] == "IN"


class TestArrayMapAccess:
    def test_skills_names(self):
        cfg = {"fields": [{"path": "skill_names", "from": "skills[].name", "type": "string[]"}]}
        output = project(CANONICAL, cfg)
        assert output["skill_names"] == ["JavaScript", "React", "TypeScript"]

    def test_skills_sources(self):
        cfg = {"fields": [{"path": "skill_sources", "from": "skills[].sources", "type": "array"}]}
        output = project(CANONICAL, cfg)
        assert isinstance(output["skill_sources"], list)


class TestOnMissingPolicies:
    def test_on_missing_null_default(self):
        
        cfg = {
            "fields": [{"path": "nonexistent", "type": "string"}],
            "on_missing": "null",
        }
        output = project(CANONICAL, cfg)
        assert "nonexistent" in output
        assert output["nonexistent"] is None

    def test_on_missing_omit(self):
        
        cfg = {
            "fields": [{"path": "nonexistent", "type": "string"}],
            "on_missing": "omit",
        }
        output = project(CANONICAL, cfg)
        assert "nonexistent" not in output

    def test_on_missing_error_required(self):
       
        cfg = {
            "fields": [{"path": "nonexistent", "type": "string", "required": True}],
            "on_missing": "error",
        }
        with pytest.raises(MissingRequiredFieldError):
            project(CANONICAL, cfg)

    def test_on_missing_error_not_required(self):
        
        cfg = {
            "fields": [{"path": "nonexistent", "type": "string", "required": False}],
            "on_missing": "error",
        }
        output = project(CANONICAL, cfg)
        assert True


class TestConfidenceAndProvenance:
    def test_include_confidence_true(self):
        cfg = {
            "fields": [{"path": "full_name", "type": "string"}],
            "include_confidence": True,
        }
        output = project(CANONICAL, cfg)
        assert "overall_confidence" in output

    def test_include_confidence_false(self):
        cfg = {
            "fields": [{"path": "full_name", "type": "string"}],
            "include_confidence": False,
        }
        output = project(CANONICAL, cfg)
        assert "overall_confidence" not in output

    def test_include_provenance_false(self):
        cfg = {
            "fields": [{"path": "full_name", "type": "string"}],
            "include_provenance": False,
        }
        output = project(CANONICAL, cfg)
        assert "provenance" not in output

    def test_include_provenance_true(self):
        cfg = {
            "fields": [{"path": "full_name", "type": "string"}],
            "include_provenance": True,
        }
        output = project(CANONICAL, cfg)
        assert "provenance" in output


class TestNormalizationHints:
    def test_canonical_skill_normalization(self):
        cfg = {
            "fields": [
                {"path": "skill_names", "from": "skills[].name", "type": "string[]", "normalize": "canonical"}
            ],
        }
        output = project(CANONICAL, cfg)
        assert "JavaScript" in output["skill_names"]

    def test_e164_passthrough_on_valid_phone(self):
        cfg = {
            "fields": [{"path": "phone", "from": "phones[0]", "type": "string", "normalize": "E164"}],
        }
        output = project(CANONICAL, cfg)
        assert output["phone"] == "+919876543210"


class TestNoFieldsConfig:
    def test_full_passthrough(self):
       
        cfg = {}
        output = project(CANONICAL, cfg)
        assert output["full_name"] == "Ritesh Kumaran"
        assert "skills" in output
        assert "provenance" in output
