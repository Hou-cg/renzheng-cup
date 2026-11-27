"""Compare two results/ trees numerically, not byte for byte.

Why this exists
---------------
A rerun on a different platform does not reproduce the result tables byte for
byte. ``s(A)`` is a maximum real eigenvalue and the ridge fit is a linear solve;
both go through LAPACK, and different BLAS/LAPACK builds round the last few bits
differently. The numbers are the same to about 1e-12 relative, the bytes are not.

So the reproducibility claim has to be "the same numbers", and that is what this
script checks:

    python tools/compare_results.py <reference-results-dir> <current-results-dir>

Exit status 0 when every value agrees within tolerance, 1 otherwise, printing the
file, column and largest discrepancy for each mismatch.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RTOL = 1e-9
ATOL = 1e-12


def _close(a: float, b: float) -> bool:
    return bool(np.isclose(a, b, rtol=RTOL, atol=ATOL, equal_nan=True))


def compare_csv(ref: Path, cur: Path, problems: list[str]) -> None:
    a = pd.read_csv(ref)
    b = pd.read_csv(cur)
    if list(a.columns) != list(b.columns):
        problems.append(f"{ref.name}: columns differ")
        return
    if len(a) != len(b):
        problems.append(f"{ref.name}: row count {len(a)} -> {len(b)}")
        return
    for col in a.columns:
        sa, sb = a[col], b[col]
        numeric = pd.api.types.is_numeric_dtype(sa) and pd.api.types.is_numeric_dtype(sb)
        if numeric:
            va = sa.to_numpy(dtype=float)
            vb = sb.to_numpy(dtype=float)
            if not np.allclose(va, vb, rtol=RTOL, atol=ATOL, equal_nan=True):
                worst = float(np.nanmax(np.abs(va - vb)))
                problems.append(f"{ref.name}:{col}: largest |diff| = {worst:.3e}")
        else:
            if not sa.astype(str).equals(sb.astype(str)):
                problems.append(f"{ref.name}:{col}: text differs")


def compare_json(ref: Path, cur: Path, problems: list[str]) -> None:
    a = json.loads(ref.read_text(encoding="utf-8"))
    b = json.loads(cur.read_text(encoding="utf-8"))

    def walk(x, y, path: str) -> None:
        if isinstance(x, dict) and isinstance(y, dict):
            if set(x) != set(y):
                problems.append(f"{ref.name}:{path}: key set differs")
                return
            for k in x:
                walk(x[k], y[k], f"{path}.{k}")
        elif isinstance(x, list) and isinstance(y, list):
            if len(x) != len(y):
                problems.append(f"{ref.name}:{path}: length {len(x)} -> {len(y)}")
                return
            for i, (u, v) in enumerate(zip(x, y)):
                walk(u, v, f"{path}[{i}]")
        elif isinstance(x, bool) or isinstance(y, bool):
            if x != y:
                problems.append(f"{ref.name}:{path}: {x} -> {y}")
        elif isinstance(x, (int, float)) and isinstance(y, (int, float)):
            if not _close(float(x), float(y)):
                problems.append(f"{ref.name}:{path}: {x} -> {y}")
        elif x != y:
            problems.append(f"{ref.name}:{path}: {x!r} -> {y!r}")

    walk(a, b, "")


def compare_text(ref: Path, cur: Path, problems: list[str]) -> None:
    a = ref.read_text(encoding="utf-8").splitlines()
    b = cur.read_text(encoding="utf-8").splitlines()
    if a == b:
        return
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            problems.append(f"{ref.name}:{i + 1}: {x[:70]!r} -> {y[:70]!r}")
            return
    problems.append(f"{ref.name}: line count {len(a)} -> {len(b)}")


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    ref_dir, cur_dir = Path(argv[1]), Path(argv[2])
    if not ref_dir.is_dir() or not cur_dir.is_dir():
        print(f"not a directory: {ref_dir} / {cur_dir}")
        return 2

    ref_files = {p.name: p for p in ref_dir.iterdir() if p.is_file()}
    cur_files = {p.name: p for p in cur_dir.iterdir() if p.is_file()}

    problems: list[str] = []
    missing = sorted(set(ref_files) - set(cur_files))
    extra = sorted(set(cur_files) - set(ref_files))
    for name in missing:
        problems.append(f"{name}: missing from the rerun")
    for name in extra:
        problems.append(f"{name}: new file in the rerun")

    checked = 0
    for name in sorted(set(ref_files) & set(cur_files)):
        ref, cur = ref_files[name], cur_files[name]
        checked += 1
        if name.endswith(".csv"):
            compare_csv(ref, cur, problems)
        elif name.endswith(".json"):
            compare_json(ref, cur, problems)
        elif name.endswith(".md"):
            compare_text(ref, cur, problems)

    print(f"compared {checked} result files "
          f"(rtol={RTOL:g}, atol={ATOL:g})")
    if problems:
        print(f"\n{len(problems)} discrepanc{'y' if len(problems) == 1 else 'ies'}:")
        for p in problems[:40]:
            print("  -", p)
        if len(problems) > 40:
            print(f"  ... and {len(problems) - 40} more")
        return 1
    print("all result values agree within tolerance")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
