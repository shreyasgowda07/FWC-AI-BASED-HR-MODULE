from __future__ import annotations

import asyncio
import csv
import io
import json
import logging
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from app.config import (
    ALLOWED_UPLOAD_EXTENSIONS,
    BASE_DIR,
    DEFAULT_SECRET_KEY,
    MAX_UPLOAD_BYTES,
    MIN_RESUME_BYTES,
    OLLAMA_MODEL,
    SECRET_KEY,
    VALID_CANDIDATE_STATUSES,
)
from app.csrf import get_csrf_token, verify_csrf
from app.seed_data import DEMO_USERS, INTERVIEW_QUESTIONS
from app.services.ollama import analyze_interview, check_ollama
from app.services.ollama_manager import bootstrap_ollama
from app.services.resume_parser import parse_resume_bytes
from app.services.screening import build_candidate_from_resume, recalculate_candidate_scores
from app.storage import get_onboarding, load_store, reset_store, save_store

logger = logging.getLogger(__name__)

app = FastAPI(title="FWC TalentFlow AI", version="2.0.0")
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)

templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "app" / "static")), name="static")


def render(request: Request, template: str, context: dict[str, Any], status_code: int = 200):
    ctx = {**context, "csrf_token": get_csrf_token(request)}
    return templates.TemplateResponse(request, template, ctx, status_code=status_code)


def _ensure_session_fresh(request: Request) -> bool:
    expected = request.session.get("store_revision")
    if expected is None:
        return True
    store = load_store()
    if expected != store.get("store_revision", 1):
        request.session.clear()
        return False
    return True


def get_user(request: Request) -> dict | None:
    if not _ensure_session_fresh(request):
        return None
    return request.session.get("user")


def require_role(request: Request, *roles: str):
    user = get_user(request)
    if not user:
        return None, RedirectResponse("/", status_code=303)
    if roles and user["role"] not in roles:
        return None, RedirectResponse(default_view(user["role"]), status_code=303)
    return user, None


def _bind_session(request: Request, user: dict) -> None:
    store = load_store()
    request.session["user"] = {
        "name": user["name"],
        "email": user["email"],
        "role": user["role"],
        "avatar": user["avatar"],
        "title": user["title"],
    }
    request.session["store_revision"] = store.get("store_revision", 1)


def validate_upload_file(filename: str | None, content: bytes) -> str | None:
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        return f"Unsupported file type ({ext or 'none'}). Use .txt, .pdf, or .docx."
    if len(content) > MAX_UPLOAD_BYTES:
        return f"File exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit."
    if len(content) < MIN_RESUME_BYTES:
        return "File is empty or too small to parse as a resume."
    return None


def require_role(request: Request, *roles: str):
    user = get_user(request)
    if not user:
        return None, RedirectResponse("/", status_code=303)
    if roles and user["role"] not in roles:
        return None, RedirectResponse(default_view(user["role"]), status_code=303)
    return user, None


def default_view(role: str) -> str:
    return {
        "recruiter": "/recruiter",
        "candidate": "/candidate",
        "admin": "/admin",
    }.get(role, "/")


def score_class(score: int) -> str:
    if score >= 75:
        return "percentage-high"
    if score >= 50:
        return "percentage-medium"
    return "percentage-low"


templates.env.globals["score_class"] = score_class


@app.on_event("startup")
async def startup_bootstrap_ollama():
    if SECRET_KEY == DEFAULT_SECRET_KEY:
        logger.warning("Using default FWC_SECRET_KEY — set FWC_SECRET_KEY in production.")

    async def _run():
        result = await bootstrap_ollama()
        if result.get("started"):
            if result.get("model_ready"):
                logger.info("Ollama ready — model %s", OLLAMA_MODEL)
            else:
                logger.info("Ollama running; pull model: ollama pull %s", OLLAMA_MODEL)
        else:
            logger.info("Ollama: %s — fallback parser will be used", result.get("reason", "not available"))

    asyncio.create_task(_run())


@app.get("/api/ollama/status")
async def ollama_status():
    return await check_ollama()


@app.get("/", response_class=HTMLResponse)
async def login_page(request: Request):
    user = get_user(request)
    if user:
        return RedirectResponse(default_view(user["role"]), status_code=303)
    email = request.query_params.get("email", "")
    role = request.query_params.get("role", "recruiter")
    error = request.query_params.get("error")
    return render(
        request,
        "login.html",
        {"demo_users": DEMO_USERS, "error": error, "email": email, "role": role},
    )


