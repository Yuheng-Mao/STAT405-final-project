#!/bin/bash
# Writes the HTCondor submit file for time_trend_analysis.py. Run it in /home/yjiang453/project.
#
#   ./make_sub.sh          -> run_trend.sub   (all data files)
#   ./make_sub.sh test     -> test.sub        (first data file only, for a quick end-to-end check)
#
# It only READS the data folder (file names and sizes); it never writes, moves or deletes anything there.
# Everything it creates lands in the current directory (/home).
#
# Optional overrides:  DISK=150 ./make_sub.sh    (request_disk in GB)
#                      ARGS="--top-n 3" ./make_sub.sh   (default: no extra arguments)
set -e

DATA=${DATA:-/staging/groups/stat605_group05/cleaned_dataset}
MODE=${1:-full}
ARGS=${ARGS-}

files=$(ls "$DATA"/amazon_reviews_*.tsv 2>/dev/null || true)
[ -n "$files" ] || { echo "No amazon_reviews_*.tsv in $DATA"; exit 1; }

if [ "$MODE" = "test" ]; then
    files=$(echo "$files" | head -1)
    OUT=test.sub
    ARGS=""
else
    OUT=run_trend.sub
fi

# request_disk = 1.5 x size of the input files + 5 GB (unless DISK is given)
total_kb=$(du -skc $files | tail -1 | cut -f1)
DISK=${DISK:-$(( total_kb * 3 / 2 / 1024 / 1024 + 5 ))}

inputs="time_trend_analysis.py"
for f in $files; do inputs="$inputs, file://$f"; done

cat > "$OUT" <<EOF
universe        = container
container_image = docker://jiangyz0123/trend-env:v1

executable      = run_trend.sh
arguments       = $ARGS

transfer_input_files    = $inputs
transfer_output_files   = results.tar.gz
should_transfer_files   = YES
when_to_transfer_output = ON_EXIT

# only machines that can read /staging
Requirements    = (Target.HasCHTCStaging == true)

log    = trend.log
output = trend.out
error  = trend.err

request_cpus   = 1
request_memory = 8GB
request_disk   = ${DISK}GB

queue 1
EOF

echo "wrote $OUT"
echo "  data files   : $(echo "$files" | wc -l)"
echo "  input size   : $(( total_kb / 1024 / 1024 )) GB (approx.)"
echo "  request_disk : ${DISK}GB"
echo "  arguments    : ${ARGS:-(none)}"
