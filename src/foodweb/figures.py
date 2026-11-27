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
    """Save a figure at 300 dpi plus a vector PDF, and record its print size.

    The PDF is for LaTeX or any print pipeline that wants vectors; Word users
    take the PNG. Both are written next to each other with the same stem.
    """
    config.ensure_dirs()
    path = config.FIGURES / name
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    # The PDF backend stamps every file with a creation date, which makes two
    # runs seconds apart differ byte for byte. Dropping the timestamps keeps the
    # vector output reproducible, so the committed figures never show up as
    # spurious diffs.
    fig.savefig(path.with_suffix(".pdf"), bbox_inches="tight", facecolor="white",
                metadata={"CreationDate": None, "ModDate": None})
    _record_print_size(fig, name)
    import matplotlib.pyplot as plt

    plt.close(fig)
    return str(path)


# Minimum legible point size once the figure is placed on the page.
MIN_PRINT_PT = 8.0
# A4 (21.0 cm) minus the template's 3.17 cm margins on both sides.
FULL_WIDTH_CM = 14.66
HALF_WIDTH_CM = 7.1
_PRINT_ROWS: list[dict] = []


def _record_print_size(fig, name: str) -> None:
    """Log the effective point size after scaling the figure to page width.

    A figure drawn 30 cm wide and then placed at 15 cm has all its text halved,
    so a 9 pt label prints at 4.5 pt. This check makes that failure visible in
    the pipeline output instead of only in the printed page.
    """
    import matplotlib.pyplot as plt

    width_in = float(fig.get_size_inches()[0])
    base_pt = float(plt.rcParams["font.size"])
    width_cm = width_in * 2.54
    pt_full = base_pt * FULL_WIDTH_CM / width_cm
    _PRINT_ROWS.append({
        "figure": name,
        "width_cm": round(width_cm, 1),
        "base_pt": base_pt,
        "pt_at_page_width": round(pt_full, 1),
        "pt_at_half_width": round(base_pt * HALF_WIDTH_CM / width_cm, 1),
        "status": "ok" if pt_full >= MIN_PRINT_PT else "too small",
    })


def write_print_size_report(path) -> str:
    """Write the per-figure print-size table collected during the run."""
    import csv

    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["figure", "width_cm", "base_pt",
                                                "pt_at_page_width", "pt_at_half_width",
                                                "status"])
        writer.writeheader()
        writer.writerows(_PRINT_ROWS)
    return str(path)


def print_size_summary() -> str:
    """One-line verdict over every figure drawn in this process."""
    bad = [r for r in _PRINT_ROWS if r["status"] != "ok"]
    if not _PRINT_ROWS:
        return "no figures recorded"
    if not bad:
        return f"all {len(_PRINT_ROWS)} figures stay >= {MIN_PRINT_PT:.0f} pt at {FULL_WIDTH_CM:.1f} cm"
    worst = min(bad, key=lambda r: r["pt_at_page_width"])
    return (f"{len(bad)} of {len(_PRINT_ROWS)} figures print below {MIN_PRINT_PT:.0f} pt at "
            f"{FULL_WIDTH_CM:.1f} cm (worst: {worst['figure']} at "
            f"{worst['pt_at_page_width']} pt)")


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
             "red solid: a$_{ij}$ < 0, predator suppresses prey    "
             "blue dashed: a$_{ji}$ > 0, prey supports predator\n"
             "arrow width proportional to $\\sqrt{|a_{ij}|}$ on one common scale, so the "
             "10-40x smaller positive strengths stay visible;  all strengths in d$^{-1}$",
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
        # mark the actual extremes of s(A): the most fragile and the most stable
        # phase. Anything else invites the caption/data mismatch this replaces.
        marks = sub.reindex([sub["s_A"].idxmax(), sub["s_A"].idxmin()])
        ax.scatter(marks[col], marks["s_A"], s=44, facecolor="none",
                   edgecolor=PALETTE["accent"], linewidth=1.1, zorder=3)
        for _, row in marks.iterrows():
            ax.annotate(f"{int(row['year'])}-{int(row['phase'])}",
                        xy=(row[col], row["s_A"]), xytext=(4, 5),
                        textcoords="offset points", fontsize=6.5, color=PALETTE["accent"])
    n_flux = int(table["total_flux"].notna().sum())
    fig.suptitle("Aggregate quantities do not determine s(A)", fontsize=10, y=1.03)
    fig.text(0.5, -0.06,
             f"circled: the least stable (1990-2) and most stable (1991-9) phase.  "
             f"Panel (b) uses {n_flux} of 59 phases: 1993-2 has one missing D1 flux record and is "
             "excluded from total-flux comparisons, as the problem statement requires.",
             ha="center", fontsize=6.8, color=PALETTE["grey"])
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


