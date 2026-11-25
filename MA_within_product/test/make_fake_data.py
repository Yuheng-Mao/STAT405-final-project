#!/usr/bin/env python3
"""Fake cleaned-format TSVs with a KNOWN answer, for testing the pipeline off CHTC.

Products differ in 'complexity' c: complex products get longer reviews AND more low
stars, so the pooled low/high gap is larger than the true within-product gap.
True within-product effect on log10(length) vs 5 stars:
  1 star +0.05, 2 stars +0.12, 3 stars +0.10, 4 stars +0.08.
"""
import argparse
import os

import numpy as np
import pandas as pd

TRUE = {1: 0.05, 2: 0.12, 3: 0.10, 4: 0.08, 5: 0.0}
COLS = ["product_id", "product_parent", "product_title", "product_category", "star_rating",
        "helpful_votes", "total_votes", "vine", "verified_purchase", "review_headline",
        "review_length", "review_date"]


def make(cat, n_prod, rng):
    c = rng.normal(size=n_prod)
    size = np.minimum(rng.zipf(1.8, n_prod), 3000)
    pid = np.repeat(np.arange(n_prod), size)
    cc = c[pid]
    n = len(pid)
    # star probabilities shift toward low stars for complex products
    logits = np.column_stack([-1.5 + 0.6 * cc, -2.2 + 0.4 * cc, -1.6 + 0.2 * cc,
                              -0.6 + 0 * cc, 0.6 - 0.3 * cc])
    p = np.exp(logits)
    p /= p.sum(1, keepdims=True)
    star = (p.cumsum(1) > rng.random(n)[:, None]).argmax(1) + 1
    loglen = 2.2 + 0.3 * cc + np.vectorize(TRUE.get)(star) + rng.normal(0, 0.35, n)
    length = np.maximum(1, np.round(10 ** loglen)).astype(int)
    total = rng.poisson(np.exp(rng.normal(0, 1.2, n)))
    helpful = rng.binomial(total, np.clip(0.4 + 0.08 * star / 5 + 0.1 * (loglen - 2.2), 0, 1))
    days = rng.integers(0, (pd.Timestamp("2015-08-31") - pd.Timestamp("2005-01-01")).days, n)
    date = (pd.Timestamp("2005-01-01") + pd.to_timedelta(days, "D")).strftime("%Y-%m-%d")
    df = pd.DataFrame({
        "product_id": [f"B{q:09d}" for q in pid],
        "product_parent": pid // 2 + 1000,
        "product_title": [f"Fake {cat} product {q}" for q in pid],
        "product_category": cat, "star_rating": star, "helpful_votes": helpful,
        "total_votes": total, "vine": np.where(rng.random(n) < 0.02, "Y", "N"),
        "verified_purchase": np.where(rng.random(n) < 0.8, "Y", "N"),
        "review_headline": "Fake", "review_length": length, "review_date": date,
    })[COLS]
    # a few broken rows like the real cleaned files (misaligned columns)
    bad = df.sample(20, random_state=1).copy()
    bad["star_rating"], bad["review_date"] = "2", "5"
    return pd.concat([df, bad])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--products", type=int, default=20000)
    ap.add_argument("categories", nargs="+")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    for i, cat in enumerate(a.categories):
        d = make(cat, a.products, np.random.default_rng(i))
        d.to_csv(f"{a.outdir}/amazon_reviews_us_{cat}_v1_00.tsv", sep="\t", index=False)
        print(cat, len(d))
