# Handoff — for the paper writer

You are writing an MCM-style report for **Problem A: Assessing Ecosystem
Stability with Limited Monitoring**. Everything numeric you need is in
`results/NUMBERS.md` (148 values, regenerated from `results/` by
`python tools/check_numbers.py`). **Do not retype a number from this document** —
copy it from `NUMBERS.md`. `tests/test_docs.py` fails if a 4+ decimal value in the
prose does not trace back to a produced result.

- Claim discipline, assumptions, figure captions: `HANDOFF.md`
- Figure sizes and per-figure verdicts: `HANDOFF-figures.md`
- Known weaknesses you must not paper over: `HANDOFF-model.md`

---

## 1. Symbol table

Use these names consistently; they are what the code and figures use.

| Symbol | Meaning | Unit | Code |
|---|---|---|---|
| $G$ | the 8 trophic guilds (Phy, Bac, HF, Cil, Rot, Herb, Carn, Fish) | — | `config.GUILDS` |
| $i,\ j$ | guild indices, $1..8$; $i$ = the guild whose growth rate changes, $j$ = the guild causing the change | — | — |
| $A=(a_{ij})$ | local interaction matrix, $a_{ii}=0$, unlisted pairs 0 | d$^{-1}$ | `matrices.build_matrices` |
| $a_{ij}$ | change in the per-capita growth rate of guild $i$ per unit change in biomass of guild $j$ | d$^{-1}$ | — |
| $d$ | the common self-regulation strength assumed for every guild | d$^{-1}$ | given by the problem, $d\ge 0$ |
| $J=A-dI$ | model Jacobian of the linearised system | d$^{-1}$ | — |
| $\lambda$ | an eigenvalue of $A$ (or of $J$) | d$^{-1}$ | — |
| $s(A)$ | spectral abscissa $\max_{\lambda\in\mathrm{spec}(A)}\mathrm{Re}\,\lambda$ — **the main target** | d$^{-1}$ | `stability.spectral_abscissa` |
| $\rho(J)$ | reactivity = $\lambda_{\max}\!\big((J+J^{\top})/2\big)$ | d$^{-1}$ | `stability.symmetric_abscissa` |
| $\rho_{\mathrm{crit}}$ | reactivity evaluated at $d=s(A)$ | d$^{-1}$ | `critical_reactivity` |
| $L_k$ | signed weight of a length-$k$ directed cycle | d$^{-k}$ | `stability.Loop.weight` |
| $W_k$ | length-normalised loop weight $\lvert L_k\rvert^{1/k}$ | d$^{-1}$ | `geometric_weight` |
| $\mathrm{LWmax3}$ | $\max W_k$ over 3-cycles; $\mathrm{LWmax}$ over $k\ge 3$ | d$^{-1}$ | `max_normalised_loop` |
| $P$ | the 21 candidate feeding relationships | — | `design.candidate_pairs` |
| $k$ | survey budget = number of relationships read | — | — |
| $S_k$ | the selected set of $k$ relationships for one fold | — | `q3_selection.csv` |
| $\alpha$ | ridge penalty | — | `models.RidgeModel` |
| $q$ | high-phase quantile, $q=0.75$ as prescribed | — | `config.HIGH_PHASE_QUANTILE` |
| $B$ | number of resamples / permutations | — | 2000 |

Sign convention, stated once and then never again: for predator $j$ feeding on
prey $i$, $a_{ij}<0$ (predator suppresses prey) and $a_{ji}>0$ (prey supports
predator). Positive strengths are 10–40× smaller than negative ones in magnitude;
this is why Figure 1 needs a common $\sqrt{\lvert a_{ij}\rvert}$ width scale.

---

## 2. Formula list

### 2.1 Matrix construction (P1.1)

Each D1 record gives $(\text{prey }i,\ \text{predator }j,\ \text{IS}^-,\
\text{IS}^+)$ with $\text{IS}^-\le 0$, $\text{IS}^+\ge 0$:

$$a_{ij}=\text{IS}^-_{ij},\qquad a_{ji}=\text{IS}^+_{ji},\qquad a_{ii}=0 .$$

Unlisted pairs are zero **in that phase** — zero does not mean "no feeding
relationship in nature", only "not estimated here". State this; it is one of the
ten assumptions.

### 2.2 Stability (P1.2)

$$s(A)=\max_{\lambda\in\mathrm{spec}(A)}\mathrm{Re}\,\lambda .$$

