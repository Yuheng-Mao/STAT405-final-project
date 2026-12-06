#!/bin/bash
# POST script for (7): combine every <group>.burst. Writes
#   burst.csv          per category (+ ALL) and class (burst / none), products with
#                      >= 20 reviews: n_products, share_of_products, mean_star (avg of
#                      product averages), pct_1star, anchor_n (reviews in the burst or
#                      busiest window), anchor_mean, anchor_verified, rest_verified,
#                      n_after, after_mean (+ CI), after_minus_anchor (+ CI),
#                      n_before_after, after_minus_before (+ CI)
#   burstCompare.csv   per category: after_mean of burst products minus after_mean of
#                      non-burst products (+ CI), and the same for mean_star.
#                      Negative = burst products end up rated lower afterwards.
#   burstTiming.csv    category,days_since_first_review,n_burst_products
#   burstYear.csv      category,year,n_bursts,n_products_started,bursts_per_1000_products
#   burstExamples.csv  the biggest bursts (top 10 per category), biggest first
# All CIs are 95% normal intervals over products.

cat *.burst > burst.all || exit 1

awk -F ',' '
  function ci(s, ss, n,   m, sd) {                    # "mean,lo,hi" over products
    if (n < 2) return "NA,NA,NA"
    m = s / n; sd = sqrt((ss - n * m * m) / (n - 1)); return sprintf("%.4f,%.4f,%.4f", m, m - 1.96 * sd / sqrt(n), m + 1.96 * sd / sqrt(n)) }
  function diff(k1, k2, s, ss, n,   m1, m2, v1, v2) {   # two-sample mean difference, k1 - k2
    if (n[k1] < 2 || n[k2] < 2) return "NA,NA,NA"
    m1 = s[k1] / n[k1]; m2 = s[k2] / n[k2]
    v1 = (ss[k1] - n[k1] * m1 * m1) / (n[k1] - 1) / n[k1]; v2 = (ss[k2] - n[k2] * m2 * m2) / (n[k2] - 1) / n[k2]
    return sprintf("%.4f,%.4f,%.4f", m1 - m2, m1 - m2 - 1.96 * sqrt(v1 + v2), m1 - m2 + 1.96 * sqrt(v1 + v2)) }
  $1 == "S" { for (q = 1; q <= 2; q++) { c = (q == 1) ? $2 : "ALL"; cats[c] = 1; k = c SUBSEP $3
                for (i = 4; i <= NF; i++) A[k, i] += $i
                np[k] = A[k, 4]; sm[k] = A[k, 6]; smm[k] = A[k, 7]; na[k] = A[k, 9]; sa[k] = A[k, 10]; saa[k] = A[k, 11] } }
  $1 == "T" { for (q = 1; q <= 2; q++) { c = (q == 1) ? $2 : "ALL"; T[c "," $3] += $4 } }
  $1 == "Y" { for (q = 1; q <= 2; q++) { c = (q == 1) ? $2 : "ALL"; Yb[c "," $3] += $4; Yp[c "," $3] += $5 } }
  $1 == "E" { print substr($0, 3) > "burstExamples.tmp" }
  END {
    print "category,class,n_products,share_of_products,mean_star,pct_1star,anchor_n,anchor_mean,anchor_verified,rest_verified,n_after,after_mean,after_lo,after_hi,after_minus_anchor,ama_lo,ama_hi,n_before_after,after_minus_before,amb_lo,amb_hi" > "burst.csv"
    print "category,after_mean_diff,diff_lo,diff_hi,mean_star_diff,msd_lo,msd_hi,n_burst,n_none" > "burstCompare.csv"
    for (c in cats) {
      tot = np[c, "burst"] + np[c, "none"]
      for (j = 1; j <= 2; j++) { cl = (j == 1) ? "burst" : "none"; k = c SUBSEP cl; n = A[k, 4]; if (!n) continue
        printf "%s,%s,%d,%.5f,%.4f,%.4f,%.2f,%.4f,%.4f,%.4f,%d,%s,%s,%d,%s\n", c, cl, n, n / tot, A[k, 6] / n, A[k, 8] / n,
          A[k, 20] / n, A[k, 17] / n, A[k, 18] / n, A[k, 19] / n, A[k, 9], ci(A[k, 10], A[k, 11], A[k, 9]), ci(A[k, 12], A[k, 13], A[k, 9]),
          A[k, 14], ci(A[k, 15], A[k, 16], A[k, 14]) > "burst.csv" }
      printf "%s,%s,%s,%d,%d\n", c, diff(c SUBSEP "burst", c SUBSEP "none", sa, saa, na), diff(c SUBSEP "burst", c SUBSEP "none", sm, smm, np),
        np[c, "burst"], np[c, "none"] > "burstCompare.csv" }
    print "category,days_since_first_review,n_burst_products" > "burstTiming.csv"
    for (k in T) print k "," T[k] > "burstTiming.csv"
    print "category,year,n_bursts,n_products_started,bursts_per_1000_products" > "burstYear.csv"
    for (k in Yp) printf "%s,%d,%d,%s\n", k, Yb[k], Yp[k], (Yp[k] ? sprintf("%.2f", 1000 * Yb[k] / Yp[k]) : "NA") > "burstYear.csv"
  }
' burst.all

echo "category,product_parent,title,burst_start,n5_in_burst,n_in_burst,n_reviews,burst_mean,before_mean,after_mean,product_mean" > burstExamples.csv
[[ -f burstExamples.tmp ]] && sort -t ',' -k5,5nr burstExamples.tmp >> burstExamples.csv
rm -f burstExamples.tmp

for f in burst.csv burstCompare.csv burstTiming.csv burstYear.csv; do
  { grep '^category' $f; grep -v '^category' $f | sort; } > $f.tmp && mv $f.tmp $f
done
echo "burst.csv:"; cat burst.csv; echo; echo "burstCompare.csv:"; cat burstCompare.csv; echo; echo "burstExamples.csv (top 5):"; head -6 burstExamples.csv
