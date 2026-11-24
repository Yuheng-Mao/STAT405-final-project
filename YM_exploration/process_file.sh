#!/bin/bash

INPUT_FILE="$1"
FNAME=$(basename "$INPUT_FILE")

awk -F'\t' '
BEGIN {
    col = 15;
    min = "9999-99-99";
    max = "0000-00-00";
    cnt = 0;
}
NR == 1 {
    for (i = 1; i <= NF; i++) {
        if ($i == "review_date") {
            col = i;
            break;
        }
    }
    next;
}
{
    val = $col;
    if (val ~ /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/) {
        cnt++;
        if (val < min) min = val;
        if (val > max) max = val;
    }
}
END {
    f = FILENAME;
    sub(/.*\//, "", f);
    if (cnt > 0) {
        printf "%-50s | %-10s | %-10s | %-12d\n", f, min, max, cnt;
    } else {
        printf "%-50s | %-10s | %-10s | %-12d\n", f, "N/A", "N/A", 0;
    }
}' "$INPUT_FILE"
