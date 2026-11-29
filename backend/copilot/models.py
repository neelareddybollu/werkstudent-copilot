"""Data model.

Two layers:
  * Profile and its parts are Pydantic models: the structured CV a user edits.
    Stored as JSON in the single ProfileRow (Phase 1 is single-user).
  * Company, Job, Match and Application are database tables (SQLModel).
    SQLite in Phase 1; the same models run on PostgreSQL in Phase 2.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

from pydantic import BaseModel, Field as PField
from sqlmodel import JSON, Column, Field, SQLModel


# ── Profile (structured CV) ──────────────────────────────────────────────────
def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Link(BaseModel):
    label: str
    url: str


class HeaderItem(BaseModel):
    """One item in the CV header row, e.g. location or nationality.

    Optional on purpose: date of birth, nationality and gender are common on
    German CVs but never required by the app.
    """
    icon: str = ""
    text: str
    url: Optional[str] = None


class Education(BaseModel):
    title: str
    institution: str = ""
    date: str = ""
    subtitle: str = ""
    coursework: str = ""


class SkillRow(BaseModel):
    label: str
    items: str


class Experience(BaseModel):
    role: str
    employer: str
    tech: str = ""
    date: str = ""
    bullets: list[str] = PField(default_factory=list)  # **bold** allowed
    result_pre: str = ""
    links: list[Link] = PField(default_factory=list)


class Project(BaseModel):
    title: str
    tools: str = ""
    date: str = ""
    bullets: list[str] = PField(default_factory=list)


class Certification(BaseModel):
    title: str
    desc: str = ""


class Preferences(BaseModel):
    """What the user wants to see in their job inbox."""
    role_types: list[str] = PField(default_factory=lambda: ["werkstudent", "internship"])
    include_keywords: list[str] = PField(default_factory=list)
    exclude_keywords: list[str] = PField(default_factory=list)


class Layout(BaseModel):
    line_spacing_scale: float = 1.0


class Profile(BaseModel):
    name: str
    email: str
    phone: str = ""
    location: str = ""
    linkedin: Optional[Link] = None
    github: Optional[Link] = None
    header_extra: list[HeaderItem] = PField(default_factory=list)
    german_level: Optional[str] = None  # CEFR: A1..C2, None = unknown
    education: list[Education] = PField(default_factory=list)
    skills: list[SkillRow] = PField(default_factory=list)
    experience: list[Experience] = PField(default_factory=list)
    projects: list[Project] = PField(default_factory=list)
    certifications: list[Certification] = PField(default_factory=list)
    preferences: Preferences = PField(default_factory=Preferences)
    layout: Layout = PField(default_factory=Layout)

    def plain_text(self) -> str:
        """Everything on the CV as one string, for keyword scoring."""
        parts: list[str] = [self.name]
        for e in self.education:
            parts += [e.title, e.institution, e.subtitle, e.coursework]
        for s in self.skills:
            parts += [s.label, s.items]
        for x in self.experience:
            parts += [x.role, x.employer, x.tech, *x.bullets]
        for p in self.projects:
            parts += [p.title, p.tools, *p.bullets]
        for c in self.certifications:
            parts += [c.title, c.desc]
        return " ".join(t.replace("**", "") for t in parts if t)


# ── Database tables ──────────────────────────────────────────────────────────
class ProfileRow(SQLModel, table=True):
    id: int = Field(default=1, primary_key=True)
    data: dict = Field(sa_column=Column(JSON))
    updated_at: datetime = Field(default_factory=utcnow)


class Company(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    careers_url: str = ""
    notes: str = ""
    watched: bool = True
    created_at: datetime = Field(default_factory=utcnow)
    last_scanned: Optional[datetime] = None
    last_found: int = 0          # postings seen on the page in the last scan
    last_new: int = 0            # of those, new to the app
    last_error: str = ""
    zero_runs: int = 0           # scans in a row that found nothing: the page may have moved


class Job(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    company_id: Optional[int] = Field(default=None, foreign_key="company.id")
    company_name: str = ""
    title: str
    url: str = ""
    location: str = ""
    ad_text: str = ""
    role_type: str = ""                   # werkstudent | internship | graduate | other
    german_required: Optional[str] = None  # CEFR level the ad asks for
    german_evidence: str = ""
    ad_language: str = ""                  # "de" | "en"
    passes_filters: bool = True
    filter_reason: str = ""
    first_seen: datetime = Field(default_factory=utcnow)
    source: str = "manual"       # manual | watcher | import
    external_key: str = Field(default="", index=True)
    inbox: str = "new"           # new | dismissed | tracked
    cover_letter_text: str = ""  # draft, paragraphs separated by blank lines


class Match(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    job_id: int = Field(foreign_key="job.id", index=True)
    score: float
    matched: list = Field(default_factory=list, sa_column=Column(JSON))
    missing: list = Field(default_factory=list, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=utcnow)


class SettingsRow(SQLModel, table=True):
    id: int = Field(default=1, primary_key=True)
    data: dict = Field(default_factory=dict, sa_column=Column(JSON))


STATUSES = ["to review", "preparing", "applied", "interview", "offer", "rejected", "withdrawn"]


class Application(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    job_id: int = Field(foreign_key="job.id", index=True)
    status: str = "to review"
    applied_on: Optional[date] = None
    follow_up_on: Optional[date] = None
    portal_url: str = ""
    cv_file: str = ""
    cover_letter_file: str = ""
    notes: str = ""
    updated_at: datetime = Field(default_factory=utcnow)
