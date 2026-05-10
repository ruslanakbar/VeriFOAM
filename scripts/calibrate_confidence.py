"""Derive a calibrated confidence label per diagnosis from production-available signals.

Two ways to use this module:

1. Inline from llm_infer.py (preferred for new diagnoses):
       from calibrate_confidence import enrich_diagnosis
       enriched_fields = enrich_diagnosis(parsed_diagnosis, case_chunks)
       result.update(enriched_fields)

2. Standalone CLI for recalibrating older diagnosis JSONs:
       python scripts/calibrate_confidence.py \\
           --chunks-path data/benchmark/parsed_chunks_with_logs.jsonl \\
           --diagnoses-dir data/benchmark/diagnoses_with_synthetic_logs

Inputs (all production-available, none require ground truth):
- model output: issue_category, evidence_snippets, self-reported confidence
- card retriever: top category, top score, runner-up score, margin
- case evidence: presence of log chunks, file paths in the prompt
- log-error-message file references (parsed from log chunks)
- citation validity: whether each evidence snippet resolves to a real chunk

Outputs added to each diagnosis:
- model_confidence       (kept verbatim, for transparency)
- derived_confidence     (high / medium / low / abstain)
- confidence_reasons     (human-readable list of which signals fired)
- abstention_recommended (bool)
- selector_signal        ({top_category, top_score, margin})
- citation_validity      ({all_cited_files_exist, all_line_ranges_exist, invalid_citations})

Rule summary:
- ABSTAIN: model or retriever flags no_error_or_insufficient_evidence.
- HIGH:    model agrees with retriever AND retrieval margin >= 0.05 AND
           log present AND citations resolve cleanly AND cited file matches
           the file the log error message names. No negative signals.
- LOW:     two or more negative signals.
- MEDIUM:  one negative signal — typically correct category but partial evidence.

Confidence thresholds (STRONG_MARGIN, ADEQUATE_MARGIN) are provisional. They
will be revisited after the benchmark is expanded to >= 10-15 broken cases
plus no-error controls. Do not tune on the current 6-case mini-benchmark.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

# Tokens that look like OpenFOAM case-relative file paths.
# Matches: 0/U, system/fvSchemes, constant/transportProperties, log.simpleFoam, etc.
PATH_TOKEN = re.compile(r"\b(?:0|system|constant|log)[\./][\w\-./]+")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CARDS_PATH = PROJECT_ROOT / "data" / "diagnostic_cards" / "openfoam_diagnostic_cards.jsonl"

ABSTAIN_CATEGORY = "no_error_or_insufficient_evidence"

# Provisional thresholds — see module docstring before tuning.
STRONG_MARGIN = 0.05
ADEQUATE_MARGIN = 0.03


# ---------- card index (cached) ----------

_CARD_CACHE: tuple[list[dict], list[str]] | None = None


def load_card_index():
    global _CARD_CACHE
    if _CARD_CACHE is not None:
        return _CARD_CACHE
    cards = [json.loads(l) for l in CARDS_PATH.open()]
    texts = []
    for c in cards:
        parts = [c["title"], c["issue_category"]]
        for k in ("common_symptoms", "likely_files", "evidence_patterns",
                  "likely_causes", "next_checks"):
            parts.extend(c.get(k, []))
        texts.append("\n".join(parts))
    _CARD_CACHE = (cards, texts)
    return _CARD_CACHE


# ---------- signal extraction ----------

def selector_signal(case_chunks, cards, card_texts):
    """Return (top_category, top_score, margin) over the diagnostic-card library."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    log_p, file_p = [], []
    for c in case_chunks:
        (log_p if c["file_path"].startswith("log.") else file_p).append(c["text"])
    blob = "\n".join(file_p) + ("\n" + "\n".join(log_p) * 3 if log_p else "")

    vec = TfidfVectorizer(
        lowercase=True,
        token_pattern=r"(?u)\b[A-Za-z_][A-Za-z0-9_]+\b",
        ngram_range=(1, 2),
        max_df=0.95,
    )
    matrix = vec.fit_transform(card_texts + [blob])
    sims = cosine_similarity(matrix[-1], matrix[:-1]).ravel()

    by_cat: dict[str, float] = {}
    for c, s in zip(cards, sims):
        cat = c["issue_category"]
        by_cat[cat] = max(by_cat.get(cat, -1.0), float(s))
    ranked = sorted(by_cat.items(), key=lambda kv: kv[1], reverse=True)
    if not ranked:
        return None, 0.0, 0.0
    top_cat, top_score = ranked[0]
    runner = ranked[1][1] if len(ranked) > 1 else 0.0
    return top_cat, top_score, top_score - runner


