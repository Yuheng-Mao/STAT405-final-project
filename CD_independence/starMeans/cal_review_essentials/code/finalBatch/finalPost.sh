#!/bin/bash
# POST script: add every <group>.final together and write the CSVs listed in
# README.txt. Every table has an ALL row/block (all categories pooled).
# CIs are 95% normal intervals: over reviews for review-level means, over
# products for product-level means.

cat *.final > final.all || exit 1

# sort a CSV's body, keep its header:  sortbody file.csv <sort options>
sortbody() { local f=$1; shift; { head -n 1 "$f"; tail -n +2 "$f" | LC_ALL=C sort "$@"; } > "$f.tmp" && mv "$f.tmp" "$f"; }

# shared awk helpers
H='
  function ci(s, ss, n,   m, v, se) {                 # "mean,lo,hi"
    if (n < 1) return "NA,NA,NA"
    m = s / n; if (n < 2) return sprintf("%.4f,NA,NA", m)
    v = (ss - n * m * m) / (n - 1); se = (v > 0) ? sqrt(v / n) : 0
    return sprintf("%.4f,%.4f,%.4f", m, m - 1.96 * se, m + 1.96 * se) }
  function f(x, d) { return (d > 0) ? sprintf("%.4f", x / d) : "NA" }
  function per(yr, half) { return (yr < 2014 || (yr == 2014 && half == 1)) ? "pre2014" : "post2014" }
'

# ------------------------------------------------------------ inputs.csv
{ echo "kind,file,category_or_reason,n_rows"
  awk -F ',' '$1 == "N" { print "kept," $2 "," $3 "," $4 } $1 == "F" { print "dropped," $2 "," $3 "," $4 }' final.all | LC_ALL=C sort; } > inputs.csv

# ------------------------------------------------------------ R: review-level tables
# R,cat,star,year,half,vine,verified, then $8.. = n,sumLen,sumLogLen,nShort,sumHelpful,sumTotal,
#   nV1,sumR1,sumR1^2,nV5,sumR5,sumR5^2,helpful5,total5,sumW5,sumWR5
awk -F ',' "$H"'
  function add(arr, key,   i) { for (i = 8; i <= 23; i++) arr[key, i] += $i; keys[key] = 1 }
  function row(A, k, tot) {   # common columns
    return sprintf("%d,%s,%s,%.1f,%s,%s,%s,%d,%s,%s,%d,%s,%s", A[k, 8], f(A[k, 8], tot), f(A[k, 9], A[k, 8]), exp(A[k, 10] / A[k, 8]),
      f(A[k, 11], A[k, 8]), f(A[k, 12], A[k, 8]), f(A[k, 14], A[k, 8]),
      A[k, 14], ci(A[k, 15], A[k, 16], A[k, 14]), f(A[k, 12], A[k, 13]),
      A[k, 17], ci(A[k, 18], A[k, 19], A[k, 17]), f(A[k, 20], A[k, 21])) }
  $1 == "R" {
    st = $3; yr = $4; pr = per(yr, $5)
    grp = ($6 == 1) ? "vine" : ($7 == 1) ? "verified_nonvine" : "unverified_nonvine"
    sg = (st <= 2) ? "1-2" : (st >= 4) ? "4-5" : ""
    for (q = 1; q <= 2; q++) { c = (q == 1) ? $2 : "ALL"; cats[c] = 1
      for (pp = 1; pp <= 2; pp++) { p = (pp == 1) ? "all" : pr
        add(S, c SUBSEP st SUBSEP p); add(S, c SUBSEP "all" SUBSEP p); if (sg != "") add(S, c SUBSEP sg SUBSEP p)
        add(V, c SUBSEP grp SUBSEP p); add(V, c SUBSEP "all" SUBSEP p)
        N5[c, p, st] += $8 }
      add(Y, c SUBSEP yr) } }
  END {
    print "category,period,n_reviews,mean_star,sd_star,pct_1,pct_2,pct_3,pct_4,pct_5,pct_low_1_2" > "catStars.csv"
    for (c in cats) for (pp = 1; pp <= 3; pp++) { p = (pp == 1) ? "all" : (pp == 2) ? "pre2014" : "post2014"
      n = s1 = s2 = 0; for (st = 1; st <= 5; st++) { n += N5[c, p, st]; s1 += st * N5[c, p, st]; s2 += st * st * N5[c, p, st] }
      if (n == 0) continue
      m = s1 / n; sd = (n > 1) ? sqrt((s2 - n * m * m) / (n - 1)) : 0
      printf "%s,%s,%d,%.4f,%.4f", c, p, n, m, sd > "catStars.csv"
      for (st = 1; st <= 5; st++) printf ",%.4f", N5[c, p, st] / n > "catStars.csv"
      printf ",%.4f\n", (N5[c, p, 1] + N5[c, p, 2]) / n > "catStars.csv" }

    hdr = "n_reviews,share_of_reviews,mean_len,geo_len,pct_short20,helpful_per_review,pct_voted,n_v1,mean_ratio_v1,ci_lo_v1,ci_hi_v1,pooled_ratio_v1,n_v5,mean_ratio_v5,ci_lo_v5,ci_hi_v5,pooled_ratio_v5"
    print "category,star,period," hdr ",cred_wmean_ratio_v5" > "starHelp.csv"
    print "category,group,period," hdr > "groupHelp.csv"
    print "category,year,n_reviews,pct_voted,helpful_per_review,votes_per_review,mean_ratio_v1,pct_v5,mean_ratio_v5,pct_short20,mean_len,mean_star" > "helpYear.csv"
    for (k in keys) { split(k, z, SUBSEP)
      if ((k, 8) in S) print z[1] "," z[2] "," z[3] "," row(S, k, S[z[1] SUBSEP "all" SUBSEP z[3], 8]) "," f(S[k, 23], S[k, 22]) > "starHelp.csv"
      if ((k, 8) in V) print z[1] "," z[2] "," z[3] "," row(V, k, V[z[1] SUBSEP "all" SUBSEP z[3], 8]) > "groupHelp.csv"
      if ((k, 8) in Y) printf "%s,%s,%d,%s,%s,%s,%s,%s,%s,%s,%s,NA\n", z[1], z[2], Y[k, 8], f(Y[k, 14], Y[k, 8]), f(Y[k, 12], Y[k, 8]),
                         f(Y[k, 13], Y[k, 8]), f(Y[k, 15], Y[k, 14]), f(Y[k, 17], Y[k, 8]), f(Y[k, 18], Y[k, 17]), f(Y[k, 11], Y[k, 8]), f(Y[k, 9], Y[k, 8]) > "helpYear.csv" }
  }
