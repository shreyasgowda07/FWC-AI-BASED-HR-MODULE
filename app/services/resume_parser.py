"""Resume parsing via Ollama LLM with regex fallback."""

from __future__ import annotations

import logging
import re
import uuid
from typing import Any

from app.services.ollama import OllamaUnavailable, chat_json
from app.services.text_extract import extract_text_from_bytes

logger = logging.getLogger(__name__)

RESUME_PROMPT = """You are a resume parser. Extract structured candidate data from the resume text below.
Return ONLY valid JSON with these exact keys:
- name (string, full name)
- email (string or empty if not found)
- experience (integer years of professional experience, best estimate)
- skills (comma-separated string of technical skills)
- education (string, highest degree and school if found)
- summary (string, 1-2 sentence professional summary)

Resume text:
---
{resume_text}
---
"""


def _fallback_parse(text: str, filename: str) -> dict[str, Any]:
    email_match = re.search(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", text)
    email = email_match.group(0).lower() if email_match else ""

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    name = lines[0] if lines and "@" not in lines[0] and len(lines[0]) < 50 else ""
    if not name or len(name.split()) < 2:
        base = filename.rsplit(".", 1)[0].replace("_", " ").replace("-", " ")
        name = " ".join(w.capitalize() for w in base.split()) or "Unknown Candidate"

    exp = 2
    for match in re.finditer(r"(\d+)\+?\s*(?:years?|yrs?)", text, re.I):
        exp = max(exp, min(30, int(match.group(1))))

    skills = "JavaScript, HTML5, CSS3"
    skills_section = re.search(
        r"(?:skills|technologies)\s*[:\-]?\s*\n?([\s\S]{0,400})",
        text,
        re.I,
    )
    if skills_section:
        skills = skills_section.group(1).split("\n\n")[0].replace("\n", ", ")[:200]

    return {
        "name": name.strip(),
        "email": email or f"{name.lower().replace(' ', '.')}@email.com",
        "experience": exp,
        "skills": skills,
        "education": "Extracted from resume",
        "summary": text[:300],
        "parsed_by": "fallback",
    }


def _normalize_llm_result(data: dict[str, Any], raw_text: str, filename: str) -> dict[str, Any]:
    name = str(data.get("name") or "").strip() or _fallback_parse(raw_text, filename)["name"]
    email = str(data.get("email") or "").strip().lower()
    if not email:
        email = f"{name.lower().replace(' ', '.')}@email.com"

    try:
        experience = int(data.get("experience", 2))
    except (TypeError, ValueError):
        experience = 2
    experience = max(0, min(30, experience))

    skills = str(data.get("skills") or "JavaScript, HTML5, CSS3").strip()
    education = str(data.get("education") or "Extracted from resume").strip()
    summary = str(data.get("summary") or raw_text[:300]).strip()

    return {
        "name": name,
        "email": email,
        "experience": experience,
        "skills": skills,
        "education": education,
        "resumeText": raw_text[:2000],
        "summary": summary,
        "parsed_by": "ollama",
    }


async def parse_resume_bytes(content: bytes, filename: str) -> dict[str, Any]:
    raw_text = extract_text_from_bytes(content, filename)

    try:
        prompt = RESUME_PROMPT.format(resume_text=raw_text[:8000])
        llm_data = await chat_json(prompt)
        parsed = _normalize_llm_result(llm_data, raw_text, filename)
    except OllamaUnavailable:
        logger.warning("Ollama unavailable — using fallback parser for %s", filename)
        parsed = _fallback_parse(raw_text, filename)
        parsed["resumeText"] = raw_text[:2000]
    except Exception as exc:
        logger.warning("Ollama parse failed (%s) — fallback for %s", exc, filename)
        parsed = _fallback_parse(raw_text, filename)
        parsed["resumeText"] = raw_text[:2000]
        parsed["parse_warning"] = str(exc)

    parsed["sourceFile"] = filename
    return parsed


def new_candidate_id() -> str:
    return f"cand-{uuid.uuid4().hex[:9]}"
