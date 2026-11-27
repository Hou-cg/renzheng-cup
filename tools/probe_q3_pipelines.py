"""Compare three ways to turn k surveyed relationships into a prediction of s(A).

P1  direct ridge on [2k strengths + background]
P2  mean-imputation of unobserved strengths, then s(A_hat)  (no extra fitting)
P3  per-pair ridge imputation, then s(A_hat)

Selection for every pipeline is greedy on inner leave-one-year-out RMSE, so the
comparison charges the same search cost to each pipeline.
"""
from __future__ import annotations

import numpy as np

from foodweb import design, io_fred, matrices, models, stability

d1 = io_fred.read_d1()
A = matrices.build_matrices(d1)
bio = matrices.biomass_matrix(io_fred.read_d3())
X, names, pairs = design.build_design(d1, bio)
keys = sorted(A)
y = np.array([stability.spectral_abscissa(A[k]) for k in keys])
years = np.array([k[0] for k in keys])
n_pairs, n_bg = len(pairs), 9
BG = list(range(2 * n_pairs, 2 * n_pairs + n_bg))


def means_from(train_idx, pair_idx):
    """Training mean of each side of a pair, among phases where it is present."""
    out = []
    for side in (0, 1):
        vals = X[train_idx, 2 * pair_idx + side]
        present = vals != 0
        out.append(float(vals[present].mean()) if present.any() else 0.0)
    return out


def impute_row(row_x, selected, means):
    a = np.zeros((8, 8))
    for p, (i, j) in enumerate(pairs):
        if p in selected:
            a[i, j] = row_x[2 * p]
            a[j, i] = row_x[2 * p + 1]
        elif row_x[2 * p] != 0 or row_x[2 * p + 1] != 0:   # topology is known
            a[i, j], a[j, i] = means[p]
    return a


def predict_p1(train_idx, test_idx, selected, alpha):
    cols = [2 * p + s for p in selected for s in (0, 1)] + BG
    model = models.RidgeModel(alpha).fit(X[train_idx][:, cols], y[train_idx])
    return model.predict(X[test_idx][:, cols])


def predict_p2(train_idx, test_idx, selected):
    means = {p: means_from(train_idx, p) for p in range(n_pairs)}
    return np.array([stability.spectral_abscissa(impute_row(X[r], set(selected), means))
                     for r in test_idx])


PIPELINES = {"P1": predict_p1, "P2": predict_p2}


def inner_rmse(pipeline, train_idx, selected, alpha=10.0):
    errs = []
    for tr, te in models.loyo_folds(years[train_idx]):
        tr_g, te_g = train_idx[tr], train_idx[te]
        p = (predict_p1(tr_g, te_g, selected, alpha) if pipeline == "P1"
             else predict_p2(tr_g, te_g, selected))
        errs.append(models.rmse(y[te_g], p))
    return float(np.mean(errs))


def greedy(pipeline, train_idx, k, alpha=10.0):
    chosen, current = [], inner_rmse(pipeline, train_idx, [], alpha) if k else 0.0
    for _ in range(k):
        best = min((p for p in range(n_pairs) if p not in chosen),
                   key=lambda p: inner_rmse(pipeline, train_idx, chosen + [p], alpha))
        chosen.append(best)
    return chosen


def evaluate(pipeline, k, alpha=10.0):
    pred = np.full(len(y), np.nan)
    for train_idx, test_idx in models.loyo_folds(years):
        sel = greedy(pipeline, train_idx, k, alpha) if k else []
        p = (predict_p1(train_idx, test_idx, sel, alpha) if pipeline == "P1"
             else predict_p2(train_idx, test_idx, sel))
        pred[test_idx] = p
    return {"rmse": models.rmse(y, pred), "mae": models.mae(y, pred),
            "r2": models.r2(y, pred), "spearman": models.spearman(y, pred)}


print(f"{'pipeline':8s} {'k':>2s} {'rmse':>9s} {'r2':>7s} {'spearman':>9s}")
for pipeline in ("P1", "P2"):
    for k in (0, 3, 6, 9):
        m = evaluate(pipeline, k)
        print(f"{pipeline:8s} {k:2d} {m['rmse']:9.5f} {m['r2']:7.3f} {m['spearman']:9.3f}")

print("\nP1 alpha sensitivity at k=6:")
for alpha in (1.0, 10.0, 100.0, 1000.0):
    m = evaluate("P1", 6, alpha)
    print(f"  alpha={alpha:7.1f} rmse={m['rmse']:.5f} r2={m['r2']:.3f}")
