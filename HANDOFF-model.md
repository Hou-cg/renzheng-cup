# Handoff — for the model optimisation owner

This document is the honest list of what holds and what does not. It is written so
that the next person spends their time on the weaknesses that matter, not on
re-deriving what is already solid.

Read `HANDOFF.md` first for the number registry and the claims the data supports.
Everything below is backed by a file in `results/`.

---

## 1. What is solid — do not re-litigate

| Claim | Evidence | Why it is safe |
|---|---|---|
| $s(A)$ is computed correctly | max deviation from the published `Real(lambda)` = **2.8×10⁻⁶** over 59 phases | Rebuilt from D1 with an independent parser and compared against D4; `tests/test_reference.py` re-checks on every run |
| The matrix construction is right | $\lVert A - D2^{\top}\rVert_\infty$ = **4.7×10⁻⁶** | D2 is the published Jacobian; the transpose convention is verified, not assumed |
| Loop weights match the published standard | $\mathrm{LWmax}$ **2.8×10⁻⁹**, $\mathrm{LWmax3}$ **5.0×10⁻⁸** | Same length-normalised definition as D4 |
| The data contract is as documented | 1,239 records, 59 phases, 21 per phase, exactly one NA flux at 1993-2 | `tests/test_contract.py` |
| Validation protocol is leak-free | fold integrity, per-fold threshold, selection on training years only | `tests/test_protocol.py` |
| Results are deterministic | repeated runs give identical tables | `tests/test_repro.py` |

The central quantity of the whole paper is trustworthy. Optimisation should not
touch it.

---

## 2. Known weaknesses

Ordered by how much damage they do if left alone.

### W1 — Approach B is one feature wearing six coats

`lwmax3` alone reaches LOYO $R^2=0.680$; all six features reach 0.689. The four
non-loop structural features together reach 0.531, and `n_pairs` alone is *worse
than the mean predictor* ($R^2=-0.046$).

The risk is conceptual, not numerical: `lwmax3` correlates $\rho=0.782$ /
$r=0.837$ with $s(A)$, and the problem forbids features "equivalent to $s(A)$".
Our defence is that 57 % of the variance survives and the residual is *structured*
(the model compresses toward the middle — see `q2_failure.csv`). That defence is
true but thin. The strongest available improvement is to show what a second,
independent loop statistic buys: if two loop features together clearly beat one,
the compression story becomes real; if they do not, we should say plainly that one
statistic suffices. Either answer is publishable; hand-waving is not.

### W2 — Drop-one importance is confounded by collinearity

`q2_importance.csv` says `n_pairs` is the most important feature of B (+0.035 R²
when removed) while `q2_single.csv` says it is useless on its own. Both are
correct: the six features are mutually correlated, and removing one lets the rest
absorb its contribution.

Consequence: any argument of the form "feature X is essential because removing it
hurts" is unsafe. Use the single-feature table and block leave-outs instead.
`HANDOFF.md` §2.3 already tells the paper writer this; keep it that way.

### W3 — The nested ridge penalty selector is worse than a fixed penalty

`models.loyo_ridge_auto` chooses α per fold by inner LOYO. Results:

| design | auto α | α = 1 | α = 10 |
|---|---:|---:|---:|
| A | 0.175 | 0.234 | 0.246 |
| B | 0.689 | 0.698 | 0.689 |

The selector is *hurting* A by 0.06–0.07 $R^2$. With 51 training phases and a
5-point α grid the inner criterion is simply too noisy. This also makes the
drop-one numbers in W2 unstable.

Do not "fix" it by choosing the α that maximises the outer score — that is
selection on the test set. The defensible fixes are a single α fixed a priori
(justified by the inner search on the whole training pool) or more inner folds.

### W4 — The $k=21$ point is a saturated ridge, not a ceiling

