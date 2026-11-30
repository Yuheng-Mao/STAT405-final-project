#!/bin/bash
# usage: burst.sh <group>     (run where the group's TSVs are in the current folder)
# (7) Review bursts: a product (product_parent, >= MINN reviews) has a burst if
# some window of W days holds >= K five-star reviews, that is >= RATIO times
# what the product's own average pace would give for W days, and >= SHARE5 of
# the reviews in the window are 5 stars. The strongest such window (most
# 5-star reviews) is "the burst".
# Every product also gets an ANCHOR: its burst window if it has one, otherwise
# its busiest W-day window (most reviews of any star). "Before" = reviews before
# the anchor, "after" = reviews more than GAP days after it ends. Comparing
# burst products' after-ratings with non-burst products' after-ratings at the
# same kind of anchor is the "do their later ratings fall" comparison.
# Writes <group>.burst:
#   S,category,class,nProducts,nReviews,sumMean,sumMean^2,sumShare1,
#     nWithAfter,sumAfter,sumAfter^2,sumAfterMinusAnchor,sumAfterMinusAnchor^2,
#     nWithBefore,sumAfterMinusBefore,sumAfterMinusBefore^2,sumAnchorMean,sumAnchorVer,sumRestVer,sumAnchorN
#       class = burst / none; sums over products (means are per product)
#   T,category,daysSinceFirstBin,nBurstProducts      when in a product's life the burst is
#   Y,category,year,nBursts,nProducts                bursts by start year, products by first-review year
#   E,category,parent,title,burstStart,n5InBurst,nInBurst,nReviews,burstMean,beforeMean,afterMean,productMean
#       the TOPE biggest bursts in the category, for slide examples
# Needs all of a product's reviews in date order, so it sorts.

MINN=20      # products with at least this many reviews
W=3          # window length in days
K=5          # at least this many 5-star reviews in the window
RATIO=10     # ... and at least RATIO x the product's average W-day count
SHARE5=0.8   # ... and at least this share of the window's reviews are 5-star
GAP=30       # "after" starts this many days after the window ends
MINSIDE=5    # need this many before/after reviews to use that side
TOPE=10

