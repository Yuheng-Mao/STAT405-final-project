#!/bin/bash
set -e
python3 time_trend_analysis.py --data-dir . --out-dir figures --save-agg agg "$@"
tar czf results.tar.gz figures agg