@app.post("/login")
async def login_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    role: str = Form("recruiter"),
    csrf_token: str = Form(...),
):
    verify_csrf(request, csrf_token)
    email = email.strip().lower()
    user = next(
        (u for u in DEMO_USERS if u["email"].lower() == email and u["password"] == password),
        None,
    )
    if not user:
        return render(
            request,
            "login.html",
            {
                "demo_users": DEMO_USERS,
                "error": "Invalid email or password.",
                "email": email,
                "role": role,
            },
            status_code=401,
        )
    if user["role"] != role:
        return render(
            request,
            "login.html",
            {
                "demo_users": DEMO_USERS,
                "error": f"This account is a {user['role']}. Switch role and try again.",
                "email": email,
                "role": role,
            },
            status_code=401,
        )
    _bind_session(request, user)
    return RedirectResponse(default_view(user["role"]), status_code=303)


@app.post("/logout")
async def logout(request: Request, csrf_token: str = Form(...)):
    verify_csrf(request, csrf_token)
    request.session.clear()
    return RedirectResponse("/", status_code=303)


@app.get("/recruiter", response_class=HTMLResponse)
async def recruiter_dashboard(request: Request, selected: str | None = None):
    user, redirect = require_role(request, "recruiter")
    if redirect:
        return redirect
    store = load_store()
    candidates = sorted(store["candidates"], key=lambda c: c["score"], reverse=True)
    selected_candidate = next((c for c in candidates if c["id"] == selected), None) if selected else None
    if not selected_candidate and candidates:
        selected_candidate = candidates[0]
    ollama = await check_ollama()
    return render(
        request,
        "recruiter.html",
        {
            "user": user,
            "candidates": candidates,
            "active_jd": store["active_jd"],
            "selected": selected_candidate,
            "message": request.query_params.get("msg"),
            "ollama": ollama,
            "demo_users": DEMO_USERS,
        },
    )


@app.post("/recruiter/upload")
async def recruiter_upload(
    request: Request,
    csrf_token: str = Form(...),
    files: list[UploadFile] = File(...),
):
    verify_csrf(request, csrf_token)
    user, redirect = require_role(request, "recruiter")
    if redirect:
        return redirect
    store = load_store()
    added = skipped = failed = 0
    errors: list[str] = []
    for upload in files:
        try:
            content = await upload.read()
            err = validate_upload_file(upload.filename, content)
            if err:
                failed += 1
                errors.append(f"{upload.filename}: {err}")
                continue
            parsed = await parse_resume_bytes(content, upload.filename or "resume.txt")
            if len(parsed.get("resumeText", "").strip()) < MIN_RESUME_BYTES:
                failed += 1
                errors.append(f"{upload.filename}: no readable resume text extracted")
                continue
            candidate = build_candidate_from_resume(parsed, store["active_jd"], store["app_config"])
            if any(c["email"].lower() == candidate["email"].lower() for c in store["candidates"]):
                skipped += 1
            else:
                store["candidates"].append(candidate)
                added += 1
        except Exception as exc:
            failed += 1
            errors.append(f"{upload.filename or 'file'}: {exc}")
    save_store(store)
    msg = f"Added {added} candidate(s)"
    if skipped:
        msg += f", {skipped} duplicate(s) skipped"
    if failed:
        msg += f", {failed} failed"
    if errors:
        msg += " — " + "; ".join(errors[:3])
    return RedirectResponse(f"/recruiter?msg={quote(msg)}", status_code=303)


@app.post("/recruiter/jd")
async def recruiter_save_jd(
    request: Request,
    csrf_token: str = Form(...),
    title: str = Form(...),
    skills: str = Form(...),
    experience: int = Form(...),
    text: str = Form(""),
):
    verify_csrf(request, csrf_token)
    user, redirect = require_role(request, "recruiter")
    if redirect:
        return redirect
    store = load_store()
    skills_list = [s.strip() for s in skills.split(",") if s.strip()]
    store["active_jd"] = {
        "title": title,
        "skills": skills_list or store["active_jd"]["skills"],
        "experience": experience,
        "text": text,
    }
    store["candidates"] = recalculate_candidate_scores(
        store["candidates"], store["active_jd"], store["app_config"]
    )
    save_store(store)
    return RedirectResponse("/recruiter?msg=Job+profile+saved", status_code=303)


@app.post("/recruiter/candidate/{candidate_id}/status")
async def recruiter_update_status(
    request: Request,
    candidate_id: str,
    csrf_token: str = Form(...),
    status: str = Form(...),
):
    verify_csrf(request, csrf_token)
    user, redirect = require_role(request, "recruiter")
    if redirect:
        return redirect
    if status not in VALID_CANDIDATE_STATUSES:
        return RedirectResponse(
            f"/recruiter?selected={candidate_id}&msg={quote('Invalid status')}",
            status_code=303,
        )
    user, redirect = require_role(request, "recruiter")
    if redirect:
        return redirect
    store = load_store()
    for c in store["candidates"]:
        if c["id"] == candidate_id:
            c["status"] = status
            break
    save_store(store)
    return RedirectResponse(f"/recruiter?selected={candidate_id}", status_code=303)


