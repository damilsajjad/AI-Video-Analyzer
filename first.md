# Product Requirements Document
## AI Video Analyzer (v2 — Python Backend + JavaScript Frontend)

**Author:** Damil
**Version:** 2.0
**Date:** July 2026

---

## 1. Overview

### 1.1 Purpose
AI Video Analyzer is a web app that takes a video — either uploaded directly or given as a URL — and produces a text transcript of its spoken audio. This version separates the app into a **Python backend** (handles all processing) and a **JavaScript frontend** (handles everything the user sees and clicks), talking to each other through a JSON API. This is a more standard, production-style architecture than the earlier single-file Streamlit version.

### 1.2 Why Split Backend and Frontend?
In the original version, Streamlit handled both the UI and the processing logic in one Python process. That's fast to build but limits how the UI can look and behave. Splitting the app means:
- The backend can be swapped, scaled, or reused (e.g., by a mobile app later) without touching the UI.
- The frontend can be styled and made interactive freely, using normal web technologies.
- The two pieces communicate purely through a defined JSON API, which is how most real-world products are built.

### 1.3 Goals
- User can paste a video URL **or** upload a video file, from the browser.
- Backend downloads the video (if URL), extracts audio, compresses when needed, and transcribes it.
- Frontend shows live progress (downloading → converting → transcribing → done) and displays the final transcript.
- Communication between frontend and backend happens entirely over a JSON REST API.

### 1.4 Non-Goals (v1)
- No user accounts/login.
- No speaker diarization or translation.
- No persistent database — jobs and transcripts are temporary/in-memory or on-disk for the session.

---

## 2. Why This Needs an Async "Job" Design

This is the most important architectural decision in this version, so it's worth explaining clearly.

A normal web request (like loading a page) finishes in milliseconds. But transcribing a 10-minute video can take **1–5 minutes**. If the frontend sends a request and just waits for one response, the connection will likely time out, and the user gets no feedback in the meantime.

The standard fix: the backend doesn't do the work immediately inside the request. Instead:

1. Frontend sends the video/URL → backend immediately replies with a **job ID** and starts processing in the background.
2. Frontend **polls** (asks every couple of seconds) "is job X done yet?" using that job ID.
3. Once the backend finishes, the next poll returns the transcript.

This keeps every individual request fast, while the actual video processing happens independently in the background.

---

## 3. User Flow

```
 Browser (JS Frontend)                      Server (Python Backend)
 ───────────────────────                    ─────────────────────────
 1. User pastes URL or
    selects a file
          │
          ▼
 2. POST /api/jobs  ───────────────────►   3. Create job (status: "pending")
    (url or file)                             Return job_id immediately
          │                                          │
          ▼                                          ▼
 4. Show "Processing..."                    5. Background task starts:
    Start polling every 2s                     - download video (if URL)
          │                                     - compress if large
          │                                     - extract audio (MP3)
          │                                     - transcribe (Whisper)
          │                                     - update job status
          ▼
 6. GET /api/jobs/{id}  ───────────────►    7. Return current status
    (repeat until "done")                      ("pending"/"processing"/"done"/"error")
          │
          ▼
 8. When status = "done":
    GET /api/jobs/{id}/transcript ────────►  9. Return transcript text
          │
          ▼
 10. Display transcript,
     allow download as .txt
```

---

## 4. Functional Requirements

| ID | Requirement | Priority |
|----|-------------|----------|
| FR1 | User can submit a video URL from the browser | Must |
| FR2 | User can upload a video file from the browser | Must |
| FR3 | Backend creates a job and returns a job ID immediately (non-blocking) | Must |
| FR4 | Backend downloads the video via `yt-dlp` if a URL was given | Must |
| FR5 | Backend compresses large videos before processing | Should |
| FR6 | Backend extracts audio (MP3) from the video via `ffmpeg` | Must |
| FR7 | Backend transcribes the audio via `faster-whisper` | Must |
| FR8 | Frontend polls job status and updates the UI live | Must |
| FR9 | Frontend displays the transcript once the job is done | Must |
| FR10 | Frontend allows downloading the transcript as `.txt` | Should |
| FR11 | Backend returns clear error states (bad URL, failed download, etc.) via the job status | Must |
| FR12 | API responses are JSON only — no HTML rendered by the backend | Must |

---

## 5. Non-Functional Requirements

- **Responsiveness:** Every API call (creating a job, checking status) should return in under 500ms — the heavy work always happens in the background, never inside a request.
- **Statelessness of API calls:** Each request is self-contained; the backend doesn't rely on browser sessions/cookies for v1.
- **CORS:** Since frontend and backend are separate applications (possibly on different ports/domains during development), the backend must allow cross-origin requests from the frontend's origin.
- **Cleanup:** Temporary video/audio files should be deleted after a job completes (or after a timeout) to avoid disk bloat.
- **Simplicity first:** No database required for v1 — job status can live in memory (a Python dict) since this is a single-instance app. This will need to change if deployed with multiple backend workers.

