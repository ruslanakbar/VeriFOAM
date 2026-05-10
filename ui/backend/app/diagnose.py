import shutil
import tempfile
import zipfile
from pathlib import Path
from fastapi import BackgroundTasks, UploadFile
from . import jobs, cache, pipeline_bridge, static_lint

def handle_diagnosis_upload(
    job_id: str,
    zip_bytes: bytes,
    log_bytes: bytes = None,
    pasted_log: str = None
):
    """Background task to extract zip, parse, and run diagnosis."""
    temp_dir = Path(tempfile.mkdtemp())
    try:
        jobs.update_job(job_id, status=jobs.JobStatus.RUNNING, stage="extracting")
        
        # Extract zip
        zip_path = temp_dir / "case.zip"
        zip_path.write_bytes(zip_bytes)
            
        case_extract_dir = temp_dir / "case"
        case_extract_dir.mkdir()
        
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            # Security check: no .. or absolute paths
            for member in zip_ref.namelist():
                if ".." in member or member.startswith("/"):
                    raise ValueError(f"Invalid zip entry: {member}")
            zip_ref.extractall(case_extract_dir)
            
        # If extraction created a single top-level directory, move into it
        extracted_items = list(case_extract_dir.iterdir())
        if len(extracted_items) == 1 and extracted_items[0].is_dir():
            case_dir = extracted_items[0]
        else:
            case_dir = case_extract_dir

        # Handle solver logs
        if log_bytes:
            log_path = case_dir / "log.user_uploaded"
            log_path.write_bytes(log_bytes)
        
        if pasted_log:
            log_path = case_dir / "log.user_uploaded_pasted"
            log_path.write_text(pasted_log)

        # Content hash for caching
        content_hash = cache.get_content_hash(zip_bytes)
        
        # Check cache
        cached = cache.get_cached_result(content_hash)
        if cached:
            jobs.update_job(job_id, status=jobs.JobStatus.DONE, stage="done", result=cached)
            return

        # Derive case_id
        case_id = f"user_{content_hash[:12]}"
        
        # Stage: parsing
        jobs.update_job(job_id, stage="parsing")
        raw_chunks = pipeline_bridge.parse_case(case_dir, case_id)

        if not raw_chunks:
            jobs.update_job(job_id, status=jobs.JobStatus.ERROR, error="No chunks produced from upload. Is it a valid OpenFOAM case?")
            return

        # Filter mesh/decomposition data and enforce the prompt-token budget so
        # real cases (which often include constant/polyMesh/* with hundreds of
        # thousands of lines) do not blow the 8192-token Gemma context.
        chunks, filter_report = pipeline_bridge.filter_chunks_for_prompt(raw_chunks)

        if not chunks:
            jobs.update_job(
                job_id,
                status=jobs.JobStatus.ERROR,
                error="All chunks were filtered out (mesh data only?). Provide system/, constant/, 0/, or log files.",
            )
            return

        # Stage: inferring
        jobs.update_job(job_id, stage="inferring")
        try:
            result = pipeline_bridge.run_diagnosis(case_id, chunks)
        except Exception as e:
            jobs.update_job(job_id, status=jobs.JobStatus.ERROR, error=f"Inference failed: {str(e)}")
            return

        # Stage: finalizing
        jobs.update_job(job_id, stage="finalizing")
        enriched_result = pipeline_bridge.enrich_final_decision(result, chunks)
        enriched_result["case_type"] = "user_upload"
        enriched_result["true_category"] = None
        # Surface filter outcome in prompt_debug so users see what was dropped.
        if isinstance(enriched_result.get("prompt_debug"), dict):
            enriched_result["prompt_debug"]["chunk_filter"] = filter_report

        # Static lint (deterministic, runs alongside the LLM — not part of the
        # frozen pipeline). Catches dictionary completeness issues that the
        # LLM cannot reliably see in a logless pre-flight upload.
        lint_findings = static_lint.lint_case(chunks)
        enriched_result["static_lint_findings"] = lint_findings
        enriched_result["mode_classification"] = static_lint.classify_mode(
            chunks,
            lint_findings,
            bool(enriched_result.get("final_abstention_recommended")),
        )
        
        # Success
        cache.set_cached_result(content_hash, enriched_result)
        jobs.update_job(job_id, status=jobs.JobStatus.DONE, stage="done", result=enriched_result)

    except Exception as e:
        jobs.update_job(job_id, status=jobs.JobStatus.ERROR, error=str(e))
    finally:
        shutil.rmtree(temp_dir)
