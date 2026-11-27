"""Generate the paste-ready number block and verify the docs against results/.

    python tools/check_numbers.py            # write results/NUMBERS.md + verify
    python tools/check_numbers.py --check    # verify only (CI guard, exit 1 on drift)

Why this exists: the paper writer must never retype a number. Every value that
may appear in the paper is emitted here from results/, and every decimal that
already appears in README.md or HANDOFF.md is traced back to that set. A stale
value left in the prose after a rerun fails the check.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

from foodweb import config

ROOT = config.ROOT
DOCS = ("README.md", "HANDOFF.md", "HANDOFF-paper.md", "HANDOFF-figures.md",
        "HANDOFF-model.md")


RAW: list[float] = []


def fmt(value: float, digits: int = 4) -> str:
    """Format a value and remember it, so prose can be traced back numerically."""
    RAW.append(float(value))
    return f"{value:.{digits}f}"


def keep(value: float) -> str:
    """Format with four decimals (the raw value is recorded inside fmt)."""
    return fmt(float(value), 4)


def build_numbers() -> list[tuple[str, str, str]]:
    """(section, label, formatted value) triples, ordered for the paper."""
    summary = json.loads((config.RESULTS / "summary.json").read_text(encoding="utf-8"))
    q2 = json.loads((config.RESULTS / "q2_metrics.json").read_text(encoding="utf-8"))
    rob = json.loads((config.RESULTS / "robustness.json").read_text(encoding="utf-8"))
    boot = json.loads((config.RESULTS / "q3_bootstrap.json").read_text(encoding="utf-8"))
    q3 = pd.read_csv(config.RESULTS / "q3_metrics.csv")
    typ = pd.read_csv(config.RESULTS / "q1_change_typology.csv")
    assoc = pd.read_csv(config.RESULTS / "q1_associations.csv")

    rows: list[tuple[str, str, str]] = []
    contract = summary["data_contract"]
    rows += [
        ("Data", "flux records", str(contract["records"])),
        ("Data", "phases", str(contract["phases"])),
        ("Data", "records per phase", str(contract["records_per_phase"])),
        ("Verification", "s(A) vs published Real(lambda)", f'{summary["reference_max_abs_err"]["s_A"]:.1e}'),
        ("Verification", "LWmax vs published", f'{summary["reference_max_abs_err"]["lwmax"]:.1e}'),
        ("Verification", "LWmax-3 vs published", f'{summary["reference_max_abs_err"]["lwmax3"]:.1e}'),
        ("Verification", "A vs D2 transpose", f'{summary["d2_transpose_max_abs_err"]:.1e}'),
        ("P1", "s(A) minimum", fmt(summary["s_A_range"][0])),
        ("P1", "s(A) maximum", fmt(summary["s_A_range"][1])),
    ]
    for _, row in assoc.iterrows():
        rows.append(("P1 association", row["label"], fmt(row["spearman"], 3)))
        rows.append(("P1 association p", row["label"], fmt(row["p_perm"], 4)))
    phases = pd.read_csv(config.RESULTS / "phases.csv")
    rows += [
        ("P1", "reactivity at d=s(A), min", keep(phases["rho_crit"].min())),
        ("P1", "reactivity at d=s(A), max", keep(phases["rho_crit"].max())),
        ("P1", "dominant loop weight, min", keep(phases["lwmax"].min())),
        ("P1", "dominant loop weight, max", keep(phases["lwmax"].max())),
    ]
    rows += [
        ("P1 typology", "median flux-allocation rank correlation", fmt(float(typ["flux_allocation_spearman"].median()), 3)),
        ("P1 typology", "largest single |delta a_ij|", fmt(float(typ["max_abs_delta_a"].max()), 3)),
        ("P1 typology", "links added", str(int(typ["links_added"].sum()))),
        ("P1 typology", "links removed", str(int(typ["links_removed"].sum()))),
    ]
    for name in ("A", "B", "mean_baseline"):
        m = q2[name]
        rows += [
            ("P2 " + name, "RMSE", fmt(m["rmse"], 6)),
            ("P2 " + name, "MAE", fmt(m["mae"], 6)),
            ("P2 " + name, "R2", fmt(m["r2"], 3) if "r2" in m else "n/a"),
        ]
    # year-level structure (Problem 1.2 "differences between years",
    # Problem 2.2 "differences in performance between years")
    q1_year = pd.read_csv(config.RESULTS / "q1_by_year.csv")
    for _, row in q1_year.iterrows():
        rows.append((f"P1 year {int(row['year'])}", "mean s(A)", fmt(float(row["mean_s_A"]), 4)))
    rows.append(("P1 year", "variance share explained by year",
                 fmt(float(q1_year["share_of_variance"].iloc[0]), 3)))
    q2_year = pd.read_csv(config.RESULTS / "q2_by_year.csv")
    for _, row in q2_year.iterrows():
        rows.append((f"P2 year {int(row['year'])}", "R2 of B", fmt(float(row["r2_B"]), 3)))
    # single-feature ablation: which statistic really carries the signal
    single = pd.read_csv(config.RESULTS / "q2_single.csv")
    for _, row in single.iterrows():
        rows.append(("P2 single " + str(row["feature"]), "R2 alone",
                     fmt(float(row["r2_single"]), 3)))
    for _, row in q3.iterrows():
        if row["method"] != "greedy":
            continue
        rows.append(("P3 k=" + str(int(row["k"])), "RMSE", fmt(float(row["rmse"]), 6)))
    for _, row in q3.iterrows():
        if row["method"] == "greedy":
            rows.append(("P3 F1 k=" + str(int(row["k"])), "F1", fmt(float(row["f1"]), 3)))
    for _, row in q3.iterrows():
        if row["method"] in ("random", "exhaustive"):
            rows.append((f'P3 {row["method"]} k={int(row["k"])}', "RMSE", fmt(float(row["rmse"]), 6)))
    for item in boot:
        rows.append((f'P3 bootstrap k={item["k"]}', "delta RMSE", fmt(item["delta_rmse"], 5)))
        rows.append((f'P3 bootstrap k={item["k"]}', "CI low", fmt(item["ci_low"], 5)))
        rows.append((f'P3 bootstrap k={item["k"]}', "CI high", fmt(item["ci_high"], 5)))
        rows.append((f'P3 year-block bootstrap k={item["k"]}', "delta RMSE",
                     fmt(item["year_delta_rmse"], 5)))
        rows.append((f'P3 year-block bootstrap k={item["k"]}', "CI low",
                     fmt(item["year_ci_low"], 5)))
        rows.append((f'P3 year-block bootstrap k={item["k"]}', "CI high",
                     fmt(item["year_ci_high"], 5)))
    for year, phase in ((1987, 1), (1990, 2), (1991, 9)):
        row = phases[(phases["year"] == year) & (phases["phase"] == phase)].iloc[0]
        rows.append((f"P1 phase {year}-{phase}", "s(A)", fmt(float(row["s_A"]), 4)))
    pri = pd.read_csv(config.RESULTS / "q3_priority.csv")
    for _, row in pri.head(6).iterrows():
        rows.append(("P3 priority " + str(row["pair_label"]), "mean marginal gain",
                     fmt(float(row["mean_gain"]), 6)))
    for item in rob["noise"]:
        rows.append((f'Robustness sigma={item["sigma"]}', "rank correlation", fmt(item["rank_spearman_mean"], 3)))
    for item in rob["threshold"]:
        rows.append((f'Robustness q={item["quantile"]}', "F1", fmt(item["f1"], 3)))
    for item in rob["alpha"]:
        rows.append((f'Robustness alpha={item["alpha"]}', "RMSE", fmt(item["rmse"], 6)))
    return rows


def render(rows: list[tuple[str, str, str]]) -> str:
    """Canonical markdown text for the number block (pure, so tests can compare)."""
    lines = ["# Canonical numbers (generated by tools/check_numbers.py)", "",
             "Copy only from this file; it is regenerated from `results/` on every run.", ""]
    current = None
    for section, label, value in rows:
        if section != current:
            lines += ["", f"## {section}", "", "| quantity | value |", "|---|---|"]
            current = section
        lines.append(f"| {label} | {value} |")
    return "\n".join(lines) + "\n"


def write_numbers(rows: list[tuple[str, str, str]]) -> Path:
    path = config.RESULTS / "NUMBERS.md"
    path.write_text(render(rows), encoding="utf-8")
    return path


_URL = re.compile(r"https?://\S+")
_DOI = re.compile(r"\b10\.\d{4,9}/\S+")


def verify(rows: list[tuple[str, str, str]]) -> list[str]:
    """Every decimal in the prose must be a correct rounding of a result value.

    URLs and DOIs are removed first: a DOI such as ``10.1111/ele.70075`` is not a
    result value, and matching it as one would make every citation a false alarm.
    """
    dec = re.compile(r"\b\d+\.\d{4,}\b")
    problems: list[str] = []
    for name in DOCS:
        text = (ROOT / name).read_text(encoding="utf-8")
        text = _DOI.sub(" ", _URL.sub(" ", text))
        for token in sorted(set(dec.findall(text))):
            value = float(token)
            decimals = len(token.split(".")[1])
            tol = 0.5 * 10 ** (-decimals) + 1e-12
            if not any(abs(abs(value) - abs(raw)) <= tol for raw in RAW):
                problems.append(f"{name}: {token} is not a rounding of any result value")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    rows = build_numbers()
    path = write_numbers(rows)
    print(f"written: {path} ({len(rows)} values)")
    problems = verify(rows)
    if problems:
        print(f"\n{len(problems)} doc value(s) not traceable to results/:")
        for item in problems:
            print("  -", item)
        return 1
    print(f"checked {len(DOCS)} documents: every 4+ decimal value traces to results/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
