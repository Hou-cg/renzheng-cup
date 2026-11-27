"""Stability diagnostics for the local linear model dz/dt = (A - d I) z.

Primary measure
---------------
``s(A) = max Re spec(A)`` is the critical common self-regulation strength:
every eigenvalue of ``A - dI`` has negative real part iff ``d > s(A)``.

Secondary measures implemented here
-----------------------------------
* ``reactivity`` -- Neubert & Caswell (1997): the largest eigenvalue of the
  symmetric part of ``J = A - dI``. It bounds the instantaneous amplification
  of a perturbation before asymptotic decay sets in.
* ``loop weights`` -- signed products around simple directed cycles,
  ``L_k = (-1)^(k+1) * prod(a)``, the classical feedback-loop decomposition of
  the characteristic polynomial (Levins 1974; Giavelli & Rossi 1990).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations

import numpy as np

from . import config


def spectral_abscissa(a: np.ndarray) -> float:
    """``s(A) = max Re lambda`` (units 1/d)."""
    return float(np.max(np.linalg.eigvals(a).real))


def eigenvalues(a: np.ndarray) -> np.ndarray:
    """Complex spectrum of A, exposed for diagnostics."""
    return np.linalg.eigvals(a)


def symmetric_abscissa(a: np.ndarray) -> float:
    """``lambda_max((A + A^T)/2)``: reactivity at zero self-regulation."""
    sym = 0.5 * (a + a.T)
    return float(np.max(np.linalg.eigvalsh(sym)))


def reactivity(a: np.ndarray, d: float) -> float:
    """Reactivity of ``A - dI``; the diagonal shift just translates the spectrum."""
    return symmetric_abscissa(a) - d


def critical_reactivity(a: np.ndarray) -> float:
    """Reactivity evaluated at the critical self-regulation ``d = s(A)``.

    At that point asymptotic stability is marginal, so this quantity isolates
    how strongly a perturbation can be amplified transiently.
    """
    return symmetric_abscissa(a) - spectral_abscissa(a)


@dataclass(frozen=True)
class Loop:
    nodes: tuple[int, ...]
    weight: float

    @property
    def length(self) -> int:
        """Number of nodes on the cycle."""
        return len(self.nodes)

    @property
    def geometric_weight(self) -> float:
        """Length-normalised loop weight ``|prod(a)|**(1/k)`` (units 1/d).

        The published D4 sheet uses this normalisation so that loops of
        different length are comparable; it is reproduced to <1e-8 here.
        """
        return float(abs(self.weight) ** (1.0 / self.length))

    def label(self, short: tuple[str, ...] = config.GUILD_SHORT) -> str:
        """Human-readable cycle label, e.g. Phy-HF-Cil-Phy."""
        return "-".join(short[i] for i in self.nodes) + "-" + short[self.nodes[0]]


def simple_cycles(a: np.ndarray, max_len: int | None = None) -> list[Loop]:
    """Enumerate simple directed cycles up to ``max_len`` nodes.

    Each cycle is reported once, rooted at its smallest node, with the weight
    ``(-1)^(k+1) * prod(a)``. Self-loops are excluded by construction because
    the problem sets all diagonal entries to zero.
    """
    n = a.shape[0]
    max_len = n if max_len is None else min(max_len, n)
    edges = {(i, j) for i in range(n) for j in range(n) if a[i, j] != 0 and i != j}
    out_adj: dict[int, list[int]] = {i: [] for i in range(n)}
    for i, j in edges:
        out_adj[i].append(j)
    loops: list[Loop] = []

    def walk(start: int, node: int, path: list[int], product: float) -> None:
        """Depth-first enumeration of cycles rooted at `start` (smallest node)."""
        for nxt in out_adj[node]:
            if nxt == start and len(path) >= 2:
                k = len(path)
                weight = ((-1) ** (k + 1)) * product * a[node, start]
                loops.append(Loop(tuple(path), weight))
            elif nxt > start and nxt not in path and len(path) < max_len:
                walk(start, nxt, path + [nxt], product * a[node, nxt])

    for start in range(n):
        walk(start, start, [start], 1.0)
    return loops


def loop_summary(a: np.ndarray, max_len: int | None = None) -> dict:
    """Summary statistics of the feedback loops of one phase."""
    loops = simple_cycles(a, max_len=max_len)
    if not loops:
        return {"n_loops": 0, "max_weight": 0.0, "sum_weight": 0.0,
                "max_loop": None, "max_2": 0.0, "max_3": 0.0, "sum_2": 0.0, "sum_3": 0.0}
    by_len = lambda k: [lp for lp in loops if lp.length == k]  # noqa: E731
    best = max(loops, key=lambda lp: lp.weight)
    two, three = by_len(2), by_len(3)
    return {
        "n_loops": len(loops),
        "max_weight": best.weight,
        "sum_weight": float(sum(lp.weight for lp in loops)),
        "max_loop": best,
        "max_2": max((lp.weight for lp in two), default=0.0),
        "max_3": max((lp.weight for lp in three), default=0.0),
        "sum_2": float(sum(lp.weight for lp in two)),
        "sum_3": float(sum(lp.weight for lp in three)),
    }


def max_normalised_loop(a: np.ndarray, lengths: tuple[int, ...] | None = None) -> float:
    """``max |prod(a)|**(1/k)`` over simple cycles of the allowed lengths.

    This reproduces the published ``LWmax`` (lengths >= 3), ``LWmax-3``
    (length exactly 3) and ``LW1-3-4`` (lengths 1, 3 and 4) columns of D4.
    """
    loops = simple_cycles(a)
    if lengths is not None:
        loops = [lp for lp in loops if lp.length in lengths]
    if not loops:
        return 0.0
    return max(lp.geometric_weight for lp in loops)


def dominant_loop(a: np.ndarray, lengths: tuple[int, ...] | None = None) -> Loop | None:
    """Length-normalised strongest loop, used for mechanism narratives."""
    loops = simple_cycles(a)
    if lengths is not None:
        loops = [lp for lp in loops if lp.length in lengths]
    return max(loops, key=lambda lp: lp.geometric_weight) if loops else None


def pair_loop_weights(a: np.ndarray) -> dict[tuple[int, int], float]:
    """Two-cycle weight of every connected pair (positive for predator-prey)."""
    out = {}
    n = a.shape[0]
    for i, j in combinations(range(n), 2):
        if a[i, j] != 0 and a[j, i] != 0:
            out[(i, j)] = float(-a[i, j] * a[j, i])
    return out


def vulnerability(a: np.ndarray) -> float:
    """Structural vulnerability proxy: spectral norm of the off-diagonal part.

    Used as a purely structural comparator in the secondary-measure section.
    """
    return float(np.linalg.norm(a, 2))
