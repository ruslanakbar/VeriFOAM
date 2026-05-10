"""Deterministic static checks on a parsed OpenFOAM case.

This is **not** part of the frozen LLM/calibration pipeline. It runs in
parallel and surfaces issues the LLM cannot reliably catch from a logless
pre-flight upload — primarily missing required keywords in the canonical
system dictionaries and missing boundaryField blocks. Findings are returned
as a list and rendered in the UI as a separate, clearly-labelled section.

Each finding:
    {
      "level": "error" | "warning",
      "category": "missing_dictionary_entry" | "boundary_condition_mistake" | ...,
      "file_path": "system/controlDict",
      "message": "<short, plain-text>",
      "line_hint": int | None,
    }
"""
from __future__ import annotations

import re

# Required top-level keywords for the standard system dictionaries.
_CONTROL_DICT_REQUIRED = (
    "application",
    "startTime",
    "endTime",
    "deltaT",
    "writeControl",
    "writeInterval",
)
_FV_SOLUTION_REQUIRED_BLOCKS = ("solvers",)
_FV_SCHEMES_REQUIRED_BLOCKS = (
    "ddtSchemes",
    "gradSchemes",
    "divSchemes",
    "laplacianSchemes",
    "interpolationSchemes",
    "snGradSchemes",
)


def _join_text_for(file_path: str, chunks: list[dict]) -> str:
    """Concatenate the text of every chunk belonging to ``file_path``."""
    parts = [c["text"] for c in chunks if c["file_path"] == file_path]
    return "\n".join(parts)


def _has_keyword(text: str, kw: str) -> bool:
    """Match a top-level OpenFOAM keyword.

    OpenFOAM dictionaries use ``key   value;`` or ``key { ... }`` forms.
    Comments start with ``//`` or are within ``/* */`` blocks. We strip
    the most common comment forms and look for the keyword as a token at
    the start of a line (allowing leading whitespace).
    """
    # Strip // line comments
    text = re.sub(r"//[^\n]*", "", text)
    # Strip /* ... */ block comments (non-greedy, multi-line)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    pattern = rf"(?m)^\s*{re.escape(kw)}\b"
    return re.search(pattern, text) is not None


def _list_files(chunks: list[dict]) -> set[str]:
    return {c["file_path"] for c in chunks}


def _zero_field_files(files: set[str]) -> list[str]:
    """Files inside the 0/ initial-time directory (excluding subdir mesh data)."""
    return sorted(
        f for f in files
        if re.match(r"^0(\.\d+)?/[^/]+$", f) and not f.endswith("polyMesh")
    )


def _strip_comments(text: str) -> str:
    text = re.sub(r"//[^\n]*", "", text)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return text


def _extract_block(text: str, keyword: str) -> str | None:
    """Return the content between ``keyword { ... }`` matching balanced braces.

    Returns None if the keyword is not present or the braces are unbalanced.
    Comments are stripped before matching so braces inside comments do not
    affect depth counting.
    """
    text = _strip_comments(text)
    m = re.search(rf"\b{re.escape(keyword)}\s*\{{", text)
    if not m:
        return None
    start = m.end()
    depth = 1
    i = start
    while i < len(text) and depth > 0:
        ch = text[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start:i]
        i += 1
    return None


def _patch_names_at_depth_zero(boundary_field_inner: str) -> set[str]:
    """Walk the inner content of a ``boundaryField {...}`` block and collect
    every identifier that starts a sub-block at depth 0 (i.e. patch names).

    Robust to single-line dictionaries like ``boundaryField { walls {...} inlet {...} }``
    that defeat line-anchored regexes.
    """
    text = boundary_field_inner
    n = len(text)
    names: set[str] = set()
    depth = 0
    i = 0
    while i < n:
        ch = text[i]
        if ch == "{":
            depth += 1
            i += 1
            continue
        if ch == "}":
            depth -= 1
            i += 1
            continue
        if depth == 0 and (ch.isalpha() or ch == "_"):
            j = i
            while j < n and (text[j].isalnum() or text[j] == "_"):
                j += 1
            ident = text[i:j]
            k = j
            while k < n and text[k] in " \t\n\r":
                k += 1
            if k < n and text[k] == "{":
                names.add(ident)
            i = j
            continue
        i += 1
    return names


