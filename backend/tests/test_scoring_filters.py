from copilot.filters import check, role_type
from copilot.models import Preferences
from copilot.scoring import score_match


def test_job_type_words_do_not_count():
    r = score_match("Werkstudent (m/w/d) Python Linux", "Python Linux")
    assert r["score"] == 100.0


def test_german_terms_map_to_english():
    r = score_match("Kenntnisse in Signalverarbeitung", "signal processing")
    assert r["score"] > 0


def test_missing_sorted_by_frequency():
    r = score_match("Kubernetes Kubernetes Kubernetes Docker", "nothing relevant")
    assert r["missing"][0] == "kubernetes"


def test_role_types():
    assert role_type("Werkstudent 5G Testing (m/w/d)") == "werkstudent"
    assert role_type("Praktikum Netzwerktechnik") == "internship"
    assert role_type("Masterarbeit O-RAN") == "thesis"
    assert role_type("Graduate Engineer RAN") == "graduate"


def test_default_filters():
    p = Preferences()
    assert check("Werkstudent 5G RAN", "", p) == (True, "")
    assert check("Werkstudent Sales Support", "", p)[0] is False
    assert check("Masterarbeit O-RAN", "", p)[0] is False
    assert check("Senior Werkstudent Lead", "", p)[0] is False


def test_include_keywords():
    p = Preferences(include_keywords=["5g"])
    assert check("Werkstudent Software", "Work on 5G RAN", p)[0]
    assert not check("Werkstudent Software", "Work on web shops", p)[0]
