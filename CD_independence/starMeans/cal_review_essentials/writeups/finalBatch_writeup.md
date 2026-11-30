# Final batch results: buyers, reviewers, sellers

Run on CHTC on 11/30 and checked on the same day. The data is `results/finalBatch/` (23 CSVs plus `inputFiles.txt`). Review length is a **word count** throughout.

## 0. Data check

- **All 23 CSVs came back.** They cover 36 files and 36 categories plus an ALL row. **102,894,245 reviews** were kept.
- **Multilingual file excluded.** That removes **6.9M reviews (6.3%)** compared with the earlier jobs (109.8M), and the 6 tiny "categories" it created (Luggage, Kitchen, etc.) are gone.
- **Dropped rows:** 5,177 rows were dropped, all for `review_length = 0` (AC/MA's filter). Nothing failed the star, date, votes or Vine checks.
- **Books and Ebook have only one file each**, and they are the *later* parts: `Books_v1_02` and `Digital_Ebook_Purchase_v1_01`. Kaggle also has Books v1_00/v1_01 and Ebook v1_00, and they are not in `cleaned_dataset/`. So Books (3.1M reviews) and Ebook (5.1M) are partial slices, and **Books covers only 1995–2005**: it is the oldest slice of Books reviews, so Books has no post-2014 data at all. **Ebook covers only 1999–2013** (also no post-2014 data). **Worth telling the group.** AC/MA's "one file per category" is therefore the same set of files we have. The 77–82% gap we flagged earlier came from multilingual rows being merged into those categories, not from a missing file: Digital Video Download now has 4.06M reviews, which is 79% of the old 5.12M, exactly MA's share.
- **What changed from the earlier results:** almost nothing at the ALL level. Each number below is new vs. old.
  - Mean length by star: 340 / 408 / 407 / 405 / 293 words (was 345 / 416 / 414 / 408 / 296). **Same inverted U.**
  - Helpful rate, 5+ votes: 1★ .554 → 5★ .823 (was .542 → .815).
  - First review vs. its own product: +0.168 (was +0.167). Top review: −0.123 stars (was −0.12), with 1★ 1.36× over-represented (was 1.39×).
  - Bursts: 4.66% of 20+ products (was 4.91%). Burst products' later average is still +0.27 above the rest.
  - Vine vs. verified on the same product: +0.05 stars (unchanged).

## 1. Single-star helpfulness (new; ≥1 and ≥5 votes)

| | 1★ | 2★ | 3★ | 4★ | 5★ |
|---|---|---|---|---|---|
| Share of reviews | 8.8% | 5.1% | 8.1% | 17.2% | 60.9% |
| Share of all helpful votes | **15.2%** | 6.0% | 8.3% | 15.9% | 54.7% |
| % with any vote | **63.9%** | 55.5% | 48.1% | 40.4% | 37.1% |
| Helpful votes per review | **3.29** | 2.24 | 1.95 | 1.76 | 1.71 |
| Mean helpful ratio, ≥1 vote | .552 | .571 | .604 | .723 | **.739** |
| Mean helpful ratio, ≥5 votes | .554 | .599 | .667 | .803 | **.823** |
| Pooled ratio, ≥5 votes (sum helpful ÷ sum total) | .571 | .643 | .736 | .850 | .862 |
| AC credibility-weighted mean, ≥5 | .563 | .612 | .677 | .809 | .830 |
| Mean length (words) | 340 | **408** | 407 | 405 | 293 |
| Top review ÷ share of reviews (20+ products) | **1.36×** | 1.22× | 1.11× | 0.97× | 0.93× |

**Read:** this is a visibility vs. approval trade-off. 1★ reviews get the most attention: 1.7× their share of votes, most likely to be voted on, and the most over-represented as the top review. They get the lowest approval, though. Each step up in stars raises the helpful ratio, with the big jump between 3★ and 4★. All three helpfulness measures (mean, pooled, AC-weighted) rank the stars the same way.

## 2. Matching the group's method (helpModelsMA)

This is MA's helpful model refit on every file, with ≥5 votes, credibility weights, and 5★ as the reference.

- **1★ vs 5★:** −0.247 with product fixed effects, −0.252 pooled (ALL). Per category for YM/AC/MA's top 10 (FE): −0.17 (Mobile Apps) to −0.35 (DVD download). **MA reported −0.17 to −0.34. That matches.**
- **Length:** +0.17 per 10× words (FE; pooled +0.14). The per-category range is 0.06–0.26, against AC's 0.07–0.24. **Matches.**
- **Verified** +0.01 (FE), **Vine** −0.09 (FE). Both have the same sign as AC/MA.
- R² is 0.23 pooled and 0.28 within product.
- SEs are not clustered here, so quote point estimates only next to theirs.

---

## BUYERS: what to look for in the review section

**B1. A 4 in one category isn't a 4 in another.**

The share of 5★ reviews runs from 87% (Gift Cards) and 80% (Digital Music) down to 45% (Software, Digital Software). A product average of **4.1 beats 6% of products in Gift Cards, 15% in Music, 38% overall, 61% in Wireless, 78% in Software and 83% in Digital Software** (products with 20+ reviews). The median product is 4.75 in Gift Cards and 3.50 in Digital Software. So judge a rating against its category.

**B2. Is the rating settled yet? Wait for about 30 reviews.**

These are products with 50+ reviews. The table compares the average shown after k reviews with where the product ends up.

| After k reviews | Typical miss (mean abs) | Within ±0.25★ | Shows the same rounded half-star | Average bias |
|---|---|---|---|---|
| 1 | 0.87 | 12% | 12% | +0.17 |
| 5 | 0.46 | 34% | 30% | +0.11 |
| 10 | 0.34 | 47% | 43% | +0.07 |
| 20 | 0.25 | 63% | 54% | +0.04 |
| 30 | 0.19 | 73% | 63% | +0.02 |

Early averages run high and miss by a third of a star at 10 reviews.

**B3. Review count matters as much as the stars.** This is from snapshot.csv: we take what the page showed at review k and compare it with the average of the next 20 reviews.

- At **10 reviews showing 4.4–4.5**, the next 20 average **4.29**.
- At **1,000 reviews showing 4.2–4.3**, the next 20 average **4.30**.
- **So a 4.5 with 10 reviews is about as good a bet as a 4.3 with 1,000.**
- At 10 reviews showing 4.8–5.0, the next 20 average 4.54, and 6% of them are 1–2★.
- At 1,000 reviews, the shown average holds: 4.84 → 4.80.

The lesson is to shrink small-sample ratings toward about 4.2.

**B4. Read the 2★ and 3★ reviews.** They're the longest (408 and 407 words vs. 293 for 5★). They get voted on the least among critical reviews (55% and 48% get any vote), but voters who do vote rate them more helpful than 1★ reviews (.60/.67 vs .55 with 5+ votes). They're the balanced middle that sorting by helpfulness tends to bury.

**B5. Burst warning signs.**

- 4.7% of products with 20+ reviews have a burst: at least 5 five-star reviews in 3 days, at 10× the product's normal pace.
- Inside a burst, only **58% of reviews are verified, vs. 67%** for the same products outside it.
- The burst window averages 4.89, and later reviews drop to 4.37 (−0.52).
- Burst products still end up **+0.27 higher** than non-burst products.

So a burst inflates the moment it happens, but it marks products that also do well later.

**B6. "Most helpful" sorting favors old reviews, especially after 2014.**

- In 2005, 92% of reviews got at least one vote, at 8.0 helpful votes each. In 2015 it was **27% at 0.71**.
- A product's **1st review collects 12.6 helpful votes vs. 1.0 for its 101st–500th**, which is 7.2× the product average. **17% of first reviews end up as the top review.**
- In products whose reviews all had 2+ years to collect votes, the first review still gets 3.4× the product average. So it isn't only time. Early reviews sit at the top and keep getting seen.
- The top review is 0.12★ below the rest and 1.36× more likely to be 1★, but it's roughly representative.

---

## REVIEWERS: how to be influential

**R1. Write more. Length pays, with diminishing returns after about 500 words.**

Helpful ratio (≥1 vote) by length:

| Words | ≤10 | 21–50 | 101–200 | 301–500 | 501–1000 | 1001–2000 | 2000+ |
|---|---|---|---|---|---|---|---|
| 1★ | .22 | .40 | .53 | .60 | .62 | .64 | .64 |
| 5★ | .33 | .54 | .72 | .79 | .81 | .84 | .86 |

**Approval** flattens after about 500 words. **Visibility** keeps rising: a 1★ review over 2,000 words gets 22.5 helpful votes on average vs. 0.4 for one of 10 words or fewer.

**R2. Especially for complaints, and the middle ratings gain the most.** These are within-product slopes per 10× length (MA FE model with interactions):

| Star | Slope |
|---|---|
| 1★ | +0.18 |
| 2★ | +0.20 |
| 3★ | **+0.22** |
| 4★ | +0.17 |
| 5★ | +0.15 |

So "especially if it's a complaint" holds: a critical review gains about 20–40% more from length than a 5★ one.

**R3. To be seen, go 1★. To be approved, go 3★ or higher.** See the single-star table in section 1. 1★ reviews are 8.8% of reviews but get 15% of all helpful votes.

**R4. Review early.** See B6: early reviews get the most votes and become the top review. That holds even when every review had two years to collect votes.

**R5. The verified badge doesn't earn votes.** These are comparisons within the same product, verified minus unverified, with Vine excluded (804k products):

- Verified reviews get **1.9 fewer helpful votes**.
- They are **14 points less likely** to get any vote and **256 words shorter**.
- They are rated **0.15★ higher**.
- Their helpful ratio is slightly lower (−0.012 with 5+ votes).

Most of this is era. Unverified reviews are older and much longer. Controlling for length, era and votes, MA's model gives verified +0.01, which is essentially nothing.

**R6. Vine reviewers show what works: write very long, detailed reviews.** On the same product, Vine reviews are **1,049 words longer** and get **+4.6 helpful votes** (more votes on 72% of products). They are +0.06 more helpful with 5+ votes, and only +0.05★ more generous.

The catch: in the model that controls for length, Vine is −0.09. Their edge comes from length and detail, not from being Vine.

---

## SELLERS: how to make a product look better

**S1. The first 10 reviews mostly set the trajectory.** Average of the next 20 reviews, by the average after 10 reviews:

| Average after 10 reviews | <3.0 | 3.0–3.4 | 3.5–3.9 | 4.0–4.1 | 4.4–4.5 | 4.8–5.0 |
|---|---|---|---|---|---|---|
| Next 20 average | 2.96 | 3.53 | 3.86 | 4.06 | 4.29 | 4.54 |

Products regress toward about 4.1 but keep most of the gap. Earlier result (company job, 533k products): the correlation between the first-10 average and the later average is 0.65. With 0 bad reviews among the first 10, later reviews average 4.40, vs. 3.53 with 3 or more.

**S2. Launch ratings are inflated, then flat.**

- The 1st review is +0.17 above the product's own average, the 2nd +0.12, the 3rd +0.09, and reviews 6–10 +0.01.
- By time: the first month is +0.065, months 6–35 run about −0.01 to −0.02, and after five years it's +0.03 (survivors).
- The pooled within-product slope is +0.014★ per year, but 52% of products trend down.

Expect a 4.6 at launch to settle about 0.1–0.2 lower. After that, no steady decay.

**S3. Category choice changes how a rating reads.** See B1. If a product fits more than one category, a 4.1 is the 61st percentile in Wireless but the 38th overall.

**S4. Bursts aren't the problem.** See B5. Burst products do end up +0.27★ above non-burst products later on. Early momentum is associated with good products, not with a later crash. The verified share inside bursts (58%) is the one red flag.

**S5. Launch season doesn't matter (new).** These are products with 20+ reviews, by the month of their first review, compared with products launched the same year in the same category.

- Every month is within **±0.005★**. The seasonal pattern is Dec–Feb +0.002, Mar–May 0.000, Jun–Aug −0.002, Sep–Nov −0.001.
- In raw averages, December launches look lowest (4.132 vs. 4.154 in March). That's only because more December launches happen in later, lower-rated years.
- **Honest answer: there is no good or bad month to launch.**

**S6. Holiday-season reviews don't rate higher (new).** Within the same product, by review month:

- **January is highest (+0.02)**, probably post-holiday gift recipients.
- **June is lowest (−0.016)**.
- Nov–Dec is −0.008 / −0.002.
- In raw averages, Jan–Mar are about 4.17–4.18 vs. Sep–Nov 4.14–4.15.

All of these effects are under 0.03★. Not worth a slide beyond "no gift-season bump."

---

## Caveats

- **Books and Ebook are partial files** (see section 0).
- **No review_id**, so possible duplicates stay in.
- **Product = product_parent** everywhere except the MA model, which uses product_id like AC/MA.
- **Older numbers include the multilingual reviews.** pHighLong (P(4–5★ | long) = .743 vs .823 short), earlyFit/earlyGroups, negShare/negHelp and verGap/short14 have not been rerun. The ALL-level changes above suggest they'd move by about 0.01 at most.
- **Snapshot and stability tables** use products that kept getting reviews (n ≥ k+20 or ≥ 50), so they describe products that survived.
- **All of this is descriptive.** Early reviews and bursts *predict* outcomes; they don't prove a cause.
