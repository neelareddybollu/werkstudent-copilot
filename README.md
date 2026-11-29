# Werkstudent Copilot

A free, open-source app for finding Werkstudent, internship and junior jobs in
Germany and preparing a tailored one-page CV and cover letter for each. It runs
locally on your own computer, so your CV and applications stay with you.
**You submit every application yourself** on the company's own form; the app
never applies for you and never automates LinkedIn.

## How to use it

1. **Download:** click **Code → Download ZIP** above and unzip it, or run
   `git clone https://github.com/neelareddybollu/werkstudent-copilot.git`
2. **Install Python 3.11 or newer** from [python.org](https://www.python.org/downloads/)
   (on Windows, tick **"Add python.exe to PATH"**).
3. **Start:** double-click `start.bat` on Windows, or run `bash start.sh` on macOS / Linux / WSL.
   Your browser opens http://127.0.0.1:8000. On Ubuntu or WSL, first run
   `sudo apt install python3-venv python3-pip` if Python says venv is missing.
4. **Set up:** fill in your **Profile** (your CV), add a few **Companies** and press **Scan**.
5. **Apply:** open a job in the **Inbox**, press **Prepare documents**, check the CV and
   cover letter, submit them yourself on the company's site, and mark the job as applied.
6. **Optional:** run `career-ops/setup_career_ops.bat` (or `.sh`) to add
   [career-ops](https://github.com/career-ops-hq/career-ops) for portal scanning and 1-5 job scores.

More detail on each step is below.

## What it does

| Section | What you do there |
| --- | --- |
| **Inbox** | New jobs from your companies' career pages, best fit first. Each shows a keyword fit score, how much German the ad really requires, and what's missing from your profile. Jobs that fail your filters or need more German than you have are left out. |
| **Companies** | The companies you want to work for and their careers page. "Scan" reads the page and adds new jobs. Pages that load jobs with JavaScript can't be read: add those jobs by hand. |
| **Documents** | One click builds a CV and cover letter for the job, as Word and PDF, checked to fit one page. Skills the ad asks for move to the front; nothing is added that you don't have. "Write a first draft" gives you a cover letter to edit. |
| **Tracker** | Status, dates and notes for every application, reply and interview rates, follow-up reminders after 14 days without a reply. Import your old tracker from Excel or CSV. |
| **Profile** | Your CV as data. Every document is built from it. |
| **Settings** | Optional AI drafts with your own Anthropic API key, and backups. |

Documents are cleaned so they look hand-made: no em dashes or arrow symbols, your
name as the file's author, no generator names in the file.

## Install and start

1. Install **Python 3.11 or newer** from [python.org](https://www.python.org/downloads/).
   On Windows, tick **"Add python.exe to PATH"** during setup.
2. Optional, for PDF files: install [LibreOffice](https://www.libreoffice.org/download/). Without it you get Word files only.
3. Start the app:
   - **Windows:** double-click `start.bat`.
   - **macOS / Linux / WSL:** open a terminal in this folder and run `bash start.sh`
     (on Ubuntu or WSL, install `python3-venv` first: `sudo apt install python3-venv`).

The first start takes a minute to set up. Then your browser opens
http://127.0.0.1:8000. Keep the black window open while you use the app; close it
to stop.

## Your data

Everything is stored in the `data` folder next to `start.bat`: the database and
every CV and cover letter, in `data/applications/<job number>/`.

- **Back up** from Settings: one file with your profile, companies, jobs and applications.
- The app only listens on your own computer (`127.0.0.1`), so nobody else on your network can open it.
- If you add an Anthropic API key, it is stored in `data` too, and your profile and the job ad are sent to Anthropic only when you press "Write a first draft".

## First steps

1. **Profile:** fill it in like your CV. Use `**double stars**` to make words bold. Set your German level.
2. **Tracker:** import your old tracker if you have one.
3. **Companies:** add 5 to 10 companies with their careers page URL, then scan.
4. **Inbox:** open a job, check the German requirement and the missing keywords, then "Prepare documents".
5. **Documents:** draft and edit the cover letter, create the files, submit them yourself, and set the status to "applied".

## For developers

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest                                    # 27 tests
uvicorn copilot.api:app --reload                    # API docs at http://127.0.0.1:8000/docs
```

| Folder | Contents |
| --- | --- |
| `backend/copilot/` | API (`api.py`), scoring, German detection, filters, document builder, watcher, importer, drafts |
| `backend/web/` | The interface (plain HTML, CSS and JavaScript, no build step) |
| `backend/tests/` | Tests; network calls are mocked |
| `demo/` | The browser-only demo page |

Settings: `COPILOT_DATA_DIR` (data folder), `COPILOT_DATABASE_URL` (another
database), `COPILOT_SOFFICE` (path to LibreOffice if it isn't found).

## Optional: career-ops for finding and scoring jobs

The `career-ops/` folder sets up [career-ops](https://github.com/career-ops-hq/career-ops) next to this app:
it scans company portals and job boards and gives each job a 1-5 evaluation before you spend time on it.
Werkstudent Copilot then builds the CV and cover letter and tracks the application.
See [career-ops/README.md](career-ops/README.md).

## Licence

MIT, see [LICENSE](LICENSE). career-ops is a separate project under its own MIT licence.
