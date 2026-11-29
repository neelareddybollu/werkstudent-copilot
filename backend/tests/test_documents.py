from copilot.documents import _split_items, build_cover_letter, build_cv, tailor_skills
from copilot.hygiene import humanize
from copilot.models import Profile
from conftest import needs_libreoffice


def test_humanize_removes_em_dash_and_arrows():
    assert humanize("UERANSIM — C++") == "UERANSIM, C++"
    assert humanize("Merged into main — ", at_run_end=True) == "Merged into main: "
    assert humanize("↳ Accepted") == "Accepted"
    assert humanize("2025 – Present") == "2025 – Present"  # en dash in dates stays


def test_split_items_respects_parentheses():
    assert _split_items("A, OAI (gNB, 5GC), C.") == ["A", "OAI (gNB, 5GC)", "C"]


def test_tailor_reorders_and_never_adds(example_profile):
    p = Profile(**example_profile)
    rows = tailor_skills(p, "We need Docker and Git experience. Kubernetes is a plus.")
    prog = next(r for r in rows if r.label == "Programming")
    assert prog.items.startswith(("Docker", "Git"))
    assert "Kubernetes" not in " ".join(r.items for r in rows)
    assert rows[-1].label == "Languages"
    assert rows[0].label == "Programming"


@needs_libreoffice
def test_cv_is_one_clean_page(example_profile, tmp_path):
    r = build_cv(Profile(**example_profile), str(tmp_path / "cv.docx"))
    assert r.pages == 1
    assert r.problems == []


@needs_libreoffice
def test_cover_letter_is_clean(example_profile, tmp_path):
    r = build_cover_letter(Profile(**example_profile), "Example GmbH", "Werkstudent — 5G Testing",
                           "Berlin", ["I am applying — with interest.", "Second paragraph."],
                           str(tmp_path / "cl.docx"))
    assert r.pages == 1
    assert r.problems == []
