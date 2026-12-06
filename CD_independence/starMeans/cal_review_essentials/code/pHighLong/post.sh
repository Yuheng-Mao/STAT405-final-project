#!/bin/bash
# POST script for boot: add every <file>.boot, then per category
#   P(high|long), P(high|short), risk ratio = P(high|long) / P(high|short)
# with 95% percentile bootstrap CIs. Also an "ALL" row pooling categories
# (each review still classed long/short by its own category's median).
# -> pHighLong.csv

cat *.boot |
  awk -F ',' '{ k = $1 "," $2; H[k] += $3; N[k] += $4; G[k] += $5; M[k] += $6
                a = "ALL," $2;  H[a] += $3; N[a] += $4; G[a] += $5; M[a] += $6 }
              END { for (k in H) print k "," H[k] "," N[k] "," G[k] "," M[k] }' |
  sort -t ',' -k1,1 -k2,2n |
  awk -F ',' '
    function pct(x, n, q,   i, j, t, idx) {      # sort x[1..n], return quantile q
      for (i = 2; i <= n; i++) { t = x[i]; for (j = i - 1; j >= 1 && x[j] > t; j--) x[j+1] = x[j]; x[j+1] = t }
      idx = int(q * n + 0.5); if (idx < 1) idx = 1; if (idx > n) idx = n
      return x[idx]
    }
    function flush(   lo1, hi1, lo2, hi2, lo3, hi3) {
      if (cat == "") return
      lo1 = pct(pl, nb, 0.025); hi1 = pct(pl, nb, 0.975)
      lo2 = pct(ps, nb, 0.025); hi2 = pct(ps, nb, 0.975)
      lo3 = pct(rr, nb, 0.025); hi3 = pct(rr, nb, 0.975)
      printf "%s,%s,%d,%.4f,%.4f,%.4f,%d,%.4f,%.4f,%.4f,%.3f,%.3f,%.3f,%d\n",
        cat, (cat in med) ? med[cat] : "own", n0, PL, lo1, hi1, m0, PS, lo2, hi2, RR, lo3, hi3, nb
    }
    NR == FNR { split($0, a, ","); med[a[1]] = a[2]; next }   # medians file
    FNR == 1 { print "category,median_length,n_long,p_high_long,pl_lo,pl_hi,n_short,p_high_short,ps_lo,ps_hi,risk_ratio,rr_lo,rr_hi,B" }
    $1 != cat { flush(); cat = $1; nb = 0 }
    $2 == 0 { n0 = $4; m0 = $6
              PL = ($4 > 0) ? $3 / $4 : 0; PS = ($6 > 0) ? $5 / $6 : 0
              RR = (PS > 0) ? PL / PS : 0; next }
    $4 > 0 && $6 > 0 && $5 > 0 {
      nb++; pl[nb] = $3 / $4; ps[nb] = $5 / $6; rr[nb] = pl[nb] / ps[nb] }
    END { flush() }
  ' medians - > pHighLong.csv

echo "ALL row: long/short use each category's own median" >&2
cat pHighLong.csv
