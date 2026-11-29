# career-ops add-on

[career-ops](https://github.com/career-ops-hq/career-ops) (MIT licence, by @santifer and contributors) is an
open-source AI job-search agent. This folder sets it up for **junior / entry-level telecom and networking roles
in Germany** and uses it next to Werkstudent Copilot:

| Task | Tool |
|------|------|
| Find jobs on company portals and job boards (Workday, SuccessFactors, Teamtailor, Eightfold, Phenom, Oracle, Avature, Arbeitsagentur, GermanTechJobs) | career-ops `scan.mjs` + `portals.yml` |
| Decide if a job is worth applying to: A-H report with a 1-5 score, posting still open, dealbreakers | career-ops evaluation (`modes/oferta.md`) in your AI CLI |
| Tailored one-page CV and cover letter, tracker, follow-ups | Werkstudent Copilot (the app in this repository) |

**Neither tool ever submits an application. You do that yourself.**

## Setup

Needs [Node.js 22+](https://nodejs.org) and [Git](https://git-scm.com).

- **Windows:** double-click `setup_career_ops.bat`
- **macOS / Linux:** `./setup_career_ops.sh`

This clones career-ops into `career-ops/app` (not part of this repository) and copies the files from
`templates/` in, without overwriting files you already edited:

| Template | Becomes | What to put in it |
|----------|---------|-------------------|
| `cv.example.md` | `app/cv.md` | Your CV as Markdown |
| `profile.example.yml` | `app/config/profile.yml` | Contact, target roles, dealbreakers |
| `_profile.example.md` | `app/modes/_profile.md` | Your archetypes and scoring rules |
| `_custom.example.md` | `app/modes/_custom.md` | House rules (never submit, etc.) |
| `portals.example.yml` | `app/portals.yml` | Companies and boards to scan (5G, O-RAN, telecom in Germany) |

Then:

```bash
cd career-ops/app
node doctor.mjs            # checks the setup
node scan.mjs --since 2    # finds new jobs, writes data/pipeline.md
claude                     # or another AI CLI; paste a job URL to get the 1-5 evaluation
```

## Score bands we use

| career-ops score | What to do |
|---|---|
| 4.0 - 5.0 | Apply: build the CV and cover letter in Werkstudent Copilot |
| 3.0 - 3.9 | Review it yourself first |
| below 3.0, or a dealbreaker | Skip |

If you are behind a proxy that only allows some hosts, `scan.mjs` may fail with "fetch failed"; it needs direct
access to the career sites.
