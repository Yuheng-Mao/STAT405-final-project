#!/bin/bash
# usage: starSums.sh <path/to/category.tsv>
# Writes <category>.tsv.sums with one line per star: star,sumOfLengths,count
# (sums and counts, not means, so post.sh can combine files correctly).

if [[ $# -ne 1 ]]; then
  echo "usage: $0 <path/to/category.tsv>" 1>&2
  exit 1
fi

# The file arrives on the execute machine without its directory (or file://),
# so strip everything up to the last "/".
f=$(echo "$1" | sed 's|.*/||')
echo "working on $f" 1>&2

# Find the columns by name from the header, so column order doesn't matter.
awk -F '\t' '
  NR == 1 {
    for (i = 1; i <= NF; i++) {
      if ($i == "star_rating")   s = i
      if ($i == "review_length") l = i
    }
    if (!s || !l) { print "missing star_rating or review_length column" > "/dev/stderr"; exit 1 }
    next
  }
  $s ~ /^[1-5]$/ && $l ~ /^[0-9]+$/ { sum[$s] += $l; n[$s]++ }
  END { for (k in n) printf "%d,%d,%d\n", k, sum[k], n[k] }
' "$f" | sort -n > "$f.sums"
