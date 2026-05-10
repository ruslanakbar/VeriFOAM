import sys
import os
import json
import re
from pathlib import Path

# Add repository scripts to path
ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import parser
import llm_infer
import calibrate_confidence
from final_decision_controller import TRIGGERS, CONTROL_CATEGORY

# ----------------------------------------------------------------------
# Chunk filtering for the prompt window
#
# Real OpenFOAM cases ship gigantic mesh data (constant/polyMesh/points etc.)
# that is useless for diagnosis but trivially blows the 8192-token Gemma
# context. We filter at the UI bridge layer so the frozen llm_infer.py is
# untouched.
# ----------------------------------------------------------------------

# File paths whose content is mesh / decomposition / output data — never useful
# for OpenFOAM diagnosis and often >100k lines per file.
_EXCLUDE_PATH_PATTERNS = [
    re.compile(r"^constant/polyMesh(/|$)"),
    re.compile(r"^processor\d+(/|$)"),
    re.compile(r"^\d+(\.\d+)?/polyMesh(/|$)"),
    re.compile(r"^postProcessing(/|$)"),
    re.compile(r"^VTK(/|$)"),
    re.compile(r"^constant/triSurface(/|$)"),
    re.compile(r"\.gz$"),
]


def _chunk_priority(file_path: str) -> int:
    """Higher = keep first when budget is tight. file_inventory and logs
    always win; system/* dictionaries next; physics constants third; initial
    fields fourth; anything else last.
    """
    if file_path == "file_inventory":
        return 100
    if file_path.startswith("log."):
        return 90
    if file_path.startswith("system/"):
        return 70
    if file_path.startswith("constant/"):
        return 50
    if re.match(r"^\d+(\.\d+)?/", file_path):
        return 40
    return 10


# Heuristic: 1 token ≈ 4 chars for English/source text (Gemma tokenizer is
# close to this for OpenFOAM dictionaries). Conservative budgets.
_TOKEN_PER_CHAR = 0.25
_PER_CHUNK_CHAR_CAP = 4000      # Drop any single chunk above ~1000 tokens.
_TOTAL_CHAR_BUDGET = 18000      # ~4500 token budget for case content;
                                 # leaves room for system prompt, schema,
                                 # rules, few-shot, public-example block.


def filter_chunks_for_prompt(chunks: list[dict]) -> tuple[list[dict], dict]:
    """Reduce a chunk set so the resulting prompt fits the GGUF context.

    Returns (kept_chunks, filter_report). The report lists every file that
    was dropped and why so the UI can surface it in prompt_debug.
    """
    excluded_paths: set[str] = set()
    oversize_paths: set[str] = set()
    budget_dropped_paths: set[str] = set()

    # 1. Path-based exclusion.
    kept: list[dict] = []
    for c in chunks:
        fp = c["file_path"]
        if any(p.search(fp) for p in _EXCLUDE_PATH_PATTERNS):
            excluded_paths.add(fp)
            continue
        kept.append(c)

    # 2. Per-chunk size cap (drop unusable chunks like compressed binaries
    # parsed as text, or single huge field dumps).
    sized: list[dict] = []
    for c in kept:
        if len(c["text"]) > _PER_CHUNK_CHAR_CAP:
            oversize_paths.add(c["file_path"])
            continue
        sized.append(c)

    # 3. Total-budget cap. Sort by priority desc, then path/chunk_index for
    # determinism, then accumulate until we hit the budget. file_inventory
    # and log.* chunks are first by priority and therefore always retained
    # if they fit individually.
    sized.sort(key=lambda c: (-_chunk_priority(c["file_path"]),
                              c["file_path"], c["chunk_index"]))
    final: list[dict] = []
    used_chars = 0
    HEADER_OVERHEAD = 60  # "=== <path> (lines L-R) ===" + newlines
    for c in sized:
        cost = len(c["text"]) + HEADER_OVERHEAD
        if used_chars + cost > _TOTAL_CHAR_BUDGET:
            budget_dropped_paths.add(c["file_path"])
            continue
        final.append(c)
        used_chars += cost

    # Restore stable file_path / chunk_index order for prompt assembly.
    final.sort(key=lambda c: (c["file_path"], c["chunk_index"]))

    total_input_chars = sum(len(c["text"]) for c in chunks)
    report = {
        "n_input_chunks": len(chunks),
        "n_kept_chunks": len(final),
        "estimated_input_tokens": int(total_input_chars * _TOKEN_PER_CHAR),
        "estimated_kept_tokens": int(used_chars * _TOKEN_PER_CHAR),
        "char_budget": _TOTAL_CHAR_BUDGET,
        "per_chunk_char_cap": _PER_CHUNK_CHAR_CAP,
        "excluded_files": sorted(excluded_paths),
        "oversize_dropped_files": sorted(oversize_paths),
        "budget_dropped_files": sorted(budget_dropped_paths),
    }
    return final, report

