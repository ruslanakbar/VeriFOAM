# Diagnostic Cards — Source Inventory

Each card in `openfoam_diagnostic_cards.jsonl` carries:

- `source_type` — provenance class (manual / openfoam-source / openfoam-docs / design-rule)
- `verification_status` — whether claims were verified against authoritative source
- `sources` — list of URLs used during authoring

## Verification status legend

| Status prefix | Meaning |
|---|---|
| `verified_against_<file>` | Error string was grep-confirmed in the named OpenFOAM source file on github.com/OpenFOAM/OpenFOAM-dev |
| `paraphrased_no_verbatim_string` | Card describes the failure mode but does not quote a specific error string; backed by cfd.direct user guide |
| `paraphrased_general_OF_practice` | Card relies on general OpenFOAM operational knowledge / community practice, no single citable source |
| `design_rule_no_external_source` | Card encodes a behavior policy (abstention, no-error) — not a fact about OpenFOAM |

## Authoritative sources

- **OpenFOAM-dev source on GitHub:** https://github.com/OpenFOAM/OpenFOAM-dev — used to grep-verify exact error strings
- **CFD Direct user guide (v11):** https://cfd.direct/openfoam/user-guide/ — used for paraphrased operational guidance
- **OpenFOAM.com user guide:** https://www.openfoam.com/documentation/user-guide/ — used as cross-reference for boundary and mesh topics

## What was rejected

- Several draft error strings did not appear in the OpenFOAM source on grep (notably "Cannot find patchField entry for <name>" and "Cannot find solver for <field> in dictionary system/fvSolution"). These were dropped from cards in favor of the actual generic dictionary errors verified in `dictionary.C`.
- One draft also misquoted the wedge-patch warning as "Wedge patch X is not planar" — actual source emits "Wedge patch '<name>' may not be sufficiently planar" as a *warning*, not a fatal. Card `bc_004` reflects the correct wording and severity.

See `VeriFoam_completion.md` at the project root for the full provenance trail and per-card audit.