' final.all
# mean star per year needs star in the key: fill helpYear mean_star from R
awk -F ',' '
  NR == FNR { if ($1 == "R") for (q = 1; q <= 2; q++) { c = (q == 1) ? $2 : "ALL"; n[c "," $4] += $8; s[c "," $4] += $3 * $8 }; next }
  FNR == 1 { print; next }
  { k = $1 "," $2; $NF = (n[k] > 0) ? sprintf("%.4f", s[k] / n[k]) : "NA"; print }
' OFS=',' final.all helpYear.csv > helpYear.tmp && mv helpYear.tmp helpYear.csv
sortbody catStars.csv -t, -k1,1 -k2,2
sortbody starHelp.csv -t, -k1,1 -k3,3 -k2,2
sortbody groupHelp.csv -t, -k1,1 -k3,3 -k2,2
sortbody helpYear.csv -t, -k1,1 -k2,2

# ------------------------------------------------------------ L: length sweet spot
# L,cat,star,lenBin, n,helpful,total,nV1,sumR1,sumR1^2,nV5,sumR5,sumR5^2
awk -F ',' "$H"'
  $1 == "L" { for (q = 1; q <= 2; q++) { c = (q == 1) ? $2 : "ALL"
                for (a = 1; a <= 2; a++) { k = c "," (a == 1 ? $3 : "all") "," $4; K[k] = 1
                  for (i = 5; i <= 13; i++) A[k, i] += $i } } }
  END { print "category,star,len_bin,n_reviews,helpful_per_review,pct_voted,n_v1,mean_ratio_v1,ci_lo_v1,ci_hi_v1,n_v5,mean_ratio_v5,ci_lo_v5,ci_hi_v5"
        for (k in K) printf "%s,%d,%s,%s,%d,%s,%d,%s\n", k, A[k, 5], f(A[k, 6], A[k, 5]), f(A[k, 8], A[k, 5]),
          A[k, 8], ci(A[k, 9], A[k, 10], A[k, 8]), A[k, 11], ci(A[k, 12], A[k, 13], A[k, 11]) }
