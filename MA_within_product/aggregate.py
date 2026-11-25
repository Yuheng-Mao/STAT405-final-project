#!/usr/bin/env python3
"""Combine per-category outputs and bootstrap shards -> tables, figures, results_summary.md.

  python3 aggregate.py --indir . --outdir final_results
expects  out_<cat>/  (from summarize_products.py) and  boot/<cat>_boot_<shard>.csv
"""
import argparse
import glob
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# same look as AC_modeling (palette validated for CVD separation)
BLUE, ORANGE, AQUA, GRID = "#2a78d6", "#eb6834", "#1baf7a", "#e4e3df"
INK, INK2, SURFACE = "#0b0b0b", "#52514e", "#fcfcfb"
plt.rcParams.update({
    "font.size": 13, "axes.titlesize": 14, "axes.labelsize": 13,
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.dpi": 200,
    "legend.frameon": False,
})
STATS = ["pooled_ratio", "pooled_diff", "pooled_geo_ratio", "within_geo_ratio",
         "within_share", "within_median", "within_med_gap"]


def nice(cat):
    return cat.replace("_", " ")


def read_glob(pattern):
    files = sorted(glob.glob(pattern))
    if not files:
        raise SystemExit(f"no files match {pattern}")
    return pd.concat([pd.read_csv(f) for f in files], ignore_index=True)


def boot_summary(boot):
    point = boot[boot.rep == -1].set_index(["category", "stratum"])
    reps = boot[boot.rep >= 0]
    rows = []
    for (cat, s), g in reps.groupby(["category", "stratum"]):
        for st in STATS:
            if st not in g or g[st].isna().all():
                continue
            rows.append(dict(category=cat, stratum=s, stat=st,
                             estimate=point.loc[(cat, s), st],
                             ci_low=g[st].quantile(0.025), ci_high=g[st].quantile(0.975),
                             boot_se=g[st].std(), B=g[st].notna().sum(),
                             n_matched=point.loc[(cat, s), "n_matched"]))
    return pd.DataFrame(rows)


def get(bs, cat, stratum, stat):
    r = bs[(bs.category == cat) & (bs.stratum == stratum) & (bs.stat == stat)]
    return r.iloc[0] if len(r) else None


