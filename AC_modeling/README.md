# Modeling: What Makes an Amazon Review Helpful? (Top-10 Categories)


## 1. Summary

**Question.** Within each of the 10 largest categories, how do star rating, review length, reviewer
credibility (Verified Purchase, Vine) and time relate to the **helpfulness ratio**
`Y = helpful_votes / total_votes`?

**Answer, in short.**
- **Star rating matters most.** Holding everything else fixed, a 1-star review's ratio is 0.15–0.36 lower
  than a 5-star review's.
- **Longer reviews are more helpful.** A review 10× longer has a ratio 0.07–0.24 higher.
- **Verified purchases** are rated slightly more helpful (+0.02 to +0.07).
- **Vine reviews** are rated less helpful (−0.04 to −0.15).
- **After mid-2014 the length and verified effects grew** in most categories, while the low-star penalty
  barely changed.
- **Model fit.** A gradient-boosting model predicts held-out products best (weighted R² 0.26–0.43) in
  9 of 10 categories. Mobile_Apps is hard for every model (R² ≤ 0.14).

## 2. Data

- **Source.** The group's cleaned Kaggle *Amazon US Customer Reviews* files on CHTC
  (`/staging/groups/stat605_group05/cleaned_dataset/amazon_reviews_us_<Category>_v1_00.tsv`, 4.7 GB for
  these 10 categories). The 10 categories are the 10 largest by total review count from the group's
  category ranking (YM).
- **Sample.** 35.5 M reviews read. We keep reviews with **≥ 5 total votes** (the "reliable sample" used by
  LS) and a valid star rating, date, length, Vine and Verified flag: **2.94 M reviews**.
- **Length** is `review_length` in characters.
- **Deduplication.** The cleaned files have no `review_id`, so no further de-duplication was done here.

| Category | Reviews read | Kept (≥5 votes) | Products | Job time (s) | Peak memory (GB) |
|---|---|---|---|---|---|
| PC | 6,908,554 | 511,761 | 94,628 | 81 | 1.32 |
| Mobile Apps | 5,033,376 | 504,841 | 39,909 | 49 | 1.23 |
| Toys | 4,864,249 | 405,943 | 120,261 | 73 | 1.14 |
| Shoes | 4,366,916 | 204,223 | 155,923 | 47 | 0.77 |
| Digital Video Download | 4,057,147 | 193,683 | 46,364 | 38 | 0.59 |
| Electronics | 3,093,869 | 291,276 | 52,391 | 35 | 0.87 |
| Pet Products | 2,643,619 | 203,255 | 52,400 | 24 | 0.69 |
| Camera | 1,801,974 | 250,725 | 44,372 | 37 | 0.75 |
| Video Games | 1,785,997 | 306,343 | 31,664 | 43 | 0.82 |
| Watches | 960,872 | 72,787 | 24,343 | 12 | 0.37 |

## 3. Methods

### How earlier group results shaped the model

| Earlier result | Used in the model as |
|---|---|
| LS: votes are noisy below 5; log length drives helpfulness; binomial GLM | `total_votes ≥ 5`; `log10(length)`; weighted binomial GLM as a second model |
| Report: credibility weights | weight `w = (verified ? 1.5 : 0.5) × (vine ? 0.5 : 1)`; equal weights as a check |
| CD: review length is inverted-U in stars | star rating as a factor (5 stars = reference) |
| YJ: mid-2014 break is mandatory; helpful share has no seasonality; 2015 is right-censored | `post2014` level + slope terms, linear trend, no month terms; refit without reviews from 2015-03 on |
| YM: reviews concentrate in a few products | `log(product review count)`; SEs clustered by product; train/test split by product |

### Models (fit separately in each category)