' final.all > lenHelp.csv
sortbody lenHelp.csv -t, -k1,1 -k2,2 -k3,3

# ------------------------------------------------------------ M + W: review month (gift season)
awk -F ',' "$H"'
  $1 == "M" { for (q = 1; q <= 2; q++) { c = (q == 1) ? $2 : "ALL"; k = c "," $3; K[k] = 1; T[c] += $4
                for (i = 4; i <= 8; i++) M[k, i] += $i } }
  $1 == "W" { for (q = 1; q <= 2; q++) { c = (q == 1) ? $2 : "ALL"; k = c "," $3
                for (i = 4; i <= 6; i++) W[k, i] += $i } }
  END { print "category,review_month,n_reviews,share_of_reviews,mean_star,ci_lo,ci_hi,pct_5,pct_low_1_2,n_within,within_product_dev,wd_lo,wd_hi"
        for (k in K) { split(k, z, ",")
          printf "%s,%d,%s,%s,%s,%s,%d,%s\n", k, M[k, 4], f(M[k, 4], T[z[1]]), ci(M[k, 5], M[k, 6], M[k, 4]), f(M[k, 7], M[k, 4]), f(M[k, 8], M[k, 4]),
            W[k, 4], ci(W[k, 5], W[k, 6], W[k, 4]) } }
' final.all > reviewMonth.csv
sortbody reviewMonth.csv -t, -k1,1 -k2,2

# ------------------------------------------------------------ A: stability
awk -F ',' "$H"'
  $1 == "A" { for (q = 1; q <= 2; q++) { c = (q == 1) ? $2 : "ALL"; k = c "," $3; K[k] = 1; for (i = 4; i <= 11; i++) A[k, i] += $i } }
  END { print "category,k_reviews,n_products,mean_abs_diff,mean_diff,sd_diff,pct_within_0.25,pct_within_0.5,pct_same_tenth,pct_same_half_star"
        for (k in K) { n = A[k, 4]; m = A[k, 6] / n; v = (n > 1) ? (A[k, 7] - n * m * m) / (n - 1) : 0
          printf "%s,%d,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f\n", k, n, A[k, 5] / n, m, (v > 0 ? sqrt(v) : 0), A[k, 8] / n, A[k, 9] / n, A[k, 10] / n, A[k, 11] / n } }
' final.all > stability.csv
sortbody stability.csv -t, -k1,1 -k2,2n

# ------------------------------------------------------------ B: snapshot -> next reviews
awk -F ',' "$H"'
  $1 == "B" { for (q = 1; q <= 2; q++) { c = (q == 1) ? $2 : "ALL"; k = c "," $3 "," substr($4, 2); K[k] = 1; for (i = 5; i <= 11; i++) B[k, i] += $i } }
  END { print "category,k_reviews,snapshot_avg_bin,n_products,mean_snapshot_avg,next20_mean,next20_lo,next20_hi,next20_pct_low_1_2,rest_mean,rest_lo,rest_hi"
        for (k in K) printf "%s,%d,%.4f,%s,%s,%s\n", k, B[k, 5], B[k, 11] / B[k, 5], ci(B[k, 6], B[k, 7], B[k, 5]), f(B[k, 8], B[k, 5]), ci(B[k, 9], B[k, 10], B[k, 5]) }
' final.all > snapshot.csv
sortbody snapshot.csv -t, -k1,1 -k2,2n -k3,3

# ------------------------------------------------------------ C: launch month / season
# C,cat,year,month, nProducts,sumAvg,sumAvg^2,sumLater,sumLater^2,sumReviews
# year-adjusted = product average minus the average of products launched the
# same YEAR in the same CATEGORY (removes trends over years and category mix).
awk -F ',' "$H"'
  function seas(m) { return (m == 12 || m <= 2) ? "Dec-Feb" : (m <= 5) ? "Mar-May" : (m <= 8) ? "Jun-Aug" : "Sep-Nov" }
  $1 == "C" { cy = $2 "," $3; n[cy] += $5; s[cy] += $6; row[NR] = $0 }
  END {
    print "category,unit,launch_period,n_products,mean_avg,ci_lo,ci_hi,adj_diff,adj_lo,adj_hi,mean_later_avg,later_lo,later_hi,mean_reviews"
    for (r in row) { split(row[r], z, ","); mu = s[z[2] "," z[3]] / n[z[2] "," z[3]]; m = z[4] + 0
      for (q = 1; q <= 2; q++) { c = (q == 1) ? z[2] : "ALL"
        for (u = 1; u <= 2; u++) { k = c "," (u == 1 ? "month," sprintf("%02d", m) : "season," seas(m)); K[k] = 1
          N[k] += z[5]; A[k] += z[6]; AA[k] += z[7]; L[k] += z[8]; LL[k] += z[9]; R[k] += z[10]
          D[k] += z[6] - z[5] * mu; DD[k] += z[7] - 2 * mu * z[6] + z[5] * mu * mu } } }
    for (k in K) printf "%s,%d,%s,%s,%s,%.1f\n", k, N[k], ci(A[k], AA[k], N[k]), ci(D[k], DD[k], N[k]), ci(L[k], LL[k], N[k]), R[k] / N[k]
  }
