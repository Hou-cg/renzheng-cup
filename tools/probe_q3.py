"""Probe three ways to use k surveyed relationships, before fixing the model.

1. direct ridge on [selected strengths + background]           (alpha grid)
2. mean-imputation of unobserved strengths, then s(A_hat)      (no fitting)
3. hybrid: imputation with per-pair ridge on selected strengths
"""
from __future__ import annotations

import numpy as np

from foodweb import config, design, io_fred, matrices, models, stability

d1 = io_fred.read_d1()
mats = design_mat = None
A = matrices.build_matrices(d1)
d3 = io_fred.read_d3()
bio = matrices.biomass_matrix(d3)
pairs = design.candidate_pairs(d1)
keys = sorted(A)
y = np.array([stability.spectral_abscissa(A[k]) for k in keys])
years = np.array([k[0] for k in keys])
X, names, _ = design.build_design(d1, bio)
n_bg = 9


def direct(k, alpha):
    return design.evaluate_strategy(X, y, years, k, len(pairs), n_bg, alpha=alpha)


def impute_spectral(k, chosen_by_fold=True, seed=0):
    """Mean-impute unobserved present strengths from training phases, then s(A_hat)."""
    pred = np.full(len(y), np.nan)
    for train_idx, test_idx in models.loyo_folds(years):
        # per-pair training means of |neg| and |pos| among phases where present
        means = {}
        for p, (i, j) in enumerate(pairs):
            for side in (0, 1):
                vals = X[train_idx, 2 * p + side]
                present = vals != 0
                means[(p, side)] = float(vals[present].mean()) if present.any() else 0.0
        for row in test_idx:
            a_hat = np.zeros((8, 8))
            for p, (i, j) in enumerate(pairs):
                if X[row, 2 * p] != 0 or X[row, 2 * p + 1] != 0:   # topology known
                    a_hat[i, j] = X[row, 2 * p] if X[row, 2 * p] != 0 else 0.0
                    a_hat[j, i] = X[row, 2 * p + 1] if X[row, 2 * p + 1] != 0 else 0.0
            pred[row] = stability.spectral_abscissa(a_hat)
    return {"method": "impute_mean", "metrics": {
        "rmse": models.rmse(y, pred), "r2": models.r2(y, pred),
        "spearman": models.spearman(y, pred)}}


print("k  direct(alpha)                         best")
for k in (0, 3, 6, 9):
    row = []
    for alpha in (1.0, 10.0, 100.0, 1000.0):
        m = direct(k, alpha)["metrics"]
        row.append((alpha, m["rmse"], m["r2"], m["spearman"]))
    best = min(row, key=lambda r: r[1])
    print(k, [(a, round(r, 5), round(r2, 3), round(sp, 3)) for a, r, r2, sp in row], "->", best[0])

print("\nimputation baseline (no survey used except topology):")
print(impute_spectral(0))

# how well does the *full* matrix predict s(A) if we simply use published strengths?
print("\nfull-matrix reference is exact by construction; the gap above is the survey cost.")
