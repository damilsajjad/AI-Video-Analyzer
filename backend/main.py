import os
import shutil
import uuid
from typing import Optional
from fastapi import FastAPI, BackgroundTasks, UploadFile, File, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.core.jobs import create_job, get_job, get_job_transcript, process_job_background, TEMP_DIR

app = FastAPI(title="AI Video Analyzer API", version="2.0")

# Setup CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Health Check ─────────────────────────────────────────────────────────────

@app.get("/api/health")
def health_check():
    return {"status": "ok", "message": "FastAPI backend is running"}

# ─── Submit via URL (JSON body) ───────────────────────────────────────────────

class JobUrlRequest(BaseModel):
    url: str

@app.post("/api/jobs/url")
def submit_url_job(body: JobUrlRequest, background_tasks: BackgroundTasks):
    """
    Accepts a JSON body: { "url": "https://youtu.be/..." }
    Creates a background job to download, extract audio, and transcribe.
    """
    if not body.url.strip():
        raise HTTPException(status_code=400, detail="URL cannot be empty.")

    job_id = create_job()
    os.makedirs(TEMP_DIR, exist_ok=True)
    background_tasks.add_task(process_job_background, job_id, url=body.url.strip())
    return {"job_id": job_id}

# ─── Submit via File Upload (multipart/form-data) ────────────────────────────

@app.post("/api/jobs/upload")
def submit_upload_job(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    """
    Accepts a multipart form-data upload with a video file under the 'file' key.
    Creates a background job to extract audio and transcribe.
    """
    job_id = create_job()
    os.makedirs(TEMP_DIR, exist_ok=True)

    file_ext = os.path.splitext(file.filename)[1] if file.filename else ".mp4"
    upload_id = str(uuid.uuid4())
    upload_path = os.path.join(TEMP_DIR, f"upload_{upload_id}{file_ext}")

    try:
        with open(upload_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save uploaded file: {str(e)}")

    background_tasks.add_task(process_job_background, job_id, local_file_path=upload_path)
    return {"job_id": job_id}

# ─── Legacy combined endpoint (kept for backwards compatibility) ──────────────

@app.post("/api/jobs")
async def submit_job_legacy(request: Request, background_tasks: BackgroundTasks):
    """
    Legacy combined endpoint. Delegates to the correct handler based on Content-Type.
    Accepts JSON body with 'url' OR multipart form with 'file'.
    """
    content_type = request.headers.get("content-type", "")

    if "application/json" in content_type:
        body = await request.json()
        url = body.get("url", "").strip()
        if not url:
            raise HTTPException(status_code=400, detail="JSON body must contain a non-empty 'url' field.")
        job_id = create_job()
        os.makedirs(TEMP_DIR, exist_ok=True)
        background_tasks.add_task(process_job_background, job_id, url=url)
        return {"job_id": job_id}

    elif "multipart/form-data" in content_type:
        form = await request.form()
        file: UploadFile = form.get("file")
        if not file:
            raise HTTPException(status_code=400, detail="Multipart form must contain a 'file' field.")
        job_id = create_job()
        os.makedirs(TEMP_DIR, exist_ok=True)
        file_ext = os.path.splitext(file.filename)[1] if file.filename else ".mp4"
        upload_path = os.path.join(TEMP_DIR, f"upload_{uuid.uuid4()}{file_ext}")
        try:
            with open(upload_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to save file: {str(e)}")
        background_tasks.add_task(process_job_background, job_id, local_file_path=upload_path)
        return {"job_id": job_id}

    else:
        raise HTTPException(
            status_code=400,
            detail="Use Content-Type: application/json (with 'url') or multipart/form-data (with 'file')."
        )

# ─── Job Status & Transcript ──────────────────────────────────────────────────

@app.get("/api/jobs/{job_id}")
def check_job_status(job_id: str):
    """Checks the status of a specific job."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job

@app.get("/api/jobs/{job_id}/transcript")
def get_transcript(job_id: str):
    """Retrieves the finished transcript for a specific job."""
    transcript = get_job_transcript(job_id)
    if transcript is None:
        job = get_job(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        if job["status"] in ("processing", "pending"):
            raise HTTPException(status_code=400, detail="Job is still processing")
        if job["status"] == "error":
            raise HTTPException(status_code=400, detail=f"Job failed: {job['error']}")
        raise HTTPException(status_code=404, detail="Transcript not found")
    return {"transcript": transcript}

# ─── Static Frontend ──────────────────────────────────────────────────────────

frontend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))
if os.path.exists(frontend_dir):
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
else:
    print(f"Warning: Frontend directory '{frontend_dir}' not found.")
