"""Role-type detection and the user's include / exclude rules.

Defaults come from Neela's portal_poller.py: student roles only, skip support,
sales, security, antenna and FPGA roles. Every user can change them in their
profile preferences.
"""
from __future__ import annotations

from .models import Preferences

ROLE_TYPES = {
    "werkstudent": ["werkstudent", "working student", "studentische hilfskraft", "student assistant"],
    "internship": ["praktikum", "praktikant", "internship", "intern ", "intern)", "intern,"],
    "thesis": ["masterarbeit", "bachelorarbeit", "abschlussarbeit", "thesis"],
    "graduate": ["absolvent", "berufseinsteiger", "graduate", "entry level", "entry-level", "junior", "trainee"],
}

SENIOR = ["senior", "sr.", "lead ", "principal", "head of", "manager", "director", "architect", "teamleit", "leiter"]

DEFAULT_EXCLUDE = [
    "sales", "vertrieb", "marketing", "support", "helpdesk", "service desk",
    "cybersecurity", "it security", "antenna design", "beamforming", "fpga", "vhdl", "verilog",
]


def role_type(title: str) -> str:
    t = f" {title.lower()} "
    for kind, words in ROLE_TYPES.items():
        if any(w in t for w in words):
            return kind
    return "other"


def check(title: str, ad_text: str, prefs: Preferences) -> tuple[bool, str]:
    """Return (passes, reason). Reason explains a rejection in plain words."""
    t = title.lower()
    kind = role_type(title)
    if kind not in prefs.role_types:
        return False, f"role type '{kind}' not in your preferences"
    if kind != "graduate" and any(s in f" {t} " for s in SENIOR):
        return False, "senior role"
    exclude = prefs.exclude_keywords or DEFAULT_EXCLUDE
    hit = next((w for w in exclude if w.lower() in t), None)
    if hit:
        return False, f"title contains excluded word '{hit}'"
    if prefs.include_keywords:
        text = f"{t} {ad_text.lower()}"
        if not any(w.lower() in text for w in prefs.include_keywords):
            return False, "none of your include keywords appear"
    return True, ""
