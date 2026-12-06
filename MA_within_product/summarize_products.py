#!/usr/bin/env python3
"""MA - Compare reviews of the SAME product.  One CHTC job = one category.

Question: are low-rated reviews (1-2 stars) longer than high-rated reviews (4-5 stars)
when both describe the same product_id?  A pooled comparison mixes two things:
  (a) within a product, unhappy buyers may write more, and
  (b) some products (cameras, PCs) get long reviews AND more low stars.
Comparing reviews inside each product removes (b).

Outputs (all small) in --outdir:
  <cat>_products.csv.gz   one row per product: n, sum(length), sum(log10 length) for
                          low/high reviews, overall and by stratum (pre/post 2014-07,
                          verified/unverified) -> input of the parallel bootstrap jobs
  <cat>_fe_coef.csv       product fixed-effects (within) vs pooled regressions:
                            length model  : log10(length) ~ star + verified + vine + post2014
                            helpful model : helpful/total ~ star + log10(length) + log(votes)
                                            + verified + vine + trend + post2014  (votes >= 5)
                          credibility-weighted (main) and equal-weighted; SEs clustered by product
  <cat>_star_profile.csv  mean log10 length by star: raw, and product-demeaned
  <cat>_diff_hist.csv     histogram of per-product log10(low/high) differences
  <cat>_examples.csv      the most-reviewed products: low vs high review length
  <cat>_meta.json         rows, products, run time, peak memory

Earlier group work used here:
  AC : same top-10 categories, cleaned /staging files, credibility weight
       w = (verified ? 1.5 : 0.5) * (vine ? 0.5 : 1), helpful model spec, votes >= 5
  YJ : mid-2014 break (post2014 = review_date >= 2014-07-01)
  CD : inverted-U length by star -> star as a factor (5 = reference)
  YM : reviews concentrate in few products -> products are the resampling unit
Only numpy/pandas are needed (fits are done by hand: within-transformation + cluster SEs).
"""
import argparse
import csv
import json
import math
import os
import re
import sys
import time

import numpy as np
import pandas as pd

WANT = ["review_id", "product_id", "product_parent", "star_rating", "helpful_votes",
        "total_votes", "vine", "verified_purchase", "review_length", "review_body",
        "review_date"]
TAG = re.compile(r"<[^>]+>")
BREAK = pd.Timestamp("2014-07-01")          # YJ
STRATA = {                                  # stratum -> boolean column (None = all reviews)
    "all": None, "pre2014": "pre", "post2014": "post2014",
    "verified": "verified", "unverified": "unverified",
}
HIST_BINS = np.round(np.arange(-2.0, 2.0001, 0.1), 2)   # log10(low/high) per product


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def peak_mem_gb():
    try:
        import resource
        return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 2)
    except ImportError:
        return None


# ----------------------------------------------------------------------------- reading
def read_clean(path, chunksize):
    with open(path, "rb") as fh:
        header = fh.readline().decode("utf-8").rstrip("\r\n").split("\t")
    cols = [c for c in WANT if c in header]
    has_len = "review_length" in cols
    if has_len and "review_body" in cols:
        cols.remove("review_body")
    if not has_len and "review_body" not in cols:
        sys.exit("need review_length or review_body")
    log(f"columns used: {cols}")

    counts = dict(raw=0, valid=0, kept=0)
    seen, parts = set(), []
    reader = pd.read_csv(path, sep="\t", quoting=csv.QUOTE_NONE, usecols=cols, dtype=str,
                         chunksize=chunksize, on_bad_lines="skip", encoding="utf-8",
                         encoding_errors="replace")
    for ch in reader:
        counts["raw"] += len(ch)
        star = pd.to_numeric(ch.star_rating, errors="coerce")
        hv = pd.to_numeric(ch.helpful_votes, errors="coerce")
        tv = pd.to_numeric(ch.total_votes, errors="coerce")
        if has_len:
            length = pd.to_numeric(ch.review_length, errors="coerce")
        else:  # raw Kaggle file: strip HTML, count characters (same unit as cleaned files)
            length = ch.review_body.fillna("").str.replace(TAG, " ", regex=True).str.strip().str.len()
        date = pd.to_datetime(ch.review_date, format="%Y-%m-%d", errors="coerce")
        ok = (star.isin([1, 2, 3, 4, 5]) & (length > 0) & date.notna()
              & (hv >= 0) & (tv >= hv) & ch.vine.isin(["Y", "N"])
              & ch.verified_purchase.isin(["Y", "N"]) & ch.product_id.notna())
        ch, star, hv, tv, length, date = ch[ok], star[ok], hv[ok], tv[ok], length[ok], date[ok]
        counts["valid"] += len(ch)
        if "review_id" in ch:  # proposal: drop duplicate review IDs
            keep = ~ch.review_id.isin(seen) & ~ch.review_id.duplicated()
            ch, star, hv, tv, length, date = (x[keep] for x in (ch, star, hv, tv, length, date))
            seen.update(ch.review_id)
        parts.append(pd.DataFrame({
            "product_id": ch.product_id.values,
            "product_parent": (ch.product_parent.values if "product_parent" in ch
                               else ch.product_id.values),
            "star": star.astype(np.int8).values,
            "helpful": hv.astype(np.int32).values, "total_votes": tv.astype(np.int32).values,
            "verified": (ch.verified_purchase == "Y").astype(np.int8).values,
            "vine": (ch.vine == "Y").astype(np.int8).values,
            "length": length.astype(np.float32).values, "date": date.values,
        }))
        log(f"read {counts['raw']:,} rows, kept {sum(len(p) for p in parts):,}")
    df = pd.concat(parts, ignore_index=True)
    counts["kept"] = len(df)
    df["loglen"] = np.log10(df.length).astype(np.float64)
    df["post2014"] = (df.date >= BREAK).astype(np.int8)
    df["pre"] = 1 - df.post2014
    df["unverified"] = 1 - df.verified
    df["low"] = (df.star <= 2).astype(np.int8)
    df["high"] = (df.star >= 4).astype(np.int8)
    df["t_year"] = (df.date - pd.Timestamp("2010-01-01")).dt.days / 365.25
    df["pid"] = pd.factorize(df.product_id)[0]
    df["parent"] = pd.factorize(df.product_parent)[0]
    return df, counts


