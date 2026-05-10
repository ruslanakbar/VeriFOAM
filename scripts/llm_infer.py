"""Structured OpenFOAM diagnosis via Gemma 4 E4B (instruction-tuned).

Reads `parsed_chunks.jsonl`, pulls every chunk belonging to a target case,
builds a structured prompt with file/line metadata, and asks the model for a
JSON diagnosis matching `DIAGNOSIS_SCHEMA`.

CPU-only path: loads the model in bfloat16 via HF transformers. No
bitsandbytes / CUDA dependency. First run pulls ~8 GB into
`~/.cache/huggingface`.

Usage:
    python llm_infer.py case_01_bc_bad_inlet
    python llm_infer.py --dry-run case_01_bc_bad_inlet     # build prompt, skip model load
    python llm_infer.py --all                               # run all broken benchmark variants
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CHUNKS_PATH = PROJECT_ROOT / "data" / "benchmark" / "parsed_chunks.jsonl"
LABELS_PATH = PROJECT_ROOT / "data" / "benchmark" / "labels.csv"
REPORTS_DIR = PROJECT_ROOT / "data" / "benchmark" / "diagnoses"
CARDS_PATH = PROJECT_ROOT / "data" / "diagnostic_cards" / "openfoam_diagnostic_cards.jsonl"
FEW_SHOT_DIR = PROJECT_ROOT / "examples" / "few_shot"
PUBLIC_EXAMPLES_PATH = PROJECT_ROOT / "data" / "web_real_logs" / "openfoam_real_log_examples_reviewed_active.jsonl"

PUBLIC_EXAMPLE_SCORE_FLOOR = 0.10            # floor when the card selector picks a category
PUBLIC_EXAMPLE_SCORE_FLOOR_ABSTAIN = 0.20    # tighter floor when the selector abstains (no clear category)
PUBLIC_EXAMPLE_TOP_K = 2                     # cap on injected public examples per case

# Deterministic pre-check: per-base-case manifest of files that existed in
# the well-formed tutorial before any failure was injected. The pre-check
# flags only files that were deleted relative to that manifest, so it never
# claims a file is "missing" that the base case never provided in the first
# place (e.g. simpleFoam/airFoil2D has no 0/p — see case_03_good).
BASE_CASE_MANIFEST_PATH = PROJECT_ROOT / "data" / "benchmark" / "base_case_manifest.json"
FILE_INVENTORY_PATH = "file_inventory"

MODEL_ID = "google/gemma-4-E4B-it"
GGUF_PATH = Path.home() / ".cache" / "gguf" / "gemma-4-E4B-it-Q4_K_M.gguf"

# Keep HF caches in the user's home directory instead of the repository.
# Large model files should not be committed or stored in the project tree.
os.environ.setdefault("HF_HOME", str(Path.home() / ".cache" / "huggingface"))

ISSUE_CATEGORIES = (
    "boundary_condition_mistake",
    "missing_dictionary_entry",
    "numerical_scheme_issue",
    "time_step_or_courant_issue",
    "unit_or_dimension_mismatch",
    "no_error_or_insufficient_evidence",
)
CONFIDENCE_LEVELS = ("high", "medium", "low")

DIAGNOSIS_SCHEMA = {
    "issue_category": f"most likely category, one of {list(ISSUE_CATEGORIES)}",
    "alternate_categories": f"exactly 2 distinct backup categories (different from issue_category), each one of {list(ISSUE_CATEGORIES)}",
    "evidence_snippets": [{"file_path": "str", "line_start": "int", "line_end": "int"}],
    "confidence": f"one of {list(CONFIDENCE_LEVELS)}",
    "next_checks": ["str", "..."],
}

SYSTEM_PROMPT = (
    "You are an expert OpenFOAM diagnosis assistant. You read the user's case "
    "files and identify misconfigurations that would prevent the solver from "
    "running or cause divergence. For each case you return a ranked top-3 of "
    "candidate categories: your best guess in 'issue_category' plus two distinct "
    "fallback guesses in 'alternate_categories'. You must output VALID JSON "
    "only, matching the exact schema. No prose, no commentary, no markdown "
    "fences. If the evidence is insufficient, put 'unknown' as issue_category "
    "with confidence 'low'."
)


_BASE_CASE_EXPECTED_CACHE: dict[str, list[str]] | None = None
_CASE_TO_BASE_CACHE: dict[str, str] | None = None

# Label files consulted (in order) to discover case_id → base_case mappings.
LABEL_FILE_PATHS: tuple[Path, ...] = (
    PROJECT_ROOT / "data" / "benchmark_expanded" / "labels.csv",
    PROJECT_ROOT / "data" / "benchmark" / "labels.csv",
)


def _load_base_case_expected() -> dict[str, list[str]]:
    """Return {base_case_id: [expected_files]} from the manifest, cached."""
    global _BASE_CASE_EXPECTED_CACHE
    if _BASE_CASE_EXPECTED_CACHE is not None:
        return _BASE_CASE_EXPECTED_CACHE
    if not BASE_CASE_MANIFEST_PATH.exists():
        _BASE_CASE_EXPECTED_CACHE = {}
        return _BASE_CASE_EXPECTED_CACHE
    raw = json.loads(BASE_CASE_MANIFEST_PATH.read_text())
    _BASE_CASE_EXPECTED_CACHE = {
        entry["base_case"]: list(entry["expected_files"]) for entry in raw
    }
    return _BASE_CASE_EXPECTED_CACHE


def _load_case_to_base() -> dict[str, str]:
    """Build {case_id: base_case_id} by reading every known labels.csv.

    Only entries whose `base_case` column already names a manifest key
    (e.g. 'case_01_good') are recorded. Tutorial-path values (the older
    labels.csv format) are ignored here — those cases fall through to the
    naming-convention resolver.
    """
    global _CASE_TO_BASE_CACHE
    if _CASE_TO_BASE_CACHE is not None:
        return _CASE_TO_BASE_CACHE
    import csv as _csv
    manifest = _load_base_case_expected()
    out: dict[str, str] = {}
    for path in LABEL_FILE_PATHS:
        if not path.exists():
            continue
        with path.open() as f:
            for r in _csv.DictReader(f):
                cid = r.get("case_id")
                bc = (r.get("base_case") or "").strip()
                if cid and bc and bc in manifest and cid not in out:
                    out[cid] = bc
    _CASE_TO_BASE_CACHE = out
    return _CASE_TO_BASE_CACHE


def _base_case_id_for(case_id: str) -> str | None:
    """Map case_id → base case_id.

    Resolution order:
    1. `labels.csv` lookup — used when the labels file already records a
       manifest-key base_case (e.g. `case_01_good`). This covers expanded
       benchmark items like `exp_005_missing_fvSchemes`.
    2. Naming convention — `case_NN_<suffix>` → `case_NN_good`. Covers the
       original benchmark cases whose labels.csv only records a tutorial
       path (e.g. `icoFoam/cavity`).
    Returns None when no manifest base case can be resolved.
    """
    direct = _load_case_to_base().get(case_id)
    if direct is not None:
        return direct
    parts = case_id.split("_")
    if len(parts) >= 2 and parts[0] == "case":
        candidate = f"case_{parts[1]}_good"
        if candidate in _load_base_case_expected():
            return candidate
    return None


def expected_files_for(case_id: str) -> list[str]:
    """Return the list of files the base case provided. [] when unknown."""
    base = _base_case_id_for(case_id)
    if base is None:
        return []
    return _load_base_case_expected().get(base, [])


def file_inventory_chunk(case_id: str, present_files: set[str]) -> dict | None:
    """Return a single synthetic chunk listing files that the base case
    provided but are missing from the current case's parsed chunks, or None
    if no such gap exists (or the base case is unknown).
    """
    expected = expected_files_for(case_id)
    if not expected:
        return None
    missing = [f for f in expected if f not in present_files]
    if not missing:
        return None
    body = "\n".join(f"Missing expected file: {f}" for f in missing)
    return {
        "case_id": case_id,
        "file_path": FILE_INVENTORY_PATH,
        "chunk_index": 0,
        "line_start": 1,
        "line_end": len(missing),
        "text": body,
    }


def load_case_chunks(case_id: str, chunks_path: Path | None = None):
    path = chunks_path or CHUNKS_PATH
    if not path.exists():
        raise SystemExit(f"Missing chunks file: {path}. Run parser.py first.")
    chunks = []
    with path.open() as f:
        for line in f:
            r = json.loads(line)
            if r["case_id"] == case_id:
                chunks.append(r)
    if not chunks:
        raise SystemExit(f"No chunks for case_id={case_id!r} in {path.name}")
    # Stable order: file_path then chunk_index so prompts are reproducible.
    chunks.sort(key=lambda c: (c["file_path"], c["chunk_index"]))
    inv = file_inventory_chunk(case_id, {c["file_path"] for c in chunks})
    if inv is not None:
        chunks.insert(0, inv)
    return chunks


FEW_SHOT_MARGIN = 0.03  # min gap between top category and runner-up before we inject


def rank_card_categories(chunks: list[dict]) -> list[tuple[str, float]]:
    """Return [(category, max_card_cosine)] sorted desc, using the same TF-IDF
    setup that drives few-shot selection.

    Returns [] if cards are missing or sklearn is unavailable. Log chunks are
    boosted 3x in the case blob, matching the few-shot logic so the public-
    example gate sees the same ranking the selector did.
    """
    if not CARDS_PATH.exists():
        return []
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity
    except ImportError:
        return []

    cards = [json.loads(l) for l in CARDS_PATH.open()]
    card_texts = []
    for c in cards:
        parts = [c["title"], c["issue_category"]]
        for k in ("common_symptoms", "likely_files", "evidence_patterns",
                  "likely_causes", "next_checks"):
            parts.extend(c.get(k, []))
        card_texts.append("\n".join(parts))

    log_parts, file_parts = [], []
    for c in chunks:
        (log_parts if c["file_path"].startswith("log.") else file_parts).append(c["text"])
    case_blob = "\n".join(file_parts) + ("\n" + "\n".join(log_parts) * 3 if log_parts else "")

    vec = TfidfVectorizer(
        lowercase=True,
        token_pattern=r"(?u)\b[A-Za-z_][A-Za-z0-9_]+\b",
        ngram_range=(1, 2),
        max_df=0.95,
    )
    matrix = vec.fit_transform(card_texts + [case_blob])
    sims = cosine_similarity(matrix[-1], matrix[:-1]).ravel()

    by_cat: dict[str, float] = {}
    for c, s in zip(cards, sims):
        cat = c["issue_category"]
        if s > by_cat.get(cat, -1.0):
            by_cat[cat] = float(s)
    return sorted(by_cat.items(), key=lambda kv: kv[1], reverse=True)


def select_few_shot(chunks: list[dict]) -> tuple[str, str]:
    """Pick the single best matching diagnostic card category and return (category, few_shot_text).

    Inject a few-shot only when the leading category beats the runner-up by
    FEW_SHOT_MARGIN; otherwise return ("", "") so the prompt does not bias the
    model.
    """
    if not FEW_SHOT_DIR.exists():
        return "", ""
    ranked = rank_card_categories(chunks)
    if len(ranked) < 2 or (ranked[0][1] - ranked[1][1]) < FEW_SHOT_MARGIN:
        return "", ""

    category = ranked[0][0]
    fs_path = FEW_SHOT_DIR / f"{category}.txt"
    if not fs_path.exists():
        return category, ""
    return category, fs_path.read_text()


def select_public_examples(chunks: list[dict],
                           selector_category: str | None = None,
                           selector_abstained: bool = True,
                           k: int = PUBLIC_EXAMPLE_TOP_K,
                           score_floor_match: float = PUBLIC_EXAMPLE_SCORE_FLOOR,
                           score_floor_abstain: float = PUBLIC_EXAMPLE_SCORE_FLOOR_ABSTAIN
                           ) -> list[tuple[float, dict]]:
    """Retrieve up to ``k`` reviewed public real-log examples for the case,
    gated by the diagnostic-card selector to avoid cross-category drift.

    Gate:
    - ``selector_category`` is the top card category from ``rank_card_categories``
      (regardless of whether the few-shot margin was met). When provided, only
      public examples whose ``issue_category`` matches ``selector_category`` are
      eligible.
    - When the selector did not abstain (``selector_abstained=False``), the
      cosine floor is ``score_floor_match`` (default 0.10).
    - When the selector abstained, only very-strong analogies are eligible
      (``score_floor_abstain``, default 0.20).
    - The result is capped at ``k`` (default 2).

    Loads only the curated 'reviewed_active' file (15 records by default), not
    the full 22-record file. Returns a list of (score, record) pairs, possibly
    empty.
    """
    if not PUBLIC_EXAMPLES_PATH.exists():
        return []
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity
    except ImportError:
        return []

    records = [json.loads(l) for l in PUBLIC_EXAMPLES_PATH.open()]
    if not records:
        return []

    def public_text(r: dict) -> str:
        parts = [
            r.get("issue_category", ""),
            r.get("source_title", ""),
            r.get("evidence_excerpt", ""),
            r.get("short_context", ""),
            r.get("diagnostic_reasoning", ""),
            r.get("rag_chunk_text", ""),
        ]
        parts.extend(r.get("likely_files", []))
        parts.extend(r.get("recommended_next_checks", []))
        return "\n".join(p for p in parts if p)

    texts = [public_text(r) for r in records]

    log_parts, file_parts = [], []
    for c in chunks:
        (log_parts if c["file_path"].startswith("log.") else file_parts).append(c["text"])
    case_blob = "\n".join(file_parts) + ("\n" + "\n".join(log_parts) * 3 if log_parts else "")

    vec = TfidfVectorizer(
        lowercase=True,
        token_pattern=r"(?u)\b[A-Za-z_][A-Za-z0-9_]+\b",
        ngram_range=(1, 2),
        max_df=0.95,
    )
    matrix = vec.fit_transform(texts + [case_blob])
    sims = cosine_similarity(matrix[-1], matrix[:-1]).ravel()
    pairs = sorted(zip(sims.tolist(), records), key=lambda x: x[0], reverse=True)

    floor = score_floor_abstain if selector_abstained else score_floor_match

    out: list[tuple[float, dict]] = []
    for s, r in pairs:
        if s < floor:
            break  # pairs is sorted desc — nothing else qualifies
        if selector_category is not None and r.get("issue_category") != selector_category:
            continue
        out.append((s, r))
        if len(out) >= k:
            break
    return out


def render_public_examples_block(picked: list[tuple[float, dict]]) -> str:
    if not picked:
        return ""
    lines = [
        "--- Supplemental public real-log examples, used only as analogy. "
        "User case evidence remains primary. ---",
        "Each item below is a real public log excerpt (GitHub issue / Q&A / docs) "
        "with a confirmed-or-plausible category and a short diagnostic note. "
        "These are NOT the user's case; do not cite them in evidence_snippets.",
        "",
    ]
    for i, (score, r) in enumerate(picked, 1):
        excerpt = (r.get("evidence_excerpt") or "").strip()
        if len(excerpt) > 240:
            excerpt = excerpt[:237] + "..."
        reasoning = (r.get("diagnostic_reasoning") or "").strip()
        if len(reasoning) > 280:
            reasoning = reasoning[:277] + "..."
        lines.append(
            f"[example {i}] score={score:.3f}  case_id={r.get('case_id')}  "
            f"category={r.get('issue_category')}  "
            f"portability={r.get('portability_note')}  "
            f"confirmed={r.get('confirmed_status')}"
        )
        lines.append(f"  source: {r.get('source_url')}")
        if excerpt:
            lines.append(f"  excerpt: {excerpt}")
        if reasoning:
            lines.append(f"  reasoning: {reasoning}")
        lines.append("")
    lines.append("--- End supplemental examples ---")
    return "\n".join(lines) + "\n\n"


def build_messages(case_id: str, chunks: list[dict]) -> list[dict]:
    blocks = []
    for c in chunks:
        header = f"=== {c['file_path']} (lines {c['line_start']}-{c['line_end']}) ==="
        blocks.append(f"{header}\n{c['text']}")
    evidence = "\n\n".join(blocks)

    # Single shared ranking drives both the few-shot selector and the public-
    # example gate so the public block can never disagree with the card pick.
    ranked = rank_card_categories(chunks)
    if not ranked:
        selector_category, selector_abstained = None, True
    else:
        selector_category = ranked[0][0]
        margin = (ranked[0][1] - ranked[1][1]) if len(ranked) >= 2 else float("inf")
        selector_abstained = margin < FEW_SHOT_MARGIN

    fs_category, fs_text = "", ""
    if not selector_abstained and FEW_SHOT_DIR.exists() and selector_category is not None:
        fs_path = FEW_SHOT_DIR / f"{selector_category}.txt"
        if fs_path.exists():
            fs_category, fs_text = selector_category, fs_path.read_text()

    fs_block = ""
    if fs_text:
        fs_block = (
            f"--- Reference example (one few-shot, retrieved-card category: {fs_category}) ---\n"
            f"This example illustrates how to diagnose this category. Apply the same reasoning "
            f"to the user's actual case below; do not copy this example's evidence verbatim.\n\n"
            f"{fs_text}\n"
            f"--- End reference example ---\n\n"
        )

    public_block = render_public_examples_block(select_public_examples(
        chunks,
        selector_category=selector_category,
        selector_abstained=selector_abstained,
    ))

    has_inventory_chunk = any(c.get("file_path") == FILE_INVENTORY_PATH for c in chunks)
    inventory_rule = (
        f"- A '{FILE_INVENTORY_PATH}' pseudo-file appears above and lists required "
        f"OpenFOAM core files that are absent from this case. If a missing file is "
        f"the proximate cause, cite '{FILE_INVENTORY_PATH}' in evidence_snippets at "
        f"the corresponding line(s) to flag the absence; cite it only when the "
        f"missing file is actually the issue, not merely because it is listed.\n"
        if has_inventory_chunk else ""
    )

    user_msg = (
        f"{fs_block}"
        f"{public_block}"
        f"Case ID: {case_id}\n\n"
        f"Case files (each block is one chunk with original line numbers):\n\n"
        f"{evidence}\n\n"
        f"Identify the single most likely misconfiguration. Return JSON with this exact schema:\n"
        f"{json.dumps(DIAGNOSIS_SCHEMA, indent=2)}\n\n"
        f"Rules:\n"
        f"- issue_category MUST be one of: {list(ISSUE_CATEGORIES)} — your top pick.\n"
        f"- alternate_categories MUST be a list of EXACTLY 2 categories from the same set, all distinct from issue_category and from each other. These are your 2nd- and 3rd-most likely guesses, in that order.\n"
        f"- confidence MUST be one of: {list(CONFIDENCE_LEVELS)} and applies to issue_category only.\n"
        f"- evidence_snippets must cite real (file_path, line_start, line_end) triples that appeared above, supporting issue_category. Cite ONLY the user's case files / log; do NOT cite supplemental public examples.\n"
        f"{inventory_rule}"
        f"- If the case looks correct or evidence is insufficient, set issue_category to \"no_error_or_insufficient_evidence\" with confidence \"low\".\n"
        f"- Do not copy a public example's diagnosis unless the user's case evidence shows the same pattern. Public examples are supporting analogies, not ground truth for the current case.\n"
        f"- Output ONLY the JSON object. No prose, no markdown fences."
    )
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_msg},
    ]


def extract_first_json_object(text: str):
    """Find the first balanced {...} substring and parse it."""
    start = text.find("{")
    while start != -1:
        depth = 0
        in_string = False
        escape = False
        for i in range(start, len(text)):
            ch = text[i]
            if in_string:
                if escape:
                    escape = False
                elif ch == "\\":
                    escape = True
                elif ch == '"':
                    in_string = False
                continue
            if ch == '"':
                in_string = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[start:i + 1])
                    except json.JSONDecodeError:
                        break  # try next {
        start = text.find("{", start + 1)
    return None


def validate_diagnosis(obj) -> list[str]:
    """Return list of schema violations (empty = valid)."""
    if not isinstance(obj, dict):
        return ["response is not a JSON object"]
    errs = []
    cat = obj.get("issue_category")
    if cat not in ISSUE_CATEGORIES:
        errs.append(f"issue_category {cat!r} not in {list(ISSUE_CATEGORIES)}")
    alts = obj.get("alternate_categories")
    if not isinstance(alts, list) or len(alts) != 2:
        errs.append("alternate_categories must be a list of length 2")
    else:
        for i, a in enumerate(alts):
            if a not in ISSUE_CATEGORIES:
                errs.append(f"alternate_categories[{i}] {a!r} not in {list(ISSUE_CATEGORIES)}")
        if cat in alts:
            errs.append("alternate_categories must be distinct from issue_category")
        if alts[0] == alts[1]:
            errs.append("alternate_categories entries must be distinct from each other")
    conf = obj.get("confidence")
    if conf not in CONFIDENCE_LEVELS:
        errs.append(f"confidence {conf!r} not in {list(CONFIDENCE_LEVELS)}")
    snippets = obj.get("evidence_snippets")
    if not isinstance(snippets, list):
        errs.append("evidence_snippets must be a list")
    else:
        for i, s in enumerate(snippets):
            if not isinstance(s, dict):
                errs.append(f"evidence_snippets[{i}] not a dict")
                continue
            for k, typ in (("file_path", str), ("line_start", int), ("line_end", int)):
                if not isinstance(s.get(k), typ):
                    errs.append(f"evidence_snippets[{i}].{k} missing or wrong type")
    nc = obj.get("next_checks")
    if not isinstance(nc, list) or not all(isinstance(x, str) for x in nc):
        errs.append("next_checks must be a list of strings")
    return errs


_MODEL_CACHE = {}


def load_model_transformers():
    """Load HF tokenizer + bf16 model once per process; cache for reuse across cases."""
    if "transformers" in _MODEL_CACHE:
        return _MODEL_CACHE["transformers"]
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    t0 = time.time()
    print(f"Loading {MODEL_ID} (bf16, CPU) — first run downloads ~8 GB", flush=True)
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL_ID,
        torch_dtype=torch.bfloat16,
        device_map="cpu",
        low_cpu_mem_usage=True,
    )
    model.eval()
    print(f"Model loaded in {time.time() - t0:.1f}s", flush=True)
    _MODEL_CACHE["transformers"] = (tokenizer, model)
    return tokenizer, model


def load_model_llama_cpp():
    """Load Q4_K_M GGUF via llama-cpp-python; cache once per process."""
    if "llama_cpp" in _MODEL_CACHE:
        return _MODEL_CACHE["llama_cpp"]
    from llama_cpp import Llama

    if not GGUF_PATH.exists():
        raise SystemExit(
            f"GGUF model not found at {GGUF_PATH}. Download with:\n"
            f"  curl -L -o {GGUF_PATH} https://huggingface.co/unsloth/gemma-4-E4B-it-GGUF/"
            f"resolve/main/gemma-4-E4B-it-Q4_K_M.gguf"
        )
    t0 = time.time()
    print(f"Loading GGUF {GGUF_PATH.name} (Q4_K_M, llama.cpp)", flush=True)
    llm = Llama(
        model_path=str(GGUF_PATH),
        n_ctx=8192,        # accommodate full case + log + few-shot
        n_threads=os.cpu_count() or 8,
        verbose=False,
    )
    print(f"GGUF loaded in {time.time() - t0:.1f}s", flush=True)
    _MODEL_CACHE["llama_cpp"] = llm
    return llm


def infer(case_id: str, max_new_tokens: int = 512, chunks_path: Path | None = None,
          backend: str = "transformers") -> dict:
    chunks = load_case_chunks(case_id, chunks_path)
    messages = build_messages(case_id, chunks)

    if backend == "llama-cpp":
        llm = load_model_llama_cpp()
        t0 = time.time()
        completion = llm.create_chat_completion(
            messages=messages,
            max_tokens=max_new_tokens,
            temperature=0.0,
        )
        elapsed = time.time() - t0
        response = completion["choices"][0]["message"]["content"]
        usage = completion.get("usage", {})
        n_in = usage.get("prompt_tokens")
        n_out = usage.get("completion_tokens")
    else:
        tokenizer, model = load_model_transformers()
        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
        n_in = inputs.input_ids.shape[-1]
        t0 = time.time()
        out = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            pad_token_id=tokenizer.eos_token_id,
        )
        elapsed = time.time() - t0
        n_out = out.shape[-1] - n_in
        response = tokenizer.decode(out[0][n_in:], skip_special_tokens=True)

    parsed = extract_first_json_object(response)
    errs = validate_diagnosis(parsed) if parsed is not None else ["no JSON object found in response"]

    result = {
        "case_id": case_id,
        "backend": backend,
        "prompt_tokens": n_in,
        "completion_tokens": n_out,
        "elapsed_s": round(elapsed, 2),
        "tok_per_s": round(n_out / elapsed, 2) if elapsed > 0 and n_out else None,
        "raw_response": response,
        "parsed": parsed,
        "schema_errors": errs,
    }
    try:
        from calibrate_confidence import enrich_diagnosis
        result.update(enrich_diagnosis(parsed, chunks))
    except Exception as e:
        result["calibration_error"] = str(e)
    return result


def dry_run(case_id: str) -> dict:
    """Build the prompt and report shape without loading any model."""
    chunks = load_case_chunks(case_id)
    messages = build_messages(case_id, chunks)
    prompt = "\n".join(f"[{m['role']}]\n{m['content']}" for m in messages)
    return {
        "case_id": case_id,
        "n_chunks": len(chunks),
        "prompt_char_len": len(prompt),
        "first_200_chars": prompt[:200],
        "last_200_chars": prompt[-200:],
    }


def run_all_broken(chunks_path: Path | None = None, reports_dir: Path | None = None,
                   backend: str = "transformers") -> list[dict]:
    import csv
    rdir = reports_dir or REPORTS_DIR
    rdir.mkdir(parents=True, exist_ok=True)
    with LABELS_PATH.open() as f:
        rows = [r for r in csv.DictReader(f) if r["issue_category"] != "none"]
    results = []
    for r in rows:
        case_id = r["case_id"]
        print(f"\n=== {case_id} ===", flush=True)
        res = infer(case_id, chunks_path=chunks_path, backend=backend)
        results.append(res)
        out_path = rdir / f"{case_id}.json"
        out_path.write_text(json.dumps(res, indent=2))
        print(f"  wrote {out_path}  ({res['elapsed_s']}s)")
    return results


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("case_id", nargs="?", help="benchmark case_id to diagnose")
    ap.add_argument("--dry-run", action="store_true", help="build prompt, don't load model")
    ap.add_argument("--all", action="store_true", help="run all broken variants")
    ap.add_argument("--max-new-tokens", type=int, default=512)
    ap.add_argument("--chunks-path", type=Path, default=None,
                    help="alternate parsed_chunks JSONL (e.g. parsed_chunks_with_logs.jsonl)")
    ap.add_argument("--reports-dir", type=Path, default=None,
                    help="alternate output directory for diagnoses")
    ap.add_argument("--backend", choices=("transformers", "llama-cpp"), default="transformers",
                    help="inference backend: HF transformers (bf16, slow) or llama-cpp (GGUF Q4_K_M, fast)")
    args = ap.parse_args()

    if args.all:
        results = run_all_broken(chunks_path=args.chunks_path, reports_dir=args.reports_dir,
                                 backend=args.backend)
        ok = sum(1 for r in results if not r["schema_errors"])
        print(f"\n{ok}/{len(results)} responses valid JSON against schema")
        return

    if not args.case_id:
        ap.error("case_id required (or pass --all)")

    if args.dry_run:
        chunks = load_case_chunks(args.case_id, args.chunks_path)
        messages = build_messages(args.case_id, chunks)
        prompt = "\n".join(f"[{m['role']}]\n{m['content']}" for m in messages)
        print(json.dumps({
            "case_id": args.case_id,
            "n_chunks": len(chunks),
            "prompt_char_len": len(prompt),
            "first_200_chars": prompt[:200],
            "last_200_chars": prompt[-200:],
        }, indent=2))
        return

    result = infer(args.case_id, max_new_tokens=args.max_new_tokens,
                   chunks_path=args.chunks_path, backend=args.backend)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
