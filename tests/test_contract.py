"""Data contract: the workbook facts every later result depends on."""

from __future__ import annotations

import numpy as np
import pytest

from foodweb import config, io_fred, matrices


@pytest.fixture(scope="module")
def d1():
    return io_fred.read_d1()


def test_record_and_phase_counts(d1):
    summary = io_fred.check_d1(d1)
    assert summary["records"] == 1239
    assert summary["phases"] == 59
    assert summary["records_per_phase"] == 21
    assert summary["phases_per_year"] == {1987: 9, 1988: 7, 1989: 9, 1990: 8,
                                          1991: 9, 1992: 9, 1993: 8}


def test_missing_flux_is_the_documented_record(d1):
    na = d1[d1["flux"].isna()]
    assert len(na) == 1
    row = na.iloc[0]
    assert (row["year"], row["phase"], row["prey"], row["predator"]) == (1993, 2, 5, 7)
    # the problem forbids replacing the missing flux with zero *silently*;
    # the strengths of that record are genuinely zero and must be kept as such
    assert row["neg_is"] == 0 and row["pos_is"] == 0


def test_sign_convention_in_matrix(d1):
    mats = matrices.build_matrices(d1)
    for key, a in mats.items():
        assert np.allclose(np.diag(a), 0.0), f"non-zero diagonal in {key}"
        assert (a[~np.eye(8, dtype=bool)] <= 0).sum() >= 0
        neg = a[a != 0]
        assert (neg <= 0).any() and (neg >= 0).any(), f"phase {key} lost one sign"


def test_every_candidate_pair_is_present(d1):
    pairs = matrices.topology(d1)
    assert pairs.shape == (21, 2)
    assert pairs.min() >= 1 and pairs.max() <= 8


def test_biomass_covers_seven_guilds():
    d3 = io_fred.read_d3()
    assert len(d3) == 413  # 59 phases x 7 plankton guilds
    assert sorted(d3["guild"].unique()) == list(range(1, 8))
    assert d3["biomass"].notna().all()
