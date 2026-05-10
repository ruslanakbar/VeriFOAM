# VeriFoam web_real_logs dataset summary

Supplemental real-log RAG evidence sourced from public OpenFOAM issue trackers, Q&A sites, and university notes.

> **This is supplemental RAG evidence, not benchmark ground truth.** These records are intended to enrich retrieval at inference time once manual review activates them. They are not used to grade the LLM.

## Files

| File | Purpose |
|---|---|
| `openfoam_real_log_examples_full.jsonl` | All validated records (one JSON per line). `active_in_retrieval=false` on every record. |
| `openfoam_real_log_examples_reviewed_active.jsonl` | The 12–15 safest records, balanced across categories. Each carries `recommended_for_activation=true`; `active_in_retrieval` is still `false`. |
| `supplemental_cases_source.json` | Provenance copy of the original JSON array as supplied. |

## Totals

- Total examples: **22**
- Recommended for activation: **15**
- Kept inactive (no recommendation): **7**

## Count by issue_category

| Category | Total | Recommended for activation |
|---|---:|---:|
| `boundary_condition_mistake` | 4 | 2 |
| `missing_dictionary_entry` | 7 | 3 |
| `no_error_or_insufficient_evidence` | 2 | 2 |
| `numerical_scheme_issue` | 4 | 4 |
| `time_step_or_courant_issue` | 3 | 2 |
| `unit_or_dimension_mismatch` | 2 | 2 |

## Count by portability_note

| portability_note | Count |
|---|---:|
| `openfoam_derived_package` | 10 |
| `stock_openfoam` | 12 |

## Count by confirmed_status

| confirmed_status | Count |
|---|---:|
| `confirmed` | 11 |
| `explicit_error_string_only` | 8 |
| `plausible_unconfirmed` | 3 |

## Count by review_status

| review_status | Count |
|---|---:|
| `needs_manual_review` | 1 |
| `verified_ready_for_manual_review` | 21 |

## Examples recommended for activation

Mechanical selection rule per category: sort candidates by
`(portability_note: stock_openfoam < openfoam_derived_package, confirmed_status: confirmed < plausible_unconfirmed < explicit_error_string_only)`
then take up to the per-category upper bound. The intent is to prefer
portable, maintainer-confirmed real logs and avoid framework-specific
error strings that may not occur in stock OpenFOAM.

### `boundary_condition_mistake` — 2/4 (target 2-2)

- **web_stackoverflow_boundary_condition_mistake_1** — stock_openfoam, confirmed
  - source: https://stackoverflow.com/questions/51976558/axisymmetric-blockmeshdict-foam-fatal-error-wedge-centre-plane-does-not-al
  - excerpt: `--> FOAM FATAL ERROR: wedge wedgeFront centre plane does not align with a coordinate plane by 0.360319`
- **web_gitlab_boundary_condition_mistake_3** — stock_openfoam, plausible_unconfirmed
  - source: https://develop.openfoam.com/Development/OpenFOAM-plus/-/issues/946
  - excerpt: `--> FOAM FATAL IO ERROR: Unknown patchField type compressible::turbulentHeatFluxTemperature for patch type wall`

### `missing_dictionary_entry` — 3/7 (target 2-3)

- **web_gitlab_missing_dictionary_entry_3** — stock_openfoam, confirmed
  - source: https://develop.openfoam.com/Development/OpenFOAM-plus/-/issues/992
  - excerpt: `Executing: pimpleFoam -postProcess -> --> FOAM FATAL IO ERROR: keyword transportModel is undefined in dictionary ".../constant/transportProp`
- **web_stackoverflow_missing_dictionary_entry_1** — stock_openfoam, confirmed
  - source: https://stackoverflow.com/questions/48421407/openfoam-foam-fatal-error-unknown-turbulencemodel-type-rasmodel
  - excerpt: `--> FOAM FATAL ERROR: Unknown TurbulenceModel type RASModel. Valid TurbulenceModel types: 3 ( LES RAS laminar )`
- **web_stackoverflow_missing_dictionary_entry_2** — stock_openfoam, confirmed
  - source: https://stackoverflow.com/questions/76226472/how-to-solve-the-laplacian-scheme-in-openfoam-with-undefined-parameters
  - excerpt: `--> FOAM FATAL IO ERROR: keyword laplacian(alphae,e) is undefined in dictionary ".../system/fin/fvSchemes/laplacianSchemes"`

### `no_error_or_insufficient_evidence` — 2/2 (target 1-2)

- **web_github_no_error_or_insufficient_evidence_1** — stock_openfoam, confirmed
  - source: https://github.com/precice/tutorials/issues/575
  - excerpt: `Courant Number mean: 1.10395 max: 7.67523 Time = 0.05 PIMPLE: iteration 1 smoothSolver: Solving for cellDisplacementx, Initial residual = 0.`
- **web_github_no_error_or_insufficient_evidence_2** — stock_openfoam, explicit_error_string_only
  - source: https://github.com/gerlero/openfoam-app/issues/160
  - excerpt: `ExecutionTime = 0.16 s ClockTime =`

### `numerical_scheme_issue` — 4/4 (target 3-4)

