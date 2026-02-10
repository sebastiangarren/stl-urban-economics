import pyodbc
from collections import defaultdict
from datetime import datetime

conn_str = r'DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};DBQ=C:\Users\sebas\claudeprojects\prclsale.mdb;'
conn = pyodbc.connect(conn_str)
cursor = conn.cursor()

# Map parcel IDs to zip codes using the first 3 digits of CityBlock
# Actually, we need to join with a parcel-to-zip mapping.
# Let's first see if we can derive zip from the parcel data or if we need an external source.
# For now, let's work with CityBlockPart which is available in HistPrclSale but not PrclSale.
# PrclSale has AsrParcelId which is an 11-digit assessor parcel ID.

# Strategy: pull all sales from PrclSale for same parcel, ordered by date.
# Compute price spread between consecutive sales.
# Filter to "valid" sale types and non-zero prices.

# Valid-ish sale types (arms-length or close to it)
valid_types = {10, 11, 12, 13, 26, 29, 30, 50, 51, 55, 57, 80}

print("Loading sales data...")
cursor.execute("""
    SELECT AsrParcelId, SaleType, SaleDate, SalePrice
    FROM PrclSale
    WHERE SalePrice > 1000
    AND SaleDate IS NOT NULL
    ORDER BY AsrParcelId, SaleDate
""")

# Group by parcel
parcels = defaultdict(list)
total = 0
for row in cursor.fetchall():
    parcel_id, sale_type, sale_date, price = row
    parcels[parcel_id].append((sale_date, float(price), sale_type))
    total += 1

print(f"Loaded {total:,} sales across {len(parcels):,} parcels")

# Compute sale-to-sale spreads
spreads = []
for parcel_id, sales in parcels.items():
    sales.sort(key=lambda x: x[0])  # sort by date
    for i in range(1, len(sales)):
        prev_date, prev_price, prev_type = sales[i-1]
        curr_date, curr_price, curr_type = sales[i]

        if prev_price < 1000 or curr_price < 1000:
            continue

        years = (curr_date - prev_date).days / 365.25
        if years < 0.25:  # skip very rapid resales (< 3 months)
            continue

        dollar_spread = curr_price - prev_price
        pct_spread = (curr_price - prev_price) / prev_price * 100

        spreads.append({
            'parcel': parcel_id,
            'prev_date': prev_date,
            'prev_price': prev_price,
            'curr_date': curr_date,
            'curr_price': curr_price,
            'dollar_spread': dollar_spread,
            'pct_spread': pct_spread,
            'years': years,
            'annual_return': pct_spread / years if years > 0 else 0,
        })

print(f"Found {len(spreads):,} sale-to-sale pairs")

# Now let's look at spreads for recent sales (2020+)
recent = [s for s in spreads if s['curr_date'].year >= 2020]
print(f"Recent (2020+): {len(recent):,} pairs")

# Large positive spreads (likely rehab/investment)
big_gains = [s for s in recent if s['dollar_spread'] > 50000]
print(f"Big gains (>$50k spread, 2020+): {len(big_gains):,}")

# Distribution of spreads for recent sales
print("\n=== DISTRIBUTION OF SALE-TO-SALE SPREADS (2020+ resales) ===")
brackets = [
    (-999999999, -50000, "Lost >$50k"),
    (-50000, -10000, "Lost $10k-$50k"),
    (-10000, 0, "Lost $0-$10k"),
    (0, 10000, "Gained $0-$10k"),
    (10000, 25000, "Gained $10k-$25k"),
    (25000, 50000, "Gained $25k-$50k"),
    (50000, 100000, "Gained $50k-$100k"),
    (100000, 200000, "Gained $100k-$200k"),
    (200000, 500000, "Gained $200k-$500k"),
    (500000, 999999999, "Gained >$500k"),
]

for lo, hi, label in brackets:
    count = len([s for s in recent if lo <= s['dollar_spread'] < hi])
    bar = '#' * (count // 5)
    print(f"  {label:<22} {count:>5}  {bar}")

# Now aggregate by zip-like grouping using first few digits of parcel ID
# AsrParcelId format appears to be 11 digits. Let's see the distribution of prefixes.
print("\n=== TOP PARCEL PREFIX AREAS BY INVESTMENT ACTIVITY (2020+) ===")
print("(Parcels with >$50k sale-to-sale spread)")

from collections import Counter

# Use first 4 digits of parcel ID as area proxy
area_investment = defaultdict(lambda: {'count': 0, 'total_spread': 0, 'spreads': []})
for s in recent:
    if s['dollar_spread'] > 50000:
        prefix = s['parcel'][:4]
        area_investment[prefix]['count'] += 1
        area_investment[prefix]['total_spread'] += s['dollar_spread']
        area_investment[prefix]['spreads'].append(s['dollar_spread'])

# Sort by total investment
sorted_areas = sorted(area_investment.items(), key=lambda x: x[1]['total_spread'], reverse=True)

print(f"\n{'Prefix':<8} {'Count':>6} {'Total Spread':>14} {'Avg Spread':>12} {'Median':>10}")
print("-" * 55)
for prefix, data in sorted_areas[:25]:
    avg = data['total_spread'] / data['count']
    sorted_spreads = sorted(data['spreads'])
    median = sorted_spreads[len(sorted_spreads)//2]
    print(f"{prefix:<8} {data['count']:>6} ${data['total_spread']:>12,.0f} ${avg:>10,.0f} ${median:>8,.0f}")

# Top 20 individual biggest spreads in 2020+
print("\n=== TOP 20 BIGGEST SALE-TO-SALE GAINS (2020+) ===")
top_gains = sorted(recent, key=lambda x: x['dollar_spread'], reverse=True)[:20]
print(f"{'Parcel':<13} {'Prev Sale':>12} {'Prev $':>10} {'New Sale':>12} {'New $':>10} {'Spread':>10} {'Years':>6}")
print("-" * 80)
for s in top_gains:
    print(f"{s['parcel']:<13} {s['prev_date'].strftime('%Y-%m-%d'):>12} ${s['prev_price']:>8,.0f} {s['curr_date'].strftime('%Y-%m-%d'):>12} ${s['curr_price']:>8,.0f} ${s['dollar_spread']:>8,.0f} {s['years']:>5.1f}")

conn.close()
