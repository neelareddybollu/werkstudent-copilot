"""Portal watcher: read a company's careers page and list the jobs on it.

General version of the extractors in Neela's portal_poller.py. Works on pages
that put job links or JobPosting data in their HTML (Teamtailor, SuccessFactors,
Oracle HCM, Personio, most plain career pages). Pages that load jobs only with
JavaScript come back empty: the watcher reports that so the user can paste
those jobs by hand. It only reads; it never logs in or applies.
"""
from __future__ import annotations

import html as _html
import json
import re
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) WerkstudentCopilot/0.2 (personal job search)"


@dataclass
class FoundJob:
    key: str      # stable id for de-duplication
    title: str
    url: str


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def _key(url: str) -> str:
    m = re.search(r"(\d{5,})", url)
    return m.group(1) if m else urlparse(url).path.rstrip("/")[-60:] or url


def _ld_json(html: str, base: str) -> list[FoundJob]:
    out = []
    for block in re.finditer(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html, re.S | re.I):
        try:
            data = json.loads(block.group(1))
        except Exception:
            continue
        items = data if isinstance(data, list) else data.get("@graph", [data]) if isinstance(data, dict) else []
        for it in items:
            if isinstance(it, dict) and it.get("@type") == "JobPosting" and it.get("title"):
                url = urljoin(base, str(it.get("url") or base))
                out.append(FoundJob(_key(url), _clean(str(it["title"])), url))
    return out


JOB_PATH = re.compile(r"/(job|jobs|careers?|position|positions|stellen|stellenangebote|vacanc\w*|openings?|karriere)/[^\"'>\s]{3,}", re.I)
NOT_A_JOB = re.compile(r"^(jobs?|careers?|karriere|stellenangebote|all jobs|alle jobs|search|suche|apply|bewerben|more|mehr|login|anmelden)$", re.I)


def _anchors(html: str, base: str) -> list[FoundJob]:
    out = []
    for m in re.finditer(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html, re.S | re.I):
        href, text = m.group(1), _clean(m.group(2))
        url = urljoin(base, _html.unescape(href))
        if not (8 <= len(text) <= 140) or NOT_A_JOB.match(text):
            continue
        if not JOB_PATH.search(urlparse(url).path + "/"):
            continue
        if urlparse(url).netloc and urlparse(base).netloc and \
                urlparse(url).netloc.split(".")[-2:] != urlparse(base).netloc.split(".")[-2:]:
            continue  # external link, not this company's job
        out.append(FoundJob(_key(url), text, url))
    return out


def extract_jobs(html: str, base_url: str) -> list[FoundJob]:
    """All job postings found in a careers page, de-duplicated by key."""
    seen, jobs = set(), []
    for j in _ld_json(html, base_url) + _anchors(html, base_url):
        if j.key not in seen:
            seen.add(j.key)
            jobs.append(j)
    return jobs


def fetch(url: str, timeout: float = 20.0) -> str:
    import httpx
    with httpx.Client(follow_redirects=True, timeout=timeout,
                      headers={"User-Agent": USER_AGENT, "Accept-Language": "en,de;q=0.8"}) as c:
        r = c.get(url)
        r.raise_for_status()
        return r.text


def fetch_ad_text(url: str) -> str:
    """Plain text of a single job ad page, for scoring."""
    page = fetch(url)
    for block in re.finditer(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            data = json.loads(block.group(1))
        except Exception:
            continue
        items = data if isinstance(data, list) else [data]
        for it in items:
            if isinstance(it, dict) and it.get("@type") == "JobPosting" and it.get("description"):
                return _clean(str(it["description"]))
    page = re.sub(r"<(script|style|nav|header|footer)\b.*?</\1>", " ", page, flags=re.S | re.I)
    return _clean(page)[:20000]
