#!/usr/bin/env python3
"""One CHTC job = one category.  Sums needed to split the variance of log10(review length)
into parts explained by category, star rating and product (computed in aggregate_cat.py).

Output <cat>_catlen.json: n, sum and sum of squares of log10 length, the between-star and
between-product sums of squares inside this category, and length quantiles (all reviews).
"""
import argparse
import csv
import json
import os
import time

import numpy as np
import pandas as pd

QS = [0.10, 0.25, 0.50, 0.75, 0.90]


def between_ss(L, g):
    """sum over groups of n_g * (mean_g - overall mean)^2"""
    codes, _ = pd.factorize(g)
    n = np.bincount(codes)
    s = np.bincount(codes, weights=L)
    m = L.mean()
    return float((n * (s / n - m) ** 2).sum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--category", required=True)
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    t0 = time.time()

    cols = ["product_id", "star_rating", "review_length", "review_date"]
    pid, star, length, raw = [], [], [], 0
    for ch in pd.read_csv(a.input, sep="\t", quoting=csv.QUOTE_NONE, usecols=cols, dtype=str,
                          chunksize=1_000_000, on_bad_lines="skip", encoding="utf-8",
                          encoding_errors="replace"):
        raw += len(ch)
        s = pd.to_numeric(ch.star_rating, errors="coerce")
        n = pd.to_numeric(ch.review_length, errors="coerce")
        d = pd.to_datetime(ch.review_date, format="%Y-%m-%d", errors="coerce")
        ok = s.isin([1, 2, 3, 4, 5]) & (n > 0) & d.notna() & ch.product_id.notna()
        pid.append(ch.product_id[ok].to_numpy())
        star.append(s[ok].astype(np.int8).to_numpy())
        length.append(n[ok].astype(np.float64).to_numpy())
    pid, star, length = np.concatenate(pid), np.concatenate(star), np.concatenate(length)
    L = np.log10(length)
    m = L.mean()
    out = dict(
        category=a.category, rows_read=raw, n=int(len(L)),
        sum_log=float(L.sum()), sumsq_log=float((L ** 2).sum()),
        mean_log=float(m), ss_total_within_cat=float(((L - m) ** 2).sum()),
        ss_star=between_ss(L, star), ss_product=between_ss(L, pid),
        n_products=int(pd.Series(pid).nunique()),
        mean_len=float(length.mean()),
        quantiles={str(q): float(v) for q, v in zip(QS, np.quantile(length, QS))},
        sec=round(time.time() - t0, 1),
    )
    try:
        import resource
        out["peak_mem_gb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 2)
    except ImportError:
        pass
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
