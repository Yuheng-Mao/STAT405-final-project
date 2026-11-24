#!/bin/bash
# Test the steps without HTCondor (like sd/serial.sh). Copies each file into
# a temporary empty folder first, the way an execute machine would see it.

./pre.sh || exit 1
for file in $(cat fileList); do
  tmp=$(mktemp -d)
  cp "${file#file://}" starSums.sh "$tmp"
  (cd "$tmp" && ./starSums.sh "$file")
  cp "$tmp"/*.sums .
  rm -rf "$tmp"
done
./post.sh
cat starMeans
