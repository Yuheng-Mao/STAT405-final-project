#!/bin/bash
# One HTCondor job: summarize one category, return only small files.
set -euo pipefail
cat="$1"
export MPLCONFIGDIR="${_CONDOR_SCRATCH_DIR:-$PWD}/.mpl"
in="amazon_reviews_us_${cat}_v1_00.tsv"
python3 summarize_products.py --category "$cat" --input "$in" --outdir "out_$cat" "${@:2}"
mv "out_$cat/${cat}_products.csv.gz" .
tar czf "out_$cat.tar.gz" "out_$cat"
# remove the data so HTCondor never copies it back to learn
rm -rf "out_$cat" "$in"