1. **Weighted least squares (main model):**
   `Y ~ star + log10(length) + log(total_votes) + verified + vine + trend + post2014 + post2014_slope + log(product count)`.
   Standard errors are clustered by `product_id`. The model is refit in four variants:
   - equal weights;
   - without the right-censored 2015 tail;
   - with `post2014` interactions (`log10 length`, 1–2 stars, verified);
   - with year fixed effects (reference 2012, years ≤ 2004 pooled) in place of trend and break.
  
   - #### Variables in the main model

Each row is one review with at least 5 total votes; the model is fit separately in each category.

**Outcome.** `Y = helpful_votes / total_votes`, the share of voters who found the review helpful (0 to 1).

| Variable | How it is computed | What its coefficient means |
|---|---|---|
| `star` | star rating 1–5, entered as a **categorical** variable with 5 stars as reference | four coefficients: how much higher/lower Y is for 1, 2, 3, 4 stars than for 5 stars |
| `log10(length)` | log base 10 of review length in characters | change in Y when a review is 10× longer |
| `log(total_votes)` | natural log of total votes | whether more-voted (more visible) reviews differ in Y; mainly a control |
| `verified` | 1 if Verified Purchase, else 0 | difference in Y for verified vs. unverified reviews |
| `vine` | 1 if Vine review, else 0 | difference in Y for Vine vs. other reviews |
| `trend` | years since 2010-01-01, from the review date (e.g. July 2012 ≈ 2.5, 2008 ≈ −2) | long-run change in Y per year |
| `post2014` | 1 if the review date is on or after 2014-07-01, else 0 | **level shift**: jump in Y at July 2014 |
| `post2014_slope` | years since 2014-07-01 for reviews on or after that date, else 0 | **slope change**: how much faster or slower Y changes per year after July 2014 |
| `log(product count)` | natural log of the number of reviews the product has in the category (all reviews, not only voted ones) | whether reviews of popular vs. niche products differ in Y |



**1. `trend` (long-run change).**
- *Definition:* years since 2010-01-01, from the review date (e.g. July 2012 ≈ 2.5, 2008 ≈ −2). The
  choice of 2010 only moves the intercept; it does not change any coefficient.
- *Why:* helpfulness drifts slowly over the years (YJ: the series is non-stationary mainly because of
  trend and breaks).
- *Alone it assumes:* one straight line from 1995 to 2015, with no jump and no bend.
- *Result:* small everywhere: −0.006 to +0.005 per year in 8 categories; larger only in Digital Video
  Download (+0.011) and Mobile Apps (+0.027).

**2. `post2014` (level shift).**
- *Definition:* 1 if the review date is on or after 2014-07-01, else 0.
- *Why:* YJ found an abrupt change in late June 2014 (helpful share fell about 10 percentage points as
  very short reviews flooded in) and called this break mandatory.
- *What it adds:* the line may **jump** at July 2014. With only `trend` and `post2014`, the slope after
  the jump would still be forced to equal the slope before.
- *Result:* small once stars and length are controlled: −0.033 (Mobile Apps) to +0.015 (Digital Video
  Download). Not significant in PC, Toys, Camera, Electronics and Video Games.

**3. `post2014_slope` (slope change).**
- *Definition:* years since 2014-07-01 for reviews on or after that date, else 0.
- *Why:* the break may change not only the level but also the direction or speed of change afterwards
  (YJ recommended a level + slope intervention).
- *What it adds:* this term **relaxes** the model rather than restricting it: without it, the trend
  after July 2014 would be forced to equal the trend before. After the break, Y changes by
  `trend + post2014_slope` per year.
- *Result:* positive and significant in 8 of 10 categories (+0.03 to +0.08 per year; largest in
  Watches, +0.077): helpfulness rose faster after July 2014. Not significant in PC (−0.001) and Mobile
  Apps (−0.012). Only about 1.2 years of data follow the break, and recent reviews have had less time to
  collect votes, so part of this rise may reflect right-censoring.


**Reading the three time terms together.** `trend`, `post2014` and `post2014_slope` form one straight
line with a bend at July 2014:

