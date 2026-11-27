"""Low-dimensional feature sets for Problem 2 (feature compression).

Both designs keep at most six numeric features and must be computable from the
complete network. They may not contain ``s(A)``, eigenvalues of ``A``, or any
spectral quantity equivalent to ``s(A)`` (e.g. the determinant or the trace of
a shifted matrix), per the problem's restriction on features.

Approach A  uses only edge counts and the statistical distribution of
            interaction strengths (mean, dispersion, extremes, totals).
Approach B  adds structural information: predator-prey pairing, trophic span
            and length-normalised feedback loops.
"""

from __future__ import annotations

import numpy as np

from . import stability


def _strengths(a: np.ndarray) -> np.ndarray:
    """Off-diagonal entries of A, i.e. all candidate effects."""
    off = ~np.eye(a.shape[0], dtype=bool)
    return a[off]


APPROACH_A = (
    "n_edges",
    "mean_abs",
    "sd_abs",
    "max_abs",
    "sum_neg_abs",
    "sum_pos",
)

APPROACH_B = (
    "n_pairs",
    "mean_pair_strength",
    "max_pair_strength",
    "mean_span",
    "lwmax3",
    "lwmax_ge3",
)


def features_approach_a(a: np.ndarray) -> dict[str, float]:
    """Edge counts plus the distribution of interaction strengths."""
    vals = _strengths(a)
    nz = vals[vals != 0]
    absnz = np.abs(nz)
    return {
        "n_edges": float(nz.size),
        "mean_abs": float(absnz.mean()) if nz.size else 0.0,
        "sd_abs": float(absnz.std(ddof=0)) if nz.size else 0.0,
        "max_abs": float(absnz.max()) if nz.size else 0.0,
        "sum_neg_abs": float(np.abs(nz[nz < 0]).sum()),
        "sum_pos": float(nz[nz > 0].sum()),
    }


def features_approach_b(a: np.ndarray) -> dict[str, float]:
    """Structural features: pairing, trophic span and feedback loops.

    The trophic-span term is the *mean* span ``|i - j|`` over the linked pairs,
    not the maximum. The maximum is 6 in every one of the 59 phases (the 1->7 /
    2->8 pair is always present), so as a feature it has zero variance and
    contributes exactly nothing; the mean span does vary (2.45-2.56) and is the
    version reported here. Note that all purely topological features have very
    little spread, because at most three of the 21 candidate relationships are
    ever absent in a phase -- the seasonal signal lives in the strengths.
    """
    n = a.shape[0]
    pairs = []
    for i in range(n):
        for j in range(i + 1, n):
            if a[i, j] != 0 and a[j, i] != 0:
                pairs.append((i, j, float(np.sqrt(abs(a[i, j] * a[j, i])))))
    strengths = np.array([p[2] for p in pairs]) if pairs else np.array([0.0])
    spans = np.array([abs(p[0] - p[1]) for p in pairs], dtype=float) if pairs else np.array([0.0])
    return {
        "n_pairs": float(len(pairs)),
        "mean_pair_strength": float(strengths.mean()),
        "max_pair_strength": float(strengths.max()),
        "mean_span": float(spans.mean()),
        "lwmax3": stability.max_normalised_loop(a, (3,)),
        "lwmax_ge3": stability.max_normalised_loop(a, (3, 4, 5, 6, 7, 8)),
    }


APPROACHES = {
    "A": (APPROACH_A, features_approach_a),
    "B": (APPROACH_B, features_approach_b),
}


def feature_frame(matrices: dict[tuple[int, int], np.ndarray], approach: str):
    """Return (index, feature matrix, feature names) for one approach."""
    import pandas as pd

    names, fn = APPROACHES[approach]
    rows, index = [], []
    for key in sorted(matrices):
        feats = fn(matrices[key])
        rows.append([feats[n] for n in names])
        index.append(key)
    frame = pd.DataFrame(rows, index=pd.MultiIndex.from_tuples(index, names=["year", "phase"]),
                         columns=list(names))
    return frame
