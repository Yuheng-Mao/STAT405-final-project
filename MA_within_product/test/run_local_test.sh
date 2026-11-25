#!/bin/bash
# Runs the whole MA pipeline on small fake data, without HTCondor, to check the code.
#   bash test/run_local_test.sh            (from MA_within_product/)
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
cats="PC Toys Shoes Camera"
python3 "$here/test/make_fake_data.py" --outdir "$work/data" --products 20000 $cats
cd "$work"
printf "%s\n" $cats > categories.txt
for c in $cats; do
  python3 "$here/summarize_products.py" --category "$c" \
      --input "data/amazon_reviews_us_${c}_v1_00.tsv" --outdir "out_$c" > /dev/null
  for s in 0 1; do
    python3 "$here/bootstrap.py" --category "$c" --products "out_$c/${c}_products.csv.gz" \
        --shard "$s" --reps 100 --out "boot/${c}_boot_$s.csv"
  done
done
python3 "$here/aggregate.py" --indir . --outdir final_results
echo "outputs in $work/final_results"