- before July 2014, Y changes by the `trend` coefficient per year;
- at July 2014, Y jumps by the `post2014` coefficient;
- after July 2014, Y changes by `trend + post2014_slope` per year.

This follows the time-trend analysis (YJ), which found the mid-2014 break must be modeled.

*Example (PC).* `trend` = −0.002, `post2014` = +0.009 (not significant), `post2014_slope` ≈ 0
(not significant). Once stars, length and credibility are held fixed, time barely changes
helpfulness in PC.

**Reading any coefficient.** Each coefficient is the effect of that variable *holding the others fixed*.
For example, in PC the `log10(length)` coefficient is 0.185. Two reviews with the same star rating,
verification status, Vine status, date and product popularity, one 10× longer than the other, differ
in Y by 0.185 on average.



2. **Weighted binomial GLM (logit)** for helpful out of total votes, with weights `total_votes × w`.
   Its quasi-binomial SEs are *not* product-clustered.
3. **Histogram gradient boosting** on the same predictors and weights, with permutation importance.

All three models are compared by weighted R² on a held-out **20% of products** (products never seen in
training).

### Assumptions and checks

- **Linear model and bounds.** WLS treats a bounded ratio as linear, so predictions can fall outside
  [0, 1]. The GLM respects the bounds and gives the same signs (Section 4.4).
- **Non-independent reviews.** Reviews of one product are not independent, so WLS SEs are clustered by
  product.
- **Weights.** The credibility weights are a design choice; equal weights change the key coefficients by
  at most 0.02 (Figure 6).

## 4. Results

### 4.1 Main effects (WLS)

![Helpful ratio by star](fig1_ratio_by_star.png)

![WLS coefficients](fig3_wls_coefficients.png)

| Effect (main WLS) | Range across categories | Notes |
|---|---|---|
| 1 star vs 5 stars | −0.15 (Mobile Apps) to −0.36 (Digital Video Download) | all p < 0.05 |
| 2 stars vs 5 stars | −0.10 to −0.29 | all p < 0.05 |
| log10(length), per 10× | +0.07 (Mobile Apps) to +0.24 (Video Games) | all p < 0.05 |
| Verified purchase | +0.02 to +0.07 (largest: Mobile Apps) | Digital Video Download not significant |
| Vine review | −0.04 to −0.15 (largest: Shoes) | none in Mobile Apps or Digital Video Download; Video Games not significant |



**How Figure 1 is computed.** This figure is *descriptive*: it is not adjusted for length, time or any
other variable. Within each category it uses the same sample as the models (reviews with ≥ 5 total
votes). Each review *i* gets two numbers:

- its helpfulness ratio `y_i = helpful_votes / total_votes`;
- its credibility weight `w_i = (1.5 if verified else 0.5) × (0.5 if Vine else 1)`.

Each bar is the weighted mean for one star rating: `Σ w_i·y_i / Σ w_i` over the reviews with that star
rating. In `clean_fit.py` this is
`(df.y * df.w).groupby(df.star).sum() / g.w.sum()`.

*Example.* Three 1-star reviews:
- 8/10 helpful, verified (w = 1.5);
- 2/10, unverified (w = 0.5);
- 5/10, verified Vine (w = 0.75).

They give (1.5·0.8 + 0.5·0.2 + 0.75·0.5) / (1.5 + 0.5 + 0.75) ≈ 0.61. The unweighted mean would be 0.50.

Two points to keep in mind:
- Each review counts by its weight, not by its number of votes, so this is not
  Σ helpful votes / Σ total votes.
- For PC, the bars are 0.55 for 1 star (145,850 reviews) and 0.84 for 5 stars (197,703 reviews).
  The effect of stars *after* controlling for length, credibility and time is the regression
  coefficient in the WLS coefficient plot below (PC: 1 star is 0.25 below 5 stars).

### 4.2 Time

