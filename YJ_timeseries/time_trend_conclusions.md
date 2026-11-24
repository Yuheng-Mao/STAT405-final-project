# Amazon US Customer Reviews: Time-Trend Analysis (organised by modelling decision)

> Data: 42 product categories, 109,830,520 reviews, review dates 1995-01 to 2015-08 (2015 is incomplete).
> All numbers come from one CHTC run on the full data (script `time_trend_analysis.py`, output in `figures/`). Product category is handled by other team members; this note looks only at the pooled ("All") time series.
> Layout: **each section is a question the model has to answer → the test used → result (table or figure) → what to do in the model.**
> Only Q1, Q2 and Q5 have figures. Q3, Q4 and Q6 are tables only (figures were tried; they carried less information than the tables and were dropped).

---

## 0. Summary

| # | Modelling question | Result | Modelling decision |
|---|---|---|---|
| Q1 | Is there enough data, and is it reliable? | 54.6% of reviews are from 2013 on; only 1.6% are from before 2000; 232 months from 1996-05 have n ≥ 50 | Use all data; months with n < 50 are dropped automatically; guard against noisy early months with a start-year sensitivity check |
| Q2 | Do the series need a trend term? | All 8 raw series are non-stationary by KPSS; after removing trend, month effects and breaks the residuals are all stationary | Include a trend term and break terms in the regression; do not difference |
| Q3 | Do they need seasonal terms? | Volume (p=3e-11), vine share (p=2e-7), share with votes (p=0.004) do; **the target, helpful share, does not** (p=0.97); star, length, very-short share and verified share do not | Month terms only for those three series |
| Q4 | Are there abrupt changes? | Late June 2014: several series change at once (helpful share, length, very-short share, star, volume are significant); 2012-11 repeats in star and length | The 2014-07 intervention is mandatory; verified gets an extra Jun–Nov dip window; 2012-11 optional |
| Q5 | What is left over? | Every residual is autocorrelated; helpful share is the strongest (lag 1: 0.86, lag 12: 0.35) | AR errors; helpful share at least AR(2), and check the lag-12 term |
| Q6 | Should the series be modelled together? | Pairwise residual correlations mostly between ±0.3 and ±0.7; very-short share is almost uncorrelated | Model jointly; treat very-short share separately |

---

## 1. Variable definitions

| Variable | Definition |
|---|---|
| Volume | Reviews per month, log10 |
| Mean star rating | Monthly mean of star_rating |
| Median review length | Monthly median of review_length, log10 |
| Very-short share | Share of reviews with review_length ≤ 20 |
| Verified share | Share with verified_purchase = Y |
| Vine share | Share with vine = Y (exists only from 2007-09, 96 months) |
| **Helpful share (target)** | Among reviews with total_votes > 0, the monthly mean of helpful_votes / total_votes per review |
| Share with votes | Share of reviews with total_votes > 0 (used to watch the population behind helpful share) |
| Product category | Not analysed |

Monthly series run from the first month with n ≥ 50 (1996-05) to 2015-08: 232 months (vine: 96 months). The series themselves are in `monthly_series.tsv`.

---

## 2. Analysis

### Q1 Is there enough data, and is it reliable?

- **Method:** reviews per year and number of categories with reviews. Table: `q1_coverage_by_year.tsv`; figure: `q1_coverage.png`.
- **Result:**

| Year | Reviews | Cumulative share | Categories |
|---|---|---|---|
| 2000 | 1,055,142 | 1.6% | 30 |
| 2005 | 1,168,274 | 6.4% | 36 |
| 2010 | 2,464,741 | 13.4% | 42 |
| 2012 | 9,202,870 | 25.7% | 42 |
| 2013 | 21,718,320 | 45.4% | 42 |
| 2014 | 30,197,420 | 72.9% | 42 |
| 2015 (to Aug) | 29,740,063 | 100% | 42 |

- Before 2000 there are very few reviews (690,000 in total for 1995–1999); from 2013 on there are more than half. Volume in 2006 (749,822) is 36% below 2005; no explanation was found.
- **Decision:** use all data; do not cut the early years. Early months are small and noisy, so (1) months with n < 50 are dropped, and (2) Q4 runs a sensitivity check with three start points (all data / from 2000 / from 2007) to see whether conclusions depend on the early years.

