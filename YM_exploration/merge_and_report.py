import glob
import csv

cat_stats = []
top_prods = []
top_parents = []

for file in glob.glob("summary_amazon_reviews_*.tsv"):
    with open(file, 'r', encoding='utf-8') as f:
        reader = csv.reader(f, delimiter='\t')
        for row in reader:
            if row[0] == 'CAT_STAT':
                cat_stats.append(row)
            elif row[0] == 'TOP_PROD':
                top_prods.append(row)
            elif row[0] == 'TOP_PARENT':
                top_parents.append(row)

cat_stats.sort(key=lambda x: int(x[2]), reverse=True)
top_prods.sort(key=lambda x: int(x[4]), reverse=True)
top_parents.sort(key=lambda x: int(x[2]), reverse=True)

print("=========================================================================================================")
print("1. TOP 15 CATEGORIES WITH MOST REVIEWS & COMMONALITIES")
print("=========================================================================================================")
print(f"{'Category':<48} | {'Total_Rev':>10} | {'Rev/Prod':>8} | {'Star':>4} | {'Len':>6} | {'Verif%':>7}")
print("-" * 105)
for r in cat_stats[:15]:
    short_name = r[1].replace("amazon_reviews_us_", "").replace("_v1_00.tsv", "").replace("_v1_01.tsv", "").replace("_v1_02.tsv", "")
    print(f"{short_name:<48} | {int(r[2]):>10,} | {r[4]:>8} | {r[5]:>4} | {r[6]:>6} | {r[7]:>6}%")

print("\n=========================================================================================================")
print("2. TOP 25 SPECIFIC PRODUCTS (PRODUCT_ID) WITH MOST REVIEWS")
print("=========================================================================================================")
print(f"{'Reviews':>8} | {'Star':>4} | {'Len':>6} | {'Verif%':>6} | {'Date_Span':<23} | {'Category':<18} | {'Product_Title'}")
print("-" * 125)
for r in top_prods[:25]:
    print(f"{int(r[4]):>8,} | {r[5]:>4} | {r[6]:>6} | {r[7]:>5}% | {r[8]:<23} | {r[1]:<18} | {r[9][:45]}")

print("\n=========================================================================================================")
print("3. TOP 15 PARENT PRODUCTS (PRODUCT_PARENT - MERGED VARIANTS)")
print("=========================================================================================================")
for r in top_parents[:15]:
    print(f"{int(r[2]):>9,} | ParentID: {r[1]:<12} | {r[3][:70]}")