' final.all > launch.csv
sortbody launch.csv -t, -k1,1 -k2,2 -k3,3

# ------------------------------------------------------------ P: category benchmarks / percentiles
awk -F ',' '
  $1 == "P" { for (q = 1; q <= 2; q++) { c = (q == 1) ? $2 : "ALL"; C[c] = 1; H[c, $3 + 0] += $4; N[c] += $4 } }
  END {
    print "category,n_products_20plus,p10,p25,p50,p75,p90" > "catBench.csv"
    print "category,rating,pct_products_below" > "catPercentile.csv"
    split("0.10 0.25 0.50 0.75 0.90", Q, " ")
    for (c in C) {
      line = c "," N[c]; cum = 0; j = 1
      for (i = 100; i <= 500 && j <= 5; i++) { cum += H[c, i]; while (j <= 5 && cum >= Q[j] * N[c]) { line = line sprintf(",%.2f", i / 100); j++ } }
      print line > "catBench.csv"
      below = 0
      for (i = 100; i <= 500; i++) { if (i >= 300 && i % 10 == 0) printf "%s,%.1f,%.4f\n", c, i / 100, below / N[c] > "catPercentile.csv"; below += H[c, i] } } }
' final.all
sortbody catBench.csv -t, -k1,1
sortbody catPercentile.csv -t, -k1,1 -k2,2n

# ------------------------------------------------------------ T: top review stars
awk -F ',' "$H"'
  $1 == "T" { for (q = 1; q <= 2; q++) { c = (q == 1) ? $2 : "ALL"
                k = c "," $3; K[k] = 1; for (i = 4; i <= 16; i++) T[k, i] += $i } }
  END { print "category,product_avg_bin,n_products,top_minus_others,ci_lo,ci_hi,top_pct1,top_pct2,top_pct3,top_pct4,top_pct5,all_pct1,all_pct2,all_pct3,all_pct4,all_pct5,top_to_all_ratio_1star,top_to_all_ratio_5star"
        for (k in K) { a = 0; for (s = 1; s <= 5; s++) a += T[k, 11 + s]
          printf "%s,%d,%s", k, T[k, 4], ci(T[k, 5], T[k, 6], T[k, 4])
          for (s = 1; s <= 5; s++) printf ",%.4f", T[k, 6 + s] / T[k, 4]
          for (s = 1; s <= 5; s++) printf ",%.4f", T[k, 11 + s] / a
          printf ",%s,%s\n", (T[k, 12] > 0 ? sprintf("%.3f", (T[k, 7] / T[k, 4]) / (T[k, 12] / a)) : "NA"), (T[k, 16] > 0 ? sprintf("%.3f", (T[k, 11] / T[k, 4]) / (T[k, 16] / a)) : "NA") } }
' final.all > topStars.csv
sortbody topStars.csv -t, -k1,1 -k2,2

# ------------------------------------------------------------ E, G, Z: review rank (timing + decay)
awk -F ',' "$H"'
  $1 == "E" { for (q = 1; q <= 2; q++) { c = (q == 1) ? $2 : "ALL"; k = c "," $3 "," $4; K[k] = 1; for (i = 5; i <= 15; i++) E[k, i] += $i } }
  END { print "category,products,rank_bin,n_reviews,mean_dev_from_own_avg,dev_lo,dev_hi,helpful_per_review,pct_voted,mean_ratio_v1,n_v5,mean_ratio_v5,pct_top_review,votes_vs_product_avg"
        for (k in K) printf "%s,%d,%s,%s,%s,%s,%d,%s,%s,%s\n", k, E[k, 5], ci(E[k, 6], E[k, 7], E[k, 5]), f(E[k, 8], E[k, 5]), f(E[k, 9], E[k, 5]),
          f(E[k, 10], E[k, 9]), E[k, 11], f(E[k, 12], E[k, 11]), f(E[k, 13], E[k, 5]), f(E[k, 15], E[k, 14]) }
