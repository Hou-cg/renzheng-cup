# Changelog

## v0.9.2 — reproducibility is numeric, not byte-wise

Run #2 passed steps 1–8, including the pipeline, the number trace and all 17 tests,
and failed only on the last step: *"results/ changed after a clean run"*.

That step was my mistake. It asserted byte equality of the regenerated tables, but
`s(A)` is a maximum real eigenvalue and the ridge fit is a linear solve. Both go
through LAPACK, and a different build rounds the last few bits differently. The
Linux runner and this Windows machine therefore disagree in the 16th digit of a
handful of values while agreeing completely on every digit that matters. Asserting
byte equality guaranteed a permanently red build on any machine but mine.

* New `tools/compare_results.py` compares two `results/` trees properly: numeric
  columns with `rtol=1e-9, atol=1e-12`, text columns exactly, JSON element-wise,
  and it reports the file, column and largest discrepancy. Verified both ways —
  a 1e-6 change is caught, a 1e-13 change is tolerated.
* The workflow snapshots `results/` before running the pipeline and compares after,
  instead of asking git whether the bytes moved.
* README, `HANDOFF-model.md` §6 and the workflow comment now claim what is true:
  the tables reproduce **numerically**, the figures are byte-stable only within one
  matplotlib build.

Everything else in run #2 was green, which is the useful part of this: dependency
install from the lock file, the FRED download, the pipeline, the number trace and
the test suite all work on a clean Linux runner.

## v0.9.1 — the first CI run found a missing dependency

The push triggered the new workflow, and step 6 (`python -m foodweb.run_all`) failed
in 21 seconds while steps 1–5 — including downloading the four workbooks from FRED —
passed.

The cause: **`openpyxl` was never declared**. pandas uses it as the engine for
`read_excel()` on `.xlsx`, and no module here imports it by name, so it was present
only by accident in the authoring environment. A static import scan cannot see it,
which is precisely how it survived several review passes. Reproduced locally by
shadowing the module:

```
ImportError: Missing optional dependency 'openpyxl'.  Use pip or conda to install openpyxl.
```

Fixes:

* `requirements.txt` and `pyproject.toml` now declare `openpyxl>=3.1`, with a comment
  explaining that it is required but invisible to an import scan.
* The workflow installs `requirements.lock.txt` instead of the open-ended ranges.
  A job whose purpose is "do the published numbers reproduce" must run on the stack
  they were produced on; with ranges it pulled whatever pandas was newest that day,
  which is what turned a missing dependency into an environment-shaped mystery.
* Verified that `results/` blobs are stored LF-only, so the Linux runner checks out
  LF and the final "results must be reproducible" step compares like with like.

Everything else in the run was green: dependency install, the FRED download with
SHA-256 verification, and the checkout.

## v0.9 — the process ledger leaves the bundle

`state/` held the stage verdicts, the per-Qi scores and the AI-use entries. It also
held numbers from an earlier revision: **16 of its 28 four-decimal values no longer
trace back to `results/`** (it still quotes a mean-baseline RMSE of 0.00875 where
the current value is 0.008849). Shipping it next to correct results invites exactly
the confusion the rest of the project works to avoid, so:

* `state/` is no longer part of the bundle or the repository; it is preserved
  outside under `D:\renzheng cup\process-ledger` (19 files, 139 KB) in case the
  AI-use entries are needed for a disclosure statement.
* `tools/state_patch.py` went with it — it existed only to edit that ledger.
* `.gitignore` now lists `state/` so it cannot creep back in.
* `HANDOFF.md` §5 no longer points at the ledger for the assumption list (it was
  duplicating it anyway), and the AI-use row now explains where the entries live
  and why they are not shipped.

`HANDOFF-model.md` also gained a front section, "Read this first", covering the
two things that cost the last reviewer an afternoon: the six-file coupling of every
number, and a working fallback when `pip install` dies in a locked-down sandbox.

