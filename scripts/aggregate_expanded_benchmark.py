"""Aggregate the expanded-benchmark GGUF run into per-sub-category and
combined metrics, plus a structured error analysis.

Reads:
  data/benchmark_expanded/diagnoses_gguf/case_*.json
  data/benchmark_expanded/labels.csv
  data/benchmark_expanded/parsed_chunks_with_logs.jsonl
  data/benchmark_expanded/parsed_chunks_public_val.jsonl

Writes:
  data/benchmark_expanded/diagnoses_gguf/_summary.json
  data/benchmark_expanded/final_evaluation_summary.md
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from llm_infer import (  # noqa: E402
    expected_files_for,
    load_case_chunks,
    rank_card_categories,
    select_public_examples,
    FEW_SHOT_MARGIN,
)

EXP = ROOT / "data" / "benchmark_expanded"
DIAG = EXP / "diagnoses_gguf"
LABELS = EXP / "labels.csv"
CHUNKS_LOCAL = EXP / "parsed_chunks_with_logs.jsonl"
CHUNKS_PUBLIC = EXP / "parsed_chunks_public_val.jsonl"

CONTROL_CATEGORY = "no_error_or_insufficient_evidence"


def _present_files() -> dict[str, set[str]]:
    out: dict[str, set[str]] = defaultdict(set)
    for p in (CHUNKS_LOCAL, CHUNKS_PUBLIC):
        if not p.exists():
            continue
        with p.open() as f:
            for line in f:
                r = json.loads(line)
                out[r["case_id"]].add(r["file_path"])
    return out


def _evidence_source_match(r: dict, cited_files: list[str], missing_expected: set[str]) -> bool:
    """Check whether the model cited any file named in expected_evidence_source.

    expected_evidence_source is a string like "0/U + log.synthetic" or
    "file_inventory + log.synthetic". For controls (no_error / insufficient)
    the value is "None" or "log.synthetic" or empty — if there is no
    expected source, the match check is N/A and returns True iff the model
    correctly abstained (handled by the caller).
    """
    src = (r.get("expected_evidence_source") or "").strip()
    if not src or src.lower() in ("none", "n/a", "null"):
        return False
    expected_tokens = [s.strip() for s in src.replace("+", ",").split(",")]
    expected_tokens = [t for t in expected_tokens if t and t.lower() != "none"]
    if not expected_tokens:
        return False
    for tok in expected_tokens:
        # Special case: "file_inventory" expected → cited 'file_inventory' counts.
        if tok == "file_inventory" and "file_inventory" in cited_files:
            return True
        for cf in cited_files:
            if tok in cf or cf in tok:
                return True
    # If the model cited file_inventory but expected_evidence_source names a
    # core file that is in fact missing from the case, accept the inventory
    # citation as a valid alias.
    if "file_inventory" in cited_files and any(t in missing_expected for t in expected_tokens):
        return True
    return False


def _bucket_metrics(rows: list[dict]) -> dict:
    n = len(rows)
    if n == 0:
        return {"n": 0}
    schema_valid = sum(1 for r in rows if r["schema_valid"])
    top1 = sum(1 for r in rows if r["top1_ok"])
    top3 = sum(1 for r in rows if r["top3_ok"])
    ev = sum(1 for r in rows if r["evidence_source_ok"])
    cv = sum(1 for r in rows
             if r["citation_validity"].get("all_cited_files_exist")
             and r["citation_validity"].get("all_line_ranges_exist"))
    cited_pub = sum(1 for r in rows if r["cited_public_example_id"])
    cited_inv = sum(1 for r in rows if r["cited_file_inventory"])
    abstain = sum(1 for r in rows if r.get("abstention_recommended"))
    derived: dict[str, int] = {}
    for r in rows:
        derived[r["derived_confidence"] or "unknown"] = derived.get(r["derived_confidence"] or "unknown", 0) + 1
    lat = [r["elapsed_s"] for r in rows if r.get("elapsed_s") is not None]
    n_pub = [r["n_public_examples_in_prompt"] for r in rows]
    return {
        "n": n,
        "json_schema_valid": f"{schema_valid}/{n}",
        "category_top1": f"{top1}/{n}",
        "category_top3": f"{top3}/{n}",
        "evidence_source_match": f"{ev}/{n}",
        "citation_validity_clean": f"{cv}/{n}",
        "cited_public_example": f"{cited_pub}/{n}",
        "cited_file_inventory": f"{cited_inv}/{n}",
        "abstention_recommended": f"{abstain}/{n}",
        "derived_confidence_dist": derived,
        "latency_range_s": [round(min(lat), 2), round(max(lat), 2)] if lat else None,
        "latency_mean_s": round(mean(lat), 2) if lat else None,
        "n_public_examples_per_case": {
            "min": min(n_pub) if n_pub else 0,
            "max": max(n_pub) if n_pub else 0,
            "mean": round(mean(n_pub), 2) if n_pub else 0.0,
        },
    }


def main() -> None:
    with LABELS.open() as f:
        labels = list(csv.DictReader(f))
    by_id = {r["case_id"]: r for r in labels}
    present = _present_files()

    rows = []
    for r in labels:
        cid = r["case_id"]
        path = DIAG / f"{cid}.json"
        if not path.exists():
            continue
        d = json.loads(path.read_text())
        parsed = d.get("parsed") or {}
        top1 = parsed.get("issue_category")
        alts = parsed.get("alternate_categories") or []
        snippets = parsed.get("evidence_snippets") or []
        cited_files = [s.get("file_path") for s in snippets if isinstance(s, dict)]
        true_cat = r["true_category"]

        # Recompute the public-example picks against the same chunks the
        # frozen pipeline saw.  This is purely descriptive — no inference is
        # re-run and the gate is unchanged.
        chunks_path = CHUNKS_PUBLIC if r["case_type"] == "public_log_validation" else CHUNKS_LOCAL
        try:
            chunks = load_case_chunks(cid, chunks_path)
        except SystemExit:
            chunks = []
        ranked = rank_card_categories(chunks)
        sel_cat = ranked[0][0] if ranked else None
        margin = (ranked[0][1] - ranked[1][1]) if len(ranked) >= 2 else float("inf")
        abstained = margin < FEW_SHOT_MARGIN
        picks = select_public_examples(
            chunks, selector_category=sel_cat, selector_abstained=abstained
        ) if chunks else []
        public_ids = {rec["case_id"] for _, rec in picks}
        cited_public = [c for c in cited_files if c in public_ids]

        expected = set(expected_files_for(cid))
        missing_expected = expected - present.get(cid, set())

        evidence_source_ok = _evidence_source_match(r, cited_files, missing_expected)
        # For no_error / insufficient_evidence controls, expected_evidence_source is
        # often "None" — the right "evidence" outcome is the model abstaining via
        # top-1=no_error_or_insufficient_evidence. Treat correct abstention as
        # evidence_source_ok=True for those buckets.
        if not evidence_source_ok and r["case_type"] in (
            "no_error_control", "insufficient_evidence_control"
        ):
            if top1 == CONTROL_CATEGORY:
                evidence_source_ok = True

        row = {
            "case_id": cid,
            "case_type": r["case_type"],
            "true": true_cat,
            "top1": top1,
            "alts": alts,
            "top1_ok": top1 == true_cat,
            "top3_ok": top1 == true_cat or true_cat in alts,
            "expected_evidence_source": r.get("expected_evidence_source"),
            "evidence_source_ok": evidence_source_ok,
            "evidence_files_cited": cited_files,
            "cited_file_inventory": "file_inventory" in cited_files,
            "cited_public_example_id": cited_public,
            "model_confidence": d.get("model_confidence") or parsed.get("confidence"),
            "derived_confidence": d.get("derived_confidence"),
            "confidence_reasons": d.get("confidence_reasons", []),
            "abstention_recommended": d.get("abstention_recommended"),
            "selector_signal": d.get("selector_signal") or {},
            "elapsed_s": d.get("elapsed_s"),
            "tok_per_s": d.get("tok_per_s"),
            "prompt_tokens": d.get("prompt_tokens"),
            "completion_tokens": d.get("completion_tokens"),
            "schema_valid": not d.get("schema_errors"),
            "schema_errors": d.get("schema_errors") or [],
            "citation_validity": d.get("citation_validity") or {},
            "n_public_examples_in_prompt": len(picks),
            "missing_expected_files": sorted(missing_expected),
            "base_case": r.get("base_case"),
            "mutation_type": r.get("mutation_type"),
        }
        rows.append(row)

    by_bucket: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_bucket[r["case_type"]].append(r)

    metrics = {
        "all_combined": _bucket_metrics(rows),
        "controlled_broken": _bucket_metrics(by_bucket["controlled_broken"]),
        "no_error_control": _bucket_metrics(by_bucket["no_error_control"]),
        "insufficient_evidence_control": _bucket_metrics(by_bucket["insufficient_evidence_control"]),
        "public_log_validation": _bucket_metrics(by_bucket["public_log_validation"]),
    }

    # Error analysis
    errors: dict[str, list[dict]] = {
        "wrong_top1": [],
        "evidence_source_mismatch": [],
        "invalid_citation": [],
        "no_error_misclassified_as_broken": [],
        "broken_misclassified_as_no_error": [],
        "overconfident_failure": [],
    }
    for r in rows:
        if not r["top1_ok"]:
            errors["wrong_top1"].append({
                "case_id": r["case_id"], "case_type": r["case_type"],
                "true": r["true"], "top1": r["top1"], "alts": r["alts"],
                "model_confidence": r["model_confidence"],
                "derived_confidence": r["derived_confidence"],
            })
        if not r["evidence_source_ok"] and r["case_type"] == "controlled_broken":
            errors["evidence_source_mismatch"].append({
                "case_id": r["case_id"], "true": r["true"],
                "expected_source": r["expected_evidence_source"],
                "cited_files": r["evidence_files_cited"],
            })
        if r["citation_validity"].get("invalid_citations"):
            errors["invalid_citation"].append({
                "case_id": r["case_id"],
                "invalid": r["citation_validity"]["invalid_citations"],
            })
        if r["case_type"] in ("no_error_control", "insufficient_evidence_control") \
                and r["top1"] != CONTROL_CATEGORY:
            errors["no_error_misclassified_as_broken"].append({
                "case_id": r["case_id"], "case_type": r["case_type"],
                "top1": r["top1"], "model_confidence": r["model_confidence"],
                "derived_confidence": r["derived_confidence"],
            })
        if r["case_type"] == "controlled_broken" and r["top1"] == CONTROL_CATEGORY:
            errors["broken_misclassified_as_no_error"].append({
                "case_id": r["case_id"], "true": r["true"],
                "model_confidence": r["model_confidence"],
                "derived_confidence": r["derived_confidence"],
            })
        # Overconfident failure = model said high but was wrong, AND derived was high.
        if not r["top1_ok"] and r["model_confidence"] == "high" \
                and r["derived_confidence"] == "high":
            errors["overconfident_failure"].append({
                "case_id": r["case_id"], "true": r["true"], "top1": r["top1"],
            })

    out = {
        "benchmark": "verifoam_expanded",
        "date": "2026-05-09",
        "model": "google/gemma-4-E4B-it (Q4_K_M GGUF via llama-cpp-python)",
        "runtime": "llama.cpp on CPU",
        "frozen_pipeline": True,
        "n_total_in_labels": len(labels),
        "n_inferred": len(rows),
        "metrics_by_bucket": metrics,
        "errors": errors,
        "per_case": rows,
    }
    out_json = DIAG / "_summary.json"
    out_json.write_text(json.dumps(out, indent=2))
    print(f"wrote {out_json}")

    # Markdown
    lines: list[str] = []
    lines.append("# VeriFoam expanded benchmark — final GGUF evaluation\n")
    lines.append(f"**Date:** 2026-05-09")
    lines.append(f"**Model:** Gemma-4 E4B-it Q4_K_M (GGUF) on llama.cpp CPU")
    lines.append(f"**Pipeline:** frozen — inference code, prompt rules, cards, public-example dataset & gate, calibration thresholds, benchmark files all unchanged")
    lines.append(f"**Items inferred:** {len(rows)} of {len(labels)} (4 public_val items run on synthetic single-chunk inputs derived from their evidence_excerpt)\n")

    lines.append("## Metrics by bucket\n")
    lines.append("| bucket | n | schema | top-1 | top-3 | evidence src | cit. valid | cite_inv | cite_pub | abstain | derived (h/m/l/abs) | lat mean (s) |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|")
    for name, label in [
        ("all_combined", "ALL combined"),
        ("controlled_broken", "controlled_broken"),
        ("no_error_control", "no_error_control"),
        ("insufficient_evidence_control", "insufficient_evidence_control"),
        ("public_log_validation", "public_log_validation (supplemental)"),
    ]:
        m = metrics[name]
        if m.get("n", 0) == 0:
            continue
        d = m["derived_confidence_dist"]
        derived_str = f"{d.get('high', 0)}/{d.get('medium', 0)}/{d.get('low', 0)}/{d.get('abstain', 0)}"
        lines.append(
            f"| {label} | {m['n']} | {m['json_schema_valid']} | {m['category_top1']} | "
            f"{m['category_top3']} | {m['evidence_source_match']} | {m['citation_validity_clean']} | "
            f"{m['cited_file_inventory']} | {m['cited_public_example']} | {m['abstention_recommended']} | "
            f"{derived_str} | {m['latency_mean_s']} |"
        )
    lines.append("")

    lines.append("## Per-case detail (controlled_broken)\n")
    lines.append("| case_id | true | top-1 | top-3? | ev. src ✓ | cited | derived | inv chunk |")
    lines.append("|---|---|---|:---:|:---:|---|:---:|:---:|")
    for r in by_bucket["controlled_broken"]:
        cited = ", ".join(r["evidence_files_cited"]) or "-"
        if len(cited) > 60:
            cited = cited[:57] + "..."
        lines.append(
            f"| {r['case_id']} | {r['true']} | {r['top1']} | "
            f"{'✓' if r['top3_ok'] else '✗'} | "
            f"{'✓' if r['evidence_source_ok'] else '✗'} | "
            f"{cited} | {r['derived_confidence']} | "
            f"{'yes' if r['cited_file_inventory'] else '-'} |"
        )
    lines.append("")

    lines.append("## Per-case detail (controls)\n")
    lines.append("| case_id | case_type | top-1 | model_conf | derived | abstain? | cited |")
    lines.append("|---|---|---|---|---|:---:|---|")
    for r in by_bucket["no_error_control"] + by_bucket["insufficient_evidence_control"]:
        cited = ", ".join(r["evidence_files_cited"]) or "-"
        if len(cited) > 50:
            cited = cited[:47] + "..."
        lines.append(
            f"| {r['case_id']} | {r['case_type']} | {r['top1']} | {r['model_confidence']} | "
            f"{r['derived_confidence']} | "
            f"{'yes' if r['abstention_recommended'] else 'no'} | {cited} |"
        )
    lines.append("")

    if by_bucket["public_log_validation"]:
        lines.append("## Public-log validation (supplemental — NOT full ground truth)\n")
        lines.append("| case_id | true | top-1 | top-3? | model_conf | derived | abstain? |")
        lines.append("|---|---|---|:---:|---|---|:---:|")
        for r in by_bucket["public_log_validation"]:
            lines.append(
                f"| {r['case_id']} | {r['true']} | {r['top1']} | "
                f"{'✓' if r['top3_ok'] else '✗'} | "
                f"{r['model_confidence']} | {r['derived_confidence']} | "
                f"{'yes' if r['abstention_recommended'] else 'no'} |"
            )
        lines.append("")

    lines.append("## Error analysis\n")
    for key, items in errors.items():
        lines.append(f"### {key.replace('_', ' ')} — {len(items)} case(s)\n")
        if not items:
            lines.append("_(none)_\n")
            continue
        for it in items:
            lines.append("- " + json.dumps(it, default=str))
        lines.append("")

    lines.append("## Notes\n")
    lines.append(
        "- `public_log_validation` results are reported separately as supplemental "
        "real-log signal. Each item was inferred against a single-chunk synthetic "
        "input that wraps its `evidence_excerpt`; it is not a full reproducible "
        "case. Top-1 accuracy here measures the model's ability to recognise the "
        "fault category in real-world error language only."
    )
    lines.append(
        "- `evidence_source_match` for `controlled_broken` checks whether the "
        "cited evidence files include any token from the labels.csv "
        "`expected_evidence_source` column (e.g. `0/U`, `system/fvSchemes`, "
        "`file_inventory`). For controls (no_error / insufficient), correct "
        "abstention is treated as a match."
    )
    lines.append(
        "- No calibration thresholds, gate parameters, prompt rules, cards, or "
        "datasets were changed for this run."
    )

    out_md = EXP / "final_evaluation_summary.md"
    out_md.write_text("\n".join(lines))
    print(f"wrote {out_md}")


if __name__ == "__main__":
    main()
