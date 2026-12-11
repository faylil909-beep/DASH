"""Private YouTube-audio-to-MP3 adapter for Pianist Studio.

This service accepts only explicitly supported YouTube video links, never arbitrary
network URLs. It must be called from a trusted server, not directly from a browser:
keep AUDIO_IMPORT_SERVICE_TOKEN secret on both ends of that server-to-server hop.
Only import videos you own or are permitted to process.
"""

import asyncio
import hmac
import json
import os
import re
import shutil
import tempfile
import time
import unicodedata
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

MAX_DURATION = 700.0
MAX_MP3_BYTES = 30 * 1024 * 1024
MAX_SOURCE_BYTES = 80 * 1024 * 1024
MAX_REQUEST_SECONDS = 110.0
VIDEO_ID = re.compile(r"^[a-zA-Z0-9_-]{11}$")
HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be", "www.youtu.be"}

app = FastAPI(title="Pianist Studio Audio Import", docs_url=None, redoc_url=None, openapi_url=None)
_busy = asyncio.Lock()


class ImportRequest(BaseModel):
    url: str = Field(min_length=12, max_length=2048)
    format: str = "mp3"


def canonical_youtube_url(url: str) -> str:
    """Validate *only* a single video, not playlists, channels or arbitrary URLs."""
    if not isinstance(url, str) or any(ord(c) < 32 for c in url):
        raise ValueError("Enter a valid YouTube video link.")
    try:
        p = urlsplit(url.strip())
        host = (p.hostname or "").lower()
        if p.scheme not in ("http", "https") or host not in HOSTS or p.username or p.password or p.port:
            raise ValueError("Enter a valid YouTube video link.")
        parts = p.path.strip("/").split("/")
        if host in ("youtu.be", "www.youtu.be"):
            video_id = parts[0] if len(parts) == 1 else ""
        elif p.path == "/watch":
            ids = parse_qs(p.query).get("v", [])
            video_id = ids[0] if len(ids) == 1 else ""
        elif len(parts) == 2 and parts[0] in ("shorts", "live", "embed"):
            video_id = parts[1]
        else:
            video_id = ""
        if not VIDEO_ID.fullmatch(video_id):
            raise ValueError("Enter a link to one specific YouTube video.")
        return f"https://www.youtube.com/watch?v={video_id}"
    except (ValueError, TypeError) as exc:
        raise ValueError(str(exc) or "Enter a valid YouTube video link.") from exc


def clean_title(title: str) -> str:
    """Use a Latin-1-safe header value; avoid response splitting and huge headers."""
    text = unicodedata.normalize("NFKD", str(title or "YouTube audio"))
    text = text.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[\x00-\x1f\x7f]", " ", text).strip()[:150] or "YouTube audio"


def parse_metadata(blob: bytes) -> tuple[float, str]:
    try:
        meta = json.loads(blob)
        duration = float(meta.get("duration") or 0)
    except (ValueError, TypeError, AttributeError) as exc:
        raise HTTPException(status_code=422, detail="Could not read this video's duration.") from exc
    if not 0 < duration <= MAX_DURATION:
        raise HTTPException(status_code=422, detail="Video must be 11 minutes 40 seconds or shorter.")
    if meta.get("is_live") or meta.get("live_status") in ("is_live", "is_upcoming"):
        raise HTTPException(status_code=422, detail="Live streams cannot be converted.")
    return duration, clean_title(meta.get("title", "YouTube audio"))


def inspect_mp3(path: Path) -> float:
    import subprocess
    probe = subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "a:0",
        "-show_entries", "stream=codec_name:format=duration", "-of", "json", str(path),
    ], capture_output=True, timeout=8, check=False)
    if probe.returncode:
        raise HTTPException(status_code=502, detail="MP3 verification failed.")
    try:
        info = json.loads(probe.stdout)
        streams = info.get("streams", [])
        codec = streams[0]["codec_name"] if streams else ""
        duration = float(info["format"]["duration"])
    except (KeyError, ValueError, TypeError, IndexError) as exc:
        raise HTTPException(status_code=502, detail="MP3 verification failed.") from exc
    if codec != "mp3" or not 0 < duration <= MAX_DURATION + 0.08:
        raise HTTPException(status_code=422, detail="MP3 duration or codec was invalid.")
    if not 0 < path.stat().st_size <= MAX_MP3_BYTES:
        raise HTTPException(status_code=413, detail="Converted MP3 exceeds 30 MB.")
    return duration


async def run_process(args: list[str], timeout: float, failure: str) -> bytes:
    """Run a bounded subprocess; terminate it on cancellation or timeout."""
    proc = await asyncio.create_subprocess_exec(
        *args, stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout=max(1.0, timeout))
    except (asyncio.TimeoutError, asyncio.CancelledError):
        if proc.returncode is None:
            proc.kill()
            await proc.communicate()
        raise
    if proc.returncode != 0:
        # yt-dlp may reject restricted/copyrighted/private/bot-blocked videos.
        # Do not expose raw remote error output or credentials to callers.
        raise HTTPException(status_code=422, detail=failure)
    return out


