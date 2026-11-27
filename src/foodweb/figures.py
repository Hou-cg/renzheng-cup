"""Figure generation. Matplotlib is imported lazily so that every number can be
produced on a machine without a plotting stack.
"""

from __future__ import annotations

import numpy as np

from . import config

PALETTE = {
    "neg": "#c0392b",
    "pos": "#2471a3",
    "accent": "#e67e22",
    "grey": "#7f8c8d",
    "year": ["#1f4e79", "#2e75b6", "#5b9bd5", "#a5c9e8", "#c55a11", "#e8a33d", "#7f6000"],
}


def _plt():
    """Import matplotlib lazily and apply the shared figure style."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "figure.dpi": 120,
        "savefig.dpi": 300,
        "font.size": 9,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "grid.linewidth": 0.6,
    })
    return plt


def _save(fig, name: str) -> str:
    """Save a figure at 300 dpi into figures/ and return its path."""
    config.ensure_dirs()
    path = config.FIGURES / name
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    import matplotlib.pyplot as plt

    plt.close(fig)
    return str(path)


def network_panels(mats, keys, labels, name="fig_01_network_two_phases.png"):
    """Two circular food-web diagrams with signed, weighted edges."""
    plt = _plt()
    n = config.N_GUILD
    angles = np.linspace(np.pi / 2, np.pi / 2 - 2 * np.pi, n, endpoint=False)
    pos = {i: (np.cos(a), np.sin(a)) for i, a in enumerate(angles)}
    lab = {i: (1.14 * np.cos(a), 1.14 * np.sin(a)) for i, a in enumerate(angles)}

    fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.9))
    for ax, key, label in zip(axes, keys, labels):
        a = mats[key]
        vmax = max(1e-9, max(abs(a[i, j]) for i in range(n) for j in range(n)))
        for i in range(n):
            for j in range(n):
                if i == j or a[i, j] == 0:
                    continue
                x0, y0 = pos[i]
                x1, y1 = pos[j]
                color = PALETTE["neg"] if a[i, j] < 0 else PALETTE["pos"]

                rad = 0.26 if j > i else -0.26
                ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                            arrowprops=dict(arrowstyle="-|>", color=color,
                                            lw=0.35 + 4.0 * np.sqrt(abs(a[i, j]) / vmax),
                                            alpha=0.40 + 0.45 * np.sqrt(abs(a[i, j]) / vmax),
                                            linestyle="-" if a[i, j] < 0 else (0, (4, 2)),
                                            shrinkA=8, shrinkB=8,
                                            connectionstyle=f"arc3,rad={rad}"))
        for i in range(n):
            x, y = pos[i]
            ax.scatter([x], [y], s=150, color="white", edgecolor="#2c3e50", zorder=4, linewidth=0.9)
            ax.text(*lab[i], config.GUILD_SHORT[i], ha="center", va="center", fontsize=8.5,
                    zorder=5, color="#1b2631",
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))
        ax.set_xlim(-1.35, 1.35)
        ax.set_ylim(-1.35, 1.35)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.set_title(label, fontsize=9.5)
    fig.text(0.5, 0.015,
             "red solid: negative effect (predator suppresses prey)    "
             "blue dashed: positive effect (prey supports predator)\n"
             "width uses sqrt(|a$_{ij}$|) on one common scale, so the 10-40x smaller "
             "positive strengths stay visible",
             ha="center", fontsize=7.4, color=PALETTE["grey"])
    return _save(fig, name)


def sa_trajectory(table, name="fig_02_sA_trajectory.png"):
    """s(A) across the 59 phases, shaded by year, with both extremes annotated."""
    plt = _plt()
    fig, ax = plt.subplots(figsize=(7.6, 3.4))
    x = np.arange(len(table))
    ax.plot(x, table["s_A"], color="#1f4e79", lw=1.2, marker="o", ms=3.2)
    starts = table.groupby("year").head(1).index.to_numpy()
    for i, year in enumerate(table["year"].unique()):
        ax.axvspan(starts[i] - 0.5, (len(table) if i == len(starts) - 1 else starts[i + 1]) - 0.5,
                   color=PALETTE["year"][i % 7], alpha=0.07)
        ax.text(starts[i] + 0.2, table["s_A"].max() * 1.01, str(year), fontsize=7.5,
                color=PALETTE["grey"])
    imax = int(np.argmax(table["s_A"]))
    ax.annotate(f"max {table['s_A'].iloc[imax]:.4f}\n({int(table['year'].iloc[imax])}-{int(table['phase'].iloc[imax])})",
                xy=(imax, table.loc[imax, "s_A"]), xytext=(imax - 12, table["s_A"].max() * 0.86),
                fontsize=7.5, arrowprops=dict(arrowstyle="->", color=PALETTE["accent"], lw=0.8),
                color=PALETTE["accent"])
    imin = int(np.argmin(table["s_A"]))
    ax.annotate(f"min {table['s_A'].iloc[imin]:.4f} ({int(table['year'].iloc[imin])}-{int(table['phase'].iloc[imin])})",
                xy=(imin, table.loc[imin, "s_A"]), xytext=(imin + 2, table["s_A"].min() * 1.9),
                fontsize=7.5, arrowprops=dict(arrowstyle="->", color="#117a65", lw=0.8),
                color="#117a65")
    ax.set_xlabel("seasonal phase (chronological, 59 phases)")
    ax.set_ylabel("s(A)  [1/d]")
    ax.set_title("Critical self-regulation by seasonal phase")
    return _save(fig, name)


def totals_vs_sa(table, assoc, name="fig_03_totals_vs_sA.png"):
    """s(A) against three aggregate descriptors; the extreme phases are labelled."""
    plt = _plt()
    panels = [
        ("total_biomass", "Total biomass [mgC m$^{-2}$]", "a"),
        ("total_flux", "Total carbon flux [mgC m$^{-2}$ d$^{-1}$]", "b"),
        ("max_abs_a", "max |a$_{ij}$| [1/d]", "c"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(10.4, 3.2))
    for ax, (col, xlabel, letter) in zip(axes, panels):
        sub = table.dropna(subset=[col])
        ax.scatter(sub[col], sub["s_A"], s=16, color="#34495e", alpha=0.75, linewidths=0)
        rho = assoc.loc[assoc["aggregate"] == col, "spearman"].iloc[0]
        ax.set_xlabel(xlabel)
        ax.set_ylabel("s(A)  [1/d]")
        ax.set_title(f"({letter}) Spearman rho = {rho:+.2f}", fontsize=9)
        worst = sub.assign(resid=sub["s_A"] - sub["s_A"].mean()).reindex(
            sub["s_A"].sub(sub["s_A"].mean()).abs().sort_values().index[-2:])
        ax.scatter(worst[col], worst["s_A"], s=42, facecolor="none",
                   edgecolor=PALETTE["accent"], linewidth=1.1, zorder=3)
        for _, row in worst.iterrows():
            ax.annotate(f"{int(row['year'])}-{int(row['phase'])}",
                        xy=(row[col], row["s_A"]), xytext=(4, 5),
                        textcoords="offset points", fontsize=6.5, color=PALETTE["accent"])
    fig.suptitle("Aggregate quantities do not determine s(A)", fontsize=10, y=1.02)
    return _save(fig, name)


def reactivity_vs_sa(table, rho_spearman, name="fig_04_reactivity_vs_sA.png"):
    """Reactivity at d = s(A) against s(A), plus the induced rank comparison."""
    plt = _plt()
    fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.3))
    ax = axes[0]
    ax.scatter(table["s_A"], table["rho_crit"], s=16, color="#6c3483", alpha=0.8, linewidths=0)
    ax.set_xlabel("s(A)  [1/d]")
    ax.set_ylabel("reactivity at d = s(A)  [1/d]")
    ax.set_title(f"(a) Spearman rho = {rho_spearman:+.2f}", fontsize=9)
    ax = axes[1]
    rank_s = table["s_A"].rank()
    rank_r = table["rho_crit"].rank()
    ax.scatter(rank_s, rank_r, s=16, color=PALETTE["accent"], alpha=0.8, linewidths=0)
    ax.plot([0, 60], [0, 60], color=PALETTE["grey"], lw=0.8, ls="--")
    ax.set_xlabel("rank by s(A)")
    ax.set_ylabel("rank by reactivity")
    ax.set_title("(b) phase ranking", fontsize=9)
    return _save(fig, name)


def loops_vs_sa(table, name="fig_05_loops_vs_sA.png"):
    """Dominant three-species loop weight against s(A)."""
    plt = _plt()
    fig, ax = plt.subplots(figsize=(4.6, 3.4))
    ax.scatter(table["lwmax3"], table["s_A"], s=16, color="#117a65", alpha=0.85, linewidths=0)
    ax.set_xlabel("LWmax-3  [1/d]")
    ax.set_ylabel("s(A)  [1/d]")
    ax.set_title("Dominant three-species loop tracks s(A)")
    return _save(fig, name)


def q2_importance(imp, name="fig_06_q2_feature_importance.png"):
    """Drop-one LOYO R2 loss for each feature of both designs."""
    plt = _plt()
    fig, ax = plt.subplots(figsize=(7.4, 3.4))
    feats = list(dict.fromkeys(imp["feature"]))
    y = np.arange(len(feats))
    for offset, approach, color in ((-0.2, "A", "#c0392b"), (0.2, "B", "#2471a3")):
        vals = [imp[(imp["approach"] == approach) & (imp["feature"] == f)]["delta_r2"].mean()
                for f in feats]
        ax.barh(y + offset, vals, height=0.38, color=color, label=f"Approach {approach}")
    ax.set_yticks(y)
    ax.set_yticklabels(feats, fontsize=8)
    ax.set_xlabel("drop-one change in LOYO R$^2$ (loss when removed)")
    ax.legend(frameon=False, fontsize=8)
    ax.set_title("Which of the six features carries the signal")
    return _save(fig, name)


def q2_predictions(pred, name="fig_07_q2_pred_vs_true.png"):
    """LOYO predictions against the full-matrix target, with RMSE and R2 per panel."""
    plt = _plt()
    fig, axes = plt.subplots(1, 3, figsize=(9.6, 3.2), sharex=True, sharey=True)
    cols = [("pred_mean", "mean baseline", PALETTE["grey"], "a"),
            ("pred_A", "Approach A", "#c0392b", "b"),
            ("pred_B", "Approach B", "#2471a3", "c")]
    lo, hi = pred["s_true"].min(), pred["s_true"].max()
    for ax, (col, label, color, letter) in zip(axes, cols):
        ax.scatter(pred["s_true"], pred[col], s=16, color=color, alpha=0.85, linewidths=0)
        ax.plot([lo, hi], [lo, hi], ls="--", lw=0.8, color=PALETTE["grey"])
        err = pred[col].to_numpy() - pred["s_true"].to_numpy()
        ss_tot = ((pred["s_true"] - pred["s_true"].mean()) ** 2).sum()
        ax.text(0.04, 0.96,
                f"RMSE {np.sqrt((err ** 2).mean()):.5f}\n$R^2$ {1 - (err ** 2).sum() / ss_tot:+.3f}",
                transform=ax.transAxes, va="top", fontsize=7.2, color=color)
        ax.set_title(f"({letter}) {label}", fontsize=9)
        ax.set_xlabel("true s(A)  [1/d]")
    axes[0].set_ylabel("LOYO prediction")
    return _save(fig, name)


def q3_error_curve(metrics, name="fig_08_q3_error_vs_k.png"):
    """LOYO error as a function of the survey budget, with both baselines."""
    plt = _plt()
    fig, ax = plt.subplots(figsize=(4.8, 3.4))
    for method, color, marker, label in (
        ("greedy", "#1f4e79", "o", "selected set"),
        ("random", PALETTE["grey"], "s", "random set (mean of 100)"),
    ):
        sub = metrics[metrics["method"] == method].sort_values("k")
        if sub.empty:
            continue
        ax.plot(sub["k"], sub["rmse"], marker=marker, color=color, lw=1.3, label=label)
    k0 = metrics[(metrics["method"] == "greedy") & (metrics["k"] == 0)]
    if not k0.empty:
        ax.axhline(float(k0["rmse"].iloc[0]), ls="--", lw=0.9, color=PALETTE["neg"],
                   label="k = 0 baseline")
        base = float(k0["rmse"].iloc[0])
        for k in (6, 9):
            row = metrics[(metrics["method"] == "greedy") & (metrics["k"] == k)]
            if row.empty:
                continue
            value = float(row["rmse"].iloc[0])
            ax.annotate(f"{(value / base - 1) * 100:+.0f}%", xy=(k, value), xytext=(6, -12),
                        textcoords="offset points", fontsize=7.6, color="#1f4e79")
    ax.set_xticks([0, 3, 6, 9])
    ax.set_xlabel("survey items k")
    ax.set_ylabel("LOYO RMSE of s(A)  [1/d]")
    ax.legend(frameon=False, fontsize=8)
    ax.set_title("Value of survey information")
    return _save(fig, name)


def q1_change_typology_plot(typology, name="fig_10_change_typology.png"):
    """Three layers of change between consecutive phases of the same year."""
    plt = _plt()
    fig, axes = plt.subplots(1, 3, figsize=(11.2, 3.3))
    fig.subplots_adjust(wspace=0.42)
    x = np.arange(len(typology))

    ax = axes[0]
    ax.bar(x, typology["links_added"], width=0.8, color=PALETTE["pos"], label="links added")
    ax.bar(x, -typology["links_removed"], width=0.8, color=PALETTE["neg"], label="links removed")
    ax.axhline(0, color="#2c3e50", lw=0.6)
    ax.set_xlabel("consecutive phase pairs (52)")
    ax.set_ylabel("edge changes")
    ax.legend(frameon=False, fontsize=7.5, loc="lower left")
    ax.set_title(f"(a) topology: +{int(typology['links_added'].sum())} / "
                 f"-{int(typology['links_removed'].sum())}", fontsize=9)

    ax = axes[1]
    vals = typology["flux_allocation_spearman"].dropna()
    ax.hist(vals, bins=14, color="#117a65", alpha=0.85, edgecolor="white", linewidth=0.5)
    med = float(vals.median())
    ax.axvline(med, color=PALETTE["accent"], lw=1.1, ls="--")
    ax.annotate(f"median {med:.2f}", xy=(med, ax.get_ylim()[1] * 0.85), xytext=(4, 0),
                textcoords="offset points", fontsize=7.5, color=PALETTE["accent"])
    ax.set_xlabel("rank correlation of flux allocation")
    ax.set_ylabel("phase pairs")
    ax.set_title("(b) carbon-flux allocation", fontsize=9)

    ax = axes[2]
    ax.plot(x, typology["mean_abs_delta_a"], color="#6c3483", lw=1.0, marker="o", ms=2.5)
    imax = int(np.argmax(typology["mean_abs_delta_a"].to_numpy()))
    ax.annotate(f"max {typology['mean_abs_delta_a'].iloc[imax]:.3f}",
                xy=(imax, typology["mean_abs_delta_a"].iloc[imax]), xytext=(-78, -22),
                textcoords="offset points", fontsize=7.5, color="#6c3483",
                arrowprops=dict(arrowstyle="->", color="#6c3483", lw=0.7))
    ax.set_xlabel("consecutive phase pairs (52)")
    ax.set_ylabel("mean |Δa$_{ij}$|  [1/d]")
    ax.set_title("(c) strength magnitudes", fontsize=9)
    fig.suptitle("What changes between phases: topology, allocation, magnitude", fontsize=10, y=1.03)
    return _save(fig, name)


def q3_priority_stability(selection, name="fig_11_selection_stability.png"):
    """Which relationships survive the seven leave-one-year-out folds."""
    plt = _plt()
    folds = sorted(selection["fold_year"].unique())
    ks = [6, 9]
    fig, axes = plt.subplots(1, len(ks), figsize=(10.2, 5.4), sharey=False)
    fig.subplots_adjust(wspace=0.55)
    for ax, k in zip(axes, ks):
        sub = selection[selection["k"] == k]
        counts = sub.groupby("pair_label")["fold_year"].nunique().sort_values(ascending=False)
        labels = list(counts.index)
        mat = np.zeros((len(labels), len(folds)))
        for i, label in enumerate(labels):
            for j, fold in enumerate(folds):
                hit = sub[(sub["pair_label"] == label) & (sub["fold_year"] == fold)]
                mat[i, j] = 1.0 if len(hit) else 0.0
        im = ax.imshow(mat, aspect="auto", cmap="Blues", vmin=0, vmax=1)
        ax.set_xticks(range(len(folds)))
        ax.set_xticklabels(folds, fontsize=7.5)
        ax.set_yticks(range(len(labels)))
        ax.set_yticklabels(labels, fontsize=6.8)
        if k != ks[0]:
            ax.yaxis.tick_right()
        ax.set_xlabel("held-out year")
        ax.set_title(f"k = {k}", fontsize=9)
    cbar = fig.colorbar(im, ax=axes, shrink=0.55, ticks=[0, 1], pad=0.12)
    cbar.ax.set_yticklabels(["not selected", "selected"], fontsize=7)
    fig.suptitle("Fold-to-fold stability of the surveyed relationship set", fontsize=10, y=0.98)
    return _save(fig, name)


def q3_selection(sel, name="fig_09_q3_selection_heatmap.png"):
    """Selection frequency of each candidate relationship across k = 3, 6, 9."""
    plt = _plt()
    pairs = sorted(sel["pair_label"].unique())
    ks = sorted(sel["k"].unique())
    mat = np.zeros((len(pairs), len(ks)))
    for j, k in enumerate(ks):
        counts = sel[sel["k"] == k]["pair_label"].value_counts()
        for i, p in enumerate(pairs):
            mat[i, j] = counts.get(p, 0)
    fig, ax = plt.subplots(figsize=(4.2, 5.2))
    im = ax.imshow(mat, aspect="auto", cmap="YlGnBu", vmin=0, vmax=max(1, mat.max()))
    ax.set_xticks(range(len(ks)))
    ax.set_xticklabels([f"k={k}" for k in ks])
    ax.set_yticks(range(len(pairs)))
    ax.set_yticklabels(pairs, fontsize=7)
    ax.set_title("How often a relationship is selected\nacross the seven folds", fontsize=9)
    fig.colorbar(im, ax=ax, shrink=0.7, label="folds selected")
    return _save(fig, name)
