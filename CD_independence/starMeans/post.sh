#!/bin/bash
# POST script: combine every <file>.sums into one mean per star.
# mean = (total of all lengths) / (total count), not an average of file means.

cat *.sums |
  awk -F ',' '{ sum[$1] += $2; n[$1] += $3 }
              END { for (k in n) printf "%d,%.2f\n", k, sum[k] / n[k] }' |
  sort -n > starMeans
