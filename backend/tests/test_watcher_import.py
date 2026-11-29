from fastapi.testclient import TestClient

from copilot import watcher
from copilot.drafting import offline_draft
from copilot.importer import parse_tracker
from copilot.models import Profile

CAREERS = """<html><body>
<script type="application/ld+json">{"@type":"JobPosting","title":"Werkstudent 5G Testing (m/w/d)","url":"/jobs/123456-werkstudent-5g"}</script>
<a href="/jobs/234567-sales-werkstudent">Werkstudent Sales Support</a>
<a href="https://example.com/career/345678-intern-ran">Internship RAN Software</a>
<a href="/jobs">All jobs</a>
<a href="https://other-site.org/jobs/999999-x">Werkstudent elsewhere entirely</a>
</body></html>"""
AD = "Working student 5G testing. Python, Docker, Linux, Wireshark. Fluent English; German is a plus."


def test_extract_jobs_ld_json_and_anchors():
    jobs = watcher.extract_jobs(CAREERS, "https://example.com/careers")
    titles = [j.title for j in jobs]
    assert "Werkstudent 5G Testing (m/w/d)" in titles
    assert "Internship RAN Software" in titles
    assert "All jobs" not in titles
    assert not any("elsewhere" in t for t in titles)
    assert all(j.url.startswith("https://example.com/") for j in jobs)


def test_scan_fills_inbox(example_profile, monkeypatch):
    from copilot.api import app
    monkeypatch.setattr(watcher, "fetch", lambda url, timeout=20.0: CAREERS)
    monkeypatch.setattr(watcher, "fetch_ad_text", lambda url: AD)
    c = TestClient(app)
    c.put("/profile", json=example_profile)
    co = c.post("/companies", json={"name": "Scan GmbH", "careers_url": "https://example.com/careers"}).json()
    r = c.post(f"/companies/{co['id']}/scan").json()
    assert r["found"] == 3 and len(r["new"]) == 3
    again = c.post(f"/companies/{co['id']}/scan").json()
    assert again["new"] == []                                   # no duplicates
    inbox = c.get("/inbox").json()
    inbox_titles = [i["job"]["title"] for i in inbox]
    assert "Werkstudent 5G Testing (m/w/d)" in inbox_titles
    assert "Werkstudent Sales Support" not in inbox_titles      # filtered by title
    jid = next(i["job"]["id"] for i in inbox if i["job"]["title"].startswith("Werkstudent 5G"))
    a = c.post(f"/jobs/{jid}/track").json()
    assert a["status"] == "to review"
    assert jid not in [i["job"]["id"] for i in c.get("/inbox").json()]


def test_parse_tracker_csv():
    data = ("S.No;Company;Role / Position;Status;Applied On;Notes\n"
            "1;Nokia;5G Lab Werkstudent;Rejected;22.02.2026;portal x\n"
            "2;Ericsson;6G Systems;Applied;2026-03-05;\n"
            "3;Siemens;;Applied;;\n").encode()
    rows = parse_tracker("t.csv", data)
    assert len(rows) == 2
    assert rows[0]["status"] == "rejected" and str(rows[0]["applied_on"]) == "2026-02-22"
    assert rows[1]["company"] == "Ericsson" and rows[1]["status"] == "applied"


def test_offline_draft_uses_only_profile_facts(example_profile):
    text = offline_draft(Profile(**example_profile), "Werkstudent 5G Testing", "Example GmbH", AD)
    paras = text.split("\n\n")
    assert 3 <= len(paras) <= 4
    assert "Example Telecom GmbH" in text and "—" not in text


def test_export_import_roundtrip(example_profile):
    from copilot.api import app
    c = TestClient(app)
    c.put("/profile", json=example_profile)
    c.post("/jobs", json={"title": "Werkstudent Roundtrip", "ad_text": AD})
    backup = c.get("/export").json()
    n_jobs = len(backup["jobs"])
    import json
    r = c.post("/import/backup", files={"file": ("b.json", json.dumps(backup), "application/json")})
    assert r.status_code == 200 and r.json()["restored"]["jobs"] == n_jobs
    assert len(c.get("/export").json()["jobs"]) == n_jobs


def test_settings_hide_key(example_profile):
    from copilot.api import app
    c = TestClient(app)
    r = c.put("/settings", json={"anthropic_api_key": "sk-ant-test-1234"}).json()
    assert r["ai_enabled"] and r["api_key_hint"] == "...1234" and "anthropic_api_key" not in r
    r = c.put("/settings", json={"anthropic_api_key": ""}).json()          # empty = keep the key
    assert r["ai_enabled"]
    assert "anthropic_api_key" not in c.get("/export").text
