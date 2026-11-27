"""Problem 3: choose k feeding relationships to survey under a fixed budget.

Protocol (from the problem statement)
------------------------------------
* Background always known: biomass of plankton guilds 1-7, the phase number and
  the network topology (which of the 21 candidate relationships exist).
* A survey item reads *both* strengths of one candidate relationship, i.e. the
  pair ``(a_ij, a_ji)``. Unselected strengths are unknown to the model.
* Selection must be fixed on the training years only; the same set is then used
  for every phase of the held-out year.
* Validation is leave-one-year-out over 1987-1993 with the same rules for the
  proposed strategy, the k=0 baseline and random selection.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import config, models


def candidate_pairs(d1: pd.DataFrame) -> list[tuple[int, int]]:
    """The 21 candidate feeding relationships as 0-based (prey, predator)."""
    pairs = {(int(r.prey) - 1, int(r.predator) - 1) for r in d1.itertuples()}
    return sorted(pairs)


def build_design(d1: pd.DataFrame, biomass: pd.DataFrame) -> tuple[np.ndarray, list[str], list[tuple[int, int]]]:
    """Full design matrix: 2 columns per candidate pair + background block.

    Columns are ordered as [pair 0 neg, pair 0 pos, pair 1 neg, ..., background].
    """
    pairs = candidate_pairs(d1)
    keys = [tuple(x) for x in biomass[["year", "phase"]].to_numpy()]
    b_cols = [c for c in biomass.columns if c.startswith("b_")]
    lookup = {k: i for i, k in enumerate(keys)}
    cols, names = [], []
    index = sorted(set((int(r.year), int(r.phase)) for r in d1.itertuples()))

    inter = np.zeros((len(index), 2 * len(pairs)))
    for r in d1.itertuples():
        row = index.index((int(r.year), int(r.phase)))
        pidx = pairs.index((int(r.prey) - 1, int(r.predator) - 1))
        inter[row, 2 * pidx] = float(r.neg_is)
        inter[row, 2 * pidx + 1] = float(r.pos_is)
    for p, (prey, pred) in enumerate(pairs):
        names.append(f"neg_{prey + 1}_{pred + 1}")
        names.append(f"pos_{prey + 1}_{pred + 1}")

    bio = biomass.set_index(["year", "phase"]).loc[index]
    background = np.column_stack([
        bio[b_cols].to_numpy(dtype=float),
        np.array([k[1] for k in index], dtype=float),          # phase number
        bio[b_cols].sum(axis=1).to_numpy(dtype=float),          # total biomass 1-7
    ])
    names += [f"bio_g{g}" for g in range(1, 8)] + ["phase_no", "biomass_total"]
    x = np.hstack([inter, background])
    return x, names, pairs


@dataclass
class Selection:
    pairs: list[int]
    order: list[int]
    gains: list[float]


def _columns(pairs: list[int], n_pairs: int, n_background: int) -> list[int]:
    """Column indices of the selected pairs' two strengths plus the background block."""
    cols: list[int] = []
    for p in pairs:
        cols += [2 * p, 2 * p + 1]
    cols += list(range(2 * n_pairs, 2 * n_pairs + n_background))
    return cols


def inner_rmse(cols, x, y, years, alpha: float) -> float:
    """Mean leave-one-year-out RMSE for one column subset; this is the selection criterion."""
    return models.loyo_ridge(x[:, cols], y, years, alpha=alpha).metrics["rmse"]


def greedy_select(x, y, years, k: int, n_pairs: int, n_background: int,
                  alpha: float = 1.0) -> Selection:
    """Forward selection of relationship pairs by inner leave-one-year-out RMSE."""
    chosen: list[int] = []
    order: list[int] = []
    gains: list[float] = []
    current = inner_rmse(_columns(chosen, n_pairs, n_background), x, y, years, alpha)
    for _ in range(k):
        best, best_score = None, np.inf
        for p in range(n_pairs):
            if p in chosen:
                continue
            score = inner_rmse(_columns(chosen + [p], n_pairs, n_background), x, y, years, alpha)
            if score < best_score:
                best, best_score = p, score
        chosen.append(best)
        order.append(best)
        gains.append(current - best_score)
        current = best_score
    return Selection(pairs=chosen, order=order, gains=gains)


def exhaustive_select(x, y, years, k: int, n_pairs: int, n_background: int,
                      alpha: float = 1.0) -> Selection:
    """Brute-force best k-subset (only used for k=3, where C(21,3)=1330)."""
    best, best_score = None, np.inf
    for combo in itertools.combinations(range(n_pairs), k):
        score = inner_rmse(_columns(list(combo), n_pairs, n_background), x, y, years, alpha)
        if score < best_score:
            best, best_score = list(combo), score
    return Selection(pairs=best, order=best, gains=[])