# ----------------------------------------------------------------------------- fitting
def group_mean(x, g, w, ng):
    return np.bincount(g, weights=w * x, minlength=ng) / np.bincount(g, weights=w, minlength=ng)


def wls_cluster(y, X, names, w, cluster, absorb=None):
    """Weighted LS with cluster-robust SEs.  absorb = group codes for fixed effects
    (within transformation, weighted demeaning).  Returns a coefficient table."""
    y, X, w = np.asarray(y, float), np.asarray(X, float), np.asarray(w, float)
    if absorb is not None:
        ng = absorb.max() + 1
        y = y - group_mean(y, absorb, w, ng)[absorb]
        X = X - np.column_stack([group_mean(X[:, j], absorb, w, ng)[absorb]
                                 for j in range(X.shape[1])])
    else:
        X = np.column_stack([np.ones(len(y)), X])
        names = ["Intercept"] + list(names)
    keep = X.std(axis=0) > 1e-12 if absorb is not None else np.ones(X.shape[1], bool)
    if absorb is None:
        keep[1:] = X[:, 1:].std(axis=0) > 1e-12
    X, names = X[:, keep], [n for n, k in zip(names, keep) if k]
    sw = np.sqrt(w)
    Xw, yw = X * sw[:, None], y * sw
    XtX_inv = np.linalg.pinv(Xw.T @ Xw)
    beta = XtX_inv @ (Xw.T @ yw)
    e = y - X @ beta
    # cluster scores: sum over clusters of x_i * w_i * e_i
    cl = pd.factorize(cluster)[0]
    G = cl.max() + 1
    S = np.column_stack([np.bincount(cl, weights=X[:, j] * w * e, minlength=G)
                         for j in range(X.shape[1])])
    n, k = X.shape
    adj = G / (G - 1) * (n - 1) / max(n - k, 1)
    V = XtX_inv @ (S.T @ S) @ XtX_inv * adj
    se = np.sqrt(np.diag(V))
    z = beta / se
    p = np.array([math.erfc(abs(v) / math.sqrt(2)) for v in z])
    return pd.DataFrame({"term": names, "estimate": beta, "se": se,
                         "ci_low": beta - 1.96 * se, "ci_high": beta + 1.96 * se,
                         "p_value": p, "n": n, "clusters": G})


def star_dummies(star):
    return np.column_stack([(star == s).astype(float) for s in (1, 2, 3, 4)]), \
        ["star1", "star2", "star3", "star4"]


def drop_singletons(d, key):
    return d[d.groupby(key)[key].transform("size") > 1]