def q2_importance(imp, single=None, name="fig_06_q2_feature_importance.png"):
    """What each design really uses: drop-one loss, one-feature accuracy, and the
    accuracy that is left once the two loop features are removed.

    The drop-one panel alone is easy to misread when the six features are
    collinear: removing one feature barely moves R2 because the others absorb it.
    Panel (c) is the honest counterweight -- it asks how far a single statistic
    gets on its own.
    """
    plt = _plt()
    cols = [("A", "#c0392b", "a"), ("B", "#2471a3", "b")]
    fig, axes = plt.subplots(1, 3, figsize=(11.8, 3.6))
    fig.subplots_adjust(wspace=0.62)

    for ax, (approach, color, letter) in zip(axes[:2], cols):
        sub = imp[imp["approach"] == approach].sort_values("delta_r2")
        y = np.arange(len(sub))
        ax.barh(y, sub["delta_r2"], height=0.62, color=color)
        ax.axvline(0, color="#2c3e50", lw=0.7)
        ax.set_yticks(y)
        ax.set_yticklabels(sub["feature"], fontsize=7.5)
        ax.set_xlabel("change in LOYO R$^2$ when removed\n(negative = removing it helps)", fontsize=7.4)
        ax.set_title(f"({letter}) Approach {approach}: drop-one", fontsize=9)

    ax = axes[2]
    if single is not None:
        sub = single.sort_values("r2_single")
        y = np.arange(len(sub))
        colors = []
        for a, f in zip(sub["approach"], sub["feature"]):
            colors.append(PALETTE["grey"] if "without" in str(f)
                          else ("#c0392b" if a == "A" else "#2471a3"))
        ax.barh(y, sub["r2_single"], height=0.62, color=colors)
        ax.axvline(0, color="#2c3e50", lw=0.7)
        ax.set_yticks(y)
        labels = list(sub["feature"])
        ax.set_yticklabels(labels, fontsize=6.8)
        for tick, a in zip(ax.get_yticklabels(), sub["approach"]):
            tick.set_color("#c0392b" if a == "A" else "#2471a3")
        ax.set_xlabel("LOYO R$^2$ of this feature used alone", fontsize=7.4)
        ax.set_title("(c) one-feature accuracy", fontsize=9)
        span = max(0.2, float(sub["r2_single"].max()))
        ax.set_xlim(min(-0.1, float(sub["r2_single"].min()) - 0.08), span * 1.28)
        for yi, val in enumerate(sub["r2_single"]):
            if val >= 0:
                ax.text(val + span * 0.03, yi, f"{val:+.2f}", va="center", ha="left",
                        fontsize=6, color="#2c3e50")
            else:
                ax.text(val - span * 0.03, yi, f"{val:+.2f}", va="center", ha="right",
                        fontsize=6, color="#2c3e50")
        from matplotlib.patches import Patch
        ax.legend(handles=[Patch(color="#c0392b", label="Approach A"),
                           Patch(color="#2471a3", label="Approach B"),
                           Patch(color=PALETTE["grey"], label="B without loops")],
                  frameon=False, fontsize=6.4, loc="lower right")
    fig.text(0.5, -0.10,
             "Removing one of six collinear features barely moves R$^2$ because the rest absorb it "
             "(panels a, b); panel (c) shows which single statistic actually carries the signal.",
             ha="center", fontsize=6.8, color=PALETTE["grey"])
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
    axes[0].set_ylabel("LOYO prediction of s(A)  [1/d]")
    return _save(fig, name)


