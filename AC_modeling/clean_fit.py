#!/usr/bin/env python3
"""One CHTC job = one Amazon category.

Y = helpful_votes / total_votes. Models (all credibility-weighted):
  1. WLS linear regression      - main spec, equal-weight spec, trimmed-tail spec,
                                  time-interaction spec, year-fixed-effects spec;
                                  SEs clustered by product
  2. Binomial GLM (logit)       - LS's GLM, now with credibility weights; quasi-binomial SEs
  3. Histogram gradient boosting (ML comparison)

Earlier group work built into the model:
  * LS  : reliable sample total_votes >= 5, log10(review_length), binomial GLM
  * YJ  : mid-2014 structural break (level + slope); right-censored tail -> trimmed spec
  * CD  : inverted-U length by star -> star rating as a factor (5 stars = reference)
  * YM  : review mass concentrated in few products -> product popularity term + cluster SEs
  * Report: credibility weights  w = (verified ? 1.5 : 0.5) * (vine ? 0.5 : 1)

Input: the group's cleaned TSV from /staging (transferred by HTCondor), or, if --input
is missing, the raw Kaggle file downloaded on the execute node.
"""
import argparse
import csv
import json
import os
import re
import shutil
import sys
import time
import urllib.request
import zipfile
from collections import Counter

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.model_selection import train_test_split

URL = ("https://www.kaggle.com/api/v1/datasets/download/cynthiarempel/"
       "amazon-us-customer-reviews-dataset/amazon_reviews_us_{cat}_v1_00.tsv")
WANT = ["review_id", "product_id", "star_rating", "helpful_votes", "total_votes", "vine",
        "verified_purchase", "review_length", "review_body", "review_date"]
TAG = re.compile(r"<[^>]+>")
BREAK = pd.Timestamp("2014-07-01")      # YJ: first month fully inside the mid-2014 change
TRIM_FROM = pd.Timestamp("2015-03-01")  # YJ: drop last ~6 months (votes not yet accumulated)
FEATURES = ["star", "log10_len", "log_votes", "verified", "vine", "t_year", "post2014",
            "log_prod_n"]


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def peak_mem_gb():
    try:
        import resource  # Linux only (CHTC); KB units
        return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 2)
    except ImportError:
        return None


