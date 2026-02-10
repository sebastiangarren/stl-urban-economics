"""
Map parcel IDs to zip codes using the city's address/parcel data,
then compute investment metrics by zip code for residential-scale transactions.
"""
import pyodbc
from collections import defaultdict

conn_str = r'DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};DBQ=C:\Users\sebas\claudeprojects\prclsale.mdb;'
conn = pyodbc.connect(conn_str)
cursor = conn.cursor()

# Load all sales, grouped by parcel
print("Loading sales data...")
cursor.execute("""
    SELECT AsrParcelId, SaleType, SaleDate, SalePrice
    FROM PrclSale
    WHERE SalePrice > 1000
    AND SaleDate IS NOT NULL
    ORDER BY AsrParcelId, SaleDate
""")

parcels = defaultdict(list)
for row in cursor.fetchall():
    parcel_id, sale_type, sale_date, price = row
    parcels[parcel_id].append((sale_date, float(price), sale_type))

conn.close()

# Compute sale-to-sale spreads (residential scale: both prices under $2M)
spreads = []
for parcel_id, sales in parcels.items():
    sales.sort(key=lambda x: x[0])
    for i in range(1, len(sales)):
        prev_date, prev_price, _ = sales[i-1]
        curr_date, curr_price, _ = sales[i]
        if prev_price < 1000 or curr_price < 1000:
            continue
        if prev_price > 2000000 or curr_price > 2000000:
            continue  # skip commercial
        years = (curr_date - prev_date).days / 365.25
        if years < 0.5:
            continue  # skip very rapid resales
        dollar_spread = curr_price - prev_price
        spreads.append({
            'parcel': parcel_id,
            'prev_date': prev_date,
            'prev_price': prev_price,
            'curr_date': curr_date,
            'curr_price': curr_price,
            'dollar_spread': dollar_spread,
            'pct_spread': (curr_price - prev_price) / prev_price * 100,
            'years': years,
        })

# We need to map parcels to zip codes.
# The AsrParcelId is an 11-digit assessor ID. We'll need the city's parcel-to-address mapping.
# For now, let's use CityBlock from the database as a geographic proxy.
# Let's reload with CityBlock info.

conn = pyodbc.connect(conn_str)
cursor = conn.cursor()

# Build parcel -> CityBlock mapping
print("Building parcel-to-block mapping...")
cursor.execute("SELECT DISTINCT AsrParcelId, CityBlock FROM PrclSale")
parcel_block = {}
for row in cursor.fetchall():
    parcel_block[row[0]] = float(row[1]) if row[1] else None
conn.close()

# CityBlock ranges roughly correspond to geographic areas in STL.
# Let's map CityBlock to approximate neighborhood/zip using known ranges.
# St. Louis uses a city block numbering system. Blocks are numbered 1-6500+.
# We can bucket them and see the pattern.

# First, let's just aggregate by CityBlock hundreds (e.g., 3800-3899)
# and look at investment patterns.

# For recent sales (2020+), residential scale
recent = [s for s in spreads if s['curr_date'].year >= 2020]
print(f"\nRecent residential resales (2020+): {len(recent):,}")

# Aggregate by CityBlock (hundreds)
block_stats = defaultdict(lambda: {
    'count': 0,
    'positive_count': 0,
    'total_positive_spread': 0,
    'total_negative_spread': 0,
    'big_gain_count': 0,  # >$50k spread
    'spreads': [],
    'big_spreads': [],
})

for s in recent:
    block = parcel_block.get(s['parcel'])
    if block is None:
        continue
    block_hundred = int(block) // 100 * 100
    bs = block_stats[block_hundred]
    bs['count'] += 1
    bs['spreads'].append(s['dollar_spread'])
    if s['dollar_spread'] > 0:
        bs['positive_count'] += 1
        bs['total_positive_spread'] += s['dollar_spread']
    else:
        bs['total_negative_spread'] += s['dollar_spread']
    if s['dollar_spread'] > 50000:
        bs['big_gain_count'] += 1
        bs['big_spreads'].append(s['dollar_spread'])

# Sort by total positive spread (proxy for total investment)
sorted_blocks = sorted(block_stats.items(), key=lambda x: x[1]['total_positive_spread'], reverse=True)

print("\n=== TOP 30 CITY BLOCK AREAS BY TOTAL INVESTMENT (2020+, residential) ===")
print(f"{'Blocks':<12} {'Resales':>8} {'Gains':>7} {'>$50k':>6} {'Total Gain $':>14} {'Avg Gain $':>12} {'Med Spread':>12}")
print("-" * 80)
for block_range, data in sorted_blocks[:30]:
    avg_gain = data['total_positive_spread'] / data['positive_count'] if data['positive_count'] else 0
    sorted_s = sorted(data['spreads'])
    median = sorted_s[len(sorted_s)//2] if sorted_s else 0
    print(f"{block_range}-{block_range+99:<5} {data['count']:>8} {data['positive_count']:>7} {data['big_gain_count']:>6} ${data['total_positive_spread']:>12,.0f} ${avg_gain:>10,.0f} ${median:>10,.0f}")

# Now let's look at it differently: which areas have the highest MEDIAN spread?
# (filters out areas with very few transactions)
print("\n=== TOP 25 AREAS BY MEDIAN SALE-TO-SALE SPREAD (min 20 resales, 2020+) ===")
filtered = [(b, d) for b, d in block_stats.items() if d['count'] >= 20]
filtered.sort(key=lambda x: sorted(x[1]['spreads'])[len(x[1]['spreads'])//2], reverse=True)

print(f"{'Blocks':<12} {'Resales':>8} {'>$50k':>6} {'Median Spread':>14} {'Avg Spread':>12} {'% Positive':>11}")
print("-" * 70)
for block_range, data in filtered[:25]:
    sorted_s = sorted(data['spreads'])
    median = sorted_s[len(sorted_s)//2]
    avg = sum(data['spreads']) / len(data['spreads'])
    pct_pos = data['positive_count'] / data['count'] * 100
    print(f"{block_range}-{block_range+99:<5} {data['count']:>8} {data['big_gain_count']:>6} ${median:>12,.0f} ${avg:>10,.0f} {pct_pos:>9.0f}%")

# Summary stats
all_spreads = [s['dollar_spread'] for s in recent]
all_spreads.sort()
print(f"\n=== OVERALL SUMMARY (2020+ residential resales) ===")
print(f"Total resale pairs: {len(recent):,}")
print(f"Median spread: ${all_spreads[len(all_spreads)//2]:,.0f}")
print(f"Mean spread: ${sum(all_spreads)/len(all_spreads):,.0f}")
print(f"Positive spreads: {len([s for s in all_spreads if s > 0]):,} ({len([s for s in all_spreads if s > 0])/len(all_spreads)*100:.0f}%)")
print(f"Spreads > $50k: {len([s for s in all_spreads if s > 50000]):,} ({len([s for s in all_spreads if s > 50000])/len(all_spreads)*100:.0f}%)")
print(f"Spreads > $100k: {len([s for s in all_spreads if s > 100000]):,} ({len([s for s in all_spreads if s > 100000])/len(all_spreads)*100:.0f}%)")
