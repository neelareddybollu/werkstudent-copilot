"""Import an existing application tracker (Excel .xlsx or .csv).

Columns are matched by name, in English or German, so most trackers work as
they are: company, role / position / title, status, applied on / date,
notes, link / portal URL / website.
"""
from __future__ import annotations

import csv
import io
from datetime import date, datetime

from .models import STATUSES

ALIASES = {
    "company": ["company", "firma", "unternehmen", "employer", "arbeitgeber"],
    "title": ["role / position", "role", "position", "title", "job", "job title", "stelle", "rolle"],
    "status": ["status", "stand"],
    "applied": ["applied on", "applied", "date applied", "date", "datum", "beworben am"],
    "notes": ["notes", "notizen", "comments", "kommentar"],
    "url": ["portal url", "url", "link", "website", "job link"],
}

STATUS_MAP = {
    "applied": "applied", "beworben": "applied", "submitted": "applied", "sent": "applied",
    "rejected": "rejected", "absage": "rejected", "declined": "rejected",
    "interview": "interview", "gespräch": "interview", "invited": "interview",
    "offer": "offer", "angebot": "offer", "accepted": "offer",
    "withdrawn": "withdrawn", "zurückgezogen": "withdrawn",
    "started": "offer", "hired": "offer", "eingestellt": "offer",
    "upcoming": "to review", "to apply": "to review", "planned": "to review", "problem": "to review", "expired": "withdrawn",
}


def _rows(filename: str, content: bytes) -> list[dict]:
    if filename.lower().endswith((".xlsx", ".xlsm")):
        from openpyxl import load_workbook
        ws = load_workbook(io.BytesIO(content), read_only=True, data_only=True).worksheets[0]
        it = ws.iter_rows(values_only=True)
        head = [str(h or "").strip() for h in next(it)]
        return [dict(zip(head, r)) for r in it if any(v not in (None, "") for v in r)]
    text = content.decode("utf-8-sig", errors="replace")
    dialect = csv.Sniffer().sniff(text[:2000], delimiters=",;\t") if text.strip() else csv.excel
    return [r for r in csv.DictReader(io.StringIO(text), dialect=dialect)]


def _pick(row: dict, field: str):
    low = {str(k).strip().lower(): v for k, v in row.items()}
    for name in ALIASES[field]:
        if name in low and low[name] not in (None, ""):
            return low[name]
    return None


def _date(v):
    if v in (None, ""):
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d.%m.%y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def _status(v) -> str:
    s = str(v or "").strip().lower()
    if s in STATUSES:
        return s
    return next((STATUS_MAP[k] for k in STATUS_MAP if k in s), "applied" if s else "to review")


def parse_tracker(filename: str, content: bytes) -> list[dict]:
    """Normalised rows: company, title, status, applied_on, notes, url."""
    out = []
    for r in _rows(filename, content):
        title = _pick(r, "title")
        if not title:
            continue
        out.append({"company": str(_pick(r, "company") or "").strip(), "title": str(title).strip(),
                    "status": _status(_pick(r, "status")), "applied_on": _date(_pick(r, "applied")),
                    "notes": str(_pick(r, "notes") or "").strip(), "url": str(_pick(r, "url") or "").strip()})
    return out
