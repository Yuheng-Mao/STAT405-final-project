"""
time_trend_analysis.py -- time-trend analysis of the Amazon reviews data, organised by the questions a
time-series model has to answer.  Each question has the test(s) that answer it, and a figure and/or a table.

Variables (product category is not analysed): number of reviews, mean star rating, review length (median, and the
share of very short reviews, length <= SHORT_LEN), verified-purchase share, vine share, and the target
helpful share = helpful_votes / total_votes (mean over reviews with at least one vote; as a ratio it does not grow
with review age, but reviews with votes are a selected group, so the share of reviews with votes is tracked too).

Two steps, so it scales to many / large category files:
  1. aggregate : read each TSV in chunks -> a few small count tables (per category; month / day / weekday).
  2. analyse   : pool them and run the questions below.

Q1  How much data is there, and is it reliable?          q1_coverage.png, q1_coverage_by_year.tsv
Q2  Do the series need a trend term?                      q2_trend_overview.png, q2_trend_tests.tsv
Q3  Do they need seasonal terms?                          q3_seasonality.png, q3_seasonality.tsv
Q4  Are there abrupt changes (mid-2014; others)?          q4_mid2014.png, q4_mid2014_dates.tsv,
                                                          q4_breaks.png, q4_breaks.tsv, q4_breaks_sensitivity.tsv
Q5  What is left after trend, season and breaks?          q5_residual_acf.png, q5_residuals.tsv
Q6  Should the series be modelled together?               q6_residual_correlations.tsv
Also: monthly_series.tsv = the pooled monthly series themselves (input for the model).

Model behind Q2-Q6, fitted to each pooled monthly series (numpy only, no scipy / statsmodels):
  value = trend + 11 month dummies + mid-2014 intervention (level + slope) [+ verified dip window]
          + extra breaks (level + slope) found by a bootstrap-calibrated scan, + autocorrelated noise.
All months with enough reviews are used (the longest unbroken run; --diag-from only to start later). The break scan
leaves TRIM_LEFT / TRIM_RIGHT months at the ends and KNOWN_GAP months around mid-2014 unscanned, because a break needs
enough months on both sides to be estimated; those months still enter the model. Shaded bands = +/- 2 standard
errors, treating reviews as independent (sampling noise only).
"""

import argparse
import glob
import math
import os

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib.colors import LinearSegmentedColormap

DATA_DIR = os.path.join("..", "cleaned_dataset")
FIG_DIR = "figures"

START = pd.Timestamp("1995-01-01")  # reset by init_window() to the first year in the data
LAST_MONTH = pd.Timestamp("2015-08-01")  # dataset ends 2015-08-31 (2015 = Jan-Aug)
LAST_FULL_WEEK = pd.Timestamp("2015-08-30")  # weeks end on Sunday; drop the 1-day last week
ZOOM_START = pd.Timestamp("2012-01-01")  # window for the weekly / very-short-review panels
MONTHS = pd.date_range(START, LAST_MONTH, freq="MS")
DATA_FIRST_YEAR = 1995  # the Amazon US reviews dataset covers 1995-2015
SEASON_YEARS = [2010, 2011, 2012, 2013, 2014]  # complete years with enough data (weekday profile)
MIN_N = 50  # don't use / draw a point backed by fewer reviews than this
MIN_VINE = 10  # the vine series starts in the first month with at least this many vine reviews
ROLL = 6  # months in the rolling window for smoothed lines
SHORT_LEN = 20  # "very short review" = review_length <= this (units as in the data)
BAND_NOTE = "Shaded band = +/-2 standard errors (reviews treated as independent)."

# ---- look (reference palette: slots 1-3 for series, blue<->red diverging) ----
SURFACE, INK, INK2, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#8a8985", "#e6e5e1"
BASELINE_SHADE = "#f1f0ec"
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
DIVERGING = LinearSegmentedColormap.from_list("div", ["#e34948", SURFACE, "#2a78d6"])
MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
DOW_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
CAT_COLORS = {}  # category -> colour, filled in main() so a category keeps its colour everywhere

KEYS = {
    "monthly": ["category", "ym"],
    "lengths": ["category", "ym", "verified", "review_length"],
    "dow": ["category", "year", "dow"],
    "daily": ["category", "date"],
}
MONTHLY_COLS = ["n", "star_sum", "star_sq", "verified", "short", "short_verified", "vine", "has_votes", "ratio_sum", "ratio_sq"]

# the modelled monthly series: name -> (label, kind); kind says how a value is shown (log10 -> %, share -> pp, level)
DIAG_SERIES = {
    "volume_log10": ("Reviews per month", "log"),
    "mean_star": ("Mean star rating", "level"),
    "median_length_log10": ("Median review length", "log"),
    "share_very_short": (f"Share very short (<= {SHORT_LEN})", "share"),
    "share_verified": ("Share verified purchase", "share"),
    "share_vine": ("Share vine", "share"),
    "helpful_share": ("Helpful share (target)", "share"),
    "share_with_votes": ("Share with votes", "share"),
}


# =============================================================================
# Step 1: aggregate
# =============================================================================
def aggregate_file(path, chunksize=500_000):
    cols = ["product_category", "star_rating", "helpful_votes", "total_votes", "vine",
            "verified_purchase", "review_length", "review_date"]
    parts = {k: [] for k in KEYS}
    for ch in pd.read_csv(path, sep="\t", quoting=3, usecols=cols, chunksize=chunksize):
        ch = ch.rename(columns={"product_category": "category"})
        ch["date"] = ch["review_date"]
        ch["ym"] = ch["review_date"].str[:7]
        ch["year"] = ch["review_date"].str[:4].astype(int)
        ch["dow"] = pd.to_datetime(ch["review_date"], format="%Y-%m-%d").dt.dayofweek
        total, star = ch["total_votes"], ch["star_rating"]
        ch["n"] = 1
        ch["star_sum"] = star
        ch["star_sq"] = star * star
        ch["verified"] = (ch["verified_purchase"] == "Y").astype(int)
        ch["vine"] = (ch["vine"] == "Y").astype(int)
        ch["has_votes"] = (total > 0).astype(int)
        ch["short"] = (ch["review_length"] <= SHORT_LEN).astype(int)
        ch["short_verified"] = ch["verified"] * ch["short"]
        # helpful share of each review that received at least one vote (summed here, averaged later)
        ratio = np.where(total > 0, (ch["helpful_votes"] / total.clip(lower=1)).clip(0, 1), 0.0)
        ch["ratio_sum"] = ratio
        ch["ratio_sq"] = ratio * ratio

        parts["monthly"].append(ch.groupby(KEYS["monthly"], as_index=False)[MONTHLY_COLS].sum())
        parts["lengths"].append(ch.groupby(KEYS["lengths"]).size().rename("n").reset_index())
        parts["dow"].append(ch.groupby(KEYS["dow"], as_index=False)[["n"]].sum())
        parts["daily"].append(
            ch.groupby(KEYS["daily"], as_index=False)[["n", "short", "star_sum", "verified"]].sum()
        )
    return {k: combine(v, k) for k, v in parts.items()}


def combine(frames, name):
    return pd.concat(frames, ignore_index=True).groupby(KEYS[name], as_index=False).sum()


