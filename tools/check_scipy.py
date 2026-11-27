"""Check whether the SciPy submodules we might use actually import."""
import numpy as np

print("scipy.stats ...", end=" ")
try:
    from scipy import stats

    r = stats.spearmanr([1, 2, 3, 4], [2, 1, 4, 3])
    k = stats.kendalltau([1, 2, 3, 4], [2, 1, 4, 3])
    print(f"OK  spearman={r.statistic:.4f} kendall={k.statistic:.4f}")
except Exception as exc:  # noqa: BLE001
    print(f"FAIL {type(exc).__name__}: {str(exc)[:120]}")

print("scipy.linalg ...", end=" ")
try:
    from scipy import linalg

    print("OK  expm=", np.round(linalg.expm(np.array([[0.0, 1.0], [-1.0, 0.0]])), 3).tolist())
except Exception as exc:  # noqa: BLE001
    print(f"FAIL {type(exc).__name__}: {str(exc)[:120]}")

print("scipy.optimize ...", end=" ")
try:
    from scipy import optimize

    print("OK ", optimize.minimize_scalar(lambda t: (t - 2) ** 2).x)
except Exception as exc:  # noqa: BLE001
    print(f"FAIL {type(exc).__name__}: {str(exc)[:120]}")
