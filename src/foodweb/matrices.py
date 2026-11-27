"""Construction of the interaction matrices A and the carbon-flux matrices.

Convention (from the problem statement): ``a[i, j]`` is the direct effect of a
change in the biomass of guild ``j`` on the biomass growth rate of guild ``i``.
For a predator ``j`` feeding on prey ``i``:

    a[i, j] = neg. IS  (<= 0)   prey suppressed by predator
    a[j, i] = pos. IS  (>= 0)   predator supported by prey

Diagonal entries are zero; unlisted off-diagonal entries are zero. The single
record with a missing flux is *not* replaced by zero: its strengths are used as
given and the phase is only excluded from total-flux comparisons.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config


def phase_keys(d1: pd.DataFrame) -> list[tuple[int, int]]:
    """Phase keys ``(year, phase)`` in first-appearance order."""
    return [tuple(x) for x in d1[["year", "phase"]].drop_duplicates().to_numpy()]


def build_matrices(d1: pd.DataFrame) -> dict[tuple[int, int], np.ndarray]:
    """Build the 8x8 interaction matrix of every phase from D1."""
    out: dict[tuple[int, int], np.ndarray] = {}
    for (year, phase), block in d1.groupby(["year", "phase"]):
        mat = np.zeros((config.N_GUILD, config.N_GUILD), dtype=float)
        for _, r in block.iterrows():
            prey, pred = int(r["prey"]) - 1, int(r["predator"]) - 1
            if r["neg_is"] != 0:
                mat[prey, pred] = float(r["neg_is"])
            if r["pos_is"] != 0:
                mat[pred, prey] = float(r["pos_is"])
        out[(int(year), int(phase))] = mat
    return out


def build_flux_matrices(d1: pd.DataFrame) -> dict[tuple[int, int], np.ndarray]:
    """Build 8x8 carbon-flux matrices; missing flux stays NaN.

    Only the prey -> predator direction carries a flux in D1, so the reverse
    direction and every unlisted pair stay NaN. That NaN pattern is what the
    change-typology step uses to restrict the flux-allocation comparison to
    cells that actually hold a flux, so it must not be replaced by zeros.
    Whether a *phase* has a missing flux record is answered from D1 directly
    (see ``phases_with_missing_flux``), not from this matrix.
    """
    out: dict[tuple[int, int], np.ndarray] = {}
    for (year, phase), block in d1.groupby(["year", "phase"]):
        mat = np.full((config.N_GUILD, config.N_GUILD), np.nan, dtype=float)
        for _, r in block.iterrows():
            prey, pred = int(r["prey"]) - 1, int(r["predator"]) - 1
            mat[prey, pred] = float(r["flux"]) if pd.notna(r["flux"]) else np.nan
        out[(int(year), int(phase))] = mat
    return out


def phases_with_missing_flux(d1: pd.DataFrame) -> set[tuple[int, int]]:
    """Phase keys holding at least one D1 record whose carbon flux is NA."""
    missing = d1[d1["flux"].isna()]
    return {(int(y), int(p)) for y, p in missing[["year", "phase"]].itertuples(index=False)}


def topology(d1: pd.DataFrame) -> np.ndarray:
    """Boolean 21x2 table of the candidate feeding relationships (prey, predator)."""
    pairs = d1[["prey", "predator"]].drop_duplicates().to_numpy()
    return pairs[np.lexsort((pairs[:, 1], pairs[:, 0]))]


def matrices_to_frame(mats: dict[tuple[int, int], np.ndarray]) -> pd.DataFrame:
    """Long table of every non-zero directed interaction, for auditing."""
    rows = []
    for (year, phase), mat in sorted(mats.items()):
        for i in range(config.N_GUILD):
            for j in range(config.N_GUILD):
                if mat[i, j] != 0:
                    rows.append({"year": year, "phase": phase,
                                 "from_guild": j + 1, "to_guild": i + 1,
                                 "a_ij": mat[i, j]})
    return pd.DataFrame(rows)


def biomass_matrix(d3: pd.DataFrame, include_fish: bool = False) -> pd.DataFrame:
    """Phase x guild biomass table (fish optional, fixed published value)."""
    wide = d3.pivot_table(index=["year", "phase"], columns="guild", values="biomass")
    wide = wide.reindex(columns=range(1, config.N_GUILD + 1))
    if not include_fish:
        wide = wide.drop(columns=[c for c in wide.columns if wide[c].isna().all()])
    if include_fish:
        wide[config.N_GUILD] = config.FISH_BIOMASS_FIXED
    wide.columns = [f"b_{g}" for g in wide.columns]
    return wide.reset_index()
