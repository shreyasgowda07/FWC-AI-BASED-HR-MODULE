"""Ollama HTTP client for local LLM inference."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.config import OLLAMA_BASE_URL, OLLAMA_MODEL, OLLAMA_TIMEOUT

logger = logging.getLogger(__name__)


class OllamaError(Exception):
    pass


class OllamaUnavailable(OllamaError):
    pass


async def check_ollama() -> dict[str, Any]:
    """Return Ollama status and available models."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            response.raise_for_status()
            data = response.json()
            models = [m.get("name", "") for m in data.get("models", [])]
            return {
                "online": True,
                "base_url": OLLAMA_BASE_URL,
                "configured_model": OLLAMA_MODEL,
                "models": models,
                "model_ready": any(OLLAMA_MODEL in m for m in models),
            }
    except Exception as exc:
        logger.warning("Ollama not reachable: %s", exc)
        return {
            "online": False,
            "base_url": OLLAMA_BASE_URL,
            "configured_model": OLLAMA_MODEL,
            "models": [],
            "model_ready": False,
            "error": str(exc),
        }


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        return json.loads(match.group())
    raise OllamaError("Model response did not contain valid JSON")


async def chat_json(prompt: str, *, model: str | None = None) -> dict[str, Any]:
    """Send a prompt to Ollama and parse JSON from the response."""
    model = model or OLLAMA_MODEL
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "format": "json",
    }

    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            response = await client.post(f"{OLLAMA_BASE_URL}/api/chat", json=payload)
            response.raise_for_status()
            body = response.json()
    except httpx.ConnectError as exc:
        raise OllamaUnavailable(
            f"Cannot connect to Ollama at {OLLAMA_BASE_URL}. Run: ollama serve"
        ) from exc
    except httpx.HTTPError as exc:
        raise OllamaError(f"Ollama request failed: {exc}") from exc

    content = body.get("message", {}).get("content", "")
    if not content:
        raise OllamaError("Empty response from Ollama")
    return _extract_json(content)


def _fallback_interview_analysis(transcript: str) -> dict[str, Any]:
    word_count = len(transcript.split())
    return {
        "sentiment": "Detailed & Professional" if word_count > 40 else "Concise & Clear" if word_count > 10 else "Brief Response",
        "confidence": min(95, max(65, 60 + word_count)),
        "speechRate": min(160, max(90, round(word_count * 2.2) or 110)),
        "summary": transcript[:200],
    }


async def analyze_interview(transcript: str) -> tuple[dict[str, Any], str]:
    """Analyze interview transcript. Returns (analysis, 'ollama'|'fallback')."""
    prompt = f"""Analyze this job interview transcript. Return JSON only with keys:
sentiment (short label), confidence (0-100 integer), speechRate (words per minute estimate integer), summary (one sentence).

Transcript:
{transcript[:4000]}
"""
    try:
        result = await chat_json(prompt)
        return result, "ollama"
    except OllamaError as exc:
        logger.warning("Interview analysis fallback: %s", exc)
        return _fallback_interview_analysis(transcript), "fallback"
