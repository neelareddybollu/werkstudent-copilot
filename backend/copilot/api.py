"""REST API (Phase 1: single user, runs on your own machine).

Run:  uvicorn copilot.api:app --reload      then open http://127.0.0.1:8000/docs

Flow: put your profile -> add companies -> add a job (paste the ad) -> the app
detects role type and German level, applies your filters and scores the fit ->
generate tailored documents -> track the application. Submitting is always done
by you, on the company's own form.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlmodel import Session, select

from . import __version__, drafting, filters, importer, language, watcher
from .db import files_dir, get_session
from .documents import build_cover_letter, build_cv, tailor_skills
from .models import (STATUSES, Application, Company, Job, Match, Profile,
                     ProfileRow, SettingsRow, utcnow)
from .scoring import score_match

app = FastAPI(title="Werkstudent Copilot", version=__version__,
              description="Find student jobs in Germany and prepare tailored applications. "
                          "The app never submits an application for you.")


def _profile(s: Session) -> Profile:
    row = s.get(ProfileRow, 1)
    if not row:
        raise HTTPException(409, "No profile yet: PUT /profile first")
    return Profile(**row.data)


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__}


# ── Profile ──────────────────────────────────────────────────────────────────
@app.get("/profile", response_model=Profile)
def get_profile(s: Session = Depends(get_session)):
    return _profile(s)


@app.put("/profile", response_model=Profile)
def put_profile(p: Profile, s: Session = Depends(get_session)):
    row = s.get(ProfileRow, 1) or ProfileRow(id=1, data={})
    row.data = p.model_dump()
    row.updated_at = utcnow()
    s.add(row)
    s.commit()
    return p


# ── Companies (watchlist) ────────────────────────────────────────────────────
class CompanyIn(BaseModel):
    name: str
    careers_url: str = ""
    notes: str = ""


@app.get("/companies")
def list_companies(s: Session = Depends(get_session)):
    return s.exec(select(Company).order_by(Company.name)).all()


@app.post("/companies", status_code=201)
def add_company(c: CompanyIn, s: Session = Depends(get_session)):
    row = Company(**c.model_dump())
    s.add(row)
    s.commit()
    s.refresh(row)
    return row


@app.delete("/companies/{company_id}", status_code=204)
def delete_company(company_id: int, s: Session = Depends(get_session)):
    row = s.get(Company, company_id)
    if not row:
        raise HTTPException(404, "company not found")
    s.delete(row)
    s.commit()


# ── Jobs ─────────────────────────────────────────────────────────────────────
class JobIn(BaseModel):
    title: str
    company_name: str = ""
    company_id: Optional[int] = None
    url: str = ""
    location: str = ""
    ad_text: str


def _assess(job: Job, profile: Profile, s: Session) -> dict:
    """Role type, German check, filters and fit score for one job."""
    job.role_type = filters.role_type(job.title)
    lang = language.detect(job.ad_text)
    job.german_required, job.german_evidence, job.ad_language = lang.required, lang.evidence, lang.ad_language
    ok, reason = filters.check(job.title, job.ad_text, profile.preferences)
    if ok and not language.is_reachable(lang.required, profile.german_level):
        ok, reason = False, f"needs German {lang.required}, your level is {profile.german_level or 'not set'}"
    job.passes_filters, job.filter_reason = ok, reason
    s.add(job)
    s.commit()
    s.refresh(job)
    m = score_match(job.title + " " + job.ad_text, profile.plain_text())
    s.add(Match(job_id=job.id, score=m["score"], matched=m["matched"], missing=m["missing"][:25]))
    s.commit()
    s.refresh(job)
    return {"job": job.model_dump(), "fit": {"score": m["score"], "summary": m["summary"],
                                "missing": m["missing"][:15]},
            "german": lang.to_dict()}


@app.post("/jobs", status_code=201)
def add_job(j: JobIn, s: Session = Depends(get_session)):
    profile = _profile(s)
    if j.company_id and not j.company_name:
        c = s.get(Company, j.company_id)
        j.company_name = c.name if c else ""
    return _assess(Job(**j.model_dump()), profile, s)


def _latest_match(s: Session, job_id: int) -> Optional[Match]:
    return s.exec(select(Match).where(Match.job_id == job_id).order_by(Match.id.desc())).first()


@app.get("/jobs")
def list_jobs(only_passing: bool = True, s: Session = Depends(get_session)):
    q = select(Job).order_by(Job.first_seen.desc())
    if only_passing:
        q = q.where(Job.passes_filters == True)  # noqa: E712
    out = []
    for job in s.exec(q).all():
        m = _latest_match(s, job.id)
        out.append({"job": job, "fit": m.score if m else None})
    return sorted(out, key=lambda r: -(r["fit"] or 0))


@app.get("/jobs/{job_id}")
def get_job(job_id: int, s: Session = Depends(get_session)):
    job = s.get(Job, job_id)
    if not job:
        raise HTTPException(404, "job not found")
    return {"job": job, "match": _latest_match(s, job_id)}


@app.post("/jobs/{job_id}/rescore")
def rescore(job_id: int, s: Session = Depends(get_session)):
    job = s.get(Job, job_id)
    if not job:
        raise HTTPException(404, "job not found")
    return _assess(job, _profile(s), s)


# ── Documents ────────────────────────────────────────────────────────────────
class DocsIn(BaseModel):
    tailor: bool = True
    cover_letter_paragraphs: list[str] = []   # write them yourself; empty = no letter


def _safe(name: str) -> str:
    return "".join(ch for ch in name if ch.isalnum()) or "Company"


@app.post("/jobs/{job_id}/documents")
def make_documents(job_id: int, d: DocsIn, s: Session = Depends(get_session)):
    job = s.get(Job, job_id)
    if not job:
        raise HTTPException(404, "job not found")
    profile = _profile(s)
    folder = files_dir(job_id)
    stem = f"{_safe(profile.name)}_{_safe(job.company_name)}"
    skills = tailor_skills(profile, job.ad_text) if d.tailor else None
    cv = build_cv(profile, str(folder / f"CV_{stem}.docx"), skills=skills)
    result = {"cv": {"docx": Path(cv.docx).name, "pdf": cv.pdf and Path(cv.pdf).name,
                     "pages": cv.pages, "problems": cv.problems, "notes": cv.notes}}
    paragraphs = d.cover_letter_paragraphs or [x.strip() for x in job.cover_letter_text.split("\n\n") if x.strip()]
    if paragraphs:
        cl = build_cover_letter(profile, job.company_name or "the company", job.title,
                                job.location or "Germany", paragraphs[:5],
                                str(folder / f"CoverLetter_{stem}.docx"))
        result["cover_letter"] = {"docx": Path(cl.docx).name, "pdf": cl.pdf and Path(cl.pdf).name,
                                  "pages": cl.pages, "problems": cl.problems}
    return result


@app.get("/jobs/{job_id}/files/{name}")
def get_file(job_id: int, name: str):
    path = files_dir(job_id) / Path(name).name   # no path traversal
    if not path.is_file():
        raise HTTPException(404, "file not found")
    return FileResponse(path)


# ── Applications (tracker) ───────────────────────────────────────────────────
class ApplicationIn(BaseModel):
    job_id: int
    status: str = "to review"
    applied_on: Optional[date] = None
    follow_up_on: Optional[date] = None
    portal_url: str = ""
    notes: str = ""


class ApplicationPatch(BaseModel):
    status: Optional[str] = None
    applied_on: Optional[date] = None
    follow_up_on: Optional[date] = None
    portal_url: Optional[str] = None
    notes: Optional[str] = None


def _check_status(status: Optional[str]):
    if status is not None and status not in STATUSES:
        raise HTTPException(422, f"status must be one of {STATUSES}")


@app.post("/applications", status_code=201)
def add_application(a: ApplicationIn, s: Session = Depends(get_session)):
    _check_status(a.status)
    if not s.get(Job, a.job_id):
        raise HTTPException(404, "job not found")
    row = Application(**a.model_dump())
    s.add(row)
    s.commit()
    s.refresh(row)
    return row


@app.get("/applications")
def list_applications(s: Session = Depends(get_session)):
    rows = s.exec(select(Application).order_by(Application.updated_at.desc())).all()
    return [{"application": a, "job": s.get(Job, a.job_id)} for a in rows]


@app.patch("/applications/{app_id}")
def update_application(app_id: int, p: ApplicationPatch, s: Session = Depends(get_session)):
    row = s.get(Application, app_id)
    if not row:
        raise HTTPException(404, "application not found")
    _check_status(p.status)
    for k, v in p.model_dump(exclude_unset=True).items():
        setattr(row, k, v)
    if p.status == "applied" and not row.applied_on:
        row.applied_on = date.today()
    row.updated_at = utcnow()
    s.add(row)
    s.commit()
    s.refresh(row)
    return row


@app.get("/stats")
def stats(s: Session = Depends(get_session)):
    """Response rates: the numbers that show whether the method works."""
    rows = s.exec(select(Application)).all()
    sent = [a for a in rows if a.status not in ("to review", "preparing")]
    by = {st: sum(a.status == st for a in rows) for st in STATUSES}
    replied = by["interview"] + by["offer"] + by["rejected"]
    return {"total": len(rows), "sent": len(sent), "by_status": by,
            "interview_rate": round(100 * (by["interview"] + by["offer"]) / len(sent), 1) if sent else None,
            "reply_rate": round(100 * replied / len(sent), 1) if sent else None}


# ── Settings ─────────────────────────────────────────────────────────────────
class SettingsIn(BaseModel):
    anthropic_api_key: str = ""
    ai_model: str = drafting.DEFAULT_MODEL
    scan_on_start: bool = True


def _settings(s: Session) -> SettingsIn:
    row = s.get(SettingsRow, 1)
    return SettingsIn(**(row.data if row else {}))


@app.get("/settings")
def get_settings(s: Session = Depends(get_session)):
    st = _settings(s)
    key = st.anthropic_api_key
    return {**st.model_dump(exclude={"anthropic_api_key"}),
            "ai_enabled": bool(key), "api_key_hint": f"...{key[-4:]}" if key else ""}


@app.put("/settings")
def put_settings(new: SettingsIn, keep_key: bool = True, s: Session = Depends(get_session)):
    row = s.get(SettingsRow, 1) or SettingsRow(id=1, data={})
    if keep_key and not new.anthropic_api_key:
        new.anthropic_api_key = row.data.get("anthropic_api_key", "")
    row.data = new.model_dump()
    s.add(row)
    s.commit()
    return get_settings(s)


# ── Watcher: scan careers pages, fill the inbox ──────────────────────────────
MAX_ADS_PER_COMPANY = 15


def _scan_company(c: Company, profile: Profile, s: Session) -> dict:
    c.last_scanned = utcnow()
    try:
        found = watcher.extract_jobs(watcher.fetch(c.careers_url), c.careers_url)
        c.last_error = ""
    except Exception as e:  # network, 403, timeouts
        c.last_error, found = str(e)[:300], []
    known = {j.external_key for j in s.exec(select(Job).where(Job.company_id == c.id)).all()}
    new, fetched = [], 0
    for f in found:
        if f.key in known:
            continue
        ok_title, _ = filters.check(f.title, "", profile.preferences.model_copy(update={"include_keywords": []}))
        ad = ""
        if ok_title and fetched < MAX_ADS_PER_COMPANY:
            try:
                ad = watcher.fetch_ad_text(f.url)
                fetched += 1
            except Exception:
                ad = ""
        job = Job(company_id=c.id, company_name=c.name, title=f.title, url=f.url, ad_text=ad,
                  source="watcher", external_key=f.key, inbox="new" if ok_title else "dismissed")
        res = _assess(job, profile, s)
        new.append({"id": res["job"]["id"], "title": f.title, "fit": res["fit"]["score"],
                    "passes": res["job"]["passes_filters"]})
    c.last_found, c.last_new = len(found), len(new)
    c.zero_runs = 0 if found else c.zero_runs + 1
    s.add(c)
    s.commit()
    return {"company": c.name, "found": len(found), "new": new, "error": c.last_error,
            "hint": ("No jobs found. This page may load jobs with JavaScript or use a search page: "
                     "open it, copy the URL of the job list, or paste jobs by hand.") if not found and not c.last_error else ""}


@app.post("/companies/{company_id}/scan")
def scan_company(company_id: int, s: Session = Depends(get_session)):
    c = s.get(Company, company_id)
    if not c or not c.careers_url:
        raise HTTPException(404, "company not found or no careers URL")
    return _scan_company(c, _profile(s), s)


@app.post("/scan")
def scan_all(s: Session = Depends(get_session)):
    profile = _profile(s)
    cs = s.exec(select(Company).where(Company.watched == True, Company.careers_url != "")).all()  # noqa: E712
    return [_scan_company(c, profile, s) for c in cs]


@app.get("/inbox")
def inbox(s: Session = Depends(get_session)):
    jobs = s.exec(select(Job).where(Job.inbox == "new", Job.passes_filters == True)).all()  # noqa: E712
    out = [{"job": j, "fit": (m.score if (m := _latest_match(s, j.id)) else None)} for j in jobs]
    return sorted(out, key=lambda r: -(r["fit"] or 0))


@app.post("/jobs/{job_id}/dismiss")
def dismiss(job_id: int, s: Session = Depends(get_session)):
    job = s.get(Job, job_id)
    if not job:
        raise HTTPException(404, "job not found")
    job.inbox = "dismissed"
    s.add(job)
    s.commit()
    return {"ok": True}


@app.post("/jobs/{job_id}/track", status_code=201)
def track(job_id: int, s: Session = Depends(get_session)):
    job = s.get(Job, job_id)
    if not job:
        raise HTTPException(404, "job not found")
    existing = s.exec(select(Application).where(Application.job_id == job_id)).first()
    job.inbox = "tracked"
    s.add(job)
    if existing:
        s.commit()
        return existing
    a = Application(job_id=job_id, status="to review", portal_url=job.url)
    s.add(a)
    s.commit()
    s.refresh(a)
    return a


class FromUrlIn(BaseModel):
    url: str
    title: str
    company_name: str = ""
    location: str = ""


@app.post("/jobs/from-url", status_code=201)
def job_from_url(j: FromUrlIn, s: Session = Depends(get_session)):
    try:
        ad = watcher.fetch_ad_text(j.url)
    except Exception as e:
        raise HTTPException(502, f"Couldn't read that page ({e}). Paste the ad text instead.")
    return _assess(Job(title=j.title, company_name=j.company_name, location=j.location, url=j.url, ad_text=ad), _profile(s), s)


@app.patch("/jobs/{job_id}")
def update_job(job_id: int, patch: dict, s: Session = Depends(get_session)):
    job = s.get(Job, job_id)
    if not job:
        raise HTTPException(404, "job not found")
    for k in ("title", "company_name", "location", "url", "ad_text", "cover_letter_text"):
        if k in patch:
            setattr(job, k, str(patch[k]))
    s.add(job)
    s.commit()
    if "ad_text" in patch or "title" in patch:
        return _assess(job, _profile(s), s)
    s.refresh(job)
    return {"job": job.model_dump()}


@app.delete("/jobs/{job_id}", status_code=204)
def delete_job(job_id: int, s: Session = Depends(get_session)):
    job = s.get(Job, job_id)
    if not job:
        raise HTTPException(404, "job not found")
    for m in s.exec(select(Match).where(Match.job_id == job_id)).all():
        s.delete(m)
    for a in s.exec(select(Application).where(Application.job_id == job_id)).all():
        s.delete(a)
    s.delete(job)
    s.commit()


# ── Cover letter draft ───────────────────────────────────────────────────────
@app.post("/jobs/{job_id}/cover-letter/draft")
def draft_cover_letter(job_id: int, use_ai: bool = True, s: Session = Depends(get_session)):
    job = s.get(Job, job_id)
    if not job:
        raise HTTPException(404, "job not found")
    profile, st = _profile(s), _settings(s)
    how = "offline"
    if use_ai and st.anthropic_api_key:
        try:
            text = drafting.ai_draft(profile, job.title, job.company_name, job.ad_text, st.anthropic_api_key, st.ai_model)
            how = "ai"
        except Exception as e:
            text = drafting.offline_draft(profile, job.title, job.company_name, job.ad_text)
            how = f"offline (AI failed: {str(e)[:120]})"
    else:
        text = drafting.offline_draft(profile, job.title, job.company_name, job.ad_text)
    job.cover_letter_text = text
    s.add(job)
    s.commit()
    return {"text": text, "how": how}


# ── Import / export ──────────────────────────────────────────────────────────
@app.post("/import/tracker")
async def import_tracker(file: UploadFile = File(...), s: Session = Depends(get_session)):
    rows = importer.parse_tracker(file.filename or "", await file.read())
    added = 0
    for r in rows:
        job = Job(title=r["title"], company_name=r["company"], url=r["url"], source="import", inbox="tracked",
                  role_type=filters.role_type(r["title"]))
        s.add(job)
        s.commit()
        s.refresh(job)
        s.add(Application(job_id=job.id, status=r["status"], applied_on=r["applied_on"], notes=r["notes"], portal_url=r["url"]))
        added += 1
    s.commit()
    return {"imported": added}


@app.get("/export")
def export_all(s: Session = Depends(get_session)):
    """Everything in one JSON backup (the API key is left out)."""
    row = s.get(ProfileRow, 1)
    dump = lambda model: [x.model_dump(mode="json") for x in s.exec(select(model)).all()]
    return {"app": "werkstudent-copilot", "version": __version__, "exported_at": utcnow().isoformat(),
            "profile": row.data if row else None, "companies": dump(Company), "jobs": dump(Job),
            "matches": dump(Match), "applications": dump(Application)}


@app.post("/import/backup")
async def import_backup(file: UploadFile = File(...), s: Session = Depends(get_session)):
    import json as _json
    try:
        d = _json.loads(await file.read())
        assert d.get("app") == "werkstudent-copilot"
    except Exception:
        raise HTTPException(422, "That file isn't a Werkstudent Copilot backup.")
    for model in (Match, Application, Job, Company):
        for x in s.exec(select(model)).all():
            s.delete(x)
    s.commit()
    if d.get("profile"):
        put_profile(Profile(**d["profile"]), s)
    for model, key in ((Company, "companies"), (Job, "jobs"), (Match, "matches"), (Application, "applications")):
        for item in d.get(key, []):
            s.add(model.model_validate(item))
        s.commit()
    return {"restored": {k: len(d.get(k, [])) for k in ("companies", "jobs", "applications")}}


@app.get("/followups")
def followups(s: Session = Depends(get_session)):
    """Applications whose follow-up date has come, or sent 14+ days ago with no reply."""
    today = date.today()
    out = []
    for a in s.exec(select(Application).where(Application.status == "applied")).all():
        due = a.follow_up_on and a.follow_up_on <= today
        stale = a.applied_on and (today - a.applied_on).days >= 14 and not a.follow_up_on
        if due or stale:
            out.append({"application": a, "job": s.get(Job, a.job_id),
                        "reason": "follow-up date reached" if due else f"no reply for {(today - a.applied_on).days} days"})
    return out


# ── Web interface ────────────────────────────────────────────────────────────
_WEB = Path(__file__).resolve().parent.parent / "web"
if _WEB.is_dir():
    app.mount("/app", StaticFiles(directory=_WEB, html=True), name="web")


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return FileResponse(_WEB / "favicon.svg", media_type="image/svg+xml") if (_WEB / "favicon.svg").exists() else RedirectResponse("/app/")


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/app/")
