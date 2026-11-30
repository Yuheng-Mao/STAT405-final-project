#!/bin/bash
# usage: final.sh <group>      (run where the group's TSVs are in the current folder)
#
# The last batch: everything still missing for the buyers / reviewers / sellers
# slides, in ONE pass over a category's files plus ONE sorted pass.
# Writes <group>.final: lines of sums and counts, tagged by the first field, so
# finalPost.sh can add categories together exactly. See README.txt for what each
# tag becomes.
#
# ROW FILTER (same as AC's clean_fit.py and MA's summarize_products.py):
#   star_rating in 1..5, review_date is YYYY-MM-DD, review_length > 0,
#   0 <= helpful_votes <= total_votes, vine and verified_purchase are Y or N,
#   product_id and product_parent not empty.
#   Dropped rows are counted by reason (tag F). No review_id in the cleaned
#   files, so no de-duplication (AC/MA de-duplicate on review_id when present).
#
# "Product" = product_parent (one Amazon review page; same as our company and
# consumer jobs). EXCEPTION: the MA-style helpfulness regressions (tag X) use
# product_id, exactly like AC and MA.

STABN=50                         # stability: products with >= this many reviews
STABK="1 3 5 10 20 30"           # ... checked after this many reviews
SNAPK="5 10 20 50 100 200 500 1000"  # snapshot: "the page shows k reviews"
NEXT=20                          # ... then look at the next NEXT reviews
MINL=20                          # launch season, review month, rank/decay, top review, percentiles
MINH=5                           # top review must have >= MINH helpful votes (same as topRev)
MINMATCH=3                       # verified vs unverified: >= 3 of each on the product (same as verGap)
MINVER=5                         # Vine vs verified: >= 1 Vine and >= 5 verified non-Vine (same as vineGap)
OLDCUT=2013-09-01                # "old" product: last review before this (2+ years to collect votes)
SHORT=20                         # short review = review_length <= 20 (same as YJ)

