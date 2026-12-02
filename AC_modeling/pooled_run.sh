#!/bin/bash
set -euo pipefail
export MPLCONFIGDIR="${_CONDOR_SCRATCH_DIR:-$PWD}/.mpl"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-4}"
python3 pooled_category.py --categories categories.txt --outdir pooled_results
tar czf pooled_results.tar.gz pooled_results
rm -rf pooled_results amazon_reviews_us_*.tsv