async def convert_video(url: str) -> tuple[bytes, float, str]:
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="pianist-import-") as temporary:
        workdir = Path(temporary)
        base = ["yt-dlp", "--ignore-config", "--no-playlist", "--no-warnings", "--no-cache-dir", "--js-runtimes", "node"]
        metadata = await run_process(
            base + ["--skip-download", "--dump-single-json", "--", url],
            timeout=27, failure="Video details are unavailable or access is restricted.",
        )
        source_duration, title = parse_metadata(metadata)
        remaining = MAX_REQUEST_SECONDS - (time.monotonic() - started)
        await run_process(
            base + ["--quiet", "--no-progress", "--format", "bestaudio/best",
                    "--max-filesize", str(MAX_SOURCE_BYTES),
                    "--output", str(workdir / "audio.%(ext)s"), "--", url],
            timeout=min(70.0, remaining),
            failure="YouTube did not provide an accessible audio track for this video.",
        )
        sources = [p for p in workdir.iterdir() if p.is_file() and p.name.startswith("audio.") and not p.name.endswith(".part")]
        if len(sources) != 1 or sources[0].stat().st_size > MAX_SOURCE_BYTES:
            raise HTTPException(status_code=413, detail="Source audio is unavailable or too large.")
        mp3 = workdir / "result.mp3"
        remaining = MAX_REQUEST_SECONDS - (time.monotonic() - started)
        await run_process(
            ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
             "-i", str(sources[0]), "-vn", "-map", "0:a:0", "-ac", "2", "-ar", "44100",
             "-c:a", "libmp3lame", "-b:a", "192k", "-write_xing", "1", str(mp3)],
            timeout=min(35.0, remaining), failure="Audio could not be encoded into MP3.",
        )
        duration = await asyncio.to_thread(inspect_mp3, mp3)
        return mp3.read_bytes(), min(duration, source_duration), title


@app.get("/health")
async def health():
    return {"ok": True, "ffmpeg": bool(shutil.which("ffmpeg")), "ffprobe": bool(shutil.which("ffprobe")), "yt_dlp": bool(shutil.which("yt-dlp"))}


@app.post("/import")
@app.post("/api/youtube/import")
async def import_audio(request: ImportRequest, raw_request: Request, authorization: str | None = Header(default=None)):
    token = os.getenv("AUDIO_IMPORT_SERVICE_TOKEN", "")
    if not token or not hmac.compare_digest(authorization or "", f"Bearer {token}"):
        raise HTTPException(status_code=401, detail="Unauthorized audio import.")
    if request.format != "mp3":
        raise HTTPException(status_code=415, detail="Only MP3 is supported.")
    try:
        url = canonical_youtube_url(request.url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if _busy.locked():
        raise HTTPException(status_code=429, detail="An import is already running. Try again shortly.")
    async with _busy:
        try:
            data, duration, title = await asyncio.wait_for(convert_video(url), timeout=MAX_REQUEST_SECONDS + 2)
        except asyncio.TimeoutError as exc:
            raise HTTPException(status_code=504, detail="Import timed out. Try a shorter video.") from exc
        return Response(
            content=data, media_type="audio/mpeg",
            headers={
                "X-Audio-Title": title,
                "X-Audio-Duration": f"{duration:.3f}",
                "Content-Disposition": 'attachment; filename="pianist-audio.mp3"',
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )


@app.exception_handler(Exception)
async def unexpected_error(_request: Request, error: Exception):
    if isinstance(error, HTTPException):
        return JSONResponse({"detail": error.detail}, status_code=error.status_code)
    return JSONResponse({"detail": "Audio import failed."}, status_code=502)

from fastapi.responses import FileResponse


@app.get("/learn", include_in_schema=False)
async def learn_the_song():
    """Standalone unprivileged MIDI practice room, separate from authenticated imports."""
    return FileResponse(
        Path(__file__).with_name("learn.html"),
        media_type="text/html",
        headers={"Cache-Control": "public, max-age=300", "X-Content-Type-Options": "nosniff"},
    )


@app.get("/learn-integration.js", include_in_schema=False)
async def pianist_studio_learn_integration():
    """Script for the existing first-party Pianist Studio shell to embed Learn Mode."""
    return FileResponse(
        Path(__file__).with_name("learn-integration.js"),
        media_type="application/javascript",
        headers={"Cache-Control": "public, max-age=300", "X-Content-Type-Options": "nosniff", "Access-Control-Allow-Origin": "https://pianist-studio-fay.lil-fay-1142.chatgpt.site"},
    )
