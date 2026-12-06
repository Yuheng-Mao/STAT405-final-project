#!/bin/bash
# usage: bootCounts.sh <path/to/category.tsv>   (needs "medians" next to it)
# Writes <file>.boot with lines
#   category,rep,highLong,nLong,highShort,nShort
# rep 0 = the actual data; reps 1..B = Poisson(1) cluster bootstrap, where each
# product_parent gets one random weight per rep and all its reviews share it.
# Weights are seeded by product_parent, so a parent split over several files
# gets the same weights everywhere and post.sh can just add the counts.

B=200          # bootstrap replicates; raise to 500-1000 if time allows

if [[ $# -ne 1 ]]; then echo "usage: $0 <path/to/category.tsv>" 1>&2; exit 1; fi
f=$(echo "$1" | sed 's|.*/||')
echo "working on $f" 1>&2

awk -F '\t' -v B=$B '
  # Own random numbers (Park-Miller), because awk srand() is not repeatable
  # in every awk version. Exact in double precision, so same on every machine.
  function unif() { X = (X * 16807) % 2147483647; return X / 2147483647 }
  function seed(id) { X = (id * 7919 + 12345) % 2147483646 + 1; unif(); unif() }
  # Poisson(1) draw (Knuth)
  function pois(   k, q) { k = 0; q = unif(); while (q > EXPL) { k++; q *= unif() }; return k }
  BEGIN { EXPL = exp(-1) }
  NR == FNR { split($0, a, ","); med[a[1]] = a[2]; next }   # medians file
  FNR == 1 {
    for (i = 1; i <= NF; i++) {
      if ($i == "product_parent")   p = i
      if ($i == "product_category") c = i
      if ($i == "star_rating")      s = i
      if ($i == "review_length")    l = i
    }
    if (!p || !c || !s || !l) { print "missing a needed column" > "/dev/stderr"; exit 1 }
    next
  }
  $s ~ /^[1-5]$/ && $l ~ /^[0-9]+$/ && ($c in med) {
    k = $c SUBSEP $p
    hi = ($s >= 4)
    if ($l + 0 > med[$c] + 0) { nL[k]++; hL[k] += hi } else { nS[k]++; hS[k] += hi }
    seen[k] = 1
  }
  END {
    for (k in seen) {
      split(k, kp, SUBSEP); cat = kp[1]
      cats[cat] = 1
      H0[cat] += hL[k]; N0[cat] += nL[k]; G0[cat] += hS[k]; M0[cat] += nS[k]
      seed(kp[2] + 0)                  # same parent -> same weights in every file
      for (r = 1; r <= B; r++) {
        w = pois()
        if (w) { j = cat SUBSEP r
                 H[j] += w * hL[k]; N[j] += w * nL[k]; G[j] += w * hS[k]; M[j] += w * nS[k] }
      }
    }
    for (cat in cats) {
      print cat ",0," H0[cat]+0 "," N0[cat]+0 "," G0[cat]+0 "," M0[cat]+0
      for (r = 1; r <= B; r++) { j = cat SUBSEP r
        print cat "," r "," H[j]+0 "," N[j]+0 "," G[j]+0 "," M[j]+0 }
    }
  }
' medians "$f" > "$f.boot"
