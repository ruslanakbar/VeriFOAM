"""Build a small library of OpenFOAM test cases for the VeriFoam UI.

Each case is a minimal cavity-style icoFoam setup. Some are intentionally
broken in distinct ways the static lint or LLM-based diagnosis should
detect; others are clean. Drop any of the produced .zip files straight
into the upload form on the Diagnose page.

Run:
    python build_test_cases.py

Output zips are written next to this script.
"""
from __future__ import annotations

import shutil
import zipfile
from pathlib import Path
from textwrap import dedent
from typing import Callable

OUT_DIR = Path(__file__).parent
BUILD_DIR = OUT_DIR / "_build"


def _foam_header(cls: str, obj: str, location: str) -> str:
    return dedent(f"""
        /*--------------------------------*- C++ -*----------------------------------*\\
        | =========                 |                                                 |
        | \\\\      /  F ield         | OpenFOAM                                        |
        |  \\\\    /   O peration     |                                                 |
        |   \\\\  /    A nd           |                                                 |
        |    \\\\/     M anipulation  |                                                 |
        \\*---------------------------------------------------------------------------*/
        FoamFile
        {{
            version     2.0;
            format      ascii;
            class       {cls};
            location    "{location}";
            object      {obj};
        }}
        // * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //
        """).lstrip()


CONTROL_DICT_CLEAN = _foam_header("dictionary", "controlDict", "system") + dedent("""
    application     icoFoam;

    startFrom       startTime;
    startTime       0;
    stopAt          endTime;
    endTime         0.5;
    deltaT          0.005;
    writeControl    timeStep;
    writeInterval   20;
    purgeWrite      0;
    writeFormat     ascii;
    writePrecision  6;
    writeCompression off;
    timeFormat      general;
    timePrecision   6;
    runTimeModifiable true;
    """)

FV_SOLUTION_CLEAN = _foam_header("dictionary", "fvSolution", "system") + dedent("""
    solvers
    {
        p
        {
            solver          PCG;
            preconditioner  DIC;
            tolerance       1e-06;
            relTol          0.05;
        }
        U
        {
            solver          smoothSolver;
            smoother        symGaussSeidel;
            tolerance       1e-05;
            relTol          0;
        }
    }

    PISO
    {
        nCorrectors             2;
        nNonOrthogonalCorrectors 0;
    }
    """)

FV_SCHEMES_CLEAN = _foam_header("dictionary", "fvSchemes", "system") + dedent("""
    ddtSchemes
    {
        default         Euler;
    }

    gradSchemes
    {
        default         Gauss linear;
    }

    divSchemes
    {
        default         none;
        div(phi,U)      Gauss linear;
    }

    laplacianSchemes
    {
        default         Gauss linear orthogonal;
    }

    interpolationSchemes
    {
        default         linear;
    }

    snGradSchemes
    {
        default         orthogonal;
    }
    """)

ZERO_U_CLEAN = _foam_header("volVectorField", "U", "0") + dedent("""
    dimensions      [0 1 -1 0 0 0 0];

    internalField   uniform (0 0 0);

    boundaryField
    {
        movingWall
        {
            type            fixedValue;
            value           uniform (1 0 0);
        }
        fixedWalls
        {
            type            noSlip;
        }
        frontAndBack
        {
            type            empty;
        }
    }
    """)

ZERO_P_CLEAN = _foam_header("volScalarField", "p", "0") + dedent("""
    dimensions      [0 2 -2 0 0 0 0];

    internalField   uniform 0;

    boundaryField
    {
        movingWall
        {
            type            zeroGradient;
        }
        fixedWalls
        {
            type            zeroGradient;
        }
        frontAndBack
        {
            type            empty;
        }
    }
    """)

TRANSPORT_PROPS = _foam_header("dictionary", "transportProperties", "constant") + dedent("""
    nu              [0 2 -1 0 0 0 0] 0.01;
    """)


def base_files() -> dict[str, str]:
    return {
        "system/controlDict":           CONTROL_DICT_CLEAN,
        "system/fvSolution":            FV_SOLUTION_CLEAN,
        "system/fvSchemes":             FV_SCHEMES_CLEAN,
        "0/U":                          ZERO_U_CLEAN,
        "0/p":                          ZERO_P_CLEAN,
        "constant/transportProperties": TRANSPORT_PROPS,
    }


def mut_clean(_files: dict[str, str]) -> None:
    pass


def mut_missing_endTime(files: dict[str, str]) -> None:
    files["system/controlDict"] = (
        CONTROL_DICT_CLEAN
        .replace("endTime         0.5;\n", "")
        .replace("stopAt          endTime;\n", "")
    )


def mut_missing_solvers_block(files: dict[str, str]) -> None:
    files["system/fvSolution"] = _foam_header("dictionary", "fvSolution", "system") + dedent("""
        // The solvers { ... } block has been intentionally removed.

        PISO
        {
            nCorrectors             2;
            nNonOrthogonalCorrectors 0;
        }
        """)


def mut_no_boundaryField_U(files: dict[str, str]) -> None:
    files["0/U"] = _foam_header("volVectorField", "U", "0") + dedent("""
        dimensions      [0 1 -1 0 0 0 0];

        internalField   uniform (0 0 0);

        // boundaryField intentionally omitted.
        """)


