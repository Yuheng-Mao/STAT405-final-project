#!/usr/bin/env python3
"""One CHTC job = one category: how is review length related to star rating?

Review-level, unweighted. For two samples (all reviews; reviews with >= 5 total votes):
  * Pearson r(star, log10 length), Spearman rho(star, length)
  * R^2 of log10 length on star as: a straight line, a quadratic, a 5-level factor
    (the factor R^2 is the most any function of star can explain)
  * the same linear correlation within products (star and log10 length demeaned by product)
  * mean / median length by star
"""
import argparse
import csv
import os
import time

import numpy as np
import pandas as pd

COLS = ["product_id", "star_rating", "total_votes", "review_length"]


def r2_fit(X, y):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    return float(1 - resid @ resid / ((y - y.mean()) @ (y - y.mean()))), beta


def stats(d, cat, sample):
    s = d.star.to_numpy(float)
    y = d.log10_len.to_numpy(float)
    one = np.ones_like(s)
    r2_lin, b_lin = r2_fit(np.column_stack([one, s]), y)
    r2_quad, b_quad = r2_fit(np.column_stack([one, s, s * s]), y)
    r2_fac, _ = r2_fit(np.column_stack([(s == k).astype(float) for k in range(1, 6)]), y)
    # within product: demean both variables by product (products with >= 2 reviews)
    g = d.groupby("product_id")
    keep = g.star.transform("size") >= 2
    dw = d[keep]
    sw = dw.star - dw.groupby("product_id").star.transform("mean")
    yw = dw.log10_len - dw.groupby("product_id").log10_len.transform("mean")
    r_within = float(np.corrcoef(sw, yw)[0, 1]) if sw.std() > 0 else np.nan
    return {
        "category": cat, "sample": sample, "n": len(d),
        "pearson_r_star_log10len": float(np.corrcoef(s, y)[0, 1]),
        "spearman_rho_star_len": float(d.star.rank().corr(d.review_length.rank())),
        "slope_log10len_per_star": float(b_lin[1]),
        "r2_linear": r2_lin, "r2_quadratic": r2_quad, "r2_star_factor": r2_fac,
        "quad_b1": float(b_quad[1]), "quad_b2": float(b_quad[2]),
        "quad_peak_star": float(-b_quad[1] / (2 * b_quad[2])) if b_quad[2] != 0 else np.nan,
        "within_product_r": r_within, "n_within": int(len(dw)),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--category", required=True)
    ap.add_argument("--input", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--min-votes", type=int, default=5)
    a = ap.parse_args()
    t0 = time.time()
    os.makedirs(a.outdir, exist_ok=True)

    parts = []
    for ch in pd.read_csv(a.input, sep="\t", quoting=csv.QUOTE_NONE, usecols=COLS, dtype=str,
                          chunksize=1_000_000, on_bad_lines="skip"):
        for c in ("star_rating", "total_votes", "review_length"):
            ch[c] = pd.to_numeric(ch[c], errors="coerce")
        ch = ch[ch.star_rating.isin([1, 2, 3, 4, 5]) & (ch.review_length > 0)
                & ch.product_id.notna()]
        parts.append(pd.DataFrame({"product_id": ch.product_id,
                                   "star": ch.star_rating.astype(int),
                                   "review_length": ch.review_length.astype(float),
                                   "total_votes": ch.total_votes.fillna(0)}))
    d = pd.concat(parts, ignore_index=True)
    d["log10_len"] = np.log10(d.review_length)
    cat = a.category

    rows, by_star = [], []
    for sample, sub in (("all_reviews", d), (f"votes_ge_{a.min_votes}", d[d.total_votes >= a.min_votes])):
        rows.append(stats(sub, cat, sample))
        g = sub.groupby("star")
        by_star.append(pd.DataFrame({
            "category": cat, "sample": sample, "star": g.size().index, "n": g.size().values,
            "mean_len": g.review_length.mean().values, "median_len": g.review_length.median().values,
            "mean_log10_len": g.log10_len.mean().values}))
    out = pd.DataFrame(rows)
    out["sec_total"] = round(time.time() - t0)
    out.to_csv(f"{a.outdir}/{cat}_lenstar.csv", index=False)
    pd.concat(by_star).to_csv(f"{a.outdir}/{cat}_lenstar_by_star.csv", index=False)
    print(out.round(3).to_string(), flush=True)


if __name__ == "__main__":
    main()
