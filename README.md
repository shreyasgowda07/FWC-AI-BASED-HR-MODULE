# FWC TalentFlow AI

A local-first recruitment platform built with **Python (FastAPI)** and **Ollama**. Recruiters upload resumes in bulk, a local LLM extracts structured candidate data, scores applicants against an active job description, and candidates complete video-style interviews that Ollama analyzes for sentiment and confidence.

No cloud API keys are required — inference runs on your machine via [Ollama](https://ollama.com).

**[Watch the narrated demo video](#demo-video)** (~60 s) — recruiter, candidate, and admin walkthrough.

---

## Table of contents

- [Features](#features)
- [Architecture](#architecture)
  - [System overview](#system-overview)
  - [Authentication & login flow](#authentication--login-flow)
  - [Role-based access](#role-based-access)
  - [Recruitment pipeline](#recruitment-pipeline)
- [Prerequisites](#prerequisites)
- [Quick start](#quick-start)
- [Ollama setup](#ollama-setup)
- [Demo accounts & logins](#demo-accounts--logins)
- [User roles & workflows](#user-roles--workflows)
- [Configuration](#configuration)
- [Security](#security)
- [Project structure](#project-structure)
- [API endpoints](#api-endpoints)
- [Testing](#testing)
- [Demo video](#demo-video)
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

### System overview

```mermaid
flowchart TB
    subgraph Client["Browser"]
        UI["Jinja2 pages + vanilla JS"]
        CAM["Webcam / mic / Speech API"]
    end

    subgraph App["FastAPI — app/main.py"]
        AUTH["Session auth + CSRF"]
        ROUTES["Role routes"]
        AUTH --> ROUTES
    end

    subgraph Services["app/services/"]
        PARSE["resume_parser.py"]
        SCREEN["screening.py"]
        EXTRACT["text_extract.py"]
        OLLAMA_CLIENT["ollama.py"]
        OLLAMA_MGR["ollama_manager.py"]
    end

    subgraph Storage["Persistence"]
        JSON[("data/store.json")]
    end

    subgraph External["Local services"]
        OLLAMA["Ollama :11434\nllama3.2"]
    end

    UI --> AUTH
    CAM --> UI
    ROUTES --> PARSE
    ROUTES --> SCREEN
    ROUTES --> OLLAMA_CLIENT
    ROUTES --> JSON
    PARSE --> EXTRACT
    PARSE --> OLLAMA_CLIENT
    SCREEN --> JSON
    OLLAMA_MGR -.->|bootstrap on startup| OLLAMA
    OLLAMA_CLIENT <-->|/api/chat JSON| OLLAMA
    PARSE -.->|fallback regex| PARSE
    OLLAMA_CLIENT -.->|fallback heuristics| OLLAMA_CLIENT
```

**Persistence:** Single JSON file (`data/store.json`) with atomic writes and a thread lock. Created automatically on first run from seed data in `app/seed_data.py`.

**LLM fallback:** If Ollama is offline or the model is missing, resume parsing and interview analysis fall back to heuristics — the app remains usable.

---

### Authentication & login flow

```mermaid
sequenceDiagram
    actor User
    participant Browser
    participant FastAPI
    participant Session
    participant Store as store.json

    User->>Browser: Open /
    Browser->>FastAPI: GET /
    FastAPI->>Session: Issue CSRF token
    FastAPI-->>Browser: Login page

    User->>Browser: Email + password + role
    Browser->>FastAPI: POST /login (+ csrf_token)
    FastAPI->>FastAPI: Validate credentials & role match
    alt Invalid credentials or role mismatch
        FastAPI-->>Browser: 401 login page + error
    else Success
        FastAPI->>Session: user + store_revision
        FastAPI-->>Browser: 303 redirect by role
        Note over Browser: recruiter → /recruiter<br/>candidate → /candidate<br/>admin → /admin
    end

    User->>Browser: Switch Account (sidebar)
    Browser->>FastAPI: GET /switch-account
    User->>Browser: Target email + password
    Browser->>FastAPI: POST /switch-user (+ csrf_token)
    alt Wrong password
        FastAPI-->>Browser: /switch-account?error=...
    else Valid
        FastAPI->>Session: Replace user session
        FastAPI-->>Browser: Redirect to new role home
    end

    User->>Browser: Log out
    Browser->>FastAPI: POST /logout (+ csrf_token)
    FastAPI->>Session: Clear session
    FastAPI-->>Browser: Redirect /
```

---

### Role-based access

Each session carries one role. Protected routes redirect unauthorized users to login or their own home page.

```mermaid
flowchart LR
    LOGIN["/ login"]

    LOGIN -->|recruiter| REC["/recruiter"]
    LOGIN -->|candidate| CAND["/candidate"]
    LOGIN -->|admin| ADM["/admin"]

    REC --> AN["/analytics"]
    REC --> UP["POST upload / JD / status"]

    CAND --> INT["POST interview"]
    CAND --> ONB["onboarding if Hired"]

    ADM --> CFG["POST config"]
    ADM --> RST["POST reset DB"]

    CAND -.-x|blocked| REC
    CAND -.-x|blocked| ADM
    REC -.-x|blocked| ADM
    ADM -.-x|blocked| REC
```

| Role | Home route | Can access |
|------|------------|------------|
| **Recruiter** | `/recruiter` | Upload resumes, edit JD, update candidate status, analytics, CSV export |
| **Candidate** | `/candidate` | Video interview, onboarding (when Hired) |
| **Admin** | `/admin` | Thresholds, Ollama status, database reset |

---

### Recruitment pipeline

```mermaid
stateDiagram-v2
    [*] --> Screened: Resume uploaded & scored
    Screened --> Shortlisted: Score ≥ shortlist threshold
    Screened --> Rejected: Score below min match
    Shortlisted --> Interviewed: Candidate submits interview
    Interviewed --> Hired: Recruiter marks Hired
    Interviewed --> Rejected: Recruiter marks Rejected
    Shortlisted --> Rejected: Recruiter marks Rejected
    Hired --> Hired: Re-submit interview (status preserved)
    Hired --> [*]: Onboarding complete
```

Allowed statuses (server-enforced): `Screened`, `Shortlisted`, `Interviewed`, `Hired`, `Rejected`.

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

Open **http://localhost:8000** and sign in with a [demo account](#demo-accounts--logins).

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

## Demo accounts & logins

Use these credentials on **http://localhost:8000**. Select the matching **role** on the login form — a recruiter account cannot sign in with the Candidate role selected.

```mermaid
flowchart TD
    START([Open localhost:8000]) --> ROLE{Select role}
    ROLE -->|Recruiter| R1["sarah.jenkins@fwc-solutions.com"]
    ROLE -->|Recruiter| R2["marcus.lee@fwc-solutions.com"]
    ROLE -->|Candidate| C1["alex.rivera@gmail.com"]
    ROLE -->|Candidate| C2["emily.watson@gmail.com"]
    ROLE -->|Admin| A1["admin.ops@fwc-solutions.com"]

    R1 & R2 --> RPW["Password: recruiter123"]
    C1 & C2 --> CPW["Password: candidate123"]
    A1 --> APW["Password: admin123"]

    RPW --> RDASH["/recruiter"]
    CPW --> CDASH["/candidate"]
    APW --> ADASH["/admin"]
```

### All demo users

| Role | Name | Email | Password | Lands on |
|------|------|-------|----------|----------|
| Recruiter | Sarah Jenkins | `sarah.jenkins@fwc-solutions.com` | `recruiter123` | `/recruiter` |
| Recruiter | Marcus Lee | `marcus.lee@fwc-solutions.com` | `recruiter123` | `/recruiter` |
| Candidate | Alex Rivera | `alex.rivera@gmail.com` | `candidate123` | `/candidate` |
| Candidate | Emily Watson | `emily.watson@gmail.com` | `candidate123` | `/candidate` |
| Admin | System Admin | `admin.ops@fwc-solutions.com` | `admin123` | `/admin` |

### Quick login tips

- **Quick Fill** buttons on the login page auto-fill email, password, and role (passwords live in `demo-login.js`, not in HTML).
- **Switch Account** (sidebar) lets a signed-in user change accounts — you must type the target password.
- Seed candidate **Alex Rivera** is linked to the candidate login; recruiters see him in the leaderboard as `cand-alex-123`.

> Demo passwords are documented for local development only. **Replace demo auth before any production deployment.**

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

## Demo video

Narrated walkthrough (~60 s, 1280×720) covering login, recruiter screening, analytics, candidate interview portal, and admin settings.

[![Watch the FWC TalentFlow AI demo](docs/demo/demo-thumbnail.jpg)](https://github.com/shreyasgowda07/FWC-AI-BASED-HR-MODULE/blob/main/docs/demo/fwc-talentflow-demo.mp4)

**▶ [Watch full demo with narration (MP4)](https://github.com/shreyasgowda07/FWC-AI-BASED-HR-MODULE/blob/main/docs/demo/fwc-talentflow-demo.mp4)** · [WebM download](docs/demo/fwc-talentflow-demo.webm)

> GitHub README does not support inline `<video>` players for files stored in the repo. Click the thumbnail or MP4 link above — GitHub opens a built-in player on the file page (with audio).

**Scenes:**

1. Login page intro (voice-over welcome)  
2. **Recruiter** — candidate detail panel and analytics  
3. **Candidate** — interview portal (camera UI)  
4. **Admin** — thresholds and Ollama status  
5. Return to login  

Narration uses Microsoft Edge TTS (`en-US-JennyNeural`) and is muxed onto the screen recording automatically.

### Optional: inline player in README

To embed a playable video directly on this README page (not just a link):

1. Open [README.md on GitHub](https://github.com/shreyasgowda07/FWC-AI-BASED-HR-MODULE/edit/main/README.md) → **Edit**
2. Drag `docs/demo/fwc-talentflow-demo.mp4` from your computer into the editor (must be **MP4**, under **10 MB**)
3. GitHub uploads it and inserts an `https://github.com/user-attachments/assets/...` URL — leave that URL on its own line in the Demo video section
4. Commit the change

### Re-record the demo

Ensure the app is running (`python run.py`), then:

```powershell
.venv\Scripts\pip install playwright edge-tts imageio-ffmpeg
.venv\Scripts\playwright install chromium
.venv\Scripts\python scripts\record_demo.py
```

Output: `docs/demo/fwc-talentflow-demo.webm` and `docs/demo/fwc-talentflow-demo.mp4` (use MP4 for GitHub README)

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