def files_named_in_logs(case_chunks):
    """Path tokens (file-level) that appear in log chunks of the case.

    OpenFOAM error messages use 'system/fvSolution.solvers' to mean the 'solvers'
    sub-dict inside system/fvSolution; only the part before the first '.' after
    the last '/' is the actual file. We strip dictionary-key suffixes so
    'system/fvSolution.solvers' compares equal to the file path 'system/fvSolution'.
    """
    tokens = set()
    for c in case_chunks:
        if not c["file_path"].startswith("log."):
            continue
        for m in PATH_TOKEN.findall(c["text"]):
            t = m.rstrip(".,;:)\"'")
            if "/" in t:
                head, tail = t.rsplit("/", 1)
                tail = tail.split(".", 1)[0]
                t = f"{head}/{tail}" if tail else head
            tokens.add(t)
    norm = set()
    for t in tokens:
        norm.add(t)
        parts = t.split("/")
        if len(parts) >= 2:
            norm.add("/".join(parts[-2:]))
    return norm


FILE_INVENTORY_PATH = "file_inventory"


def _file_inventory_path_tokens(case_chunks):
    """Path tokens (file-level) named inside any file_inventory pseudo-file
    chunk for this case. Lets a citation of file_inventory carry the implied
    file-name into the log-overlap check.
    """
    tokens = set()
    for c in case_chunks or []:
        if c.get("file_path") != FILE_INVENTORY_PATH:
            continue
        for m in PATH_TOKEN.findall(c.get("text", "")):
            t = m.rstrip(".,;:)\"'")
            if "/" in t:
                head, tail = t.rsplit("/", 1)
                tail = tail.split(".", 1)[0]
                t = f"{head}/{tail}" if tail else head
            tokens.add(t)
    return tokens


def cited_overlaps_log(cited_paths, log_path_tokens, case_chunks=None):
    """True/False/None: overlap between model citations and files named in the log.

    If file_inventory is among cited_paths, its referenced file paths are
    pulled in and treated as if the model had cited those files directly.
    """
    if not log_path_tokens:
        return None
    expanded = list(cited_paths)
    if FILE_INVENTORY_PATH in cited_paths and case_chunks:
        expanded.extend(_file_inventory_path_tokens(case_chunks))
    for c in expanded:
        if c in log_path_tokens:
            return True
        parts = c.split("/")
        if len(parts) >= 2 and "/".join(parts[-2:]) in log_path_tokens:
            return True
    return False