One more fix came out of a cold-start test. Exporting `HEAD` to an empty directory
and running it reproduced all 23 result tables and all 28 figure files byte for
byte — but a fresh clone has no `data/raw/`, and until now that surfaced as a raw
pandas traceback pointing at a missing xlsx, which reads like a broken repository.
`io_fred` now checks for the workbook first and prints what to do (`python
data/fetch.py`), where the hashes are, and that nothing else is required.

## v0.8 — year-block bootstrap for the significance claim

The one statistic carrying the "not significant" conclusion was resampling the
59 phases as if they were independent observations. They are not: phases inside a
year share a season and a community state. This release fixes that.

**What changed**

- `bootstrap_q3` now reports **both** schemes in `q3_bootstrap.json`: the original
  i.i.d.-phase interval plus a **year-block** interval that resamples the seven
  years with replacement. Both are paired (the same phases feed both arms).
- New `fig_13_bootstrap_intervals.png` plots the point estimate and both intervals
  per budget, so the significance claim is checkable by eye.
- `check_numbers.py` emits the year-block endpoints too, so the new numbers are
  traceable like every other one.

**What it shows**

| $k$ | phases i.i.d. | year blocks |
|---:|---|---|
| 6 | [−0.00193, +0.00046] | [−0.00235, +0.00060] |
| 9 | [−0.00204, +0.00033] | [−0.00261, +0.00082] |

The block interval is 21–45 % wider for $k \ge 5$ (45 % at $k = 9$). The headline is unchanged —
"consistent improvement, interval includes zero" — but it now rests on the
defensible interval rather than the optimistic one.

One result is new: at $k = 1$ the block interval is **[+0.00003, +0.00120]**,
which excludes zero on the *wrong* side. One reading is worse than none at the
95 % level, barely. That matches the raw error (0.007398 vs 0.006868) and is now
the sharpest defensible statement about small budgets.

**Documents**

- `HANDOFF.md` §2.4 holds both intervals side by side; §4 claim 5 and the `fig_13`
  caption are updated.
- `HANDOFF-paper.md` §2.7 states the two schemes and which one to quote; the P3.2
  one-liner now cites the block interval.
- `HANDOFF-model.md` W6 is marked resolved with the numbers; backlog item 1 is
  struck through and items 2–4 are now the cheap three.
- `HANDOFF-figures.md` lists 13 figures and their print sizes.

## v0.7 — handoff pack for the three downstream roles

The v0.6 bundle was correct but only spoke to the paper writer. This release turns
it into something a figure maker and a model optimisation owner can pick up
without a call.

**Three role documents**

| file | for | contents |
|---|---|---|
| `HANDOFF-paper.md` | paper writer | 19-symbol table, 10 formula groups, one-line answer per sub-problem, 7 rejected routes with reasons, section and page plan, citations |
| `HANDOFF-figures.md` | figure maker | page geometry (14.66 cm usable width), the 8 pt rule, per-figure verdicts and rework, per-figure brief, definition of done |
| `HANDOFF-model.md` | model optimisation | what is solid, 7 numbered weaknesses with numbers, measured failure modes, backlog ranked by value per hour, do-not list |

`HANDOFF.md` now opens with a pointer table to all three.

**Figures: a real defect found and made checkable**

Measuring every figure against the template's 14.66 cm text width showed that
**9 of 12 render below 8 pt**, the worst being `fig_06` at 4.4 pt. Previously this
was invisible until print. The pipeline now

* draws each figure at 300 dpi **and** as a vector PDF (same stem, 12 PDFs, 262 KB);
* writes `figures/print_sizes.csv` with each figure's drawn width and the point
  size its body text would have at page width;
* logs a one-line verdict after the figure step.

PDF timestamps are stripped so the vector output is byte-reproducible: two runs
two seconds apart now produce identical files, which the previous metadata stamp
did not allow.

**Other**

* `CITATION.cff` with the dataset DOI (10.18728/igb-fred-1138.0, CC BY 4.0) and the
  Gaedke et al. (2025) paper.
