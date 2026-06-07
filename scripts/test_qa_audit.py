"""QA audit — security, auth, edge cases, and UI smoke checks."""

import asyncio
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from http_helpers import extract_csrf, fetch_csrf

BASE = "http://127.0.0.1:8000"
SAMPLE = Path("data/samples/jennifer-miller.txt")
issues: list[dict] = []
passed: list[str] = []


def ok(name: str):
    passed.append(name)
    print(f"  PASS  {name}")


def bug(severity: str, area: str, detail: str):
    issues.append({"severity": severity, "area": area, "detail": detail})
    print(f"  BUG   [{severity}] {area}: {detail}")


async def login(client, email, password, role):
    csrf = await fetch_csrf(client, "/")
    await client.post(
        "/login",
        data={"email": email, "password": password, "role": role, "csrf_token": csrf},
        follow_redirects=True,
    )


async def main():
    async with httpx.AsyncClient(base_url=BASE, timeout=60.0) as client:
        print("\n=== SECURITY ===")

        r = await client.post(
            "/switch-user",
            data={"email": "admin.ops@fwc-solutions.com", "password": "admin123", "csrf_token": "bad"},
            follow_redirects=False,
        )
        if r.status_code == 403 or (
            r.status_code in (302, 303) and r.headers.get("location") == "/"
        ):
            ok("switch-user blocked without session")
        else:
            bug("HIGH", "Auth", f"Unauthenticated switch-user: status={r.status_code}")

        await login(client, "sarah.jenkins@fwc-solutions.com", "recruiter123", "recruiter")
        csrf = await fetch_csrf(client, "/switch-account")
        r = await client.post(
            "/switch-user",
            data={"csrf_token": csrf, "email": "admin.ops@fwc-solutions.com", "password": "wrong"},
            follow_redirects=False,
        )
        if "/switch-account" in r.headers.get("location", "") and "error" in r.headers.get("location", ""):
            ok("switch-user rejects wrong password with error")
        else:
            bug("HIGH", "Auth", "switch-user wrong password has no clear error")

        r = await client.get("/recruiter")
        if 'value="recruiter123"' not in r.text and 'value="admin123"' not in r.text:
            ok("sidebar does not embed demo passwords")
        else:
            bug("MEDIUM", "Security", "Demo passwords still embedded in sidebar HTML")

        csrf = await fetch_csrf(client, "/recruiter")
        await client.post(
            "/recruiter/candidate/cand-alex-123/status",
            data={"csrf_token": csrf, "status": "HACKED"},
            follow_redirects=True,
        )
        r = await client.get("/recruiter?selected=cand-alex-123")
        if "HACKED" not in r.text:
            ok("invalid candidate status rejected")
        else:
            bug("MEDIUM", "Validation", "Arbitrary candidate status accepted")

        csrf = await fetch_csrf(client, "/recruiter")
        r = await client.post(
            "/recruiter/upload",
            data={"csrf_token": csrf},
            files={"files": ("empty.txt", b"", "text/plain")},
            follow_redirects=True,
        )
        if "failed" in r.text.lower():
            ok("empty upload rejected")
        else:
            bug("MEDIUM", "Upload", "Empty resume file creates junk candidate")

        r = await client.get("/analytics/export.csv")
        if r.status_code == 200 and "text/csv" in r.headers.get("content-type", ""):
            ok("csv export uses server endpoint")
        else:
            bug("LOW", "Analytics", "CSV export endpoint missing")

        r = await client.post("/recruiter/jd", data={"title": "x"}, follow_redirects=False)
        if r.status_code in (403, 422):
            ok("csrf required on mutating endpoints")
        else:
            bug("HIGH", "CSRF", f"POST without csrf returned {r.status_code}")

    print(f"\n=== QA SUMMARY: {len(passed)} passed, {len(issues)} bugs ===")
    for i in issues:
        print(f"  • [{i['severity']}] {i['area']}: {i['detail']}")


if __name__ == "__main__":
    asyncio.run(main())