def mut_patch_mismatch(files: dict[str, str]) -> None:
    files["0/p"] = _foam_header("volScalarField", "p", "0") + dedent("""
        dimensions      [0 2 -2 0 0 0 0];

        internalField   uniform 0;

        boundaryField
        {
            movingWall
            {
                type            zeroGradient;
            }
            frontAndBack
            {
                type            empty;
            }
        }
        """)


def mut_missing_divSchemes(files: dict[str, str]) -> None:
    files["system/fvSchemes"] = _foam_header("dictionary", "fvSchemes", "system") + dedent("""
        ddtSchemes        { default Euler; }
        gradSchemes       { default Gauss linear; }
        // divSchemes intentionally omitted.
        laplacianSchemes  { default Gauss linear orthogonal; }
        interpolationSchemes { default linear; }
        snGradSchemes     { default orthogonal; }
        """)


def mut_log_courant_crash(files: dict[str, str]) -> None:
    files["log.icoFoam"] = dedent("""
        /*---------------------------------------------------------------------------*\\
        | =========                 |                                                 |
        | \\\\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox           |
        |  \\\\    /   O peration     | Version:  v2306                                  |
        |   \\\\  /    A nd           | Web:      www.openfoam.com                       |
        |    \\\\/     M anipulation  |                                                  |
        \\*---------------------------------------------------------------------------*/

        Build  : v2306
        Exec   : icoFoam
        Date   : May 09 2026
        Host   : foam-test

        Create time

        Create mesh for time = 0

        Reading transportProperties

        Reading field p

        Reading field U

        Reading/calculating face flux field phi


        Starting time loop

        Time = 0.005
        Courant Number mean: 0.0312 max: 0.118
        smoothSolver:  Solving for Ux, Initial residual = 1, Final residual = 0.0123, No Iterations 4
        smoothSolver:  Solving for Uy, Initial residual = 0, Final residual = 0, No Iterations 0
        DICPCG:  Solving for p, Initial residual = 1, Final residual = 0.045, No Iterations 18
        time step continuity errors : sum local = 1.4e-09, global = -3.2e-19, cumulative = -3.2e-19
        ExecutionTime = 0.04 s  ClockTime = 0 s

        Time = 0.01
        Courant Number mean: 0.94 max: 6.21
        smoothSolver:  Solving for Ux, Initial residual = 0.93, Final residual = 0.41, No Iterations 1000
        DICPCG:  Solving for p, Initial residual = 0.99, Final residual = 0.78, No Iterations 1000
        time step continuity errors : sum local = 1.2e+04, global = 8.7e+02, cumulative = 8.7e+02
        ExecutionTime = 0.42 s

        Time = 0.015
        Courant Number mean: 41.7 max: 312.8
        smoothSolver:  Solving for Ux, Initial residual = 1, Final residual = 1, No Iterations 1000
        #0  Foam::error::printStack(Foam::Ostream&)
        #1  Foam::sigFpe::sigHandler(int)
        #2  ?
        #3  Foam::divide
        Floating point exception (core dumped)
        """).lstrip()


CASES: list[tuple[str, str, Callable[[dict[str, str]], None]]] = [
    ("case_clean_cavity",
        "Clean icoFoam cavity. Expected: pre-flight clean.",
        mut_clean),
    ("case_bug_missing_endTime",
        "controlDict missing endTime keyword. Expected: lint error.",
        mut_missing_endTime),
    ("case_bug_missing_solvers_block",
        "fvSolution has no solvers{} block. Expected: lint error.",
        mut_missing_solvers_block),
    ("case_bug_no_boundaryField_U",
        "0/U has no boundaryField block. Expected: lint error.",
        mut_no_boundaryField_U),
    ("case_bug_patch_mismatch",
        "0/U declares walls,inlet,outlet but 0/p disagrees. Expected: lint warning.",
        mut_patch_mismatch),
    ("case_bug_missing_divSchemes",
        "fvSchemes missing divSchemes section. Expected: lint warning.",
        mut_missing_divSchemes),
    ("case_log_courant_crash",
        "Clean case + solver log showing Courant blowup. Expected: crash diagnosis.",
        mut_log_courant_crash),
]


def build_one(name: str, mutator: Callable[[dict[str, str]], None]) -> Path:
    files = base_files()
    mutator(files)

    case_root = BUILD_DIR / name
    case_root.mkdir(parents=True)
    for rel, content in files.items():
        target = case_root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)

    zip_path = OUT_DIR / f"{name}.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for fp in sorted(case_root.rglob("*")):
            if fp.is_file():
                zf.write(fp, arcname=fp.relative_to(BUILD_DIR))
    return zip_path


def main() -> None:
    if BUILD_DIR.exists():
        shutil.rmtree(BUILD_DIR)
    BUILD_DIR.mkdir()

    print(f"Writing zips to: {OUT_DIR}")
    for name, hint, mutator in CASES:
        path = build_one(name, mutator)
        size_kb = path.stat().st_size / 1024
        print(f"  {path.name:<42} {size_kb:>5.1f} KB   {hint}")

    shutil.rmtree(BUILD_DIR)


if __name__ == "__main__":
    main()