* `tools/check_numbers.py` now scans all five handout documents instead of two, and
  strips URLs and DOIs first so citations are not mistaken for result values.
* Removed four empty/leftover directories from the repository
  (`paper_output`, `paper_workspace`, `support_materials`) and the stale
  `.render_check.png`.
* `figures/manifest.json` entries now carry a `vector` field pointing at the PDF.

## v0.6 — review fixes applied to the v0.5.1 bundle

Every number below was regenerated by `python -m foodweb.run_all`; the whole
bundle is consistent under `python -m pytest` (17 passed) and
`python tools/check_numbers.py` (148 values, every 4+ decimal in README/HANDOFF
traces back to `results/`).

## Bugs fixed

| # | File | What was wrong | Effect |
|---|---|---|---|
| 1 | `matrices.build_flux_matrices` + `run_all.build_phase_table` | `flux_missing` was derived from `np.isnan(flux).any()`, but the 8x8 flux matrix was initialised to NaN and only 21 cells were filled, so the flag was **`True` for all 59 phases**. | The real flag is `True` for 1993-2 only. |
| 2 | same | Total carbon flux used `np.nansum`, i.e. the single NA was treated as zero and 1993-2 stayed in the comparison. The problem statement requires excluding it. | `total_flux` is NaN for 1993-2; the flux test runs on **n = 58**. ρ goes +0.0906 -> **+0.0841**, p 0.4973 -> **0.5307**. |
| 3 | `run_all.q3` random baseline | Random sets were scored as the **mean of the seven per-fold RMSEs** while the selected set used the pooled RMSE over 59 phases. With fold sizes 9, 7, 9, 8, 9, 9, 8 that reweighted the years. | Random baseline now pooled. It was **understated** before: k=6 0.006426 -> **0.006584**, k=9 0.006366 -> **0.006667**. At k=21 the two aggregations now agree exactly, which is what exposed the bug. |
| 4 | `features.features_approach_b` | `max_span` was `max |i-j|` over linked pairs, which is **6 in all 59 phases** - a zero-variance feature occupying one of Approach B's six slots. | Replaced with `mean_span` (2.45-2.56, ρ = +0.44 with s(A)). B: R² 0.696 -> **0.689**, Spearman 0.761 -> **0.734**. |
| 5 | `figures.totals_vs_sa` | Circled phases were the two largest `|s(A) - mean|` (1990-2, 1992-2), not the extremes, and the caption claimed they were "the two with extreme `s(A)`". | Circles the true maximum (1990-2) and minimum (1991-9), with a footnote stating that panel (b) uses 58 phases. |
| 6 | `figures.q3_selection` | Rows came from `sel["pair_label"].unique()`, so the 3 relationships that are **never** selected silently disappeared - exactly the ones a monitoring plan should name as skippable. | All 21 candidates are listed; zero cells are labelled. |
| 7 | `figures.q2_importance` | Mixed 12 features from two different designs onto one axis and labelled the x axis "loss when removed" while negative values mean removal *helps*. Its caption claimed the loop features dominate, which the underlying table contradicted. | Redesigned as three panels: drop-one for A, drop-one for B, and single-feature R². |

## New results (were impossible to state before)

**Problem 1.2 — differences between years.** `results/q1_by_year.csv`: year
explains **10.0 %** of the variance in s(A); year means run 0.0100 (1988) to
0.0195 (1990). Seasonal structure dominates.

**Problem 2.2 — performance by year.** `results/q2_by_year.csv`: B's R² is 0.797
(1990), 0.715 (1989), 0.679 (1991), 0.669 (1992), 0.543 (1987), 0.375 (1993),
0.133 (1988).

**Problem 2 — the compression is really one feature.** `results/q2_single.csv`:
`lwmax3` alone reaches R² = **0.680** against 0.689 for all six features (98.7 %).
B without the two loop features is 0.531. `n_pairs` alone is **worse than the
mean predictor** (R² = -0.046) even though it has the largest drop-one bar -
the drop-one table was measuring collinearity, not information.

