"""Project-wide constants and paths for the Lake Constance food-web study.

The project follows the convention of the 2026 Certificate Authority Cup
Problem A: 59 seasonal phases (1987-1993) of an eight-guild food web, with
guild-level biomass, carbon fluxes and published interaction strengths.
"""

from __future__ import annotations

from pathlib import Path

# .../A-foodweb
ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"

GUILDS = (
    "Phytoplankton",
    "Bacteria",
    "Heterotrophic flagellates",
    "Ciliates",
    "Rotifers",
    "Herbivorous crustaceans",
    "Carnivorous crustaceans",
    "Zooplanktivorous fish",
)
GUILD_SHORT = ("Phy", "Bac", "HF", "Cil", "Rot", "Herb", "Carn", "Fish")
N_GUILD = 8
N_CANDIDATE_RELATIONSHIPS = 21

YEARS = (1987, 1988, 1989, 1990, 1991, 1992, 1993)

# The published dataset has no phase-resolved fish biomass; the original study
# used a fixed value. Kept as a documented option (see README).
FISH_BIOMASS_FIXED = 752.0

# Common threshold rule required by the problem statement (Problems 2 and 3).
HIGH_PHASE_QUANTILE = 0.75

RAW_FILES = {
    "flux": "D1_Fluxes_Interaction_strength.xlsx",
    "jacobian": "D2_Jacobian_matrices.xlsx",
    "biomass": "D3_Biomasses_and_rates_of_guilds.xlsx",
    "published": "D4_Stability_indices.xlsx",
}


def ensure_dirs() -> None:
    """Create output directories (idempotent)."""
    for path in (RESULTS, FIGURES):
        path.mkdir(parents=True, exist_ok=True)
