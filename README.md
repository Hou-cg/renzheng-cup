# Lake Constance food web — stability under limited monitoring

Reproducible modelling code for **2026 Certificate Authority Cup, Problem A**
(Assessing Ecosystem Stability with Limited Monitoring). Given 59 seasonal
food webs of eight trophic guilds (1987–1993), the code

1. rebuilds every interaction matrix `A` and its critical common self-regulation
   `s(A) = max Re λ(A)`;
2. tests whether aggregate quantities (biomass, carbon flux, extreme strengths)
   determine `s(A)`;
3. compares `s(A)` with reactivity, a second stability measure;
4. compresses the full 8×8 network into **six features** and validates the
   compression with leave-one-year-out cross-validation;
5. selects which relationships to survey across the whole budget axis `k = 0..9`
   plus `k = 21` (survey everything), against `k = 0` and random baselines, and
   turns the selection into a monitoring priority list.

Every number in `results/` is produced by a single command, and the two most
important quantities are checked against the published values shipped with the
dataset.

## Quickstart

```bash
git clone <repository-url> && cd A-foodweb
pip install -r requirements.txt      # numpy, pandas, matplotlib, pytest
pip install -r requirements.lock.txt # optional: the exact stack we verified on
python data/fetch.py                 # download + SHA-256 verify the four workbooks
pip install -e . --no-deps           # optional; otherwise set PYTHONPATH=src
python -m foodweb.run_all            # ~30 s: results/ and figures/
python -m pytest                     # 17 checks, ~6 s
```

`fetch.py` verifies each file against a pinned SHA-256. If the local CA store
cannot validate FRED's certificate chain it retries once without chain
verification and prints a warning — the hash check, not the chain, is what
guarantees the bytes. A clean run reproduces every **value** in `results/` to
within 1e-9 relative (checked by `tools/compare_results.py`). It is not
byte-identical: `s(A)` is a maximum real eigenvalue and the ridge fit is a linear
solve, so a different LAPACK build rounds the last bits differently. Figures are
byte-stable within one matplotlib build, not across versions.

`python -m pytest` needs no environment set-up (`pytest.ini` supplies
`pythonpath = src`). `python -m foodweb.run_all` still needs `PYTHONPATH=src`
unless the package is installed. On Windows PowerShell:

```powershell
$env:PYTHONPATH = "src"
python -m foodweb.run_all
```

## What is verified

| Check | Result | Where |
|---|---|---|
| `s(A)` vs published `Real(lambda)` | max absolute deviation **2.8×10⁻⁶** over 59 phases | `tests/test_reference.py` |
| `LWmax` vs published column | **2.8×10⁻⁹** | `tests/test_reference.py` |
| `LWmax-3` vs published column | **5.0×10⁻⁸** | `tests/test_reference.py` |
| `A` vs published `D2` transposed | **4.7×10⁻⁶** | `tests/test_reference.py` |
| Data contract (1,239 records, 59 phases, one NA flux) | pass | `tests/test_contract.py` |
| Fold integrity and information limits | pass | `tests/test_protocol.py` |
| Determinism of the result tables | pass | `tests/test_repro.py` |

## Headline results (all from `results/`)

**Phase stability.** `s(A)` spans 0.0038–0.0430 d⁻¹ across the 59 phases; the
least stable phase is 1990 phase 2.

**Aggregates do not determine stability** (Spearman ρ, permutation p):

| Aggregate | ρ with s(A) | p |
|---|---|---|
| total biomass (7 guilds) | −0.387 | 0.0015 |
| total biomass including fish | −0.387 | 0.0015 |
| total carbon flux (58 phases) | +0.084 | 0.53 |
| largest \|a_ij\| | +0.490 | 0.0005 |
| number of edges | −0.033 | 0.80 |

More biomass goes with *less* stable webs; carbon flux carries almost no
signal. That is the quantitative basis for the "what totals hide" argument.
The total-flux comparison uses 58 of the 59 phases: 1993-2 has one missing D1
flux record and the problem statement requires excluding it.

