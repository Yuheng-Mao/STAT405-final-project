# MA_compare_result

Comparing reviews of the same product (MA). Code and results are in [`MA_within_product/`](MA_within_product/); all file names below are relative to that folder.

**Question.** Are low-rated reviews (1–2★) longer than high-rated reviews (4–5★) *when both describe the same product*, and does that hold across categories, over time, and for verified purchases?

**Why compare within products.** A pooled comparison mixes two effects:

1. **Within a product:** unhappy buyers may write more.
2. **Across products:** some products get long reviews and also more low ratings.

Comparing the low and high reviews of each `product_id` removes the second effect, so the remaining gap is the part attributable to the rating itself. The same idea is applied to helpfulness (helpful ÷ total votes), the group's modelling outcome.

## How this connects to the rest of the project

| Teammate | What this part reuses |
|---|---|
| LS (exploration) | Review length is right-skewed, so the analysis works on log10(length) and reports geometric ratios and medians. |
| CD (independence) | Length vs star is an inverted U, so star enters as a factor with 5★ as the reference, not as a linear term. |
| YM (products) | Reviews concentrate in a few products, so the product is the bootstrap resampling unit. |
| YJ (time trend) | Mid-2014 structural break, so every result is also split into before and after 2014-07-01. |
| AC (modelling) | Same top-10 categories, same cleaned `/staging` files, same credibility weights (verified ×1.5 / unverified ×0.5, Vine ×0.5) and helpfulness specification (≥5 votes), here with and without product fixed effects. |

## Methods

Data: `/staging/groups/stat605_group05/cleaned_dataset/amazon_reviews_us_<Category>_v1_00.tsv` for the ten categories in `MA_within_product/categories.txt`.

Rows are dropped if any of these hold:

- the star rating is not 1–5
- the length is ≤ 0
- the date is invalid
- the votes are inconsistent (helpful > total)
- the Y/N flags are invalid

Duplicate `review_id`s are removed when that column exists. Length is the cleaned `review_length` column (characters).

1. **Pooled vs same-product length ratio** (bootstrap).
   - *Pooled:* mean log10 length of all 1–2★ reviews minus that of all 4–5★ reviews, reported as a geometric ratio. The arithmetic mean ratio and mean difference are also reported.
   - *Same product:* for every product with at least 3 low and 3 high reviews, take the product's own low-minus-high difference in mean log10 length. Then average over products, and report the share of products whose low reviews are longer and the median per-product gap in characters.
   - *Gap due to product mix:* 1 − log(same-product ratio) / log(pooled ratio).
2. **Product fixed-effects regression of review length.**
   - Model: log10(length) ~ star (1–4 vs 5) + verified + Vine + post-2014.
   - Fitted pooled and with product fixed effects (within transformation), credibility-weighted and unweighted, with SEs clustered by product.
   - Sensitivity checks: `product_parent` fixed effects (merges variants of a product) and the ≥3/≥3 matched sample.
3. **Product fixed-effects helpfulness model.**
   - Outcome: helpful ÷ total votes, for reviews with ≥5 votes.
   - Model: helpfulness ~ star + log10 length + log votes + verified + Vine + trend + post-2014.
   - Fitted pooled (as in AC) and with product fixed effects. This shows whether AC's star and length effects survive once each product is compared only with itself.
4. **Persistence checks.** The same-product ratio is computed separately for before vs after 2014-07 and for verified vs unverified reviews.
5. **Uncertainty.** A product-level (cluster) bootstrap with B = 1000 per category: whole products are resampled with replacement, and the CIs are 95% percentile intervals.

## CHTC workflow

```
                   summarize  (10 jobs, one per category, reads /staging)
                        │  product-level sums  ->  products/<cat>_products.csv.gz
                        ▼
                   boot       (50 jobs = 10 categories × 5 shards × 200 resamples)
                        │  results/<cat>_boot_<shard>.csv
                        ▼
                   agg        (1 job: CIs, figures, results_summary.md)
```

The stage-1 jobs reduce each category to a small product-level table of sums (n, Σ length, Σ log10 length for low and high reviews, overall and per stratum). Because the bootstrap only needs those sums, the 50 resampling jobs run on a few MB each and never touch the raw data.

To run it, log in to `learn.chtc.wisc.edu` and run:

```bash
git clone https://github.com/Yuheng-Mao/STAT405-final-project.git   # or git pull
cd STAT405-final-project/MA_within_product
condor_submit_dag pipeline.dag
condor_q                                    # watch progress
# when done:
tar xzf final_results.tar.gz && cat final_results/results_summary.md
```

| File | Role |
|---|---|
| `summarize_products.py` / `run_summarize.sh` / `summarize.sub` | Stage 1: product tables, fixed-effects fits, star profile, examples |
| `bootstrap.py` / `run_bootstrap.sh` / `bootstrap.sub` | Stage 2: product-level bootstrap shards |
| `aggregate.py` / `run_aggregate.sh` / `aggregate.sub` | Stage 3: CIs, figures, `results_summary.md` |
| `pipeline.dag`, `prepare.sh` | DAG and its PRE script (creates folders and `boot_jobs.txt`) |