All eigenvalues of $J=A-dI$ have negative real part $\iff d>s(A)$, because the
shift moves every eigenvalue by exactly $-d$. Hence $s(A)$ is *the* critical
common self-regulation strength, and a larger $s(A)$ means a phase that needs
more regulation to stay locally stable.

### 2.3 Second measure: reactivity (P1.3)

$$\rho(J)=\lambda_{\max}\!\left(\frac{J+J^{\top}}{2}\right),\qquad J=A-dI .$$

Because the shift is diagonal and symmetric,
$$\rho(A-dI)=\lambda_{\max}\!\left(\frac{A+A^{\top}}{2}\right)-d
\quad\Longrightarrow\quad
\rho_{\mathrm{crit}}=\lambda_{\max}\!\left(\frac{A+A^{\top}}{2}\right)-s(A)\ge 0 .$$

**You must say two things here.** First, choosing $d=s(A)$ is a *normalisation for
cross-phase comparison*, not a modelling assumption: $\rho$ moves one-for-one with
$d$, so the ranking of phases by reactivity is identical at every $d$. Second, the
norm is the spectral (2-)norm, i.e. perturbations are measured in the Euclidean
2-norm of the biomass vector.

### 2.4 Feedback loops (P1.1, P2)

For a simple directed cycle $i_1\to i_2\to\cdots\to i_k\to i_1$:

$$L_k=(-1)^{k+1}\prod_{m=1}^{k}a_{i_m i_{m+1}},\qquad W_k=\lvert L_k\rvert^{1/k} .$$

$L_k$ is the classical Levins feedback-loop decomposition of the characteristic
polynomial. The length normalisation makes cycles of different length comparable
and is what the published D4 columns use, which is why our $\mathrm{LWmax}$
reproduces D4 to $2.8\times10^{-9}$.

### 2.5 Ridge regression (P2, P3)

Standardise within the training fold, centre the target:

$$z=\frac{x-\hat\mu}{\hat\sigma},\qquad
\hat\beta=\left(Z^{\top}Z+\alpha I\right)^{-1}Z^{\top}(y-\bar y),\qquad
\hat y=\bar y+z^{\top}\hat\beta .$$

$\hat\mu,\hat\sigma,\bar y$ are fitted on training years only. This matters: the
held-out year never touches the standardisation.

### 2.6 Leave-one-year-out (P2, P3)

Seven folds, one per year $y\in\{1987,\dots,1993\}$. Fold $y$ trains on the other
six years and predicts every phase of year $y$. All 59 predictions are pooled
before RMSE is computed — **not** averaged over folds, because the years hold
9, 7, 9, 8, 9, 9 and 8 phases.

$$\mathrm{RMSE}=\sqrt{\tfrac1n\textstyle\sum_i(y_i-\hat y_i)^2},\quad
R^2=1-\frac{\sum_i(y_i-\hat y_i)^2}{\sum_i(y_i-\bar y)^2}.$$

Rank agreement is Spearman's $\rho$ (Pearson correlation of average ranks) and
Kendall's $\tau_b$ (tie-corrected).

### 2.7 Significance

Permutation test, two-sided, $B=2000$:

