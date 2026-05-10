"""
Deterministic final-decision / abstention controller for VeriFoam.

Adds four new top-level fields to each diagnosis JSON:
  - raw_issue_category: <value of parsed.issue_category>
  - final_issue_category: <overridden category or same as raw>
  - final_abstention_recommended: boolean
  - final_decision_reasons: list of strings explaining why rules fired

Writes enriched JSONs to data/benchmark_expanded/diagnoses_gguf_final/
Generates a summary report in data/benchmark_expanded/final_decision_summary.md
"""

import os
import json
import csv
import re
import sys
from pathlib import Path
from collections import defaultdict

# Setup paths
ROOT = Path(__file__).resolve().parents[1]
EXP_DIR = ROOT / "data" / "benchmark_expanded"
DIAG_DIR = EXP_DIR / "diagnoses_gguf"
OUTPUT_DIR = EXP_DIR / "diagnoses_gguf_final"
SUMMARY_PATH = EXP_DIR / "final_decision_summary.md"
LABELS_PATH = EXP_DIR / "labels.csv"
CHUNKS_LOCAL = EXP_DIR / "parsed_chunks_with_logs.jsonl"
CHUNKS_PUBLIC = EXP_DIR / "parsed_chunks_public_val.jsonl"

# Add scripts to path for imports
sys.path.insert(0, str(ROOT / "scripts"))
from aggregate_expanded_benchmark import _evidence_source_match
from llm_infer import expected_files_for

# Constants
CONTROL_CATEGORY = "no_error_or_insufficient_evidence"

TRIGGERS = {
    "boundary_condition_mistake": [
        r"Unknown patchField type",
        r"inconsistent patch and patchField types",
        r"patch .* not found",
        r"invalid boundary condition type",
    ],
    "missing_dictionary_entry": [
        r"keyword .* is undefined",
        r"cannot open file",
        r"file_inventory missing expected file",
        r"missing dictionary",
        r"is not a dictionary",
    ],
    "numerical_scheme_issue": [
        r"Unknown grad scheme",
        r"Unknown div scheme",
        r"Unknown laplacian scheme",
        r"Unknown surfaceInterpolationScheme type",
        r"Cannot find scheme for",
    ],
    "time_step_or_courant_issue": [
        r"Courant Number max",
        r"Floating point exception",
        r"sigFpe",
        r"residuals diverging",
    ],
    "unit_or_dimension_mismatch": [
        r"Different dimensions",
        r"LHS and RHS have different dimensions",
        r"dimensions mismatch",
    ],
}

def load_labels():
    labels = {}
    with LABELS_PATH.open() as f:
        reader = csv.DictReader(f)
        for row in reader:
            labels[row["case_id"]] = row
    return labels

def load_all_chunks():
    chunks_by_case = defaultdict(list)
    for p in [CHUNKS_LOCAL, CHUNKS_PUBLIC]:
        if p.exists():
            with p.open() as f:
                for line in f:
                    c = json.loads(line)
                    chunks_by_case[c["case_id"]].append(c)
    return chunks_by_case

def get_case_chunks_with_inventory(case_id, chunks_by_case):
    chunks = chunks_by_case.get(case_id, [])
    expected = expected_files_for(case_id)
    if expected:
        present = {c["file_path"] for c in chunks}
        missing = [f for f in expected if f not in present]
        if missing:
            body = "\n".join(f"Missing expected file: {f}" for f in missing)
            inv = {
                "case_id": case_id,
                "file_path": "file_inventory",
                "chunk_index": 0,
                "line_start": 1,
                "line_end": len(missing),
                "text": body,
            }
            return [inv] + chunks
    return chunks

