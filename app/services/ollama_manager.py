"""Start and prepare local Ollama on Windows/macOS/Linux."""

from __future__ import annotations

import asyncio
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

import httpx

from app.config import OLLAMA_BASE_URL, OLLAMA_MODEL

logger = logging.getLogger(__name__)

_SERVE_PROCESS: subprocess.Popen | None = None


def find_ollama_binary() -> str | None:
    found = shutil.which("ollama")
    if found:
        return found

    if sys.platform == "win32":
        local = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
        if local.is_file():
            return str(local)

    return None


async def wait_for_ollama(timeout: float = 45.0) -> bool:
    deadline = asyncio.get_event_loop().time() + timeout
    while asyncio.get_event_loop().time() < deadline:
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                r = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
                if r.status_code == 200:
                    return True
        except Exception:
            pass
        await asyncio.sleep(1.5)
    return False


def start_ollama_serve() -> bool:
    global _SERVE_PROCESS
    binary = find_ollama_binary()
    if not binary:
        logger.warning("Ollama binary not found")
        return False

    if _SERVE_PROCESS and _SERVE_PROCESS.poll() is None:
        return True

    try:
        _SERVE_PROCESS = subprocess.Popen(
            [binary, "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        logger.info("Started Ollama serve (pid=%s)", _SERVE_PROCESS.pid)
        return True
    except Exception as exc:
        logger.error("Failed to start Ollama: %s", exc)
        return False


async def ensure_model_pulled() -> bool:
    binary = find_ollama_binary()
    if not binary:
        return False

    try:
        proc = await asyncio.create_subprocess_exec(
            binary,
            "pull",
            OLLAMA_MODEL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        stdout, _ = await proc.communicate()
        if proc.returncode == 0:
            logger.info("Ollama model %s ready", OLLAMA_MODEL)
            return True
        logger.warning("ollama pull failed: %s", (stdout or b"").decode(errors="ignore")[-500:])
    except Exception as exc:
        logger.warning("Could not pull model: %s", exc)
    return False


async def bootstrap_ollama() -> dict:
    """Ensure Ollama is running and model is available."""
    binary = find_ollama_binary()
    if not binary:
        return {"started": False, "reason": "Ollama not installed. Run: winget install Ollama.Ollama"}

    online = await wait_for_ollama(timeout=3.0)
    if not online:
        start_ollama_serve()
        online = await wait_for_ollama(timeout=30.0)

    if not online:
        return {"started": False, "reason": "Ollama did not start in time"}

    async with httpx.AsyncClient(timeout=10.0) as client:
        tags = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
        models = [m.get("name", "") for m in tags.json().get("models", [])]

    model_ready = any(OLLAMA_MODEL in m for m in models)
    if not model_ready:
        pulled = await ensure_model_pulled()
        model_ready = pulled

    return {
        "started": True,
        "binary": binary,
        "model_ready": model_ready,
        "models": models if model_ready else [],
    }