def parse_case(case_dir: Path, case_id: str) -> list[dict]:
    """Parse a case directory into chunks using frozen parser logic."""
    chunks = []
    for fp in sorted(case_dir.rglob("*")):
        if not fp.is_file() or not parser.is_text_file(fp):
            continue
        rel = fp.relative_to(case_dir).as_posix()
        try:
            text = fp.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        
        for ci, ls, le, chunk_text in parser.chunk_file(text, parser.CHUNK_SIZE):
            chunks.append({
                "case_id": case_id,
                "file_path": rel,
                "chunk_index": ci,
                "line_start": ls,
                "line_end": le,
                "text": chunk_text,
            })
    
    # Stable order matching llm_infer.load_case_chunks
    chunks.sort(key=lambda c: (c["file_path"], c["chunk_index"]))
    
    # Add file_inventory chunk if applicable
    inv = llm_infer.file_inventory_chunk(case_id, {c["file_path"] for c in chunks})
    if inv is not None:
        chunks.insert(0, inv)
        
    return chunks

def run_diagnosis(case_id: str, chunks: list[dict]) -> dict:
    """Run LLM inference and confidence calibration."""
    # We use llama-cpp backend as requested
    # Note: llm_infer.infer calls load_case_chunks if chunks_path is provided.
    # But we already have chunks. 
    # Let's check if we can pass chunks directly to infer.
    # Looking at my grep output:
    # def infer(case_id: str, max_new_tokens: int = 512, chunks_path: Path | None = None,
    #           backend: str = "transformers") -> dict:
    #     chunks = load_case_chunks(case_id, chunks_path)
    
    # It seems I MUST provide a chunks_path or it will load from the default CHUNKS_PATH.
    # I'll write chunks to a temp file.
    
    import tempfile
    with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as tmp:
        for c in chunks:
            tmp.write(json.dumps(c) + "\n")
        tmp_path = Path(tmp.name)
    
    try:
        result = llm_infer.infer(case_id, chunks_path=tmp_path, backend="llama-cpp")
    finally:
        if tmp_path.exists():
            tmp_path.unlink()
            
    return result