def run_controller():
    # Ensure output dir exists
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    labels = load_labels()
    chunks_by_case = load_all_chunks()
    
    results = []
    case_files = sorted(list(DIAG_DIR.glob("case_*.json")) + list(DIAG_DIR.glob("exp_*.json")) + list(DIAG_DIR.glob("public_val_*.json")))
    
    for diag_path in case_files:
        if diag_path.name == "_summary.json":
            continue
            
        with diag_path.open() as f:
            data = json.load(f)
            
        case_id = data["case_id"]
        chunks = get_case_chunks_with_inventory(case_id, chunks_by_case)
        
        # Rule 1 & 2
        raw_issue_category = data["parsed"]["issue_category"]
        final_issue_category = raw_issue_category
        final_abstention_recommended = False
        reasons = []
        
        # Join text for scanning (Rule 4)
        logs = [c["text"] for c in chunks if c["file_path"].startswith("log.")]
        inv = [c["text"] for c in chunks if c["file_path"] == "file_inventory"]
        others = [c["text"] for c in chunks if not c["file_path"].startswith("log.") and c["file_path"] != "file_inventory"]
        
        # Snippets text (Rule 4, bullet 4)
        snippet_texts = []
        for snip in data["parsed"].get("evidence_snippets", []):
            fp = snip.get("file_path", "")
            snippet_texts.append(fp)
            # Find the actual text if possible (though chunks already cover it)
            # We join the file_path itself as instructed.
            
        joined_text = "\n".join(logs + inv + others + snippet_texts)
        
        # Rule 3
        if raw_issue_category == CONTROL_CATEGORY:
            reasons.append(f"Model already returned {CONTROL_CATEGORY}; no override.")
        else:
            # Rule 5 & 6: Trigger check
            fired_any = False
            for cat, patterns in TRIGGERS.items():
                cat_fired = False
                for p in patterns:
                    if re.search(p, joined_text, re.IGNORECASE):
                        cat_fired = True
                        if cat == raw_issue_category:
                            reasons.append(f"Trigger '{p}' fired for category {cat}.")
                        break
                
                # Compound rules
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

                # Alias for missing_dictionary_entry (Note a)
                if cat == "missing_dictionary_entry":
                    if any(c["file_path"] == "file_inventory" and "Missing expected file:" in c["text"] for c in chunks):
                        cat_fired = True
                        if cat == raw_issue_category and not any("Trigger" in r and cat in r for r in reasons):
                            reasons.append(f"Alias trigger (file_inventory Missing expected file) fired for category {cat}.")

                if cat_fired and cat == raw_issue_category:
                    fired_any = True
            
            # Rule 7: Abstention rule
            if not fired_any and data.get("derived_confidence") == "low":
                final_issue_category = CONTROL_CATEGORY
                final_abstention_recommended = True
                reasons.append("No category-specific fatal/error evidence found; derived confidence is low.")
            
            # Rule 8: Insufficient-evidence rule
            # "if the case has no log chunk at all AND no chunk in 0/, system/, or constant/ together"
            has_log = any(c["file_path"].startswith("log.") for c in chunks)
            has_0 = any(c["file_path"].startswith("0/") for c in chunks)
            has_system = any(c["file_path"].startswith("system/") for c in chunks)
            has_constant = any(c["file_path"].startswith("constant/") for c in chunks)
            
            if not has_log and (not has_0 or not has_system or not has_constant) and not fired_any:
                final_issue_category = CONTROL_CATEGORY
                final_abstention_recommended = True
                reasons.append("No solver log and partial files; no direct fault evidence.")

        # Update data
        data["raw_issue_category"] = raw_issue_category
        data["final_issue_category"] = final_issue_category
        data["final_abstention_recommended"] = final_abstention_recommended
        data["final_decision_reasons"] = reasons
        
        # Write enriched JSON
        out_path = OUTPUT_DIR / diag_path.name
        with out_path.open("w") as f:
            json.dump(data, f, indent=2)
            
        results.append(data)
    
    return results

