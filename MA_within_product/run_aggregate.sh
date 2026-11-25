#!/bin/bash
set -euo pipefail
export MPLCONFIGDIR="${_CONDOR_SCRATCH_DIR:-$PWD}/.mpl"
for f in out_*.tar.gz; do tar xzf "$f"; done
mkdir -p boot && mv ./*_boot_*.csv boot/
python3 aggregate.py --indir . --outdir final_results
tar czf final_results.tar.gz final_results