def download(cat, dest):
    req = urllib.request.Request(URL.format(cat=cat), headers={"User-Agent": "chtc-job"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=900) as r, open(dest, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            log(f"downloaded {os.path.getsize(dest) / 1e9:.2f} GB")
            return
        except Exception as e:  # network hiccup: back off and retry
            log(f"download attempt {attempt + 1} failed: {e}")
            time.sleep(30 * (attempt + 1))
    sys.exit("download failed")


def open_table(path):
    """Return a binary file handle for a .tsv or the .tsv inside a .zip."""
    if path.endswith(".zip"):
        zf = zipfile.ZipFile(path)
        return zf.open([n for n in zf.namelist() if n.endswith(".tsv")][0])
    return open(path, "rb")


def clean(path, min_votes, chunksize):
    with open_table(path) as fh:
        header = fh.readline().decode("utf-8").rstrip("\r\n").split("\t")
    cols = [c for c in WANT if c in header]
    has_len = "review_length" in cols
    if has_len and "review_body" in cols:
        cols.remove("review_body")  # cleaned data already has length; skip the heavy text
    if not has_len and "review_body" not in cols:
        sys.exit("need review_length or review_body column")
    log(f"columns used: {cols}")

    seen, parts, prod_n = set(), [], Counter()
    counts = {"raw": 0, "valid": 0, "dedup": 0, "kept": 0}
    with open_table(path) as fh:
        reader = pd.read_csv(fh, sep="\t", quoting=csv.QUOTE_NONE, usecols=cols, dtype=str,
                             chunksize=chunksize, on_bad_lines="skip",
                             encoding="utf-8", encoding_errors="replace")
        for ch in reader:
            counts["raw"] += len(ch)
            prod_n.update(ch.product_id.dropna().values)  # popularity uses ALL reviews
            for c in ["star_rating", "helpful_votes", "total_votes"]:
                ch[c] = pd.to_numeric(ch[c], errors="coerce")
            if has_len:
                length = pd.to_numeric(ch.review_length, errors="coerce")
            else:
                length = ch.review_body.fillna("").str.replace(TAG, " ", regex=True).str.strip().str.len()
            date = pd.to_datetime(ch.review_date, format="%Y-%m-%d", errors="coerce")
            ok = (ch.star_rating.isin([1, 2, 3, 4, 5])
                  & (ch.total_votes >= min_votes)
                  & (ch.helpful_votes >= 0) & (ch.helpful_votes <= ch.total_votes)
                  & ch.vine.isin(["Y", "N"]) & ch.verified_purchase.isin(["Y", "N"])
                  & ch.product_id.notna() & date.notna() & (length > 0))
            ch, length, date = ch[ok], length[ok], date[ok]
            counts["valid"] += len(ch)
            if "review_id" in ch:
                keep = ~ch.review_id.isin(seen) & ~ch.review_id.duplicated()
                ch, length, date = ch[keep], length[keep], date[keep]
                seen.update(ch.review_id)
            counts["dedup"] += len(ch)
            parts.append(pd.DataFrame({
                "product_id": ch.product_id,
                "helpful": ch.helpful_votes, "total_votes": ch.total_votes,
                "y": ch.helpful_votes / ch.total_votes,
                "star": ch.star_rating.astype(int),
                "verified": (ch.verified_purchase == "Y").astype(int),
                "vine": (ch.vine == "Y").astype(int),
                "review_length": length, "date": date,
            }))
            log(f"read {counts['raw']:,} rows, kept {counts['dedup']:,}")
    df = pd.concat(parts, ignore_index=True)
    counts["kept"] = len(df)
    yrs = (df.date - pd.Timestamp("2010-01-01")).dt.days / 365.25
    df["t_year"] = yrs                                         # linear trend, years since 2010
    df["post2014"] = (df.date >= BREAK).astype(int)            # YJ level shift
    df["post2014_slope"] = np.where(df.post2014 == 1, (df.date - BREAK).dt.days / 365.25, 0.0)
    df["year"] = df.date.dt.year
    df["year_g"] = df.year.clip(lower=2004)            # pool thin early years
    df["low_star"] = (df.star <= 2).astype(int)
    df["log10_len"] = np.log10(df.review_length)
    df["log_votes"] = np.log(df.total_votes)
    df["log_prod_n"] = np.log(df.product_id.map(prod_n).astype(float))
    return df, counts


def wr2(y, yhat, w):
    ybar = np.average(y, weights=w)
    return float(1 - np.sum(w * (y - yhat) ** 2) / np.sum(w * (y - ybar) ** 2))


def wrmse(y, yhat, w):
    return float(np.sqrt(np.average((y - yhat) ** 2, weights=w)))


def rhs(d):
    """Right-hand side; drop predictors that are constant in this category/subset."""
    terms = ["C(star, Treatment(5))"]
    terms += [v for v in ("log10_len", "log_votes", "verified", "vine", "t_year",
                          "post2014", "post2014_slope", "log_prod_n") if d[v].nunique() > 1]
    return " + ".join(terms)


def coef_table(fit, cat, model, spec, n):
    ci = fit.conf_int()
    return pd.DataFrame({"category": cat, "model": model, "spec": spec, "n": n,
                         "term": fit.params.index, "estimate": fit.params.values,
                         "se": fit.bse.values, "ci_low": ci[0].values, "ci_high": ci[1].values,
                         "p_value": fit.pvalues.values})


def fit_wls(d, weights, formula_rhs=None):
    groups = pd.factorize(d.product_id)[0]
    return smf.wls("y ~ " + (formula_rhs or rhs(d)), data=d, weights=weights).fit(
        cov_type="cluster", cov_kwds={"groups": groups})


# Did the mid-2014 change alter HOW length, low stars and verification relate to Y?
INTERACTIONS = ["log10_len:post2014", "low_star:post2014", "verified:post2014"]


def rhs_year_fe(d):
    """Year fixed effects (ref. 2012; years before 2004 pooled) instead of trend + break."""
    terms = ["C(star, Treatment(5))", "C(year_g, Treatment(2012))"]
    terms += [v for v in ("log10_len", "log_votes", "verified", "vine", "log_prod_n")
              if d[v].nunique() > 1]
    return " + ".join(terms)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--category", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--input", help="cleaned TSV (or Kaggle .zip); downloaded from Kaggle if absent")
    ap.add_argument("--min-votes", type=int, default=5, help="LS reliable sample: total_votes >= 5")
    ap.add_argument("--w-verified", default="1.5,0.5", help="weight if verified Y,N")
    ap.add_argument("--w-vine", default="0.5,1.0", help="weight if vine Y,N")
    ap.add_argument("--chunksize", type=int, default=500_000)
    ap.add_argument("--seed", type=int, default=405)
    a = ap.parse_args()
    t0 = time.time()
    cat = a.category
    os.makedirs(a.outdir, exist_ok=True)

    path = a.input
    if not path or not os.path.exists(path):
        path = f"{cat}.zip"
        download(cat, path)
    t_dl = time.time() - t0

    df, counts = clean(path, a.min_votes, a.chunksize)
    t_clean = time.time() - t0 - t_dl
    log(f"clean data: {len(df):,} rows")

    vy, vn = map(float, a.w_verified.split(","))
    iy, in_ = map(float, a.w_vine.split(","))
    df["w"] = np.where(df.verified == 1, vy, vn) * np.where(df.vine == 1, iy, in_)

    # ---- descriptive summaries ----
    g = df.groupby("star")
    by_star = pd.DataFrame({
        "n": g.size(), "mean_y": g.y.mean(),
        "wmean_y": (df.y * df.w).groupby(df.star).sum() / g.w.sum(),
        "mean_len": g.review_length.mean(), "median_len": g.review_length.median(),
    }).reset_index()
    by_year = df.groupby("year").agg(n=("y", "size"), mean_y=("y", "mean"),
                                     verified_share=("verified", "mean")).reset_index()
    for t in (by_star, by_year):
        t.insert(0, "category", cat)
    by_star.to_csv(f"{a.outdir}/{cat}_by_star.csv", index=False)
    by_year.to_csv(f"{a.outdir}/{cat}_by_year.csv", index=False)
    df.sample(min(len(df), 100_000), random_state=a.seed)[
        ["y", "star", "review_length", "verified", "vine", "total_votes", "year", "w"]
    ].assign(category=cat).to_csv(f"{a.outdir}/{cat}_sample.csv.gz", index=False)

    # ---- train/test split by product: test products are unseen ----
    prods = df.product_id.unique()
    tr_p, _ = train_test_split(prods, test_size=0.2, random_state=a.seed)
    is_tr = df.product_id.isin(set(tr_p))
    tr, te = df[is_tr], df[~is_tr]

    coefs = []
    # ---- model 1: WLS (main), plus two sensitivity specs ----
    wls = fit_wls(tr, tr.w)
    coefs.append(coef_table(wls, cat, "WLS", "main", len(tr)))
    coefs.append(coef_table(fit_wls(tr, np.ones(len(tr))), cat, "WLS", "equal_weights", len(tr)))
    trim = tr[tr.date < TRIM_FROM]
    coefs.append(coef_table(fit_wls(trim, trim.w), cat, "WLS", "trim_2015_tail", len(trim)))
    # time: interactions with the mid-2014 break, and year fixed effects
    inter = [t for t in INTERACTIONS if tr[t.split(":")[0]].nunique() > 1]
    coefs.append(coef_table(fit_wls(tr, tr.w, rhs(tr) + " + " + " + ".join(inter)),
                            cat, "WLS", "time_interactions", len(tr)))
    if (tr.year_g == 2012).any():
        coefs.append(coef_table(fit_wls(tr, tr.w, rhs_year_fe(tr)), cat, "WLS", "year_fe", len(tr)))
    with open(f"{a.outdir}/{cat}_wls_summary.txt", "w") as f:
        f.write(str(wls.summary()))
    pred_wls = wls.predict(te)
    log("WLS done")

    # ---- model 2: binomial GLM on helpful/total (LS), credibility weighted ----
    # quasi-binomial SEs (scale = Pearson X2); statsmodels' cluster SEs are not
    # supported together with var_weights, so this model is NOT product-clustered
    glm = smf.glm("y ~ " + rhs(tr), data=tr, family=sm.families.Binomial(),
                  var_weights=tr.total_votes * tr.w).fit(scale="X2")
    coefs.append(coef_table(glm, cat, "GLM_binomial", "main", len(tr)))
    pred_glm = glm.predict(te)
    log("GLM done")
    pd.concat(coefs).to_csv(f"{a.outdir}/{cat}_coef.csv", index=False)

    # ---- model 3: gradient boosting with the same weights ----
    hgb = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.1, max_leaf_nodes=63,
                                        early_stopping=True, random_state=a.seed)
    hgb.fit(tr[FEATURES], tr.y, sample_weight=tr.w)
    pred_hgb = hgb.predict(te[FEATURES])
    sub = te.sample(min(len(te), 50_000), random_state=a.seed)
    pi = permutation_importance(hgb, sub[FEATURES], sub.y, sample_weight=sub.w,
                                n_repeats=5, random_state=a.seed, n_jobs=1)
    pd.DataFrame({"category": cat, "feature": FEATURES, "importance": pi.importances_mean,
                  "sd": pi.importances_std}).to_csv(f"{a.outdir}/{cat}_hgb_importance.csv", index=False)
    log("HGB done")

    base = np.full(len(te), np.average(tr.y, weights=tr.w))
    rows = [{"category": cat, "model": name, "test_wR2": wr2(te.y, p, te.w),
             "test_wRMSE": wrmse(te.y, p, te.w)}
            for name, p in (("baseline_mean", base), ("WLS", pred_wls),
                            ("GLM_binomial", pred_glm), ("HGB", pred_hgb))]
    pd.DataFrame(rows).to_csv(f"{a.outdir}/{cat}_metrics.csv", index=False)

    meta = dict(category=cat, input=os.path.basename(path), **counts, n_train=len(tr),
                n_test=len(te), n_products=len(prods),
                input_gb=round(os.path.getsize(path) / 1e9, 3),
                sec_download=round(t_dl), sec_clean=round(t_clean),
                sec_total=round(time.time() - t0), peak_mem_gb=peak_mem_gb(),
                min_votes=a.min_votes, w_verified=a.w_verified, w_vine=a.w_vine)
    with open(f"{a.outdir}/{cat}_meta.json", "w") as f:
        json.dump(meta, f, indent=1)
    log(json.dumps(meta))


if __name__ == "__main__":
    main()
