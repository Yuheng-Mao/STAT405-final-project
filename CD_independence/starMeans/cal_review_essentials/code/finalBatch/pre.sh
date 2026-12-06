#!/bin/bash
# PRE script (shared by both nodes): group the cleaned TSVs by category and
# write "groupList", one line per category:
#     <group> <file1>,<file2>,...
# All files of one category go to the same job (e.g. Books_v1_00 + Books_v1_02),
# so a product is never split across jobs. Group name = file name minus a
# trailing _v1_00 / _00 / _part1 style suffix.
#
# EXCLUDED: any file with "multilingual" in its name. The Kaggle multilingual_US
# file repeats reviews that are already in the us_<Category> files (we found
# identical Mobile_Apps burst examples in both), and its rows get merged into
# the real categories by product_category, double counting them.
# The list of used / excluded files is written to inputFiles.txt.

dataDir=${1:-/staging/groups/stat605_group05/cleaned_dataset}

tmp=groupList.$$
all=$(ls -1 "$dataDir"/*.tsv 2>/dev/null)
if [[ -z $all ]]; then echo "pre.sh: no .tsv files found in $dataDir" 1>&2; exit 1; fi
{ echo "USED:";     echo "$all" | grep -iv multilingual | sed 's|.*/|  |'
  echo "EXCLUDED:"; echo "$all" | grep -i  multilingual | sed 's|.*/|  |'; } > inputFiles.txt
echo "$all" | grep -iv multilingual |
  awk -v pre="$( [[ $dataDir == /staging/* ]] && echo file:// )" '
    { f = $0; g = f; sub(/.*\//, "", g); sub(/\.tsv$/, "", g)
      sub(/_v[0-9]+_[0-9]+$/, "", g); sub(/_(part)?[0-9]+$/, "", g)
      if (g in files) files[g] = files[g] "," pre f
      else { order[++n] = g; files[g] = pre f } }
    END { for (i = 1; i <= n; i++) print order[i], files[order[i]] }' > $tmp

if [[ ! -s $tmp ]]; then echo "pre.sh: no usable .tsv files in $dataDir" 1>&2; rm -f $tmp; exit 1; fi
mv $tmp groupList          # atomic, since both PRE scripts may run at once
mkdir -p log error output
