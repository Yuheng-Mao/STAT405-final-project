#!/bin/bash
# POST script for hist: add up every <file>.hist and find each category's
# median review_length -> "medians" (lines "category,median").
# Median = first length whose cumulative count reaches half the reviews.

cat *.hist |
  awk -F ',' '{ n[$1 "," $2] += $3 } END { for (k in n) print k "," n[k] }' |
  sort -t ',' -k1,1 -k2,2n > hist.all

# read hist.all twice: totals on the first pass, cumulative counts on the second
awk -F ',' '
  NR == FNR { tot[$1] += $3; next }
  { cum[$1] += $3
    if (!($1 in med) && cum[$1] >= tot[$1] / 2) med[$1] = $2 }
  END { for (k in med) print k "," med[k] }
' hist.all hist.all | sort > medians

if [[ ! -s medians ]]; then echo "medians.sh: no medians computed" 1>&2; exit 1; fi
