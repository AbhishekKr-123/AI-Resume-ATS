# AI Resume ATS

AI Resume ATS is a full-stack resume analysis application that compares a PDF
or DOCX resume with a job description. It produces a deterministic ATS
alignment score, identifies matched and missing requirements, and can generate
optional evidence-grounded recommendations with Groq.

The application consists of:

- a **Streamlit frontend** with a public landing page and authenticated
  Dashboard, Analyze Resume, Analysis History, and Profile views;
- a **FastAPI backend** for document validation, extraction, scoring,
  authentication, persistence, and optional AI feedback;
- a **local fine-tuned sentence-transformer model** for semantic similarity;
- **Supabase Auth and PostgreSQL** for Google sign-in, user profiles, analysis
  history, and row-level security.

> The ATS score is an alignment indicator. It is not a hiring probability, a
> guarantee of selection, or a substitute for human review.

## Features

- Google-only sign-in with OAuth, PKCE, state validation, secure cookies, token
  refresh, and logout.
- PDF and DOCX validation with bounded in-memory processing.
- Five-part deterministic ATS scoring:

  | Component | Weight |
  |---|---:|
  | Semantic similarity | 35% |
  | Technical skills | 25% |
  | Keywords | 15% |
  | Experience relevance | 15% |
  | Formatting and completeness | 10% |

- Matched and missing skills and keywords.
- Section-level semantic evidence and improvement areas.
- Optional structured Groq feedback with strengths, recommendations, project
  ideas, and a prioritized action plan.
- Dashboard metrics, score history, and latest component breakdown.
- Paginated analysis history with details and deletion.
- Editable personal and developer profile.
- Supabase row-level security for user-owned data.
- Responsive Light Dashboard interface with one custom sidebar navigation.

## Architecture

```text
AI-Resume-ATS/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI app and endpoints
│   │   ├── auth_routes.py          # Google OAuth and browser sessions
│   │   ├── session_service.py      # Opaque server-side sessions
│   │   ├── ingestion.py            # PDF/DOCX validation and extraction
│   │   ├── model_service.py        # Local model lifecycle
│   │   ├── feedback_service.py     # Structured Groq feedback
│   │   ├── database_service.py     # Supabase profile/history operations
│   │   └── scoring/                # Five deterministic scorers
│   └── sql/
│       ├── 001_create_analyses_table.sql
│       └── 002_create_profiles_table.sql
├── frontend/
│   ├── app.py                      # Streamlit entry point and router
│   ├── pages/                      # Page-level renderers
│   ├── components/                 # Shared UI components
│   ├── services/                   # Frontend application operations
│   ├── utils/                      # Validation, formatting, state, assets
│   ├── styles/main.css
│   ├── api_client.py
│   └── auth.py
├── models/finetuned-bert/          # Required local semantic model
├── tests/
├── .streamlit/config.toml          # Disables Streamlit's generated page nav
├── .env.example
└── requirements.txt
```

Files in `frontend/pages/` are imported page renderers, not independent
Streamlit entry points. Routing remains centralized in `frontend/app.py` and
uses the `page` query parameter. Streamlit's automatically generated multipage
navigation is disabled so only the custom AI Resume ATS sidebar is shown.

## Prerequisites

- Python with support for the pinned packages in `requirements.txt`
- A Supabase project with Google authentication enabled
- The model artifact at `models/finetuned-bert/`
- A Groq API key and model ID only if AI feedback is required

The backend deliberately loads only the local model artifact and does not
silently fall back to a remote or different model.

## Local setup

The commands below use PowerShell from the repository root.

### 1. Create and activate a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 2. Configure environment variables

```powershell
Copy-Item .env.example .env
```

At minimum, configure:

```dotenv
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_PUBLISHABLE_KEY=sb_publishable_...
API_BASE_URL=http://127.0.0.1:8000

FRONTEND_REDIRECT_URL=http://localhost:8501
AUTH_PUBLIC_URL=http://localhost:8000
AUTH_ALLOWED_REDIRECT_URLS=http://localhost:8501
AUTH_COOKIE_SECURE=false
```

For optional AI feedback:

```dotenv
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=your_available_model_id
GROQ_TIMEOUT_SECONDS=20
```

`SUPABASE_PUBLISHABLE_KEY` must be a publishable key (or legacy anon key), never
a key beginning with `sb_secret_`. Secrets must not be placed in frontend code
or browser-visible configuration.

The backend loads the project-root `.env` file automatically. See
[`.env.example`](.env.example) for upload limits, authentication session
lifetimes, rate limits, scoring weights, and all other supported settings.

### 3. Create the Supabase tables

Open the Supabase SQL Editor and run these migrations in order:

1. [`backend/sql/001_create_analyses_table.sql`](backend/sql/001_create_analyses_table.sql)
2. [`backend/sql/002_create_profiles_table.sql`](backend/sql/002_create_profiles_table.sql)

The migrations enable row-level security. Analysis and profile records remain
scoped to `auth.uid()`.

### 4. Configure Google OAuth

Enable Google in **Supabase Dashboard → Authentication → Providers**.

Add this exact local callback URL under **Authentication → URL
Configuration → Redirect URLs**:

```text
http://localhost:8000/auth/google/callback
```

Keep browser-facing hosts consistent. Do not mix `localhost` and `127.0.0.1`
for OAuth and cookie URLs because browser cookies are hostname-scoped.

The Google client secret belongs in Google Cloud/Supabase configuration, not in
this repository.

### 5. Start the backend

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

The local model is loaded once during application startup. Readiness is
available at:

```text
http://127.0.0.1:8000/health/ready
```

### 6. Start the frontend

In a second PowerShell window:

```powershell
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py
```

Open:

```text
http://localhost:8501
```

## Using the application