def high_phase_threshold(y_train: np.ndarray) -> float:
    """Common threshold: 75th percentile of s(A) over the training years."""
    return float(np.quantile(y_train, config.HIGH_PHASE_QUANTILE))


def _binary_metrics(y_true: np.ndarray, y_pred: np.ndarray, thr: float) -> dict:
    """Confusion counts and precision/recall/F1 for one fold at the fold's own threshold."""
    truth = y_true >= thr
    call = y_pred >= thr
    tp = int(np.sum(truth & call))
    fp = int(np.sum(~truth & call))
    fn = int(np.sum(truth & ~call))
    precision = tp / (tp + fp) if tp + fp else float("nan")
    recall = tp / (tp + fn) if tp + fn else float("nan")
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else float("nan")
    return {"tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall, "f1": f1}


def best_alpha(x, y, years, cols, alphas=(0.1, 1.0, 10.0, 100.0, 1000.0)) -> float:
    """Penalty chosen by inner leave-one-year-out RMSE on the training years."""
    scores = {a: models.loyo_ridge(x[:, cols], y, years, alpha=a).metrics["rmse"] for a in alphas}
    return float(min(scores, key=scores.get))


def evaluate_strategy(x, y, years, k: int, n_pairs: int, n_background: int,
                      method: str = "greedy", alpha: float | None = None,
                      search_alpha: float = 10.0, seed: int = 0) -> dict:
    """Leave-one-year-out evaluation of a selection strategy.

    The relationship set is fixed on the six training years. When ``alpha`` is
    None the ridge penalty is selected by inner leave-one-year-out on those same
    training years, so no held-out information reaches the model.
    """
    pred = np.full(len(y), np.nan)
    folds = []
    rng = np.random.default_rng(seed)
    pooled = {"tp": 0, "fp": 0, "fn": 0}
    for train_idx, test_idx in models.loyo_folds(years):
        ytr, yte = y[train_idx], y[test_idx]
        if k == 0:
            chosen: list[int] = []
            gains: list[float] = []
        elif method == "greedy":
            sel = greedy_select(x[train_idx], ytr, years[train_idx], k, n_pairs, n_background, search_alpha)
            chosen, gains = sel.pairs, sel.gains
        elif method == "exhaustive":
            sel = exhaustive_select(x[train_idx], ytr, years[train_idx], k, n_pairs, n_background, search_alpha)
            chosen, gains = sel.pairs, sel.gains
        elif method == "random":
            chosen = [int(c) for c in rng.choice(n_pairs, size=k, replace=False)]
            gains = []
        else:
            raise ValueError(method)
        cols = _columns(chosen, n_pairs, n_background)
        alpha_fold = best_alpha(x[train_idx], ytr, years[train_idx], cols) if alpha is None else float(alpha)
        model = models.RidgeModel(alpha_fold).fit(x[train_idx][:, cols], ytr)
        p = model.predict(x[test_idx][:, cols])
        pred[test_idx] = p
        thr = high_phase_threshold(ytr)
        fold_binary = _binary_metrics(yte, p, thr)
        for key in pooled:
            pooled[key] += fold_binary[key]
        folds.append({
            "test_year": int(years[test_idx][0]),
            "chosen": chosen,
            "gains": gains,
            "alpha": alpha_fold,
            "rmse": models.rmse(yte, p),
            "spearman": models.spearman(yte, p),
            **fold_binary,
        })
    # Pool the per-fold confusion counts instead of re-thresholding with a
    # quantile computed on all phases: every test phase is classified by the
    # threshold learned from its own training years, so no test value leaks in.
    precision = pooled["tp"] / (pooled["tp"] + pooled["fp"]) if pooled["tp"] + pooled["fp"] else float("nan")
    recall = pooled["tp"] / (pooled["tp"] + pooled["fn"]) if pooled["tp"] + pooled["fn"] else float("nan")
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else float("nan")
    return {
        "k": k,
        "method": method,
        "metrics": {
            "rmse": models.rmse(y, pred),
            "mae": models.mae(y, pred),
            "r2": models.r2(y, pred),
            "spearman": models.spearman(y, pred),
            "kendall": models.kendall_tau(y, pred),
            **pooled,
            "precision": precision,
            "recall": recall,
            "f1": f1,
        },
        "predictions": pred,
        "folds": folds,
    }