def enrich_final_decision(data: dict, chunks: list[dict]) -> dict:
    """Apply the final-decision controller logic (re-implemented from frozen script)."""
    raw_issue_category = data["parsed"]["issue_category"]
    final_issue_category = raw_issue_category
    final_abstention_recommended = False
    reasons = []
    
    # Join text for scanning
    logs = [c["text"] for c in chunks if c["file_path"].startswith("log.")]
    inv = [c["text"] for c in chunks if c["file_path"] == "file_inventory"]
    others = [c["text"] for c in chunks if not c["file_path"].startswith("log.") and c["file_path"] != "file_inventory"]
    
    snippet_texts = []
    for snip in data["parsed"].get("evidence_snippets", []):
        fp = snip.get("file_path", "")
        snippet_texts.append(fp)
        
    joined_text = "\n".join(logs + inv + others + snippet_texts)
    
    if raw_issue_category == CONTROL_CATEGORY:
        reasons.append(f"Model already returned {CONTROL_CATEGORY}; no override.")
    else:
        fired_any = False
        for cat, patterns in TRIGGERS.items():
            cat_fired = False
            for p in patterns:
                if re.search(p, joined_text, re.IGNORECASE):
                    cat_fired = True
                    if cat == raw_issue_category:
                        reasons.append(f"Trigger '{p}' fired for category {cat}.")
                    break
            
            if cat == "numerical_scheme_issue":
                if any(c["file_path"] == "system/fvSchemes" for c in chunks) and any(re.search(p, joined_text, re.IGNORECASE) for p in patterns):
                    cat_fired = True
                    if cat == raw_issue_category and not any(f"Trigger '{p}' fired" in r for r in reasons):
                         reasons.append(f"Compound trigger (system/fvSchemes + scheme token) fired for category {cat}.")
            
            if cat == "time_step_or_courant_issue":
                instability_patterns = [r"Floating point exception", r"sigFpe", r"Courant Number max"]
                if any(re.search(p, joined_text, re.IGNORECASE) for p in instability_patterns) and any(c["file_path"] == "system/controlDict" for c in chunks):
                     cat_fired = True
                     if cat == raw_issue_category and not any(f"Trigger '{p}' fired" in r for r in reasons):
                         reasons.append(f"Compound trigger (instability log + system/controlDict) fired for category {cat}.")

            if cat == "missing_dictionary_entry":
                if any(c["file_path"] == "file_inventory" and "Missing expected file:" in c["text"] for c in chunks):
                    cat_fired = True
                    if cat == raw_issue_category and not any("Trigger" in r and cat in r for r in reasons):
                        reasons.append(f"Alias trigger (file_inventory Missing expected file) fired for category {cat}.")

            if cat_fired and cat == raw_issue_category:
                fired_any = True
        
        if not fired_any and data.get("derived_confidence") == "low":
            final_issue_category = CONTROL_CATEGORY
            final_abstention_recommended = True
            reasons.append("No category-specific fatal/error evidence found; derived confidence is low.")
        
        has_log = any(c["file_path"].startswith("log.") for c in chunks)
        has_0 = any(c["file_path"].startswith("0/") for c in chunks)
        has_system = any(c["file_path"].startswith("system/") for c in chunks)
        has_constant = any(c["file_path"].startswith("constant/") for c in chunks)
        
        if not has_log and (not has_0 or not has_system or not has_constant) and not fired_any:
            final_issue_category = CONTROL_CATEGORY
            final_abstention_recommended = True
            reasons.append("No solver log and partial files; no direct fault evidence.")

    data["raw_issue_category"] = raw_issue_category
    data["final_issue_category"] = final_issue_category
    data["final_abstention_recommended"] = final_abstention_recommended
    data["final_decision_reasons"] = reasons
    
    # UI-only prompt_debug fields
    # n_chunks, files_present, missing_expected_files, selected_few_shot_category, public_examples_picked
    present_files = sorted(list({c["file_path"] for c in chunks if c["file_path"] != "file_inventory"}))
    missing_expected = []
    inv_chunk = next((c for c in chunks if c["file_path"] == "file_inventory"), None)
    if inv_chunk:
        missing_expected = [line.replace("Missing expected file: ", "").strip() 
                            for line in inv_chunk["text"].splitlines()]
    
    # For selected_few_shot_category and public_examples_picked, we'd need to call internal helpers 
    # of llm_infer.py if they were exposed.
    # llm_infer.rank_card_categories(chunks) returns ranked categories.
    ranked = llm_infer.rank_card_categories(chunks)
    top_cat = ranked[0][0] if ranked else None
    
    # select_public_examples(chunks, selector_category=None, ...)
    public_examples = []
    if hasattr(llm_infer, "select_public_examples"):
        raw_examples = llm_infer.select_public_examples(chunks, selector_category=top_cat)
        # raw_examples is list[tuple[float, dict]]
        for score, rec in raw_examples:
            public_examples.append({
                "score": score,
                "case_id": rec.get("case_id"),
                "category": rec.get("issue_category"),
                "url": rec.get("source_url"),
                "excerpt": rec.get("evidence_excerpt")
            })

    data["prompt_debug"] = {
        "n_chunks": len(chunks),
        "files_present": present_files,
        "missing_expected_files": missing_expected,
        "selected_few_shot_category": top_cat,
        "public_examples_picked": public_examples
    }
    
    # Add evidence_files_cited
    data["evidence_files_cited"] = sorted(list({snip["file_path"] for snip in data["parsed"].get("evidence_snippets", [])}))
    
    return data
