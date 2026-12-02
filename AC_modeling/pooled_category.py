#!/usr/bin/env python3
"""One CHTC job: pool all 10 categories and test whether adding `category` helps.

Same sample, variables and credibility weights as clean_fit.py (reuses its cleaning).
  M0  base model, no category
  M1  + category (own intercept per category, PC = reference)
  M2  + category x log10(length) + category x low star (1-2 stars), as in LS's GLM
  HGB gradient boosting without / with category as a categorical feature
Held-out products (20%) give weighted R^2; Wald tests (product-clustered SEs) test the category terms.
"""
import argparse
import os
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import train_test_split

from clean_fit import clean, wr2, wrmse

BASE = ("C(star, Treatment(5)) + log10_len + log_votes + verified + vine + t_year"
        " + post2014 + post2014_slope + log_prod_n")
CAT = "C(category, Treatment('PC'))"
FORMULAS = {
    "M0_no_category": BASE,
    "M1_category": BASE + f" + {CAT}",
    "M2_category_interactions": BASE + f" + {CAT} + {CAT}:log10_len + {CAT}:low_star",
}
FEATS = ["star", "log10_len", "log_votes", "verified", "vine", "t_year", "post2014", "log_prod_n"]
BLUE, ORANGE, AQUA, GRAY = "#2a78d6", "#eb6834", "#1baf7a", "#8a8984"
INK, INK2, SURFACE, GRID = "#0b0b0b", "#52514e", "#fcfcfb", "#e4e3df"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--categories", default="categories.txt")
    ap.add_argument("--outdir", default="pooled_results")
    ap.add_argument("--min-votes", type=int, default=5)
    ap.add_argument("--seed", type=int, default=405)
    a = ap.parse_args()
    t0 = time.time()
    os.makedirs(a.outdir, exist_ok=True)
    cats = [c.strip() for c in open(a.categories) if c.strip()]

    parts = []
    for c in cats:
        path = f"amazon_reviews_us_{c}_v1_00.tsv"
        if not os.path.exists(path):
            print("missing", path, flush=True)
            continue
        d, _ = clean(path, a.min_votes, 1_000_000)
        d["category"] = c
        parts.append(d)
        os.remove(path)  # free disk as we go
    df = pd.concat(parts, ignore_index=True)
    present = [c for c in cats if c in set(df.category)]
    df["category"] = pd.Categorical(df.category, categories=present)
    df["w"] = np.where(df.verified == 1, 1.5, 0.5) * np.where(df.vine == 1, 0.5, 1.0)
    df["low_star"] = (df.star <= 2).astype(int)
    df["cluster"] = pd.factorize(df.category.astype(str) + "|" + df.product_id)[0]
    print(f"pooled rows: {len(df):,}", flush=True)

    clusters = df.cluster.unique()
    tr_c, _ = train_test_split(clusters, test_size=0.2, random_state=a.seed)
    is_tr = df.cluster.isin(set(tr_c))
    tr, te = df[is_tr], df[~is_tr]

    metrics, coefs, walds = [], [], []
    for name, rhs in FORMULAS.items():
        fit = smf.wls("y ~ " + rhs, data=tr, weights=tr.w).fit(
            cov_type="cluster", cov_kwds={"groups": tr.cluster})
        p = fit.predict(te)
        metrics.append({"model": name, "n_params": len(fit.params),
                        "test_wR2": wr2(te.y, p, te.w), "test_wRMSE": wrmse(te.y, p, te.w)})
        ci = fit.conf_int()
        coefs.append(pd.DataFrame({"model": name, "term": fit.params.index,
                                   "estimate": fit.params.values, "se": fit.bse.values,
                                   "ci_low": ci[0].values, "ci_high": ci[1].values,
                                   "p_value": fit.pvalues.values}))
        if name != "M0_no_category":
            wt = fit.wald_test_terms(skip_single=False, scalar=True).table
            wt = wt[wt.index.str.contains("category")].reset_index().rename(columns={"index": "term"})
            wt.insert(0, "model", name)
            walds.append(wt)
        print(f"{name} done, test wR2 = {metrics[-1]['test_wR2']:.4f}", flush=True)

    for name, feats in (("HGB_no_category", FEATS), ("HGB_category", FEATS + ["cat_code"])):
        Xtr = tr[FEATS].assign(cat_code=tr.category.cat.codes)[feats]
        Xte = te[FEATS].assign(cat_code=te.category.cat.codes)[feats]
        mask = [f == "cat_code" for f in feats]
        hgb = HistGradientBoostingRegressor(max_iter=300, max_leaf_nodes=63, early_stopping=True,
                                            categorical_features=mask if any(mask) else None,
                                            random_state=a.seed)
        hgb.fit(Xtr, tr.y, sample_weight=tr.w)
        p = hgb.predict(Xte)
        metrics.append({"model": name, "n_params": np.nan,
                        "test_wR2": wr2(te.y, p, te.w), "test_wRMSE": wrmse(te.y, p, te.w)})
        print(f"{name} done, test wR2 = {metrics[-1]['test_wR2']:.4f}", flush=True)

    m = pd.DataFrame(metrics)
    m.to_csv(f"{a.outdir}/pooled_model_metrics.csv", index=False)
    co = pd.concat(coefs)
    co.to_csv(f"{a.outdir}/pooled_coefficients.csv", index=False)
    pd.concat(walds).to_csv(f"{a.outdir}/pooled_category_wald_tests.csv", index=False)
    pd.DataFrame([{"rows": len(df), "n_train": len(tr), "n_test": len(te),
                   "categories": len(present), "sec_total": round(time.time() - t0)}]
                 ).to_csv(f"{a.outdir}/pooled_job_stats.csv", index=False)

    plt.rcParams.update({"font.size": 13, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.grid": True, "grid.color": GRID, "axes.axisbelow": True,
                         "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
                         "axes.edgecolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
                         "savefig.dpi": 200})
    # fig11: category intercepts (M1), relative to PC
    m1 = co[(co.model == "M1_category") & co.term.str.startswith(CAT)].copy()
    m1["cat"] = m1.term.str.extract(r"\[T\.(.+)\]")[0]
    m1 = pd.concat([m1, pd.DataFrame([{"cat": "PC", "estimate": 0, "ci_low": 0, "ci_high": 0}])])
    m1 = m1.sort_values("estimate")
    fig, ax = plt.subplots(figsize=(11, 6.5))
    y = np.arange(len(m1))
    ax.errorbar(m1.estimate, y, xerr=[m1.estimate - m1.ci_low, m1.ci_high - m1.estimate],
                fmt="o", color=BLUE, ms=7, lw=2)
    ax.axvline(0, color=INK2, lw=1)
    ax.set_yticks(y, [c.replace("_", " ") for c in m1.cat])
    ax.set_xlabel("difference in helpful ratio vs PC (same stars, length, credibility, time)")
    ax.set_title("Category effects in the pooled model (M1, 95% CI)", loc="left",
                 fontweight="bold", color=INK)
    fig.tight_layout()
    fig.savefig(f"{a.outdir}/fig11_category_effects.png")
    plt.close(fig)

    # fig12: held-out R^2 with and without category
    labels = {"M0_no_category": "WLS, no category", "M1_category": "WLS + category",
              "M2_category_interactions": "WLS + category\n× length, × low star",
              "HGB_no_category": "Boosting,\nno category", "HGB_category": "Boosting\n+ category"}
    colors = [GRAY, BLUE, BLUE, GRAY, AQUA]
    fig, ax = plt.subplots(figsize=(11, 6))
    bars = ax.bar([labels[x] for x in m.model], m.test_wR2, color=colors, width=0.6)
    ax.bar_label(bars, fmt="%.3f", color=INK2, padding=3)
    ax.set_ylabel("weighted R² on held-out products")
    ax.margins(y=0.12)
    ax.set_title("Does adding category improve the pooled model?", loc="left",
                 fontweight="bold", color=INK)
    fig.tight_layout()
    fig.savefig(f"{a.outdir}/fig12_category_r2.png")
    plt.close(fig)
    print(m.round(4).to_string(), flush=True)


if __name__ == "__main__":
    main()
