# Cal: review length, helpfulness, and buyer/reviewer/seller analysis

These files back Cal's slides, "Amazon reviews: what buyers, reviewers and sellers should know" (Dec 2, 2026).
We won't end up using all of these, but i think these are good ideas for how we can turn the presentation into more of a "so what" and connect it to real life people

- **Data:** the group's cleaned Kaggle Amazon US Customer Reviews TSVs, read from `/staging/groups/stat605_group05/cleaned_dataset/` on CHTC. The data itself is not included.
- **Jobs:** each job is an HTCondor DAG that runs one job per category. A POST script then combines the per-category results.

```
code/finalBatch/   the main job: produces nearly every number in the deck
code/pHighLong/    P(4–5★ | long review) with a product bootstrap
results/           the 25 result CSVs that the slides quote
writeups/          the full write-up, plus a check against teammates' numbers
```

**Running a job:** copy its folder to the submit server, then run `./pre.sh` followed by `condor_submit_dag <name>.dag`.

## Definitions

- **Review length** is a **word count**.
- **Helpful ratio** is `helpful_votes / total_votes` for each review. It is reported two ways:
  - for reviews with 1 or more votes (YJ's sample);
  - for reviews with 5 or more votes (LS/AC/MA's sample).
- **Pooled ratio** is the sum of helpful votes divided by the sum of total votes.
- **AC's credibility weights** are (verified ? 1.5 : 0.5) × (Vine ? 0.5 : 1).
- **Pre/post 2014** means before or after 2014-07-01 (YJ's break).
- **Short review** means 20 words or less.
- **Product** means `product_parent`. The exception is `helpModelsMA.csv`, which uses `product_id` to match MA.
- **Rows kept by finalBatch** follow AC/MA's filters:
  - stars 1–5;
  - a valid date;
  - length > 0;
  - 0 ≤ helpful ≤ total;
  - Vine and verified recorded as Y/N.

  The `multilingual_US` file was excluded because it repeats US reviews. That leaves 102.9M reviews in 36 categories.
- **Older-run files.** These results come from earlier runs that still included the multilingual file, so their numbers can differ by about 1%:
  - `pHighLong.csv`
  - `short14Gap.csv`
  - `verGap.csv`
  - `earlyFit.csv`
  - `earlyGroups.csv`
- **Data limits.** Books covers 1995–2005 and Ebook covers 1999–2013, so neither category has any post-2014 data.

## Slide → source

| # | Slide | Numbers from `results/` |
|---|---|---|
| 2 | The data | `inputs`, `catStars`, `groupHelp`, `catBench` |
| 4 | Length by star (340 / 408 / 407 / 405 / 293 words) | `starHelp` (`mean_len`) |
| 5 | 2014 policy change | `starHelp` (`pct_short20`), `short14Gap` |
| 6 | Long reviews lean critical | `pHighLong` |
| 7 | Helpfulness model matches the group | `helpModelsMA`, `starHelp`; group ranges in `writeups/group_numbers_check.md` |
| 9 | A 4 isn't a 4 | `catPercentile`, `catBench`, `catStars` |
| 10 | Is the rating settled? | `stability` |
| 11 | Count vs stars | `snapshot` |
| 12 | Read the 2★ and 3★ reviews | `starHelp` |
| 13 | "Most helpful" is skewed | `helpYear`, `rankHelp`, `topStars` |
| 14 | Verified badge | `matchedGap`, `verGap` |
| 16 | Which star gets your complaint seen | `starHelp`, `topStars` |
| 17 | Write, write, write | `lenHelp`, `helpModelsMA` |
| 18 | Get there early | `rankHelp` |
| 19 | Learn from Vine | `matchedGap`, `helpModelsMA`, `groupHelp` |
| 20 | Helpful votes are a flawed signal | `starHelp`, `rankHelp`, `helpYear`; Danescu-Niculescu-Mizil et al., WWW 2009 |
| 22 | First 10 reviews | `snapshot` (k = 10), `earlyFit`, `earlyGroups` |
| 23 | Launch glow / decay | `rankHelp`, `decayTime`, `decaySlope` |
| 24 | Category benchmarks | `catBench`, `catPercentile` |
| 25 | When to launch | `launch`, `reviewMonth` |
| 26 | Review bursts | `burst`, `burstCompare` |

`writeups/finalBatch_writeup.md` explains every column and cutoff.

## Caveats

- These results are descriptive, not causal.
- Standard errors are not clustered by product, except in the pHighLong bootstrap. Compare point estimates with AC and MA rather than confidence intervals.