### Q2 Do the series need a trend term?

- **Tests:** ADF (null: unit root) and KPSS (null: stationary). Table: `q2_trend_tests.tsv`; figure: `q2_trend_overview.png` (time plots of all 8 series).
- **Result (raw series):**

| Series | ADF | KPSS |
|---|---|---|
| Volume | unit root not rejected (t=-2.17) | non-stationary |
| Star rating | not rejected (t=-1.36) | non-stationary |
| Median length | not rejected (t=-0.14) | non-stationary |
| Very-short share | not rejected (t=-0.83) | non-stationary |
| Verified share | not rejected (t=-1.72) | non-stationary |
| Vine share | rejected (t=-3.53) | non-stationary |
| **Helpful share** | not rejected (t=-2.67) | non-stationary |
| Share with votes | not rejected (t=-1.58) | non-stationary |

- After removing trend, month effects and breaks (Q5 table), **ADF and KPSS both call all 8 residuals stationary.** So the non-stationarity of the raw series comes mainly from trend and breaks, not from a true unit root.
- **Decision:** include trend and break terms in the regression; do not difference.

### Q3 Do they need seasonal terms?

- **Tests:** seasonal strength = 1 − Var(residual) / Var(residual + seasonal part); joint significance of the month terms (HAC-robust Wald). Table: `q3_seasonality.tsv`.
- **Result:**

| Series | Strength | p | Peak / trough month | Size |
|---|---|---|---|---|
| Volume | 0.16 | 3e-11 | Jan / Sep | peak-to-trough 43% |
| Vine share | 0.36 | 2e-7 | Nov / Jan | 0.28 percentage points |
| Share with votes | 0.07 | 0.004 | Nov / Jan | 2.3 percentage points |
| Median length | 0.08 | 0.053 | Jul / Jan | 8% |
| Verified share | 0.06 | 0.54 | — | — |
| Star rating | 0.05 | 0.28 | — | — |
| Very-short share | 0.05 | 0.86 | — | — |
| **Helpful share** | **0.02** | **0.97** | — | 0.7 percentage points |

- Note: vine share has only 96 months (about 8 seasonal cycles), so its seasonal estimate is less certain.
- **Decision:** month terms for volume, vine share and share with votes; median length is borderline (optional); none for the rest. **Helpful share needs no seasonal terms**, which matters for the target (11 fewer parameters).

### Q4 Are there abrupt changes?

**(a) Mid-2014**

- **Method:** weekly data. Baseline = 2013-07 to 2014-05; the onset is the first week of 4 consecutive weeks more than 5 baseline SD away. In the monthly model, a HAC Wald test on a level + slope change from 2014-07. Tables: `q4_mid2014_dates.tsv`, `q4_breaks.tsv`.
- **Result:**

| Event | Week ending |
|---|---|
| Very-short onset | 2014-06-29 |
| Very-short reaches 90% of plateau | 2014-07-13 |
| Verified dip onset | 2014-06-22 |
| Verified trough | 2014-11-09 |
| Verified back to baseline | 2014-11-23 |

| Series | Level change at 2014-07 | Wald p |
|---|---|---|
| Median length (log10) | −0.33 | < 1e-16 |
| Very-short share | +17 percentage points | < 1e-16 |
| **Helpful share** | −10 percentage points | < 1e-16 |
| Star rating | +0.11 | 2e-16 |
| Volume (log10) | +0.05 | 8e-16 |
| Share with votes | −5 percentage points | 3e-15 |
| Verified share | — (temporary dip) | 0.085 (not significant) |
| Vine share | — | 0.15 (not significant) |

  - Very-short share goes from about 0 to about 18% in under a month: a step, not a drift. Verified share drops about 11 percentage points in the weekly data, then recovers in mid-November to a level above the pre-dip one. Its monthly test is not significant because the change is temporary rather than permanent.
  - No external source was found that explains these two changes.
  - **Helpful share** falls by 10 percentage points in mid-2014 (with a partial recovery afterwards), at the same time as very-short reviews appear. This shows co-occurrence only, not causation.
