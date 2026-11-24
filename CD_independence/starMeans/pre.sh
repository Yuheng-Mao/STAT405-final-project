#!/bin/bash
# PRE script: list the category TSVs for starSums.sub, one per line.
#
# Set dataDir to wherever the cleaned TSVs live. If they are in /staging,
# each path gets a file:// prefix so HTCondor copies the file straight
# from /staging to the compute node (as in HW4), not through learn.

dataDir=/staging/groups/STAT_DSCP/CHANGE_ME/cleaned_dataset

case $dataDir in
  /staging/*) ls -1 $dataDir/*.tsv | sed 's|^|file://|' > fileList ;;
  *)          ls -1 $dataDir/*.tsv > fileList ;;
esac

if [[ ! -s fileList ]]; then
  echo "pre.sh: no .tsv files found in $dataDir" 1>&2
  exit 1
fi

mkdir -p log error output
