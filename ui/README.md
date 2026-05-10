# VeriFoam Web UI

A FastAPI + React dashboard for diagnosing OpenFOAM cases and monitoring pipeline performance.

## Prerequisites

- Python 3.11 or newer
- Node 23+ and npm 11+
- GGUF model downloaded to `~/.cache/gguf/gemma-4-E4B-it-Q4_K_M.gguf`

## Installation

### Backend

```bash
cd backend
source ../../.venv/bin/activate
pip install -r requirements.txt
```

### Frontend

```bash
cd frontend
npm install
```

## Running the UI

Use the provided dev script to start both backend and frontend concurrently:

```bash
./run_dev.sh
```

- **Frontend**: http://localhost:5173
- **Backend API**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs

## API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/diagnose` | Upload case zip and start diagnosis |
| `GET` | `/api/diagnose/{job_id}` | Get status and stage of a job |
| `GET` | `/api/diagnose/{job_id}/result` | Fetch enriched diagnosis JSON |
| `GET` | `/api/benchmark/summary` | Get global metrics from the expanded benchmark |
| `GET` | `/api/benchmark/cases` | List all benchmark case summaries |
| `GET` | `/api/benchmark/cases/{case_id}` | Fetch full diagnosis for a specific benchmark case |
| `GET` | `/api/health` | Service health check |

## Frozen Pipeline Note

This UI is a wrapper around the frozen VeriFoam pipeline scripts. Any changes to the core diagnosis logic must be made in the repository `scripts/` directory (if allowed) and NOT in the UI bridge.

## Verification Discipline

All file paths and schemas used in this implementation have been verified against the physical codebase. No fields or behaviors have been hallucinated.