![Raw yearly trend](fig2_time_trend.png)

![Year effects](fig8_year_effects.png)

- **Raw trend.** The raw ratio falls over time in most categories, e.g. PC from 0.85 (1999) to 0.68 (2014).
- **2004 to 2012.** After controlling for stars, length and credibility, years up to 2006 are still
  0.02–0.06 above 2012 in PC, Toys, Camera, Electronics and Watches. So this part of the decline is
  **not** only a shift in review mix.
- **After 2012.** The raw ratio keeps falling, but the adjusted year effects stay flat or **rise again**. The
  post-2012 drop (and YJ's mid-2014 drop) is explained by the mix of reviews: shorter and lower-star
  reviews became more common.
- **2015.** The adjusted effect is highest in 2015 in most categories (+0.02 to +0.08). This is consistent with
  right-censoring: recent reviews that already have ≥ 5 votes are a selected, more-helpful group.

![Changes after mid-2014](fig7_time_interactions.png)

| Change after 2014-07 (interaction) | Result |
|---|---|
| log10(length) | larger in 8 of 10 categories (+0.03 to +0.12; Shoes largest); unchanged in Digital Video Download and Video Games |
| Verified | larger in 7 categories (+0.02 to +0.06); smaller in Mobile Apps (−0.05) |
| 1–2 stars | mostly unchanged (Shoes +0.04, Camera +0.02, Toys −0.01) |

One reading: once very short reviews flooded in (mid-2014), long and verified reviews stood out more to
voters. This is an association, not a causal estimate.

### 4.3 Robustness

![Sensitivity](fig6_sensitivity.png)

Equal weights, or dropping reviews from 2015-03 on, change the length, 1-star and verified coefficients
by at most 0.02 in any category (largest: Video Games 1-star, equal weights).

### 4.4 Model comparison

![Model comparison](fig4_model_comparison.png)

| Category | WLS | Binomial GLM | Gradient boosting |
|---|---|---|---|
| PC | 0.32 | 0.33 | 0.38 |
| Mobile Apps | 0.14 | 0.13 | 0.10 |
| Toys | 0.21 | 0.22 | 0.26 |
| Shoes | 0.19 | 0.21 | 0.28 |
| Digital Video Download | 0.39 | 0.38 | 0.43 |
| Electronics | 0.25 | 0.25 | 0.28 |
| Pet Products | 0.22 | 0.23 | 0.27 |
| Camera | 0.28 | 0.28 | 0.33 |
| Video Games | 0.28 | 0.29 | 0.33 |
| Watches | 0.24 | 0.26 | 0.30 |

*Weighted R² on held-out products; a constant-mean baseline scores ≈ 0.*

- **Gradient boosting** gains 0.03–0.06 R² over the better linear model. Most of the gain probably comes
  from non-linear length and star effects.
- **Most important variables.** By permutation importance, star rating and length are the top two
  predictors everywhere (Figure 5). Length matters little in Mobile Apps.
- **The GLM** agrees with WLS in sign for star, length and verified in all categories. Vine is the
  exception: its sign flips in Video Games (WLS −0.04, not significant; GLM +0.15).

![Permutation importance](fig5_hgb_importance.png)



### 4.5 Is review length related to star rating?

Computed per review (unweighted) on **all 35.5 M reviews**, plus the ≥ 5-vote sample for comparison
(10 parallel CHTC jobs, 5–39 s each, ≤ 1.4 GB memory).

![Length by star](fig9_length_by_star_all.png)

![R2 of length on star](fig10_length_star_r2.png)

| Category | Pearson r (star, log10 length) | Spearman ρ | R² straight line | R² quadratic | R² star as 5 categories | Within-product r |
|---|---|---|---|---|---|---|
| PC | −0.17 | −0.19 | 0.028 | 0.037 | 0.037 | −0.16 |
| Mobile Apps | −0.09 | −0.11 | 0.007 | 0.009 | 0.009 | −0.08 |
| Toys | −0.17 | −0.20 | 0.030 | 0.039 | 0.040 | −0.15 |
| Shoes | −0.13 | −0.14 | 0.017 | 0.020 | 0.020 | −0.12 |
| Digital Video Download | −0.10 | −0.11 | 0.009 | 0.011 | 0.012 | −0.09 |
| Electronics | −0.13 | −0.16 | 0.017 | 0.028 | 0.028 | −0.12 |
| Pet Products | −0.10 | −0.11 | 0.010 | 0.014 | 0.014 | −0.08 |
| Camera | −0.14 | −0.17 | 0.021 | 0.030 | 0.030 | −0.14 |
| Video Games | −0.19 | −0.23 | 0.035 | 0.058 | 0.059 | −0.17 |
| Watches | −0.13 | −0.15 | 0.017 | 0.024 | 0.024 | −0.15 |

- **There is a relationship, but it is weak and not linear.** Higher-star reviews are shorter on average
  (r = −0.09 to −0.19; all significant with millions of reviews), yet star explains only 1–6% of the
  variation in length.
- **The shape is an inverted U.** Two-star reviews are longest, five-star reviews shortest, and one-star
  reviews in between. A quadratic curve explains 14–65% more than a straight line and almost reaches the
  maximum any function of star can explain (star as 5 categories). The fitted peak is at 1.8–2.5 stars.
- **It holds within the same product** (within-product r = −0.08 to −0.17), so it is not driven by
  differences between products.
- **The ≥ 5-vote sample reverses the sign.** There r is positive (+0.06 to +0.24) in 9 categories and
  −0.02 in Mobile Apps: reviews that collect many votes tend to be long and detailed regardless of stars.
  Conclusions about length and stars should therefore use all reviews. This is also why star is treated
  as a categorical variable in every model.

### 4.6 Adding category to a pooled model

All 10 categories pooled into one model (2.94 M reviews, same variables and weights; 1 CHTC job,
256 s, 6.1 GB memory, 4.5 GB disk). Models are compared on held-out products (20%).

| Model | Parameters | Held-out weighted R² |
|---|---|---|
| WLS, no category (M0) | 13 | 0.249 |
| WLS + category (M1) | 22 | 0.316 |
| WLS + category + category × length + category × low star (M2) | 41 | 0.324 |
| Gradient boosting, no category | – | 0.280 |
| Gradient boosting + category | – | **0.379** |

![Category R2](fig12_category_r2.png)

![Category effects](fig11_category_effects.png)

- **Category matters a lot.** Adding it raises held-out R² by 0.07 in WLS and by 0.10 in gradient
  boosting. Its terms are highly significant (Wald χ² = 19,750, df = 9, p < 0.001 in M1).
- **Category baselines** (M1, vs. PC, holding stars, length, credibility and time fixed):
  - higher in Pet Products (+0.11), Mobile Apps (+0.11), Shoes (+0.09), Toys (+0.07), Watches (+0.06),
    Electronics (+0.02) and Camera (+0.01);
  - lower in Video Games (−0.12) and Digital Video Download (−0.14).
- **Effects also differ by category.** Category × length is significant (χ² = 2,325, df = 9,
  p < 0.001), matching the per-category models. The category × low-star test (df = 10) is only
  indicative, because one of those terms overlaps with the star dummies.
- **Ignoring category biases other coefficients.**
  - Verified purchase drops from 0.059 (M0) to 0.032 (M1), so about half of the pooled "verified" effect
    reflects which categories have more verified reviews.
  - Length rises from 0.141 to 0.165, and Vine from −0.051 to −0.074.
- **This supports fitting each category separately** (Sections 4.1–4.4), which lets every effect
  differ by category.



## 5.Conclusion and Weaknesses
**Concusion**
- Star rating has the greatest impact. When other conditions are held constant, the helpfulness ratio for 1-star reviews is 0.15–0.36 lower than that for 5-star reviews, and for 2-star   reviews it is 0.10–0.29 lower. Readers tend to favor positive reviews. Longer comments are more helpful. For every tenfold increase in length, the helpfulness ratio rises by 0.07–0.24. The effect is strongest in Video Games and Camera categories, and weakest in Mobile Apps. Credibility has an influence, but it is relatively small. Verified reviews show a 0.02–0.07 increase, while Vine reviews show a 0.04–0.15 decrease. Time itself plays a minor role. The decline in the helpfulness ratio after 2012 mainly stems from changes in the composition of reviews (an increase in short and low-star reviews). After mid-2014, length and verification status became more important. Model performance: Gradient boosting performed best in 9 out of 10 categories (R² = 0.26–0.43), indicating that the effects of length and star rating are not simply linear. Mobile Apps were difficult to predict across all models (R² ≤ 0.14) because reviews there are generally very short, making length unable to distinguish quality effectively.


**Weakness**
- **Selection.** Only reviews with ≥ 5 votes are modeled, and the share of reviews receiving any vote fell
  from 93% (2005) to 27% (2015; YJ). Results describe voted reviews, not all reviews.
- **Uncertainty is understated in places.** GLM SEs are not product-clustered, and with ~0.5 M reviews
  per category almost every effect is "significant". Effect sizes matter more than p-values here.
- **Length measures verbosity, not content.** There is no text or sentiment information.
- **No `review_id` in the cleaned files**, so duplicate reviews (if any remain) were not removed here.
- **WLS can predict outside [0, 1].** The GLM is the bounded alternative.

## 6. Computation (CHTC)

- **Workflow.** HTCondor DAG `pipeline.dag`:
  - `fit.sub` queues one job per category in `categories.txt`;
  - each job receives its cleaned TSV directly from `/staging` (`file://` transfer, never through
    `learn`), fits all models, and returns only a small `<Category>_results.tar.gz`;
  - `aggregate.sub` then combines the tables and draws the figures.
- **Jobs.** 11 jobs per run: 10 parallel fits and 1 aggregation.
- **Container.** `quay.io/jupyter/scipy-notebook:python-3.11`, providing pandas, statsmodels,
  scikit-learn and matplotlib.
- **Resources.** Each fit took 12–81 s of compute, ≤ 1.32 GB memory and ≤ 1.1 GB disk. The requests are
  4 CPUs, 4 GB memory and 4 GB disk.

### Reproduce

```bash
git clone https://github.com/Yuheng-Mao/STAT405-final-project.git
cd STAT405-final-project/AC_modeling
chmod +x run_category.sh aggregate.sh && mkdir -p logs
condor_submit_dag pipeline.dag          # on learn.chtc.wisc.edu
tar xzf final_results.tar.gz            # tables + figures
```

**Options.** Add these after `$(category)` in `fit.sub`:
- `--min-votes N`;
- `--w-verified Y,N`;
- `--w-vine Y,N`.

If a category's file is not in `/staging`, `clean_fit.py` downloads the raw Kaggle file on the execute
node instead.

## 7. Files

| Path | Contents |
|---|---|
| `clean_fit.py` | per-category cleaning and all model fits |
| `aggregate.py` | combines categories, draws figures (`--from-final` redraws from the CSVs here) |
| `*.sub`, `*.sh`, `pipeline.dag`, `categories.txt` | HTCondor workflow |
| `coefficients.csv` | every coefficient: model, spec, category, estimate, SE, 95% CI, p |
| `model_metrics.csv` | held-out weighted R² and RMSE |
| `hgb_importance.csv` | gradient boosting permutation importance |
| `by_star.csv`, `by_year.csv` | descriptive summaries |
| `job_stats.csv` | rows read/kept, run time and memory per job |
| `fig1`–`fig8` (`.png`) | figures shown above |
