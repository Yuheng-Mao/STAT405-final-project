#!/bin/bash
# usage: lengthHist.sh <path/to/category.tsv>
# Writes <file>.hist with lines "category,review_length,count".
# (A histogram, not a median, so medians.sh can combine files exactly.)

if [[ $# -ne 1 ]]; then echo "usage: $0 <path/to/category.tsv>" 1>&2; exit 1; fi
f=$(echo "$1" | sed 's|.*/||')
echo "working on $f" 1>&2

awk -F '\t' '
  NR == 1 {
    for (i = 1; i <= NF; i++) {
      if ($i == "product_category") c = i
      if ($i == "star_rating")      s = i
      if ($i == "review_length")    l = i
    }
    if (!c || !s || !l) { print "missing a needed column" > "/dev/stderr"; exit 1 }
    next
  }
  $s ~ /^[1-5]$/ && $l ~ /^[0-9]+$/ { n[$c "," $l]++ }
  END { for (k in n) print k "," n[k] }
' "$f" > "$f.hist"