**Problem 2 — where the compression fails.** `results/q2_failure.csv`: the loop
model compresses toward the middle. The largest under-predictions are 1992-5,
1990-3, 1993-4, 1990-6, 1987-1 and 1993-2 (the fragile phases); the largest
over-predictions are 1988-2, 1989-7 and 1987-4 (the calmest phases). It keeps the
ordering but flattens the contrast, which is the evidence that `lwmax3` is *not*
equivalent to s(A) — the argument the problem's feature restriction requires.

**Problem 3 — the whole budget axis.** `q3_metrics.csv` now covers k = 0..9 plus
k = 21:

| k | selected | random | k = 0 |
|---|---|---|---|
| 0 | 0.006868 | - | - |
| 1 | 0.007398 | 0.006868 | |
| 2 | 0.007420 | 0.006839 | |
| 3 | 0.006917 | 0.006869 | |
| 4 | 0.006948 | 0.007065 | |
| 5 | 0.006329 | 0.006631 | |
| 6 | 0.006162 | 0.006584 | |
| 7 | 0.006217 | 0.006719 | |
| 8 | 0.006247 | 0.006736 | |
| 9 | **0.005979** | 0.006667 | |
| 21 | 0.005955 | 0.005955 | |

Three findings the four-point curve could not show:

1. For k = 1..4 the selected set is worse than doing nothing *and* worse than
   random - the curve is not monotone.
2. k = 5 is the first budget that beats both baselines.
3. Nine readings (0.005979) match all twenty-one (0.005955) to within 0.4 %.

## New figures and tables

* `fig_12_by_year.png` — s(A) by year with within-year min-max range, and LOYO R²
  by held-out year. Covers the "differences between years" requirement in both
  Problem 1.2 and Problem 2.2.
* `fig_08` now draws the full k axis and marks the first budget that beats both
  baselines.
* `q1_by_year.csv`, `q2_by_year.csv`, `q2_single.csv`, `q2_failure.csv`,
  `q2_alpha.csv`.

## Packaging and engineering

* `pyproject.toml` with PEP 621 metadata plus `[tool.setuptools.packages.find]`;
  `setup.py` is a two-line shim so pips older than 21.3 can still install in
  editable mode. `src/foodweb/__init__.py` was missing, so `find_packages` found
  nothing and `pip install -e .` installed an empty distribution — verified fixed
  by building the metadata: `foodweb 0.6.0`, deps `numpy>=1.24`, `pandas>=2.0`,
  extras `figures` and `dev`.
* `pytest.ini` now carries `pythonpath = src`, so `python -m pytest` works with no
  environment set-up. Verified by running the suite with only the library path on
  `PYTHONPATH`.
* `requirements.lock.txt` pins the stack the shipped numbers were verified on
  (Python 3.9.1 / numpy 2.0.2 / pandas 2.2.3 / matplotlib 3.9.4). The original
  authoring environment was Python 3.12; the model code does not depend on the
  newer versions, so `requirements.txt` keeps compatible ranges and the lock file
  is the reproducible path.
* `.github/workflows/test.yml` — install, fetch the workbooks, run the pipeline,
  run the number checker, run the tests, then fail if `results/` changed after a
  clean run.
* `SUBMIT_MANIFEST.md` and `SUBMIT_SHA256.txt` regenerated against the committed
  tree: 93 content files + 4 workbooks, 97 hashes, all verified.
* The reviewed bundle was mirrored back into `A-foodweb/` and committed as
  `dc0b3dd` on tag `v0.6`; the two trees were verified byte-identical.

## Still open

* `fig_01` meets the "at least two network diagrams" requirement and now states
  its units and its sign convention, but 42 directed edges on one circular layout
  is dense. A pair-offset layout would read better if there is time.
* The paper itself is untouched.
