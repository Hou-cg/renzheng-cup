"""Determinism: the same inputs must give byte-identical result tables."""

from __future__ import annotations

import numpy as np

from foodweb import io_fred, matrices, run_all


def test_phase_table_is_deterministic():
    d1 = io_fred.read_d1()
    d3 = io_fred.read_d3()
    d4 = io_fred.read_d4()
    mats = matrices.build_matrices(d1)
    flux = matrices.build_flux_matrices(d1)
    a = run_all.build_phase_table(d1, mats, flux, d3, d4)
    b = run_all.build_phase_table(d1, mats, flux, d3, d4)
    assert a.equals(b)
    assert np.isfinite(a["s_A"]).all()


def test_ridge_is_deterministic():
    rng = np.random.default_rng(0)
    x = rng.normal(size=(40, 5))
    y = x @ np.array([1.0, -2.0, 0.5, 0.0, 3.0]) + 0.1
    p1 = __import__("foodweb.models", fromlist=["x"]).RidgeModel(10.0).fit(x, y).predict(x)
    p2 = __import__("foodweb.models", fromlist=["x"]).RidgeModel(10.0).fit(x, y).predict(x)
    assert np.array_equal(p1, p2)
