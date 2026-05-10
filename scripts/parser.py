"""Parse benchmark cases into chunks for retrieval.

Walks `data/benchmark/case_*/` directories, reads every text file, drops empty
lines, and emits fixed-size chunks (default: 5 non-empty lines per chunk) with
metadata. Line numbers refer to the original file so that evidence can be cited
back in terms the user can open and find.

Output (one JSON object per line):
    {
      "case_id":     "case_01_bc_bad_inlet",
      "file_path":   "0/U",
      "chunk_index": 0,
      "line_start":  1,     # 1-indexed, inclusive (original file)
      "line_end":    7,     # 1-indexed, inclusive (original file)
      "text":        "...joined with \\n..."
    }

The entire JSONL file is the input to the retrieval index (step 6).
"""
from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BENCH_DIR = PROJECT_ROOT / "data" / "benchmark"
OUT_PATH = BENCH_DIR / "parsed_chunks.jsonl"

CHUNK_SIZE = 5  # non-empty lines per chunk


def is_text_file(p: Path) -> bool:
    """Cheap binary guard: reject files with NUL bytes in the first 4 KB."""
    try:
        with p.open("rb") as f:
            head = f.read(4096)
    except OSError:
        return False
    return b"\x00" not in head


def iter_case_dirs(bench_dir: Path):
    for p in sorted(bench_dir.iterdir()):
        if p.is_dir() and p.name.startswith("case_"):
            yield p


def chunk_file(text: str, chunk_size: int):
    """Yield (chunk_index, line_start, line_end, chunk_text).

    Line numbers are 1-indexed and refer to the ORIGINAL file (before empty-line
    removal) so that evidence citations map back to what the user sees.
    """
    lines = text.splitlines()
    # (original_line_no, content) for non-empty lines only.
    nonempty = [(i + 1, ln) for i, ln in enumerate(lines) if ln.strip()]
    if not nonempty:
        return
    for ci, start in enumerate(range(0, len(nonempty), chunk_size)):
        window = nonempty[start:start + chunk_size]
        line_start = window[0][0]
        line_end = window[-1][0]
        chunk_text = "\n".join(ln for _, ln in window)
        yield ci, line_start, line_end, chunk_text


def main() -> None:
    if not BENCH_DIR.exists():
        raise SystemExit(f"Benchmark dir missing: {BENCH_DIR}")

    n_chunks = 0
    n_files = 0
    with OUT_PATH.open("w", encoding="utf-8") as out:
        for case_dir in iter_case_dirs(BENCH_DIR):
            case_id = case_dir.name
            for fp in sorted(case_dir.rglob("*")):
                if not fp.is_file() or not is_text_file(fp):
                    continue
                rel = fp.relative_to(case_dir).as_posix()
                try:
                    text = fp.read_text(encoding="utf-8")
                except UnicodeDecodeError:
                    continue
                file_chunks = 0
                for ci, ls, le, chunk_text in chunk_file(text, CHUNK_SIZE):
                    out.write(json.dumps({
                        "case_id": case_id,
                        "file_path": rel,
                        "chunk_index": ci,
                        "line_start": ls,
                        "line_end": le,
                        "text": chunk_text,
                    }, ensure_ascii=False) + "\n")
                    file_chunks += 1
                    n_chunks += 1
                if file_chunks:
                    n_files += 1
    print(f"Parsed {n_files} files into {n_chunks} chunks")
    print(f"Wrote {OUT_PATH}")


if __name__ == "__main__":
    main()
