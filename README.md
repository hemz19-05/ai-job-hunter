# AI Job Hunter

Search live job listings, see how well each one fits your resume, and download a version of your resume tailored to the job you want.

![AI Job Hunter results page, using sample data](screenshot.png)

## Features

- **Resume reader:** upload a PDF or describe your skills, then check and edit the details.
- **Live job search:** search by job title and location, with 10, 20 or 50 jobs per page.
- **Match scores:** each job gets a score from 0 to 100, the reason behind it, and the skills you are missing.
- **Clear job details:** readable descriptions, with salary, job type, required skills and education where the listing gives them.
- **Tailored resumes:** download a PDF rewritten for one job, based on your real experience.
- **Direct links:** go to the job posting itself where a direct link is available.
- **Accounts:** sign in with email or Google, reset a forgotten password, and reopen saved matches.
- **Daily job alerts:** get your 10 best new matches by email.
- **Sample mode:** try the results page with made-up data, with no resume or account.

## Architecture

![AI Job Hunter architecture](architecture.png)

The Streamlit app, the FastAPI routes and the email scheduler share the same Python modules, so the search and scoring logic lives in one place.

## Built with

| Part | Tools |
|---|---|
| Web app | Streamlit |
| API | FastAPI |
| AI | Google Gemini 2.5 Flash |
| Job listings | SerpAPI (Google Jobs), Adzuna |
| Sign-in and database | Supabase (Auth and PostgreSQL) |
| Daily emails | GitHub Actions or APScheduler, Gmail SMTP or Resend |
| PDF | PyPDF2 (reading), ReportLab (writing) |

## Run it on your computer

You need Python 3.10 or newer.

1. Clone this repository and open a terminal in its folder.

2. Create a virtual environment and install the packages.

   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

   On Mac or Linux, activate it with `source .venv/bin/activate`.

3. Create a file named `.env` in the same folder. Never commit this file.

   ```
   GEMINI_API_KEY=
   SERPAPI_API_KEY=
   ADZUNA_APP_ID=
   ADZUNA_APP_KEY=
   SUPABASE_URL=
   SUPABASE_SERVICE_KEY=
   RESEND_API_KEY=
   ```

4. Start the app.

   ```
   streamlit run streamlit_app.py
   ```

   It opens at http://localhost:8501. Click **See sample results** to view the results page without any keys.

### What each key is for

| Key | Needed for |
|---|---|
| `GEMINI_API_KEY` | Reading resumes, scoring jobs, tailoring resumes |
| `SERPAPI_API_KEY` | Job search |
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | Extra listings in the countries Adzuna covers |
| `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` | Accounts, saved matches, job alerts |
| `RESEND_API_KEY` | Daily emails through Resend |
| `SMTP_USER`, `SMTP_PASSWORD` | Daily emails through Gmail instead (use an app password) |

Optional settings: `RESEND_FROM` (sender address), `DIGEST_HOUR` (default 8), `DIGEST_TIMEZONE` (default Asia/Kuala_Lumpur) and `APP_URL` (the app's public address, if it runs behind a proxy). Set `ACCESS_CODE` to make the app invite only: visitors need the code, or a link ending in `?invite=CODE`.

### Set up accounts

1. Create a Supabase project and run `supabase_setup.sql` in its SQL Editor.
2. Under **Authentication > URL Configuration**, set the Site URL to `http://localhost:8501` and add `http://localhost:8501/**` as a redirect URL.
3. For Google sign-in, create a web OAuth client in Google Cloud, then add its ID and secret under Supabase's Google provider. The Google button appears once the provider is on.

### Send daily job alerts

```
python email_scheduler.py          # sends every day, keep it running
python email_scheduler.py --now    # sends once now, for testing
```

To email other people, set `SMTP_USER` and `SMTP_PASSWORD` to a Gmail address and its app password. Without them the app uses Resend, whose test sender only delivers to your own Resend account address until you verify a domain and set `RESEND_FROM`.

To send without your computer, `.github/workflows/daily-digest.yml` runs the same job every day on GitHub. Add the keys above as repository secrets under **Settings > Secrets and variables > Actions**. Keep names, emails and searches out of any extra logging, because the logs of a public repository are public.

### Run the API

```
uvicorn app:app --reload
```

The interactive API docs are at http://localhost:8000/docs.

## Project structure

| File | What it does |
|---|---|
| `streamlit_app.py` | The web app |
| `app.py` | FastAPI routes |
| `email_scheduler.py` | Daily job alert emails |
| `resume_parser.py` | Turns a resume PDF or text into a profile |
| `job_parser.py` | Searches for jobs and cleans up the listings |
| `match_ranker.py` | Scores jobs against a resume |
| `resume_generator.py` | Writes tailored resumes and builds the PDF |
| `auth_flow.py` | Google sign-in and password reset |
| `database.py` | Reads and writes Supabase data |
| `schema.py` | Shared data models |
| `sample_data.py` | Made-up data for sample mode |

## Good to know

- Match scores and tailored resumes are written by AI. Check a tailored resume before you send it.
- Job postings can close at any time, so a link may lead to an expired listing.
