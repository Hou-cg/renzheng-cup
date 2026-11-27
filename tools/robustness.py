"""Stage-6 robustness checks: noise on the matrix, threshold rule, penalty.

    python tools/robustness.py

Writes results/robustness.json. Three questions:

1. If the published strengths carry multiplicative error, does the phase ranking
   survive?
2. Does the high-s(A) classification depend on where the 75th-percentile cut is
   placed?
3. Does the ridge penalty drive the survey-design conclusion?
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from foodweb import config, design, io_fred, matrices, models, run_all, stability

OUT = config.RESULTS / "robustness.json"
rng = np.random.default_rng(20260127)


def phase_table() -> tuple[pd.DataFrame, dict]:
    d1 = io_fred.read_d1()
    mats = matrices.build_matrices(d1)
    flux = matrices.build_flux_matrices(d1)
    d4 = io_fred.read_d4()
    return run_all.build_phase_table(d1, mats, flux, io_fred.read_d3(), d4), mats


def noise_check(mats: dict, table: pd.DataFrame) -> list[dict]:
    base = table["s_A"].to_numpy()
    out = []
    for sigma in (0.05, 0.10, 0.25):
        rhos, tops = [], []
        for _ in range(20):
            perturbed = {}
            for key, a in mats.items():
                factor = np.where(a != 0, np.exp(rng.normal(0, sigma, a.shape)), 1.0)
                perturbed[key] = a * factor
            s = np.array([stability.spectral_abscissa(perturbed[k]) for k in sorted(mats)])
            rhos.append(models.spearman(base, s))
            top_base = set(np.argsort(base)[-5:])
            top_noisy = set(np.argsort(s)[-5:])
            tops.append(len(top_base & top_noisy) / 5)
        out.append({"sigma": sigma, "rank_spearman_mean": float(np.mean(rhos)),
                    "rank_spearman_min": float(np.min(rhos)),
                    "top5_overlap_mean": float(np.mean(tops))})
    return out


def threshold_check(d1, mats, bio, table: pd.DataFrame) -> list[dict]:
    y = table["s_A"].to_numpy()
    years = table["year"].to_numpy()
    x, _, pairs = design.build_design(d1, bio)
    out = []
    original = config.HIGH_PHASE_QUANTILE
    try:
        for q in (0.60, 0.70, 0.75, 0.80):
            config.HIGH_PHASE_QUANTILE = q
            r = design.evaluate_strategy(x, y, years, 9, len(pairs), 9)
            m = r["metrics"]
            out.append({"quantile": q, "f1": m["f1"], "precision": m["precision"],
                        "recall": m["recall"], "rmse": m["rmse"]})
    finally:
        config.HIGH_PHASE_QUANTILE = original
    return out


def alpha_check(d1, bio, table: pd.DataFrame) -> list[dict]:
    y = table["s_A"].to_numpy()
    years = table["year"].to_numpy()
    x, _, pairs = design.build_design(d1, bio)
    out = []
    for alpha in (1.0, 10.0, 100.0):
        r = design.evaluate_strategy(x, y, years, 9, len(pairs), 9, alpha=alpha)
        out.append({"alpha": alpha, "rmse": r["metrics"]["rmse"],
                    "r2": r["metrics"]["r2"], "spearman": r["metrics"]["spearman"]})
    return out


def main() -> int:
    table, mats = phase_table()
    d1 = io_fred.read_d1()
    bio = matrices.biomass_matrix(io_fred.read_d3())
    result = {
        "noise": noise_check(mats, table),
        "threshold": threshold_check(d1, mats, bio, table),
        "alpha": alpha_check(d1, bio, table),
    }
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    print(f"\nwritten: {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