Only numpy, pandas and matplotlib are needed. The fixed-effects fits and clustered SEs are implemented directly, and all jobs use the same container as AC (`quay.io/jupyter/scipy-notebook:python-3.11`).

## Outputs (`MA_within_product/final_results/`)

| File | Content |
|---|---|
| `results_summary.md` | All key numbers as tables (generated automatically) |
| `fig1_pooled_vs_same_product.png` | Low/high length ratio, pooled vs same product, per category |
| `fig2_star_profile_fe.png` | % longer than 5★ by star, pooled vs product FE |
| `fig3_per_product_gap.png` | Distribution of the per-product gap; share of products where low reviews are longer |
| `fig4_strata.png` | Same-product ratio before/after 2014-07 and verified/unverified |
| `fig5_helpful_fe.png` | Helpfulness coefficients, pooled vs product FE |
| `bootstrap_summary.csv`, `fe_coefficients.csv`, `star_profile.csv`, `example_products.csv`, `job_stats.csv` | Full tables; `job_stats.csv` holds runtime and memory per job |

## Results (CHTC run, 2026-11-24, B = 1000 per category)

This run covered 35.5 M reviews in 10 categories. The same-product comparisons use 252,000 products that each have ≥3 low and ≥3 high reviews. All tables are in [`MA_within_product/final_results/results_summary.md`](MA_within_product/final_results/results_summary.md).

**1. Low-rated reviews are longer than high-rated reviews of the same product, in every category.**
- Same-product geometric length ratio (1–2★ ÷ 4–5★): from 1.13 (Mobile Apps) to 1.49 (Toys). All 95% CIs exclude 1.
- Share of products whose low reviews are longer: 60% (Mobile Apps) to 76% (PC, Toys).
- Median per-product gap: +8 characters (Mobile Apps) to +74 characters (Video Games).

**2. Product mix explains only a small part of the gap.** Comparing within products shrinks the pooled ratio by 10–38%. In Watches the within-product gap is even slightly larger than the pooled one. The product fixed-effects star coefficients are almost identical to the pooled ones (Fig. 2), and merging product variants (`product_parent`) does not change them. So the length gap is mainly a within-product behaviour, not a consequence of some products attracting both complaints and long reviews.

**3. The shape is an inverted U, not a straight line.**
- 2★ reviews are the longest in every category: +29% (Pet Products) to +95% (Video Games) longer than 5★ reviews of the same product.
- 1★ reviews are shorter than 2★ reviews.
- Even 4★ reviews are 12–47% longer than 5★ reviews.

This matches CD's finding of an inverted U.

**4. The gap grew sharply after mid-2014** (consistent with YJ's structural break). The same-product ratio was 1.02–1.21 before July 2014 and 1.29–2.23 after, and it rose in every category. It is also larger for verified than for unverified purchases in 9 of 10 categories; Mobile Apps is the exception.

**5. Helpfulness effects survive the product fixed effects.**
- A 1★ review has a helpful ratio 0.17–0.34 lower than a 5★ review of the same product, about the same as AC's pooled estimates.
- Longer reviews are rated more helpful in every category: +0.06 to +0.26 per 10× length, again close to the pooled values.
- So AC's star and length effects are not an artefact of comparing different products.

**Caveats**
- Length is in characters, taken from the cleaned files.
- The arithmetic-mean ratio (1.12–1.44) is smaller than the geometric ratio because long 5★ reviews form a heavy right tail. That is why the geometric ratio and medians are the main measures.
- The ≥3/≥3 product sample covers 52–93% of reviews in most categories but only 13% in Shoes, where most products have few reviews.

**Resources.** Each summary job read one 0.14–1.1 GB file and used 16–161 s and 0.75–5.1 GB peak memory, so the request was lowered from 10 GB to 7 GB after this run. The 50 bootstrap jobs each took under a minute. The whole DAG finished about 16 minutes after submission (21:39 to 21:55), including queueing.

## Category and review length (CHTC run, 2026-12-01)

Does review length depend on product category? Code and results are in [`MA_category_length/`](MA_category_length/) (`condor_submit_dag catlen.dag`). Ten jobs, one per category (3–26 s and ≤ 0.75 GB each), plus one aggregation job split the variance of log10(review length) over all 35.5 M reviews.

| Explained by | η² (share of variance) |
|---|---|
| Category | 4.4% |
| Star rating, within category | 2.7% |
| Product (includes category) | 31.4%* |

- Length does differ by category: the median runs from 113 (Digital Video Download) to 209 (Video Games), consistent with LS's Kruskal–Wallis test. But category explains only 4.4% of the variance; most of the variation is between individual reviews.
- η² measures a share of variance, not whether an effect exists: star rating also explains only 2.7%, yet low-star reviews are consistently longer than high-star reviews of the same product (Results above).
- *Products with one or two reviews explain their own length almost fully, so the product share is overstated (Shoes: 52.8%).

![Variance explained](MA_category_length/results/fig_catlen_eta2.png)

![Length by category](MA_category_length/results/fig_catlen_by_category.png)
