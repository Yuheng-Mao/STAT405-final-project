#!/bin/bash
set -euo pipefail
export MPLCONFIGDIR="${_CONDOR_SCRATCH_DIR:-$PWD}/.mpl"
for f in *_lenstar.tar.gz; do tar xzf "$f"; done
python3 length_star_agg.py --indir . --outdir lenstar_results --categories categories.txt
tar czf lenstar_results.tar.gz lenstar_results