- **Decision:** the 2014-07 intervention (level + slope) is mandatory for every series except verified and vine; verified also gets a dip-window variable covering 2014-06 to 2014-11.

**(b) Other months**

- **Method:** scan every month as a candidate break, compare the drop in residual sum of squares when adding a level + slope change, calibrate p-values with an AR(1) parametric bootstrap (199 replications), keep if p ≤ 0.01; at most 3 per series, breaks at least 18 months apart, scan range excludes the first 36 and last 18 months and stays at least 9 months from mid-2014. Table: `q4_breaks.tsv`.
- **Result (all data):**

| Series | Breaks kept |
|---|---|
| Volume | 2000-11, 2009-06 |
| Star rating | 1999-05, 2004-04, 2012-11 |
| Median length | 1999-12, 2005-07, 2012-11 |
| Very-short share | 2013-10 |
| Verified share | 2006-07, 2009-10 |
| Vine share | 2010-12 |
| **Helpful share** | none |
| Share with votes | 1999-10, 2006-05, 2009-06 |

  - **Three dates repeat across series:** 2012-11 (star, length), 2009-06 (volume, share with votes), and the second half of 1999 (star, length, share with votes; all in the thinnest early data, so treat with caution).
  - The old "2012-08" break was an artefact of the scan-window edge; with the wider window the real location is **2012-11**.
  - **Helpful share has no extra break in the full data**, only the mid-2014 one.
- **Start-year sensitivity** (`q4_breaks_sensitivity.tsv`): estimated from all data, from 2000, and from 2007. The mid-2014 test gives the same conclusion for every series (verified p≈0.08, not significant, at every start; all others p < 1e-7). The extra breaks do move with the start year, e.g. for volume 2000-11/2009-06 becomes 2009-04/2005-11/2012-12 or 2012-10/2010-07. **A change around late 2012 / early 2013 is found at every start; the other break dates are not stable and should not be treated as findings.**
  - Helpful share: no extra break in the full data, but 2004-08, 2011-12 and 2013-06 appear when starting from 2000, and 2010-12 and 2012-11 when starting from 2007. Whether an extra break exists depends on the start year, so this result is unstable.
- **Decision:** a 2012-11 break variable is optional, as is one near 2009 for volume. Other break dates depend on the start year and need outside evidence before going into the model.

### Q5 What is left after trend, season and breaks?

- **Tests:** residual autocorrelation, Ljung–Box (12 lags), AR order by AIC, residual ADF/KPSS. Table: `q5_residuals.tsv`; figure: `q5_residual_acf.png`.
- **Result:**

| Series | Lag 1 | Lag 12 | Ljung–Box p | AR order (AIC) | Residual stationary |
|---|---|---|---|---|---|
| Volume | 0.71 | −0.02 | 1e-67 | 2 | yes |
| Star rating | 0.42 | 0.06 | 7e-23 | 5 | yes |
| Median length | 0.44 | −0.02 | 5e-43 | 5 | yes |
| Very-short share | 0.30 | 0.04 | 5e-10 | 2 | yes |
| Verified share | 0.44 | −0.12 | 4e-15 | 2 | yes |
| Vine share | 0.49 | −0.20 | 1e-4 | 1 | yes |
| **Helpful share** | **0.86** | **0.35** | 1e-196 | 2 | yes (KPSS 0.14, fairly close to the boundary) |
| Share with votes | 0.68 | 0.08 | 2e-72 | 2 | yes |

- Helpful share has the stickiest residual, and lag 12 is still +0.35: a 12-month structure is not absorbed by the month terms. Because the month terms are not significant in Q3, this is not a simple fixed month effect; it could be a slowly changing seasonal shape or an unmodelled break.
- **Decision:** AR errors; for helpful share at least AR(2), and check whether a lag-12 term or a time-varying seasonal pattern is needed.

### Q6 Should the series be modelled together?

- **Test:** correlation between residuals. Table: `q6_residual_correlations.tsv`.
- **Result (main pairs):**

