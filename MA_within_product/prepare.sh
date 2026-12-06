#!/bin/bash
# DAG PRE script: folders for logs and returned files; job list for the bootstrap stage.
set -euo pipefail
mkdir -p logs results products
shards=${SHARDS:-5}
: > boot_jobs.txt
while read -r c; do
  [ -n "$c" ] || continue
  for ((s = 0; s < shards; s++)); do echo "$c, $s" >> boot_jobs.txt; done
done < categories.txt
