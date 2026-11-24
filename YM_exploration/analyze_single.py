import sys
import os
import csv
from collections import Counter, defaultdict

filepath = sys.argv[1]
filename = os.path.basename(filepath)

cat_total = 0
cat_rating_sum = 0
cat_len_sum = 0
cat_verified_cnt = 0
cat_helpful_sum = 0
cat_unique_products = set()

prod_counts = Counter()
prod_meta = {}
prod_rating_sum = defaultdict(int)
prod_len_sum = defaultdict(int)
prod_verified_cnt = defaultdict(int)
prod_helpful_sum = defaultdict(int)
prod_min_date = {}
prod_max_date = {}

parent_counts = Counter()
parent_title = {}

csv.field_size_limit(sys.maxsize)

with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
    reader = csv.DictReader(f, delimiter='\t')
    for row in reader:
        pid = row.get('product_id')
        if not pid:
            continue
            
        pparent = row.get('product_parent', '')
        title = row.get('product_title', 'Unknown')
        category = row.get('product_category', 'Unknown')
        r_date = row.get('review_date', '')
        is_verified = 1 if row.get('verified_purchase') == 'Y' else 0
        
        try:
            rating = int(float(row.get('star_rating', 0)))
        except ValueError:
            rating = 0
            
        try:
            r_len = int(float(row.get('review_length', 0)))
        except ValueError:
            r_len = 0
            
        try:
            helpful = int(float(row.get('helpful_votes', 0)))
        except ValueError:
            helpful = 0

        cat_total += 1
        cat_rating_sum += rating
        cat_len_sum += r_len
        cat_verified_cnt += is_verified
        cat_helpful_sum += helpful
        cat_unique_products.add(pid)

        prod_counts[pid] += 1
        prod_rating_sum[pid] += rating
        prod_len_sum[pid] += r_len
        prod_verified_cnt[pid] += is_verified
        prod_helpful_sum[pid] += helpful
        
        if pid not in prod_meta:
            prod_meta[pid] = (title, category, pparent)
            if r_date:
                prod_min_date[pid] = r_date
                prod_max_date[pid] = r_date
        else:
            if r_date:
                if r_date < prod_min_date.get(pid, '9999'):
                    prod_min_date[pid] = r_date
                if r_date > prod_max_date.get(pid, '0000'):
                    prod_max_date[pid] = r_date

        if pparent:
            parent_counts[pparent] += 1
            if pparent not in parent_title:
                parent_title[pparent] = f"[{category}] {title}"

out_name = f"summary_{filename}"
with open(out_name, 'w', encoding='utf-8', newline='') as out:
    writer = csv.writer(out, delimiter='\t')
    if cat_total > 0:
        writer.writerow([
            'CAT_STAT',
            filename,
            cat_total,
            len(cat_unique_products),
            round(cat_total / len(cat_unique_products), 2),
            round(cat_rating_sum / cat_total, 2),
            round(cat_len_sum / cat_total, 1),
            round(cat_verified_cnt / cat_total * 100, 1),
            round(cat_helpful_sum / cat_total, 2)
        ])
        
    for pid, cnt in prod_counts.most_common(30):
        title, category, pparent = prod_meta[pid]
        writer.writerow([
            'TOP_PROD',
            category,
            pid,
            pparent,
            cnt,
            round(prod_rating_sum[pid] / cnt, 2),
            round(prod_len_sum[pid] / cnt, 1),
            round(prod_verified_cnt[pid] / cnt * 100, 1),
            f"{prod_min_date.get(pid, '')} ~ {prod_max_date.get(pid, '')}",
            title
        ])

    for pparent, cnt in parent_counts.most_common(10):
        writer.writerow([
            'TOP_PARENT',
            pparent,
            cnt,
            parent_title[pparent]
        ])