def validate_citations(parsed, case_chunks):
    """Check each evidence_snippet against the actual chunks for this case.

    A citation is valid iff:
      - file_path is a non-empty string
      - file_path appears as the file_path of at least one chunk for this case
      - line_start and line_end are non-negative ints and line_start <= line_end
      - the cited [line_start, line_end] range overlaps the [line_start, line_end]
        of at least one chunk for that file_path

    Returns:
        {
          "all_cited_files_exist": bool,
          "all_line_ranges_exist": bool,
          "invalid_citations": [{"index": i, "issue": "...", "snippet": {...}}, ...]
        }
    """
    snippets = (parsed or {}).get("evidence_snippets") or []
    chunks_by_file: dict[str, list[tuple[int, int]]] = {}
    for c in case_chunks:
        chunks_by_file.setdefault(c["file_path"], []).append((c["line_start"], c["line_end"]))

    invalid: list[dict] = []
    files_ok = True
    ranges_ok = True

    for i, s in enumerate(snippets):
        if not isinstance(s, dict):
            invalid.append({"index": i, "issue": "snippet is not an object", "snippet": s})
            files_ok = ranges_ok = False
            continue
        fp = s.get("file_path")
        ls = s.get("line_start")
        le = s.get("line_end")
        if not isinstance(fp, str) or not fp:
            invalid.append({"index": i, "issue": "missing or empty file_path", "snippet": s})
            files_ok = ranges_ok = False
            continue
        if fp not in chunks_by_file:
            invalid.append({"index": i, "issue": f"file_path '{fp}' is not present in the prompt", "snippet": s})
            files_ok = False
            continue
        if not isinstance(ls, int) or not isinstance(le, int) or ls < 0 or le < 0:
            invalid.append({"index": i, "issue": "line_start/line_end missing or negative", "snippet": s})
            ranges_ok = False
            continue
        if ls > le:
            invalid.append({"index": i, "issue": f"line_start ({ls}) > line_end ({le})", "snippet": s})
            ranges_ok = False
            continue
        ranges = chunks_by_file[fp]
        if not any(ls <= cle and le >= cls for cls, cle in ranges):
            span = (min(r[0] for r in ranges), max(r[1] for r in ranges))
            invalid.append({
                "index": i,
                "issue": f"range [{ls},{le}] does not overlap any chunk for '{fp}' (chunks span [{span[0]},{span[1]}])",
                "snippet": s,
            })
            ranges_ok = False

    return {
        "all_cited_files_exist": files_ok,
        "all_line_ranges_exist": ranges_ok,
        "invalid_citations": invalid,
    }


# ---------- rule ----------

def derive(parsed, sel_top_cat, sel_score, sel_margin,
           has_log, log_path_tokens, citation_validity, case_chunks=None):
    """Map signals → (level, reasons, abstain). All inputs are production-available."""
    model_cat = (parsed or {}).get("issue_category")
    cited = [(s or {}).get("file_path") for s in (parsed or {}).get("evidence_snippets") or []]
    cited = [f for f in cited if f]

    if model_cat == ABSTAIN_CATEGORY:
        return "abstain", ["model itself returned no_error_or_insufficient_evidence"], True
    if sel_top_cat == ABSTAIN_CATEGORY:
        return "abstain", ["card retriever's top category is no_error_or_insufficient_evidence"], True

    pos, neg = [], []

    # Signal 1: model vs selector agreement
    if sel_top_cat == model_cat:
        pos.append(f"model pick ({model_cat}) agrees with card retriever")
    elif sel_top_cat:
        neg.append(f"model pick ({model_cat}) disagrees with card retriever ({sel_top_cat})")
    else:
        neg.append("card retriever produced no usable top category")

    # Signal 2: retrieval margin strength
    if sel_margin >= STRONG_MARGIN:
        pos.append(f"strong retrieval margin ({sel_margin:.3f} >= {STRONG_MARGIN})")
    elif sel_margin >= ADEQUATE_MARGIN:
        pos.append(f"adequate retrieval margin ({sel_margin:.3f})")
    else:
        neg.append(f"weak retrieval margin ({sel_margin:.3f} < {ADEQUATE_MARGIN})")

    # Signal 3: presence of log evidence
    if has_log:
        pos.append("solver log present in the prompt")
    else:
        neg.append("no solver log in the prompt; diagnosis from setup files alone")

    # Signal 4: citation validity (file-level + line-range)
    if not cited:
        neg.append("model cited no evidence files")
    elif not citation_validity["all_cited_files_exist"]:
        bad = sum(1 for v in citation_validity["invalid_citations"] if "not present" in v.get("issue", "") or "missing" in v.get("issue", ""))
        neg.append(f"{bad}/{len(cited)} cited files are not in the prompt")
    elif not citation_validity["all_line_ranges_exist"]:
        bad = len([v for v in citation_validity["invalid_citations"] if "overlap" in v.get("issue", "") or "line_" in v.get("issue", "")])
        neg.append(f"{bad}/{len(cited)} cited line ranges do not overlap any actual chunk")
    else:
        pos.append("all citations resolve to real chunks in the prompt")

    # Signal 5: cited-file overlap with log-named file (file_inventory expanded)
    overlap = cited_overlaps_log(cited, log_path_tokens, case_chunks)
    if overlap is True:
        pos.append("cited evidence file is named in the log error message")
    elif overlap is False:
        neg.append(f"cited evidence does not match any file named in the log (log mentions: {sorted(log_path_tokens)})")

    reasons = pos + neg
    if len(neg) == 0 and len(pos) >= 3:
        return "high", reasons, False
    if len(neg) >= 2:
        return "low", reasons, False
    return "medium", reasons, False