def lint_case(chunks: list[dict]) -> list[dict]:
    """Run all static checks. Returns a flat list of finding dicts.

    Empty list means no issue was found (the case looks well-formed at
    the dictionary level). This does not guarantee the case will run —
    only that it doesn't trip any of the deterministic checks here.
    """
    findings: list[dict] = []
    files = _list_files(chunks)

    # 1. system/controlDict: required keywords ----------------------------
    if "system/controlDict" in files:
        text = _join_text_for("system/controlDict", chunks)
        for kw in _CONTROL_DICT_REQUIRED:
            if not _has_keyword(text, kw):
                findings.append({
                    "level": "error",
                    "category": "missing_dictionary_entry",
                    "file_path": "system/controlDict",
                    "message": f"Required keyword '{kw}' not found in system/controlDict.",
                    "line_hint": None,
                })
    else:
        findings.append({
            "level": "error",
            "category": "missing_dictionary_entry",
            "file_path": "system/controlDict",
            "message": "system/controlDict is missing from the case.",
            "line_hint": None,
        })

    # 2. system/fvSolution: solvers block ---------------------------------
    if "system/fvSolution" in files:
        text = _join_text_for("system/fvSolution", chunks)
        for blk in _FV_SOLUTION_REQUIRED_BLOCKS:
            if not _has_keyword(text, blk):
                findings.append({
                    "level": "error",
                    "category": "missing_dictionary_entry",
                    "file_path": "system/fvSolution",
                    "message": f"Required block '{blk}' not found in system/fvSolution.",
                    "line_hint": None,
                })
    else:
        findings.append({
            "level": "error",
            "category": "missing_dictionary_entry",
            "file_path": "system/fvSolution",
            "message": "system/fvSolution is missing from the case.",
            "line_hint": None,
        })

    # 3. system/fvSchemes: standard scheme sections -----------------------
    if "system/fvSchemes" in files:
        text = _join_text_for("system/fvSchemes", chunks)
        for blk in _FV_SCHEMES_REQUIRED_BLOCKS:
            if not _has_keyword(text, blk):
                findings.append({
                    "level": "warning",
                    "category": "numerical_scheme_issue",
                    "file_path": "system/fvSchemes",
                    "message": f"Scheme section '{blk}' not found in system/fvSchemes.",
                    "line_hint": None,
                })
    else:
        findings.append({
            "level": "error",
            "category": "missing_dictionary_entry",
            "file_path": "system/fvSchemes",
            "message": "system/fvSchemes is missing from the case.",
            "line_hint": None,
        })

    # 4. 0/ fields must each contain a boundaryField block ----------------
    for fp in _zero_field_files(files):
        text = _join_text_for(fp, chunks)
        if not _has_keyword(text, "boundaryField"):
            findings.append({
                "level": "error",
                "category": "boundary_condition_mistake",
                "file_path": fp,
                "message": f"{fp} has no boundaryField block — every initial field needs one.",
                "line_hint": None,
            })

    # 5. Boundary patch consistency across 0/ fields ----------------------
    # Collect the set of patch names defined in each 0/<field>'s boundaryField.
    # If two fields disagree, the case will fail at solver init.
    patches_by_field: dict[str, set[str]] = {}
    for fp in _zero_field_files(files):
        text = _join_text_for(fp, chunks)
        body = _extract_block(text, "boundaryField")
        if body is None:
            continue  # already flagged by check 4
        names = _patch_names_at_depth_zero(body)
        if names:
            patches_by_field[fp] = names
    if len(patches_by_field) >= 2:
        # Take intersection of every field's patch set; anything missing
        # from one but defined in another is suspicious.
        all_unions = set().union(*patches_by_field.values())
        for fp, names in patches_by_field.items():
            missing = all_unions - names
            if missing:
                findings.append({
                    "level": "warning",
                    "category": "boundary_condition_mistake",
                    "file_path": fp,
                    "message": (
                        f"{fp} does not declare these patches that other 0/* fields "
                        f"declare: {sorted(missing)}. The solver will fail at init "
                        f"unless the mesh has fewer patches."
                    ),
                    "line_hint": None,
                })

    return findings


def has_log(chunks: list[dict]) -> bool:
    return any(c["file_path"].startswith("log.") for c in chunks)


def classify_mode(
    chunks: list[dict],
    findings: list[dict],
    final_abstention_recommended: bool,
) -> str:
    """High-level interpretation for UI rendering.

    - ``preflight_clean``: no solver log uploaded, no static-lint errors,
      LLM abstained. The case looks well-formed at the dictionary level.
    - ``preflight_with_findings``: no log, but static lint found issues.
    - ``crash_diagnosis``: log uploaded, model produced a category.
    - ``crash_diagnosis_inconclusive``: log uploaded but LLM abstained.
    """
    log_present = has_log(chunks)
    # Any finding (error or warning) is worth surfacing as primary content
    # in pre-flight mode; pre-flight is supposed to be diagnostic feedback.
    has_lint_findings = bool(findings)

    if log_present and not final_abstention_recommended:
        return "crash_diagnosis"
    if log_present and final_abstention_recommended:
        return "crash_diagnosis_inconclusive"
    if not log_present and has_lint_findings:
        return "preflight_with_findings"
    if not log_present and final_abstention_recommended and not has_lint_findings:
        return "preflight_clean"
    return "diagnosis"
