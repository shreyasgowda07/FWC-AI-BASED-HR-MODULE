"""JD matching and candidate scoring."""

from __future__ import annotations

from typing import Any

from app.services.resume_parser import new_candidate_id


def score_candidate_against_jd(resume: dict[str, Any], jd: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    matched: list[str] = []
    score = 30.0
    skills_blob = f"{resume.get('skills', '')} {resume.get('resumeText', '')}".lower()
    resume_text = resume.get("resumeText", "").lower()

    for skill in jd.get("skills", []):
        skill_lower = skill.lower()
        if skill_lower in skills_blob or skill_lower in resume_text:
            matched.append(skill)
            score += 70 / max(len(jd["skills"]), 1)

    exp = int(resume.get("experience", 0))
    jd_exp = int(jd.get("experience", 0))
    if exp >= jd_exp:
        score += 10
    else:
        score -= (jd_exp - exp) * 5

    score = max(10, min(100, round(score)))
    min_score = config.get("min_match_score", 50)
    shortlist = config.get("shortlist_score", 75)

    if score >= shortlist:
        status = "Shortlisted"
    elif score >= min_score:
        status = "Screened"
    else:
        status = "Rejected"

    return {"score": score, "matchedSkills": matched, "status": status}


def build_candidate_from_resume(resume: dict[str, Any], jd: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    result = score_candidate_against_jd(resume, jd, config)
    return {
        "id": new_candidate_id(),
        "name": resume["name"],
        "email": resume["email"],
        "experience": resume["experience"],
        "skills": resume["skills"],
        "education": resume.get("education", "Extracted from resume"),
        "resumeText": resume.get("resumeText", resume.get("summary", "")),
        "score": result["score"],
        "matchedSkills": result["matchedSkills"],
        "status": result["status"],
        "interviewData": None,
        "parsedBy": resume.get("parsed_by", "unknown"),
        "sourceFile": resume.get("sourceFile", ""),
    }


def recalculate_candidate_scores(candidates: list[dict], jd: dict[str, Any], config: dict[str, Any]) -> list[dict]:
    updated = []
    for candidate in candidates:
        result = score_candidate_against_jd(candidate, jd, config)
        preserved = candidate["status"] if candidate["status"] in ("Hired", "Interviewed") else result["status"]
        updated.append(
            {
                **candidate,
                "score": result["score"],
                "matchedSkills": result["matchedSkills"],
                "status": preserved,
            }
        )
    return updated
