
import pytest
from src.conflict_reporter import detect_conflicts
from src.models import RawField, RawRecord, SOURCE_CSV, SOURCE_GITHUB


def _csv_rf(value, confidence=0.85):
    return RawField(value=value, source=SOURCE_CSV, method="direct", confidence=confidence)


def _gh_rf(value, confidence=0.80):
    return RawField(value=value, source=SOURCE_GITHUB, method="api", confidence=confidence)



class TestNoConflict:
    def test_empty_records(self):
        assert detect_conflicts([]) == []

    def test_single_record_no_conflict(self):
        rec = RawRecord(source_name=SOURCE_CSV, full_name=_csv_rf("Ritesh Kumaran"))
        assert detect_conflicts([rec]) == []

    def test_both_agree_no_conflict(self):
        csv_rec = RawRecord(source_name=SOURCE_CSV, full_name=_csv_rf("Ritesh Kumaran"))
        gh_rec = RawRecord(source_name=SOURCE_GITHUB, full_name=_gh_rf("Ritesh Kumaran"))
        result = detect_conflicts([csv_rec, gh_rec])
        assert result == []

    def test_one_source_missing_no_conflict(self):
        csv_rec = RawRecord(source_name=SOURCE_CSV, full_name=_csv_rf("Ritesh Kumaran"))
        gh_rec = RawRecord(source_name=SOURCE_GITHUB) 
        result = detect_conflicts([csv_rec, gh_rec])
        assert result == []


class TestConflictDetected:
    def test_full_name_conflict(self):
        csv_rec = RawRecord(source_name=SOURCE_CSV, full_name=_csv_rf("Ritesh K"))
        gh_rec = RawRecord(source_name=SOURCE_GITHUB, full_name=_gh_rf("Ritesh Kumaran"))
        conflicts = detect_conflicts([csv_rec, gh_rec])
        assert len(conflicts) == 1
        c = conflicts[0]
        assert c["field"] == "full_name"
        assert c["values"]["csv"] == "Ritesh K"
        assert c["values"]["github"] == "Ritesh Kumaran"

    def test_resolution_csv_wins(self):
       
        csv_rec = RawRecord(source_name=SOURCE_CSV, full_name=_csv_rf("Ritesh K"))
        gh_rec = RawRecord(source_name=SOURCE_GITHUB, full_name=_gh_rf("Ritesh Kumaran"))
        conflicts = detect_conflicts([csv_rec, gh_rec])
        c = conflicts[0]
        assert c["resolution"] == "csv_wins"
        assert c["winner"] == "Ritesh K"

    def test_resolution_reason_contains_priority(self):
        csv_rec = RawRecord(source_name=SOURCE_CSV, full_name=_csv_rf("Alice"))
        gh_rec = RawRecord(source_name=SOURCE_GITHUB, full_name=_gh_rf("Alice Smith"))
        conflicts = detect_conflicts([csv_rec, gh_rec])
        assert "csv" in conflicts[0]["resolution_reason"]
        assert "github" in conflicts[0]["resolution_reason"]

    def test_headline_conflict(self):
        csv_rec = RawRecord(source_name=SOURCE_CSV, headline=_csv_rf("Engineer at xyz"))
        gh_rec = RawRecord(source_name=SOURCE_GITHUB, headline=_gh_rf("Final year CSE student"))
        conflicts = detect_conflicts([csv_rec, gh_rec])
        assert any(c["field"] == "headline" for c in conflicts)

    def test_location_conflict(self):
        csv_rec = RawRecord(source_name=SOURCE_CSV, location_raw=_csv_rf("Chennai, India"))
        gh_rec = RawRecord(source_name=SOURCE_GITHUB, location_raw=_gh_rf("Mumbai, India"))
        conflicts = detect_conflicts([csv_rec, gh_rec])
        assert any(c["field"] == "location_raw" for c in conflicts)

    def test_multiple_conflicts(self):
    
        csv_rec = RawRecord(
            source_name=SOURCE_CSV,
            full_name=_csv_rf("Ritesh K"),
            headline=_csv_rf("Engineer at Acme"),
        )
        gh_rec = RawRecord(
            source_name=SOURCE_GITHUB,
            full_name=_gh_rf("Ritesh Kumaran"),
            headline=_gh_rf("CS Student"),
        )
        conflicts = detect_conflicts([csv_rec, gh_rec])
        fields = [c["field"] for c in conflicts]
        assert "full_name" in fields
        assert "headline" in fields


class TestSimilarity:
    def test_similar_names_high_score(self):
      
        csv_rec = RawRecord(source_name=SOURCE_CSV, full_name=_csv_rf("Ritesh K"))
        gh_rec = RawRecord(source_name=SOURCE_GITHUB, full_name=_gh_rf("Ritesh Kumaran"))
        conflicts = detect_conflicts([csv_rec, gh_rec])
        assert conflicts[0]["similarity"] > 0.5

    def test_very_different_values_low_similarity(self):
        csv_rec = RawRecord(source_name=SOURCE_CSV, full_name=_csv_rf("Alice Johnson"))
        gh_rec = RawRecord(source_name=SOURCE_GITHUB, full_name=_gh_rf("Bob Zhao"))
        conflicts = detect_conflicts([csv_rec, gh_rec])
        assert conflicts[0]["similarity"] < 0.6

    def test_identical_values_no_conflict(self):
        csv_rec = RawRecord(source_name=SOURCE_CSV, full_name=_csv_rf("Ritesh Kumaran"))
        gh_rec = RawRecord(source_name=SOURCE_GITHUB, full_name=_gh_rf("Ritesh Kumaran"))
        assert detect_conflicts([csv_rec, gh_rec]) == []

class TestConfidenceDelta:
    def test_positive_delta_when_winner_more_confident(self):
        csv_rec = RawRecord(source_name=SOURCE_CSV, full_name=_csv_rf("Alice", confidence=0.85))
        gh_rec = RawRecord(source_name=SOURCE_GITHUB, full_name=_gh_rf("Alice Smith", confidence=0.80))
        c = detect_conflicts([csv_rec, gh_rec])[0]
        assert c["confidence_delta"] == pytest.approx(0.05, abs=0.001)

    def test_no_warning_when_winner_more_confident(self):
        csv_rec = RawRecord(source_name=SOURCE_CSV, full_name=_csv_rf("Alice", confidence=0.90))
        gh_rec = RawRecord(source_name=SOURCE_GITHUB, full_name=_gh_rf("Alice Smith", confidence=0.70))
        c = detect_conflicts([csv_rec, gh_rec])[0]
        assert "warning" not in c

    def test_warning_when_winner_less_confident(self):
       
        csv_rec = RawRecord(source_name=SOURCE_CSV, full_name=_csv_rf("Alice", confidence=0.60))
        gh_rec = RawRecord(source_name=SOURCE_GITHUB, full_name=_gh_rf("Alice Smith", confidence=0.95))
        c = detect_conflicts([csv_rec, gh_rec])[0]
        assert "warning" in c
        assert c["confidence_delta"] < 0
