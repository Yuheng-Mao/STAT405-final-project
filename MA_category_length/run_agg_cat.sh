#!/bin/bash
set -euo pipefail
export MPLCONFIGDIR="${_CONDOR_SCRATCH_DIR:-$PWD}/.mpl"
python3 aggregate_cat.py
tar czf catlen_results.tar.gz catlen_summary.md catlen_table.csv fig_catlen_eta2.png fig_catlen_by_category.png ./*_catlen.json