# ---------- public API ----------

def enrich_diagnosis(parsed_diagnosis: dict | None, case_chunks: list[dict]) -> dict:
    """Compute all calibration fields for a single diagnosis.

    Returns a dict ready to be merged into the inference-result JSON. Does not
    require or look at ground-truth labels.
    """
    cards, card_texts = load_card_index()
    sel_top_cat, sel_score, sel_margin = selector_signal(case_chunks, cards, card_texts)
    has_log = any(c["file_path"].startswith("log.") for c in case_chunks)
    log_path_tokens = files_named_in_logs(case_chunks)
    citation_validity = validate_citations(parsed_diagnosis, case_chunks)

    level, reasons, abstain = derive(
        parsed_diagnosis, sel_top_cat, sel_score, sel_margin,
        has_log, log_path_tokens, citation_validity, case_chunks,
    )

    return {
        "model_confidence": (parsed_diagnosis or {}).get("confidence"),
        "derived_confidence": level,
        "confidence_reasons": reasons,
        "abstention_recommended": abstain,
        "selector_signal": {
            "top_category": sel_top_cat,
            "top_score": round(sel_score, 4),
            "margin": round(sel_margin, 4),
        },
        "citation_validity": citation_validity,
    }


# ---------- CLI ----------

def load_chunks_for_case(chunks_path: Path, case_id: str):
    out = []
    with chunks_path.open() as f:
        for line in f:
            r = json.loads(line)
            if r["case_id"] == case_id:
                out.append(r)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chunks-path", type=Path, required=True)
    ap.add_argument("--diagnoses-dir", type=Path, required=True)
    args = ap.parse_args()

    diagnoses_paths = sorted(args.diagnoses_dir.glob("case_*.json"))
    print(f"{'case_id':<35s} {'model_conf':<12s} {'derived':<12s} {'abstain':<8s} citation_validity")
    print("-" * 130)
    for dp in diagnoses_paths:
        res = json.loads(dp.read_text())
        case_id = res["case_id"]
        chunks = load_chunks_for_case(args.chunks_path, case_id)
        enriched = enrich_diagnosis(res.get("parsed"), chunks)
        res.update(enriched)
        dp.write_text(json.dumps(res, indent=2))
        cv = enriched["citation_validity"]
        cv_str = f"files_ok={cv['all_cited_files_exist']} ranges_ok={cv['all_line_ranges_exist']} invalid={len(cv['invalid_citations'])}"
        print(f"{case_id:<35s} {enriched['model_confidence'] or '-':<12s} {enriched['derived_confidence']:<12s} "
              f"{str(enriched['abstention_recommended']):<8s} {cv_str}")


if __name__ == "__main__":
    main()
