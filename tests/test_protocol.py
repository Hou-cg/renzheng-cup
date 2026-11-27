"""Validation protocol guards: folds, thresholds and information limits."""

from __future__ import annotations

import numpy as np

from foodweb import config, design, io_fred, matrices, models


def _setup():
    d1 = io_fred.read_d1()
    mats = matrices.build_matrices(d1)
    bio = matrices.biomass_matrix(io_fred.read_d3())
    x, names, pairs = design.build_design(d1, bio)
    keys = sorted(mats)
    years = np.array([k[0] for k in keys])
    return x, names, pairs, years


def test_folds_partition_the_years():
    _, _, _, years = _setup()
    folds = models.loyo_folds(years)
    assert len(folds) == 7
    seen = np.zeros(len(years), dtype=int)
    for train, test in folds:
        assert len(train) + len(test) == len(years)
        assert set(train).isdisjoint(set(test))
        assert len(np.unique(years[test])) == 1
        seen[test] += 1
    assert (seen == 1).all(), "each phase must be tested exactly once"


def test_threshold_uses_training_values_only():
    y = np.array([1.0, 2.0, 3.0, 4.0, 100.0])
    train = np.array([0, 1, 2, 3])
    thr = design.high_phase_threshold(y[train])
    assert thr == np.quantile(y[train], config.HIGH_PHASE_QUANTILE)
    assert thr < 100.0, "a held-out outlier must not leak into the threshold"


def test_design_columns_exclude_unselected_strengths():
    x, names, pairs, _ = _setup()
    selected = [0, 2]
    cols = design._columns(selected, len(pairs), 9)
    strength_cols = {c for c in cols if c < 2 * len(pairs)}
    assert strength_cols == {0, 1, 4, 5}, "only the selected pairs' two strengths may enter the model"
    assert len([c for c in cols if c >= 2 * len(pairs)]) == 9, "background block must always be present"


def test_greedy_returns_distinct_pairs():
    x, names, pairs, years = _setup()
    y = np.array([0.01] * len(x))
    sel = design.greedy_select(x, y, years, 6, len(pairs), 9)
    assert len(set(sel.pairs)) == 6
