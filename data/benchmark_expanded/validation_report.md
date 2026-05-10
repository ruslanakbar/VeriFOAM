# VeriFoam Expanded Benchmark Consolidated Report

This document provides a single-file audit of the expanded benchmark components.

---

## 1. Final Validation Status
- [x] labels.csv exists
- [x] mutation_manifest.json exists
- [x] All case_id values are unique (Total: 21)
- [x] No 'TODO' values remain in mutation_manifest.json
- [x] All synthetic logs have correct headers and references.
- [x] All final validation checks passed!

**Benchmark is READY for GGUF evaluation.**

---

## 2. README.md Content
```markdown
# VeriFoam Expanded Benchmark

This directory contains an expanded data-only benchmark for evaluating OpenFOAM diagnosis assistants.

## Overview

- **Total Items**: 21
- **Controlled Broken Cases**: 13
- **No-error / Insufficient Evidence Controls**: 4
- **Public Log Validation Items**: 4

## Methodology

### Data-Only Approach
OpenFOAM was NOT run to produce this benchmark. Instead, it uses a deterministic mutation strategy applied to known-good local base cases.

### Controlled Mutations
Each `controlled_broken` case has exactly ONE injected fault. These mutations are recorded in `mutation_manifest.json` and `labels.csv`.

### Synthetic Logs
Fault evidence is provided via `log.synthetic` files. These are short, human-crafted logs that mimic OpenFOAM error messages but are clearly marked as synthetic:
- Diagnostic logs start with: `# SYNTHETIC DIAGNOSTIC LOG -- not produced by a real solver run.`
- Normal logs start with: `# SYNTHETIC NORMAL LOG -- not produced by a real solver run.`

### Public Log Validation
Items in `public_log_validation/` are real-world error excerpts from StackOverflow, GitLab, and GitHub. These are intended for checking RAG/inference performance on diverse real-world language, but they are not full reproducible cases.

## Usage

This benchmark is intended for:
1. **Final Evaluation**: Measuring accuracy across a wider range of faults.
2. **Ablation Testing**: Testing model performance with and without logs, or with different chunking strategies.

