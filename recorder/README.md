# Pianist Studio — Record Screen + Computer Audio → shareable MP4

This is an **optional add-on to the existing Pianist Studio**, not a standalone replacement for its original mechanical piano renderer. It adds a **Record Screen** toolbar button to the site when the existing site loads `recorder.js`. The original piano, graphics, MIDI conversion and YouTube audio importer are unchanged.

## Install in the existing site

Insert before `</body>` in the *actual Pianist Studio source page* (`dist/index.html`):

```html
<script defer src="https://pianist-youtube-importer.onrender.com/recorder.js"></script>
```

Only a site owner with editor/deployment access can publish this line. Publishing the recorder's files on Render alone **does not install the button on the original Sites URL**. If the Sites CSP blocks cross-origin scripts, serve the JS from the site's own assets and use `/recorder.js` as the script source instead.

## How it works

1. Click **Record Screen** in the existing toolbar. All capture starts after this user action.
2. Pick a screen, window, or tab. Choose to share audio in the system picker. Desktop Chrome/Edge tab sharing is often the most reliable sound source. Chrome on some newer macOS versions also offers system audio. The app validates that a live audio track was actually provided rather than promising unsupported capture.
3. Start; pause/resume or stop. A timer and a local video preview are provided.
4. When the browser supports native MP4 recording, immediately download a real MP4. The recorder verifies that the container has an `ftyp` box rather than changing a WebM filename extension.
5. On browsers that only record WebM, click **Convert to MP4**. A confirmation explains that the video will be uploaded to the Render converter. The converter only accepts WebM, checks duration and size, encodes H.264 video + AAC audio to a real MP4, and deletes its temporary files. The fallback is limited to 3 minutes / 60 MiB; native MP4 recordings may be up to 700 seconds. No upload occurs without explicit action.
6. Click **Download MP4** or **Share** via the Web Share API (where supported). You can also download and upload manually to TikTok, Instagram, YouTube, Discord, etc.

The recorder never uploads anything unless the user confirms online WebM-to-MP4 conversion. It does not request a microphone, although the operating system's shared-audio picker may offer multiple audio sources. Browser/OS restrictions determine which audio sources actually exist.

## Files

- `recorder.js` — self-contained, responsive browser recorder and MP4 exporter, no dependencies.
- `recorder_backend.py` — limited MP4 conversion API, installed into the existing FastAPI importer via `install_recorder(app, _busy)`.
- `app.py` (existing file) — add import+install, preserve the YouTube service.
- `Dockerfile` (existing file) — add `COPY recorder_backend.py ./` and `COPY recorder.js ./`.

Render serves `GET /recorder.js` and `POST /api/recorder/mp4`. The actual Sites page must import the JavaScript to display the toolbar action.

## Security and limits

- HTTPS + interactive screen sharing consent; no silent background capture.
- Audio-track presence checked; if unavailable, fail clearly by default.
- Remote transcoding accepts only requests identifying the intended Pianist Studio origin, WebM media, 60 MiB or smaller and at most 3 minutes; globally serialized with the existing audio-importer lock. Browser Origin checking is not a substitute for identity-based authentication against non-browser clients. For high-traffic production use, put the transcoder behind an authenticated same-origin gateway or add robust abuse prevention. This endpoint is intended for a small personal site.
- FFmpeg commands never use caller-supplied file paths, network URLs or shell commands. Conversion has a deadline and temporary files are removed.

This feature does **not** create direct social-media login/upload integrations. It produces an MP4 that can be downloaded and shared via the browser's supported APIs.