**Between years.** Year explains only **10 %** of the variance in s(A) — the
seasonal cycle inside each year dominates. Year means run from 0.0100 (1988) to
0.0195 (1990).

**Feature compression** (leave-one-year-out):

| Design | RMSE | R² | Spearman |
|---|---|---|---|
| mean predictor | 0.00885 | −0.03 | −0.22 |
| Approach A (counts + strength distribution) | 0.00791 | 0.175 | 0.462 |
| Approach B (pairing + trophic span + loops) | **0.00486** | **0.689** | **0.734** |

One feature carries most of B: the dominant length-3 loop weight scores
R² = 0.680 **on its own**, while all four other non-loop features together reach
only 0.531. `results/q2_single.csv` has the full ablation, and
`results/q2_failure.csv` lists the phases the compression gets most wrong.

**Survey design**: error is 0.00687 at `k = 0`, and the selected set does *worse*
at `k = 1..4` (up to 0.00742). It first beats both the no-reading baseline and
random selection at **k = 5** (0.00633), then improves to 0.00616 at `k = 6`,
0.00625 at `k = 8` and **0.00598 at `k = 9`**. Surveying all 21 relationships
gives 0.00596 — indistinguishable from `k = 9`, so nine well-chosen readings
recover essentially all of the information in the full matrix. Random sets of the
same size are consistently worse (0.00658 at `k = 6`, 0.00667 at `k = 9`). The
paired bootstrap puts the `k = 9` gain at −0.00087 d⁻¹ with a 95 % interval of
[−0.00261, +0.00082] once the **seven years** are resampled instead of the 59
phases — the interval still includes zero, so the honest phrasing is "consistent
improvement, not significant". Resampling phases independently (the naive scheme)
gives an interval 17–31 % narrower (31 % at `k = 9`); both are in
`q3_bootstrap.json`.

## Layout

```
src/foodweb/
  __init__.py    package marker + version
  config.py      constants, guild table, paths
  io_fred.py     workbook readers + schema validation
  matrices.py    A and flux matrices, topology, biomass panel
  stability.py   s(A), reactivity, loop enumeration and weights
  features.py    the two six-feature designs
  models.py      ridge, LOYO folds, Spearman/Kendall, permutation test
  design.py      k-relationship selection and LOYO evaluation
  figures.py     thirteen publication figures (matplotlib, lazy import)
  run_all.py     one-command pipeline -> results/ + figures/
tests/           contract, reference, protocol, determinism, doc drift
tools/           environment bootstrap, diagnostics, number checker, robustness
data/            provenance, checksums, fetch script
results/         every reported number (CSV/JSON) + NUMBERS.md (paste source)
figures/         thirteen 300 dpi PNGs + PDFs + manifest.json
pyproject.toml   packaging metadata (pip install -e .); setup.py is a shim for old pip
pytest.ini       test paths + pythonpath = src
requirements.lock.txt   the exact stack the shipped numbers were verified on
```

## Environment notes

* The modelling code needs **only NumPy and pandas**; `matplotlib` is imported
  lazily by `figures.py` so all numeric outputs exist without a plotting stack.
* SciPy is **not** used: every statistic (ridge, LOYO, Spearman, Kendall,
  permutation, bootstrap) is implemented in `models.py` and unit-tested.
* `tools/bootstrap_deps.py` installs wheels into a local directory without pip.
  It exists because the authoring sandbox blocks pip's temporary directories; a
  normal machine only needs `pip install -r requirements.txt`.
* `tools/env_report.py` prints the active interpreter, library versions and a
  render smoke test.

## Status

`v0.9.2` — complete numerical pipeline, thirteen figures, tests, robustness sweeps
and handoff tables. Stage 8 (paper assembly) belongs to the paper writer; see
`HANDOFF.md`.

## Data and licence

Data: FRED 1138.0, IGB, CC BY 4.0 — see `data/README.md` for DOIs, hashes and
the known quirks. Code: MIT (see `LICENSE`). If you use the results, cite the
Gaedke et al. (2025) dataset paper as well.
