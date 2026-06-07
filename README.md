# FWC TalentFlow AI

A local-first recruitment platform built with **Python (FastAPI)** and **Ollama**. Recruiters upload resumes in bulk, a local LLM extracts structured candidate data, scores applicants against an active job description, and candidates complete video-style interviews that Ollama analyzes for sentiment and confidence.

No cloud API keys are required — inference runs on your machine via [Ollama](https://ollama.com).

---

## Table of contents

- [Features](#features)
- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Quick start](#quick-start)
- [Ollama setup](#ollama-setup)
- [Demo accounts](#demo-accounts)
- [User roles & workflows](#user-roles--workflows)
- [Configuration](#configuration)
- [Security](#security)
- [Project structure](#project-structure)
- [API endpoints](#api-endpoints)
- [Testing](#testing)
- [Troubleshooting](#troubleshooting)
- [Production notes](#production-notes)

---

## Features

| Area | Capability |
|------|------------|
| **Resume screening** | Bulk upload PDF, DOCX, or TXT; Ollama JSON extraction with regex fallback |
| **JD matching** | Configurable skill/experience scoring; auto shortlist/reject thresholds |
| **Recruiter workspace** | Leaderboard, search, skill match badges, status updates, JD editor |
| **Video interviews** | Webcam + mic recording, speech-to-text (Chrome/Edge), per-question clips |
| **Interview analysis** | Ollama sentiment, confidence, speech-rate estimate, summary |
| **Onboarding** | Checklist unlocks when recruiter marks candidate **Hired** |
| **Analytics** | Status breakdown, JD skill coverage, server-side CSV export |
| **Admin** | Threshold sliders, Ollama status, database reset |
| **Auth** | Role-based sessions (recruiter / candidate / admin), CSRF on all POSTs |

---

## Architecture

```
Browser (Jinja2 + vanilla JS)
        │
        ▼
   FastAPI (app/main.py)
        │
        ├── Session auth + CSRF
        ├── JSON store (data/store.json)
        │
        ├── services/resume_parser.py ──► Ollama /api/chat (JSON)
        ├── services/ollama.py        ──► Interview analysis
        ├── services/screening.py     ──► JD scoring (local rules)
        └── services/text_extract.py  ──► pypdf, python-docx
```

**Persistence:** Single JSON file (`data/store.json`) with atomic writes and a thread lock. Created automatically on first run from seed data in `app/seed_data.py`.

**LLM fallback:** If Ollama is offline or the model is missing, resume parsing and interview analysis fall back to heuristics — the app remains usable.

---

## Prerequisites

- **Python 3.11+**
- **Ollama** (optional but recommended for LLM features)
- Modern browser with camera/mic for candidate interviews (Chrome or Edge recommended for speech-to-text)

---

## Quick start

```powershell
# Clone and enter project
cd FWC

# Create virtual environment
python -m venv .venv
.venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Start the app (auto-reload on code changes)
python run.py
```

Open **http://localhost:8000** and sign in with a [demo account](#demo-accounts).

On first startup the app attempts to start Ollama and pull `llama3.2` in the background. This does not block the web server.

---

## Ollama setup

### Windows (recommended)

```powershell
# Install via winget
winget install Ollama.Ollama

# Or use the bundled script
powershell -ExecutionPolicy Bypass -File scripts\setup_ollama.ps1
```

### Manual

```bash
ollama serve          # start API (often auto-starts on Windows)
ollama pull llama3.2  # download model (~2 GB, one-time)
ollama list           # verify
```

Verify from the app: **Admin panel → Ollama LLM Status**, or:

```bash
curl http://localhost:11434/api/tags
curl http://localhost:8000/api/ollama/status
```

---

## Demo accounts

| Role | Email | Password |
|------|-------|----------|
| Recruiter | `sarah.jenkins@fwc-solutions.com` | `recruiter123` |
| Recruiter | `marcus.lee@fwc-solutions.com` | `recruiter123` |
| Candidate | `alex.rivera@gmail.com` | `candidate123` |
| Candidate | `emily.watson@gmail.com` | `candidate123` |
| Admin | `admin.ops@fwc-solutions.com` | `admin123` |

> Demo passwords are shown on the login page for convenience. **Change or remove demo auth before any production deployment.**

---

## User roles & workflows

### Recruiter

1. Sign in → **Recruiter Workspace**
2. Upload resumes (multi-file) — parsed and scored against the active JD
3. Review leaderboard; click a candidate for skill match and interview analysis
4. Update status: `Shortlisted` → `Interviewed` → `Hired` / `Rejected`
5. **Talent Analytics** — funnel metrics and CSV export
6. Edit job profile (title, skills, experience, description)

### Candidate

1. Sign in → **Candidate Console**
2. Record answers per interview question (camera + optional speech-to-text)
3. Submit for Ollama analysis
4. If status is **Hired**, complete the onboarding checklist

### Admin

1. Adjust **Min Match**, **Shortlist**, and **Interview prep (seconds)** thresholds
2. Monitor Ollama connectivity and available models
3. **Reset database** — restores seed candidates and signs out all sessions

### Switch account

Use **Switch Account** in the sidebar. You must enter the target account password — credentials are never embedded in page HTML.

---

## Configuration

Environment variables (all optional):

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama HTTP API base URL |
| `OLLAMA_MODEL` | `llama3.2` | Model for resume parsing and interview analysis |
| `OLLAMA_TIMEOUT` | `120` | Ollama request timeout (seconds) |
| `FWC_SECRET_KEY` | dev default | Flask/Starlette session signing key — **set in production** |
| `FWC_MAX_UPLOAD_BYTES` | `5242880` (5 MB) | Maximum resume upload size |
| `FWC_MIN_RESUME_BYTES` | `20` | Minimum file size and extracted text length |

Example (PowerShell):

```powershell
$env:FWC_SECRET_KEY = "your-long-random-secret"
$env:OLLAMA_MODEL = "llama3.2"
python run.py
```

---

## Security

| Control | Implementation |
|---------|----------------|
| Authentication | Server-side sessions; role checked on every protected route |
| CSRF | Token on all POST forms; validated server-side |
| Status updates | Whitelist: `Screened`, `Shortlisted`, `Interviewed`, `Hired`, `Rejected` |
| Upload validation | Extension, size, and minimum content checks |
| Account switch | Requires password; no hidden credentials in sidebar |
| DB reset | Increments `store_revision`; invalidates existing sessions |
| Storage | Atomic JSON writes with file lock |

**Not production-hardened:** plaintext demo passwords, no rate limiting, no HTTPS, single-file JSON database. See [Production notes](#production-notes).

---

## Project structure

```
FWC/
├── app/
│   ├── main.py              # FastAPI routes, auth, page handlers
│   ├── config.py            # Environment settings
│   ├── csrf.py              # CSRF token helpers
│   ├── seed_data.py         # Demo users, candidates, JD, interview questions
│   ├── storage.py           # JSON persistence (atomic save + lock)
│   ├── services/
│   │   ├── ollama.py        # Ollama chat client + interview analysis
│   │   ├── ollama_manager.py# Auto-start Ollama, pull model
│   │   ├── resume_parser.py # LLM + fallback resume extraction
│   │   ├── screening.py     # JD scoring and candidate building
│   │   └── text_extract.py  # PDF/DOCX/TXT text extraction
│   ├── templates/           # Jinja2 HTML (login, recruiter, candidate, admin, analytics)
│   └── static/
│       ├── css/style.css
│       └── js/              # interview, recruiter, admin, demo-login
├── data/
│   ├── store.json           # Runtime DB (gitignored, auto-created)
│   └── samples/             # Sample resume for testing
├── scripts/
│   ├── test_features.py     # End-to-end HTTP tests
│   ├── test_extra.py        # Additional edge-case tests
│   ├── test_qa_audit.py     # Security/validation audit
│   ├── http_helpers.py      # CSRF extraction for tests
│   └── setup_ollama.ps1     # Windows Ollama installer helper
├── run.py                   # Uvicorn entry point
├── requirements.txt
└── README.md
```

---

## API endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/` | — | Login page |
| `POST` | `/login` | — | Authenticate |
| `POST` | `/logout` | session | Sign out |
| `GET` | `/recruiter` | recruiter | Screening dashboard |
| `POST` | `/recruiter/upload` | recruiter | Bulk resume upload |
| `POST` | `/recruiter/jd` | recruiter | Save job profile |
| `POST` | `/recruiter/candidate/{id}/status` | recruiter | Update candidate status |
| `GET` | `/analytics` | recruiter | Analytics dashboard |
| `GET` | `/analytics/export.csv` | recruiter | Download candidates CSV |
| `GET` | `/candidate` | candidate | Interview portal |
| `POST` | `/candidate/interview` | candidate | Submit interview |
| `POST` | `/candidate/onboarding/toggle` | candidate | Toggle onboarding task |
| `GET` | `/admin` | admin | Admin panel |
| `POST` | `/admin/config` | admin | Save thresholds |
| `POST` | `/admin/reset` | admin | Reset database |
| `GET` | `/switch-account` | session | Switch account form |
| `POST` | `/switch-user` | session | Switch account (password required) |
| `GET` | `/api/ollama/status` | — | Ollama connectivity JSON |

---

## Testing

Start the server, then:

```powershell
.venv\Scripts\python scripts\test_features.py   # Core flows (23 checks)
.venv\Scripts\python scripts\test_extra.py        # Edge cases
.venv\Scripts\python scripts\test_qa_audit.py     # Security audit
```

Sample resume for manual upload: `data/samples/jennifer-miller.txt`

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `ERR_CONNECTION_REFUSED` on :8000 | Run `python run.py`; check nothing else holds port 8000 |
| Ollama offline in UI | Run `ollama serve` and `ollama pull llama3.2` |
| Resumes show `parsedBy: fallback` | Ollama not reachable — start Ollama or check `OLLAMA_BASE_URL` |
| Blank login / 500 error | Restart server; check terminal for traceback |
| Speech-to-text missing | Use Chrome/Edge; type answers manually if unavailable |
| Upload rejected | File must be .txt/.pdf/.docx, ≥ 20 bytes, ≤ 5 MB |
| Signed out after admin reset | Expected — `store_revision` invalidates old sessions |

---

## Production notes

Before deploying beyond local demo use:

1. Set `FWC_SECRET_KEY` to a long random value
2. Replace demo user authentication with a real identity provider or hashed passwords
3. Move persistence to PostgreSQL or similar
4. Enable HTTPS and secure cookie flags
5. Add rate limiting and structured logging
6. Run Ollama on dedicated hardware with appropriate resource limits

---

## License

Internal / demo project — FWC Solutions.
