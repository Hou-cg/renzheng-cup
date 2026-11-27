"""Readers and schema validation for the FRED package 1138.0 workbooks.

The four workbooks are distributed by the Leibniz Institute of Freshwater
Ecology and Inland Fisheries (IGB) as FRED package 1138.0
(DOI 10.5281/zenodo-equivalent: 10.18728/igb-fred-1138.0), CC BY 4.0.

Only D1 is used to build the interaction matrices, per the problem statement.
D2 and D4 are used as published cross-checks; D3 supplies guild biomass.
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from . import config

_FLOAT = re.compile(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?")


def _require(path) -> None:
    """Fail with an actionable message when the workbooks have not been fetched.

    ``data/raw/`` is deliberately not tracked (CC BY 4.0, re-downloadable), so a
    fresh clone has no workbooks until ``python data/fetch.py`` runs. Without this
    guard the first thing a new user sees is a pandas traceback pointing at a
    missing xlsx, which reads like a broken repository rather than a missing step.
    """
    if path.exists():
        return
    raise FileNotFoundError(
        f"\n\nThe workbook {path.name!r} is not in {path.parent}.\n"
        "The four FRED workbooks are not tracked in git (CC BY 4.0, re-downloadable).\n"
        "Fetch and verify them first:\n\n"
        "    python data/fetch.py\n\n"
        "Or copy them manually into data/raw/; the pinned SHA-256 values are in\n"
        "data/README.md. Nothing else is required.\n"
    )


def _clean_columns(df: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    """Rename messy published headers using a normalised lookup."""
    norm = {}
    for col in df.columns:
        key = re.sub(r"\s+", " ", str(col)).strip().lower()
        norm[key] = col
    rename = {}
    for key, target in mapping.items():
        if key in norm:
            rename[norm[key]] = target
    return df.rename(columns=rename)


def read_d1(path=None) -> pd.DataFrame:
    """Return the 1239 flux / interaction-strength records of D1.

    Columns: year, phase, prey, predator, flux, neg_is, pos_is.
    A single record has ``flux`` missing (NA) while both strengths are zero;
    it is kept, because the problem requires the phase to stay in every
    analysis that does not involve total carbon flux.
    """
    path = path or config.DATA_RAW / config.RAW_FILES["flux"]
    _require(path)
    df = pd.read_excel(path)
    df = _clean_columns(
        df,
        {
            "year": "year",
            "phase new": "phase",
            "prey/source": "prey",
            "predator/sink": "predator",
            "flux (mgc/m2/d)": "flux",
            "neg. is (1/d)": "neg_is",
            "pos. is (1/d)": "pos_is",
        },
    )
    if not {"year", "phase", "prey", "predator", "neg_is", "pos_is"} <= set(df.columns):
        raise ValueError(f"D1 schema mismatch, columns={list(df.columns)}")
    for col in ("year", "phase", "prey", "predator"):
        df[col] = df[col].astype(int)
    for col in ("flux", "neg_is", "pos_is"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df.sort_values(["year", "phase", "prey", "predator"]).reset_index(drop=True)


def read_d3(path=None) -> pd.DataFrame:
    """Return guild biomass and rates (413 records) from D3."""
    path = path or config.DATA_RAW / config.RAW_FILES["biomass"]
    _require(path)
    df = pd.read_excel(path)
    df = _clean_columns(
        df,
        {
            "year": "year",
            "new_phases": "phase",
            "guild": "guild",
            "biomass (mgc/m2)": "biomass",
            "increase in biomass (mgc/m2/d)": "dB_increase",
            "decrease in biomass (mgc/m2/d)": "dB_decrease",
            "ingestion (mgc/m2/d)": "ingestion",
            "production (mgc/m2/d)": "production",
        },
    )
    if "guild" not in df.columns or "biomass" not in df.columns:
        raise ValueError(f"D3 schema mismatch, columns={list(df.columns)}")
    df["year"] = df["year"].astype(int)
    df["phase"] = df["phase"].astype(int)
    df["guild"] = df["guild"].astype(int)
    df["biomass"] = pd.to_numeric(df["biomass"], errors="coerce")
    return df


def read_d4(path=None) -> pd.DataFrame:
    """Return the published stability indices (D4) used only for cross-checks."""
    path = path or config.DATA_RAW / config.RAW_FILES["published"]
    _require(path)
    df = pd.read_excel(path)
    df = _clean_columns(
        df,
        {
            "year": "year",
            "phase new": "phase",
            "real(lambda)": "s_ref",
            "lwmax": "lwmax_ref",
            "lwmax-3": "lwmax3_ref",
            "lw1-3-4": "lw134_ref",
        },
    )
    # The sheet carries trailing empty rows (and a second padding block).
    df = df[df["year"].notna() & df["phase"].notna()].copy()
    df["year"] = df["year"].astype(int)
    df["phase"] = df["phase"].astype(int)
    for col in ("s_ref", "lwmax_ref", "lwmax3_ref", "lw134_ref"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def read_d2(path=None) -> dict[tuple[int, int], np.ndarray]:
    """Parse the block layout of D2 into ``{(year, phase): 8x8 matrix}``.

    The published D2 blocks are transposes of the column-vector convention
    used in this project, so the returned matrices equal ``A.T``.
    """
    path = path or config.DATA_RAW / config.RAW_FILES["jacobian"]
    _require(path)
    raw = pd.read_excel(path, header=None)
    blocks: dict[tuple[int, int], np.ndarray] = {}
    current: tuple[int, int] | None = None
    rows: list[list[float]] = []

    def flush() -> None:
        """Store the block collected so far, then start a new one."""
        nonlocal rows
        if current is not None and rows:
            mat = np.zeros((config.N_GUILD, config.N_GUILD), dtype=float)
            for r in rows:
                guild = int(r[3]) - 1
                mat[guild, :] = [float(v) if pd.notna(v) else 0.0 for v in r[4:12]]
            blocks[current] = mat
        rows = []

    for _, row in raw.iterrows():
        values = row.tolist()
        if pd.notna(values[0]) and pd.notna(values[1]) and str(values[0]).strip().isdigit():
            flush()
            current = (int(values[0]), int(values[1]))
            rows = [values]
        elif current is not None and pd.notna(values[2]) and pd.notna(values[3]):
            rows.append(values)
    flush()
    return blocks


def check_d1(d1: pd.DataFrame) -> dict:
    """Run the structural contract of the data and return a summary."""
    per_phase = d1.groupby(["year", "phase"]).size()
    if per_phase.nunique() != 1 or per_phase.iloc[0] != config.N_CANDIDATE_RELATIONSHIPS:
        raise ValueError(f"expected 21 records per phase, got {per_phase.unique()}")
    if (d1["neg_is"] > 0).any():
        raise ValueError("negative interaction strengths must be <= 0")
    if (d1["pos_is"] < 0).any():
        raise ValueError("positive interaction strengths must be >= 0")
    na = d1["flux"].isna()
    if na.sum() != 1:
        raise ValueError(f"expected exactly one missing flux, got {int(na.sum())}")
    na_row = d1.loc[na].iloc[0]
    if na_row["neg_is"] != 0 or na_row["pos_is"] != 0:
        raise ValueError("the NA-flux record must still carry zero interaction strengths")
    return {
        "records": int(len(d1)),
        "phases": int(per_phase.size),
        "records_per_phase": int(per_phase.iloc[0]),
        "phases_per_year": per_phase.groupby(level=0).size().to_dict(),
        "missing_flux": {"year": int(na_row["year"]), "phase": int(na_row["phase"]),
                         "prey": int(na_row["prey"]), "predator": int(na_row["predator"])},
    }