if [[ $# -ne 1 ]]; then echo "usage: $0 <group>" 1>&2; exit 1; fi
g=$1
echo "working on $g: $(ls *.tsv | tr '\n' ' ')" 1>&2

awk -F '\t' -v OFS='\t' '
  FNR == 1 { p = s = ve = c = d = t = 0
             for (i = 1; i <= NF; i++) {
               if ($i == "product_parent")    p = i
               if ($i == "star_rating")       s = i
               if ($i == "verified_purchase") ve = i
               if ($i == "review_date")       d = i
               if ($i == "product_title")     t = i
               if ($i == "product_category")  c = i }
             if (!p || !s || !ve || !c || !d || !t) { print FILENAME ": missing a needed column" > "/dev/stderr"; exit 1 }
             next }
  !($s ~ /^[1-5]$/ && $p != "" && $d ~ /^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]/) { skip++; next }
  { tt = $t; gsub(/[,"]/, " ", tt); print $p, substr($d, 1, 10), $s, ($ve == "Y" ? 1 : 0), $c, substr(tt, 1, 80) }
  END { print skip + 0 " rows skipped (missing/odd values)" > "/dev/stderr" }
' *.tsv > cols.tmp || exit 1

LC_ALL=C sort -t $'\t' -k1,1 -k2,2 -S 1G -T . cols.tmp |
awk -F '\t' -v MINN=$MINN -v W=$W -v K=$K -v RATIO=$RATIO -v SHARE5=$SHARE5 -v GAP=$GAP -v MINSIDE=$MINSIDE -v TOPE=$TOPE '
  function dayno(x,   y, m, dd) {           # days since 1970-01-01 (civil calendar)
    y = substr(x, 1, 4) + 0; m = substr(x, 6, 2) + 0; dd = substr(x, 9, 2) + 0
    if (m <= 2) { y--; m += 12 }
    return 365 * y + int(y / 4) - int(y / 100) + int(y / 400) + int((153 * (m - 3) + 2) / 5) + dd - 719469 }
  function flush(   i, j, span, expct, c5, cn, best, bi, bj, busy, ai, aj, cl, k, sm, s1, nb, sb, na, sa, nr, vr, va, mn, am, e, x, lo) {
    if (n >= MINN) {
      span = day[n] - day[1] + 1; expct = n * W / span
      P5[0] = 0; for (i = 1; i <= n; i++) P5[i] = P5[i - 1] + (st[i] == 5)
      best = 0; busy = 0; j = 1
      for (i = 1; i <= n; i++) {            # window = reviews dated day[i] .. day[i]+W-1
        if (i > 1 && day[i] == day[i - 1]) continue
        if (j < i) j = i
        while (j <= n && day[j] <= day[i] + W - 1) j++
        c5 = P5[j - 1] - P5[i - 1]; cn = j - i
        if (c5 >= K && c5 >= RATIO * expct && c5 >= SHARE5 * cn && c5 > best) { best = c5; bi = i; bj = j - 1 }
        if (cn > busy) { busy = cn; ai = i; aj = j - 1 } }
      if (best > 0) { cl = "burst"; ai = bi; aj = bj } else cl = "none"
      k = cat "," cl
      sm = 0; s1 = 0; nb = sb = na = sa = 0; nr = vr = 0; va = 0; am = 0
      for (i = 1; i <= n; i++) {
        sm += st[i]; if (st[i] == 1) s1++
        if (i >= ai && i <= aj) { am += st[i]; va += ve[i] }
        else { nr++; vr += ve[i] }
        if (day[i] < day[ai]) { nb++; sb += st[i] }
        if (day[i] > day[ai] + W - 1 + GAP) { na++; sa += st[i] } }
      mn = sm / n; am /= (aj - ai + 1)
      Sp[k]++; Sn[k] += n; Sm[k] += mn; Smm[k] += mn * mn; S1[k] += s1 / n
      Sam[k] += am; Sav[k] += va / (aj - ai + 1); Srv[k] += (nr ? vr / nr : 0); San[k] += aj - ai + 1
      if (na >= MINSIDE) { x = sa / na; Na[k]++; Sa[k] += x; Saa[k] += x * x; Sd[k] += x - am; Sdd[k] += (x - am) ^ 2
        if (nb >= MINSIDE) { Nab[k]++; Sab[k] += x - sb / nb; Sabb[k] += (x - sb / nb) ^ 2 } }
      Yp[cat "," substr(dt[1], 1, 4)]++
      if (cl == "burst") {
        Yb[cat "," substr(dt[ai], 1, 4)]++
        x = day[ai] - day[1]; Tb[cat "," (x <= 30 ? "0-30" : x <= 180 ? "31-180" : x <= 365 ? "181-365" : x <= 730 ? "366-730" : "731+")]++
        e = sprintf("E,%s,%s,%s,%s,%d,%d,%d,%.3f,%s,%s,%.3f", cat, prev, title, dt[ai], best, aj - ai + 1, n, am,
              (nb >= MINSIDE ? sprintf("%.3f", sb / nb) : "NA"), (na >= MINSIDE ? sprintf("%.3f", sa / na) : "NA"), mn)
        if (ne < TOPE) { ne++; EX[ne] = e; EB[ne] = best }
        else { lo = 1; for (i = 2; i <= ne; i++) if (EB[i] < EB[lo]) lo = i
               if (best > EB[lo]) { EX[lo] = e; EB[lo] = best } } } }
    n = 0 }
  $1 != prev { flush(); prev = $1; cat = $5; title = $6 }
  { n++; dt[n] = $2; day[n] = dayno($2); st[n] = $3; ve[n] = $4 }
  END { flush()
        for (k in Sp) printf "S,%s,%d,%d,%.6f,%.6f,%.6f,%d,%.6f,%.6f,%.6f,%.6f,%d,%.6f,%.6f,%.6f,%.6f,%.6f,%d\n", k, Sp[k], Sn[k], Sm[k], Smm[k], S1[k],
            Na[k], Sa[k], Saa[k], Sd[k], Sdd[k], Nab[k], Sab[k], Sabb[k], Sam[k], Sav[k], Srv[k], San[k]
        for (k in Tb) printf "T,%s,%d\n", k, Tb[k]
        for (k in Yp) printf "Y,%s,%d,%d\n", k, Yb[k], Yp[k]
        for (k in Yb) if (!(k in Yp)) printf "Y,%s,%d,0\n", k, Yb[k]
        for (i = 1; i <= ne; i++) print EX[i] }
' > "$g.burst"
rm -f cols.tmp