def fit_models(df, cat):
    out = []

    def add(tab, outcome, model, spec, sample):
        tab.insert(0, "sample", sample)
        tab.insert(0, "spec", spec)
        tab.insert(0, "model", model)
        tab.insert(0, "outcome", outcome)
        tab.insert(0, "category", cat)
        out.append(tab)

    # ---- length model: does star rating predict length inside a product? ----
    d = drop_singletons(df, "pid")
    D, dn = star_dummies(d.star.values)
    X = np.column_stack([D, d.verified, d.vine, d.post2014])
    names = dn + ["verified", "vine", "post2014"]
    for spec, w in (("cred_weights", d.w.values), ("equal_weights", np.ones(len(d)))):
        add(wls_cluster(d.loglen, X, names, w, d.pid.values), "log10_length", "pooled", spec, "all")
        add(wls_cluster(d.loglen, X, names, w, d.pid.values, absorb=pd.factorize(d.pid)[0]),
            "log10_length", "product_FE", spec, "all")
        log(f"length model ({spec}) done")
    # same, merging product variants (product_parent)
    dp = drop_singletons(df, "parent")
    D, _ = star_dummies(dp.star.values)
    Xp = np.column_stack([D, dp.verified, dp.vine, dp.post2014])
    add(wls_cluster(dp.loglen, Xp, names, dp.w.values, dp.parent.values,
                    absorb=pd.factorize(dp.parent)[0]),
        "log10_length", "parent_FE", "cred_weights", "all")
    # report's matched sample: products with >= 3 low and >= 3 high reviews
    nl = df.groupby("pid").low.transform("sum")
    nh = df.groupby("pid").high.transform("sum")
    m = df[(nl >= 3) & (nh >= 3)]
    D, _ = star_dummies(m.star.values)
    Xm = np.column_stack([D, m.verified, m.vine, m.post2014])
    add(wls_cluster(m.loglen, Xm, names, m.w.values, m.pid.values,
                    absorb=pd.factorize(m.pid)[0]),
        "log10_length", "product_FE", "cred_weights", "matched_3x3")
    log("length models done")

    # ---- helpfulness model (AC's outcome) with and without product FE ----
    v = df[df.total_votes >= 5]
    v = drop_singletons(v, "pid")
    y = v.helpful / v.total_votes
    D, dn = star_dummies(v.star.values)
    Xh = np.column_stack([D, v.loglen, np.log(v.total_votes), v.verified, v.vine,
                          v.t_year, v.post2014])
    hn = dn + ["log10_length", "log_votes", "verified", "vine", "t_year", "post2014"]
    for spec, w in (("cred_weights", v.w.values), ("equal_weights", np.ones(len(v)))):
        add(wls_cluster(y, Xh, hn, w, v.pid.values), "helpful_ratio", "pooled", spec, "votes>=5")
        add(wls_cluster(y, Xh, hn, w, v.pid.values, absorb=pd.factorize(v.pid)[0]),
            "helpful_ratio", "product_FE", spec, "votes>=5")
    log("helpfulness models done")
    return pd.concat(out, ignore_index=True)


# ----------------------------------------------------------------------------- summaries
def product_table(df):
    """Wide product-level table for the bootstrap (sums, not means, so resampled
    products combine exactly)."""
    frames = []
    for s, col in STRATA.items():
        d = df if col is None else df[df[col] == 1]
        for grp in ("low", "high"):
            g = d[d[grp] == 1].groupby("pid")
            frames.append(pd.DataFrame({
                f"n_{grp}_{s}": g.size(),
                f"len_{grp}_{s}": g.length.sum(),
                f"log_{grp}_{s}": g.loglen.sum(),
            }))
    for grp in ("low", "high"):
        frames.append(df[df[grp] == 1].groupby("pid").length.median().rename(f"med_{grp}_all"))
    t = pd.concat(frames, axis=1)
    for c in t.columns:
        t[c] = t[c].fillna(0).astype(np.int32 if c.startswith("n_") else np.float64)
    t.insert(0, "product_id", df.drop_duplicates("pid").set_index("pid").product_id.reindex(t.index))
    t["n_reviews"] = df.groupby("pid").size().reindex(t.index).astype(np.int32)
    return t.reset_index(drop=True)


def star_profile(df, cat):
    """Mean log10 length by star: raw, and after removing each product's own mean
    (only products with >= 2 reviews)."""
    d = drop_singletons(df, "pid")
    dm = d.loglen - d.groupby("pid").loglen.transform("mean")
    raw = df.groupby("star").agg(n=("loglen", "size"), mean_log10=("loglen", "mean"),
                                 median_len=("length", "median"), mean_len=("length", "mean"))
    within = dm.groupby(d.star).mean().rename("within_dev_log10")
    t = raw.join(within).reset_index()
    t.insert(0, "category", cat)
    return t


