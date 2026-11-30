# Where the group's numbers come from, and do ours match?

Checked on Nov 29, 2026, against repo commit 3dc1df8, using Cal's real outputs in `results_real/`. Nothing new was run.

## 1. Number by number

| Group result (slides/report) | Where it comes from | Definition / filters | Our check |
|---|---|---|---|
| Inverted U: 1★ 345, 2★ 416, 3★ 414, 4★ 408, 5★ 296 | `CD_independence/starMeans` (**Cal's**) | Mean review_length over all 109.8M reviews | Same numbers (they're ours) |
| Pooled geometric ratio of 1–2★ to 4–5★ length (PC 1.60 … Video Games 1.72) | MA `summarize_products.py` → `aggregate.py` | mean log10(length) of low minus high, all reviews in **one file per category** (`amazon_reviews_us_<Cat>_v1_00.tsv`) | **Reproduced 9 of 10 exactly** from `short14.csv`. Digital Video Download: ours 1.36, MA's 1.32. MA's file holds only 79% of that category's reviews |
| Same-product ratio 1.13–1.49, pre/post 2014 split 1.02–1.21 vs 1.29–2.23 | MA, products with ≥3 low and ≥3 high reviews, cluster bootstrap B=1000 | Within product | **Can't reproduce.** It needs product-level sums. Our *pooled* versions point the same way: pre 1.13–1.26, post 1.30–2.49 (ALL: 1.14 → 1.64) |
| Very short reviews 0% → 18% in mid-2014 | YJ `time_trend_analysis.py`, `SHORT_LEN = 20` | review_length ≤ 20, all 42 categories | **Reproduced:** ours is 0.6% (May 2014), 1.4% (June), 16.5% (July), 17.7% (Aug), 18.1% (Sept) |
| Helpful share ~0.72 → 0.61 in mid-2014, share voted 93% → 27% | YJ | Monthly mean of helpful/total over reviews with ≥ 1 vote | **Reproduced to 3 decimals** at all 8 dates in YJ's table (e.g. 2014-05 0.692, 2014-08 0.608, 2015-08 0.646). This is the **same measure as our "all" set** |
| 1★ vs 5★ helpfulness: -0.15 to -0.36 (AC), -0.17 to -0.34 within product (MA) | AC `clean_fit.py`; MA same spec plus product FE | **≥ 5 votes**, per category (10 categories), credibility-weighted WLS: star + log10(length) + log(total votes) + verified + Vine + trend + post-2014 (+ log product popularity in AC), SEs clustered by product | Our **v5** M6: 5★ − 1★ = **+0.27** (all 42 categories pooled). That's inside their range. **Our +0.17 is the ≥1-vote set, so it isn't comparable** |
| LS binomial GLM, 5★ vs 1★ logit +1.18 | LS `ls_full_analysis.R` | ≥ 5 votes, LS's 10 categories, logit | Converted at a 1★ base of 0.54 this is about **+0.25**, consistent with our v5 |
| Length effect +0.07 to +0.24 per 10× length | AC/MA | log10(length) | Ours is linear (per 100 units), so the coefficients aren't comparable. Our `helpStarLen` bins show the same pattern: v5 1★ goes from 0.35 (<100) to 0.62 (1000+) |
| Boosting R² 0.26–0.43 | AC | **Held-out 20% of products**, weighted, per category, includes log(total votes) and product popularity | Not comparable. Ours is in-sample OLS, pooled, with no category terms: R² 0.05 (≥1 vote), **0.18 (≥5 votes)**. AC's WLS gets 0.14–0.39 on the same footing as its boosting |
| Top-10 table (Wireless 9.0M, PC 6.9M …) | LS: `full_category_metrics.tsv`, made outside the repo | Counts per file | Matches our counts to ≥ 99.7% for most categories. **Short by ~20%** for Mobile Apps, Ebooks, Video DVD and DVD download. **Music (5.5M, 7th largest) is missing** from LS's list |
| YM's top 15 categories / products | YM `analyze_single.py` (summary files not in the repo) | Per file | Counts run slightly below ours. **Wireless, Apparel, Ebooks, Video DVD, Music and Books are absent**, so YM most likely ran on a subset of files. The repo can't confirm this |

## 2. Helpfulness measure: ours vs theirs

Every teammate uses the same y = helpful_votes / total_votes per review. The differences are in the rest of the setup:

| | Ours (`helpfulness`) | AC / MA | LS |
|---|---|---|---|
| Vote threshold | ≥1 (`all`) **and ≥5 (`v5`)** | ≥5 | ≥5 |
| Categories | all 42 pooled | top 10 (YM list), fit separately | top 10 (LS list) |
| Model | OLS | credibility-weighted WLS (verified 1.5/0.5 × Vine 0.5), GLM, boosting | binomial logit |
| Length | linear | log10 | log10 |
| Time | year dummies (2010 base) | trend + post-2014 level/slope | none |
| Extra controls | none | log(total votes), Vine, verified, product popularity | Vine, verified, category × length |

**Bottom line:** use our **v5** numbers next to theirs. 5★ is +0.27 over 1★, which sits inside their 0.15–0.36. Drop the +0.17 headline.

## 3. Things that matter for the deck

1. **Units.** The group's slides, report, MA's "+74 characters" and YJ's "≤ 20 characters" all say **characters**. Cal confirmed on 11/29 that review_length is a **word count**. Our helpModels header still says "per 100 characters" and needs the same fix. The group needs to agree on one unit before 12/2.
2. **One file per category.** AC and MA read only `<Cat>_v1_00.tsv`. For Mobile Apps, Digital Video Download, Ebooks and Video DVD that file holds 77–82% of the reviews carrying that category label. Either the rest sits in a second file, or an overlapping file in `cleaned_dataset/` labels them with these categories. If it's an overlap (the Kaggle set has a multilingual file that repeats US reviews), then our all-file totals count those reviews twice. **Check `ls cleaned_dataset/` on learn.**
3. **The 2014 short-review wave drives about half of the post-2014 gap.** From our `short14Gap.csv`, the pooled ALL ratio after July 2014 is 1.64 with short reviews and 1.27 without them. Before July 2014 it is 1.14. Per category, PC drops from 1.99 to 1.45 and Toys from 1.82 to 1.36. MA's slide "Gap grew after 2014" should say that much of the growth is the new one-line reviews.
4. **Verified vs unverified (MA slide 7):** our pooled version agrees. ALL post-2014 is 1.64 for verified vs 1.49 for unverified, and pre-2014 is 1.14 vs 1.01.

## 4. What we can't reproduce without new jobs

- MA's within-product ratios, the share of products where low is longer, the bootstrap CIs and the fixed-effects coefficients (these need product-level tables)
- AC's per-category coefficients and R² (these need per-category fits with their controls and weights)
- LS's Kruskal-Wallis tests and per-category GLM
- YJ's stationarity, seasonality and break tests (we reproduce the levels, not the tests)
- Why YM's and LS's category lists differ (their input summaries aren't in the repo)