- **web_exeter_numerical_scheme_issue_1** — stock_openfoam, confirmed
  - source: http://www.thevisualroom.com/26_openfoam_tutorials/openfoam_tutorials.html
  - excerpt: `FOAM FATAL ERROR : flux requested but Phi not specified in the fluxRequired sub-dictionary of fvSchemes.`
- **web_gitlab_numerical_scheme_issue_1** — stock_openfoam, confirmed
  - source: https://develop.openfoam.com/Development/OpenFOAM-plus/-/issues/1236
  - excerpt: `--> FOAM FATAL ERROR: Operator + is undefined for unoriented and oriented types From function Foam::orientedType Foam::operator+(const Foam:`
- **web_github_numerical_scheme_issue_2** — stock_openfoam, plausible_unconfirmed
  - source: https://github.com/openfoamtutorials/OpenFOAM_Tutorials_/issues/2
  - excerpt: `FOAM FATAL IO ERROR: attempt to read beyond EOF. file: .../Axisymmetric2D/case/system/fvSchemes.divSchemes.default at line 29.`
- **web_github_numerical_scheme_issue_1** — openfoam_derived_package, explicit_error_string_only
  - source: https://github.com/wyldckat/solidMechanics/issues/1
  - excerpt: `--> FOAM FATAL IO ERROR: Unknown grad scheme extendedLeastSquares Valid grad schemes are : 9 ( Gauss cellLimited cellMDLimited edgeCellsLeas`

### `time_step_or_courant_issue` — 2/3 (target 2-2)

- **web_github_time_step_or_courant_issue_1** — openfoam_derived_package, confirmed
  - source: https://github.com/blueCFD/Core/issues/150
  - excerpt: `sigFpe ... operator/ [0x10994f5+0x75] compressibleCourantNo [0x401dba+0xaa] (fluid\compressibleCourantNo.C:41)`
- **web_github_time_step_or_courant_issue_2** — openfoam_derived_package, explicit_error_string_only
  - source: https://github.com/NatLabRockies/SOWFA/issues/61
  - excerpt: `Courant Number mean: 0.820622 max: 0.976968 smoothSolver: Solving for Ux... at ??:? Floating point exception.`

### `unit_or_dimension_mismatch` — 2/2 (target 2-2)

- **web_github_unit_or_dimension_mismatch_1** — openfoam_derived_package, confirmed
  - source: https://github.com/vincentcasseau/hyStrath/issues/58
  - excerpt: `--> FOAM FATAL ERROR: [39] Different dimensions for = dimensions : [-1 -3 3 0 0 2 0] = [1 -1 -3 0 0 0 0]`
- **web_github_unit_or_dimension_mismatch_2** — openfoam_derived_package, explicit_error_string_only
  - source: https://github.com/precice/openfoam-adapter/issues/4
  - excerpt: `request for volScalarField::Internal kEpsilon:G from objectRegistry region0 failed... Different dimensions for dimensions`

## Examples kept inactive (and why)

### `boundary_condition_mistake`

- **web_github_boundary_condition_mistake_1** — openfoam_derived_package, confirmed
  - reason: displaced by a stock_openfoam alternative in the same category
- **web_github_boundary_condition_mistake_2** — openfoam_derived_package, plausible_unconfirmed
  - reason: displaced by a stock_openfoam alternative in the same category

### `missing_dictionary_entry`

- **web_github_missing_dictionary_entry_2** — stock_openfoam, explicit_error_string_only
  - reason: only the error string is verified; no maintainer-confirmed root cause
- **web_gitlab_missing_dictionary_entry_2** — stock_openfoam, explicit_error_string_only
  - reason: only the error string is verified; no maintainer-confirmed root cause
- **web_github_missing_dictionary_entry_3** — openfoam_derived_package, confirmed
  - reason: displaced by a stock_openfoam alternative in the same category
- **web_github_missing_dictionary_entry_1** — openfoam_derived_package, explicit_error_string_only
  - reason: displaced by a stock_openfoam alternative in the same category

### `time_step_or_courant_issue`

- **web_github_time_step_or_courant_issue_3** — openfoam_derived_package, explicit_error_string_only
  - reason: only the error string is verified; no maintainer-confirmed root cause

## Coverage caveats

- **`time_step_or_courant_issue` and `unit_or_dimension_mismatch`** — the source data contains no `stock_openfoam` examples for these two categories. Both active picks per category are therefore `openfoam_derived_package`. If activated, retrievals citing these examples should be flagged with their derived-package origin so the LLM does not generalise framework-specific error strings to stock OpenFOAM.
- **`numerical_scheme_issue`** — three of the four picks are `stock_openfoam`. The fourth (`web_github_numerical_scheme_issue_1`) is `openfoam_derived_package` + `explicit_error_string_only` — kept only because the upper bound of 4 was hit and there were no remaining stock candidates. It is the weakest entry in the active set; it is the most natural one to drop if the activated total needs to come down to 14.
- **`no_error_or_insufficient_evidence` (#2)** — `web_github_no_error_or_insufficient_evidence_2` is `explicit_error_string_only`. The category has only two source examples; if a stricter cut is wanted, drop it to one.

## Activation status

- Every record across both JSONL files has `active_in_retrieval=false`.
- The recommended subset additionally carries `recommended_for_activation=true`.
- Activation requires a separate manual step (not performed here).
