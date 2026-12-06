#!/bin/bash
# One HTCondor job: clean + fit one category, return only small results.
# Input: the group's cleaned TSV transferred from /staging (see fit.sub);
# if it is not there, clean_fit.py downloads the raw Kaggle file instead.
set -euo pipefail
cat="$1"
export MPLCONFIGDIR="${_CONDOR_SCRATCH_DIR:-$PWD}/.mpl"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-4}"
in="amazon_reviews_us_${cat}_v1_00.tsv"

python3 clean_fit.py --category "$cat" --outdir "out_$cat" --input "$in" "${@:2}"

tar czf "${cat}_results.tar.gz" "out_$cat"
# remove the data so HTCondor never copies it back to learn
rm -rf "out_$cat" "$in" "${cat}.zip"
