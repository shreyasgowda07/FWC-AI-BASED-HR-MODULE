"""End-to-end HTTP tests for FWC TalentFlow AI."""

import asyncio
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from http_helpers import extract_csrf, fetch_csrf

BASE = "http://127.0.0.1:8000"
SAMPLE = Path("data/samples/jennifer-miller.txt")
issues = []
passed = []


def ok(name: str):
    passed.append(name)
    print(f"  PASS  {name}")


def fail(name: str, detail: str):
    issues.append({"feature": name, "detail": detail})
    print(f"  FAIL  {name}: {detail}")


async def login(client: httpx.AsyncClient, email: str, password: str, role: str) -> bool:
    csrf = await fetch_csrf(client, "/")
    r = await client.post(
        "/login",
        data={"email": email, "password": password, "role": role, "csrf_token": csrf},
        follow_redirects=False,
    )
    if r.status_code not in (303, 302):
        fail(f"login ({role})", f"status {r.status_code}")
        return False
    loc = r.headers.get("location", "")
    expected = {"recruiter": "/recruiter", "candidate": "/candidate", "admin": "/admin"}[role]
    if expected not in loc:
        fail(f"login redirect ({role})", f"got {loc}")
        return False
    ok(f"login ({role})")
    return True


async def logout(client: httpx.AsyncClient, from_path: str = "/recruiter"):
    csrf = await fetch_csrf(client, from_path)
    await client.post("/logout", data={"csrf_token": csrf}, follow_redirects=False)


