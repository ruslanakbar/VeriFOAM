"""Build the base-case manifest used by the file_inventory pre-check.

For each case_id in `parsed_chunks_with_logs.jsonl` whose name ends with
`_good`, record the set of non-log file paths that the parser saw. This is
the ground-truth list of files that existed in the base (well-formed)
tutorial before any failure was injected. The pre-check uses this list to
flag deletions on the corresponding broken cases — e.g.
case_03_bc_bad_inlet inherits expected_files from case_03_good, not from a
global default.

Output:
  data/benchmark/base_case_manifest.json

Format (list of objects, per user spec):
  [
    {"base_case": "case_01_good", "expected_files": ["system/...", ...]},
    ...
  ]
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHUNKS = ROOT / "data" / "benchmark" / "parsed_chunks_with_logs.jsonl"
OUT = ROOT / "data" / "benchmark" / "base_case_manifest.json"


def main() -> None:
    by_case: dict[str, set[str]] = defaultdict(set)
    with CHUNKS.open() as f:
        for line in f:
            r = json.loads(line)
            if not r["case_id"].endswith("_good"):
                continue
            if r["file_path"].startswith("log."):
                continue
            by_case[r["case_id"]].add(r["file_path"])
    manifest = [
        {"base_case": cid, "expected_files": sorted(files)}
        for cid, files in sorted(by_case.items())
    ]
    OUT.write_text(json.dumps(manifest, indent=2))
    print(f"wrote {OUT}")
    for entry in manifest:
        print(f"  {entry['base_case']}: {len(entry['expected_files'])} files")
        for f in entry["expected_files"]:
            print(f"    - {f}")


if __name__ == "__main__":
    main()