def fig_pooled_vs_within(bs, cats, path):
    order = sorted(cats, key=lambda c: get(bs, c, "all", "within_geo_ratio").estimate)
    fig, ax = plt.subplots(figsize=(11, 0.55 * len(order) + 2))
    y = np.arange(len(order))
    for stat, col, mk, lab, off in (("pooled_geo_ratio", ORANGE, "s", "All reviews pooled", 0.17),
                                    ("within_geo_ratio", BLUE, "o", "Same product (within)", -0.17)):
        r = [get(bs, c, "all", stat) for c in order]
        est = np.array([v.estimate for v in r])
        lo, hi = np.array([v.ci_low for v in r]), np.array([v.ci_high for v in r])
        ax.errorbar(est, y + off, xerr=[est - lo, hi - est], fmt=mk, color=col, ms=8,
                    elinewidth=2, capsize=0, label=lab, mec=SURFACE, mew=1.5)
        if stat == "within_geo_ratio":
            for yi, e in zip(y, est):
                ax.text(e, yi + off - 0.2, f"{e:.2f}", ha="center", va="top",
                        fontsize=10, color=INK2)
    ax.axvline(1, color=INK2, lw=1.2, ls="--")
    ax.set_yticks(y, [nice(c) for c in order])
    ax.set_xlabel("Typical length of 1–2★ reviews ÷ 4–5★ reviews (geometric mean, 95% CI)")
    ax.set_title("Length of 1–2★ vs 4–5★ reviews: all reviews pooled vs within the same product",
                 loc="left", fontweight="bold", pad=34, fontsize=13)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, borderaxespad=0.2)
    ax.set_ylim(-0.7, len(order) - 0.4)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def fig_star_profile(coef, cats, path):
    c = coef[(coef.outcome == "log10_length") & (coef.spec == "cred_weights")
             & (coef["sample"] == "all") & coef.term.str.startswith("star")]
    n = len(cats)
    ncol = 5 if n > 4 else n
    nrow = int(np.ceil(n / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(3.2 * ncol, 3.0 * nrow + 0.8),
                             sharey=True, squeeze=False)
    for ax, cat in zip(axes.flat, cats):
        for model, col, mk, ls, lab in (("pooled", ORANGE, "s", "--", "Pooled"),
                                        ("product_FE", BLUE, "o", "-", "Same product (FE)")):
            d = c[(c.category == cat) & (c.model == model)].set_index("term")
            est = [10 ** d.loc[f"star{s}", "estimate"] * 100 - 100 for s in (1, 2, 3, 4)] + [0]
            lo = [10 ** d.loc[f"star{s}", "ci_low"] * 100 - 100 for s in (1, 2, 3, 4)] + [0]
            hi = [10 ** d.loc[f"star{s}", "ci_high"] * 100 - 100 for s in (1, 2, 3, 4)] + [0]
            ax.fill_between(range(1, 6), lo, hi, color=col, alpha=0.15, lw=0)
            ax.plot(range(1, 6), est, ls=ls, marker=mk, color=col, lw=2, ms=7, label=lab,
                    mec=SURFACE, mew=1.2)
        ax.axhline(0, color=INK2, lw=1)
        ax.set_title(nice(cat), fontsize=12)
        ax.set_xticks(range(1, 6))
    for ax in axes.flat[n:]:
        ax.axis("off")
    for ax in axes[:, 0]:
        ax.set_ylabel("% longer than 5★")
    for ax in axes[-1]:
        ax.set_xlabel("Star rating")
    h, l = axes.flat[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper right", ncol=2)
    fig.suptitle("Review length by star, relative to 5★ (adjusted for verified, Vine, post-2014)",
                 x=0.01, ha="left", fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(path)
    plt.close(fig)


def fig_hist(hist, cats, path):
    n = len(cats)
    ncol = 5 if n > 4 else n
    nrow = int(np.ceil(n / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(3.2 * ncol, 2.7 * nrow + 0.8),
                             sharex=True, squeeze=False)
    for ax, cat in zip(axes.flat, cats):
        h = hist[hist.category == cat]
        share = h["count"] / max(h["count"].sum(), 1)
        left = h.bin_left.values
        ax.bar(left, share, width=0.1, align="edge",
               color=np.where(left >= 0, BLUE, "#9bb9e0"), edgecolor=SURFACE, lw=0.6)
        ax.axvline(0, color=INK2, lw=1.2, ls="--")
        md = h.median_diff.iloc[0]
        ax.axvline(md, color=INK, lw=1.5)
        ax.set_title(nice(cat), fontsize=12)
        ax.text(0.03, 0.95, f"{h.share_low_longer.iloc[0]:.0%} of\n{h.n_products.iloc[0]:,} products",
                transform=ax.transAxes, va="top", fontsize=10, color=INK2)
        ax.set_xlim(-1.2, 1.2)
        ax.set_yticks([])
    for ax in axes.flat[n:]:
        ax.axis("off")
    for ax in axes[-1]:
        ax.set_xlabel("log10(low ÷ high length)")
    fig.suptitle("Per product: are its 1–2★ reviews longer than its 4–5★ reviews? "
                 "(dark = yes; black line = median; products with ≥3 of each)",
                 x=0.01, ha="left", fontweight="bold", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(path)
    plt.close(fig)


def fig_strata(bs, cats, path):
    order = sorted(cats, key=lambda c: get(bs, c, "all", "within_geo_ratio").estimate)
    y = np.arange(len(order))
    fig, axes = plt.subplots(1, 2, figsize=(13, 0.5 * len(order) + 2.2), sharey=True)
    pairs = [(("pre2014", "Before 2014-07", ORANGE, "s"), ("post2014", "2014-07 on", BLUE, "o")),
             (("unverified", "Unverified", ORANGE, "s"), ("verified", "Verified purchase", BLUE, "o"))]
    for ax, pair, title in zip(axes, pairs, ("By period (YJ's mid-2014 break)",
                                             "By purchase verification")):
        for (s, lab, col, mk), off in zip(pair, (0.15, -0.15)):
            est, lo, hi, yy = [], [], [], []
            for i, c in enumerate(order):
                r = get(bs, c, s, "within_geo_ratio")
                if r is None or pd.isna(r.estimate) or r.n_matched < 30:
                    continue
                est.append(r.estimate); lo.append(r.ci_low); hi.append(r.ci_high); yy.append(i + off)
            est, lo, hi = map(np.array, (est, lo, hi))
            ax.errorbar(est, yy, xerr=[est - lo, hi - est], fmt=mk, color=col, ms=8,
                        elinewidth=2, label=lab, mec=SURFACE, mew=1.5)
        ax.axvline(1, color=INK2, lw=1.2, ls="--")
        ax.set_title(title, loc="left", pad=30)
        ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, borderaxespad=0.1, fontsize=11)
        ax.set_xlabel("Same-product length ratio, 1–2★ ÷ 4–5★")
    axes[0].set_yticks(y, [nice(c) for c in order])
    fig.suptitle("Does the same-product gap persist across time and verification?",
                 x=0.01, ha="left", fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(path)
    plt.close(fig)


def fig_helpful(coef, cats, path):
    c = coef[(coef.outcome == "helpful_ratio") & (coef.spec == "cred_weights")]
    terms = [("star1", "1★ vs 5★"), ("star2", "2★ vs 5★"), ("log10_length", "log10(length), per 10×")]
    y = np.arange(len(cats))
    fig, axes = plt.subplots(1, 3, figsize=(15, 0.5 * len(cats) + 2.2), sharey=True)
    for ax, (t, title) in zip(axes, terms):
        for model, col, mk, lab, off in (("pooled", ORANGE, "s", "Pooled (like AC)", 0.15),
                                         ("product_FE", BLUE, "o", "Same product (FE)", -0.15)):
            d = c[(c.model == model) & (c.term == t)].set_index("category").reindex(cats)
            ax.errorbar(d.estimate, y + off, xerr=[d.estimate - d.ci_low, d.ci_high - d.estimate],
                        fmt=mk, color=col, ms=7, elinewidth=2, label=lab, mec=SURFACE, mew=1.2)
        ax.axvline(0, color=INK2, lw=1.2, ls="--")
        ax.set_title(title, loc="left")
        ax.set_xlabel("Change in helpful ratio")
    axes[0].set_yticks(y, [nice(x) for x in cats])
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper right", ncol=2)
    fig.suptitle("Helpfulness (helpful ÷ total votes, ≥5 votes): pooled vs within the same product",
                 x=0.01, ha="left", fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(path)
    plt.close(fig)


def fmt_ci(r, f="{:.2f}"):
    return f"{f.format(r.estimate)} ({f.format(r.ci_low)}–{f.format(r.ci_high)})"


def summary_md(bs, coef, meta, ex, cats, B):
    L = ["# Results (auto-generated by aggregate.py)", "",
         f"Bootstrap: {B} product-level resamples per category; 95% percentile CIs. "
         "Same-product statistics use products with ≥3 low (1–2★) and ≥3 high (4–5★) reviews.", "",
         "## 1. Length: pooled vs same product", "",
         "| Category | Products (≥3/≥3) | Pooled mean ratio | Pooled geo. ratio | Same-product geo. ratio "
         "| Products where low is longer | Median gap (chars) | Gap due to product mix |",
         "|---|---|---|---|---|---|---|---|"]
    for c in cats:
        pm = get(bs, c, "all", "pooled_ratio")
        pg = get(bs, c, "all", "pooled_geo_ratio")
        wg = get(bs, c, "all", "within_geo_ratio")
        sh = get(bs, c, "all", "within_share")
        mg = get(bs, c, "all", "within_med_gap")
        mix = 1 - np.log(wg.estimate) / np.log(pg.estimate) if pg.estimate > 1 else np.nan
        L.append(f"| {nice(c)} | {int(wg.n_matched):,} | {fmt_ci(pm)} | {fmt_ci(pg)} | {fmt_ci(wg)} "
                 f"| {sh.estimate:.0%} ({sh.ci_low:.0%}–{sh.ci_high:.0%}) "
                 f"| {mg.estimate:+.0f} ({mg.ci_low:+.0f} to {mg.ci_high:+.0f}) "
                 f"| {mix:.0%} |" if pd.notna(mix) else
                 f"| {nice(c)} | {int(wg.n_matched):,} | {fmt_ci(pm)} | {fmt_ci(pg)} | {fmt_ci(wg)} "
                 f"| {sh.estimate:.0%} | {mg.estimate:+.0f} | – |")
    L += ["", "*Gap due to product mix* = 1 − log(same-product ratio) / log(pooled geometric ratio).", "",
          "## 2. Product fixed-effects length model (% longer than 5★, credibility-weighted)", "",
          "| Category | 1★ pooled | 1★ same product | 2★ pooled | 2★ same product | 4★ same product "
          "| 2★ same product, parent FE |", "|---|---|---|---|---|---|---|"]
    c = coef[(coef.outcome == "log10_length") & (coef.spec == "cred_weights") & (coef["sample"] == "all")]

    def pct(cat, model, term):
        r = c[(c.category == cat) & (c.model == model) & (c.term == term)]
        if not len(r):
            return "–"
        r = r.iloc[0]
        return f"{10 ** r.estimate * 100 - 100:+.0f}% ({10 ** r.ci_low * 100 - 100:+.0f}, " \
               f"{10 ** r.ci_high * 100 - 100:+.0f})"
    for cat in cats:
        L.append(f"| {nice(cat)} | {pct(cat, 'pooled', 'star1')} | {pct(cat, 'product_FE', 'star1')} "
                 f"| {pct(cat, 'pooled', 'star2')} | {pct(cat, 'product_FE', 'star2')} "
                 f"| {pct(cat, 'product_FE', 'star4')} | {pct(cat, 'parent_FE', 'star2')} |")
    L += ["", "## 3. Same-product ratio by stratum", "",
          "| Category | Before 2014-07 | 2014-07 on | Verified | Unverified |", "|---|---|---|---|---|"]
    for cat in cats:
        cells = []
        for s in ("pre2014", "post2014", "verified", "unverified"):
            r = get(bs, cat, s, "within_geo_ratio")
            cells.append(fmt_ci(r) + f" [{int(r.n_matched):,}]" if r is not None and pd.notna(r.estimate)
                         else "–")
        L.append(f"| {nice(cat)} | " + " | ".join(cells) + " |")
    L += ["", "[n] = products with ≥3 low and ≥3 high reviews in that stratum.", "",
          "## 4. Helpfulness (helpful/total votes, ≥5 votes): pooled vs product FE", "",
          "| Category | 1★ pooled | 1★ same product | log10 len pooled | log10 len same product |",
          "|---|---|---|---|---|"]
    h = coef[(coef.outcome == "helpful_ratio") & (coef.spec == "cred_weights")]

    def hv(cat, model, term):
        r = h[(h.category == cat) & (h.model == model) & (h.term == term)]
        return "–" if not len(r) else f"{r.iloc[0].estimate:+.2f} ({r.iloc[0].ci_low:+.2f}, {r.iloc[0].ci_high:+.2f})"
    for cat in cats:
        L.append(f"| {nice(cat)} | {hv(cat, 'pooled', 'star1')} | {hv(cat, 'product_FE', 'star1')} "
                 f"| {hv(cat, 'pooled', 'log10_length')} | {hv(cat, 'product_FE', 'log10_length')} |")
    L += ["", "## 5. Most-reviewed product in each category", "",
          "| Category | Product | Reviews | Low / high | Median length low vs high (chars) |",
          "|---|---|---|---|---|"]
    for cat in cats:
        e = ex[ex.category == cat]
        if len(e):
            e = e.iloc[0]
            L.append(f"| {nice(cat)} | {e.product_title or e.product_id} | {e.n_reviews:,} "
                     f"| {e.n_low:,} / {e.n_high:,} | {e.median_len_low:.0f} vs {e.median_len_high:.0f} |")
    L += ["", "## 6. Jobs", "", "| Category | Rows read | Kept | Products | Products ≥3/≥3 "
          "| Reviews in those products | Time (s) | Peak memory (GB) |", "|---|---|---|---|---|---|---|---|"]
    for _, m in meta.iterrows():
        L.append(f"| {nice(m.category)} | {m.raw:,} | {m.kept:,} | {m.n_products:,} | {m.n_products_3x3:,} "
                 f"| {m.share_reviews_in_3x3:.0%} | {m.sec_total} | {m.peak_mem_gb} |")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--indir", default=".")
    ap.add_argument("--outdir", default="final_results")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    cats_file = os.path.join(a.indir, "categories.txt")
    meta = pd.DataFrame([json.load(open(f)) for f in glob.glob(f"{a.indir}/out_*/*_meta.json")])
    cats = ([c.strip() for c in open(cats_file) if c.strip() in set(meta.category)]
            if os.path.exists(cats_file) else sorted(meta.category))
    meta = meta.set_index("category").loc[cats].reset_index()

    coef = read_glob(f"{a.indir}/out_*/*_fe_coef.csv")
    hist = read_glob(f"{a.indir}/out_*/*_diff_hist.csv")
    prof = read_glob(f"{a.indir}/out_*/*_star_profile.csv")
    ex = read_glob(f"{a.indir}/out_*/*_examples.csv")
    boot = read_glob(f"{a.indir}/boot/*_boot_*.csv")
    bs = boot_summary(boot)
    B = int(boot[boot.rep >= 0].groupby("category").rep.nunique().min())

    bs.to_csv(f"{a.outdir}/bootstrap_summary.csv", index=False, float_format="%.5g")
    coef.to_csv(f"{a.outdir}/fe_coefficients.csv", index=False, float_format="%.5g")
    prof.to_csv(f"{a.outdir}/star_profile.csv", index=False, float_format="%.5g")
    ex.to_csv(f"{a.outdir}/example_products.csv", index=False, float_format="%.5g")
    meta.to_csv(f"{a.outdir}/job_stats.csv", index=False)

    fig_pooled_vs_within(bs, cats, f"{a.outdir}/fig1_pooled_vs_same_product.png")
    fig_star_profile(coef, cats, f"{a.outdir}/fig2_star_profile_fe.png")
    fig_hist(hist, cats, f"{a.outdir}/fig3_per_product_gap.png")
    fig_strata(bs, cats, f"{a.outdir}/fig4_strata.png")
    fig_helpful(coef, cats, f"{a.outdir}/fig5_helpful_fe.png")
    with open(f"{a.outdir}/results_summary.md", "w") as f:
        f.write(summary_md(bs, coef, meta, ex, cats, B))
    print(f"wrote {a.outdir}/ ({len(cats)} categories, B = {B})")


if __name__ == "__main__":
    main()
