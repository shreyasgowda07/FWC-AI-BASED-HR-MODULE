"""Record a narrated demo walkthrough video of FWC TalentFlow AI."""

from __future__ import annotations

import asyncio
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import edge_tts
import imageio_ffmpeg
from playwright.sync_api import Page, sync_playwright

BASE = "http://127.0.0.1:8000"
OUT_DIR = Path(__file__).resolve().parent.parent / "docs" / "demo"
VOICE = "en-US-JennyNeural"
OUT_DIR.mkdir(parents=True, exist_ok=True)

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


@dataclass
class Scene:
    narration: str
    action: Callable[[Page], None]
    min_visual: float = 1.5


def pause(page: Page, seconds: float) -> None:
    page.wait_for_timeout(int(seconds * 1000))


def login(page: Page, email: str, password: str, role: str) -> None:
    page.goto(BASE + "/")
    page.wait_for_selector("form.login-form")
    pause(page, 0.6)
    page.locator(f'input[name="role"][value="{role}"]').evaluate(
        "el => el.closest('label')?.click()"
    )
    page.fill('input[name="email"]', email)
    page.fill('input[name="password"]', password)
    pause(page, 0.4)
    page.click("button.login-submit")
    page.wait_for_url(re.compile(r"/(recruiter|candidate|admin)"))
    pause(page, 0.8)


def scenes() -> list[Scene]:
    return [
        Scene(
            "Welcome to FWC TalentFlow AI — a local-first recruitment platform "
            "powered by Ollama on your machine.",
            lambda p: (
                p.goto(BASE + "/"),
                p.wait_for_selector("form.login-form"),
            ),
            min_visual=2.0,
        ),
        Scene(
            "Let's sign in as Sarah Jenkins, a recruiter at FWC Solutions.",
            lambda p: login(p, "sarah.jenkins@fwc-solutions.com", "recruiter123", "recruiter"),
            min_visual=1.0,
        ),
        Scene(
            "Recruiters review AI-screened candidates with match scores, "
            "skills, and resume highlights in one dashboard.",
            lambda p: (
                p.locator('a[href*="/recruiter?selected="]').first.click(),
                p.wait_for_load_state("networkidle"),
            ),
            min_visual=2.0,
        ),
        Scene(
            "The analytics view tracks pipeline metrics, sentiment trends, "
            "and supports CSV export for reporting.",
            lambda p: (
                p.goto(BASE + "/analytics"),
                p.wait_for_load_state("networkidle"),
            ),
            min_visual=2.0,
        ),
        Scene(
            "Next, candidate Alex Rivera opens the portal to prepare for a video interview.",
            lambda p: (
                p.context.clear_cookies(),
                login(p, "alex.rivera@gmail.com", "candidate123", "candidate"),
            ),
            min_visual=1.0,
        ),
        Scene(
            "Candidates see their status, interview questions, and can record "
            "webcam answers for each question.",
            lambda p: (
                p.mouse.wheel(0, 350),
            ),
            min_visual=2.5,
        ),
        Scene(
            "The admin panel manages screening thresholds, Ollama connectivity, "
            "and system configuration.",
            lambda p: (
                p.context.clear_cookies(),
                login(p, "admin.ops@fwc-solutions.com", "admin123", "admin"),
            ),
            min_visual=1.0,
        ),
        Scene(
            "Admins can reset demo data, adjust match scores, and monitor local LLM health.",
            lambda p: p.mouse.wheel(0, 300),
            min_visual=2.5,
        ),
        Scene(
            "Try FWC TalentFlow AI yourself — demo accounts are listed in the README.",
            lambda p: (
                p.context.clear_cookies(),
                p.goto(BASE + "/"),
                p.wait_for_selector("form.login-form"),
            ),
            min_visual=2.0,
        ),
    ]