' final.all > rankHelp.csv
sortbody rankHelp.csv -t, -k1,1 -k2,2 -k3,3
awk -F ',' "$H"'
  $1 == "G" { for (q = 1; q <= 2; q++) { c = (q == 1) ? $2 : "ALL"; k = c "," $3; K[k] = 1; for (i = 4; i <= 6; i++) G[k, i] += $i } }
  END { print "category,months_since_first_review,n_reviews,mean_dev_from_own_avg,ci_lo,ci_hi"
        for (k in K) printf "%s,%d,%s\n", k, G[k, 4], ci(G[k, 5], G[k, 6], G[k, 4]) }
' final.all > decayTime.csv
sortbody decayTime.csv -t, -k1,1 -k2,2
awk -F ',' '
  $1 == "Z" { for (q = 1; q <= 2; q++) { c = (q == 1) ? $2 : "ALL"; K[c] = 1; for (i = 3; i <= 9; i++) Z[c, i] += $i } }
  END { print "category,n_products,n_reviews,slope_per_year,se,share_products_down,share_products_up"
        for (c in K) { b = (Z[c, 5] > 0) ? Z[c, 6] / Z[c, 5] : 0; df = Z[c, 4] - Z[c, 3] - 1
          s2 = (df > 0) ? (Z[c, 7] - b * Z[c, 6]) / df : 0; se = (Z[c, 5] > 0 && s2 > 0) ? sqrt(s2 / Z[c, 5]) : 0
          printf "%s,%d,%d,%.4f,%.4f,%.4f,%.4f\n", c, Z[c, 3], Z[c, 4], b, se, Z[c, 8] / Z[c, 3], Z[c, 9] / Z[c, 3] } }
' final.all > decaySlope.csv
sortbody decaySlope.csv -t, -k1,1

# ------------------------------------------------------------ Q: matched within-product gaps
awk -F ',' "$H"'
  $1 == "Q" { for (q = 1; q <= 2; q++) { c = (q == 1) ? $2 : "ALL"; k = c "," $3; K[k] = 1; for (i = 4; i <= 22; i++) Q[k, i] += $i } }
  END { print "category,comparison,n_products,helpful_per_review_diff,hd_lo,hd_hi,share_A_more_votes,share_A_fewer_votes,pct_voted_diff,pv_lo,pv_hi,len_diff,len_lo,len_hi,log10_len_diff,ll_lo,ll_hi,star_diff,st_lo,st_hi,n_products_v1,ratio_v1_diff,r1_lo,r1_hi,n_products_v5,ratio_v5_diff,r5_lo,r5_hi"
        for (k in K) { n = Q[k, 4]
          printf "%s,%d,%s,%.4f,%.4f,%s,%s,%s,%s,%d,%s,%d,%s\n", k, n, ci(Q[k, 5], Q[k, 6], n), Q[k, 7] / n, Q[k, 8] / n, ci(Q[k, 9], Q[k, 10], n),
            ci(Q[k, 11], Q[k, 12], n), ci(Q[k, 21], Q[k, 22], n), ci(Q[k, 13], Q[k, 14], n), Q[k, 15], ci(Q[k, 16], Q[k, 17], Q[k, 15]), Q[k, 18], ci(Q[k, 19], Q[k, 20], Q[k, 18]) } }
' final.all > matchedGap.csv
sortbody matchedGap.csv -t, -k1,1 -k2,2