async def main():
    async with httpx.AsyncClient(base_url=BASE, timeout=60.0) as client:
        print("\n=== Public ===")
        r = await client.get("/")
        if r.status_code == 200 and "TalentFlow" in r.text:
            ok("login page loads")
        else:
            fail("login page", f"status {r.status_code}")

        r = await client.get("/api/ollama/status")
        ollama = r.json()
        if ollama.get("online"):
            ok("ollama online")
        else:
            fail("ollama connection", ollama.get("error", "offline — using fallback parser only"))

        r = await client.get("/static/css/style.css")
        if r.status_code == 200 and "--primary" in r.text:
            ok("static CSS")
        else:
            fail("static CSS", f"status {r.status_code}")

        print("\n=== Recruiter ===")
        if not await login(client, "sarah.jenkins@fwc-solutions.com", "recruiter123", "recruiter"):
            return

        r = await client.get("/recruiter")
        if r.status_code == 200 and "Recruiter Workspace" in r.text:
            ok("recruiter dashboard")
        else:
            fail("recruiter dashboard", f"status {r.status_code}")

        csrf = extract_csrf(r.text)
        if SAMPLE.exists():
            files = {"files": (SAMPLE.name, SAMPLE.read_bytes(), "text/plain")}
            r = await client.post(
                "/recruiter/upload",
                data={"csrf_token": csrf},
                files=files,
                follow_redirects=False,
            )
            if r.status_code in (302, 303):
                ok("resume upload")
                r2 = await client.get(r.headers["location"])
                if "Added" in r2.text or "duplicate" in r2.text.lower():
                    ok("upload feedback message")
                else:
                    fail("upload feedback", "no success message on page")
            else:
                fail("resume upload", f"status {r.status_code}")
        else:
            fail("resume upload", f"sample missing: {SAMPLE}")

        csrf = await fetch_csrf(client, "/recruiter")
        r = await client.post(
            "/recruiter/jd",
            data={
                "csrf_token": csrf,
                "title": "Full Stack Software Engineer",
                "skills": "React.js, Node.js, TypeScript, CSS3, System Design",
                "experience": 4,
                "text": "Updated JD text for test",
            },
            follow_redirects=False,
        )
        if r.status_code in (302, 303):
            ok("JD save")
        else:
            fail("JD save", f"status {r.status_code}")

        r = await client.get("/recruiter")
        if "cand-alex-123" in r.text or "Alex Rivera" in r.text:
            ok("candidate list visible")
        else:
            fail("candidate list", "seed candidates not shown")

        csrf = extract_csrf(r.text)
        r = await client.post(
            "/recruiter/candidate/cand-alex-123/status",
            data={"csrf_token": csrf, "status": "Hired"},
            follow_redirects=False,
        )
        if r.status_code in (302, 303):
            ok("mark candidate hired")
        else:
            fail("status update", f"status {r.status_code}")

        r = await client.get("/analytics")
        if r.status_code == 200 and "Talent Analytics" in r.text:
            ok("analytics page")
        else:
            fail("analytics", f"status {r.status_code}")

        r = await client.get("/analytics/export.csv")
        if r.status_code == 200 and "Name,Email" in r.text:
            ok("csv export endpoint")
        else:
            fail("csv export", f"status {r.status_code}")

        await logout(client, "/recruiter")

        print("\n=== Candidate ===")
        if not await login(client, "alex.rivera@gmail.com", "candidate123", "candidate"):
            return

        r = await client.get("/candidate")
        if r.status_code == 200 and "Candidate Console" in r.text:
            ok("candidate portal")
        else:
            fail("candidate portal", f"status {r.status_code}")

        if "Onboarding Checklist" in r.text:
            ok("onboarding unlocked (hired)")
        else:
            fail("onboarding when hired", "checklist not visible after recruiter marked Hired")

        csrf = extract_csrf(r.text)
        r = await client.post(
            "/candidate/interview",
            data={
                "csrf_token": csrf,
                "answers": "Q1: I debugged a React memory leak using profiler and fixed useEffect deps.\n\nQ2: I use CSS variables and container queries for responsive UI.",
            },
            follow_redirects=False,
        )
        if r.status_code in (302, 303):
            ok("interview submit")
        else:
            fail("interview submit", f"status {r.status_code}")

        r = await client.get("/candidate")
        if "Status:</strong> Hired" in r.text or ">Hired<" in r.text:
            ok("hired status preserved after interview")
        else:
            fail("hired status after interview", "status changed from Hired to Interviewed")

        csrf = extract_csrf(r.text)
        r = await client.post(
            "/candidate/onboarding/toggle",
            data={"csrf_token": csrf, "task_id": 2},
            follow_redirects=False,
        )
        if r.status_code in (302, 303):
            ok("onboarding toggle")
        else:
            fail("onboarding toggle", f"status {r.status_code}")

        await logout(client, "/candidate")

        print("\n=== Admin ===")
        if not await login(client, "admin.ops@fwc-solutions.com", "admin123", "admin"):
            return

        r = await client.get("/admin")
        if r.status_code == 200 and "System Administrator" in r.text:
            ok("admin dashboard")
        else:
            fail("admin dashboard", f"status {r.status_code}")

        csrf = extract_csrf(r.text)
        r = await client.post(
            "/admin/config",
            data={
                "csrf_token": csrf,
                "min_match_score": 55,
                "shortlist_score": 80,
                "interview_prep_seconds": 2,
            },
            follow_redirects=False,
        )
        if r.status_code in (302, 303):
            ok("admin config save")
        else:
            fail("admin config", f"status {r.status_code}")

        print("\n=== Auth edge cases ===")
        await logout(client, "/admin")
        r = await client.get("/recruiter", follow_redirects=False)
        if r.status_code in (302, 303) and r.headers.get("location") == "/":
            ok("auth guard redirects to login")
        else:
            fail("auth guard", f"status {r.status_code} loc={r.headers.get('location')}")

        csrf = await fetch_csrf(client, "/")
        r = await client.post(
            "/login",
            data={
                "csrf_token": csrf,
                "email": "alex.rivera@gmail.com",
                "password": "candidate123",
                "role": "recruiter",
            },
            follow_redirects=False,
        )
        if r.status_code == 401:
            ok("role mismatch rejected")
        else:
            fail("role mismatch", f"expected 401 got {r.status_code}")

    print(f"\n=== SUMMARY: {len(passed)} passed, {len(issues)} issues ===")
    for i in issues:
        print(f"  - [{i['feature']}] {i['detail']}")


if __name__ == "__main__":
    asyncio.run(main())
