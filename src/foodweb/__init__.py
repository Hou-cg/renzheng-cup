"""Lake Constance food-web stability under limited monitoring.

Modelling code for Problem A of the 2026 Certificate Authority Cup. The package
is deliberately dependency-light: NumPy and pandas only, with matplotlib imported
lazily by :mod:`foodweb.figures`. SciPy is not used; every statistic lives in
:mod:`foodweb.models` and is unit-tested.

Typical entry points::

    python -m foodweb.run_all     # results/ + figures/
    python -m pytest              # 17 checks

See ``HANDOFF.md`` for the number registry and the claims the data supports.
"""

__version__ = "0.8.0"

__all__ = ["config", "design", "features", "figures", "io_fred", "matrices",
           "models", "run_all", "stability"]
