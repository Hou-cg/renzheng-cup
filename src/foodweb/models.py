"""Ridge regression with leave-one-year-out validation.

Implemented with NumPy only: the statistics stack (scipy) is unavailable in the
target environment and the models involved are small and closed-form. All
standardisation is fitted inside the training fold, so no information from the
held-out year reaches the model.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import config


# ---------------------------------------------------------------- basic math
def ranks(x: np.ndarray) -> np.ndarray:
    """Average ranks (1-based), the basis of Spearman's rho."""
    x = np.asarray(x, dtype=float)
    order = np.argsort(x, kind="mergesort")
    r = np.empty(len(x), dtype=float)
    r[order] = np.arange(1, len(x) + 1)
    # average ties
    vals, inv, counts = np.unique(x, return_inverse=True, return_counts=True)
    if (counts > 1).any():
        sums = np.zeros(len(vals))
        np.add.at(sums, inv, r)
        r = (sums / counts)[inv]
    return r


def pearson(x: np.ndarray, y: np.ndarray) -> float:
    """Pearson correlation of two aligned vectors."""
    x = np.asarray(x, dtype=float) - np.mean(x)
    y = np.asarray(y, dtype=float) - np.mean(y)
    denom = np.sqrt((x @ x) * (y @ y))
    return float(x @ y / denom) if denom else float("nan")


def spearman(x: np.ndarray, y: np.ndarray) -> float:
    """Spearman's rho: Pearson correlation of average ranks."""
    return pearson(ranks(x), ranks(y))


def kendall_tau(x: np.ndarray, y: np.ndarray) -> float:
    """Kendall's tau-b via the O(n^2) pair loop (n = 59 here)."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    n = len(x)
    conc = disc = 0
    tie_x = tie_y = 0
    for i in range(n - 1):
        dx = np.sign(x[i + 1:] - x[i])
        dy = np.sign(y[i + 1:] - y[i])
        conc += int(np.sum((dx > 0) & (dy > 0)) + np.sum((dx < 0) & (dy < 0)))
        disc += int(np.sum((dx > 0) & (dy < 0)) + np.sum((dx < 0) & (dy > 0)))
        tie_x += int(np.sum(dx == 0))
        tie_y += int(np.sum(dy == 0))
    denom = np.sqrt((conc + disc + tie_x) * (conc + disc + tie_y))
    return float((conc - disc) / denom) if denom else float("nan")


def rmse(y, yhat) -> float:
    """Root mean squared error."""
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    return float(np.sqrt(np.mean((y - yhat) ** 2)))


def mae(y, yhat) -> float:
    """Mean absolute error."""
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    return float(np.mean(np.abs(y - yhat)))


def r2(y, yhat) -> float:
    """Coefficient of determination, computed against the mean of y."""
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    ss_res = np.sum((y - yhat) ** 2)
    ss_tot = np.sum((y - np.mean(y)) ** 2)
    return float(1 - ss_res / ss_tot) if ss_tot else float("nan")


# ---------------------------------------------------------------- ridge model
@dataclass
class RidgeModel:
    alpha: float = 1.0
    coef_: np.ndarray | None = None
    intercept_: float = 0.0
    x_mean_: np.ndarray | None = None
    x_scale_: np.ndarray | None = None

    def fit(self, x: np.ndarray, y: np.ndarray) -> "RidgeModel":
        """Fit the closed-form ridge solution on standardised features."""
        x = np.asarray(x, dtype=float)
        y = np.asarray(y, dtype=float)
        self.x_mean_ = x.mean(axis=0)
        scale = x.std(axis=0, ddof=0)
        self.x_scale_ = np.where(scale > 0, scale, 1.0)
        z = (x - self.x_mean_) / self.x_scale_
        self.intercept_ = float(y.mean())
        yc = y - self.intercept_
        gram = z.T @ z + self.alpha * np.eye(z.shape[1])
        self.coef_ = np.linalg.solve(gram, z.T @ yc)
        return self

    def predict(self, x: np.ndarray) -> np.ndarray:
        """Predict using the standardisation frozen at fit time (no train/test leakage)."""
        z = (np.asarray(x, dtype=float) - self.x_mean_) / self.x_scale_
        return z @ self.coef_ + self.intercept_


# ---------------------------------------------------------------- validation
def loyo_folds(years: np.ndarray) -> list[tuple[np.ndarray, np.ndarray]]:
    """Seven folds: one complete year held out at a time."""
    years = np.asarray(years)
    return [(np.where(years != y)[0], np.where(years == y)[0]) for y in np.unique(years)]


@dataclass
class CVResult:
    predictions: np.ndarray
    fold_history: list[dict] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)


def loyo_ridge(x: np.ndarray, y: np.ndarray, years: np.ndarray, alpha: float = 1.0) -> CVResult:
    """Fit on six years, predict the seventh, repeat for all seven years."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    pred = np.full(len(y), np.nan)
    history = []
    for train_idx, test_idx in loyo_folds(years):
        model = RidgeModel(alpha=alpha).fit(x[train_idx], y[train_idx])
        p = model.predict(x[test_idx])
        pred[test_idx] = p
        history.append({
            "test_year": int(np.unique(years[test_idx])[0]),
            "n_train": int(len(train_idx)),
            "n_test": int(len(test_idx)),
            "rmse": rmse(y[test_idx], p),
            "mae": mae(y[test_idx], p),
        })
    return CVResult(
        predictions=pred,
        fold_history=history,
        metrics={
            "rmse": rmse(y, pred),
            "mae": mae(y, pred),
            "r2": r2(y, pred),
            "spearman": spearman(y, pred),
            "kendall": kendall_tau(y, pred),
            "n": int(len(y)),
        },
    )


