#!/bin/bash
# PRE script: list the category TSVs, one per line (same as starMeans).
# /staging paths get a file:// prefix so HTCondor copies straight from /staging.

dataDir=/staging/groups/stat605_group05/cleaned_dataset

case $dataDir in
  /staging/*) ls -1 $dataDir/*.tsv | sed 's|^|file://|' > fileList ;;
  *)          ls -1 $dataDir/*.tsv > fileList ;;
esac

if [[ ! -s fileList ]]; then
  echo "pre.sh: no .tsv files found in $dataDir" 1>&2
  exit 1
fi

mkdir -p log error output