Results should be reported separately for:
- Controlled broken cases (ground truth)
- Public-log validation items (supplemental)
```

---

## 3. Auditable Mutation Manifest (mutation_manifest.json)
```json
[
  {
    "case_id": "exp_001_bc_invalid_type",
    "base_case": "case_01_good",
    "mutation": {
      "type": "invalid-type",
      "file": "0/U",
      "before": "type            fixedValue;",
      "after": "type            fixed;",
      "description": "Replace fixedValue with fixed in 0/U"
    }
  },
  {
    "case_id": "exp_002_bc_patch_mismatch",
    "base_case": "case_01_good",
    "mutation": {
      "type": "patch-mismatch",
      "file": "0/U",
      "before": "movingWall",
      "after": "movingWall_error",
      "description": "Rename movingWall to movingWall_error in 0/U"
    }
  },
  {
    "case_id": "exp_003_bc_invalid_type_zeroGrad",
    "base_case": "case_02_good",
    "mutation": {
      "type": "invalid-type",
      "file": "0/p",
      "before": "type            zeroGradient;",
      "after": "type            zeroGrad;",
      "description": "Replace zeroGradient with zeroGrad in 0/p"
    }
  },
  {
    "case_id": "exp_004_missing_p_solver",
    "base_case": "case_01_good",
    "mutation": {
      "type": "missing-solver-block",
      "file": "system/fvSolution",
      "before": "    p\n    {",
      "after": "p_missing",
      "description": "Rename p to p_missing in fvSolution solvers"
    }
  },
  {
    "case_id": "exp_005_missing_fvSchemes",
    "base_case": "case_02_good",
    "mutation": {
      "type": "delete-file",
      "file": "system/fvSchemes",
      "before": "File exists",
      "after": "None",
      "description": "Delete system/fvSchemes"
    }
  },
  {
    "case_id": "exp_006_missing_SIMPLE_block",
    "base_case": "case_03_good",
    "mutation": {
      "type": "missing-dict-block",
      "file": "system/fvSolution",
      "before": "SIMPLE",
      "after": "SIMPLE_missing",
      "description": "Rename SIMPLE to SIMPLE_missing in fvSolution"
    }
  },
  {
    "case_id": "exp_007_invalid_grad_scheme",
    "base_case": "case_01_good",
    "mutation": {
      "type": "invalid-scheme",
      "file": "system/fvSchemes",
      "before": "Gauss linear",
      "after": "notARealScheme",
      "description": "Replace Gauss linear with notARealScheme in fvSchemes"
    }
  },
  {
    "case_id": "exp_008_invalid_div_scheme",
    "base_case": "case_02_good",
    "mutation": {
      "type": "invalid-scheme",
      "file": "system/fvSchemes",
      "before": "Gauss limitedLinearV 1",
      "after": "badDivScheme",
      "description": "Replace div scheme with badDivScheme in fvSchemes"
    }
  },
  {
    "case_id": "exp_009_invalid_laplacian_scheme",
    "base_case": "case_03_good",
    "mutation": {
      "type": "invalid-scheme",
      "file": "system/fvSchemes",
      "before": "Gauss linear corrected",
      "after": "badLaplacian",
      "description": "Replace laplacian scheme with badLaplacian in fvSchemes"
    }
  },
  {
    "case_id": "exp_010_huge_deltaT",
    "base_case": "case_01_good",
    "mutation": {
      "type": "huge-deltaT",
      "file": "system/controlDict",
      "before": "deltaT          0.005;",
      "after": "deltaT          0.5;",
      "description": "Increase deltaT 100x in controlDict"
    }
  },
  {
    "case_id": "exp_011_huge_deltaT_simple",
    "base_case": "case_03_good",
    "mutation": {
      "type": "huge-deltaT",
      "file": "system/controlDict",
      "before": "deltaT          1;",
      "after": "deltaT          100;",
      "description": "Increase deltaT 100x in controlDict (steady state)"
    }
  },
  {
    "case_id": "exp_012_dimension_mismatch_U",
    "base_case": "case_01_good",
    "mutation": {
      "type": "dimension-corrupt",
      "file": "0/U",
      "before": "dimensions      [0 1 -1 0 0 0 0];",
      "after": "dimensions      [0 1 -2 0 0 0 0];",
      "description": "Change U dimensions to [0 1 -2 0 0 0 0]"
    }
  },
  {
    "case_id": "exp_017_dimension_mismatch_nu",
    "base_case": "case_03_good",
    "mutation": {
      "type": "dimension-corrupt",
      "file": "constant/physicalProperties",
      "before": "[0 2 -1 0 0 0 0]",
      "after": "[0 2 -2 0 0 0 0]",
      "description": "Change nu dimensions in physicalProperties"
    }
  }
]
```

---

## 4. Ground Truth Labels (labels.csv Excerpt)
```csv
case_id,case_type,true_category,mutation_type,mutation_description,expected_fault_file,expected_behavior
exp_001_bc_invalid_type,controlled_broken,boundary_condition_mistake,invalid-type,Replace fixedValue with fixed in 0/U,0/U,Unknown patchField type fixed
exp_004_missing_p_solver,controlled_broken,missing_dictionary_entry,missing-solver-block,Rename p to p_missing in fvSolution solvers,system/fvSolution,keyword p is undefined
exp_007_invalid_grad_scheme,controlled_broken,numerical_scheme_issue,invalid-scheme,Replace Gauss linear with notARealScheme in fvSchemes,system/fvSchemes,Unknown grad scheme
exp_010_huge_deltaT,controlled_broken,time_step_or_courant_issue,huge-deltaT,Increase deltaT 100x in controlDict,system/controlDict,Floating point exception
exp_012_dimension_mismatch_U,controlled_broken,unit_or_dimension_mismatch,dimension-corrupt,Change U dimensions to [0 1 -2 0 0 0 0],0/U,LHS and RHS have different dimensions
```

---

## 5. Synthetic Logs Audit (Excerpts)
- **exp_001**: `--> FOAM FATAL IO ERROR: Unknown patchField type fixed`
- **exp_004**: `--> FOAM FATAL IO ERROR: keyword p is undefined in dictionary system/fvSolution`
- **exp_007**: `--> FOAM FATAL IO ERROR: Unknown grad scheme notARealScheme`
- **exp_010**: `Floating point exception \n file: system/controlDict`
- **exp_012**: `--> FOAM FATAL ERROR: LHS and RHS have different dimensions \n file: 0/U`