@app.get("/analytics", response_class=HTMLResponse)
async def analytics_page(request: Request):
    user, redirect = require_role(request, "recruiter")
    if redirect:
        return redirect
    store = load_store()
    candidates = store["candidates"]
    total = len(candidates)
    shortlisted = sum(1 for c in candidates if c["status"] == "Shortlisted")
    interviewed = sum(1 for c in candidates if c["status"] == "Interviewed")
    hired = sum(1 for c in candidates if c["status"] == "Hired")
    rejected = sum(1 for c in candidates if c["status"] == "Rejected")
    avg_score = round(sum(c["score"] for c in candidates) / total) if total else 0

    skill_counts: dict[str, int] = {}
    for skill in store["active_jd"]["skills"]:
        skill_counts[skill] = sum(
            1
            for c in candidates
            if skill.lower() in f"{c.get('skills', '')} {c.get('resumeText', '')}".lower()
        )

    return render(
        request,
        "analytics.html",
        {
            "user": user,
            "candidates": candidates,
            "active_jd": store["active_jd"],
            "stats": {
                "total": total,
                "shortlisted": shortlisted,
                "interviewed": interviewed,
                "hired": hired,
                "rejected": rejected,
                "avg_score": avg_score,
            },
            "skill_counts": skill_counts,
            "demo_users": DEMO_USERS,
        },
    )


@app.get("/analytics/export.csv")
async def analytics_export_csv(request: Request):
    user, redirect = require_role(request, "recruiter")
    if redirect:
        return redirect
    store = load_store()
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Name", "Email", "Score", "Status", "Experience", "Skills"])
    for c in store["candidates"]:
        writer.writerow(
            [
                c.get("name", ""),
                c.get("email", ""),
                c.get("score", ""),
                c.get("status", ""),
                c.get("experience", ""),
                c.get("skills", ""),
            ]
        )
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=fwc-candidates.csv"},
    )


@app.get("/candidate", response_class=HTMLResponse)
async def candidate_portal(request: Request):
    user, redirect = require_role(request, "candidate")
    if redirect:
        return redirect
    store = load_store()
    profile = next(
        (c for c in store["candidates"] if c["email"].lower() == user["email"].lower()),
        None,
    )
    if not profile:
        from app.services.screening import score_candidate_against_jd

        result = score_candidate_against_jd(
            {
                "skills": "React.js, Node.js, JavaScript, TypeScript, CSS3",
                "resumeText": "Applicant profile",
                "experience": 4,
            },
            store["active_jd"],
            store["app_config"],
        )
        profile = {
            "id": f"cand-{user['email'].split('@')[0]}",
            "name": user["name"],
            "email": user["email"],
            "experience": 4,
            "skills": "React.js, Node.js, JavaScript, TypeScript, CSS3",
            "education": "B.S. in Computer Science",
            "resumeText": "Candidate self-registered profile.",
            "score": result["score"],
            "matchedSkills": result["matchedSkills"],
            "status": "Screened",
            "interviewData": None,
        }
        store["candidates"].append(profile)
        save_store(store)

    onboarding = get_onboarding(store, user["email"])
    prep_seconds = store["app_config"].get("interview_prep_seconds", 2)
    return render(
        request,
        "candidate.html",
        {
            "user": user,
            "profile": profile,
            "questions": INTERVIEW_QUESTIONS,
            "questions_json": json.dumps(INTERVIEW_QUESTIONS),
            "onboarding": onboarding,
            "ollama": await check_ollama(),
            "interview_prep_seconds": prep_seconds,
            "message": request.query_params.get("msg"),
            "demo_users": DEMO_USERS,
        },
    )


