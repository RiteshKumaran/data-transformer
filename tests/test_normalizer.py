import pytest
from src.normalizer import (
    normalize_phone,
    normalize_date,
    normalize_country,
    parse_location,
    canonicalize_skill,
)


class TestNormalizePhone:
    def test_e164_passthrough(self):
     
        assert normalize_phone("+919876543210") == "+919876543210"

    def test_indian_with_spaces(self):
    
        assert normalize_phone("+91 98765 43210") == "+919876543210"

    def test_indian_without_plus(self):
       
        result = normalize_phone("9876543210", default_region="IN")
        assert result == "+919876543210"

    def test_indian_with_dashes(self):
        assert normalize_phone("+91-98765-43210") == "+919876543210"

    def test_us_number(self):
        result = normalize_phone("+12025551234")
        assert result == "+12025551234"

    def test_invalid_returns_none(self):
        assert normalize_phone("not-a-phone") is None

    def test_empty_returns_none(self):
        assert normalize_phone("") is None

    def test_none_equivalent(self):
        assert normalize_phone("   ") is None



class TestNormalizeDate:
    def test_yyyy_mm_passthrough(self):
        assert normalize_date("2022-01") == "2022-01"

    def test_year_only(self):
        assert normalize_date("2022") == "2022-01"

    def test_month_year_name(self):
        result = normalize_date("Jan 2022")
        assert result == "2022-01"

    def test_month_year_full_name(self):
        result = normalize_date("January 2022")
        assert result == "2022-01"

    def test_slash_format(self):
        result = normalize_date("01/2022")
        assert result is not None
        assert result.startswith("2022")

    def test_empty_returns_none(self):
        assert normalize_date("") is None

    def test_invalid_returns_none(self):
        assert normalize_date("not-a-date") is None

class TestNormalizeCountry:
    def test_full_name_india(self):
        assert normalize_country("India") == "IN"

    def test_full_name_usa(self):
        result = normalize_country("United States")
        assert result == "US"

    def test_alpha2_passthrough(self):
        assert normalize_country("IN") == "IN"

    def test_alpha2_lowercase(self):
        result = normalize_country("in")
        assert result == "IN"

    def test_alpha3(self):
        result = normalize_country("IND")
        assert result == "IN"

    def test_unknown_returns_none(self):
        result = normalize_country("Wakanda")
        assert result is None

    def test_empty_returns_none(self):
        assert normalize_country("") is None



class TestParseLocation:
    def test_city_country(self):
        result = parse_location("Chennai, India")
        assert result["city"] == "Chennai"
        assert result["country"] == "IN"
        assert result["region"] is None

    def test_city_region_country(self):
        result = parse_location("Chennai, Tamil Nadu, India")
        assert result["city"] == "Chennai"
        assert result["region"] == "Tamil Nadu"
        assert result["country"] == "IN"

    def test_country_only(self):
        result = parse_location("India")
        assert result["country"] == "IN"
        assert result["city"] is None

    def test_city_only(self):
        result = parse_location("Springfield")
        
        assert result["city"] == "Springfield"
        assert result["country"] is None

    def test_empty(self):
        result = parse_location("")
        assert result == {"city": None, "region": None, "country": None}

    def test_us_with_state(self):
        result = parse_location("New York, NY, USA")
        assert result["city"] == "New York"
        assert result["region"] == "NY"
        assert result["country"] == "US"


class TestCanonicalizeSkill:
    def test_exact_alias_javascript(self):
        assert canonicalize_skill("javascript") == "JavaScript"

    def test_exact_alias_nodejs(self):
        assert canonicalize_skill("nodejs") == "Node.js"

    def test_mixed_case(self):
        assert canonicalize_skill("JavaScript") == "JavaScript"

    def test_react_alias(self):
        assert canonicalize_skill("reactjs") == "React"

    def test_typescript(self):
        assert canonicalize_skill("ts") == "TypeScript"

    def test_python(self):
        assert canonicalize_skill("python") == "Python"

    def test_unknown_skill_titlecase(self):
        result = canonicalize_skill("mycoolframework")
        assert isinstance(result, str)
        assert len(result) > 0

    def test_empty_returns_empty(self):
        result = canonicalize_skill("")
        assert result == ""