def probe_duration(path: Path) -> float:
    result = subprocess.run(
        [FFMPEG, "-i", str(path), "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", result.stderr)
    if not match:
        raise RuntimeError(f"Could not probe duration for {path}")
    hours, minutes, seconds = match.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


async def synthesize_narration(scene_list: list[Scene], work_dir: Path) -> list[tuple[Path, float]]:
    """Generate TTS clips; return (path, scene_duration) per scene."""
    prepared: list[tuple[Path, float]] = []

    for index, scene in enumerate(scene_list):
        raw = work_dir / f"scene_{index:02d}_raw.mp3"
        padded = work_dir / f"scene_{index:02d}.mp3"
        communicate = edge_tts.Communicate(scene.narration, VOICE)
        await communicate.save(str(raw))

        speech = probe_duration(raw)
        duration = max(scene.min_visual, speech + 0.6)
        subprocess.run(
            [
                FFMPEG,
                "-y",
                "-i",
                str(raw),
                "-af",
                f"apad=whole_dur={duration:.3f}",
                "-t",
                f"{duration:.3f}",
                "-c:a",
                "libmp3lame",
                "-q:a",
                "4",
                str(padded),
            ],
            check=True,
            capture_output=True,
        )
        prepared.append((padded, duration))

    return prepared


def concat_audio(clips: list[Path], dest: Path) -> None:
    list_file = dest.with_suffix(".txt")
    lines = [f"file '{clip.as_posix()}'" for clip in clips]
    list_file.write_text("\n".join(lines), encoding="utf-8")
    subprocess.run(
        [
            FFMPEG,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(list_file),
            "-c:a",
            "libmp3lame",
            "-q:a",
            "4",
            str(dest),
        ],
        check=True,
        capture_output=True,
    )
    list_file.unlink(missing_ok=True)


def mux_video_audio(video: Path, audio: Path, dest: Path) -> None:
    subprocess.run(
        [
            FFMPEG,
            "-y",
            "-i",
            str(video),
            "-i",
            str(audio),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "copy",
            "-c:a",
            "libopus",
            "-b:a",
            "128k",
            "-shortest",
            str(dest),
        ],
        check=True,
        capture_output=True,
    )


def record_video(scene_list: list[Scene], durations: list[float], raw_video: Path) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            record_video_dir=str(raw_video.parent),
            record_video_size={"width": 1280, "height": 720},
        )
        page = context.new_page()

        for scene, duration in zip(scene_list, durations, strict=True):
            scene.action(page)
            pause(page, duration)

        video = page.video
        page.close()
        if video:
            video.save_as(str(raw_video))
        context.close()
        browser.close()

    if not raw_video.exists():
        raise RuntimeError("Video was not recorded")


def export_mp4_and_thumbnail(webm: Path) -> tuple[Path, Path]:
    mp4 = webm.with_suffix(".mp4")
    thumb = webm.parent / "demo-thumbnail.jpg"
    subprocess.run(
        [
            FFMPEG,
            "-y",
            "-i",
            str(webm),
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-crf",
            "28",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-movflags",
            "+faststart",
            str(mp4),
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            FFMPEG,
            "-y",
            "-ss",
            "8",
            "-i",
            str(webm),
            "-vframes",
            "1",
            "-q:v",
            "2",
            "-update",
            "1",
            str(thumb),
        ],
        check=True,
        capture_output=True,
    )
    return mp4, thumb


def main() -> Path:
    scene_list = scenes()

    with tempfile.TemporaryDirectory(prefix="fwc_demo_") as tmp:
        work_dir = Path(tmp)
        prepared = asyncio.run(synthesize_narration(scene_list, work_dir))
        clip_paths = [path for path, _ in prepared]
        durations = [duration for _, duration in prepared]

        raw_video = work_dir / "raw.webm"
        narrated = OUT_DIR / "fwc-talentflow-demo.webm"
        silent_backup = OUT_DIR / "fwc-talentflow-demo-silent.webm"
        full_audio = work_dir / "narration.mp3"

        print("Recording screen capture…")
        record_video(scene_list, durations, raw_video)

        print("Building narration track…")
        concat_audio(clip_paths, full_audio)

        print("Muxing video and voice…")
        mux_video_audio(raw_video, full_audio, narrated)

        if silent_backup.exists():
            silent_backup.unlink()
        raw_video.replace(silent_backup)

        print("Exporting MP4 + thumbnail for GitHub…")
        mp4, thumb = export_mp4_and_thumbnail(narrated)

    print(f"Narrated demo saved: {narrated}")
    print(f"GitHub-friendly MP4: {mp4}")
    print(f"Thumbnail: {thumb}")
    return narrated


if __name__ == "__main__":
    main()
