"""Additional feature checks."""

import asyncio
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from http_helpers import extract_csrf, fetch_csrf

BASE = "http://127.0.0.1:8000"
issues = []


async def login(client, email, password, role):
    csrf = await fetch_csrf(client, "/")
    await client.post(
        "/login",
        data={"email": email, "password": password, "role": role, "csrf_token": csrf},
        follow_redirects=True,
    )


async def main():
    async with httpx.AsyncClient(base_url=BASE, timeout=60) as client:
        await login(client, "sarah.jenkins@fwc-solutions.com", "recruiter123", "recruiter")

        csrf = await fetch_csrf(client, "/switch-account")
        r = await client.post(
            "/switch-user",
            data={"csrf_token": csrf, "email": "admin.ops@fwc-solutions.com", "password": "admin123"},
            follow_redirects=False,
        )
        if r.status_code in (302, 303) and "/admin" in r.headers.get("location", ""):
            print("PASS quick switch user")
        else:
            issues.append("Quick-switch between demo users does not redirect correctly")

        csrf = await fetch_csrf(client, "/switch-account")
        await client.post(
            "/switch-user",
            data={"csrf_token": csrf, "email": "sarah.jenkins@fwc-solutions.com", "password": "recruiter123"},
            follow_redirects=True,
        )

        r = await client.get("/recruiter?selected=cand-alex-123")
        if "Interview (" in r.text and "Sentiment" in r.text:
            print("PASS recruiter sees interview analysis")
        else:
            issues.append("Recruiter detail panel missing interview analysis for Alex")

        sample = Path("data/samples/jennifer-miller.txt")
        csrf = await fetch_csrf(client, "/recruiter")
        r = await client.post(
            "/recruiter/upload",
            data={"csrf_token": csrf},
            files={"files": (sample.name, sample.read_bytes(), "text/plain")},
            follow_redirects=True,
        )
        if "duplicate" in r.text.lower() or "skipped" in r.text.lower():
            print("PASS duplicate upload skipped")
        else:
            issues.append("Duplicate resume upload does not show skip message")

        csrf = await fetch_csrf(client, "/recruiter")
        await client.post(
            "/recruiter/candidate/cand-alex-123/status",
            data={"csrf_token": csrf, "status": "HACKED"},
            follow_redirects=True,
        )
        r2 = await client.get("/recruiter?selected=cand-alex-123")
        if "HACKED" not in r2.text:
            print("PASS invalid status rejected")
        else:
            issues.append("Invalid status was accepted")

        csrf = await fetch_csrf(client, "/recruiter")
        r = await client.post(
            "/recruiter/upload",
            data={"csrf_token": csrf},
            files={"files": ("empty.txt", b"", "text/plain")},
            follow_redirects=True,
        )
        if "failed" in r.text.lower() or "Added 0" in r.text:
            print("PASS empty upload rejected")
        else:
            issues.append("Empty resume upload was not rejected")

        csrf = await fetch_csrf(client, "/switch-account")
        await client.post(
            "/switch-user",
            data={"csrf_token": csrf, "email": "admin.ops@fwc-solutions.com", "password": "admin123"},
            follow_redirects=True,
        )
        r = await client.get("/admin")
        if "55" in r.text and "80" in r.text:
            print("PASS admin thresholds visible")
        else:
            issues.append("Admin UI may not reflect saved threshold values")

    print("\nExtra issues:")
    for issue in issues:
        print(f"  - {issue}")
    if not issues:
        print("  (none)")


if __name__ == "__main__":
    asyncio.run(main())
