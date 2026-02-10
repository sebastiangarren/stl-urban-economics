"""
Join property sales data with parcel-to-zip mapping.
Compute sale-to-sale spreads by zip code as a proxy for investment.
"""
import pyodbc
import csv
from collections import defaultdict

# Step 1: Build ParcelId -> ZIP mapping from the joining CSV
print("Loading parcel-to-zip mapping...")
parcel_zip = {}
parcel_nbrhd = {}
with open(r'C:\Users\sebas\claudeprojects\parcels-basic-info.csv', 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        pid = row.get('ParcelId', '').strip()
        zipcode = row.get('ZIP', '').strip()
        nbrhd = row.get('NBRHD', '').strip()
        if pid and zipcode:
            parcel_zip[pid] = zipcode
        if pid and nbrhd:
            parcel_nbrhd[pid] = nbrhd

print(f"  Mapped {len(parcel_zip):,} parcels to zip codes")

# Step 2: Load sales data
print("Loading sales data...")
conn_str = r'DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};DBQ=C:\Users\sebas\claudeprojects\prclsale.mdb;'
conn = pyodbc.connect(conn_str)
cursor = conn.cursor()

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

# Step 3: Compute sale-to-sale spreads
print("Computing sale-to-sale spreads...")
spreads = []
for parcel_id, sales in parcels.items():
    sales.sort(key=lambda x: x[0])
    for i in range(1, len(sales)):
        prev_date, prev_price, _ = sales[i-1]
        curr_date, curr_price, curr_type = sales[i]
        if prev_price < 1000 or curr_price < 1000:
            continue
        if prev_price > 2000000 or curr_price > 2000000:
            continue
        years = (curr_date - prev_date).days / 365.25
        if years < 0.5:
            continue

        zipcode = parcel_zip.get(parcel_id, '')
        if not zipcode:
            # Try with leading zeros trimmed/added
            alt_id = parcel_id.lstrip('0')
            for pid, z in parcel_zip.items():
                if pid.lstrip('0') == alt_id:
                    zipcode = z
                    break

        spreads.append({
            'parcel': parcel_id,
            'zip': zipcode,
            'nbrhd': parcel_nbrhd.get(parcel_id, ''),
            'prev_date': prev_date,
            'prev_price': prev_price,
            'curr_date': curr_date,
            'curr_price': curr_price,
            'dollar_spread': curr_price - prev_price,
            'pct_spread': (curr_price - prev_price) / prev_price * 100,
            'years': years,
        })

# Step 4: Filter to 2020+ and aggregate by zip
recent = [s for s in spreads if s['curr_date'].year >= 2020]
print(f"Total recent resales (2020+): {len(recent):,}")
matched = [s for s in recent if s['zip']]
print(f"Matched to zip: {len(matched):,}")

# Neighborhood code mapping (approximate - STL uses numeric codes)
nbrhd_names = {
    '1': 'Carondelet', '2': 'Patch', '3': 'Holly Hills',
    '4': 'Boulevard Heights', '5': 'Bevo Mill', '6': 'Princeton Heights',
    '7': 'St. Louis Hills', '8': 'Lindenwood Park', '9': 'Ellendale',
    '10': 'Clifton Heights', '11': 'The Hill', '12': 'Southwest Garden',
    '13': 'North Hampton', '14': 'Tower Grove South', '15': 'Dutchtown',
    '16': 'Gravois Park', '17': 'Soulard', '18': 'Benton Park',
    '19': 'McKinley Heights', '20': 'Fox Park', '21': 'Tower Grove East',
    '22': 'Compton Heights', '23': 'Shaw', '24': 'Botanical Heights',
    '25': 'Tiffany', '26': 'Benton Park West', '27': 'Gate District',
    '28': 'Lafayette Square', '29': 'Peabody Darst Webbe',
    '30': 'LaSalle Park', '31': 'Downtown', '32': 'Downtown West',
    '33': 'Midtown', '34': 'Central West End', '35': 'Forest Park SE',
    '36': 'Kings Oak', '37': 'Cheltenham', '38': 'Clayton-Tamm',
    '39': 'Franz Park', '40': 'Hi-Pointe', '41': 'Wydown Skinker',
    '42': 'Skinker DeBaliviere', '43': 'DeBaliviere Place',
    '44': 'West End', '45': 'Visitation Park',
    '46': 'Wells Goodfellow', '47': 'Academy', '48': 'Kingsway West',
    '49': 'Fountain Park', '50': 'Lewis Place',
    '51': 'Vandeventer', '52': 'The Ville', '53': 'Grand Center',
    '54': 'Jeff Vanderlou', '55': 'St. Louis Place',
    '56': 'Carr Square', '57': 'Columbus Square', '58': 'Old North',
    '59': 'Near North Riverfront', '60': 'Hyde Park',
    '61': 'College Hill', '62': 'Fairground Neighborhood',
    '63': 'OFallon', '64': 'Penrose', '65': 'Mark Twain I-70',
    '66': 'Mark Twain', '67': 'Walnut Park East', '68': 'North Pointe',
    '69': 'Baden', '70': 'Riverview', '71': 'Walnut Park West',
    '72': 'Covenant Blu Grand Center', '73': 'Hamilton Heights',
    '74': 'The Greater Ville', '75': 'Kingsway East',
    '76': 'Fountain Park', '77': 'West End',
    '78': 'Skinker DeBaliviere',
}

# Aggregate by zip
zip_stats = defaultdict(lambda: {
    'count': 0,
    'positive_count': 0,
    'big_gain_count': 0,
    'total_positive_spread': 0,
    'spreads': [],
})

for s in matched:
    z = s['zip']
    zs = zip_stats[z]
    zs['count'] += 1
    zs['spreads'].append(s['dollar_spread'])
    if s['dollar_spread'] > 0:
        zs['positive_count'] += 1
        zs['total_positive_spread'] += s['dollar_spread']
    if s['dollar_spread'] > 50000:
        zs['big_gain_count'] += 1

# Zip to neighborhood label
zip_labels = {
    '63101': 'Downtown',
    '63102': 'Downtown East',
    '63103': 'Midtown/CORTEX',
    '63104': 'Lafayette Sq/Soulard',
    '63106': 'Old North/JVL',
    '63107': 'Near North',
    '63108': 'Central West End',
    '63109': 'STL Hills/Lindenwood',
    '63110': 'Tower Grove South',
    '63111': 'Carondelet/Holly Hills',
    '63112': 'Skinker-DeBaliviere',
    '63113': 'The Ville/Vandeventer',
    '63115': 'North City',
    '63116': 'Dutchtown/Gravois Pk',
    '63118': 'Benton Park/Soulard',
    '63120': 'NW North City',
    '63139': 'Lindenwood/Franz Pk',
    '63147': 'Near North Rfrt/Baden',
}

stl_city_zips = set(zip_labels.keys())

print("\n" + "=" * 95)
print("ST. LOUIS CITY - INVESTMENT BY ZIP CODE (2020-2025)")
print("Residential resales only (both prices < $2M, gap > 6 months)")
print("=" * 95)

# Sort by total positive spread
sorted_zips = sorted(
    [(z, d) for z, d in zip_stats.items() if z in stl_city_zips],
    key=lambda x: x[1]['total_positive_spread'],
    reverse=True
)

print(f"\n{'Zip':<7} {'Neighborhood':<22} {'Sales':>6} {'Gains':>6} {'>$50k':>6} {'Total Gain':>14} {'Median':>10} {'Avg Gain':>10} {'%Pos':>5}")
print("-" * 95)
for z, data in sorted_zips:
    sorted_s = sorted(data['spreads'])
    median = sorted_s[len(sorted_s)//2] if sorted_s else 0
    avg_gain = data['total_positive_spread'] / data['positive_count'] if data['positive_count'] > 0 else 0
    pct_pos = data['positive_count'] / data['count'] * 100 if data['count'] > 0 else 0
    label = zip_labels.get(z, z)
    print(f"{z:<7} {label:<22} {data['count']:>6} {data['positive_count']:>6} {data['big_gain_count']:>6} ${data['total_positive_spread']:>12,.0f} ${median:>8,.0f} ${avg_gain:>8,.0f} {pct_pos:>4.0f}%")

# Bar chart of total investment by zip
print("\n" + "=" * 70)
print("TOTAL INVESTMENT BY ZIP (positive sale-to-sale spreads)")
print("=" * 70)
max_val = max(d['total_positive_spread'] for _, d in sorted_zips)
for z, data in sorted_zips:
    label = zip_labels.get(z, z)
    bar_len = int(data['total_positive_spread'] / max_val * 45)
    bar = '#' * bar_len
    print(f"{z} {label:<22} {bar} ${data['total_positive_spread']/1e6:.1f}M")

# Aggregate by neighborhood code
print("\n" + "=" * 95)
print("TOP 25 NEIGHBORHOODS BY TOTAL INVESTMENT (2020-2025)")
print("=" * 95)

nbrhd_stats = defaultdict(lambda: {
    'count': 0,
    'positive_count': 0,
    'big_gain_count': 0,
    'total_positive_spread': 0,
    'spreads': [],
})

for s in matched:
    n = s['nbrhd']
    if not n:
        continue
    ns = nbrhd_stats[n]
    ns['count'] += 1
    ns['spreads'].append(s['dollar_spread'])
    if s['dollar_spread'] > 0:
        ns['positive_count'] += 1
        ns['total_positive_spread'] += s['dollar_spread']
    if s['dollar_spread'] > 50000:
        ns['big_gain_count'] += 1

sorted_nbrhds = sorted(nbrhd_stats.items(), key=lambda x: x[1]['total_positive_spread'], reverse=True)

print(f"\n{'#':<4} {'Neighborhood':<25} {'Sales':>6} {'>$50k':>6} {'Total Gain':>14} {'Median':>10} {'%Pos':>5}")
print("-" * 80)
for n, data in sorted_nbrhds[:25]:
    sorted_s = sorted(data['spreads'])
    median = sorted_s[len(sorted_s)//2] if sorted_s else 0
    pct_pos = data['positive_count'] / data['count'] * 100 if data['count'] > 0 else 0
    name = nbrhd_names.get(n, f'Nbrhd {n}')
    print(f"{n:<4} {name:<25} {data['count']:>6} {data['big_gain_count']:>6} ${data['total_positive_spread']:>12,.0f} ${median:>8,.0f} {pct_pos:>4.0f}%")