---

## 6. Tech Stack

| Layer | Tool | Reason |
|-------|------|--------|
| Backend framework | **FastAPI** | Python-native, built-in JSON handling, async support out of the box, automatic API docs — the standard choice for a Python JSON API |
| Background jobs | **FastAPI `BackgroundTasks`** (v1) → Celery/Redis (later if needed) | `BackgroundTasks` is enough for a single-user/low-traffic app; no extra infrastructure needed to start |
| Video download | **yt-dlp** | Reliable, actively maintained, supports many platforms |
| Audio/video processing | **ffmpeg** | Standard tool for extraction + compression |
| Transcription | **faster-whisper** | Fast, accurate, works well on CPU |
| Frontend | **Vanilla JavaScript (HTML/CSS/JS)** | No build tools or frameworks needed for a small UI like this — a single `index.html` + `script.js` calling the API with `fetch()` is enough for v1 |
| Frontend ↔ Backend | **JSON over REST (`fetch` API)** | Standard, framework-free way for JS to talk to a Python API |

### 6.1 Note on Frontend Choice
Plain JavaScript is recommended for v1 because the UI is simple (a form, a progress indicator, a text box). If the app grows to include things like transcript history, editing, or multiple pages, migrating to a small framework like React becomes worth the setup cost — but isn't needed yet.

---

## 7. API Design

| Method | Endpoint | Purpose | Response |
|--------|----------|---------|----------|
| `POST` | `/api/jobs` | Submit a URL or upload a file to start a new job | `{ "job_id": "..." }` |
| `GET` | `/api/jobs/{job_id}` | Check job status | `{ "status": "pending" \| "processing" \| "done" \| "error", "step": "downloading" \| "extracting_audio" \| "transcribing" }` |
| `GET` | `/api/jobs/{job_id}/transcript` | Get the finished transcript | `{ "transcript": "..." }` |

All responses are JSON. The frontend never receives HTML from the backend — it builds all UI itself and only exchanges data.

---

## 8. Repository Structure (Monorepo)

```
ai-video-analyzer/
├── backend/
│   ├── main.py              # FastAPI app, defines API routes
│   ├── core/
│   │   ├── downloader.py    # yt-dlp
│   │   ├── converter.py     # ffmpeg
│   │   ├── transcriber.py   # faster-whisper
│   │   └── jobs.py          # in-memory job store + background processing
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── script.js            # calls the backend API via fetch()
└── README.md
```

Backend and frontend stay in the same repo but run as two separate processes during development (e.g., backend on port 8000, frontend served on port 5500 or similar).

---

## 9. Milestones / Suggested Timeline

| Phase | Task | Estimated Time |
|-------|------|-----------------|
| 1 | Set up FastAPI project, basic `/api/jobs` endpoint (no real processing yet) | 1 day |
| 2 | Wire in `yt-dlp` download + job status updates | 1–2 days |
| 3 | Wire in `ffmpeg` audio extraction + compression | 1 day |
| 4 | Wire in `faster-whisper` transcription | 1–2 days |
| 5 | Build background task flow (submit → process → update status) | 1 day |
| 6 | Build plain JS frontend: form, polling logic, transcript display | 2 days |
| 7 | Handle CORS, error states, edge cases | 1 day |
| 8 | End-to-end testing with real videos | 1–2 days |

**Total estimate:** ~10–12 days for a working v1.

---

## 10. Success Metrics

- User can submit a video (URL or upload) from the browser and get a transcript without the page freezing or timing out.
- The frontend accurately reflects job progress at each stage.
- API responses are fast (under 500ms) regardless of how long the actual transcription takes.
- No crashes on common failure cases (bad URL, unsupported site, oversized file).

---

## 11. Risks & Assumptions

- **Assumption:** Single backend instance, single user at a time is acceptable for v1 — in-memory job storage won't survive a server restart or work across multiple backend processes.
- **Risk:** If deployed with multiple workers (e.g., behind a load balancer), the in-memory job dictionary breaks, since each worker has its own memory. This would require moving job state to Redis or a database — noted as a v2 concern, not a v1 blocker.
- **Risk:** CORS misconfiguration is the most common early bug when frontend and backend are on different origins — needs to be set up correctly from day one.
- **Risk:** Long transcription jobs (very long videos) may need a job timeout/cancellation mechanism to avoid resource buildup.

---

## 12. Future Enhancements (v2+)

- Move job storage to Redis for multi-worker support.
- Add a proper task queue (Celery or similar) instead of `BackgroundTasks`.
- Add transcript summarization (this is where "Analyzer" becomes literal — not just a transcript, but insights).
- Add speaker diarization and multi-language translation.
- Add a lightweight database to store transcript history per session.