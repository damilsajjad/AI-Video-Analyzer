import os
import uuid
import shutil
import logging
from typing import Dict, Optional, Any
from backend.core.downloader import download_video
from backend.core.converter import extract_audio
from backend.core.transcriber import transcribe_audio

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("jobs")

# In-memory store for jobs
# Scheme: { job_id: { "status": str, "step": str, "error": str, "transcript": str } }
jobs_db: Dict[str, Dict[str, Any]] = {}

# Folder to store temporary files during processing
TEMP_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "temp"))

def get_job(job_id: str) -> Optional[Dict[str, Any]]:
    """Retrieves job state from memory."""
    return jobs_db.get(job_id)

def get_job_transcript(job_id: str) -> Optional[str]:
    """Retrieves the final transcript of a finished job."""
    job = jobs_db.get(job_id)
    if job and job.get("status") == "done":
        return job.get("transcript")
    return None

def create_job() -> str:
    """Creates a pending job and returns its unique ID."""
    job_id = str(uuid.uuid4())
    jobs_db[job_id] = {
        "status": "pending",
        "step": "initializing",
        "error": None,
        "transcript": None
    }
    return job_id

def process_job_background(job_id: str, url: Optional[str] = None, local_file_path: Optional[str] = None):
    """
    Background worker function that downloads, processes, and transcribes.
    Runs inside a FastAPI BackgroundTask or a separate thread.
    """
    logger.info(f"Starting background job: {job_id}")
    
    # Initialize job paths
    job_dir = os.path.join(TEMP_DIR, job_id)
    os.makedirs(job_dir, exist_ok=True)
    
    video_path = None
    audio_path = os.path.join(job_dir, "extracted_audio.mp3")
    
    try:
        # Step 1: Get Video (Download or use uploaded file)
        jobs_db[job_id]["status"] = "processing"
        
        if url:
            logger.info(f"Job {job_id}: Downloading from URL {url}")
            jobs_db[job_id]["step"] = "downloading"
            video_path = download_video(url, job_dir)
        elif local_file_path:
            logger.info(f"Job {job_id}: Using uploaded file {local_file_path}")
            video_path = local_file_path
        else:
            raise ValueError("No video URL or file provided.")
            
        # Step 2: Extract Audio
        logger.info(f"Job {job_id}: Extracting audio from {video_path}")
        jobs_db[job_id]["step"] = "extracting_audio"
        extract_audio(video_path, audio_path)
        
        # Step 3: Transcribe
        logger.info(f"Job {job_id}: Transcribing audio {audio_path}")
        jobs_db[job_id]["step"] = "transcribing"
        transcript = transcribe_audio(audio_path, model_size="base")
        
        # Step 4: Complete
        jobs_db[job_id]["transcript"] = transcript
        jobs_db[job_id]["status"] = "done"
        jobs_db[job_id]["step"] = "completed"
        logger.info(f"Job {job_id}: Complete!")
        
    except Exception as e:
        logger.error(f"Error in job {job_id}: {str(e)}", exc_info=True)
        jobs_db[job_id]["status"] = "error"
        jobs_db[job_id]["error"] = str(e)
        jobs_db[job_id]["step"] = "failed"
        
    finally:
        # Cleanup temporary files for this job to save disk space
        logger.info(f"Job {job_id}: Cleaning up files in {job_dir}")
        try:
            # Delete the job temp folder
            if os.path.exists(job_dir):
                shutil.rmtree(job_dir)
                
            # If a local uploaded file was passed and it's outside the job temp folder, delete it
            if local_file_path and os.path.exists(local_file_path) and not local_file_path.startswith(job_dir):
                os.remove(local_file_path)
        except Exception as cleanup_error:
            logger.warning(f"Failed to cleanup files for job {job_id}: {cleanup_error}")