def q3_error_curve(metrics, kmin=0, kmax=9, name="fig_08_q3_error_vs_k.png"):
    """LOYO error as a function of the survey budget, with both baselines.

    The whole budget axis k = 0..9 is drawn, because the prescribed points
    {0, 3, 6, 9} alone cannot show whether nine readings is a knee or just the
    largest budget tested.
    """
    plt = _plt()
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    for method, color, marker, label in (
        ("greedy", "#1f4e79", "o", "selected set"),
        ("random", PALETTE["grey"], "s", "random set (mean of 100)"),
    ):
        sub = metrics[(metrics["method"] == method) &
                      (metrics["k"] >= kmin) & (metrics["k"] <= kmax)].sort_values("k")
        if sub.empty:
            continue
        ax.plot(sub["k"], sub["rmse"], marker=marker, color=color, lw=1.3, label=label, ms=4)
    k0 = metrics[(metrics["method"] == "greedy") & (metrics["k"] == 0)]
    if not k0.empty:
        base = float(k0["rmse"].iloc[0])
        ax.axhline(base, ls="--", lw=0.9, color=PALETTE["neg"], label="k = 0 baseline")
        for k in (1, 2, 3, 4, 6, 9):
            row = metrics[(metrics["method"] == "greedy") & (metrics["k"] == k)]
            if row.empty:
                continue
            value = float(row["rmse"].iloc[0])
            ax.annotate(f"{(value / base - 1) * 100:+.0f}%", xy=(k, value),
                        xytext=(0, 9 if value > base else -15), textcoords="offset points",
                        fontsize=7.2, ha="center", color="#1f4e79", clip_on=False)
        # mark where the selected set first beats both baselines
        sub = metrics[(metrics["method"] == "greedy") & (metrics["k"] >= 1)].sort_values("k")
        rnd = metrics[metrics["method"] == "random"].set_index("k")["rmse"]
        beat = [int(k) for k, v in zip(sub["k"], sub["rmse"])
                if v < base and k in rnd.index and v < float(rnd.loc[k])]
        if beat:
            ax.axvline(min(beat), color="#117a65", lw=0.8, ls=":", zorder=0)
            ax.annotate(f"first budget that beats\nboth baselines: k = {min(beat)}",
                        xy=(min(beat), base), xytext=(10, -46),
                        textcoords="offset points", fontsize=6.6, color="#117a65")
    ax.set_xticks(range(kmin, kmax + 1))
    ax.set_xlabel("survey items k")
    ax.set_ylabel("LOYO RMSE of s(A)  [1/d]")
    ax.margins(y=0.16)
    ax.legend(frameon=False, fontsize=7.8, loc="upper right")
    ax.set_title("Value of survey information", fontsize=10)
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


def q3_selection(sel, all_pairs=None, ks=(3, 6, 9), name="fig_09_q3_selection_heatmap.png"):
    """Selection frequency of every candidate relationship across k = 3, 6, 9.

    ``all_pairs`` supplies the full 21-relationship candidate list. Without it the
    rows are inferred from the selection table, which silently drops the
    relationships that are never chosen -- exactly the ones a monitoring plan
    should tell you to skip. ``ks`` keeps the figure on the three prescribed
    budgets even though the underlying table covers the whole axis.
    """
    plt = _plt()
    pairs = sorted(set(all_pairs) if all_pairs is not None else set(sel["pair_label"]))
    ks = [k for k in ks if k in set(sel["k"])]
    mat = np.zeros((len(pairs), len(ks)))
    for j, k in enumerate(ks):
        counts = sel[sel["k"] == k]["pair_label"].value_counts()
        for i, p in enumerate(pairs):
            mat[i, j] = counts.get(p, 0)
    fig, ax = plt.subplots(figsize=(4.4, 6.0))
    im = ax.imshow(mat, aspect="auto", cmap="YlGnBu", vmin=0, vmax=len(sel["fold_year"].unique()))
    ax.set_xticks(range(len(ks)))
    ax.set_xticklabels([f"k={k}" for k in ks])
    ax.set_yticks(range(len(pairs)))
    ax.set_yticklabels(pairs, fontsize=6.6)
    for i in range(len(pairs)):
        for j in range(len(ks)):
            if mat[i, j] == 0:
                ax.text(j, i, "0", ha="center", va="center", fontsize=6,
                        color=PALETTE["grey"])
    ax.set_title("How often a relationship is selected\nacross the seven folds "
                 f"(all {len(pairs)} candidates)", fontsize=9)
    fig.colorbar(im, ax=ax, shrink=0.7, label="folds selected (of 7)")
    return _save(fig, name)