def compute_metrics(results, labels, chunks_by_case):
    buckets = ["controlled_broken", "no_error_control", "insufficient_evidence_control", "public_log_validation", "all_combined"]
    
    # Pre-compute present files for _evidence_source_match
    present_files = {cid: {c["file_path"] for c in chunks} for cid, chunks in chunks_by_case.items()}
    
    def get_metrics(subset, mode="raw"):
        if not subset:
            return {"n": 0}
            
        cat_field = "raw_issue_category" if mode == "raw" else "final_issue_category"
        abstain_field = "abstention_recommended" if mode == "raw" else "final_abstention_recommended"
        
        top1_ok = 0
        top3_ok = 0
        ev_ok = 0
        cv_clean = 0
        abstain_count = 0
        
        conf_dist = defaultdict(int)
        
        for r in subset:
            cid = r["case_id"]
            true_cat = r.get("true_category")
            if not true_cat and cid in labels:
                true_cat = labels[cid]["true_category"]
            
            chosen_cat = r[cat_field]
            
            # top1
            if chosen_cat == true_cat:
                top1_ok += 1
            
            # top3
            alternates = r["parsed"].get("alternate_categories", [])
            if chosen_cat == true_cat or true_cat in alternates:
                top3_ok += 1
                
            # evidence source match
            cited_files = [snip["file_path"] for snip in r["parsed"].get("evidence_snippets", [])]
            expected = set(expected_files_for(cid))
            missing_expected = expected - present_files.get(cid, set())
            
            ev_source_ok = _evidence_source_match(r, cited_files, missing_expected)
            # Logic from aggregate_expanded_benchmark.py for controls
            if not ev_source_ok and r["case_type"] in ("no_error_control", "insufficient_evidence_control"):
                if chosen_cat == CONTROL_CATEGORY:
                    ev_source_ok = True
            
            if ev_source_ok:
                ev_ok += 1
                
            # citation validity clean
            cv = r.get("citation_validity", {})
            if cv.get("all_cited_files_exist") and cv.get("all_line_ranges_exist"):
                cv_clean += 1
                
            # abstention
            if r.get(abstain_field):
                abstain_count += 1
                
            # confidence dist (from derived_confidence)
            conf_dist[r.get("derived_confidence", "unknown")] += 1
            
        n = len(subset)
        return {
            "n": n,
            "top1": top1_ok / n if n > 0 else 0,
            "top3": top3_ok / n if n > 0 else 0,
            "evidence": ev_ok / n if n > 0 else 0,
            "cv": cv_clean / n if n > 0 else 0,
            "abstain": abstain_count,
            "conf_dist": dict(conf_dist)
        }

    summary = {}
    for b in buckets:
        if b == "all_combined":
            subset = results
        else:
            subset = [r for r in results if r["case_type"] == b]
        
        summary[b] = {
            "raw": get_metrics(subset, "raw"),
            "final": get_metrics(subset, "final")
        }
    
    return summary

def format_summary_table(summary, mode="raw"):
    lines = []
    lines.append(f"| Sub-category | N | Top-1 | Top-3 | Ev-Match | CV-Clean | Abstain | Conf Dist |")
    lines.append(f"| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |")
    
    for b in ["controlled_broken", "no_error_control", "insufficient_evidence_control", "public_log_validation", "all_combined"]:
        m = summary[b][mode]
        if m["n"] == 0:
            continue
        conf_str = ", ".join(f"{k}:{v}" for k, v in sorted(m["conf_dist"].items()))
        lines.append(f"| {b} | {m['n']} | {m['top1']:.1%} | {m['top3']:.1%} | {m['evidence']:.1%} | {m['cv']:.1%} | {m['abstain']} | {conf_str} |")
    
    return "\n".join(lines)

def write_summary(summary, results):
    content = []
    content.append("# Final Decision Controller Summary Report\n")
    
    content.append("## Raw Model Metrics")
    content.append(format_summary_table(summary, "raw"))
    content.append("\n")
    
    content.append("## Final Decision Metrics")
    content.append(format_summary_table(summary, "final"))
    content.append("\n")
    
    content.append("## What the Controller Flipped")
    content.append("| Case ID | Case Type | Raw Category | Final Category | Abstain? | Reasons |")
    content.append("| :--- | :--- | :--- | :--- | :--- | :--- |")
    
    flips = []
    for r in results:
        if r["raw_issue_category"] != r["final_issue_category"] or r["final_abstention_recommended"]:
            reasons = "; ".join(r["final_decision_reasons"])
            content.append(f"| {r['case_id']} | {r['case_type']} | {r['raw_issue_category']} | {r['final_issue_category']} | {r['final_abstention_recommended']} | {reasons} |")
            flips.append(r["case_id"])
            
    content.append("\n## Decisions Held / Not Changed")
    content.append(f"Total cases: {len(results)}")
    content.append(f"Total flips/abstentions: {len(flips)}")
    content.append(f"Percentage held: {(len(results) - len(flips)) / len(results):.1%}")
    
    SUMMARY_PATH.write_text("\n".join(content))
    return flips

if __name__ == "__main__":
    results = run_controller()
    labels = load_labels()
    chunks_by_case = load_all_chunks()
    summary = compute_metrics(results, labels, chunks_by_case)
    flips = write_summary(summary, results)
    
    # Print requested stdout
    print(f"Controller script: scripts/final_decision_controller.py")
    print(f"Summary report: data/benchmark_expanded/final_decision_summary.md")
    print("\nRaw-vs-Final Top-1 by bucket:")
    for b in ["controlled_broken", "no_error_control", "insufficient_evidence_control", "public_log_validation", "all_combined"]:
        r_top1 = summary[b]["raw"]["top1"]
        f_top1 = summary[b]["final"]["top1"]
        print(f"  {b:30}: {r_top1:.1%} -> {f_top1:.1%}")
        
    print(f"\nCases flipped ({len(flips)}):")
    for fid in flips:
        print(f"  {fid}")
