"""Validate that diagnostic-card retrieval surfaces the right card for a symptom query.

Loads the cards JSONL, flattens each card's searchable fields into a text blob, and
runs the same TF-IDF + cosine setup used elsewhere in VeriFoam.

Acceptance gate (per Step 1, item 11): the canonical query
"invalid scheme name in fvSchemes" must return ns_001 OR ns_008 as the top
result. ns_008 (added in Step 3) is the more specific runtime-selection-table
card; ns_001 is the broader "missing or unknown scheme" card. Either is a
correct top-1 for this symptom.
"""
from __future__ import annotations

import json
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

CARDS_PATH = Path(__file__).resolve().parents[1] / "data" / "diagnostic_cards" / "openfoam_diagnostic_cards.jsonl"


def card_to_text(card: dict) -> str:
    parts = [card["title"], card["issue_category"]]
    for key in ("common_symptoms", "likely_files", "evidence_patterns",
                "likely_causes", "next_checks"):
        parts.extend(card.get(key, []))
    return "\n".join(parts)


def main() -> None:
    cards = [json.loads(line) for line in CARDS_PATH.open()]
    texts = [card_to_text(c) for c in cards]

    vec = TfidfVectorizer(
        lowercase=True,
        token_pattern=r"(?u)\b[A-Za-z_][A-Za-z0-9_]+\b",
        ngram_range=(1, 2),
        max_df=0.95,
    )
    matrix = vec.fit_transform(texts)

    # Each query: (label, text, accepted_top1_ids). Use a tuple to allow more than
    # one card to satisfy the gate when multiple cards correctly cover the symptom.
    queries = [
        ("acceptance gate (invalid scheme name)",
         "the model sees an invalid scheme name in fvSchemes",
         ("ns_001", "ns_008")),
        ("BC type misspelled in 0/U",
         "Unknown patchField type fixedvalue on inlet patch in 0/U",
         ("bc_001",)),
        ("missing solver block for p",
         "keyword p is undefined in dictionary system/fvSolution.solvers or is not a dictionary",
         ("md_001",)),
        ("Courant explosion",
         "Courant Number max grows above 100 then floating point exception",
         ("ts_001",)),
        ("continuity error",
         "Continuity error cannot be removed by adjusting the outflow",
         ("ts_002",)),
        ("dimension mismatch",
         "LHS and RHS of + have different dimensions [0 2 -2 0 0 0 0]",
         ("ud_001",)),
        ("no log provided",
         "user provided field files only, no solver log",
         ("ne_001",)),
    ]

    print(f"{'query':<45s} {'top1_id':<10s} {'top1_score':<11s} expected            ✓?")
    print("-" * 100)
    passes = 0
    for label, q, expected in queries:
        qv = vec.transform([q])
        sims = cosine_similarity(qv, matrix).ravel()
        top = sims.argsort()[::-1][:3]
        top1_id = cards[top[0]]["card_id"]
        ok = top1_id in expected
        if ok:
            passes += 1
        score = sims[top[0]]
        expected_str = "/".join(expected)
        print(f"{label:<45s} {top1_id:<10s} {score:<11.3f} {expected_str:<18s}  {'YES' if ok else 'NO'}")
        if not ok:
            top3 = [cards[i]["card_id"] for i in top]
            print(f"  top-3: {top3}")
    print("-" * 100)
    print(f"Pass: {passes}/{len(queries)}")


if __name__ == "__main__":
    main()
