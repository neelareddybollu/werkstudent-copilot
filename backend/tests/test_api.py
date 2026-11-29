from fastapi.testclient import TestClient

from conftest import needs_libreoffice

AD_OK = ("Werkstudent 5G Testing (m/w/d). You will automate tests in Python and Docker "
         "on Linux and analyse traces with Wireshark. Fluent English; German is a plus.")
AD_GERMAN = ("Werkstudent Netzwerk (m/w/d). Deine Aufgaben: Betreuung der Netzwerke. "
             "Du hast verhandlungssichere Deutschkenntnisse und Erfahrung mit TCP/IP.")


def client():
    from copilot.api import app
    return TestClient(app)


def test_flow_profile_job_application(example_profile):
    c = client()
    assert c.get("/health").json()["status"] == "ok"
    assert c.get("/profile").status_code == 409          # no profile yet
    assert c.put("/profile", json=example_profile).status_code == 200

    co = c.post("/companies", json={"name": "Example GmbH", "careers_url": "https://example.com/jobs"}).json()

    ok = c.post("/jobs", json={"title": "Werkstudent 5G Testing (m/w/d)", "company_id": co["id"],
                               "ad_text": AD_OK}).json()
    assert ok["job"]["passes_filters"] is True
    assert ok["job"]["company_name"] == "Example GmbH"
    assert ok["german"]["nice_to_have"] is True
    assert ok["fit"]["score"] > 50

    de = c.post("/jobs", json={"title": "Werkstudent Netzwerk (m/w/d)", "ad_text": AD_GERMAN}).json()
    assert de["job"]["passes_filters"] is False
    assert "C1" in de["job"]["filter_reason"]

    listed = c.get("/jobs").json()
    assert [j["job"]["id"] for j in listed] == [ok["job"]["id"]]          # filtered job hidden
    assert len(c.get("/jobs", params={"only_passing": False}).json()) == 2

    a = c.post("/applications", json={"job_id": ok["job"]["id"]}).json()
    assert a["status"] == "to review"
    assert c.patch(f"/applications/{a['id']}", json={"status": "sent"}).status_code == 422
    upd = c.patch(f"/applications/{a['id']}", json={"status": "applied"}).json()
    assert upd["applied_on"] is not None
    st = c.get("/stats").json()
    assert st["sent"] == 1 and st["interview_rate"] == 0.0


@needs_libreoffice
def test_documents_endpoint(example_profile):
    c = client()
    c.put("/profile", json=example_profile)
    job = c.post("/jobs", json={"title": "Werkstudent 5G Testing", "company_name": "Example GmbH",
                                "ad_text": AD_OK}).json()["job"]
    r = c.post(f"/jobs/{job['id']}/documents",
               json={"cover_letter_paragraphs": ["Paragraph one.", "Paragraph two."]}).json()
    assert r["cv"]["pages"] == 1 and r["cv"]["problems"] == []
    assert r["cover_letter"]["problems"] == []
    f = c.get(f"/jobs/{job['id']}/files/{r['cv']['pdf']}")
    assert f.status_code == 200 and f.content[:4] == b"%PDF"
    assert c.get(f"/jobs/{job['id']}/files/..%2F..%2Fsecret").status_code == 404
