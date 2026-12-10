# Pianist Studio — private audio importer

This is the **server-to-server** importer for the Pianist Studio YouTube → MP3 → MIDI → original piano workflow. It accepts one public, permitted YouTube video link (including Shorts and YouTube Music URLs), downloads its available audio with standard `yt-dlp`, and produces verified MPEG Layer III with FFmpeg. The existing Pianist Studio frontend performs MIDI transcription and original robotic-piano playback; this service does not perform either of those stages.

## Security and limits

* `POST /import` (alias `/api/youtube/import`) requires `Authorization: Bearer <AUDIO_IMPORT_SERVICE_TOKEN>`; never put the token in frontend code.
* JSON body: `{ "url": "https://www.youtube.com/watch?v=...", "format": "mp3" }`.
* Response is `audio/mpeg` bytes, with `X-Audio-Title` and `X-Audio-Duration` headers; error responses are JSON.
* No arbitrary URLs or playlists; duration maximum **700 s**, MP3 size maximum **30 MiB**; single active import, bounded subprocesses and temporary files.
* `GET /health` works without a token.
* It cannot retrieve private, DRM-protected, age-restricted or otherwise inaccessible videos, and does not try to circumvent access restrictions. Only process material you own or have permission to use.

## Render

Deploy the Dockerfile as a **web service** with a free plan while prototyping. Configure `AUDIO_IMPORT_SERVICE_TOKEN` as a long, randomly generated secret environment variable, and do not log or expose it. The service may sleep on a free plan; imports can time out and YouTube may block extraction from cloud hosts. Check actual endpoint functionality before promising direct import works. A continuously available or higher-resource plan may cost money.

## Connecting Pianist Studio

Its existing same-origin worker proxy needs server-side configuration:

* `AUDIO_IMPORT_SERVICE_URL` — the complete endpoint, e.g. `https://YOUR-SERVICE.onrender.com/import`.
* `AUDIO_IMPORT_SERVICE_TOKEN` — **the same** token set on Render.

Neither may be embedded in browser JavaScript. The site status endpoint should return `available: true` only after both settings exist. Test a permitted YouTube video end-to-end and verify that the original piano actually starts playing.
