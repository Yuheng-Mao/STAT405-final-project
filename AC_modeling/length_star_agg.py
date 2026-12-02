#!/usr/bin/env python3
"""Combine the per-category length-vs-star results; draw two figures."""
import argparse
import glob
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

BLUE, ORANGE, AQUA, GRID = "#2a78d6", "#eb6834", "#1baf7a", "#e4e3df"
INK, INK2, SURFACE = "#0b0b0b", "#52514e", "#fcfcfb"
plt.rcParams.update({
    "font.size": 13, "axes.titlesize": 15, "axes.labelsize": 13,
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.dpi": 200,
})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--indir", default=".")
    ap.add_argument("--outdir", default="lenstar_results")
    ap.add_argument("--categories", default="categories.txt")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    cats = [c.strip() for c in open(a.categories) if c.strip()]

    def gather(pattern, name):
        files = glob.glob(os.path.join(a.indir, "**", pattern), recursive=True)
        files = [f for f in files if os.path.dirname(os.path.abspath(f)) != os.path.abspath(a.outdir)]
        if files:
            t = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
            t.round(6).to_csv(os.path.join(a.outdir, name), index=False)
        return pd.read_csv(os.path.join(a.outdir, name))

    st = gather("*_lenstar.csv", "length_star_stats.csv")
    bs = gather("*_lenstar_by_star.csv", "length_star_by_star.csv")
    present = [c for c in cats if c in set(st.category)]
    samples = list(dict.fromkeys(st["sample"]))

    # fig9: mean log10 length by star with straight-line and quadratic fits (all reviews)
    for sample, tag in zip(samples, ("all", "voted")):
        fig, axes = plt.subplots(2, 5, figsize=(18, 7.5), sharey=True)
        for ax, c in zip(axes.flat, present):
            d = bs[(bs.category == c) & (bs["sample"] == sample)].sort_values("star")
            r = st[(st.category == c) & (st["sample"] == sample)].iloc[0]
            ax.plot(d.star, 10 ** d.mean_log10_len, color=BLUE, lw=2.4, marker="o", ms=7,
                    label="actual (geometric mean)")
            # straight line fitted to the star means, weighted by n, for display
            b1, b0 = np.polyfit(d.star, d.mean_log10_len, 1, w=np.sqrt(d.n))
            xs = np.linspace(1, 5, 50)
            ax.plot(xs, 10 ** (b0 + b1 * xs), color=ORANGE, lw=1.8, ls="--", label="straight line")
            ax.set_title(c.replace("_", " "), color=INK)
            ax.set_xticks([1, 2, 3, 4, 5])
            ax.text(0.97, 0.97, f"r = {r.pearson_r_star_log10len:+.2f}\n"
                                f"R² line {r.r2_linear:.3f}\nR² star {r.r2_star_factor:.3f}",
                    transform=ax.transAxes, fontsize=10, color=INK2, va="top", ha="right")
        for ax in list(axes.flat)[len(present):]:
            ax.set_visible(False)
        for ax in axes[1]:
            ax.set_xlabel("star rating")
        for ax in axes[:, 0]:
            ax.set_ylabel("typical length (chars)")
        h, l = axes.flat[0].get_legend_handles_labels()
        label = "all reviews" if tag == "all" else sample.replace("votes_ge_", "reviews with ≥ ") + " votes"
        fig.suptitle(f"Review length by star rating ({label}): not a straight line",
                     x=0.01, ha="left", fontsize=17, color=INK, fontweight="bold")
        fig.tight_layout(rect=(0, 0, 1, 0.9))
        fig.legend(h, l, frameon=False, loc="upper left", bbox_to_anchor=(0.01, 0.93), ncol=2)
        fig.savefig(os.path.join(a.outdir, f"fig9_length_by_star_{tag}.png"))
        plt.close(fig)

    # fig10: how much of the length variation star explains, line vs curve vs categories
    s0 = st[st["sample"] == samples[0]].set_index("category").reindex(present)
    fig, ax = plt.subplots(figsize=(14, 6))
    x = np.arange(len(present))
    for i, (col, color, lab) in enumerate((("r2_linear", ORANGE, "straight line"),
                                           ("r2_quadratic", AQUA, "quadratic curve"),
                                           ("r2_star_factor", BLUE, "star as 5 categories"))):
        bars = ax.bar(x + (i - 1) * 0.27, s0[col], width=0.25, color=color, label=lab)
        ax.bar_label(bars, fmt="%.3f", fontsize=8, color=INK2, padding=2)
    ax.set_xticks(x, [c.replace("_", "\n") for c in present], fontsize=11)
    ax.set_ylabel("R² of log10(length) on star")
    ax.margins(y=0.12)
    fig.suptitle("Share of length variation explained by star (all reviews)", x=0.01, ha="left",
                 fontsize=17, fontweight="bold", color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.88))
    h, l = ax.get_legend_handles_labels()
    fig.legend(h, l, frameon=False, loc="upper left", bbox_to_anchor=(0.01, 0.92), ncol=3)
    fig.savefig(os.path.join(a.outdir, "fig10_length_star_r2.png"))
    plt.close(fig)
    print(st.round(3).to_string())


if __name__ == "__main__":
    main()
