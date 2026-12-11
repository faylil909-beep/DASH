"""Optional, resource-limited video/WebM -> real H.264/AAC MP4 export.

Used only after the recorder user explicitly clicks online conversion.
Not part of the private YouTube importer; no browser access to its secret token.
"""
from __future__ import annotations

import asyncio
import json
import shutil
import tempfile
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

SITE_ORIGIN = "https://pianist-studio-fay.lil-fay-1142.chatgpt.site"
MAX_UPLOAD_BYTES = 60 * 1024 * 1024
MAX_OUTPUT_BYTES = 70 * 1024 * 1024
MAX_DURATION_SECONDS = 180
MAX_FFMPEG_SECONDS = 110


def install_recorder(app: FastAPI, shared_busy: asyncio.Lock):
    """Install endpoint while preserving existing audio-importer routes."""
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[SITE_ORIGIN],
        allow_credentials=False,
        allow_methods=["POST", "OPTIONS"],
        allow_headers=["Content-Type"],
        expose_headers=["Content-Disposition"],
        max_age=600,
    )

    @app.post("/api/recorder/mp4", include_in_schema=False)
    async def convert_screen_recording(request: Request):
        if request.headers.get("origin") != SITE_ORIGIN:
            raise HTTPException(status_code=403, detail="This exporter is only available inside Pianist Studio.")
        if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "video/webm":
            raise HTTPException(status_code=415, detail="Only original WebM screen recordings can be converted.")
        length = request.headers.get("content-length")
        if length and (not length.isdigit() or int(length) > MAX_UPLOAD_BYTES):
            raise HTTPException(status_code=413, detail="Recording is too large (maximum 60 MB).")
        if shared_busy.locked():
            raise HTTPException(status_code=429, detail="The converter is busy. Please retry shortly.")

        # A single ffmpeg process at a time, shared with the YouTube importer.
        async with shared_busy:
            work = tempfile.TemporaryDirectory(prefix="pianist-screen-export-")
            input_path = Path(work.name) / "source.webm"
            result_path = Path(work.name) / "export.mp4"
            keep_for_response = False
            try:
                size = 0
                with input_path.open("wb") as f:
                    async for chunk in request.stream():
                        size += len(chunk)
                        if size > MAX_UPLOAD_BYTES:
                            raise HTTPException(status_code=413, detail="Recording is too large (maximum 60 MB).")
                        f.write(chunk)
                if size < 256:
                    raise HTTPException(status_code=422, detail="Recording is empty or incomplete.")
                with input_path.open("rb") as f:
                    if f.read(4) != b"\x1a\x45\xdf\xa3":
                        raise HTTPException(status_code=415, detail="This file is not a valid WebM recording.")

                probe = await _cmd(
                    ["ffprobe", "-v", "error", "-f", "matroska", "-show_entries", "format=duration:stream=codec_type,codec_name", "-of", "json", str(input_path)],
                    timeout=8,
                )
                if probe.returncode:
                    raise HTTPException(status_code=422, detail="Recording could not be read.")
                try:
                    details = json.loads(probe.stdout)
                    raw_duration = details.get("format", {}).get("duration")
                    duration = float(raw_duration) if raw_duration not in (None, "N/A") else None
                    streams = details["streams"]
                except (KeyError, TypeError, ValueError, OverflowError):
                    raise HTTPException(status_code=422, detail="Recording metadata could not be verified.")
                if duration is not None and not 0 < duration <= MAX_DURATION_SECONDS + 0.5:
                    raise HTTPException(status_code=422, detail="Online MP4 export supports clips up to 3 minutes.")
                if not any(s.get("codec_type") == "video" for s in streams):
                    raise HTTPException(status_code=422, detail="Recording does not contain video.")
                if not any(s.get("codec_type") == "audio" for s in streams):
                    raise HTTPException(status_code=422, detail="The recording does not contain computer audio.")

                completed = await _cmd(
                    ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-f", "matroska", "-i", str(input_path),
                     "-map", "0:v:0", "-map", "0:a:0", "-vf",
                     "scale=w='min(1280,iw)':h='min(720,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2,format=yuv420p",
                     "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24", "-threads", "1",
                     "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-t", str(MAX_DURATION_SECONDS), str(result_path)],
                    timeout=MAX_FFMPEG_SECONDS,
                )
                if completed.returncode or not result_path.is_file():
                    raise HTTPException(status_code=422, detail="The recording could not be encoded as MP4.")
                if not 0 < result_path.stat().st_size <= MAX_OUTPUT_BYTES:
                    raise HTTPException(status_code=413, detail="Converted MP4 exceeds the export size limit.")
                with result_path.open("rb") as f:
                    first = f.read(12)
                if first[4:8] != b"ftyp":
                    raise HTTPException(status_code=502, detail="MP4 container verification failed.")
                # A verified MP4 container and proper codec names; don't relabel WebM as MP4.
                converted_probe = await _cmd(
                    ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name", "-of", "json", str(result_path)], timeout=8
                )
                try:
                    formats = json.loads(converted_probe.stdout)["streams"]
                except (ValueError, KeyError, TypeError):
                    raise HTTPException(status_code=502, detail="MP4 verification failed.")
                if converted_probe.returncode or not any(s.get("codec_name") == "h264" for s in formats) or not any(s.get("codec_name") == "aac" for s in formats):
                    raise HTTPException(status_code=502, detail="MP4 H.264/AAC verification failed.")
                keep_for_response = True
                return FileResponse(
                    path=result_path,
                    media_type="video/mp4",
                    filename="Pianist-Studio-Recording.mp4",
                    headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
                    background=BackgroundTask(work.cleanup),
                )
            except asyncio.TimeoutError:
                raise HTTPException(status_code=504, detail="MP4 conversion timed out. Try a shorter clip.")
            finally:
                # Successful FileResponse needs the files until its background callback runs.
                # On any unsuccessful path, clean up immediately.
                if not keep_for_response:
                    work.cleanup()


async def _cmd(args: list[str], timeout: float):
    p = await asyncio.create_subprocess_exec(
        *args, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    try:
        out, err = await asyncio.wait_for(p.communicate(), timeout=timeout)
    except (asyncio.TimeoutError, asyncio.CancelledError):
        if p.returncode is None:
            p.kill()
            await p.communicate()
        raise
    return type("CommandResult", (), {"returncode": p.returncode, "stdout": out, "stderr": err})
