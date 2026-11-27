"""Reproduction of the published reference values (the strongest test we have)."""

from __future__ import annotations

import numpy as np
import pytest

from foodweb import io_fred, matrices, stability


@pytest.fixture(scope="module")
def setup():
    d1 = io_fred.read_d1()
    mats = matrices.build_matrices(d1)
    d4 = io_fred.read_d4().set_index(["year", "phase"])
    return mats, d4


def test_sA_matches_published_real_lambda(setup):
    mats, d4 = setup
    errors = [abs(stability.spectral_abscissa(a) - d4.loc[key, "s_ref"]) for key, a in mats.items()]
    assert max(errors) <= 1e-5, f"max deviation {max(errors):.2e} exceeds 1e-5"


def test_lwmax_matches_published_column(setup):
    mats, d4 = setup
    errors = [abs(stability.max_normalised_loop(a, (3, 4, 5, 6, 7, 8)) - d4.loc[key, "lwmax_ref"])
              for key, a in mats.items()]
    assert max(errors) <= 1e-6, f"max deviation {max(errors):.2e}"


def test_lwmax3_matches_published_column(setup):
    mats, d4 = setup
    errors = [abs(stability.max_normalised_loop(a, (3,)) - d4.loc[key, "lwmax3_ref"])
              for key, a in mats.items()]
    assert max(errors) <= 1e-6, f"max deviation {max(errors):.2e}"


def test_d2_blocks_are_the_transpose(setup):
    """D2 stores A transposed; this guards the column-vector convention."""
    mats, _ = setup
    d2 = io_fred.read_d2()
    assert len(d2) == 59
    errors = [float(np.abs(mats[k] - d2[k].T).max()) for k in mats if k in d2]
    assert max(errors) <= 1e-5, f"max deviation {max(errors):.2e}"
