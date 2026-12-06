#!/bin/bash
set -euo pipefail
cat="$1"; shard="$2"; reps="$3"
python3 bootstrap.py --category "$cat" --products "${cat}_products.csv.gz" \
    --shard "$shard" --reps "$reps" --out "${cat}_boot_${shard}.csv"
rm -f "${cat}_products.csv.gz"