def diff_hist(prod, cat, k=3):
    m = prod[(prod.n_low_all >= k) & (prod.n_high_all >= k)]
    d = m.log_low_all / m.n_low_all - m.log_high_all / m.n_high_all
    counts, _ = np.histogram(d.clip(HIST_BINS[0], HIST_BINS[-1] - 1e-9), bins=HIST_BINS)
    return pd.DataFrame({"category": cat, "bin_left": HIST_BINS[:-1], "bin_right": HIST_BINS[1:],
                         "count": counts, "n_products": len(m),
                         "share_low_longer": float((d > 0).mean()) if len(m) else np.nan,
                         "median_diff": float(d.median()) if len(m) else np.nan})


def examples(df, prod, path, cat, top=10):
    top_p = prod.nlargest(top, "n_reviews")
    ex = pd.DataFrame({
        "category": cat, "product_id": top_p.product_id.values,
        "n_reviews": top_p.n_reviews.values,
        "n_low": top_p.n_low_all.values, "n_high": top_p.n_high_all.values,
        "median_len_low": top_p.med_low_all.values, "median_len_high": top_p.med_high_all.values,
        "geo_ratio_low_high": 10 ** (top_p.log_low_all / top_p.n_low_all.clip(lower=1)
                                     - top_p.log_high_all / top_p.n_high_all.clip(lower=1)).values,
    })
    # titles: second light pass over two columns only
    titles, want = {}, set(ex.product_id)
    try:
        for ch in pd.read_csv(path, sep="\t", quoting=csv.QUOTE_NONE, dtype=str, chunksize=1_000_000,
                              usecols=["product_id", "product_title"], on_bad_lines="skip",
                              encoding="utf-8", encoding_errors="replace"):
            hit = ch[ch.product_id.isin(want)].drop_duplicates("product_id")
            titles.update(zip(hit.product_id, hit.product_title))
            if len(titles) == len(want):
                break
    except (ValueError, KeyError):
        pass
    ex.insert(2, "product_title", ex.product_id.map(titles).fillna("").str.slice(0, 60))
    return ex


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--category", required=True)
    ap.add_argument("--input", required=True, help="cleaned category TSV")
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--w-verified", default="1.5,0.5")
    ap.add_argument("--w-vine", default="0.5,1.0")
    ap.add_argument("--chunksize", type=int, default=1_000_000)
    a = ap.parse_args()
    t0, cat = time.time(), a.category
    os.makedirs(a.outdir, exist_ok=True)

    df, counts = read_clean(a.input, a.chunksize)
    t_read = time.time() - t0
    vy, vn = map(float, a.w_verified.split(","))
    iy, in_ = map(float, a.w_vine.split(","))
    df["w"] = np.where(df.verified == 1, vy, vn) * np.where(df.vine == 1, iy, in_)

    prod = product_table(df)
    prod.to_csv(f"{a.outdir}/{cat}_products.csv.gz", index=False, float_format="%.6g")
    log(f"product table: {len(prod):,} products")
    star_profile(df, cat).to_csv(f"{a.outdir}/{cat}_star_profile.csv", index=False)
    diff_hist(prod, cat).to_csv(f"{a.outdir}/{cat}_diff_hist.csv", index=False)
    examples(df, prod, a.input, cat).to_csv(f"{a.outdir}/{cat}_examples.csv", index=False)
    fit_models(df, cat).to_csv(f"{a.outdir}/{cat}_fe_coef.csv", index=False)

    both = (prod.n_low_all > 0) & (prod.n_high_all > 0)
    meta = dict(category=cat, input=os.path.basename(a.input),
                input_gb=round(os.path.getsize(a.input) / 1e9, 3), **counts,
                n_low=int(df.low.sum()), n_high=int(df.high.sum()),
                n_products=int(df.pid.max() + 1), n_products_low_and_high=int(both.sum()),
                n_products_3x3=int(((prod.n_low_all >= 3) & (prod.n_high_all >= 3)).sum()),
                share_reviews_in_3x3=round(float(prod.n_reviews[(prod.n_low_all >= 3)
                                                 & (prod.n_high_all >= 3)].sum() / len(df)), 4),
                sec_read=round(t_read), sec_total=round(time.time() - t0),
                peak_mem_gb=peak_mem_gb(), w_verified=a.w_verified, w_vine=a.w_vine)
    with open(f"{a.outdir}/{cat}_meta.json", "w") as f:
        json.dump(meta, f, indent=1)
    log(json.dumps(meta))


if __name__ == "__main__":
    main()
