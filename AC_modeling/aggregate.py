#!/usr/bin/env python3
"""Combine the 10 per-category results into tables and slide-ready figures."""
import argparse
import glob
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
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
TERM_LABELS = {
    "C(star, Treatment(5))[T.1]": "1 star (vs 5)",
    "C(star, Treatment(5))[T.2]": "2 stars (vs 5)",
    "C(star, Treatment(5))[T.3]": "3 stars (vs 5)",
    "C(star, Treatment(5))[T.4]": "4 stars (vs 5)",
    "log10_len": "log10(review length)",
    "log_votes": "log(total votes)",
    "verified": "verified purchase",
    "vine": "Vine review",
    "t_year": "trend (per year)",
    "post2014": "post-2014.07 level shift",
    "post2014_slope": "post-2014.07 slope change",
    "log_prod_n": "log(product review count)",
    "log10_len:post2014": "log10(length) x post-2014",
    "low_star:post2014": "1-2 stars x post-2014",
    "verified:post2014": "verified x post-2014",
}
MODEL_LABELS = {"WLS": "Weighted linear regression", "GLM_binomial": "Weighted binomial GLM",
                "HGB": "Gradient boosting"}
SPEC_LABELS = {"main": "credibility weights", "equal_weights": "equal weights",
               "trim_2015_tail": "drop 2015-03 onward"}


def read_all(indir, pattern):
    files = glob.glob(os.path.join(indir, "out_*", pattern))
    return pd.concat([pd.read_csv(f) for f in files], ignore_index=True)


def label(c):
    return c.replace("_", " ")


def suptitle(fig, text):
    fig.suptitle(text, x=0.01, ha="left", fontsize=17, color=INK, fontweight="bold")


