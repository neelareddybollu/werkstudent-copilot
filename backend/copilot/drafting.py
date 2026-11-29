"""Cover letter drafts.

Two ways, both producing a starting point the user edits:
  * offline (always): four paragraphs assembled from the profile and the ad's
    matched keywords. Plain and factual; never invents experience.
  * AI (optional): if the user saved their own Anthropic API key in Settings,
    the profile and the ad are sent to the Anthropic API and a draft comes back.
    Nothing is sent anywhere unless a key is set.
"""
from __future__ import annotations

import re

from .hygiene import humanize
from .models import Profile
from .scoring import score_match

DEFAULT_MODEL = "claude-sonnet-5-5"

_RULES = """Rules:
- 4 short paragraphs, about 280 to 340 words in total, plain text, paragraphs separated by one blank line.
- Use only facts from the profile. Never invent experience, numbers, tools or results.
- Mirror the job ad's own terms for skills the profile really shows.
- Specific and direct. No clichés such as "I am writing to express my interest" or "passionate".
- No em dashes, no arrows, no bullet points, no greeting line and no sign-off (the layout adds them).
- English unless the ad is written in German."""


def _strip(s: str) -> str:
    return s.replace("**", "").strip().rstrip(".")


def _cased(keyword: str, text: str) -> str:
    """The keyword as the profile writes it ('5g nr' -> '5G NR')."""
    m = re.search(r"(?<![A-Za-z0-9])" + re.escape(keyword).replace(r"\ ", r"[\s-]+") + r"(?![A-Za-z0-9])", text, re.I)
    return m.group(0) if m else keyword


def _first_person(bullet: str) -> str:
    """'**Automated** test reports' -> 'automated test reports' (for 'I ...')."""
    b = _strip(bullet)
    if not b:
        return b
    b = b[0].lower() + b[1:] if not b[:2].isupper() else b
    first = b.split(" ", 1)[0]
    return ("am " + b) if first.endswith("ing") and len(first) > 4 else b


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def offline_draft(profile: Profile, title: str, company: str, ad_text: str) -> str:
    text = profile.plain_text()
    m = score_match(title + " " + ad_text, text)
    matched = [_cased(k, text) for k in m["matched"] if len(k) > 2][:6]
    company = company or "your company"
    edu = profile.education[0] if profile.education else None
    p1 = f"I am applying for the {title} position at {company}."
    if edu:
        p1 += f" I am studying {edu.title}" + (f" at {edu.institution}" if edu.institution else "")
        if edu.subtitle:
            p1 += f", with a focus on {edu.subtitle.split(':', 1)[-1].strip()}"
        p1 += "."
    if matched:
        p1 += f" Your ad asks for {_join(matched[:3])}, which is the work I already do."
    p2 = ""
    for i, x in enumerate(profile.experience[:2]):
        if not x.bullets:
            continue
        lead = "As" if i == 0 else "Before that, as"
        p2 += f"{' ' if p2 else ''}{lead} {x.role} at {x.employer}, I {_first_person(x.bullets[0])}."
    if not p2:
        p2 = "Through my studies and projects I have built practical experience close to this role."
    proj = profile.projects[0] if profile.projects else None
    p3 = f"In my project {proj.title}, I {_first_person(proj.bullets[0])}." if proj and proj.bullets else ""
    if matched:
        p3 += f"{' ' if p3 else ''}From your ad, I bring {_join(matched)}."
    p4 = (f"I would welcome the chance to contribute to {company} and to discuss how I can help your team. "
          "I am available for an interview at your convenience.")
    return humanize("\n\n".join(p for p in [p1, p2, p3, p4] if p.strip()))


def ai_draft(profile: Profile, title: str, company: str, ad_text: str, api_key: str,
             model: str = DEFAULT_MODEL, timeout: float = 60.0) -> str:
    import httpx
    prompt = (f"Write the body of a cover letter for this job.\n\nJob title: {title}\nCompany: {company}\n\n"
              f"Job ad:\n{ad_text[:8000]}\n\nApplicant profile (JSON):\n{profile.model_dump_json()}\n\n{_RULES}")
    r = httpx.post("https://api.anthropic.com/v1/messages", timeout=timeout,
                   headers={"x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                   json={"model": model, "max_tokens": 1200, "messages": [{"role": "user", "content": prompt}]})
    if r.status_code != 200:
        raise RuntimeError(f"AI draft failed ({r.status_code}): {r.text[:200]}")
    text = "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")
    text = re.sub(r"^\s*(dear[^\n]*|sehr geehrte[^\n]*)\n", "", text.strip(), flags=re.I)
    return humanize(text)
