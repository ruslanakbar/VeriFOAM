"""Driver for the final expanded-benchmark GGUF run.

Reads `benchmark_expanded/labels.csv`, selects the right chunks file per
item (the expanded JSONL for case-directory items, the synthetic
single-chunk JSONL for `public_val_*` items), and calls the frozen
`llm_infer.infer()` for each. Writes one JSON per case_id into
`benchmark_expanded/diagnoses_gguf/`.

Does not modify inference code, prompt rules, cards, the public-example
dataset, the public-example gate, calibration thresholds, or any
benchmark file. Aggregation happens in a separate script
(`aggregate_expanded_benchmark.py`).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from llm_infer import infer  # noqa: E402

EXP = ROOT / "data" / "benchmark_expanded"
LABELS = EXP / "labels.csv"
CHUNKS_LOCAL = EXP / "parsed_chunks_with_logs.jsonl"
CHUNKS_PUBLIC = EXP / "parsed_chunks_public_val.jsonl"
OUT_DIR = EXP / "diagnoses_gguf"


def chunks_path_for(case_type: str) -> Path:
    return CHUNKS_PUBLIC if case_type == "public_log_validation" else CHUNKS_LOCAL


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="llama-cpp", choices=("transformers", "llama-cpp"))
    ap.add_argument("--max-new-tokens", type=int, default=512)
    ap.add_argument("--only", nargs="*", default=None,
                    help="restrict run to specific case_ids")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with LABELS.open() as f:
        rows = list(csv.DictReader(f))

    if args.only:
        rows = [r for r in rows if r["case_id"] in args.only]

    print(f"Running {len(rows)} cases on backend={args.backend}", flush=True)
    t_total = time.time()
    for r in rows:
        cid = r["case_id"]
        ctype = r["case_type"]
        chunks_path = chunks_path_for(ctype)
        print(f"\n=== {cid}  [{ctype}] ===", flush=True)
        try:
            result = infer(cid, max_new_tokens=args.max_new_tokens,
                           chunks_path=chunks_path, backend=args.backend)
        except SystemExit as e:
            print(f"  SKIP — {e}", flush=True)
            continue
        # Stitch labels metadata onto the result for downstream aggregation.
        result["case_type"] = ctype
        result["true_category"] = r.get("true_category")
        result["expected_evidence_source"] = r.get("expected_evidence_source")
        result["expected_fault_file"] = r.get("expected_fault_file")
        result["base_case"] = r.get("base_case")
        result["mutation_type"] = r.get("mutation_type")
        out_path = OUT_DIR / f"{cid}.json"
        out_path.write_text(json.dumps(result, indent=2))
        print(f"  wrote {out_path}  ({result.get('elapsed_s')}s)", flush=True)
    print(f"\nTotal wall-clock: {time.time() - t_total:.1f}s")


if __name__ == "__main__":
    main()