if [[ $# -ne 1 ]]; then echo "usage: $0 <group>" 1>&2; exit 1; fi
g=$1
echo "working on $g: $(ls *.tsv | tr '\n' ' ')" 1>&2

# ---------------------------------------------------------------- pass 1
# review-level tables (no sorting needed) + extract the columns pass 2 needs
awk -F '\t' -v OFS='\t' -v SHORT=$SHORT -v OUT="$g.p1" '
  function lbin(L) { return L <= 10 ? "001-010" : L <= 20 ? "011-020" : L <= 50 ? "021-050" : L <= 100 ? "051-100" : L <= 200 ? "101-200" : L <= 300 ? "201-300" : L <= 500 ? "301-500" : L <= 1000 ? "501-1000" : L <= 2000 ? "1001-2000" : "2001+" }
  FNR == 1 { p = pp = c = s = h = T = vi = ve = l = d = 0
             sub(/\r$/, "")
             for (i = 1; i <= NF; i++) {
               if ($i == "product_id")        p = i
               if ($i == "product_parent")    pp = i
               if ($i == "product_category")  c = i
               if ($i == "star_rating")       s = i
               if ($i == "helpful_votes")     h = i
               if ($i == "total_votes")       T = i
               if ($i == "vine")              vi = i
               if ($i == "verified_purchase") ve = i
               if ($i == "review_length")     l = i
               if ($i == "review_date")       d = i }
             if (!p || !pp || !c || !s || !h || !T || !vi || !ve || !l || !d) {
               print FILENAME ": missing a needed column" > "/dev/stderr"; bad = 1; exit 1 }
             fn = FILENAME; next }
  { sub(/\r$/, "")
    why = ""
    if ($s !~ /^[1-5]$/) why = "star"
    else if ($d !~ /^[12][0-9][0-9][0-9]-[01][0-9]-[0-3][0-9]$/) why = "date"
    else if ($l !~ /^[0-9]+$/ || $l + 0 == 0) why = "length"
    else if ($h !~ /^[0-9]+$/ || $T !~ /^[0-9]+$/ || $h + 0 > $T + 0) why = "votes"
    else if (($vi != "Y" && $vi != "N") || ($ve != "Y" && $ve != "N")) why = "vine_verified"
    else if ($p == "" || $pp == "") why = "product"
    if (why != "") { drop[fn "," why]++; next }

    cat = $c; gsub(/,/, " ", cat)
    st = $s + 0; H = $h + 0; TV = $T + 0; L = $l + 0; vine = ($vi == "Y"); ver = ($ve == "Y")
    yr = substr($d, 1, 4); mo = substr($d, 6, 2)
    kept[fn "," cat]++

    # R: category x star x year x half-year x vine x verified
    k = cat "," st "," yr "," (mo + 0 <= 6 ? 1 : 2) "," vine "," ver
    Rn[k]++; RL[k] += L; RG[k] += log(L); Rs[k] += (L <= SHORT); RH[k] += H; RTv[k] += TV
    if (TV >= 1) { r = H / TV; Rv1[k]++; Rr1[k] += r; Rq1[k] += r * r }
    if (TV >= 5) { Rv5[k]++; Rr5[k] += r; Rq5[k] += r * r; RH5[k] += H; RT5[k] += TV
                   w = (ver ? 1.5 : 0.5) * (vine ? 0.5 : 1); Rw5[k] += w; Rwr5[k] += w * r }

    # L: category x star x length bin
    k = cat "," st "," lbin(L)
    Ln[k]++; LH[k] += H; LTv[k] += TV
    if (TV >= 1) { Lv1[k]++; Lr1[k] += r; Lq1[k] += r * r }
    if (TV >= 5) { Lv5[k]++; Lr5[k] += r; Lq5[k] += r * r }

    # M: category x review month (raw star)
    k = cat "," mo
    Mn[k]++; Ms[k] += st; Mq[k] += st * st; M5[k] += (st == 5); Mlow[k] += (st <= 2)

    print $pp, $p, $d, st, H, TV, vine, ver, L, cat
  }
  END {
    if (bad) exit 1
    for (k in kept) printf "N,%s,%d\n", k, kept[k] > OUT
    for (k in drop) printf "F,%s,%d\n", k, drop[k] > OUT
    for (k in Rn) printf "R,%s,%d,%.17g,%.17g,%d,%d,%d,%d,%.17g,%.17g,%d,%.17g,%.17g,%d,%d,%.17g,%.17g\n", k, Rn[k], RL[k], RG[k], Rs[k], RH[k], RTv[k],
                    Rv1[k], Rr1[k], Rq1[k], Rv5[k], Rr5[k], Rq5[k], RH5[k], RT5[k], Rw5[k], Rwr5[k] > OUT
    for (k in Ln) printf "L,%s,%d,%d,%d,%d,%.17g,%.17g,%d,%.17g,%.17g\n", k, Ln[k], LH[k], LTv[k], Lv1[k], Lr1[k], Lq1[k], Lv5[k], Lr5[k], Lq5[k] > OUT
    for (k in Mn) printf "M,%s,%d,%d,%d,%d,%d\n", k, Mn[k], Ms[k], Mq[k], M5[k], Mlow[k] > OUT
  }
' *.tsv > cols.tmp || exit 1

# ---------------------------------------------------------------- pass 2
# sort by product_parent, then date (ties keep file order) and walk one
# product_parent at a time
LC_ALL=C sort -t $'\t' -k1,1 -k3,3 -s -S 1G -T . cols.tmp |
awk -F '\t' -v STABN=$STABN -v STABK="$STABK" -v SNAPK="$SNAPK" -v NEXT=$NEXT -v MINL=$MINL -v MINH=$MINH \
    -v MINMATCH=$MINMATCH -v MINVER=$MINVER -v OLDCUT=$OLDCUT '
  function jd(x,   y, m, dd, a) {                     # day number of YYYY-MM-DD
    y = substr(x, 1, 4) + 0; m = substr(x, 6, 2) + 0; dd = substr(x, 9, 2) + 0
    a = int((14 - m) / 12); y = y + 4800 - a; m = m + 12 * a - 3
    return dd + int((153 * m + 2) / 5) + 365 * y + int(y / 4) - int(y / 100) + int(y / 400) - 32045 }
  function rbin(i) { return i == 1 ? "001" : i == 2 ? "002" : i == 3 ? "003" : i <= 5 ? "004-005" : i <= 10 ? "006-010" : i <= 20 ? "011-020" : i <= 50 ? "021-050" : i <= 100 ? "051-100" : i <= 500 ? "101-500" : "501+" }
  function mbin(dd,   mm) { mm = int(dd / 30.4375); return mm < 24 ? sprintf("%02d", mm) : mm < 36 ? "24-35" : mm < 60 ? "36-59" : "60+" }
  function abin(x) { return x < 3 ? "a<3.0" : x < 3.5 ? "b3.0-3.4" : x < 4 ? "c3.5-3.9" : x < 4.2 ? "d4.0-4.1" : x < 4.4 ? "e4.2-4.3" : x < 4.6 ? "f4.4-4.5" : x < 4.8 ? "g4.6-4.7" : "h4.8-5.0" }
  function tbin(x) { return x < 3 ? "<3" : x < 3.5 ? "3-3.5" : x < 4 ? "3.5-4" : x < 4.5 ? "4-4.5" : "4.5+" }
  function better(i, j) {                             # same ranking rule as topRev.sh
    if (Hh[i] != Hh[j]) return Hh[i] > Hh[j]
    if (Tt[i] != Tt[j]) return Tt[i] > Tt[j]
    return Jd[i] < Jd[j] }
  function r6(x) { return int(x * 1e6 + (x < 0 ? -0.5 : 0.5)) / 1e6 }   # kill float noise before rounding
  # ---- matched within-product comparison: group A vs group B on one product
  function addMatch(cmp,   key, d, a1, b1, a5, b5) {
    key = cat "," cmp
    d = gH["A"] / gN["A"] - gH["B"] / gN["B"]; Q[key, 1]++; Q[key, 2] += d; Q[key, 3] += d * d; Q[key, 4] += (d > 0); Q[key, 5] += (d < 0)
    d = gV["A"] / gN["A"] - gV["B"] / gN["B"]; Q[key, 6] += d; Q[key, 7] += d * d
    d = gL["A"] / gN["A"] - gL["B"] / gN["B"]; Q[key, 8] += d; Q[key, 9] += d * d
    d = gS["A"] / gN["A"] - gS["B"] / gN["B"]; Q[key, 10] += d; Q[key, 11] += d * d
    if (gV["A"] > 0 && gV["B"] > 0) { d = gR1["A"] / gV["A"] - gR1["B"] / gV["B"]; Q[key, 12]++; Q[key, 13] += d; Q[key, 14] += d * d }
    if (gF["A"] > 0 && gF["B"] > 0) { d = gR5["A"] / gF["A"] - gR5["B"] / gF["B"]; Q[key, 15]++; Q[key, 16] += d; Q[key, 17] += d * d }
    d = gG["A"] / gN["A"] - gG["B"] / gN["B"]; Q[key, 18] += d; Q[key, 19] += d * d
    Qk[key] = 1 }
  function clearG(   z) { split("A B", z, " "); for (zz = 1; zz <= 2; zz++) { gN[z[zz]] = gH[z[zz]] = gV[z[zz]] = gL[z[zz]] = gS[z[zz]] = gR1[z[zz]] = gF[z[zz]] = gR5[z[zz]] = gG[z[zz]] = 0 } }
  function addG(grp, i) { gN[grp]++; gH[grp] += Hh[i]; gL[grp] += Ln[i]; gG[grp] += log(Ln[i]) / log(10); gS[grp] += S[i]
                          if (Tt[i] >= 1) { gV[grp]++; gR1[grp] += Hh[i] / Tt[i] }
                          if (Tt[i] >= 5) { gF[grp]++; gR5[grp] += Hh[i] / Tt[i] } }
  # ---- MA-style regression rows for one product_id (review indexes in "list"), >= 5 votes, >= 2 such reviews
  function regBlock(list,   i, ii, nl, lst, m, j, q, c, nn, wsum, mean, sumx, sp, w, y) {
    m = 0; nl = split(list, lst, " ")
    for (ii = 1; ii <= nl; ii++) { i = lst[ii] + 0; if (Tt[i] < 5) continue
      m++; y = Hh[i] / Tt[i]; ll = log(Ln[i]) / log(10)
      X[m, 0] = y
      X[m, 1] = (S[i] == 1); X[m, 2] = (S[i] == 2); X[m, 3] = (S[i] == 3); X[m, 4] = (S[i] == 4)
      X[m, 5] = ll; X[m, 6] = log(Tt[i]); X[m, 7] = Vr[i]; X[m, 8] = Vn[i]
      X[m, 9] = (Jd[i] - J2010) / 365.25; X[m, 10] = (Jd[i] >= JBREAK)
      X[m, 11] = X[m, 1] * ll; X[m, 12] = X[m, 2] * ll; X[m, 13] = X[m, 3] * ll; X[m, 14] = X[m, 4] * ll
      X[m, 15] = 1
      Wc[m] = (Vr[i] ? 1.5 : 0.5) * (Vn[i] ? 0.5 : 1) }
    if (m < 2) return                                # MA drops products with one such review
    for (q = 1; q <= 2; q++) {                       # q=1 credibility weights, q=2 equal weights
      wsum = 0; for (c = 0; c <= 15; c++) sumx[c] = 0
      for (i = 1; i <= m; i++) { w = (q == 1) ? Wc[i] : 1; wsum += w; for (c = 0; c <= 15; c++) sumx[c] += w * X[i, c] }
      for (c = 0; c <= 15; c++) mean[c] = sumx[c] / wsum
      sp = (q == 1) ? "cred" : "equal"
      for (i = 1; i <= m; i++) {
        w = (q == 1) ? Wc[i] : 1
        for (c = 0; c <= 15; c++) {
          for (j = c; j <= 15; j++) {
            XP[cat, sp, "pooled", c, j] += w * X[i, c] * X[i, j]
            XP[cat, sp, "FE", c, j] += w * (X[i, c] - mean[c]) * (X[i, j] - mean[j]) } } }
      XN[cat, sp] += m; XG[cat, sp]++ } }
  function flush(   i, j, k, kk, tot, m, run, d, cum, cl, t1, b, nk, ok, md, tb, rk, ex, sm, smm, tm, sxx, sxy, syy, x, dd, mh, mm, grp, nVer, nUnv, nVine, a) {
    if (n == 0) return
    cum[0] = 0; cl[0] = 0
    for (i = 1; i <= n; i++) { cum[i] = cum[i - 1] + S[i]; cl[i] = cl[i - 1] + (S[i] <= 2) }
    tot = cum[n]; m = tot / n

    # (a) stability: how far is the average after k reviews from the final average?
    if (n >= STABN) for (kk = 1; kk <= nSK; kk++) { k = SK[kk]; if (k >= n) continue
      run = cum[k] / k; d = run - m; key = cat "," k
      A[key, 1]++; A[key, 2] += (d < 0 ? -d : d); A[key, 3] += d; A[key, 4] += d * d
      A[key, 5] += (r6(d < 0 ? -d : d) <= 0.25); A[key, 6] += (r6(d < 0 ? -d : d) <= 0.5)
      A[key, 7] += (int(r6(run) * 10 + 0.5) == int(r6(m) * 10 + 0.5)); A[key, 8] += (int(r6(run) * 2 + 0.5) == int(r6(m) * 2 + 0.5)); Ak[key] = 1 }

    # (b) snapshot: the page shows k reviews averaging x. What do the NEXT reviews give?
    for (kk = 1; kk <= nNK; kk++) { k = NK[kk]; if (n < k + NEXT) continue
      run = cum[k] / k; x = (cum[k + NEXT] - cum[k]) / NEXT; dd = (tot - cum[k]) / (n - k)
      key = cat "," k "," abin(r6(run))
      B[key, 1]++; B[key, 2] += x; B[key, 3] += x * x; B[key, 4] += (cl[k + NEXT] - cl[k]) / NEXT
      B[key, 5] += dd; B[key, 6] += dd * dd; B[key, 7] += run; Bk[key] = 1 }

    if (n >= MINL) {
      # (c) launch month/year (month of the FIRST review) and long-run average
      key = cat "," substr(D[1], 1, 4) "," substr(D[1], 6, 2)
      x = (tot - cum[10]) / (n - 10)
      C[key, 1]++; C[key, 2] += m; C[key, 3] += m * m; C[key, 4] += x; C[key, 5] += x * x; C[key, 6] += n; Ck[key] = 1
      # (h) product averages for category percentiles (0.01 grid)
      Pc[cat "," int(r6(m) * 100 + 1e-6)]++

      # (f) top review
      t1 = 1; for (i = 2; i <= n; i++) if (better(i, t1)) t1 = i
      if (Hh[t1] >= MINH) {
        d = S[t1] - (tot - S[t1]) / (n - 1)
        for (b = 1; b <= 2; b++) { key = cat "," (b == 1 ? "ALL" : tbin(r6(m)))
          T[key, 1]++; T[key, 2] += d; T[key, 3] += d * d; T[key, 3 + S[t1]]++
          for (i = 1; i <= n; i++) T[key, 8 + S[i]]++; Tk[key] = 1 } }
      else t1 = 0

      # (e) review rank: decay (star minus own average) and votes by rank
      mh = 0; for (i = 1; i <= n; i++) mh += Hh[i]; mh /= n
      ok = (Jd[n] < JOLD)                            # all reviews had 2+ years to collect votes
      sxx = sxy = syy = 0; tm = (Jd[n] + 0) ; sm = 0
      for (i = 1; i <= n; i++) sm += (Jd[i] - Jd[1]) / 365.25
      sm /= n
      for (i = 1; i <= n; i++) {
        d = S[i] - m
        for (b = 1; b <= 2; b++) { if (b == 2 && !ok) continue
          key = cat "," (b == 1 ? "all" : "old") "," rbin(i)
          E[key, 1]++; E[key, 2] += d; E[key, 3] += d * d; E[key, 4] += Hh[i]; E[key, 5] += (Tt[i] >= 1)
          if (Tt[i] >= 1) { E[key, 6] += Hh[i] / Tt[i] }
          if (Tt[i] >= 5) { E[key, 7]++; E[key, 8] += Hh[i] / Tt[i] }
          E[key, 9] += (i == t1); if (mh > 0) { E[key, 10]++; E[key, 11] += Hh[i] / mh }
          Ek[key] = 1 }
        key = cat "," mbin(Jd[i] - Jd[1]); G[key, 1]++; G[key, 2] += d; G[key, 3] += d * d; Gk[key] = 1
        key = cat "," substr(D[i], 6, 2);  W[key, 1]++; W[key, 2] += d; W[key, 3] += d * d; Wk[key] = 1     # (d) review month, within product
        x = (Jd[i] - Jd[1]) / 365.25 - sm; sxx += x * x; sxy += x * d; syy += d * d }
      Z[cat, 1]++; Z[cat, 2] += n; Z[cat, 3] += sxx; Z[cat, 4] += sxy; Z[cat, 5] += syy
      if (sxx > 0) { Z[cat, 6] += (sxy < 0); Z[cat, 7] += (sxy > 0) }
      Zk[cat] = 1
    }

    # (g) matched comparisons inside one product
    nVer = nUnv = nVine = 0
    for (i = 1; i <= n; i++) { if (Vn[i]) nVine++; else if (Vr[i]) nVer++; else nUnv++ }
    if (nVer >= MINMATCH && nUnv >= MINMATCH) {      # verified (A) vs unverified (B), Vine excluded
      clearG(); for (i = 1; i <= n; i++) if (!Vn[i]) addG(Vr[i] ? "A" : "B", i); addMatch("verified_minus_unverified") }
    if (nVine >= 1 && nVer >= MINVER) {               # Vine (A) vs verified non-Vine (B)
      clearG(); for (i = 1; i <= n; i++) { if (Vn[i]) addG("A", i); else if (Vr[i]) addG("B", i) }; addMatch("vine_minus_verified") }

    # (i) MA regressions, one product_id at a time
    # (reviews of one product_id are not next to each other here, so collect them)
    for (i = 1; i <= n; i++) if (Tt[i] >= 5) PL[P[i]] = PL[P[i]] " " i
    for (pk in PL) regBlock(PL[pk])
    delete PL
    n = 0 }

  BEGIN { nSK = split(STABK, SK, " "); nNK = split(SNAPK, NK, " ")
          J2010 = jd("2010-01-01"); JBREAK = jd("2014-07-01"); JOLD = jd(OLDCUT) }
  $1 != prev { flush(); prev = $1; cat = $10 }
  { n++; P[n] = $2; D[n] = $3; Jd[n] = jd($3); S[n] = $4; Hh[n] = $5; Tt[n] = $6; Vn[n] = $7; Vr[n] = $8; Ln[n] = $9 }
  END { flush()
    for (k in Ak) { printf "A,%s", k; for (i = 1; i <= 8; i++) printf ",%.17g", A[k, i]; print "" }
    for (k in Bk) { printf "B,%s", k; for (i = 1; i <= 7; i++) printf ",%.17g", B[k, i]; print "" }
    for (k in Ck) { printf "C,%s", k; for (i = 1; i <= 6; i++) printf ",%.17g", C[k, i]; print "" }
    for (k in Pc) printf "P,%s,%d\n", k, Pc[k]
    for (k in Tk) { printf "T,%s", k; for (i = 1; i <= 13; i++) printf ",%.17g", T[k, i]; print "" }
    for (k in Ek) { printf "E,%s", k; for (i = 1; i <= 11; i++) printf ",%.17g", E[k, i]; print "" }
    for (k in Gk) { printf "G,%s", k; for (i = 1; i <= 3; i++) printf ",%.17g", G[k, i]; print "" }
    for (k in Wk) { printf "W,%s", k; for (i = 1; i <= 3; i++) printf ",%.17g", W[k, i]; print "" }
    for (k in Zk) { printf "Z,%s", k; for (i = 1; i <= 7; i++) printf ",%.17g", Z[k, i]; print "" }
    for (k in Qk) { printf "Q,%s", k; for (i = 1; i <= 19; i++) printf ",%.17g", Q[k, i]; print "" }
    for (k in XN) { split(k, kp, SUBSEP); printf "XN,%s,%s,%d,%d\n", kp[1], kp[2], XN[k], XG[k] }
    for (k in XP) { split(k, kp, SUBSEP); printf "X,%s,%s,%s,%s,%s,%.17g\n", kp[1], kp[2], kp[3], kp[4], kp[5], XP[k] }
  }
' > "$g.p2" || exit 1

cat "$g.p1" "$g.p2" > "$g.final"
rm -f cols.tmp "$g.p1" "$g.p2"
echo "done: $(wc -l < "$g.final") summary lines" 1>&2
