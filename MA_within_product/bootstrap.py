#!/usr/bin/env python3
"""Product-level (cluster) bootstrap of low- vs high-rated review length.
One CHTC job = one category x one shard of replicates.

Input: <cat>_products.csv.gz from summarize_products.py (one row per product holding
sums, so a resampled set of products gives exact pooled means).
Each replicate draws products with replacement (multinomial counts c_p) and computes,
for each stratum (all, pre2014, post2014, verified, unverified):

  pooled_ratio      mean length(1-2 stars) / mean length(4-5 stars), all reviews pooled
  pooled_diff       same as a difference, in characters
  pooled_geo_ratio  10^(mean log10 length low - mean log10 length high), pooled
  within_geo_ratio  10^(average over products of [mean log10 low - mean log10 high]),
                    only products with >= k low AND >= k high reviews (same-product comparison)
  within_share      share of those products whose low reviews are longer
  within_median     10^(median over products of the log10 difference)
  within_med_gap    median over products of (median length low - median length high), chars
                    (stratum "all" only)
Shard 0 also writes the point estimate (rep = -1, every product counted once).
"""
import argparse
import os
import time
import zlib

import numpy as np
import pandas as pd

STRATA = ["all", "pre2014", "post2014", "verified", "unverified"]


def wmedian(x, w):
    keep = w > 0
    x, w = x[keep], w[keep]
    if len(x) == 0:
        return np.nan
    o = np.argsort(x)
    cw = np.cumsum(w[o])
    return float(x[o][np.searchsorted(cw, 0.5 * cw[-1])])


def stats(P, c, k):
    rows = []
    for s in STRATA:
        nl, nh = P[f"n_low_{s}"], P[f"n_high_{s}"]
        L = (c * P[f"len_low_{s}"]).sum() / max((c * nl).sum(), 1e-12)
        H = (c * P[f"len_high_{s}"]).sum() / max((c * nh).sum(), 1e-12)
        gl = (c * P[f"log_low_{s}"]).sum() / max((c * nl).sum(), 1e-12)
        gh = (c * P[f"log_high_{s}"]).sum() / max((c * nh).sum(), 1e-12)
        m = (nl >= k) & (nh >= k)
        d = P[f"log_low_{s}"][m] / nl[m] - P[f"log_high_{s}"][m] / nh[m]
        cm = c[m]
        tot = cm.sum()
        r = dict(stratum=s, pooled_ratio=L / H if H > 0 else np.nan, pooled_diff=L - H,
                 pooled_geo_ratio=10 ** (gl - gh),
                 within_geo_ratio=10 ** ((cm * d).sum() / tot) if tot > 0 else np.nan,
                 within_share=(cm * (d > 0)).sum() / tot if tot > 0 else np.nan,
                 within_median=10 ** wmedian(d, cm) if tot > 0 else np.nan,
                 n_matched=int(m.sum()))
        if s == "all":
            gap = P["med_low_all"][m] - P["med_high_all"][m]
            r["within_med_gap"] = wmedian(gap, cm) if tot > 0 else np.nan
        rows.append(r)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--category", required=True)
    ap.add_argument("--products", required=True, help="<cat>_products.csv.gz")
    ap.add_argument("--shard", type=int, required=True)
    ap.add_argument("--reps", type=int, default=200, help="replicates in this shard")
    ap.add_argument("--min-k", type=int, default=3, help="min low AND high reviews per product")
    ap.add_argument("--seed", type=int, default=405)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    t0 = time.time()
    df = pd.read_csv(a.products)
    P = {c: df[c].to_numpy(float) for c in df.columns if c != "product_id"}
    n = len(df)
    # independent stream per (category, shard)
    rng = np.random.default_rng([a.seed, zlib.crc32(a.category.encode()), a.shard])

    rows = []
    if a.shard == 0:
        for r in stats(P, np.ones(n), a.min_k):
            rows.append(dict(rep=-1, **r))
    for b in range(a.reps):
        c = rng.multinomial(n, np.full(n, 1.0 / n)).astype(float)
        for r in stats(P, c, a.min_k):
            rows.append(dict(rep=a.shard * a.reps + b, **r))
    out = pd.DataFrame(rows)
    out.insert(0, "category", a.category)
    out["min_k"] = a.min_k
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    out.to_csv(a.out, index=False)
    print(f"{a.category} shard {a.shard}: {n:,} products, {a.reps} reps, "
          f"{time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
