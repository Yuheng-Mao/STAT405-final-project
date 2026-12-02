#!/bin/bash
set -euo pipefail
cat="$1"
in="amazon_reviews_us_${cat}_v1_00.tsv"
python3 length_star.py --category "$cat" --input "$in" --outdir "ls_$cat"
tar czf "${cat}_lenstar.tar.gz" "ls_$cat"
rm -rf "ls_$cat" "$in"