The P3 design has $2k+9$ columns. At $k=21$ that is **51 predictors against 51–53
training rows** — the fit is saturated and the reported 0.005955 is an estimator
artefact as much as an information limit. It is still a valid *comparison* (same
protocol, same α rule) and the sentence "nine readings match all twenty-one" holds
inside this estimator. But do not present 0.005955 as the best achievable error.

A stronger penalty, or replacing the 51 raw strengths with a low-rank summary,
would give a defensible upper bound.

### W5 — Below five readings the selection rule is worse than chance

| $k$ | selected | random | $k=0$ |
|---:|---:|---:|---:|
| 1 | 0.007398 | 0.006868 | 0.006868 |
| 2 | 0.007420 | 0.006839 | 0.006868 |
| 3 | 0.006917 | 0.006869 | 0.006868 |
| 4 | 0.006948 | 0.007065 | 0.006868 |
| 5 | 0.006329 | 0.006631 | 0.006868 |

Exhaustive search at $k=3$ is *worse* than greedy (0.007112 vs 0.006917), which
rules out "greedy got unlucky" — the inner-LOYO criterion itself is unreliable at
that budget. The honest reading is that a 3-item survey cannot identify the fragile
phases and the selection signal is inside the noise.

This is a finding, not a bug, but it means the recommendation must not be phrased
as "more monitoring is better". If a fix is wanted: repeat the inner CV, average
selection frequency across folds, or rank candidates by mean marginal gain instead
of an argmin path.

### W6 — RESOLVED in v0.8: the bootstrap interval was too narrow

This was the cheapest credibility item on the list and it has been done. The
original analysis resampled the 59 phases independently, but phases inside a year
share a season and a community state. `q3_bootstrap.json` now reports **both**
schemes and `fig_13` plots them side by side.

The year-block interval is **21–45 % wider** for $k \ge 5$ (45 % at $k = 9$):

| $k$ | phases i.i.d. | year blocks | conclusion |
|---:|---|---|---|
| 6 | [−0.00193, +0.00046] | [−0.00235, +0.00060] | zero inside both |
| 9 | [−0.00204, +0.00033] | [−0.00261, +0.00082] | zero inside both |
| 21 | [−0.00203, +0.00014] | [−0.00228, +0.00034] | zero inside both |

So the headline does not change — "consistent improvement, interval includes zero"
is still right, and now it is right for the defensible interval rather than the
optimistic one.

One result *is* new: at $k = 1$ the year-block interval is
**[+0.00003, +0.00120]**, which excludes zero on the wrong side. One reading is
worse than none at the 95 % level, barely. Report it as "the interval just
excludes zero", not as an effect.

Remaining caveat: seven clusters is few, so the percentile endpoints are
themselves uncertain. If someone wants to go further, a BCa interval or a
studentised version would be the upgrade; it is not worth the hours.

### W7 — F1 is a weak diagnostic and the prescribed threshold is not optimal

The 75th percentile is mandated by the problem. It is not the $F_1$-optimal cut:

| quantile | 0.60 | 0.70 | **0.75** | 0.80 |
|---|---:|---:|---:|---:|
| $F_1$ | 0.784 | 0.800 | **0.733** | 0.815 |

Keep $F_1$ secondary; RMSE and rank correlation are the primary evidence. Do not
tune the threshold to win $F_1$ — that would violate a stated rule.

---

## 3. Failure modes, as measured

From `results/robustness.json` and the ablation tables.

