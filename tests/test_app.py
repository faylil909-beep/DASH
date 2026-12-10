import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app


@pytest.mark.parametrize("url", [
    "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=18",
    "https://music.youtube.com/watch?v=dQw4w9WgXcQ",
    "https://m.youtube.com/watch?v=dQw4w9WgXcQ",
    "https://youtu.be/dQw4w9WgXcQ",
    "https://www.youtube.com/shorts/dQw4w9WgXcQ",
])
def test_canonical(url):
    assert app.canonical_youtube_url(url) == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


@pytest.mark.parametrize("url", [
    "https://youtube.com.evil.com/watch?v=dQw4w9WgXcQ",
    "file:///etc/passwd",
    "http://127.0.0.1:9999/watch?v=dQw4w9WgXcQ",
    "https://youtube.com/playlist?list=abc",
    "https://youtube.com/watch?v=invalid",
    "https://user:pass@youtube.com/watch?v=dQw4w9WgXcQ",
    "https://youtu.be/dQw4w9WgXcQ/extra",
    "https://youtube.com/watch?v=dQw4w9WgXcQ&v=anotherID123",
])
def test_reject_url(url):
    with pytest.raises(ValueError):
        app.canonical_youtube_url(url)


def test_duration_boundary():
    assert app.parse_metadata(json.dumps({"duration": 700, "title": "Works"}).encode()) == (700, "Works")
    with pytest.raises(app.HTTPException):
        app.parse_metadata(json.dumps({"duration": 700.01}).encode())
    with pytest.raises(app.HTTPException):
        app.parse_metadata(json.dumps({"duration": 0}).encode())
    with pytest.raises(app.HTTPException):
        app.parse_metadata(json.dumps({"duration": 40, "is_live": True}).encode())


def test_token_auth_and_response(monkeypatch):
    client = TestClient(app.app)
    monkeypatch.setenv("AUDIO_IMPORT_SERVICE_TOKEN", "dummy-secret-for-tests")
    body = {"url": "https://youtu.be/dQw4w9WgXcQ", "format": "mp3"}
    assert client.post("/import", json=body).status_code == 401
    assert client.post("/import", json=body, headers={"Authorization": "Bearer wrong"}).status_code == 401
    key = {"Authorization": "Bearer dummy-secret-for-tests"}
    assert client.post("/import", json={**body, "url": "https://example.com"}, headers=key).status_code == 400
    assert client.post("/import", json={**body, "format": "wav"}, headers=key).status_code == 415
    async def pretend_video(url):
        assert url == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        return b"pretend-mp3", 3.456, "Test Song"
    monkeypatch.setattr(app, "convert_video", pretend_video)
    result = client.post("/api/youtube/import", json=body, headers=key)
    assert result.status_code == 200
    assert result.content == b"pretend-mp3"
    assert result.headers["content-type"] == "audio/mpeg"
    assert result.headers["x-audio-duration"] == "3.456"
    assert result.headers["x-audio-title"] == "Test Song"


def test_mp3_verify_actual_codec():
    import subprocess
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "real.mp3"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=2.0", "-ar", "44100", "-c:a", "libmp3lame", str(path)], check=True)
        duration = app.inspect_mp3(path)
        assert 1.99 < duration < 2.1
        assert path.read_bytes()[:3] == b"ID3"
