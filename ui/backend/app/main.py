from fastapi import FastAPI, UploadFile, File, Form, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional
import uvicorn

from . import jobs, diagnose, benchmark

app = FastAPI(title="VeriFoam UI API")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/api/diagnose")
async def post_diagnose(
    background_tasks: BackgroundTasks,
    case_zip: UploadFile = File(...),
    solver_log: Optional[UploadFile] = File(None),
    pasted_log: Optional[str] = Form(None)
):
    if not case_zip.filename.endswith(".zip"):
        raise HTTPException(status_code=400, detail="case_zip must be a .zip file")
    
    # Read files into memory before request ends
    zip_bytes = await case_zip.read()
    log_bytes = await solver_log.read() if solver_log else None
    
    job_id = jobs.create_job()
    background_tasks.add_task(
        diagnose.handle_diagnosis_upload,
        job_id,
        zip_bytes,
        log_bytes,
        pasted_log
    )
    return {"job_id": job_id, "status": "queued"}

@app.get("/api/diagnose/{job_id}")
async def get_job_status(job_id: str):
    job = jobs.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job.to_dict()

@app.get("/api/diagnose/{job_id}/result")
async def get_job_result(job_id: str):
    job = jobs.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != jobs.JobStatus.DONE:
        raise HTTPException(status_code=400, detail=f"Job status is {job.status}")
    if not job.result:
        raise HTTPException(status_code=500, detail="Job marked as DONE but result is missing")
    return job.result

@app.get("/api/benchmark/summary")
async def get_benchmark_summary():
    return benchmark.get_summary()

@app.get("/api/benchmark/cases")
async def get_benchmark_cases():
    return benchmark.list_cases()

@app.get("/api/benchmark/cases/{case_id}")
async def get_benchmark_case(case_id: str):
    data = benchmark.get_case(case_id)
    if not data:
        raise HTTPException(status_code=404, detail="Case not found")
    return data

@app.get("/api/health")
async def health():
    return {"ok": True, "frozen_pipeline": True}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