# ------------------------------------------------------------ X: MA-style helpfulness regressions
# Weighted least squares from summed X'WX. Columns: 1-4 star1..star4 (5 stars =
# reference), 5 log10_length, 6 log_votes, 7 verified, 8 vine, 9 t_year (since
# 2010), 10 post2014, 11-14 star1..4 x log10_length, 15 intercept; 0 = y.
# "FE" = product_id fixed effects (weighted within transformation), as MA.
awk -F ',' '
  $1 == "XN" { for (q = 1; q <= 2; q++) { c = (q == 1) ? $2 : "ALL"; NN[c, $3] += $4; NG[c, $3] += $5; C[c] = 1 } }
  $1 == "X"  { for (q = 1; q <= 2; q++) { c = (q == 1) ? $2 : "ALL"; X[c, $3, $4, $5, $6] += $7; X[c, $3, $4, $6, $5] = X[c, $3, $4, $5, $6] } }
  function abs(x) { return x < 0 ? -x : x }
  function fit(c, sp, md, form, cols,   p, cc, i, j, k, A, b, keep, nk, piv, t, f, beta, sse, sst, r2, s2, se, sw, sy, nm) {
    p = split(cols, cc, " ")
    sw = X[c, sp, md, 15, 15]; sy = X[c, sp, md, 0, 15]
    if (md == "pooled" && sw <= 0) return
    nk = 0
    for (i = 1; i <= p; i++) {                    # drop columns with no variation (e.g. vine in a category without Vine)
      v = X[c, sp, md, cc[i], cc[i]]
      if (md == "pooled" && cc[i] != 15) v = v - X[c, sp, md, cc[i], 15] ^ 2 / sw
      if (cc[i] == 15 || v > 1e-9 * (1 + abs(X[c, sp, md, cc[i], cc[i]]))) keep[++nk] = cc[i] }
    for (i = 1; i <= nk; i++) { for (j = 1; j <= nk; j++) { A[i, j] = X[c, sp, md, keep[i], keep[j]] + 0; A[i, nk + j] = (i == j) }; b[i] = X[c, sp, md, keep[i], 0] + 0 }
    for (k = 1; k <= nk; k++) {
      piv = k; for (i = k + 1; i <= nk; i++) if (abs(A[i, k]) > abs(A[piv, k])) piv = i
      if (abs(A[piv, k]) < 1e-12) { print c " " sp " " md " " form ": singular" > "/dev/stderr"; return }
      if (piv != k) for (j = 1; j <= 2 * nk; j++) { t = A[k, j]; A[k, j] = A[piv, j]; A[piv, j] = t }
      f = A[k, k]; for (j = 1; j <= 2 * nk; j++) A[k, j] /= f
      for (i = 1; i <= nk; i++) if (i != k && A[i, k] != 0) { f = A[i, k]; for (j = 1; j <= 2 * nk; j++) A[i, j] -= f * A[k, j] } }
    sse = X[c, sp, md, 0, 0]
    for (i = 1; i <= nk; i++) { beta[i] = 0; for (j = 1; j <= nk; j++) beta[i] += A[i, nk + j] * b[j]; sse -= beta[i] * b[i] }
    sst = (md == "pooled") ? X[c, sp, md, 0, 0] - sy * sy / sw : X[c, sp, md, 0, 0]
    r2 = (sst > 0) ? 1 - sse / sst : 0
    s2 = sse / (NN[c, sp] - nk - (md == "FE" ? NG[c, sp] : 0))
    for (i = 1; i <= nk; i++) { se = sqrt(s2 * A[i, nk + i])
      printf "%s,%s,%s,%s,%s,%.6f,%.6f,%d,%d,%.4f\n", c, md, sp, form, NAME[keep[i]], beta[i], se, NN[c, sp], NG[c, sp], r2 } }
  END {
    split("star1 star2 star3 star4 log10_length log_votes verified vine t_year post2014 star1_x_log10len star2_x_log10len star3_x_log10len star4_x_log10len Intercept", z, " ")
    for (i = 1; i <= 15; i++) NAME[i] = z[i]
    print "category,model,weights,form,term,estimate,se_classic,n_reviews,n_products,r2"
    for (c in C) for (q = 1; q <= 2; q++) { sp = (q == 1) ? "cred" : "equal"
      fit(c, sp, "pooled", "main", "15 1 2 3 4 5 6 7 8 9 10")
      fit(c, sp, "FE",     "main", "1 2 3 4 5 6 7 8 9 10")
      fit(c, sp, "pooled", "interaction", "15 1 2 3 4 5 6 7 8 9 10 11 12 13 14")
      fit(c, sp, "FE",     "interaction", "1 2 3 4 5 6 7 8 9 10 11 12 13 14") }
  }
' final.all > helpModelsMA.csv
sortbody helpModelsMA.csv -t, -k1,1 -k2,2 -k3,3 -k4,4

echo "Wrote: $(ls *.csv | tr '\n' ' ')"
echo; echo "starHelp.csv, ALL, all years:"; grep '^ALL,[1-5a],all,' starHelp.csv | cut -d, -f1-4,9-10,12,15,17,20,21