def save_tables(tables, base, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    for name, df in tables.items():
        df.to_csv(os.path.join(out_dir, f"{base}.{name}.tsv"), sep="\t", index=False)


def load_tables(agg_dir):
    tables = {}
    for name in KEYS:
        files = sorted(glob.glob(os.path.join(agg_dir, f"*.{name}.tsv")))
        if not files:
            raise SystemExit(f"No *.{name}.tsv in {agg_dir} (aggregate tables from an older version? re-run step 1)")
        tables[name] = combine([pd.read_csv(f, sep="\t") for f in files], name)
    missing = [c for c in MONTHLY_COLS if c not in tables["monthly"].columns]
    if missing:
        raise SystemExit(f"Aggregate tables in {agg_dir} lack {missing} (older version?); re-run step 1")
    return tables


# =============================================================================
# Helpers: views and series
# =============================================================================
def view(tables, cats=None):
    """Pool the given categories (list) or all of them (None); drops the category column."""
    out = {}
    for name, df in tables.items():
        if cats is not None:
            df = df[df["category"].isin(cats)]
        keys = [k for k in KEYS[name] if k != "category"]
        out[name] = df.groupby(keys, as_index=False).sum(numeric_only=True)
    return out


def monthly_frame(v):
    m = v["monthly"].copy()
    m.index = pd.to_datetime(m.pop("ym") + "-01")
    return m.reindex(MONTHS, fill_value=0)


def roll_band(m, num, den="n", sq=None):
    """(estimate, standard error) of a rolling mean num/den. With `sq` (column of squared values) the standard error
    is that of a mean; without it, that of a share (binomial)."""
    cols = list(dict.fromkeys([den, num] + ([sq] if sq else [])))
    r = m[cols].rolling(ROLL, min_periods=1).sum()
    n = r[den].where(r[den] > 0)
    s = r[num] / n
    if sq:
        se = np.sqrt((r[sq] / n - s**2).clip(lower=0) / n)
    else:
        se = np.sqrt((s * (1 - s)).clip(lower=0) / n)
    ok = r[den] >= MIN_N
    return s.where(ok), se.where(ok)


def wquant(counts, qs):
    """Exact quantiles from a Series of counts indexed by value."""
    counts = counts.sort_index()
    cum = counts.cumsum().to_numpy()
    idx = np.minimum(np.searchsorted(cum, np.array(qs) * cum[-1]), len(cum) - 1)
    return counts.index.to_numpy()[idx]


def length_quantiles_monthly(v, qs=(0.25, 0.5, 0.75), min_len=0):
    """Rolling-window length quantiles per month (reviews with length >= min_len), from exact counts."""
    L = v["lengths"]
    L = L[L["review_length"] >= min_len]
    by_month = {ym: g.set_index("review_length")["n"] for ym, g in L.groupby("ym")}
    rows = []
    for t in MONTHS:
        keys = [(t - pd.DateOffset(months=i)).strftime("%Y-%m") for i in range(ROLL)]
        parts = [by_month[k] for k in keys if k in by_month]
        c = pd.concat(parts).groupby(level=0).sum() if parts else None
        rows.append(wquant(c, qs) if c is not None and c.sum() >= MIN_N else [np.nan] * len(qs))
    return pd.DataFrame(rows, index=MONTHS, columns=list(qs))


def yearly_totals(tables, cats=None):
    """Reviews per year over the whole dataset (DATA_FIRST_YEAR..2015), zero-filled."""
    mo = tables["monthly"]
    if cats is not None:
        mo = mo[mo["category"].isin(cats)]
    year = mo["ym"].str[:4].astype(int)
    return mo.groupby(year)["n"].sum().reindex(range(DATA_FIRST_YEAR, 2016), fill_value=0)


def init_window(first_year):
    """Window = Jan of the first year with any review .. Aug 2015 (nothing is cut)."""
    global START, MONTHS
    START = pd.Timestamp(f"{first_year}-01-01")
    MONTHS = pd.date_range(START, LAST_MONTH, freq="MS")


def category_year_counts(tables):
    mo = tables["monthly"]
    year = mo["ym"].str[:4].astype(int)
    return mo.groupby([mo["category"], year])["n"].sum().unstack(fill_value=0)


def eligible_categories(tables, year_from, year_to):
    """Categories with at least max(MIN_N, 1) reviews in EVERY year year_from..year_to."""
    cy = category_year_counts(tables)
    cy = cy.reindex(columns=list(range(year_from, year_to + 1)), fill_value=0)
    return set(cy.index[(cy >= max(MIN_N, 1)).all(axis=1)])


def monthly_series(v):
    """The pooled monthly series in DIAG_SERIES (+ n). A month is NaN where it has too few reviews (or, for vine,
    before the program shows up; for the helpful share, too few reviews with votes)."""
    m = monthly_frame(v)
    L = v["lengths"].groupby(["ym", "review_length"])["n"].sum()
    med = {pd.Timestamp(ym + "-01"): float(wquant(g.droplevel(0), [0.5])[0]) for ym, g in L.groupby(level=0)}
    med = pd.Series(med).reindex(MONTHS)
    floor = max(MIN_N, 1)
    n = m["n"].where(m["n"] >= floor)
    S = pd.DataFrame(index=MONTHS)
    S["n"] = m["n"]
    S["volume_log10"] = np.log10(n)
    S["mean_star"] = m["star_sum"] / n
    S["median_length_log10"] = np.log10(med.where(med > 0)).where(n.notna())
    S["share_very_short"] = m["short"] / n
    S["share_verified"] = m["verified"] / n
    vine_on = m["vine"] >= MIN_VINE
    vine_start = vine_on.idxmax() if vine_on.any() else None
    S["share_vine"] = (m["vine"] / n).where(S.index >= vine_start) if vine_start is not None else np.nan
    S["helpful_share"] = m["ratio_sum"] / m["has_votes"].where(m["has_votes"] >= floor)
    S["share_with_votes"] = m["has_votes"] / n
    return S


def longest_run(s):
    """Longest stretch of consecutive months without a missing value (the model needs a regular monthly series)."""
    ok = s.notna().to_numpy()
    best, i = (0, 0), 0
    while i < len(ok):
        if ok[i]:
            j = i
            while j < len(ok) and ok[j]:
                j += 1
            if j - i > best[1] - best[0]:
                best = (i, j)
            i = j
        else:
            i += 1
    return s.iloc[best[0]:best[1]]


# =============================================================================
# Helpers: drawing
# =============================================================================
def setup_style():
    plt.rcParams.update(
        {
            "figure.facecolor": SURFACE,
            "axes.facecolor": SURFACE,
            "savefig.facecolor": SURFACE,
            "text.color": INK2,
            "axes.labelcolor": INK2,
            "xtick.color": INK2,
            "ytick.color": INK2,
            "axes.edgecolor": MUTED,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "axes.grid.axis": "y",
            "grid.color": GRID,
            "grid.linewidth": 0.8,
            "axes.axisbelow": True,
            "font.size": 9.5,
            "axes.titlesize": 10,
            "axes.titleweight": "bold",
            "axes.titlecolor": INK,
            "axes.titlelocation": "left",
            "legend.frameon": False,
            "lines.linewidth": 2.0,
            "lines.solid_capstyle": "round",
        }
    )


def styles(labels):
    if len(labels) == 1:
        return {labels[0]: dict(color=SERIES[0], lw=2.2)}
    if len(labels) > len(SERIES):
        raise SystemExit("Too many categories to overlay; filter to <= 7 or use small multiples.")
    st = {labels[0]: dict(color=INK2, lw=2.6)}  # pooled
    for i, lab in enumerate(labels[1:]):
        st[lab] = dict(color=CAT_COLORS.get(lab, SERIES[i]), lw=1.8)
    return st


def pct(ax, decimals=0):
    ax.yaxis.set_major_formatter(mticker.PercentFormatter(1.0, decimals=decimals))
    if decimals == 0:  # whole-percent ticks only, otherwise 2.5% / 7.5% / 12.5% are printed rounded (2%, 8%, 13%)
        ax.yaxis.set_major_locator(mticker.MaxNLocator(nbins="auto", steps=[1, 2, 5, 10]))


def time_axis(ax, start=None):
    start = START if start is None else start
    span = LAST_MONTH.year - start.year
    ax.xaxis.set_major_locator(mdates.YearLocator(base=1 if span <= 10 else 2 if span <= 20 else 5))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.set_xlim(start, LAST_MONTH + pd.Timedelta(days=45))


def draw_lines(ax, groups, getter, start=None, legend=True):
    """getter(v) -> Series, or (Series, standard error) to also draw a +/-2 SE band."""
    st = styles(list(groups))
    for lab, v in groups.items():
        out = getter(v)
        if isinstance(out, tuple):
            s, se = out
            ax.fill_between(s.index, (s - 2 * se).values, (s + 2 * se).values, color=st[lab]["color"], alpha=0.16, linewidth=0)
        else:
            s = out
        ax.plot(s.index, s.values, label=lab, **st[lab])
    time_axis(ax, start)
    if legend and len(groups) > 1:
        ax.legend(loc="best", fontsize=8.5)


def finish(fig, title, sub, path, note=None):
    h = fig.get_size_inches()[1]
    fig.tight_layout(rect=(0, 0.5 / h, 1, 1 - 0.85 / h))
    fig.text(0.01, 1 - 0.30 / h, title, fontsize=14, fontweight="bold", color=INK, va="center")
    fig.text(0.01, 1 - 0.58 / h, sub, fontsize=9, color=INK2, va="center")
    if note:
        fig.text(0.01, 0.22 / h, note, fontsize=8, color=MUTED, va="center")
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print("saved", path)


def _label_of(groups, v):
    for lab, g in groups.items():
        if g is v:
            return lab


def show(kind, x):
    """Model-scale value -> display scale (log10 -> % change, share -> percentage points, level unchanged)."""
    x = np.asarray(x, float)
    return (10**x - 1) * 100 if kind == "log" else x * 100 if kind == "share" else x


UNIT = {"log": "% vs an average month", "share": "percentage points", "level": "stars"}


# =============================================================================
# Q1  How much data is there, and is it reliable?
#     -> a figure of the volume per year (log scale) and a table.  No reviews are cut.
# =============================================================================
def fig_coverage(tables, sub, path):
    yearly = yearly_totals(tables)
    mo = tables["monthly"]
    year = mo["ym"].str[:4].astype(int)
    ncat = (mo[mo["n"] > 0].groupby(year[mo["n"] > 0])["category"].nunique().reindex(yearly.index, fill_value=0))
    cum = yearly.cumsum() / yearly.sum()

    fig, (a, b) = plt.subplots(1, 2, figsize=(16, 5.2), gridspec_kw={"width_ratios": [1.7, 1]})
    bars = a.bar(yearly.index, yearly.values, width=0.7, color=SERIES[0])
    bars[-1].set_alpha(0.5)
    bars[-1].set_hatch("///")
    for y, n in zip(yearly.index, yearly.values):
        if n > 0:
            a.text(y, n, f"{n:,}", ha="center", va="bottom", fontsize=7.5, rotation=90)
    a.set_yscale("log")
    a.set_ylim(bottom=0.8, top=max(yearly.max() * 8, 10))
    a.set_xticks(list(yearly.index))
    a.set_xticklabels([f"{y}{'*' if y == 2015 else ''}\n{k}" for y, k in zip(yearly.index, ncat.values)], fontsize=8)
    a.set_title("Reviews per year (log scale)")

    b.plot(yearly.index, cum.values, marker="o", ms=5, color=SERIES[0])
    pct(b)
    b.set_ylim(0, 1.02)
    b.set_xlim(DATA_FIRST_YEAR - 0.5, 2015.5)
    b.set_xticks(list(range(DATA_FIRST_YEAR, 2016, 5)))
    b.set_title("Cumulative share of all reviews")
    finish(fig, "Q1  How much data is there?", sub, path,
           note="Second line of each year label = number of categories with reviews that year. * 2015 covers Jan-Aug only. "
                "No reviews are cut: early years are noisy (few reviews, few categories) but are used.")


def write_coverage_table(tables, path):
    yearly = yearly_totals(tables)
    mo = tables["monthly"].copy()
    mo["year"] = mo["ym"].str[:4].astype(int)
    ncat = mo[mo["n"] > 0].groupby("year")["category"].nunique().reindex(yearly.index, fill_value=0)
    t = pd.DataFrame({"year": yearly.index, "reviews": yearly.values,
                      "cumulative_reviews": yearly.cumsum().values,
                      "cumulative_share": (yearly.cumsum() / yearly.sum()).round(6).values,
                      "categories_with_reviews": ncat.values})
    t.to_csv(path, sep="\t", index=False)
    return t


# =============================================================================
# The model behind Q2-Q6 (numpy only)
#   Each pooled monthly series is regressed on trend + month dummies + the mid-2014 intervention (+ the verified dip
#   window) + extra breaks found one at a time.  A break (level + slope) is kept if the best month is unusual under a
#   parametric bootstrap.  From the fit: unit root / stationarity tests (Q2), month effects (Q3), break sizes (Q4),
#   residual autocorrelation (Q5), residual correlation across series (Q6).
# =============================================================================
BASE_FROM, BASE_TO = pd.Timestamp("2013-07-01"), pd.Timestamp("2014-05-31")  # quiet weeks before mid-2014
KNOWN_BREAK = pd.Timestamp("2014-07-01")  # first month fully inside the late-June 2014 changes
BREAK_ALPHA = 0.01  # an extra break is kept if its bootstrap p-value is at most this
BOOT_REPS = 199  # parametric-bootstrap replications per scan
BREAK_GAP = 18  # months between extra breaks
KNOWN_GAP = 9  # months between an extra break and the mid-2014 intervention
TRIM_LEFT = 36  # months at the start that are not scanned (short end segments inflate the statistic)
TRIM_RIGHT = 18  # months at the end that are not scanned
MAX_BREAKS = 3
MIN_DIAG_MONTHS = 84  # need at least this many consecutive monthly points (7 years)
SENS_STARTS = (2000, 2007)  # start years for the "does the answer depend on the early years?" check
CLUSTER_GAP = 6  # kept breaks of different series this close (months) count as the same change
NW_LAG = 6
ACF_LAGS = 24
ADF_CRIT = {"n": (-2.57, -1.94, -1.62), "c": (-3.43, -2.86, -2.57), "ct": (-3.96, -3.41, -3.13)}  # 1%, 5%, 10%
KPSS_CRIT = {"c": (0.739, 0.463, 0.347), "ct": (0.216, 0.146, 0.119)}  # 1%, 5%, 10%


def chi2_sf(x, k):
    """P(chi-square_k > x): regularised upper incomplete gamma Q(k/2, x/2)."""
    a, x = k / 2.0, x / 2.0
    if not np.isfinite(x) or x <= 0:
        return 1.0
    if x < a + 1:
        term = s = 1.0 / a
        ap = a
        for _ in range(1000):
            ap += 1
            term *= x / ap
            s += term
            if abs(term) < abs(s) * 1e-15:
                break
        return float(max(0.0, 1.0 - s * math.exp(-x + a * math.log(x) - math.lgamma(a))))
    tiny = 1e-300
    b = x + 1 - a
    c = 1 / tiny
    d = 1 / b
    h = d
    for i in range(1, 1000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = tiny if abs(d) < tiny else d
        c = b + an / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-15:
            break
    return float(h * math.exp(-x + a * math.log(x) - math.lgamma(a)))


def _ols(X, y):
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    return beta, y - X @ beta


def hac_wald(X, y, cols, lag=NW_LAG):
    """Wald statistic that the coefficients in `cols` are zero, Newey-West (Bartlett) HAC covariance."""
    beta, e = _ols(X, y)
    n = len(y)
    u = X * e[:, None]
    S = u.T @ u
    for l in range(1, min(lag, n - 1) + 1):
        S += (1 - l / (lag + 1)) * (u[l:].T @ u[:-l] + u[:-l].T @ u[l:])
    XtXi = np.linalg.pinv(X.T @ X)
    V = XtXi @ S @ XtXi
    b, Vb = beta[cols], V[np.ix_(cols, cols)]
    try:
        W = float(b @ np.linalg.solve(Vb, b))
    except np.linalg.LinAlgError:
        W = float("nan")
    return W, beta, e


def _annihilator(X):
    """I - X X^+ : y' M y is the residual sum of squares of regressing y on X."""
    return np.eye(len(X)) - X @ np.linalg.pinv(X)


def _t_of(ts):
    return ts.year + (ts.month - 1) / 12 - 2000


def _months_between(a, b):
    return (a.year - b.year) * 12 + a.month - b.month


def design(idx, breaks, pulse=None):
    """Constant, linear trend (years), 11 month dummies, optional pulse, then (level, slope) pairs for each break."""
    t = np.asarray(_t_of(idx), float)
    cols, names = [np.ones(len(idx)), t], ["const", "trend"]
    for m in range(2, 13):
        cols.append((idx.month == m).astype(float))
        names.append(f"m{m}")
    if pulse is not None:
        cols.append(pulse)
        names.append("pulse")
    for b in breaks:
        D = (idx >= b).astype(float)
        cols += [D, D * (t - _t_of(b))]
        names += [f"lvl@{b:%Y-%m}", f"slope@{b:%Y-%m}"]
    return np.column_stack(cols), names


def adf_test(y, reg="c", maxlag=None):
    """Augmented Dickey-Fuller t statistic (lag by AIC on a common sample). Returns (t, lag). Critical values: ADF_CRIT."""
    y = np.asarray(y, float)
    dy = np.diff(y)
    n = len(dy)
    if maxlag is None:
        maxlag = int(math.ceil(12 * (len(y) / 100) ** 0.25))
    maxlag = max(0, min(maxlag, (n - 4) // 3))

    def fit(p, start):
        rows = np.arange(start, n)
        X = [y[rows]]
        if reg in ("c", "ct"):
            X.append(np.ones(len(rows)))
        if reg == "ct":
            X.append(rows.astype(float))
        for j in range(1, p + 1):
            X.append(dy[rows - j])
        X = np.column_stack(X)
        Y = dy[rows]
        beta = np.linalg.lstsq(X, Y, rcond=None)[0]
        e = Y - X @ beta
        m, k = len(rows), X.shape[1]
        ssr = float(e @ e)
        cov = ssr / (m - k) * np.linalg.pinv(X.T @ X)
        return beta[0] / math.sqrt(cov[0, 0]), m * math.log(ssr / m) + 2 * k

    best = min(range(maxlag + 1), key=lambda p: fit(p, maxlag)[1])
    return float(fit(best, best)[0]), int(best)


def kpss_test(y, reg="c"):
    """KPSS statistic (null: stationary around a level 'c' or a trend 'ct'). Critical values: KPSS_CRIT."""
    y = np.asarray(y, float)
    n = len(y)
    X = np.ones((n, 1)) if reg == "c" else np.column_stack([np.ones(n), np.arange(n, dtype=float)])
    e = y - X @ np.linalg.lstsq(X, y, rcond=None)[0]
    lags = int(math.ceil(12 * (n / 100) ** 0.25))
    s2 = e @ e / n + 2 * sum((1 - l / (lags + 1)) * (e[l:] @ e[:-l]) / n for l in range(1, lags + 1))
    S = np.cumsum(e)
    return float(S @ S / (n**2 * s2))


def _decide_adf(t, reg):
    return "stationary" if t < ADF_CRIT[reg][1] else "unit root not rejected"


def _decide_kpss(s, reg):
    return "NOT stationary" if s > KPSS_CRIT[reg][1] else "stationary"


def acf(e, nlags):
    e = np.asarray(e, float) - np.mean(e)
    c0 = float(e @ e)
    return np.array([float(e[k:] @ e[:-k]) / c0 for k in range(1, nlags + 1)])


def ljung_box_p(r, n, lags=12):
    q = n * (n + 2) * sum(r[k - 1] ** 2 / (n - k) for k in range(1, lags + 1))
    return chi2_sf(q, lags)


def ar_order_aic(e, maxp=6):
    """AR order (0..maxp) of the residuals chosen by AIC on a common sample."""
    e = np.asarray(e, float) - np.mean(e)
    rows = np.arange(maxp, len(e))
    best = (0, np.inf)
    for p in range(maxp + 1):
        if p == 0:
            r = e[rows]
        else:
            X = np.column_stack([e[rows - j] for j in range(1, p + 1)])
            r = e[rows] - X @ np.linalg.lstsq(X, e[rows], rcond=None)[0]
        aic = len(rows) * math.log(float(r @ r) / len(rows)) + 2 * p
        if aic < best[1]:
            best = (p, aic)
    return best[0]


def verified_pulse_range(ev):
    """Months inside the weekly verified-share dip (the dip is transient, a level shift alone cannot describe it)."""
    if ev is None:
        return None
    on, rec = ev[ev["event"] == "verified_dip_onset"], ev[ev["event"] == "verified_dip_recovered"]
    if on.empty or rec.empty or pd.isna(rec["week_ending"].iloc[0]):
        return None
    lo = on["week_ending"].iloc[0].to_period("M").to_timestamp() + pd.DateOffset(months=1)
    return lo, rec["week_ending"].iloc[0].to_period("M").to_timestamp()


def analyse_series(y, idx, pulse_range=None, reps=None):
    """Mid-2014 intervention is in the model from the start. Extra breaks (level + slope) are then added one at a time:
    the month with the largest Wald-type statistic (drop in residual sum of squares) is kept if that maximum is unusual
    under a parametric bootstrap (AR(1) noise with the autocorrelation of the model WITH the break; p = share of
    simulated maxima >= observed), p <= BREAK_ALPHA."""
    reps = BOOT_REPS if reps is None else reps
    rng = np.random.default_rng(605)
    y = np.asarray(y, float)
    pulse = ((idx >= pulse_range[0]) & (idx <= pulse_range[1])).astype(float) if pulse_range else None
    known = [KNOWN_BREAK] if idx[-1] >= KNOWN_BREAK + pd.DateOffset(months=3) else []
    chosen, rejected, profile = [], None, None
    for r in range(MAX_BREAKS):
        base = known + [c["date"] for c in chosen]
        cands = [d for d in idx[TRIM_LEFT:len(idx) - TRIM_RIGHT]
                 if all(abs(_months_between(d, b)) >= (KNOWN_GAP if b == KNOWN_BREAK else BREAK_GAP) for b in base)]
        if not cands:
            break
        n_obs = len(y)
        X0, _ = design(idx, base, pulse)
        Xs = [design(idx, base + [d], pulse)[0] for d in cands]
        M0, Ms, ks = _annihilator(X0), [_annihilator(X) for X in Xs], [X.shape[1] for X in Xs]

        def scan_stats(Y):  # Y: (rows, n_obs) -> (candidates, rows): 2F-type statistic for adding level + slope at each month
            S0 = ((Y @ M0) * Y).sum(axis=1)
            return np.array([(S0 - S1) / S1 * (n_obs - k) for S1, k in
                             ((((Y @ M) * Y).sum(axis=1), k) for M, k in zip(Ms, ks))])

        Ws = scan_stats(y[None, :])[:, 0]
        i = int(np.nanargmax(Ws))
        if r == 0:
            profile = (cands, Ws)
        # bootstrap the maximum under "no further break": restricted fit + AR(1) noise
        fit0 = X0 @ _ols(X0, y)[0]
        e1 = _ols(Xs[i], y)[1]  # noise structure from the model WITH the break, so a real break does not inflate it
        sd, phi = float(np.std(e1)), float(np.clip(acf(e1, 1)[0], 0.0, 0.95))
        noise = rng.standard_normal((reps, n_obs))
        sims = np.empty_like(noise)
        sims[:, 0] = sd * noise[:, 0]
        for t_ in range(1, n_obs):
            sims[:, t_] = phi * sims[:, t_ - 1] + math.sqrt(1 - phi**2) * sd * noise[:, t_]
        maxima = scan_stats(fit0[None, :] + sims).max(axis=0)
        pval = float((1 + np.sum(maxima >= Ws[i])) / (reps + 1))
        rec = dict(round=r + 1, date=cands[i], wald=float(Ws[i]), boot_p=pval)
        if pval <= BREAK_ALPHA:
            chosen.append(rec)
        else:
            rejected = rec
            break
    dates = known + [c["date"] for c in chosen]
    X, names = design(idx, dates, pulse)
    beta, e = _ols(X, y)
    for rec in chosen:
        rec["level"] = float(beta[names.index(f"lvl@{rec['date']:%Y-%m}")])
        rec["slope"] = float(beta[names.index(f"slope@{rec['date']:%Y-%m}")])
    if rejected:  # not in the final model: refit with it only to report its size
        br = _ols(design(idx, dates + [rejected["date"]], pulse)[0], y)[0]
        rejected["level"], rejected["slope"] = float(br[-2]), float(br[-1])
    out = dict(idx=idx, n=len(y), chosen=chosen, rejected=rejected, resid=e, known=bool(known), pulse=pulse_range,
               scan=(profile[0][0], profile[0][-1]) if profile else None)
    if known:
        lv, sl = names.index(f"lvl@{KNOWN_BREAK:%Y-%m}"), names.index(f"slope@{KNOWN_BREAK:%Y-%m}")
        W = hac_wald(X, y, [lv, sl])[0]
        out.update(known_W=W, known_p=max(chi2_sf(W, 2), 1e-16), known_level=float(beta[lv]), known_slope=float(beta[sl]))
    season = [names.index(f"m{m}") for m in range(2, 13)]
    s_comp = X[:, season] @ beta[season]
    s_comp = s_comp - s_comp.mean()
    eff = np.concatenate([[0.0], beta[season]])
    out["season_effect"] = eff - eff.mean()
    out["season_strength"] = float(max(0.0, 1 - np.var(e) / np.var(e + s_comp)))
    out["season_p"] = chi2_sf(hac_wald(X, y, season)[0], 11)
    out["acf"] = acf(e, ACF_LAGS)
    out["lb12_p"] = ljung_box_p(out["acf"], len(e))
    out["ar_order"] = ar_order_aic(e)
    out["raw_adf"] = adf_test(y, "ct")[0]
    out["raw_kpss"] = kpss_test(y, "ct")
    out["res_adf"] = adf_test(e, "n")[0]
    out["res_kpss"] = kpss_test(e, "c")
    return out


def run_models(S, ev, diag_from=0):
    """Fit every series in DIAG_SERIES. Returns (results, sensitivity rows). The sensitivity rows repeat the break
    search starting in each of SENS_STARTS (if the full series starts earlier) to see whether the early years matter."""
    pulse_range = verified_pulse_range(ev)
    results, sens = {}, []
    for name in DIAG_SERIES:
        s = longest_run(S[name])
        if diag_from:
            s = s[s.index >= pd.Timestamp(f"{diag_from}-01-01")]
        if len(s) < MIN_DIAG_MONTHS or float(s.std()) == 0.0 or not np.isfinite(s.std()):
            print(f"model: {name}: only {len(s)} usable consecutive months; skipped")
            continue
        pr = pulse_range if name == "share_verified" else None
        res = analyse_series(s.to_numpy(float), s.index, pr)
        results[name] = res
        sens.append(sens_row(name, "full", res))
        for yr in SENS_STARTS:
            s2 = s[s.index >= pd.Timestamp(f"{yr}-01-01")]
            if s.index[0] < pd.Timestamp(f"{yr}-01-01") and len(s2) >= MIN_DIAG_MONTHS:
                sens.append(sens_row(name, f"{yr}", analyse_series(s2.to_numpy(float), s2.index, pr)))
    return results, sens


def sens_row(name, start, res):
    return dict(series=name, start=start, first_month=f"{res['idx'][0]:%Y-%m}", n_months=res["n"],
                wald_mid2014=res.get("known_W", np.nan), p_mid2014=res.get("known_p", np.nan),
                extra_breaks=";".join(f"{c['date']:%Y-%m}" for c in res["chosen"]) or "none")


# =============================================================================
# Q2  Do the series need a trend term?
#     Figure: the raw monthly curves of all variables.  Table: ADF / KPSS on the raw series.
# =============================================================================
def fig_overview(groups, sub, path, ev=None):
    """Eight monthly timelines; the mid-2014 onset (weekly data) is marked on the very-short panel."""
    fig, axes = plt.subplots(4, 2, figsize=(13, 12.5), sharex=True)
    q = {lab: length_quantiles_monthly(v) for lab, v in groups.items()}
    vine_pct = 1
    panels = [  # title, series getter, scale, percent decimals
        ("Reviews per month (log scale)", lambda v: monthly_frame(v)["n"].where(lambda s: s > 0), "log", None),
        (f"Mean star rating ({ROLL}-month rolling)", lambda v: roll_band(monthly_frame(v), "star_sum", sq="star_sq"), "lin", None),
        (f"Median review length ({ROLL}-month rolling; band = P25-P75 of 'All')", lambda v: q[_label_of(groups, v)][0.5], "log", None),
        (f"Share of very short reviews (length <= {SHORT_LEN})", lambda v: roll_band(monthly_frame(v), "short"), "lin", 0),
        ("Share verified purchase", lambda v: roll_band(monthly_frame(v), "verified"), "lin", 0),
        ("Share vine reviews", lambda v: roll_band(monthly_frame(v), "vine"), "lin", vine_pct),
        ("Helpful share = helpful / total votes (reviews with votes)",
         lambda v: roll_band(monthly_frame(v), "ratio_sum", den="has_votes", sq="ratio_sq"), "lin", 0),
        ("Share of reviews with at least one vote", lambda v: roll_band(monthly_frame(v), "has_votes"), "lin", 0),
    ]
    for ax, (title, fn, scale, dec) in zip(axes.flat, panels):
        draw_lines(ax, groups, fn)
        ax.set_title(title, fontsize=9.5)
        if dec is not None:
            pct(ax, dec)
        if scale == "log":
            ax.set_yscale("log")
    first = q["All"]
    axes[1, 0].fill_between(first.index, first[0.25], first[0.75], color=INK2, alpha=0.15, linewidth=0)
    if ev is not None:
        on = ev[ev["event"] == "very_short_onset"]
        if len(on):
            t = on["week_ending"].iloc[0]
            axes[1, 1].axvline(t, color=SERIES[1], lw=1.1, ls="--")
            axes[1, 1].text(t, 0.55, f"onset {t:%Y-%m-%d} ", transform=axes[1, 1].get_xaxis_transform(), ha="right",
                            va="top", fontsize=8, color=INK2)
    finish(fig, "Q2  What the series look like: do they need a trend?", sub, path,
           note=BAND_NOTE + " Length is in the units of the review_length column. Vote-based panels: recent reviews have had "
                            "less time to collect votes.")


def write_q2_table(results, path):
    rows = [
            dict(series=k, first_month=f"{r['idx'][0]:%Y-%m}", last_month=f"{r['idx'][-1]:%Y-%m}", n_months=r["n"],
                 adf_t=r["raw_adf"], adf_decision=_decide_adf(r["raw_adf"], "ct"),
                 kpss_stat=r["raw_kpss"], kpss_decision=_decide_kpss(r["raw_kpss"], "ct"))
            for k, r in results.items()]
    t = pd.DataFrame(rows)
    t.to_csv(path, sep="\t", index=False, float_format="%.4g")
    return t


# =============================================================================
# Q3  Do the series need seasonal terms?
#     Figure: month-of-year effects of every series (from the fitted model, so trend and breaks are controlled),
#     plus the weekday profile of the volume.  Table: seasonal strength and test.
# =============================================================================
def fig_seasonality(results, v_all, sub, path):
    d = v_all["dow"]
    d = d[d["year"].isin(SEASON_YEARS)].groupby("dow")["n"].sum().reindex(range(7))
    dow_share = (d / d.sum()).to_numpy()
    cells = list(results) + ["weekday"]
    nrow = math.ceil(len(cells) / 3)
    fig, axes = plt.subplots(nrow, 3, figsize=(13, 3.1 * nrow + 0.4), squeeze=False)
    for ax, name in zip(axes.flat, cells):
        if name == "weekday":
            ax.bar(range(7), dow_share * 100, color=SERIES[0], width=0.7)
            ax.axhline(100 / 7, color=MUTED, lw=1, ls="--")
            ax.set_xticks(range(7))
            ax.set_xticklabels(DOW_NAMES)
            ax.set_title(f"Reviews by weekday, {SEASON_YEARS[0]}-{SEASON_YEARS[-1]}")
            ax.set_ylabel("% of reviews (dashed = even)", fontsize=8.5)
            continue
        r = results[name]
        label, kind = DIAG_SERIES[name]
        vals = show(kind, r["season_effect"])
        strong = r["season_p"] < 0.05
        ax.bar(range(12), vals, color=SERIES[0] if strong else MUTED, width=0.7)
        ax.axhline(0, color=INK2, lw=0.8)
        ax.set_xticks(range(12))
        ax.set_xticklabels([m[0] for m in MONTH_NAMES])
        ax.set_title(label, fontsize=9.5)
        ax.set_ylabel(UNIT[kind], fontsize=8.5)
        ax.text(1.0, 1.03, f"strength {r['season_strength']:.2f}, p = {r['season_p']:.2g}", transform=ax.transAxes,
                ha="right", va="bottom", fontsize=8.5, color=INK2)
    for ax in list(axes.flat)[len(cells):]:
        ax.set_visible(False)
    finish(fig, "Q3  Do the series need seasonal terms?", sub, path,
           note="Bars = month effect from the fitted model (trend, mid-2014 and other breaks controlled); blue = month terms jointly "
                "significant (HAC Wald p < 0.05), grey = not. Strength = 1 - Var(resid) / Var(resid + seasonal part).")


def write_q3_table(results, path):
    rows = []
    for k, r in results.items():
        label, kind = DIAG_SERIES[k]
        eff = show(kind, r["season_effect"])
        rows.append(dict(series=k, season_strength=r["season_strength"], p_value=r["season_p"],
                         peak_month=MONTH_NAMES[int(np.argmax(r["season_effect"]))],
                         trough_month=MONTH_NAMES[int(np.argmin(r["season_effect"]))],
                         peak_to_trough=float(eff.max() - eff.min()), unit=UNIT[kind]))
    t = pd.DataFrame(rows)
    t.to_csv(path, sep="\t", index=False, float_format="%.4g")
    return t


# =============================================================================
# Q4  Are there abrupt changes?
#     (a) mid-2014: weekly data date it.  Figure q4_mid2014, table q4_mid2014_dates.
#     (b) other months: bootstrap-calibrated break scan.  Figure q4_breaks (timeline), tables q4_breaks and
#         q4_breaks_sensitivity (does the answer depend on the early years?).
# =============================================================================
def weekly_shares(v, start):
    """Weekly (weeks end on Sunday) very short share, verified share and mean star from the daily table."""
    d = v["daily"].copy()
    d.index = pd.to_datetime(d.pop("date"))
    w = d.sort_index().resample("W").sum()
    w = w[(w.index >= start) & (w.index <= LAST_FULL_WEEK) & (w["n"] > 0)]
    return pd.DataFrame({"very_short": w["short"] / w["n"], "verified": w["verified"] / w["n"],
                         "mean_star": w["star_sum"] / w["n"], "n": w["n"]})


def onset_week(s, direction, run=4, k_sd=5.0):
    """First week after the baseline weeks (BASE_FROM..BASE_TO) that sits more than k_sd baseline standard deviations
    away from the baseline mean, in `direction` (+1 up, -1 down), for `run` weeks in a row."""
    base = s[(s.index >= BASE_FROM) & (s.index <= BASE_TO)]
    if len(base) < 8:
        return None, np.nan, np.nan
    mu, sd = float(base.mean()), float(base.std())
    hit = (direction * (s - mu) > k_sd * sd).to_numpy()
    for i in range(len(s) - run + 1):
        if s.index[i] > BASE_TO and hit[i : i + run].all():
            return s.index[i], mu, sd
    return None, mu, sd


def break_dates(w):
    """Weekly onset of the mid-2014 changes. Rules: onset = first week where the series stays >5 baseline SD away for
    4 weeks in a row; very short share 'plateau' = mean of the last 8 weeks; verified share trough = lowest 4-week
    average after the onset; recovery = first week back at the baseline mean."""
    rows = []
    t, mu, sd = onset_week(w["very_short"], +1)
    if t is not None:
        plateau = float(w["very_short"].iloc[-8:].mean())
        reach = w["very_short"][(w.index > t) & (w["very_short"] >= 0.9 * plateau)]
        rows += [("very_short_onset", t, w["very_short"][t]),
                 ("very_short_90pct_of_plateau", reach.index[0] if len(reach) else pd.NaT, plateau * 0.9)]
    t, mu, sd = onset_week(w["verified"], -1)
    if t is not None:
        r4 = w["verified"].rolling(4).mean()
        after = r4[r4.index >= t]
        trough = after.idxmin()
        back = w["verified"][(w.index > trough) & (w["verified"] >= mu)]
        rows += [("verified_dip_onset", t, w["verified"][t]), ("verified_dip_trough", trough, float(after.min())),
                 ("verified_dip_recovered", back.index[0] if len(back) else pd.NaT, mu)]
    return pd.DataFrame(rows, columns=["event", "week_ending", "value"])


def weekly_events(v_all):
    """(weekly table, event table) for the mid-2014 changes, or (None, None) if the data do not cover it."""
    w = weekly_shares(v_all, pd.Timestamp("2013-01-01"))
    if len(w) <= 60:
        print("mid-2014 dates: not enough weeks of data from 2013-01 on; skipped")
        return None, None
    ev = break_dates(w)
    print("weekly onset dates (week ending Sunday):")
    print(ev.to_string(index=False, float_format=lambda v: f"{v:.4g}"))
    return w, ev


def fig_mid2014(v, w, ev, sub, path):
    """Top (if weekly data allow): onset of the mid-2014 changes in very short share and verified share.
    Bottom: what is behind them -- verified share of very short vs longer reviews, length with/without very short."""
    m = monthly_frame(v)
    r = m.rolling(ROLL, min_periods=1).sum()
    rz = r[r.index >= ZOOM_START]
    sn = rz["short"]
    nn = rz["n"] - sn
    top = w is not None
    fig, axes = plt.subplots(2 if top else 1, 2, figsize=(13, 8 if top else 4.2), squeeze=False)
    if top:
        for ax, col, title, key in ((axes[0, 0], "very_short", f"Very short reviews (<= {SHORT_LEN}): weekly share", "very_short"),
                                    (axes[0, 1], "verified", "Share verified: weekly", "verified_dip")):
            ax.axvspan(BASE_FROM, BASE_TO, color=BASELINE_SHADE, zorder=0)
            ax.plot(w.index, w[col], color=SERIES[0], lw=1.8)
            pct(ax)
            ax.set_title(title)
            ax.xaxis.set_major_locator(mdates.MonthLocator(interval=6))
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
            for _, e in ev[ev["event"].str.startswith(key)].iterrows():
                if pd.notna(e["week_ending"]):
                    ax.axvline(e["week_ending"], color=SERIES[1], lw=1.1, ls="--")
                    tag = e["event"].replace("very_short_", "").replace("verified_dip_", "").replace("_", " ")
                    ax.text(e["week_ending"], 1.0, f" {tag} {e['week_ending']:%Y-%m-%d}", transform=ax.get_xaxis_transform(),
                            rotation=90, va="top", ha="right" if e["event"].endswith(("onset", "trough")) else "left",
                            fontsize=8, color=INK2)
    a, b = axes[-1]
    a.plot(rz.index, (rz["short_verified"] / sn.where(sn >= MIN_N)).values, color=SERIES[0], label="very short")
    a.plot(rz.index, ((rz["verified"] - rz["short_verified"]) / nn.where(nn >= MIN_N)).values, color=SERIES[1], label="longer")
    pct(a)
    time_axis(a, ZOOM_START)
    a.set_title("Share verified: very short vs longer reviews")
    a.legend(loc="best", fontsize=8.5)
    qa = length_quantiles_monthly(v, (0.5,))
    qn = length_quantiles_monthly(v, (0.5,), min_len=SHORT_LEN + 1)
    qa, qn = qa[qa.index >= ZOOM_START], qn[qn.index >= ZOOM_START]
    b.plot(qa.index, qa[0.5].values, color=SERIES[0], label="median, all")
    b.plot(qn.index, qn[0.5].values, color=SERIES[1], label="median, without very short")
    b.set_yscale("log")
    time_axis(b, ZOOM_START)
    b.set_title("Median review length with and without the very short ones")
    b.legend(loc="best", fontsize=8.5)
    finish(fig, "Q4a  Mid-2014: when do the changes start, and what is behind them?", sub, path,
           note="Top: weekly (weeks end Sunday); grey = baseline weeks, dashed = detected onset / recovery. "
                f"Bottom: {ROLL}-month rolling, from 2012.")


def break_clusters(results):
    """Groups of kept breaks (different series) within CLUSTER_GAP months of each other: [(first, last, n_series)]."""
    items = sorted((c["date"], k) for k, r in results.items() for c in r["chosen"])
    groups, cur = [], []
    for it in items:
        if cur and _months_between(it[0], cur[-1][0]) <= CLUSTER_GAP:
            cur.append(it)
        else:
            if cur:
                groups.append(cur)
            cur = [it]
    if cur:
        groups.append(cur)
    return [(g[0][0], g[-1][0], len({k for _, k in g})) for g in groups if len({k for _, k in g}) >= 2]


def fig_breaks(results, ev, sub, path):
    """Timeline, one row per series: the months scanned, the extra breaks kept, the mid-2014 intervention, and where
    several series break at the same time."""
    n = len(results)
    fig, ax = plt.subplots(figsize=(12.5, 0.66 * n + 2.4))
    clusters = break_clusters(results)
    for lo, hi, k in clusters:
        ax.axvspan(lo - pd.DateOffset(months=2), hi + pd.DateOffset(months=2), color=BASELINE_SHADE, zorder=0)
        ax.text(lo + (hi - lo) / 2, n - 0.35, f"{k} series", ha="center", va="bottom", fontsize=8.5, color=INK2)
    for i, (name, res) in enumerate(results.items()):
        y = n - 1 - i
        ax.hlines(y, res["idx"][0], res["idx"][-1], color=MUTED, lw=7, alpha=0.35, zorder=1)
        if res["scan"]:
            ax.hlines(y, res["scan"][0], res["scan"][1], color=SERIES[0], lw=7, alpha=0.45, zorder=2)
        if res["pulse"]:
            ax.hlines(y - 0.3, res["pulse"][0], res["pulse"][1], color=SERIES[1], lw=3, zorder=2)
            ax.text(res["pulse"][0], y - 0.45, "verified dip window", fontsize=7.5, va="top", color=INK2)
        for c in res["chosen"]:
            ax.plot(c["date"], y, marker="D", ms=9, color=SERIES[1], mec=SURFACE, zorder=3)
            ax.text(c["date"], y + 0.27, f"{c['date']:%Y-%m}", ha="center", va="bottom", fontsize=8, color=INK)
    t14 = ev[ev["event"] == "very_short_onset"]["week_ending"].iloc[0] if ev is not None and (ev["event"] == "very_short_onset").any() else KNOWN_BREAK
    ax.axvline(t14, color=INK2, lw=1.1, ls=":", zorder=1)
    ax.text(t14, n - 0.35, f"mid-2014 ({t14:%Y-%m-%d}) ", ha="right", va="bottom", fontsize=8.5, color=INK2)
    ax.set_yticks(range(n))
    ax.set_yticklabels([DIAG_SERIES[k][0] for k in list(results)[::-1]], fontsize=9)
    ax.set_ylim(-0.8, n - 0.1 + 0.5)
    first = min(r["idx"][0] for r in results.values())
    ax.set_xlim(first - pd.DateOffset(months=3), LAST_MONTH + pd.DateOffset(months=3))
    ax.xaxis.set_major_locator(mdates.YearLocator(base=2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.grid(False)
    ax.grid(axis="x", color=GRID)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    finish(fig, "Q4b  Are there other abrupt changes? Where, and in which series?", sub, path,
           note="Orange = extra break kept (bootstrap p <= 0.01). Blue = months scanned; grey = not scanned (ends, near mid-2014) but "
                "still in the model. Shaded = 2+ series break within 6 months.")


def write_q4_tables(results, sens, ev, out_dir):
    if ev is not None:
        ev.to_csv(os.path.join(out_dir, "q4_mid2014_dates.tsv"), sep="\t", index=False, float_format="%.5g")
    rows = []
    for k, r in results.items():
        if r["known"]:
            rows.append(dict(series=k, kind="mid2014", month=f"{KNOWN_BREAK:%Y-%m}", wald=r["known_W"], level_shift=r["known_level"],
                             slope_change_per_year=r["known_slope"], p_value=r["known_p"], kept=True))
        for c in r["chosen"] + ([r["rejected"]] if r["rejected"] else []):
            rows.append(dict(series=k, kind="extra", month=f"{c['date']:%Y-%m}", wald=c["wald"], level_shift=c["level"],
                             slope_change_per_year=c["slope"], p_value=c["boot_p"], kept=c in r["chosen"]))
    t = pd.DataFrame(rows)
    t.to_csv(os.path.join(out_dir, "q4_breaks.tsv"), sep="\t", index=False, float_format="%.4g")
    pd.DataFrame(sens).to_csv(os.path.join(out_dir, "q4_breaks_sensitivity.tsv"), sep="\t", index=False, float_format="%.4g")
    return t


# =============================================================================
# Q5  What is left after trend, season and breaks?
#     Figure: residual autocorrelation (series x lag).  Table: Ljung-Box, AR order, residual stationarity.
# =============================================================================
def fig_residual_acf(results, sub, path):
    names = list(results)
    n = len(names)
    fig, ax = plt.subplots(figsize=(12.5, 0.62 * n + 2.5))
    M = np.array([results[k]["acf"] for k in names])
    ax.imshow(M, cmap=DIVERGING, vmin=-0.6, vmax=0.6, aspect="auto")
    for i, k in enumerate(names):
        band = 1.96 / math.sqrt(len(results[k]["resid"]))
        for j in range(ACF_LAGS):
            if abs(M[i, j]) > band:
                ax.text(j, i, "•", ha="center", va="center", fontsize=9, color=INK)
    ax.set_xticks(range(ACF_LAGS))
    ax.set_xticklabels(range(1, ACF_LAGS + 1), fontsize=8)
    ax.set_yticks(range(n))
    ax.set_yticklabels([DIAG_SERIES[k][0] for k in names], fontsize=9)
    ax.set_xlabel("Lag (months)")
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    tr = ax.get_yaxis_transform()
    ax.text(1.015, -0.85, "lag 1", transform=tr, fontsize=8.5, color=INK, fontweight="bold")
    ax.text(1.085, -0.85, "Ljung-Box p", transform=tr, fontsize=8.5, color=INK, fontweight="bold")
    ax.text(1.20, -0.85, "AR order", transform=tr, fontsize=8.5, color=INK, fontweight="bold")
    for i, k in enumerate(names):
        r = results[k]
        ax.text(1.015, i, f"{r['acf'][0]:+.2f}", transform=tr, va="center", fontsize=9, color=INK)
        ax.text(1.085, i, f"{r['lb12_p']:.2g}", transform=tr, va="center", fontsize=9, color=INK)
        ax.text(1.20, i, f"{r['ar_order']}", transform=tr, va="center", fontsize=9, color=INK)
    finish(fig, "Q5  What is left after trend, season and breaks?", sub, path,
           note="Residual autocorrelation by lag. Blue = positive, red = negative (colour saturates at +/-0.6); dot = outside "
                "+/-1.96/sqrt(n). AR order = chosen by AIC (0-6). Ljung-Box over 12 lags.")


def write_q5_table(results, path):
    rows = [dict(series=k, acf_lag1=r["acf"][0], acf_lag12=r["acf"][11], ljung_box12_p=r["lb12_p"], ar_order_aic=r["ar_order"],
                 resid_adf_t=r["res_adf"], resid_adf_decision=_decide_adf(r["res_adf"], "n"),
                 resid_kpss_stat=r["res_kpss"], resid_kpss_decision=_decide_kpss(r["res_kpss"], "c"))
            for k, r in results.items()]
    t = pd.DataFrame(rows)
    t.to_csv(path, sep="\t", index=False, float_format="%.4g")
    return t


# =============================================================================
# Q6  Should the series be modelled together?  Table only: correlation of the residuals.
# =============================================================================
def write_q6_table(results, path):
    R = pd.DataFrame({k: pd.Series(r["resid"], index=r["idx"]) for k, r in results.items()})
    c = R.corr()  # pairwise over the months two series share
    c.to_csv(path, sep="\t", float_format="%.3f")
    return c


# =============================================================================
# main
# =============================================================================
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=DATA_DIR)
    ap.add_argument("--out-dir", default=FIG_DIR)
    ap.add_argument("--save-agg", default=None, help="directory to keep the small aggregate tables")
    ap.add_argument("--load-agg", default=None, help="skip step 1; read aggregate tables from here")
    ap.add_argument("--top-n", type=int, default=None, help="overlay one line for each of the N categories with the most reviews")
    ap.add_argument("--categories", default=None, help="overlay these categories instead (comma-separated, exact names)")
    ap.add_argument("--by-category", action="store_true", help="overlay every category (only sensible for a handful)")
    ap.add_argument("--pool", choices=["all", "selected"], default="all",
                    help="what the grey 'All' line pools: every category, or only the overlaid ones")
    ap.add_argument("--cover-from", type=int, default=2005,
                    help="--top-n only considers categories with enough reviews in every year from here to --cover-to (0 = no requirement)")
    ap.add_argument("--cover-to", type=int, default=2014, help="end of the coverage requirement (see --cover-from)")
    ap.add_argument("--min-n", type=int, default=50,
                    help="a month backed by fewer reviews than this is not used or drawn (0 = use everything)")
    ap.add_argument("--diag-from", type=int, default=0,
                    help="start the model at this year (default 0 = the first month of the longest unbroken run of months with data)")
    args = ap.parse_args()
    global MIN_N
    MIN_N = args.min_n

    if args.load_agg:
        tables = load_tables(args.load_agg)
    else:
        files = sorted(glob.glob(os.path.join(args.data_dir, "amazon_reviews_*.tsv")))
        if not files:
            raise SystemExit(f"No amazon_reviews_*.tsv files in {args.data_dir}")
        per_file = []
        for f in files:
            print("aggregating", os.path.basename(f))
            t = aggregate_file(f)
            if args.save_agg:
                save_tables(t, os.path.basename(f).replace(".tsv", ""), args.save_agg)
            per_file.append(t)
        tables = {k: combine([t[k] for t in per_file], k) for k in KEYS}

    cats = sorted(tables["monthly"]["category"].unique())
    rank = tables["monthly"].groupby("category")["n"].sum().sort_values(ascending=False)
    first = tables["monthly"].groupby("category")["ym"].min()

    # which categories get their own line in the overview (the "selected" set); none by default
    if args.categories:
        selected = [c.strip() for c in args.categories.split(",") if c.strip()]
        bad = [c for c in selected if c not in cats]
        if bad:
            raise SystemExit(f"Unknown category {bad}. Available: {cats}")
    elif args.top_n:
        ok = eligible_categories(tables, args.cover_from, args.cover_to) if args.cover_from else set(cats)
        selected = [c for c in rank.index if c in ok][: args.top_n]
        if args.cover_from:
            print(f"coverage rule: >= {max(MIN_N, 1)} reviews in every year {args.cover_from}-{args.cover_to}: "
                  f"{len(ok)} of {len(cats)} categories eligible")
    elif args.by_category:
        selected = list(rank.index)
    else:
        selected = []
    if len(selected) > len(SERIES) - 1:
        raise SystemExit(f"{len(selected)} categories selected; overlays support at most {len(SERIES) - 1}. Use a smaller --top-n.")
    if selected:
        print(f"{'selected category':<28}{'reviews':>10}  first review month")
        for c in selected:
            print(f"{c:<28}{int(rank[c]):>10,}  {first[c]}")

    use_selected = args.pool == "selected" and bool(selected)
    pool_cats = selected if use_selected else cats
    yearly = yearly_totals(tables, pool_cats)
    first_year = int(yearly[yearly > 0].index.min())
    init_window(first_year)
    os.makedirs(args.out_dir, exist_ok=True)
    out = lambda name: os.path.join(args.out_dir, name)
    print(f"whole dataset: {int(yearly.sum()):,} reviews, {DATA_FIRST_YEAR}-2015 (first review year with data: {first_year}); "
          "no reviews are cut")

    groups = {"All": view(tables, selected if use_selected else None)}
    if selected and not (len(selected) == 1 and len(cats) == 1):
        for c in selected:
            groups[c] = view(tables, [c])
    for i, c in enumerate(selected[: len(SERIES) - 1]):
        CAT_COLORS[c] = SERIES[i]

    pm = tables["monthly"][tables["monthly"]["category"].isin(pool_cats)]
    total = int(pm["n"].sum())
    names = f" ({', '.join(pool_cats)})" if len(pool_cats) <= 4 else ""
    sub = (f"'All' pools {len(pool_cats)} categor{'y' if len(pool_cats) == 1 else 'ies'}{names}: {total:,} reviews; "
           f"{START:%Y-%m} to 2015-08; months with n < {MIN_N} hidden")
    v_all = groups["All"]

    setup_style()
    # fit the model once; Q2-Q6 read different parts of it
    S = monthly_series(v_all)
    S.to_csv(out("monthly_series.tsv"), sep="\t", index_label="month", float_format="%.6g")
    w, ev = weekly_events(v_all)
    results, sens = run_models(S, ev, args.diag_from)
    if results:
        print(f"model fitted on {len(results)} series ({min(r['n'] for r in results.values())}-"
              f"{max(r['n'] for r in results.values())} monthly points)")
    else:
        print("model: no series long enough; Q2 table, Q3, Q4b, Q5, Q6 skipped")

    # Q1
    fig_coverage(tables, sub, out("q1_coverage.png"))
    write_coverage_table(tables, out("q1_coverage_by_year.tsv"))
    # Q2
    fig_overview(groups, sub, out("q2_trend_overview.png"), ev)
    if results:
        print("Q2 trend tests:")
        print(write_q2_table(results, out("q2_trend_tests.tsv")).to_string(index=False, float_format=lambda x: f"{x:.3g}"))
    # Q3
    if results:
        fig_seasonality(results, v_all, sub, out("q3_seasonality.png"))
        print("Q3 seasonality:")
        print(write_q3_table(results, out("q3_seasonality.tsv")).to_string(index=False, float_format=lambda x: f"{x:.3g}"))
    # Q4
    fig_mid2014(v_all, w, ev, sub, out("q4_mid2014.png"))
    if results:
        fig_breaks(results, ev, sub, out("q4_breaks.png"))
        print("Q4 breaks:")
        print(write_q4_tables(results, sens, ev, args.out_dir).to_string(index=False, float_format=lambda x: f"{x:.3g}"))
        for lo, hi, k in break_clusters(results):
            print(f"  {k} series break together: {lo:%Y-%m} .. {hi:%Y-%m}")
    # Q5, Q6
    if results:
        fig_residual_acf(results, sub, out("q5_residual_acf.png"))
        print("Q5 residuals:")
        print(write_q5_table(results, out("q5_residuals.tsv")).to_string(index=False, float_format=lambda x: f"{x:.3g}"))
        print("Q6 residual correlations:")
        print(write_q6_table(results, out("q6_residual_correlations.tsv")).round(2).to_string())


if __name__ == "__main__":
    main()
