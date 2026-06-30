import json
import os
import tempfile
import pytest
from unittest.mock import patch, MagicMock

from src.pipeline import run
from src.projector import MissingRequiredFieldError

MOCK_GH_PROFILE = {
    "login": "RiteshKumaran",
    "name": "Ritesh Kumaran",
    "bio": "Full stack developer",
    "location": "Chennai, India",
    "blog": "https://riteshkumaran.dev",
    "html_url": "https://github.com/RiteshKumaran",
    "email": None,
}

MOCK_GH_REPOS = [
    {"name": "chatsync", "fork": False, "language": "TypeScript"},
    {"name": "cyberthon", "fork": False, "language": "JavaScript"},
    {"name": "crypto", "fork": False, "language": "JavaScript"},
    {"name": "brain-tumor-detection", "fork": False, "language": "Jupyter Notebook"},
    {"name": "forked-repo", "fork": True, "language": "Python"},  
]

SAMPLE_CSV_CONTENT = (
    "name,email,phone,current_company,title,location,skills,linkedin_url,years_experience\n"
    "Ritesh Kumaran,ritesh@example.com,+91 98765 43210,xyz Corp,Software Engineer,"
    "\"Chennai, India\",\"javascript, react, nodejs\",https://linkedin.com/in/ritesh,2\n"
)

EMPTY_CSV_CONTENT = "name,email,phone\n"

MALFORMED_CSV_CONTENT = "col1,col2\nfoo,bar\n"

def _make_csv(content: str) -> str:
    f = tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8")
    f.write(content)
    f.close()
    return f.name


def _mock_requests_get(url, **kwargs):
    resp = MagicMock()
    resp.status_code = 200
    if "/repos" in url:
        resp.json.return_value = MOCK_GH_REPOS
    else:
        resp.json.return_value = MOCK_GH_PROFILE
    resp.raise_for_status = MagicMock()
    return resp



class TestHappyPath:
    @patch("requests.Session.get", side_effect=_mock_requests_get)
    def test_full_merge(self, mock_get):
        csv_path = _make_csv(SAMPLE_CSV_CONTENT)
        try:
            profile = run(
                csv_path=csv_path,
                github_username="RiteshKumaran",
                candidate_name="Ritesh Kumaran",
            )
            assert profile["full_name"] == "Ritesh Kumaran"
            assert "+919876543210" in profile["phones"]
            assert profile["links"]["github"] == "https://github.com/RiteshKumaran"
            assert profile["links"]["linkedin"] == "https://linkedin.com/in/ritesh"
            assert profile["location"]["city"] == "Chennai"
            assert profile["location"]["country"] == "IN"
            assert len(profile["skills"]) > 0
            assert profile["overall_confidence"] > 0
            assert profile["candidate_id"] is not None
        finally:
            os.unlink(csv_path)

    @patch("requests.Session.get", side_effect=_mock_requests_get)
    def test_skills_merged_from_both(self, mock_get):
        csv_path = _make_csv(SAMPLE_CSV_CONTENT)
        try:
            profile = run(csv_path=csv_path, github_username="RiteshKumaran")
            skill_names = [s["name"] for s in profile["skills"]]
          
            assert "JavaScript" in skill_names
            assert "React" in skill_names
           
            assert "TypeScript" in skill_names
        finally:
            os.unlink(csv_path)

    @patch("requests.Session.get", side_effect=_mock_requests_get)
    def test_provenance_populated(self, mock_get):
        csv_path = _make_csv(SAMPLE_CSV_CONTENT)
        try:
            profile = run(csv_path=csv_path, github_username="RiteshKumaran")
            sources = {p["source"] for p in profile["provenance"]}
            assert "csv" in sources
            assert "github" in sources
        finally:
            os.unlink(csv_path)


class TestCSVOnly:
    def test_csv_only_profile(self):
        csv_path = _make_csv(SAMPLE_CSV_CONTENT)
        try:
            profile = run(csv_path=csv_path, github_username=None)
            assert profile["full_name"] == "Ritesh Kumaran"
            assert profile["links"]["github"] is None
            assert profile["overall_confidence"] > 0
        finally:
            os.unlink(csv_path)


class TestGitHubFailure:
    @patch("requests.Session.get")
    def test_network_error_falls_back_to_csv(self, mock_get):
        import requests
        mock_get.side_effect = requests.exceptions.ConnectionError("Network unreachable")
        csv_path = _make_csv(SAMPLE_CSV_CONTENT)
        try:
            profile = run(csv_path=csv_path, github_username="RiteshKumaran")
           
            assert profile["full_name"] == "Ritesh Kumaran"
            assert profile["links"]["github"] is None
        finally:
            os.unlink(csv_path)

    @patch("requests.Session.get")
    def test_github_404_no_crash(self, mock_get):
      
        resp = MagicMock()
        resp.status_code = 404
        resp.raise_for_status = MagicMock()
        mock_get.return_value = resp

        csv_path = _make_csv(SAMPLE_CSV_CONTENT)
        try:
            profile = run(csv_path=csv_path, github_username="nonexistent_user_xyz")
            assert profile["full_name"] == "Ritesh Kumaran"  
        finally:
            os.unlink(csv_path)


class TestMalformedCSV:
    def test_malformed_csv_no_crash(self):
        csv_path = _make_csv(MALFORMED_CSV_CONTENT)
        try:
            profile = run(csv_path=csv_path)
            assert "candidate_id" in profile
        finally:
            os.unlink(csv_path)

    def test_empty_csv_no_crash(self):
        csv_path = _make_csv(EMPTY_CSV_CONTENT)
        try:
            profile = run(csv_path=csv_path)
            assert "candidate_id" in profile
        finally:
            os.unlink(csv_path)

    def test_nonexistent_csv_no_crash(self):
        profile = run(csv_path="/tmp/does_not_exist_xyz.csv")
        assert "candidate_id" in profile


class TestCustomConfig:
    @patch("requests.Session.get", side_effect=_mock_requests_get)
    def test_custom_config_field_selection(self, mock_get):
        cfg_content = json.dumps({
            "fields": [
                {"path": "full_name", "type": "string", "required": True},
                {"path": "primary_email", "from": "emails[0]", "type": "string"},
                {"path": "skill_names", "from": "skills[].name", "type": "string[]"},
                {"path": "github_url", "from": "links.github", "type": "string"},
            ],
            "include_confidence": True,
            "include_provenance": False,
            "on_missing": "null",
        })
        cfg_file = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
        cfg_file.write(cfg_content)
        cfg_file.close()

        csv_path = _make_csv(SAMPLE_CSV_CONTENT)
        try:
            output = run(
                csv_path=csv_path,
                github_username="RiteshKumaran",
                config_path=cfg_file.name,
            )
            assert "full_name" in output
            assert "primary_email" in output
            assert "skill_names" in output
            assert isinstance(output["skill_names"], list)
            assert "github_url" in output
            assert "provenance" not in output
            assert "overall_confidence" in output
        finally:
            os.unlink(csv_path)
            os.unlink(cfg_file.name)

    def test_on_missing_error_raises(self):
        cfg_content = json.dumps({
            "fields": [
                {"path": "nonexistent_field", "type": "string", "required": True}
            ],
            "on_missing": "error",
        })
        cfg_file = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
        cfg_file.write(cfg_content)
        cfg_file.close()

        csv_path = _make_csv(SAMPLE_CSV_CONTENT)
        try:
            with pytest.raises(MissingRequiredFieldError):
                run(csv_path=csv_path, config_path=cfg_file.name)
        finally:
            os.unlink(csv_path)
            os.unlink(cfg_file.name)
