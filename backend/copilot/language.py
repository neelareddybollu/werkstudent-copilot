"""Detect how much German a job ad requires.

Returns the CEFR level the ad asks for (A1..C2), the phrase that shows it,
and whether the ad itself is written in German. Rules are ordered from the
strongest requirement down; the first match wins. "German is a plus" style
phrases mark German as nice to have, not required.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from typing import Optional

LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]

# (pattern, level). Patterns run on lowercased text with umlauts kept.
_RULES: list[tuple[str, str]] = [
    # explicit CEFR level next to the word German / Deutsch
    (r"(?:deutsch\w*|german)[^.\n]{0,40}?\b(c2)\b", "C2"),
    (r"\b(c2)\b[^.\n]{0,25}(?:deutsch\w*|german)", "C2"),
    (r"(?:deutsch\w*|german)[^.\n]{0,40}?\b(c1)\b", "C1"),
    (r"\b(c1)\b[^.\n]{0,25}(?:deutsch\w*|german)", "C1"),
    (r"(?:deutsch\w*|german)[^.\n]{0,40}?\b(b2)\b", "B2"),
    (r"\b(b2)\b[^.\n]{0,25}(?:deutsch\w*|german)", "B2"),
    (r"(?:deutsch\w*|german)[^.\n]{0,40}?\b(b1)\b", "B1"),
    (r"\b(b1)\b[^.\n]{0,25}(?:deutsch\w*|german)", "B1"),
    # native / fluent / business fluent
    (r"(muttersprach\w*|native)[^.\n]{0,30}(deutsch|german)", "C2"),
    (r"(deutsch|german)[^.\n]{0,30}(muttersprach\w*|native)", "C2"),
    (r"(verhandlungssicher\w*|flie(?:ß|ss)end\w*)[^.\n]{0,40}deutsch", "C1"),
    (r"deutsch\w*[^.\n]{0,30}(verhandlungssicher|flie(?:ß|ss)end)", "C1"),
    (r"(fluent|business[- ]fluent|excellent|very good|proficient)[^.\n]{0,25}german", "C1"),
    (r"german[^.\n]{0,25}(fluent|business[- ]fluent|proficien)", "C1"),
    (r"(sehr gute|exzellente|ausgezeichnete)[^.\n]{0,25}deutsch", "C1"),
    # good
    (r"\bgute[^.\n]{0,25}deutsch", "B2"),
    (r"\bgood[^.\n]{0,20}german", "B2"),
    # basic
    (r"(grundkenntnisse|basiskenntnisse)[^.\n]{0,25}deutsch", "A2"),
    (r"deutsch\w*[^.\n]{0,20}grundkenntnisse", "A2"),
    (r"basic[^.\n]{0,20}german", "A2"),
]

_PLUS = [
    r"(deutsch\w*|german)[^.\n]{0,60}(von vorteil|wünschenswert|wuenschenswert|ein plus|is a plus|a plus|nice to have|an advantage|beneficial|preferred|desirable)",
    r"(von vorteil|is a plus|nice to have|an advantage)[^.\n]{0,40}(deutsch|german)",
]

_GERMAN_MARKERS = {
    "und", "der", "die", "das", "mit", "für", "fuer", "wir", "sie", "ihre", "du", "dein",
    "deine", "bei", "eine", "einen", "auf", "von", "zu", "ist", "sind", "oder", "aufgaben",
    "dich", "uns", "unser", "unsere", "kenntnisse", "erfahrung", "studium",
}
_ENGLISH_MARKERS = {
    "and", "the", "with", "for", "you", "your", "our", "we", "are", "is", "of", "to",
    "in", "experience", "skills", "studies", "tasks",
}


@dataclass
class LanguageCheck:
    required: Optional[str]   # CEFR level the ad requires, None = not stated
    nice_to_have: bool        # German mentioned only as a plus
    evidence: str             # the matching phrase
    ad_language: str          # "de" or "en"

    def to_dict(self) -> dict:
        return asdict(self)


def ad_language(text: str) -> str:
    words = re.findall(r"[a-zäöüß]+", text.lower())
    de = sum(w in _GERMAN_MARKERS for w in words)
    en = sum(w in _ENGLISH_MARKERS for w in words)
    return "de" if de > en else "en"


def detect(text: str) -> LanguageCheck:
    t = text.lower()
    lang = ad_language(text)
    for pat in _PLUS:
        m = re.search(pat, t)
        if m:
            # a plus, unless the same ad also states a hard requirement elsewhere
            hard = _first_rule(t[: m.start()] + " " + t[m.end():])
            if hard:
                return LanguageCheck(hard[0], False, hard[1], lang)
            return LanguageCheck(None, True, _clip(text, m), lang)
    hard = _first_rule(t)
    if hard:
        return LanguageCheck(hard[0], False, hard[1], lang)
    # German-language ad with no stated level: assume working German is expected
    if lang == "de":
        return LanguageCheck("B2", False, "ad is written in German, no level stated", lang)
    return LanguageCheck(None, False, "", lang)


def _first_rule(t: str):
    best = None
    for pat, level in _RULES:
        m = re.search(pat, t)
        if m and (best is None or LEVELS.index(level) > LEVELS.index(best[0])):
            best = (level, t[max(0, m.start() - 10): m.end() + 10].strip())
    return best


def _clip(text: str, m: re.Match) -> str:
    return text[max(0, m.start() - 10): m.end() + 10].strip()


def is_reachable(required: Optional[str], user_level: Optional[str]) -> bool:
    """True if the user's German meets what the ad requires."""
    if required is None:
        return True
    if user_level is None:
        return False
    return LEVELS.index(user_level.upper()) >= LEVELS.index(required)
