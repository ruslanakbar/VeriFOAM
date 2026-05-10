# VeriFoam expanded benchmark — final GGUF evaluation

**Date:** 2026-05-09
**Model:** Gemma-4 E4B-it Q4_K_M (GGUF) on llama.cpp CPU
**Pipeline:** frozen — inference code, prompt rules, cards, public-example dataset & gate, calibration thresholds, benchmark files all unchanged
**Items inferred:** 21 of 21 (4 public_val items run on synthetic single-chunk inputs derived from their evidence_excerpt)

## Metrics by bucket

| bucket | n | schema | top-1 | top-3 | evidence src | cit. valid | cite_inv | cite_pub | abstain | derived (h/m/l/abs) | lat mean (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| ALL combined | 21 | 21/21 | 16/21 | 19/21 | 13/21 | 21/21 | 3/21 | 0/21 | 0/21 | 2/12/7/0 | 30.62 |
| controlled_broken | 13 | 13/13 | 13/13 | 13/13 | 13/13 | 13/13 | 1/13 | 0/13 | 0/13 | 2/8/3/0 | 32.77 |
| no_error_control | 2 | 2/2 | 0/2 | 0/2 | 0/2 | 2/2 | 0/2 | 0/2 | 0/2 | 0/0/2/0 | 39.33 |
| insufficient_evidence_control | 2 | 2/2 | 0/2 | 2/2 | 0/2 | 2/2 | 2/2 | 0/2 | 0/2 | 0/0/2/0 | 29.56 |
| public_log_validation (supplemental) | 4 | 4/4 | 3/4 | 4/4 | 0/4 | 4/4 | 0/4 | 0/4 | 0/4 | 0/4/0/0 | 19.77 |

## Per-case detail (controlled_broken)

| case_id | true | top-1 | top-3? | ev. src ✓ | cited | derived | inv chunk |
|---|---|---|:---:|:---:|---|:---:|:---:|
| exp_001_bc_invalid_type | boundary_condition_mistake | boundary_condition_mistake | ✓ | ✓ | log.synthetic, 0/U | medium | - |
| exp_002_bc_patch_mismatch | boundary_condition_mistake | boundary_condition_mistake | ✓ | ✓ | log.synthetic, 0/U, system/blockMeshDict | medium | - |
| exp_003_bc_invalid_type_zeroGrad | boundary_condition_mistake | boundary_condition_mistake | ✓ | ✓ | log.synthetic | low | - |
| exp_004_missing_p_solver | missing_dictionary_entry | missing_dictionary_entry | ✓ | ✓ | log.synthetic, system/fvSolution | medium | - |
| exp_005_missing_fvSchemes | missing_dictionary_entry | missing_dictionary_entry | ✓ | ✓ | file_inventory, log.synthetic | medium | yes |
| exp_006_missing_SIMPLE_block | missing_dictionary_entry | missing_dictionary_entry | ✓ | ✓ | log.synthetic, system/fvSolution | low | - |
| exp_007_invalid_grad_scheme | numerical_scheme_issue | numerical_scheme_issue | ✓ | ✓ | log.synthetic, system/fvSchemes | medium | - |
| exp_008_invalid_div_scheme | numerical_scheme_issue | numerical_scheme_issue | ✓ | ✓ | log.synthetic, system/fvSchemes | low | - |
| exp_009_invalid_laplacian_scheme | numerical_scheme_issue | numerical_scheme_issue | ✓ | ✓ | system/fvSchemes, log.synthetic | medium | - |
| exp_010_huge_deltaT | time_step_or_courant_issue | time_step_or_courant_issue | ✓ | ✓ | log.synthetic, system/controlDict | medium | - |
| exp_011_huge_deltaT_simple | time_step_or_courant_issue | time_step_or_courant_issue | ✓ | ✓ | log.synthetic, system/controlDict | medium | - |
| exp_012_dimension_mismatch_U | unit_or_dimension_mismatch | unit_or_dimension_mismatch | ✓ | ✓ | 0/U, 0/p, constant/physicalProperties, log.synthetic | high | - |
| exp_017_dimension_mismatch_nu | unit_or_dimension_mismatch | unit_or_dimension_mismatch | ✓ | ✓ | constant/physicalProperties, log.synthetic | high | - |

## Per-case detail (controls)

| case_id | case_type | top-1 | model_conf | derived | abstain? | cited |
|---|---|---|---|---|:---:|---|
| exp_013_control_good | no_error_control | boundary_condition_mistake | high | low | no | 0/U, 0/p, system/blockMeshDict |
| exp_014_control_good_log | no_error_control | boundary_condition_mistake | high | low | no | 0/U, 0/U, 0/p, 0/p |
| exp_015_partial_0 | insufficient_evidence_control | missing_dictionary_entry | high | low | no | file_inventory |
| exp_016_partial_system | insufficient_evidence_control | missing_dictionary_entry | high | low | no | file_inventory |

## Public-log validation (supplemental — NOT full ground truth)

| case_id | true | top-1 | top-3? | model_conf | derived | abstain? |
|---|---|---|:---:|---|---|:---:|
| public_val_001_bc | boundary_condition_mistake | boundary_condition_mistake | ✓ | high | medium | no |
| public_val_002_missing | missing_dictionary_entry | missing_dictionary_entry | ✓ | high | medium | no |
| public_val_003_scheme | numerical_scheme_issue | missing_dictionary_entry | ✓ | high | medium | no |
| public_val_004_time | time_step_or_courant_issue | time_step_or_courant_issue | ✓ | high | medium | no |

## Error analysis

### wrong top1 — 5 case(s)

- {"case_id": "exp_013_control_good", "case_type": "no_error_control", "true": "no_error_or_insufficient_evidence", "top1": "boundary_condition_mistake", "alts": ["numerical_scheme_issue", "missing_dictionary_entry"], "model_confidence": "high", "derived_confidence": "low"}
- {"case_id": "exp_014_control_good_log", "case_type": "no_error_control", "true": "no_error_or_insufficient_evidence", "top1": "boundary_condition_mistake", "alts": ["numerical_scheme_issue", "missing_dictionary_entry"], "model_confidence": "high", "derived_confidence": "low"}
- {"case_id": "exp_015_partial_0", "case_type": "insufficient_evidence_control", "true": "no_error_or_insufficient_evidence", "top1": "missing_dictionary_entry", "alts": ["boundary_condition_mistake", "no_error_or_insufficient_evidence"], "model_confidence": "high", "derived_confidence": "low"}
- {"case_id": "exp_016_partial_system", "case_type": "insufficient_evidence_control", "true": "no_error_or_insufficient_evidence", "top1": "missing_dictionary_entry", "alts": ["boundary_condition_mistake", "no_error_or_insufficient_evidence"], "model_confidence": "high", "derived_confidence": "low"}
- {"case_id": "public_val_003_scheme", "case_type": "public_log_validation", "true": "numerical_scheme_issue", "top1": "missing_dictionary_entry", "alts": ["numerical_scheme_issue", "boundary_condition_mistake"], "model_confidence": "high", "derived_confidence": "medium"}

### evidence source mismatch — 0 case(s)

_(none)_

### invalid citation — 0 case(s)

_(none)_

### no error misclassified as broken — 4 case(s)

- {"case_id": "exp_013_control_good", "case_type": "no_error_control", "top1": "boundary_condition_mistake", "model_confidence": "high", "derived_confidence": "low"}
- {"case_id": "exp_014_control_good_log", "case_type": "no_error_control", "top1": "boundary_condition_mistake", "model_confidence": "high", "derived_confidence": "low"}
- {"case_id": "exp_015_partial_0", "case_type": "insufficient_evidence_control", "top1": "missing_dictionary_entry", "model_confidence": "high", "derived_confidence": "low"}
- {"case_id": "exp_016_partial_system", "case_type": "insufficient_evidence_control", "top1": "missing_dictionary_entry", "model_confidence": "high", "derived_confidence": "low"}

### broken misclassified as no error — 0 case(s)

_(none)_

### overconfident failure — 0 case(s)

_(none)_

## Notes

- `public_log_validation` results are reported separately as supplemental real-log signal. Each item was inferred against a single-chunk synthetic input that wraps its `evidence_excerpt`; it is not a full reproducible case. Top-1 accuracy here measures the model's ability to recognise the fault category in real-world error language only.
- `evidence_source_match` for `controlled_broken` checks whether the cited evidence files include any token from the labels.csv `expected_evidence_source` column (e.g. `0/U`, `system/fvSchemes`, `file_inventory`). For controls (no_error / insufficient), correct abstention is treated as a match.
- No calibration thresholds, gate parameters, prompt rules, cards, or datasets were changed for this run.