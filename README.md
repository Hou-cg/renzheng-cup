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
5. selects **k = 3, 6, 9** relationships to survey, against `k = 0` and random
   baselines, and turns the selection into a monitoring priority list.

Every number in `results/` is produced by a single command, and the two most
important quantities are checked against the published values shipped with the
dataset.

## Quickstart

```bash
git clone <repository-url> && cd A-foodweb
pip install -r requirements.txt      # numpy, pandas, matplotlib, pytest
python data/fetch.py                 # download + SHA-256 verify the four workbooks
python -m foodweb.run_all            # ~20 s: results/ and figures/
python -m pytest                     # 16 checks, ~3 s
```

`fetch.py` verifies each file against a pinned SHA-256. If the local CA store
cannot validate FRED's certificate chain it retries once without chain
verification and prints a warning — the hash check, not the chain, is what
guarantees the bytes. A fresh checkout reproduces `results/` and `figures/`
byte for byte (verified: 17/17 result files and 11/11 figures identical).

`python -m foodweb.run_all` needs `PYTHONPATH=src` unless the package is
installed (`pip install -e .`). On Windows PowerShell:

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
| total carbon flux | +0.091 | 0.50 |
| largest \|a_ij\| | +0.490 | 0.0005 |
| number of edges | −0.033 | 0.80 |

More biomass goes with *less* stable webs; carbon flux carries almost no
signal. That is the quantitative basis for the "what totals hide" argument.

**Feature compression** (leave-one-year-out):

| Design | RMSE | R² | Spearman |
|---|---|---|---|
| mean predictor | 0.00885 | −0.03 | −0.22 |
| Approach A (counts + strength distribution) | 0.00791 | 0.175 | 0.462 |
| Approach B (pairing + trophic span + loops) | **0.00480** | **0.696** | **0.761** |

**Survey design**: error falls from 0.00687 (`k=0`) to 0.00616 (`k=6`) and
0.00598 (`k=9`); `k=3` gives no gain (0.00692). Random sets of the same size do
worse (0.00643 at `k=6`, 0.00637 at `k=9`). The paired bootstrap gives a 92.8 %
chance that nine readings beat none.

## Layout

```
src/foodweb/
  config.py      constants, guild table, paths
  io_fred.py     workbook readers + schema validation
  matrices.py    A and flux matrices, topology, biomass panel
  stability.py   s(A), reactivity, loop enumeration and weights
  features.py    the two six-feature designs
  models.py      ridge, LOYO folds, Spearman/Kendall, permutation test
  design.py      k-relationship selection and LOYO evaluation
  figures.py     eleven publication figures (matplotlib, lazy import)
  run_all.py     one-command pipeline -> results/ + figures/
tests/           contract, reference, protocol, determinism, doc drift
tools/           environment bootstrap, diagnostics, number checker, robustness
data/            provenance, checksums, fetch script
results/         every reported number (CSV/JSON) + NUMBERS.md (paste source)
figures/         eleven 300 dpi PNGs + manifest.json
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

`v0.2` — complete numerical pipeline, eleven figures, tests, robustness sweeps
and handoff tables. Stage 8 (paper assembly) belongs to the paper writer; see
`HANDOFF.md`.

## Data and licence

Data: FRED 1138.0, IGB, CC BY 4.0 — see `data/README.md` for DOIs, hashes and
the known quirks. Code: MIT (see `LICENSE`). If you use the results, cite the
Gaedke et al. (2025) dataset paper as well.
