import uuid
import json
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Dict, Optional

JOBS_DIR = Path(__file__).resolve().parents[1] / "jobs"

class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    ERROR = "error"

class Job:
    def __init__(self, job_id: str, status: JobStatus = JobStatus.QUEUED, stage: str = "queued"):
        self.job_id = job_id
        self.status = status
        self.stage = stage
        self.started_at = datetime.now(timezone.utc).isoformat()
        self.finished_at: Optional[str] = None
        self.error: Optional[str] = None
        self.result: Optional[dict] = None

    def to_dict(self):
        return {
            "job_id": self.job_id,
            "status": self.status.value,
            "stage": self.stage,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "error": self.error
        }

# In-memory job storage
_jobs: Dict[str, Job] = {}

def create_job() -> str:
    job_id = str(uuid.uuid4())
    job = Job(job_id)
    _jobs[job_id] = job
    save_job(job)
    return job_id

def get_job(job_id: str) -> Optional[Job]:
    if job_id in _jobs:
        return _jobs[job_id]
    
    # Try loading from disk
    job_path = JOBS_DIR / f"{job_id}.json"
    if job_path.exists():
        try:
            data = json.loads(job_path.read_text())
            job = Job(data["job_id"], JobStatus(data["status"]), data["stage"])
            job.started_at = data["started_at"]
            job.finished_at = data["finished_at"]
            job.error = data["error"]
            
            # If done, load result if it exists separately or in the same file?
            # Specification says "persist the final JSON to ...jobs/{job_id}.json"
            # So the result should be in there if it's DONE.
            if job.status == JobStatus.DONE:
                # The result is the full enriched JSON.
                # Let's assume we save the full result in the job file for simplicity, 
                # OR we have a separate result file.
                # The contract for GET /result says it returns the enriched diagnosis JSON.
                # So we should store it.
                job.result = data.get("result")
                
            _jobs[job_id] = job
            return job
        except (json.JSONDecodeError, IOError, KeyError):
            return None
    return None

def update_job(job_id: str, status: JobStatus = None, stage: str = None, error: str = None, result: dict = None):
    job = get_job(job_id)
    if not job:
        return
    
    if status:
        job.status = status
    if stage:
        job.stage = stage
    if error:
        job.error = error
    if result:
        job.result = result
        
    if job.status in (JobStatus.DONE, JobStatus.ERROR):
        job.finished_at = datetime.now(timezone.utc).isoformat()
        
    save_job(job)

def save_job(job: Job):
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    job_path = JOBS_DIR / f"{job.job_id}.json"
    data = job.to_dict()
    if job.result:
        data["result"] = job.result
    job_path.write_text(json.dumps(data, indent=2))
