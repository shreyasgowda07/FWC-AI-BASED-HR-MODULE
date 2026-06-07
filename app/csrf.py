"""Session CSRF tokens for form POST endpoints."""

from __future__ import annotations

import secrets

from fastapi import HTTPException, Request


def get_csrf_token(request: Request) -> str:
    token = request.session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        request.session["csrf_token"] = token
    return token


def verify_csrf(request: Request, token: str | None) -> None:
    expected = request.session.get("csrf_token")
    if not expected or not token or not secrets.compare_digest(str(token), str(expected)):
        raise HTTPException(status_code=403, detail="Invalid or missing CSRF token")