$$p=\frac{1+\#\{b:\lvert\rho^{*}_{b}\rvert\ge\lvert\hat\rho\rvert\}}{B+1}.$$

A 2000-permutation test cannot resolve below $1/2001\approx5\times10^{-4}$; report
$p<0.001$ rather than $p=0.0005$.

Paired bootstrap, $B=2000$, **two resampling schemes**. Let $e=(y-\hat y)^2$ and
$y_{k,i}$ be the squared error of phase $i$ under budget $k$:

$$\Delta^{(b)}=\sqrt{\tfrac1n\textstyle\sum_{i\in\mathcal{I}^{(b)}} e^{(b)}_{k,i}}-\sqrt{\tfrac1n\textstyle\sum_{i\in\mathcal{I}^{(b)}} e^{(b)}_{0,i}} .$$

* **phases i.i.d.** ($\mathcal{I}^{(b)}$: 59 indices drawn with replacement) — the
  scheme used in the first version of this analysis.
* **year blocks** ($\mathcal{I}^{(b)}$: the seven years drawn with replacement,
  all phases of a drawn year included) — this is the interval to quote, because
  phases within a year are not independent.

The block interval is 21–45 % wider for $k\ge5$ (45 % at $k=9$). Report the block interval;
mention the i.i.d. one only to say it was narrower and why that was wrong.
`fig_13` plots both.

### 2.8 P2 feature sets

Approach A (distributional, 6): $n_{\text{edges}}$, mean $\lvert a\rvert$, sd
$\lvert a\rvert$, max $\lvert a\rvert$, $\sum\lvert a^-\rvert$, $\sum a^+$.

Approach B (structural, 6): $n_{\text{pairs}}$, mean and max pair strength
$\sqrt{\lvert a_{ij}a_{ji}\rvert}$, mean trophic span $\overline{\lvert i-j\rvert}$
over linked pairs, $\mathrm{LWmax3}$, $\mathrm{LWmax}_{k\ge3}$.

Note for the text: the *maximum* span is 6 in all 59 phases and was removed as a
zero-variance feature; the mean span is the reported version.

### 2.9 P3 design and selection

Input vector for phase $t$, given $S_k$:

$$x_t=\Big[\ \{a_{ij}^{-(t)},a_{ji}^{+(t)}\}_{(i,j)\in S_k},\ \
\{B^{(t)}_1,\dots,B^{(t)}_7\},\ \text{phase\_no}^{(t)},\ \textstyle\sum_{g=1}^{7}B^{(t)}_g\ \Big].$$

Selection is greedy forward selection on the training years only, with the
inner-LOYO RMSE as criterion and $\alpha=10$ fixed:

$$S_{m+1}=S_m\cup\Big\{\arg\min_{p\notin S_m}\mathrm{CV\!-\!RMSE}\big(S_m\cup\{p\}\big)\Big\},\quad S_0=\varnothing .$$

After $S_k$ is frozen, the reported model refits its penalty by inner LOYO over
$\alpha\in\{0.1,1,10,100,1000\}$ on the training years — state that the selection
criterion and the final fit use different $\alpha$ rules, and see
`HANDOFF-model.md` for why this is a weakness, not a feature.

### 2.10 High-phase classification

Threshold per fold: $q_{75}$ of $s(A)$ over the six training years. Each held-out
phase is labelled high/low against **its own fold's** threshold, then the confusion
counts are summed over the seven folds before precision, recall and $F_1$ are
computed:

$$F_1=\frac{2PR}{P+R}.$$

Re-thresholding all 59 phases at one global quantile leaks test values into the cut
and inflates $F_1$ by roughly 0.08. Say that you avoided it.

---

## 3. One-line answer per sub-problem

These are the sentences the abstract and the section openings should land on.

| Sub-problem | One-sentence answer |
|---|---|
| **P1.1** | Across 59 phases the Lake Constance web is almost topologically constant — 36–42 of 42 directed links, 18–21 of 21 linked pairs — so what changes seasonally is *strength and flux allocation*, not wiring: over the 52 consecutive transitions there are only +16 link gains and −28 losses, the median rank correlation of flux allocation is 0.814, and the largest single change in a strength is 1.88 d$^{-1}$. |
| **P1.2** | $s(A)$ spans 0.0038–0.0430 d$^{-1}$, highest in 1990-2 and lowest in 1991-9; a larger total biomass goes with *lower* $s(A)$ ($\rho=-0.387$, $p=0.0015$) while total carbon flux is unrelated ($\rho=+0.084$, $p=0.53$, $n=58$) and the largest single strength is only weakly positive ($\rho=+0.490$, $p=0.0005$) — so no total or extreme value determines stability. |
| **P1.3** | Reactivity at the critical regulation spans 0.2436–1.0755 d$^{-1}$ and correlates with $s(A)$ at $\rho=+0.489$: the two measures rank phases differently because $s(A)$ describes *eventual* decay while reactivity describes *transient* amplification, and every phase is strongly reactive at its own critical $d$. |
| **P2.1** | Two six-feature designs were built under the stated restrictions: a distributional one (edge counts plus strength moments) and a structural one (pairing, trophic span, feedback loops). |
| **P2.2** | Under leave-one-year-out the structural design reaches $R^2=0.689$ (RMSE 0.004858) against 0.175 for the distributional one and $-0.033$ for the mean predictor — but one statistic does almost all the work: the dominant 3-cycle weight alone reaches $R^2=0.680$, while the four non-loop structural features together reach only 0.531. |
| **P3.1** | For each fold we freeze a set of $k$ relationships on the six training years by greedy forward selection on inner-LOYO error, then reuse that set for every phase of the held-out year. |
| **P3.2** | Error is 0.006868 at $k=0$; the selected set is *worse* than both baselines at $k\le4$ and first wins at $k=5$ (0.006329), improving to 0.005979 at $k=9$ — statistically indistinguishable from surveying all 21 relationships (0.005955) and 10.3 % better than random selection at the same budget (0.006667); the 95 % interval for the $k=9$ gain, resampling the seven **years** rather than the 59 phases, is $[-0.00261, +0.00082]$, so the honest verdict is consistent improvement but not significant. |
| **P3.3** | Survey **rotifers→fish (5→8)** and **herbivorous crustaceans→fish (6→8)** first (chosen in 7/7 folds), then **phytoplankton→heterotrophic flagellates (1→3)** and **phytoplankton→ciliates (1→4)** (6/7); everything below five items is uninformative, and *Bac-Herb, Cil-Herb, Cil-Rot* were never selected in any fold. |

---

## 4. Rejected routes — say why you did not take them

Reviewers reward this section because it shows the design space was searched.

| Rejected | Why |
|---|---|
| Unequal self-regulation $d_i$ | The problem asks you to state where the weights come from; there is no data-backed source for per-guild weights, so unequal $d$ would be an assumption dressed as data. Reactivity already satisfies "one additional measure". |
| Global 75th-percentile threshold | Leaks held-out $s(A)$ into the cut and inflates $F_1$ by ~0.08. Per-fold thresholds with pooled confusion counts are used instead. |
| Chronological forecasting | The problem states the validation is not forecasting; leave-one-year-out is what is asked for. |
| Any spectral feature in P2 | Forbidden, and `s(A)`-equivalents (trace, determinant, spectra) are exactly the thing being predicted. |
| D4 result columns as inputs | Forbidden; D4 is used only as a cross-check, at 2.8×10⁻⁶. |
| Exhaustive search for $k=6,9$ | $\binom{21}{6}=54{,}264$ and $\binom{21}{9}=293{,}930$ subsets × 7 folds is not worth it, and at $k=3$ — where exhaustive *is* affordable ($\binom{21}{3}=1{,}330$) — it scored *worse* than greedy (0.007112 vs 0.006917), so the search rule, not the search, is the bottleneck. |
| Carbon flux as a predictor of $s(A)$ | $\rho=+0.084$, $p=0.53$. Reporting it as a null result is the point of P1.2, not a failure. |

---

## 5. Suggested structure and page budget

The contest requires a complete report including data preparation, models and
results for all three problems, the second stability measure, by-year validation,
**survey recommendations in no more than one page**, units on every figure and
table, and every assumption documented.

| Section | Content | Figures | ~pages |
|---|---|---|---|
| Front matter | 承诺书 / 编号专用页 / Title + Abstract + Key words — **keep the template's first three pages**, replace `Team # 4488` with the real number | — | 3 |
| 1. Introduction | Lake Constance, why totals are not enough, the three questions | — | 1.5 |
| 2. Data and preprocessing | D1–D4, direction convention, the single NA flux, guild aggregation, D2/D4 used only for cross-checks | — | 2 |
| 3. Model | symbols, $s(A)$, $J=A-dI$, reactivity, loops, ridge + LOYO | 1, 2 | 3 |
| 4. P1 results | seasonal pattern, year-to-year, the three associations, second measure | 3, 4, 5, 10, 12 | 4 |
| 5. P2 results | the two designs, ablations, failure analysis | 6, 7 | 3 |
| 6. P3 results | budget curve, baselines, stability across folds | 8, 9, 11 | 3 |
| 7. Survey recommendation | **one page, hard limit** — the six ranked relationships, why fish links come first, when the budget is too small | — | 1 |
| 8. Discussion | assumptions, limitations, what the data cannot support | — | 1 |
| 9. References / Appendix | data DOI, core code listing | — | 2 |

Keep the "claims to avoid" list from `HANDOFF.md` §4 next to your draft. The three
sentences most likely to cost you marks are "optimal monitoring", "more monitoring
is better", and anything causal.

---

## 6. Citations you will need

- Gaedke, U., Li, X., Guill, C., Hemerik, L., de Ruiter, P. C. (2025).
  *Seasonal Shifts in Trophic Interaction Strength Drive Stability of Natural
  Food Webs.* Ecology Letters 28, e70075. https://doi.org/10.1111/ele.70075
- Dataset: FRED package 1138.0, IGB Berlin.
  https://doi.org/10.18728/igb-fred-1138.0 (CC BY 4.0)
- Neubert & Caswell (1997) for reactivity.
- Levins (1974) / Giavelli & Rossi (1990) for the loop decomposition.
- Any textbook source you use for ridge regression and LOYO; the implementation
  is in `models.py` and is unit-tested, so no software citation is needed.