| Pair | Correlation |
|---|---|
| Star – length | −0.69 |
| Volume – share with votes | −0.53 |
| Volume – length | −0.48 |
| Verified – vine | −0.39 |
| Verified – star | +0.38 |
| Verified – share with votes | −0.37 |
| **Helpful share – share with votes** | **+0.36** |
| **Helpful share – volume** | **−0.36** |
| Very-short share – others | absolute value ≤ 0.08 |

- Part of these correlations may come from shared changes in category mix.
- **Decision:** model jointly except for very-short share (or at least use volume and share with votes as covariates for helpful share); treat very-short share separately.

---

## 3. Helpful share (the target): special notes

| Date | Volume | Helpful share | Share with votes |
|---|---|---|---|
| 2000-06 | 111 k | 0.727 | 0.876 |
| 2005-06 | 93 k | 0.722 | 0.926 |
| 2010-06 | 164 k | 0.733 | 0.682 |
| 2012-06 | 555 k | 0.705 | 0.547 |
| 2013-06 | 1.76 M | 0.679 | 0.421 |
| 2014-05 | 1.70 M | 0.692 | 0.393 |
| 2014-08 | 2.90 M | 0.607 | 0.298 |
| 2015-08 | 3.81 M | 0.646 | 0.266 |

- Helpful share stays around 0.7 for years, drops to about 0.6 in mid-2014, then recovers slowly.
- **Selection:** the share with votes falls from 93% in 2005 to 27% in 2015, so the group of "reviews with votes" changes composition; helpful share describes a smaller and smaller part of all reviews.
- The most recent reviews are right-censored (not yet voted on), so the tail of 2015 may be biased or noisy. **This was not tested in this run**; when modelling, compare results with and without the last 3–6 months.
- It does not accumulate with review age, unlike volume. Its mid-2014 drop (−10 points) overlaps in time with the appearance of very-short reviews, and should be handled as a separate event in the model.

---

## 4. Suggested model

For each monthly series (volume and length in log10):

```
y_t = trend
      + month terms (volume, vine, share with votes; length optional; none for helpful share)
      + 2014-07 intervention (level + slope; except verified and vine)
      + verified dip window, 2014-06 to 2014-11
      + 2012-11 break (optional)
      + AR(p) errors (helpful share: p ≥ 2)
```

- Window: all data (months with n < 50 removed); also run versions starting from 2000 and from 2007 as sensitivity checks.
- Compare a joint model (volume, share with votes, verified and vine as covariates for helpful share) with single-series models.
- Treat very-short share separately (split at June 2014).

---

## 5. Limitations

- Only 232 monthly points (vine: 96); many tests are run separately with no multiple-testing correction.
- The break test is conservative (a 2-SD break is hard to detect), so "not detected" does not mean "no break"; extra-break dates depend on the start year.
- Breaks around 1999 sit in the thinnest early data and are low-confidence.
- The two 2014 changes and the 2006 volume dip have no external explanation.
- The very-short threshold (≤ 20) has not been sensitivity-tested.
- The latest months of helpful share may be affected by vote lag; not tested.
- Changes in the overall star rating include category-mix effects.
- The false-positive rate and power of the break scan come from simulations of an earlier version and were not re-validated for the current window and thresholds.

---

## 6. Files

| File | Question |
|---|---|
| `q1_coverage.png`, `q1_coverage_by_year.tsv` | Q1 |
| `q2_trend_overview.png`, `q2_trend_tests.tsv` | Q2 (includes plots of the 8 series) |
| `q3_seasonality.tsv` | Q3 |
| `q4_mid2014_dates.tsv`, `q4_breaks.tsv`, `q4_breaks_sensitivity.tsv` | Q4 |
| `q5_residual_acf.png`, `q5_residuals.tsv` | Q5 |
| `q6_residual_correlations.tsv` | Q6 |
| `monthly_series.tsv` | the 8 monthly series themselves (model input) |

> Note: the old `q3_seasonality.png`, `q4_mid2014.png` and `q4_breaks.png` in `figures/` belong to cancelled figures and can be deleted.
