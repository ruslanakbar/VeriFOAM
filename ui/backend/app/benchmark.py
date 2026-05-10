import json
from pathlib import Path

# Setup paths
ROOT = Path(__file__).resolve().parents[3]
EXP_DIR = ROOT / "data" / "benchmark_expanded"
SUMMARY_PATH = EXP_DIR / "diagnoses_gguf" / "_summary.json"
FINAL_DIAG_DIR = EXP_DIR / "diagnoses_gguf_final"
GGUF_DIAG_DIR = EXP_DIR / "diagnoses_gguf"

def _derive_cited_files(data: dict) -> list[str]:
    """Pull unique file_path values out of parsed.evidence_snippets.

    Saved benchmark JSONs don't carry the `evidence_files_cited` array; they
    only have the structured `parsed.evidence_snippets` list. Live diagnoses
    written by the bridge already include the array, so honour it when
    present and fall back to deriving it from snippets.
    """
    cited = data.get("evidence_files_cited")
    if isinstance(cited, list) and cited:
        return cited
    snippets = (data.get("parsed") or {}).get("evidence_snippets") or []
    seen: list[str] = []
    for s in snippets:
        if isinstance(s, dict):
            fp = s.get("file_path")
            if isinstance(fp, str) and fp and fp not in seen:
                seen.append(fp)
    return seen


def get_summary() -> dict:
    if SUMMARY_PATH.exists():
        return json.loads(SUMMARY_PATH.read_text())
    return {"error": "Summary file missing"}

def list_cases() -> list[dict]:
    diag_dir = FINAL_DIAG_DIR if FINAL_DIAG_DIR.exists() else GGUF_DIAG_DIR
    if not diag_dir.exists():
        return []

    cases = []
    for p in sorted(diag_dir.glob("*.json")):
        if p.name == "_summary.json":
            continue
        try:
            data = json.loads(p.read_text())
            cases.append({
                "case_id": data.get("case_id"),
                "case_type": data.get("case_type"),
                "true_category": data.get("true_category"),
                "raw_issue_category": data.get("raw_issue_category"),
                "final_issue_category": data.get("final_issue_category"),
                "final_abstention_recommended": data.get("final_abstention_recommended"),
                "derived_confidence": data.get("derived_confidence"),
                "elapsed_s": data.get("elapsed_s"),
                "evidence_files_cited": _derive_cited_files(data),
            })
        except (json.JSONDecodeError, IOError):
            continue
    return cases

def get_case(case_id: str) -> dict | None:
    diag_dir = FINAL_DIAG_DIR if FINAL_DIAG_DIR.exists() else GGUF_DIAG_DIR
    case_path = diag_dir / f"{case_id}.json"
    if case_path.exists():
        try:
            data = json.loads(case_path.read_text())
            data["evidence_files_cited"] = _derive_cited_files(data)
            return data
        except (json.JSONDecodeError, IOError):
            return None
    return None