@app.post("/candidate/interview")
async def candidate_submit_interview(
    request: Request,
    csrf_token: str = Form(...),
    answers: str = Form(...),
    audio_base64: str = Form(""),
    duration_sec: int = Form(0),
    recordings_json: str = Form("[]"),
):
    verify_csrf(request, csrf_token)
    user, redirect = require_role(request, "candidate")
    if redirect:
        return redirect
    store = load_store()
    if not answers.strip():
        return RedirectResponse("/candidate?msg=Interview+answers+required", status_code=303)

    analysis, analyzed_by = await analyze_interview(answers)

    recording_url = audio_base64.strip() if audio_base64 and audio_base64.startswith("data:") else None
    if recording_url and len(recording_url) > 800_000:
        recording_url = None

    per_question: list[dict] = []
    try:
        parsed_recordings = json.loads(recordings_json or "[]")
        if isinstance(parsed_recordings, list):
            for item in parsed_recordings:
                if not isinstance(item, dict):
                    continue
                blob = item.get("audioBase64")
                if blob and isinstance(blob, str) and blob.startswith("data:") and len(blob) <= 800_000:
                    per_question.append(
                        {
                            "questionIndex": int(item.get("questionIndex", 0)),
                            "audioBase64": blob,
                            "durationSec": int(item.get("durationSec", 0)),
                        }
                    )
    except (json.JSONDecodeError, TypeError, ValueError):
        per_question = []

    if not per_question and recording_url:
        per_question = [{"questionIndex": 0, "audioBase64": recording_url, "durationSec": max(0, duration_sec)}]

    interview_data = {
        "transcript": answers,
        "sentiment": analysis.get("sentiment", "Concise & Clear"),
        "confidence": int(analysis.get("confidence", 78)),
        "speechRate": int(analysis.get("speechRate", 110)),
        "summary": analysis.get("summary", ""),
        "recordings": per_question,
        "recordingUrl": per_question[0]["audioBase64"] if per_question else recording_url,
        "durationSec": sum(r.get("durationSec", 0) for r in per_question) or max(0, duration_sec),
        "analyzedBy": analyzed_by,
    }
    for c in store["candidates"]:
        if c["email"].lower() == user["email"].lower():
            if c["status"] != "Hired":
                c["status"] = "Interviewed"
            c["interviewData"] = interview_data
            break
    save_store(store)
    return RedirectResponse("/candidate?msg=Interview+submitted+for+review", status_code=303)


@app.post("/candidate/onboarding/toggle")
async def candidate_toggle_task(
    request: Request,
    csrf_token: str = Form(...),
    task_id: int = Form(...),
):
    verify_csrf(request, csrf_token)
    user, redirect = require_role(request, "candidate")
    if redirect:
        return redirect
    store = load_store()
    onboarding = get_onboarding(store, user["email"])
    for task in onboarding["tasks"]:
        if task["id"] == task_id:
            task["checked"] = not task["checked"]
            break
    store["onboarding"][user["email"].lower()] = onboarding
    save_store(store)
    return RedirectResponse("/candidate", status_code=303)


@app.get("/admin", response_class=HTMLResponse)
async def admin_dashboard(request: Request):
    user, redirect = require_role(request, "admin")
    if redirect:
        return redirect
    store = load_store()
    ollama = await check_ollama()
    return render(
        request,
        "admin.html",
        {
            "user": user,
            "config": store["app_config"],
            "ollama": ollama,
            "message": request.query_params.get("msg"),
            "demo_users": DEMO_USERS,
        },
    )


@app.post("/admin/config")
async def admin_save_config(
    request: Request,
    csrf_token: str = Form(...),
    min_match_score: int = Form(...),
    shortlist_score: int = Form(...),
    interview_prep_seconds: int = Form(...),
):
    verify_csrf(request, csrf_token)
    user, redirect = require_role(request, "admin")
    if redirect:
        return redirect
    store = load_store()
    store["app_config"] = {
        "min_match_score": min_match_score,
        "shortlist_score": shortlist_score,
        "interview_prep_seconds": interview_prep_seconds,
    }
    store["candidates"] = recalculate_candidate_scores(
        store["candidates"], store["active_jd"], store["app_config"]
    )
    save_store(store)
    return RedirectResponse("/admin?msg=Thresholds+saved", status_code=303)


@app.post("/admin/reset")
async def admin_reset(request: Request, csrf_token: str = Form(...)):
    verify_csrf(request, csrf_token)
    user, redirect = require_role(request, "admin")
    if redirect:
        return redirect
    reset_store()
    request.session.clear()
    return RedirectResponse("/?msg=Database+reset.+Please+sign+in+again.", status_code=303)


@app.get("/switch-account", response_class=HTMLResponse)
async def switch_account_page(request: Request):
    user = get_user(request)
    if not user:
        return RedirectResponse("/", status_code=303)
    return render(
        request,
        "switch_account.html",
        {
            "user": user,
            "demo_users": DEMO_USERS,
            "error": request.query_params.get("error"),
        },
    )


@app.post("/switch-user")
async def switch_user(
    request: Request,
    csrf_token: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
):
    verify_csrf(request, csrf_token)
    if not get_user(request):
        return RedirectResponse("/", status_code=303)

    email = email.strip().lower()
    user = next(
        (u for u in DEMO_USERS if u["email"].lower() == email and u["password"] == password),
        None,
    )
    if not user:
        return RedirectResponse(
            "/switch-account?error=Invalid+password+for+that+account",
            status_code=303,
        )

    _bind_session(request, user)
    return RedirectResponse(default_view(user["role"]), status_code=303)