1. Select **Continue with Google** on the public landing page.
2. From **Dashboard**, review saved-analysis metrics and recent scores.
3. Open **Analyze Resume**.
4. Upload a PDF or DOCX resume and paste the target job description.
5. Select **Analyze Resume** for deterministic scoring, or **Generate AI
   feedback** for scoring plus optional Groq recommendations.
6. Review component scores, matched and missing requirements, semantic
   evidence, improvement areas, and the action plan.
7. Use **Analysis History** to revisit or delete saved results.
8. Use **Profile** to save a display name and optional LinkedIn, GitHub,
   LeetCode, and portfolio URLs.

Authenticated analyses are saved to Supabase. The original resume document,
complete extracted resume text, and complete job description are not stored in
analysis history.

## Scoring

The final score is:

```text
sum(component score × component weight / 100)
```

Default weights are configured with:

```dotenv
SEMANTIC_WEIGHT=35
TECHNICAL_SKILLS_WEIGHT=25
KEYWORDS_WEIGHT=15
EXPERIENCE_RELEVANCE_WEIGHT=15
FORMATTING_COMPLETENESS_WEIGHT=10
```

Weights must be non-negative and total 100.

- **Semantic similarity** compares section-aware resume and job-description
  chunks using the local fine-tuned model.
- **Technical skills** measures required and preferred skill coverage.
- **Keywords** measures filtered, weighted job-description term coverage.
- **Experience relevance** evaluates work/project alignment and explicit
  duration evidence where applicable.
- **Formatting and completeness** checks contact information, standard
  sections, work/project evidence, and readability.

## API

Interactive OpenAPI documentation is available while the backend is running:

```text
http://127.0.0.1:8000/docs
```

### Health

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health/live` | Process liveness |
| `GET` | `/health/ready` | Model readiness and embedding dimension |

### Authentication

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/auth/google/start` | Start Google OAuth |
| `GET` | `/auth/google/callback` | Validate and complete OAuth |
| `GET` | `/auth/session` | Restore an opaque browser session |
| `POST` | `/auth/logout` | End the browser session |

### Resume processing

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/resumes/extract` | Validate and extract a PDF/DOCX |
| `POST` | `/resumes/analyze` | Run deterministic ATS analysis |
| `POST` | `/resumes/feedback` | Analyze and generate Groq feedback |
| `POST` | `/job-descriptions/preprocess` | Normalize job-description text |

Resume endpoints accept the original PDF or DOCX bytes as the raw request body,
not multipart form data.

Required headers:

- `Content-Type`: `application/pdf` or
  `application/vnd.openxmlformats-officedocument.wordprocessingml.document`
- `X-Upload-Filename-Base64`: URL-safe Base64 encoded UTF-8 filename
- `X-Job-Description-Base64`: URL-safe Base64 encoded UTF-8 job description
  for analysis and feedback

Legacy plaintext filename and job-description headers remain accepted for
ASCII-only API clients. The encoded headers are preferred.

If authentication is supplied, analysis and feedback results are persisted and
the response includes `analysis_id`. The backend API can process an analysis
without authentication, but the current Streamlit user experience requires
Google sign-in.

### Profile and history

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/profile` | Load the authenticated user's profile |
| `PUT` | `/profile` | Create or update the profile |
| `GET` | `/analyses?limit=20&offset=0` | List saved analyses |
| `GET` | `/analyses/{analysis_id}` | Load one saved analysis |
| `DELETE` | `/analyses/{analysis_id}` | Delete one saved analysis |

These endpoints require an authenticated Supabase user. The API derives the
user identity from the verified token/session and never trusts a client-supplied
user ID.

Error payloads use the following shape:

```json
{
  "error": {
    "code": "document_limit_exceeded",
    "message": "The PDF exceeds the configured page limit."
  }
}
```

## AI feedback

`POST /resumes/feedback` runs the unchanged deterministic analysis before
requesting Groq feedback. Only derived scoring evidence is sent to Groq,
including scores, matched or missing requirements, section labels, and
controlled evidence. The original document and complete resume/job-description
text are not sent to Groq.

The structured response includes:

- `overall_feedback`
- `strengths`
- `missing_skills_feedback`
- `resume_improvements`
- `project_recommendations`
- `action_plan`

Groq output is validated before being returned. Unsupported claims, invented
missing skills, and recommendations outside the available evidence are
rejected. Deterministic analysis remains available when Groq is not configured.

## Security and privacy

- OAuth uses PKCE, application state, a short-lived transaction cookie, and
  approved redirect destinations.
- Browser sessions use an opaque `HttpOnly` cookie. Google refresh tokens are
  retained only in FastAPI's process-local session store.
- Expiring Supabase access tokens are refreshed under a per-session lock.
- Resume bodies are bounded before parsing and validated by MIME type, file
  signature, extension, PDF limits, and DOCX archive limits.
- Uploaded files are processed in memory by application code and are not stored
  by the application.
- Supabase RLS restricts profile and analysis rows to their owner.
- Analysis and feedback endpoints have a configurable process-local rate limit.
- Frontend errors are mapped to safe messages, and resume/job-description input
  is not rendered as unsafe HTML.

The built-in OAuth/session and rate-limit stores are process-local. Run one
FastAPI worker for the current architecture. Multiple workers or instances
require shared session, PKCE, refresh-lock, and rate-limit infrastructure.

Production requires HTTPS, `AUTH_COOKIE_SECURE=true`, approved same-origin
redirects, and proxy/server logging policies that avoid recording authentication
query strings, cookies, request headers, or document bodies.

## Tests

Run the complete test suite:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Compile the Python source:

```powershell
.\.venv\Scripts\python.exe -m compileall -q backend frontend tests
```

Check patches for whitespace errors:

```powershell
git diff --check
```