def select_alpha(x, y, years, alphas=(0.1, 1.0, 10.0, 100.0)) -> float:
    """Pick the ridge penalty by inner leave-one-year-out RMSE."""
    scores = {}
    for alpha in alphas:
        scores[alpha] = loyo_ridge(x, y, years, alpha=alpha).metrics["rmse"]
    return float(min(scores, key=scores.get))


def permutation_pvalue(x, y, n_perm: int = 2000, seed: int = 0) -> float:
    """Two-sided permutation p-value for Spearman's rho."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    observed = abs(spearman(x, y))
    rng = np.random.default_rng(seed)
    count = 0
    for _ in range(n_perm):
        if abs(spearman(x, rng.permutation(y))) >= observed:
            count += 1
    return float((count + 1) / (n_perm + 1))


def loyo_ridge_auto(x, y, years, alphas=(0.1, 1.0, 10.0, 100.0, 1000.0)) -> CVResult:
    """LOYO ridge where the penalty is chosen by inner LOYO inside each fold."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    pred = np.full(len(y), np.nan)
    history = []
    for train_idx, test_idx in loyo_folds(years):
        best_alpha, best_rmse = None, np.inf
        for alpha in alphas:
            inner = loyo_ridge(x[train_idx], y[train_idx], years[train_idx], alpha=alpha)
            if inner.metrics["rmse"] < best_rmse:
                best_alpha, best_rmse = alpha, inner.metrics["rmse"]
        model = RidgeModel(best_alpha).fit(x[train_idx], y[train_idx])
        p = model.predict(x[test_idx])
        pred[test_idx] = p
        history.append({"test_year": int(np.unique(years[test_idx])[0]),
                        "alpha": float(best_alpha),
                        "rmse": rmse(y[test_idx], p)})
    return CVResult(predictions=pred, fold_history=history,
                    metrics={"rmse": rmse(y, pred), "mae": mae(y, pred),
                             "r2": r2(y, pred), "spearman": spearman(y, pred),
                             "kendall": kendall_tau(y, pred), "n": int(len(y))})
