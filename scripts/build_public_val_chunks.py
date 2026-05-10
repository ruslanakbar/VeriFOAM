"""Build a parsed-chunks JSONL for the four `public_val_*` items.

The expanded benchmark records public real-log validation items as bare
metadata JSONs in `benchmark_expanded/public_log_validation/`. Those items
have no case-directory contents and therefore are absent from
`parsed_chunks_with_logs.jsonl`. This script materialises a single-chunk
synthetic case per public_val item so they can run through the same
inference pipeline as the controlled-broken / control / insufficient-
evidence cases. The output mirrors the parsed_chunks schema.

Output:
  data/benchmark_expanded/parsed_chunks_public_val.jsonl

Each public_val item becomes:
  - one chunk at file_path = "log.public_val" containing the
    evidence_excerpt and a clearly marked synthetic-source preamble.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "data" / "benchmark_expanded"
PUBLIC_DIR = EXP / "public_log_validation"
OUT = EXP / "parsed_chunks_public_val.jsonl"


def main() -> None:
    out_lines: list[str] = []
    sources = sorted(PUBLIC_DIR.glob("public_val_*.json"))
    for path in sources:
        rec = json.loads(path.read_text())
        case_id = rec["case_id"]
        excerpt = (rec.get("evidence_excerpt") or "").strip()
        url = rec.get("source_url") or ""
        body = (
            "# PUBLIC LOG EXCERPT -- not produced by a local solver run.\n"
            f"# source: {url}\n"
            f"# portability: {rec.get('portability_note')}  "
            f"confirmed: {rec.get('confirmed_status')}\n"
            f"{excerpt}"
        )
        n_lines = len(body.splitlines())
        chunk = {
            "case_id": case_id,
            "file_path": "log.public_val",
            "chunk_index": 0,
            "line_start": 1,
            "line_end": max(1, n_lines),
            "text": body,
        }
        out_lines.append(json.dumps(chunk))
    OUT.write_text("\n".join(out_lines) + ("\n" if out_lines else ""))
    print(f"wrote {OUT}  ({len(out_lines)} chunks)")


if __name__ == "__main__":
    main()
