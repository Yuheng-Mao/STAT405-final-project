#!/bin/bash
set -euo pipefail
cat="$1"; in="amazon_reviews_us_${cat}_v1_00.tsv"
python3 cat_length.py --category "$cat" --input "$in" --out "${cat}_catlen.json"
rm -f "$in"