def small_multiples(df, cats, x, y, xlabel, ylabel, title, path, kind="line", vline=None):
    fig, axes = plt.subplots(2, 5, figsize=(18, 7.5), sharey=True)
    for ax, c in zip(axes.flat, cats):
        d = df[df.category == c].sort_values(x)
        if kind == "bar":
            ax.bar(d[x], d[y], color=BLUE, width=0.7)
        else:
            ax.plot(d[x], d[y], color=BLUE, lw=2, marker="o", ms=4)
        if vline is not None:
            ax.axvline(vline, color=INK2, lw=1, ls="--")
        if x == "star":
            ax.set_xticks([1, 2, 3, 4, 5])
        else:
            ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(nbins=4, integer=True))
        ax.set_title(label(c), color=INK)
    for ax in list(axes.flat)[len(cats):]:
        ax.set_visible(False)
    for ax in axes[1]:
        ax.set_xlabel(xlabel)
    for ax in axes[:, 0]:
        ax.set_ylabel(ylabel)
    suptitle(fig, title)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def forest(coef, present, terms, title, path):
    ncol = min(4, len(terms))
    nrow = int(np.ceil(len(terms) / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(4.5 * ncol + 2, 4.6 * nrow), sharey=True,
                             squeeze=False)
    ypos = np.arange(len(present))[::-1]
    for ax, t in zip(axes.flat, terms):
        d = coef[coef.term == t].set_index("category").reindex(present)
        ax.errorbar(d.estimate, ypos, xerr=[d.estimate - d.ci_low, d.ci_high - d.estimate],
                    fmt="o", color=BLUE, ms=6, lw=2, capsize=0)
        ax.axvline(0, color=INK2, lw=1)
        ax.set_title(TERM_LABELS[t], color=INK)
        ax.set_yticks(ypos, [label(c) for c in present])
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(4))
    for ax in list(axes.flat)[len(terms):]:
        ax.set_visible(False)
    suptitle(fig, title)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--indir", default=".")
    ap.add_argument("--outdir", default="final_results")
    ap.add_argument("--from-final", action="store_true",
                    help="redraw figures from combined CSVs already in --indir (no out_* dirs)")
    ap.add_argument("--categories", help="categories.txt path (default: <indir>/categories.txt)")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    cats = [c.strip() for c in open(a.categories or os.path.join(a.indir, "categories.txt")) if c.strip()]

    if a.from_final:
        def load(name):
            return pd.read_csv(os.path.join(a.indir, f"{name}.csv"))
        coef, metrics, imp = load("coefficients"), load("model_metrics"), load("hgb_importance")
        by_star, by_year = load("by_star"), load("by_year")
    else:
        coef = read_all(a.indir, "*_coef.csv")
        metrics = read_all(a.indir, "*_metrics.csv")
        imp = read_all(a.indir, "*_hgb_importance.csv")
        by_star = read_all(a.indir, "*_by_star.csv")
        by_year = read_all(a.indir, "*_by_year.csv")
    present = [c for c in cats if c in set(coef.category)]
    missing = [c for c in cats if c not in present]
    if missing:
        print("WARNING: missing categories:", missing)

    if not a.from_final:
        meta = pd.DataFrame([json.load(open(f))
                             for f in glob.glob(os.path.join(a.indir, "out_*", "*_meta.json"))])
        meta = meta.set_index("category").reindex(present).reset_index()
        for name, t in (("coefficients", coef), ("model_metrics", metrics), ("hgb_importance", imp),
                        ("by_star", by_star), ("by_year", by_year), ("job_stats", meta)):
            t.round(6).to_csv(os.path.join(a.outdir, f"{name}.csv"), index=False)

    # 1. helpful ratio by star rating
    small_multiples(by_star, present, "star", "wmean_y", "star rating", "weighted mean helpful ratio",
                    "Helpful-vote ratio by star rating (credibility weighted)",
                    os.path.join(a.outdir, "fig1_ratio_by_star.png"), kind="bar")

    # 2. time trend; dashed line = mid-2014 break found by YJ
    small_multiples(by_year[by_year.n >= 200], present, "year", "mean_y", "review year",
                    "mean helpful ratio", "Time trend of helpful-vote ratio (dashed: mid-2014 break)",
                    os.path.join(a.outdir, "fig2_time_trend.png"), vline=2014.5)

    # 3. WLS coefficients, main spec
    main_wls = coef[(coef.model == "WLS") & (coef.spec == "main")]
    terms = [t for t in TERM_LABELS if t in set(main_wls.term)]
    forest(main_wls, present, terms,
           "Weighted linear regression: effect on helpful-vote ratio (95% CI, clustered by product)",
           os.path.join(a.outdir, "fig3_wls_coefficients.png"))

    # 4. out-of-sample fit: three models
    mods = [m for m in MODEL_LABELS if m in set(metrics.model)]
    m = metrics.pivot(index="category", columns="model", values="test_wR2").reindex(present)
    fig, ax = plt.subplots(figsize=(14, 6.5))
    x = np.arange(len(present))
    wbar = 0.8 / len(mods)
    for i, (mod, col) in enumerate(zip(mods, (BLUE, ORANGE, AQUA))):
        bars = ax.bar(x + (i - (len(mods) - 1) / 2) * wbar, m[mod], width=wbar * 0.92, color=col,
                      label=MODEL_LABELS[mod])
        ax.bar_label(bars, fmt="%.2f", fontsize=9, color=INK2, padding=2)
    ax.set_xticks(x, [c.replace("_", "\n") for c in present], fontsize=11)
    ax.set_ylabel("weighted R² on held-out products")
    ax.legend(frameon=False, loc="lower right", bbox_to_anchor=(1, 1.0), ncol=3)
    ax.margins(y=0.12)
    ax.set_title("Out-of-sample fit by category", loc="left", fontweight="bold", color=INK)
    fig.tight_layout()
    fig.savefig(os.path.join(a.outdir, "fig4_model_comparison.png"))
    plt.close(fig)

    # 5. gradient boosting permutation importance
    h = imp.pivot(index="category", columns="feature", values="importance").reindex(present)
    fig, ax = plt.subplots(figsize=(12, 6.5))
    im = ax.imshow(h.values, cmap="Blues", aspect="auto")
    ax.set_xticks(range(h.shape[1]), h.columns, rotation=30, ha="right")
    ax.set_yticks(range(h.shape[0]), [label(c) for c in h.index])
    ax.grid(False)
    for i in range(h.shape[0]):
        for j in range(h.shape[1]):
            v = h.values[i, j]
            ax.text(j, i, f"{v:.3f}", ha="center", va="center", fontsize=9,
                    color="white" if v > np.nanmax(h.values) * 0.6 else INK)
    fig.colorbar(im, ax=ax, label="drop in weighted R² when permuted")
    ax.set_title("Gradient boosting: permutation importance", loc="left", fontweight="bold", color=INK)
    fig.tight_layout()
    fig.savefig(os.path.join(a.outdir, "fig5_hgb_importance.png"))
    plt.close(fig)

    # 6. sensitivity of key WLS coefficients to weighting and the censored 2015 tail
    key = [t for t in ("log10_len", "C(star, Treatment(5))[T.1]", "verified") if t in set(coef.term)]
    w = coef[coef.model == "WLS"]
    fig, axes = plt.subplots(1, len(key), figsize=(6 * len(key), 6.5), sharey=True, squeeze=False)
    ypos = np.arange(len(present))[::-1]
    for ax, t in zip(axes.flat, key):
        for k, (spec, col) in enumerate(zip(SPEC_LABELS, (BLUE, ORANGE, AQUA))):
            d = w[(w.term == t) & (w.spec == spec)].set_index("category").reindex(present)
            ax.errorbar(d.estimate, ypos + (1 - k) * 0.22,
                        xerr=[d.estimate - d.ci_low, d.ci_high - d.estimate],
                        fmt="o", color=col, ms=5, lw=1.6, label=SPEC_LABELS[spec])
        ax.axvline(0, color=INK2, lw=1)
        ax.set_title(TERM_LABELS[t], color=INK)
        ax.set_yticks(ypos, [label(c) for c in present])
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(4))
    handles, labels = axes.flat[0].get_legend_handles_labels()
    suptitle(fig, "Sensitivity: weighting scheme and right-censored 2015 reviews")
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    fig.legend(handles, labels, frameon=False, loc="upper left", bbox_to_anchor=(0.01, 0.93), ncol=3)
    fig.savefig(os.path.join(a.outdir, "fig6_sensitivity.png"))
    plt.close(fig)

    # 7. did effects change after mid-2014? (interaction terms)
    ti = coef[(coef.model == "WLS") & (coef.spec == "time_interactions")]
    iterms = [t for t in ("log10_len:post2014", "low_star:post2014", "verified:post2014")
              if t in set(ti.term)]
    if iterms:
        forest(ti, present, iterms,
               "Change in effects after mid-2014 (WLS interaction terms, 95% CI)",
               os.path.join(a.outdir, "fig7_time_interactions.png"))

    # 8. year fixed effects (reference year 2012), net of stars, length, credibility
    fe = coef[(coef.model == "WLS") & (coef.spec == "year_fe")
              & coef.term.str.startswith("C(year_g")].copy()
    if len(fe):
        fe["year"] = fe.term.str.extract(r"\[T\.(\d+)\]")[0].astype(int)
        ref = pd.DataFrame([{"category": c, "year": 2012, "estimate": 0.0, "ci_low": 0.0,
                             "ci_high": 0.0} for c in fe.category.unique()])
        fe = pd.concat([fe, ref], ignore_index=True)
        fig, axes = plt.subplots(2, 5, figsize=(18, 7.5), sharey=True)
        for ax, c in zip(axes.flat, present):
            d = fe[fe.category == c].sort_values("year")
            ax.fill_between(d.year, d.ci_low, d.ci_high, color=BLUE, alpha=0.18, lw=0)
            ax.plot(d.year, d.estimate, color=BLUE, lw=2, marker="o", ms=4)
            ax.axhline(0, color=INK2, lw=1)
            ax.axvline(2014.5, color=INK2, lw=1, ls="--")
            ax.set_title(label(c), color=INK)
            ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(nbins=4, integer=True))
        for ax in list(axes.flat)[len(present):]:
            ax.set_visible(False)
        for ax in axes[1]:
            ax.set_xlabel("review year")
        for ax in axes[:, 0]:
            ax.set_ylabel("effect vs 2012")
        suptitle(fig, "Year effects on helpful ratio, net of stars, length and credibility "
                      "(ref. 2012; 2004 includes earlier years)")
        fig.tight_layout()
        fig.savefig(os.path.join(a.outdir, "fig8_year_effects.png"))
        plt.close(fig)
    print("done:", sorted(os.listdir(a.outdir)))


if __name__ == "__main__":
    main()
