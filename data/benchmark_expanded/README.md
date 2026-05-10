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

## Directory Structure

- `cases/`: Contains the 16 local cases (12 broken + 4 controls).
- `public_log_validation/`: Contains metadata for 4 public log excerpts.
- `labels.csv`: Ground truth labels and metadata for all 20 items.
- `mutation_manifest.json`: Detailed record of mutations for controlled cases.
- `parsed_chunks.jsonl`: Case files (0/, constant/, system/) parsed into chunks.
- `parsed_chunks_with_logs.jsonl`: Case files plus synthetic logs parsed into chunks.
- `validation_report.md`: Result of the automated validation suite.