def bootstrap_intervals(boots, name="fig_13_bootstrap_intervals.png"):
    """95 % intervals for the survey gain, phase bootstrap versus year-block.

    The whole "not statistically significant" claim rests on these intervals, so
    plotting them is what makes the claim checkable. The year-block interval is
    the honest one: phases inside a year are not independent observations.
    """
    plt = _plt()
    ks = [int(b["k"]) for b in boots]
    fig, ax = plt.subplots(figsize=(5.4, 3.7))
    pos = np.arange(len(ks))
    for i, b in enumerate(boots):
        ax.plot([b["ci_low"], b["ci_high"]], [i + 0.16, i + 0.16], lw=1.0,
                color=PALETTE["grey"], solid_capstyle="butt")
        ax.plot([b["year_ci_low"], b["year_ci_high"]], [i - 0.16, i - 0.16], lw=2.6,
                color="#1f4e79", solid_capstyle="butt", alpha=0.9)
        ax.plot(b["delta_rmse"], i + 0.16, "o", ms=3.2, color=PALETTE["grey"])
        ax.plot(b["year_delta_rmse"], i - 0.16, "o", ms=3.6, color="#1f4e79")
    ax.axvline(0, color=PALETTE["neg"], ls="--", lw=1.0)
    ax.set_yticks(pos)
    ax.set_yticklabels([f"k = {k}" for k in ks], fontsize=8)
    ax.set_ylim(-0.7, len(ks) - 0.3)
    ax.set_xlabel("ΔRMSE against $k=0$  [d$^{-1}$]\nnegative = better than no readings")
    ax.set_title("Survey gain and its uncertainty", fontsize=10)
    from matplotlib.lines import Line2D
    ax.legend(handles=[
        Line2D([], [], color=PALETTE["grey"], lw=1.0, marker="o", ms=3.2,
               label="phases resampled (i.i.d.)"),
        Line2D([], [], color="#1f4e79", lw=2.6, marker="o", ms=3.6,
               label="years resampled (block)")],
        frameon=False, fontsize=7.2, loc="lower left")
    crossed = sum(1 for b in boots if b["year_ci_low"] <= 0 <= b["year_ci_high"])
    fig.text(0.5, -0.16,
             f"{crossed} of {len(boots)} year-block intervals contain zero; only k = 1 "
             "excludes it, and on the wrong side.",
             ha="center", fontsize=6.6, color=PALETTE["grey"])
    return _save(fig, name)


def by_year_panel(q1_year, q2_year, name="fig_12_by_year.png"):
    """Between-year and within-year structure: s(A) spread and LOYO skill by year.

    Covers two explicit reporting requirements at once -- "differences between
    years" in Problem 1.2 and "differences in performance between years" in
    Problem 2.2.
    """
    plt = _plt()
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.5))
    fig.subplots_adjust(wspace=0.3)

    ax = axes[0]
    years = list(q1_year["year"])
    mean = q1_year["mean_s_A"].to_numpy()
    lo = q1_year["min_s_A"].to_numpy()
    hi = q1_year["max_s_A"].to_numpy()
    # mean bar with the full within-year min-max range, which is what the
    # seasonal cycle actually spans; +-1 sd would visually exceed the maximum.
    ax.bar(range(len(years)), mean, width=0.55, color="#1f4e79")
    ax.errorbar(range(len(years)), mean,
                yerr=[mean - lo, hi - mean], fmt="none", ecolor=PALETTE["grey"],
                elinewidth=0.9, capsize=3)
    ax.set_ylim(0, hi.max() * 1.18)
    ax.set_xticks(range(len(years)))
    ax.set_xticklabels(years, fontsize=8)
    ax.set_ylabel("s(A)  [1/d]")
    share = float(q1_year["share_of_variance"].iloc[0])
    ax.set_title(f"(a) s(A) by year: mean bar, within-year min-max whisker\n"
                 f"year explains {share:.0%} of the variance", fontsize=8.6)

    ax = axes[1]
    ax.bar([i - 0.2 for i in range(len(q2_year))], q2_year["r2_A"], width=0.36,
           color="#c0392b", label="Approach A")
    ax.bar([i + 0.2 for i in range(len(q2_year))], q2_year["r2_B"], width=0.36,
           color="#2471a3", label="Approach B")
    ax.axhline(0, color="#2c3e50", lw=0.7)
    ax.set_xticks(range(len(q2_year)))
    ax.set_xticklabels([int(y) for y in q2_year["year"]], fontsize=8)
    ax.set_ylabel("LOYO R$^2$ in the held-out year")
    ax.set_title("(b) where the six-feature designs fail", fontsize=8.8)
    ax.legend(frameon=False, fontsize=7, loc="upper left")
    # keep one catastrophic fold from flattening every other bar
    floor = -0.6
    ax.set_ylim(floor, 1.02)
    for i, v in enumerate(q2_year["r2_A"]):
        if v < floor:
            ax.annotate(f"{v:+.2f}\n(off scale)", xy=(i - 0.2, floor + 0.02),
                        xytext=(0, 0), textcoords="offset points", ha="center",
                        va="bottom", fontsize=5.8, color="#c0392b")
    fig.suptitle("Seasonal structure dominates; interannual differences are small", fontsize=10, y=1.02)
    return _save(fig, name)
