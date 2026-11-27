"""End-to-end run: Q1, Q2, Q3 results and figures from the raw workbooks.

    python -m foodweb.run_all

Every number reported in the paper is produced here and written to results/.
Figures are optional: if matplotlib is missing, the numeric outputs are still
written and the figure step reports the gap.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import config, design, features, figures, io_fred, matrices, models, stability

T0 = time.time()


def log(msg: str) -> None:
    """Timestamped progress line."""
    print(f"[{time.time() - T0:6.1f}s] {msg}")


# ------------------------------------------------------------------ phase table
def build_phase_table(d1: pd.DataFrame, mats, flux_mats, d3: pd.DataFrame, d4: pd.DataFrame) -> pd.DataFrame:
    """Assemble the 59-row phase table: stability, reactivity, loops, totals and reference columns."""
    bio = matrices.biomass_matrix(d3)
    bio_fish = matrices.biomass_matrix(d3, include_fish=True)
    bcols = [c for c in bio.columns if c.startswith("b_")]
    missing_flux = matrices.phases_with_missing_flux(d1)
    rows = []
    for key in sorted(mats):
        a = mats[key]
        vals = a[~np.eye(config.N_GUILD, dtype=bool)]
        nz = vals[vals != 0]
        loops = stability.simple_cycles(a)
        best3 = stability.dominant_loop(a, (3,))
        flux = flux_mats[key]
        row = {
            "year": key[0],
            "phase": key[1],
            "s_A": stability.spectral_abscissa(a),
            "rho_d0": stability.symmetric_abscissa(a),
            "rho_crit": stability.critical_reactivity(a),
            "lwmax": stability.max_normalised_loop(a, (3, 4, 5, 6, 7, 8)),
            "lwmax3": stability.max_normalised_loop(a, (3,)),
            "n_loops": len(loops),
            "n_edges": int(nz.size),
            "n_pairs": int(sum(1 for i in range(8) for j in range(i + 1, 8) if a[i, j] != 0 and a[j, i] != 0)),
            "max_abs_a": float(np.abs(nz).max()) if nz.size else 0.0,
            # A phase holding a missing flux record is left out of every total
            # carbon-flux comparison (problem statement: "Exclude this phase from
            # comparisons of total carbon flux"); summing with nansum would have
            # silently treated the NA as zero and kept the phase in.
            "total_flux": (np.nan if key in missing_flux else float(np.nansum(flux))),
            "flux_missing": bool(key in missing_flux),
            "dominant_loop3": best3.label() if best3 else "",
            "dominant_loop3_weight": best3.geometric_weight if best3 else 0.0,
        }
        b = bio.loc[(bio["year"] == key[0]) & (bio["phase"] == key[1])]
        row["total_biomass"] = float(b[bcols].sum(axis=1).iloc[0]) if len(b) else np.nan
        bf = bio_fish.loc[(bio_fish["year"] == key[0]) & (bio_fish["phase"] == key[1])]
        row["total_biomass_fish"] = float(bf[[c for c in bio_fish.columns if c.startswith("b_")]].sum(axis=1).iloc[0]) if len(bf) else np.nan
        rows.append(row)
    table = pd.DataFrame(rows).sort_values(["year", "phase"]).reset_index(drop=True)
    ref = d4.set_index(["year", "phase"])
    for col, refcol in (("s_A", "s_ref"), ("lwmax", "lwmax_ref"), ("lwmax3", "lwmax3_ref")):
        table[f"{refcol}"] = [ref.loc[(y, p), refcol] for y, p in zip(table["year"], table["phase"])]
    table["abs_err_s"] = (table["s_A"] - table["s_ref"]).abs()
    table["abs_err_lwmax"] = (table["lwmax"] - table["lwmax_ref"]).abs()
    table["abs_err_lwmax3"] = (table["lwmax3"] - table["lwmax3_ref"]).abs()
    return table


def q1_associations(table: pd.DataFrame) -> pd.DataFrame:
    """Rank correlations of s(A) with each aggregate, with permutation p-values."""
    rows = []
    for col, label in (("total_biomass", "total biomass (7 guilds)"),
                       ("total_biomass_fish", "total biomass (with fish)"),
                       ("total_flux", "total carbon flux"),
                       ("max_abs_a", "largest |a_ij|"),
                       ("n_edges", "edge count"),
                       ("n_pairs", "linked pairs")):
        sub = table.dropna(subset=[col, "s_A"])
        rho = models.spearman(sub[col].to_numpy(), sub["s_A"].to_numpy())
        tau = models.kendall_tau(sub[col].to_numpy(), sub["s_A"].to_numpy())
        p = models.permutation_pvalue(sub[col].to_numpy(), sub["s_A"].to_numpy(), n_perm=2000)
        rows.append({"aggregate": col, "label": label, "n": int(len(sub)),
                     "spearman": rho, "kendall": tau, "p_perm": p})
    return pd.DataFrame(rows)


def q1_by_year(table: pd.DataFrame) -> pd.DataFrame:
    """How much of the variation in s(A) is seasonal and how much is between years.

    Problem 1.2 asks for seasonal patterns *and* differences between years; this
    table is the evidence for both. ``share_of_variance`` is the between-year sum
    of squares divided by the total, i.e. the one-way eta squared of s(A) on year.
    """
    grand = table["s_A"].mean()
    ss_between = 0.0
    ss_within = 0.0
    rows = []
    for year, block in table.groupby("year"):
        ss_between += len(block) * (block["s_A"].mean() - grand) ** 2
        ss_within += float(((block["s_A"] - block["s_A"].mean()) ** 2).sum())
        rows.append({
            "year": int(year),
            "n_phases": int(len(block)),
            "mean_s_A": float(block["s_A"].mean()),
            "median_s_A": float(block["s_A"].median()),
            "sd_s_A": float(block["s_A"].std(ddof=1)),
            "min_s_A": float(block["s_A"].min()),
            "max_s_A": float(block["s_A"].max()),
            "mean_reactivity": float(block["rho_crit"].mean()),
        })
    out = pd.DataFrame(rows)
    out["share_of_variance"] = ss_between / (ss_between + ss_within)
    return out


def q1_change_typology(mats, flux_mats, missing_flux=()) -> pd.DataFrame:
    """Change between consecutive phases of the same year, in three layers."""
    missing_flux = set(missing_flux)
    rows = []
    keys = sorted(mats)
    for a_key, b_key in zip(keys, keys[1:]):
        if a_key[0] != b_key[0]:
            continue
        a_old, a_new = mats[a_key], mats[b_key]
        f_old, f_new = flux_mats[a_key], flux_mats[b_key]
        old_edges = {(i, j) for i in range(8) for j in range(8) if a_old[i, j] != 0}
        new_edges = {(i, j) for i in range(8) for j in range(8) if a_new[i, j] != 0}
        shared = sorted(old_edges & new_edges)
        old_v = np.array([a_old[i, j] for i, j in shared])
        new_v = np.array([a_new[i, j] for i, j in shared])
        old_f = np.array([f_old[i, j] for i, j in shared])
        new_f = np.array([f_new[i, j] for i, j in shared])
        # A flux exists only on the prey -> predator direction, so this mask is
        # what keeps the allocation comparison on cells that really hold a flux.
        mask = ~(np.isnan(old_f) | np.isnan(new_f))
        change = (np.nan if (a_key in missing_flux or b_key in missing_flux)
                  else float(np.nansum(f_new) - np.nansum(f_old)))
        rows.append({
            "year": a_key[0], "phase_from": a_key[1], "phase_to": b_key[1],
            "links_added": len(new_edges - old_edges),
            "links_removed": len(old_edges - new_edges),
            "links_shared": len(shared),
            "mean_abs_delta_a": float(np.mean(np.abs(new_v - old_v))) if shared else np.nan,
            "max_abs_delta_a": float(np.max(np.abs(new_v - old_v))) if shared else np.nan,
            "flux_allocation_spearman": models.spearman(old_f[mask], new_f[mask]) if mask.sum() > 3 else np.nan,
            "total_flux_change": change,
        })
    return pd.DataFrame(rows)


def q2(d1, mats, y, years):
    """Problem 2: build both six-feature designs, validate by LOYO, audit importance.

    Three ablations are written next to the headline metrics, because a drop-one
    table alone is misleading when the six features are strongly collinear:

    * ``q2_importance.csv`` -- drop-one change in LOYO R2 (the original audit);
    * ``q2_single.csv``     -- LOYO R2 of each feature *on its own*, which shows
      which single statistic actually carries the signal;
    * ``q2_alpha.csv``      -- sensitivity of both designs to the ridge penalty,
      because the per-fold inner-LOYO selector is itself noisy on 59 phases.
    """
    out = {"metrics": {}, "predictions": None, "importance": [], "single": [], "alpha": []}
    feats = {name: features.feature_frame(mats, name) for name in ("A", "B")}
    for name, frame in feats.items():
        frame.to_csv(config.RESULTS / f"q2_features_{name}.csv")
        x = frame.to_numpy()
        res = models.loyo_ridge_auto(x, y, years)
        out["metrics"][name] = {**res.metrics, "fold_history": res.fold_history}
        out.setdefault("pred", {})[name] = res.predictions
        # drop-one importance
        base = res.metrics["r2"]
        for idx, feat in enumerate(frame.columns):
            keep = [i for i in range(frame.shape[1]) if i != idx]
            r = models.loyo_ridge_auto(x[:, keep], y, years)
            out["importance"].append({"approach": name, "feature": feat,
                                      "delta_r2": base - r.metrics["r2"]})
        # single-feature ablation: how far does one feature get on its own?
        for idx, feat in enumerate(frame.columns):
            r = models.loyo_ridge_auto(x[:, [idx]], y, years)
            out["single"].append({"approach": name, "feature": feat,
                                  "rmse_single": r.metrics["rmse"],
                                  "r2_single": r.metrics["r2"],
                                  "spearman_single": r.metrics["spearman"]})
        # ridge-penalty sensitivity at fixed alpha
        for alpha in (0.1, 1.0, 10.0, 100.0):
            r = models.loyo_ridge(x, y, years, alpha=alpha)
            out["alpha"].append({"approach": name, "alpha": alpha,
                                 "rmse": r.metrics["rmse"], "r2": r.metrics["r2"],
                                 "spearman": r.metrics["spearman"]})
    # B without both loop features: the information the compression really needs
    frameB = feats["B"]
    keep = [i for i, c in enumerate(frameB.columns) if c not in ("lwmax3", "lwmax_ge3")]
    r_noloop = models.loyo_ridge_auto(frameB.to_numpy()[:, keep], y, years)
    out["single"].append({"approach": "B", "feature": "B without loops (4 features)",
                          "rmse_single": r_noloop.metrics["rmse"],
                          "r2_single": r_noloop.metrics["r2"],
                          "spearman_single": r_noloop.metrics["spearman"]})
    base_pred = np.full(len(y), np.nan)
    for tr, te in models.loyo_folds(years):
        base_pred[te] = y[tr].mean()
    out["metrics"]["mean_baseline"] = {"rmse": models.rmse(y, base_pred),
                                       "mae": models.mae(y, base_pred),
                                       "r2": models.r2(y, base_pred),
                                       "spearman": models.spearman(y, base_pred)}
    pred = pd.DataFrame({"year": [k[0] for k in sorted(mats)],
                         "phase": [k[1] for k in sorted(mats)],
                         "s_true": y, "pred_mean": base_pred,
                         "pred_A": out["pred"]["A"], "pred_B": out["pred"]["B"]})
    pred.to_csv(config.RESULTS / "q2_loyo_predictions.csv", index=False)
    out["predictions"] = pred
    out["importance"] = pd.DataFrame(out["importance"])
    out["importance"].to_csv(config.RESULTS / "q2_importance.csv", index=False)
    out["single"] = pd.DataFrame(out["single"])
    out["single"].to_csv(config.RESULTS / "q2_single.csv", index=False)
    out["alpha"] = pd.DataFrame(out["alpha"])
    out["alpha"].to_csv(config.RESULTS / "q2_alpha.csv", index=False)

    # where the compression fails: largest LOYO residuals of the best design
    pred = pred.assign(resid_B=pred["pred_B"] - pred["s_true"])
    worst = pred.reindex(pred["resid_B"].abs().sort_values(ascending=False).index).head(10)
    worst[["year", "phase", "s_true", "pred_B", "resid_B"]].to_csv(
        config.RESULTS / "q2_failure.csv", index=False)

    # performance by held-out year (requirement: differences between years)
    by_year = []
    for year, block in pred.groupby("year"):
        by_year.append({
            "year": int(year),
            "n_phases": int(len(block)),
            "rmse_mean": models.rmse(block["s_true"], block["pred_mean"]),
            "rmse_A": models.rmse(block["s_true"], block["pred_A"]),
            "rmse_B": models.rmse(block["s_true"], block["pred_B"]),
            "r2_A": models.r2(block["s_true"], block["pred_A"]),
            "r2_B": models.r2(block["s_true"], block["pred_B"]),
            "spearman_B": models.spearman(block["s_true"], block["pred_B"]),
        })
    out["by_year"] = pd.DataFrame(by_year)
    out["by_year"].to_csv(config.RESULTS / "q2_by_year.csv", index=False)
    return out, feats


def q3(d1, mats, y, years, bio):
    """Problem 3: select k relationships, compare with baselines, rank survey priorities."""
    x, names, pairs = design.build_design(d1, bio)
    n_pairs, n_bg = len(pairs), 9
    pair_labels = [f"{config.GUILD_SHORT[i]}-{config.GUILD_SHORT[j]} ({i+1}->{j+1})" for i, j in pairs]
    rows, preds, selections, fold_alpha = [], {}, [], {}
    # The problem prescribes k = 3, 6, 9. We run the whole budget axis so that
    # "how does the error change with k" and "is nine a knee" can be answered,
    # and add k = 21 (every relationship surveyed) as the upper bound.
    k_grid = list(range(0, 10)) + [n_pairs]
    for k in k_grid:
        r = design.evaluate_strategy(x, y, years, k, n_pairs, n_bg, method="greedy")
        preds[f"k{k}"] = r["predictions"]
        fold_alpha[k] = {f["test_year"]: f["alpha"] for f in r["folds"]}
        rows.append({"k": k, "method": "greedy", **{kk: vv for kk, vv in r["metrics"].items()}})
        for fold in r["folds"]:
            for rank, p in enumerate(fold["chosen"]):
                selections.append({"k": k, "fold_year": fold["test_year"], "pair": p,
                                   "pair_label": pair_labels[p], "prey": pairs[p][0] + 1,
                                   "predator": pairs[p][1] + 1,
                                   "marginal_gain": fold["gains"][rank] if rank < len(fold["gains"]) else np.nan})
    # Random baseline, 100 draws per fold, on the same budget axis.
    #
    # Each draw is scored as a *pooled* RMSE over all 59 phases, exactly like the
    # selected set. Averaging per-fold RMSEs instead would silently reweight the
    # seven years (they hold 9, 7, 9, 8, 9, 9 and 8 phases), which is not
    # comparable with the pool used everywhere else -- at k = 21 the two
    # aggregations differ by ~3 %, i.e. by half of the effect being claimed.
    rng = np.random.default_rng(0)
    for k in [kk for kk in k_grid if kk > 0]:
        draw_rmse = []
        for _ in range(100):  # one draw = one fixed set applied to every fold
            pred = np.full(len(y), np.nan)
            for tr, te in models.loyo_folds(years):
                year = int(years[te][0])
                alpha_fold = fold_alpha[k][year]
                chosen = [int(c) for c in rng.choice(n_pairs, size=k, replace=False)]
                cols = design._columns(chosen, n_pairs, n_bg)
                model = models.RidgeModel(alpha_fold).fit(x[tr][:, cols], y[tr])
                pred[te] = model.predict(x[te][:, cols])
            draw_rmse.append(models.rmse(y, pred))
        rows.append({"k": k, "method": "random", "rmse": float(np.mean(draw_rmse)),
                     "mae": np.nan, "r2": np.nan, "spearman": np.nan,
                     "kendall": np.nan, "tp": np.nan, "fp": np.nan, "fn": np.nan,
                     "precision": np.nan, "recall": np.nan, "f1": np.nan})
    # exhaustive check at k=3
    ex = design.evaluate_strategy(x, y, years, 3, n_pairs, n_bg, method="exhaustive")
    rows.append({"k": 3, "method": "exhaustive", **ex["metrics"]})
    metrics = pd.DataFrame(rows)
    metrics.to_csv(config.RESULTS / "q3_metrics.csv", index=False)
    sel = pd.DataFrame(selections)
    sel.to_csv(config.RESULTS / "q3_selection.csv", index=False)
    pred = pd.DataFrame({"year": [k[0] for k in sorted(mats)],
                         "phase": [k[1] for k in sorted(mats)], "s_true": y, **preds})
    pred.to_csv(config.RESULTS / "q3_predictions.csv", index=False)
    # priority ranking from the k=9 selections
    pri = (sel[sel["k"] == 9].groupby(["pair", "pair_label"])
           .agg(folds_selected=("fold_year", "nunique"),
                mean_gain=("marginal_gain", "mean")).reset_index()
           .sort_values(["folds_selected", "mean_gain"], ascending=False))
    pri["rank"] = np.arange(1, len(pri) + 1)
    pri.to_csv(config.RESULTS / "q3_priority.csv", index=False)
    return metrics, pred, sel, pri


def bootstrap_q3(pred: pd.DataFrame, k: int, n_boot: int = 2000, seed: int = 0) -> dict:
    """Paired bootstrap of RMSE(k) - RMSE(0), under two resampling schemes.

    ``phase`` treats the 59 phases as independent, which is what the first version
    of this analysis did. ``year`` resamples the seven year blocks with
    replacement instead: phases inside a year share a season and a community
    state, so the independent scheme understates the uncertainty.

    Both draw the *same phases for both arms* (paired), so the comparison is
    within-phase and the between-phase variance cancels as far as possible.
    """
    rng = np.random.default_rng(seed)
    truth = pred["s_true"].to_numpy()
    e0 = (truth - pred["k0"].to_numpy()) ** 2
    ek = (truth - pred[f"k{k}"].to_numpy()) ** 2
    n = len(e0)
    years = pred["year"].to_numpy()
    blocks = [np.where(years == year)[0] for year in np.unique(years)]

    phase_gains = np.empty(n_boot)
    year_gains = np.empty(n_boot)
    for b in range(n_boot):
        idx = rng.integers(0, n, n)
        phase_gains[b] = np.sqrt(ek[idx].mean()) - np.sqrt(e0[idx].mean())
    for b in range(n_boot):
        pick = rng.integers(0, len(blocks), len(blocks))
        idx = np.concatenate([blocks[i] for i in pick])
        year_gains[b] = np.sqrt(ek[idx].mean()) - np.sqrt(e0[idx].mean())

    def summarise(gains: np.ndarray) -> dict:
        return {"delta_rmse": float(gains.mean()),
                "ci_low": float(np.quantile(gains, 0.025)),
                "ci_high": float(np.quantile(gains, 0.975)),
                "share_improved": float((gains < 0).mean())}

    phase = summarise(phase_gains)
    year = summarise(year_gains)
    return {"k": k, **phase,
            "year_delta_rmse": year["delta_rmse"],
            "year_ci_low": year["ci_low"],
            "year_ci_high": year["ci_high"],
            "year_share_improved": year["share_improved"]}


def main() -> int:
    """Run every stage in order and write results/ plus figures/."""
    config.ensure_dirs()
    d1, d3, d4 = io_fred.read_d1(), io_fred.read_d3(), io_fred.read_d4()
    contract = io_fred.check_d1(d1)
    log(f"data contract: {contract}")

    mats = matrices.build_matrices(d1)
    flux_mats = matrices.build_flux_matrices(d1)
    d2 = io_fred.read_d2()
    d2_err = max(float(np.abs(mats[k] - d2[k].T).max()) for k in mats if k in d2)
    log(f"D2 transpose cross-check: max |diff| = {d2_err:.2e}")

    table = build_phase_table(d1, mats, flux_mats, d3, d4)
    table.to_csv(config.RESULTS / "phases.csv", index=False)
    log(f"phase table: {len(table)} rows, s(A) in [{table['s_A'].min():.4f}, {table['s_A'].max():.4f}]")
    log(f"reference match: s(A) {table['abs_err_s'].max():.2e}, LWmax {table['abs_err_lwmax'].max():.2e}, "
        f"LWmax-3 {table['abs_err_lwmax3'].max():.2e}")

    # Q1.1 edge list
    matrices.matrices_to_frame(mats).to_csv(config.RESULTS / "edges_long.csv", index=False)
    typology = q1_change_typology(mats, flux_mats, matrices.phases_with_missing_flux(d1))
    typology.to_csv(config.RESULTS / "q1_change_typology.csv", index=False)
    log(f"Q1 change typology: {len(typology)} consecutive pairs, "
        f"links +/- {int(typology['links_added'].sum())}/{int(typology['links_removed'].sum())}")
    assoc = q1_associations(table)
    assoc.to_csv(config.RESULTS / "q1_associations.csv", index=False)
    log("Q1 associations:\n" + assoc[["aggregate", "spearman", "p_perm"]].to_string(index=False))
    by_year = q1_by_year(table)
    by_year.to_csv(config.RESULTS / "q1_by_year.csv", index=False)
    log("Q1 s(A) by year:\n" + by_year[["year", "n_phases", "mean_s_A", "median_s_A"]].to_string(index=False))

    y = table["s_A"].to_numpy()
    years = table["year"].to_numpy()
    q2_out, feats = q2(d1, mats, y, years)
    log("Q2 metrics: " + json.dumps({k: {kk: round(vv, 4) for kk, vv in v.items() if isinstance(vv, float)}
                                     for k, v in q2_out["metrics"].items() if k != "fold_history"}, indent=0))

    q3m, q3pred, q3sel, q3pri = q3(d1, mats, y, years, matrices.biomass_matrix(d3))
    log("Q3 metrics:\n" + q3m[["k", "method", "rmse", "r2", "spearman", "f1"]].to_string(index=False))
    ks_boot = sorted(int(k) for k in q3m.loc[q3m["method"] == "greedy", "k"].unique() if k > 0)
    boots = [bootstrap_q3(q3pred, k) for k in ks_boot]
    (config.RESULTS / "q3_bootstrap.json").write_text(json.dumps(boots, indent=2), encoding="utf-8")
    log("Q3 bootstrap: " + json.dumps([{k: round(v, 5) if isinstance(v, float) else v
                                       for k, v in b.items()} for b in boots]))

    summary = {
        "data_contract": contract,
        "d2_transpose_max_abs_err": d2_err,
        "reference_max_abs_err": {
            "s_A": float(table["abs_err_s"].max()),
            "lwmax": float(table["abs_err_lwmax"].max()),
            "lwmax3": float(table["abs_err_lwmax3"].max()),
        },
        "s_A_range": [float(table["s_A"].min()), float(table["s_A"].max())],
        "q1_associations": assoc.to_dict(orient="records"),
        "q1_by_year": by_year.to_dict(orient="records"),
        "q1_change_typology": {"n_pairs": int(len(typology)),
                                "links_added": int(typology["links_added"].sum()),
                                "links_removed": int(typology["links_removed"].sum()),
                                "median_flux_rank_corr": float(typology["flux_allocation_spearman"].median())},
        "q2_metrics": {k: {kk: vv for kk, vv in v.items() if kk != "fold_history"}
                       for k, v in q2_out["metrics"].items()},
        "q2_single": q2_out["single"].to_dict(orient="records"),
        "q2_by_year": q2_out["by_year"].to_dict(orient="records"),
        "q3_metrics": q3m.to_dict(orient="records"),
        "q3_bootstrap": boots,
    }
    (config.RESULTS / "q2_metrics.json").write_text(
        json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "fold_history"}
                    for k, v in q2_out["metrics"].items()}, indent=2, default=float), encoding="utf-8")
    (config.RESULTS / "summary.json").write_text(json.dumps(summary, indent=2, default=float), encoding="utf-8")

    # figures (optional)
    made = []
    try:
        keys = sorted(mats)
        idx_max = int(np.argmax(y))
        made.append(figures.network_panels(
            mats, [keys[0], keys[idx_max]],
            [f"1987 phase 1  (s = {y[0]:.4f} d$^{{-1}}$)",
             f"{keys[idx_max][0]} phase {keys[idx_max][1]}  (s = {y[idx_max]:.4f} d$^{{-1}}$)"]))
        made.append(figures.sa_trajectory(table))
        made.append(figures.totals_vs_sa(table, assoc))
        rho_sp = models.spearman(table["s_A"], table["rho_crit"])
        made.append(figures.reactivity_vs_sa(table, rho_sp))
        made.append(figures.loops_vs_sa(table))
        made.append(figures.q2_importance(q2_out["importance"], q2_out["single"]))
        made.append(figures.q2_predictions(q2_out["predictions"]))
        made.append(figures.q3_error_curve(q3m, 0, 9))
        # the full candidate list, so relationships that are never selected show
        # up as zeros instead of silently disappearing from the figure
        all_labels = [f"{config.GUILD_SHORT[i]}-{config.GUILD_SHORT[j]} ({i+1}->{j+1})"
                      for i, j in design.candidate_pairs(d1)]
        made.append(figures.q3_selection(q3sel, all_pairs=all_labels))
        made.append(figures.q1_change_typology_plot(typology))
        made.append(figures.q3_priority_stability(q3sel))
        made.append(figures.by_year_panel(by_year, q2_out["by_year"]))
        made.append(figures.bootstrap_intervals(boots))
        figures.write_print_size_report(config.FIGURES / "print_sizes.csv")
        log(f"figures written: {len(made)}; " + figures.print_size_summary())
    except Exception as exc:  # noqa: BLE001
        log(f"figure step skipped: {type(exc).__name__}: {exc}")

    # handoff registry
    registry = [
        {"number": "P1.2 s(A) per phase", "script": "src/foodweb/run_all.py:build_phase_table",
         "output": "results/phases.csv", "column": "s_A"},
        {"number": "published cross-check", "script": "tests/test_reference.py",
         "output": "results/summary.json", "column": "reference_max_abs_err"},
        {"number": "P1.2 association tests", "script": "src/foodweb/run_all.py:q1_associations",
         "output": "results/q1_associations.csv", "column": "spearman,p_perm"},
        {"number": "P1.3 reactivity", "script": "src/foodweb/stability.py",
         "output": "results/phases.csv", "column": "rho_crit"},
        {"number": "P2 predictions and errors", "script": "src/foodweb/run_all.py:q2",
         "output": "results/q2_metrics.json / q2_loyo_predictions.csv", "column": "-"},
        {"number": "P2 feature importance", "script": "src/foodweb/run_all.py:q2",
         "output": "results/q2_importance.csv / q2_single.csv", "column": "delta_r2,r2_single"},
        {"number": "P2 error by year", "script": "src/foodweb/run_all.py:q2",
         "output": "results/q2_by_year.csv", "column": "rmse_A,rmse_B,r2_B"},
        {"number": "P1 s(A) by year", "script": "src/foodweb/run_all.py:q1_by_year",
         "output": "results/q1_by_year.csv", "column": "mean_s_A,share_of_variance"},
        {"number": "P3 error versus k", "script": "src/foodweb/run_all.py:q3",
         "output": "results/q3_metrics.csv", "column": "rmse"},
        {"number": "P3 selected sets and priority", "script": "src/foodweb/run_all.py:q3",
         "output": "results/q3_selection.csv / q3_priority.csv", "column": "-"},
        {"number": "P3 significance", "script": "src/foodweb/run_all.py:bootstrap_q3",
         "output": "results/q3_bootstrap.json",
         "column": "delta_rmse,ci_low,ci_high,year_ci_low,year_ci_high"},
    ]
    pd.DataFrame(registry).to_csv(config.RESULTS / "registry.csv", index=False)

    data_map = {
        "fig_01": "results/edges_long.csv",
        "fig_02": "results/phases.csv",
        "fig_03": "results/phases.csv|q1_associations.csv",
        "fig_04": "results/phases.csv",
        "fig_05": "results/phases.csv",
        "fig_06": "results/q2_importance.csv|q2_single.csv",
        "fig_07": "results/q2_loyo_predictions.csv",
        "fig_08": "results/q3_metrics.csv",
        "fig_09": "results/q3_selection.csv",
        "fig_10": "results/q1_change_typology.csv",
        "fig_11": "results/q3_selection.csv",
        "fig_12": "results/q1_by_year.csv|q2_by_year.csv",
        "fig_13": "results/q3_bootstrap.json",
    }
    manifest = [{"file": Path(p).name, "source": "src/foodweb/figures.py",
                 "vector": Path(p).with_suffix(".pdf").name,
                 "data": next((v for k, v in data_map.items() if Path(p).name.startswith(k)), "")}
                for p in made]
    (config.FIGURES / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    log(f"done in {time.time() - T0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