| Perturbation / condition | Effect | Reading |
|---|---|---|
| lognormal noise on strengths, σ = 0.05 | phase-ranking $\rho$ = 0.982 (min 0.974), top-5 overlap 0.85 | ranking is robust |
| σ = 0.10 | $\rho$ = 0.928 (min 0.891), top-5 0.76 | still robust |
| σ = 0.25 | $\rho$ = 0.708 (min 0.597), top-5 0.55 | priority order indicative only |
| ridge α = 1 / 10 / 100 | RMSE 0.006729 / **0.005722** / 0.005853 | insensitive; α = 10 is best here |
| $k \le 4$ | selected set worse than $k=0$ and worse than random | selection signal below noise |
| $k = 21$ | 51 predictors, 51–53 rows | saturated fit |
| year-block bootstrap, $k \ge 5$ | interval 21–45 % wider than i.i.d. (widest at $k=9$) | i.i.d. interval was too narrow; conclusion unchanged |
| held-out 1988 | $R^2$ of B = 0.133 | hardest year; low-$s(A)$ regime |
| held-out 1990 | $R^2$ of B = 0.797 | easiest year; widest range |
| compression residual | under-predicts 1992-5, 1990-3, 1993-4, 1990-6, 1987-1, 1993-2; over-predicts 1988-2, 1989-7, 1987-4 | compresses toward the middle |

---

## 4. Backlog, ranked by value per hour

| # | Experiment | Why it matters | Cost | Value |
|---|---|---|---|---|
| ~~1~~ | ~~**Year-block bootstrap**~~ | **done in v0.8** — intervals are 21–45 % wider, conclusion unchanged, $k=1$ now excludes zero on the wrong side | — | ✅ |
| 2 | **Fixed-α headline** + re-report drop-one | removes W3, makes every importance number stable | 1 h | high |
| 3 | **Defensible $k=21$ bound** (stronger α or low-rank summary) | turns a saturated fit into a real ceiling | 1 h | med-high |
| 4 | **Second loop statistic** (second-largest 3-cycle, loop asymmetry, sign balance) | tests whether the compression is genuinely structural or a single proxy (W1) | 1 h | med |
| 5 | **Leave-one-guild-out sensitivity** | which guild drives $s(A)$ — adds ecological content the paper currently lacks | 1 h | med |
| 6 | **Stabilise low-budget selection** (repeated inner CV, gain-ranked sets) | fixes W5 or proves it is intrinsic | 3 h | med |
| 7 | **Leave-two-years-out** | robustness of the LOYO design itself | 2 h | low |

Items 2–4 are cheap and all three are about *defensibility* rather than new
science. If only three hours are available, do those.

---

## 5. Do not do these

| Do not | Why |
|---|---|
| Add SciPy or any new dependency | every statistic is implemented and unit-tested in `models.py`; the environment was deliberately kept to numpy + pandas |
| Use D4 columns as inputs or targets | forbidden by the problem; D4 is a cross-check only |
| Add features beyond six | hard limit; and `max_span` was already removed for being constant |
| Re-introduce a global 75th-percentile threshold | leaks test values, inflates $F_1$ by ~0.08 |
| Switch to chronological forecasting | the problem states leave-one-year-out is the required design |
| Tune anything against the pooled 59-phase error | that is the test set; all tuning must happen inside training folds |
| "Improve" figures by changing numbers | figures read from `results/`; changing a plotted value breaks `check_numbers.py` |

---

## 6. Safety net when you change something

```powershell
$env:PYTHONPATH = "src"
python -m foodweb.run_all          # ~32 s -> results/ + figures/
python tools/check_numbers.py      # every documented number must still trace
python -m pytest                   # 17 checks
```

- `results/` is the single source of truth. `README.md`, `HANDOFF*.md` and every
  caption must trace back to it; `check_numbers.py` enforces this and CI fails on
  drift.
- The CI workflow additionally re-runs the pipeline and fails if `results/` changed
  after a clean run, so a stale table cannot be committed.
- If you change a *definition* (a feature, a fold, a threshold), update
  `HANDOFF.md` §2 and the affected numbers together, then re-run the three
  commands above.

---

## 7. Where the interesting questions actually are

If you get to choose where to spend real time, the gap between this project and a
strong one is not accuracy — $R^2=0.689$ with six features is respectable. It is
the **mechanism**: we know a dominant 3-cycle predicts stability, but we never ask
*which guild sits on that cycle and why it changes seasonally*. Item 5 in the
backlog (leave-one-guild-out) is the cheapest entry point, and Figure 5 is the
picture to explain.
