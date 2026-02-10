"""
St. Louis City investment analysis with CPI inflation adjustment.
Deflates earlier sale prices forward to the later sale date using monthly CPI-U.
"""
import pyodbc
import csv
import json
import geopandas as gpd
from collections import defaultdict
from datetime import datetime

# ============================================================
# Step 1: Load CPI data
# ============================================================
print("Loading CPI data...")
cpi = {}
with open(r'C:\Users\sebas\claudeprojects\cpi_data.csv', 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        date_str = row['observation_date']
        val = row['CPIAUCSL'].strip()
        if val:
            dt = datetime.strptime(date_str, '%Y-%m-%d')
            key = (dt.year, dt.month)
            cpi[key] = float(val)

print(f"  CPI data: {len(cpi)} months, {min(cpi.keys())} to {max(cpi.keys())}")

# Fill forward for any missing months
last_val = None
for year in range(1985, 2027):
    for month in range(1, 13):
        key = (year, month)
        if key in cpi:
            last_val = cpi[key]
        elif last_val is not None:
            cpi[key] = last_val

def get_cpi(dt):
    """Get CPI value for a datetime."""
    key = (dt.year, dt.month)
    if key in cpi:
        return cpi[key]
    # Fallback: use nearest available
    for offset in range(1, 12):
        for k in [(dt.year, dt.month - offset), (dt.year, dt.month + offset)]:
            if k in cpi:
                return cpi[k]
    return None

def inflate_price(price, from_date, to_date):
    """Adjust price from from_date dollars to to_date dollars using CPI."""
    cpi_from = get_cpi(from_date)
    cpi_to = get_cpi(to_date)
    if cpi_from and cpi_to and cpi_from > 0:
        return price * (cpi_to / cpi_from)
    return price  # fallback: no adjustment

# ============================================================
# Step 2: Load parcel mappings
# ============================================================
print("Loading parcel-to-neighborhood mapping...")
parcel_nbrhd = {}
parcel_zip = {}
with open(r'C:\Users\sebas\claudeprojects\parcels-basic-info.csv', 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        pid = row.get('ParcelId', '').strip()
        nbrhd = row.get('NBRHD', '').strip()
        zipcode = row.get('ZIP', '').strip()
        if pid and nbrhd:
            parcel_nbrhd[pid] = nbrhd
        if pid and zipcode:
            parcel_zip[pid] = zipcode

# ============================================================
# Step 3: Load sales and compute inflation-adjusted spreads
# ============================================================
print("Loading sales data...")
conn_str = r'DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};DBQ=C:\Users\sebas\claudeprojects\prclsale.mdb;'
conn = pyodbc.connect(conn_str)
cursor = conn.cursor()
cursor.execute("""
    SELECT AsrParcelId, SaleDate, SalePrice
    FROM PrclSale
    WHERE SalePrice > 1000 AND SaleDate IS NOT NULL
    ORDER BY AsrParcelId, SaleDate
""")
parcels = defaultdict(list)
for row in cursor.fetchall():
    parcels[row[0]].append((row[1], float(row[2])))
conn.close()

print("Computing inflation-adjusted spreads...")
spreads_nominal = []
spreads_real = []

for parcel_id, sales in parcels.items():
    sales.sort(key=lambda x: x[0])
    nbrhd = parcel_nbrhd.get(parcel_id, '')
    zipcode = parcel_zip.get(parcel_id, '')

    for i in range(1, len(sales)):
        prev_date, prev_price = sales[i-1]
        curr_date, curr_price = sales[i]
        if prev_price < 1000 or curr_price < 1000:
            continue
        if prev_price > 2000000 or curr_price > 2000000:
            continue
        years = (curr_date - prev_date).days / 365.25
        if years < 0.5:
            continue
        if curr_date.year < 2020:
            continue

        # Nominal spread
        nominal_spread = curr_price - prev_price

        # Inflation-adjusted: inflate previous price to current dollars
        prev_price_adjusted = inflate_price(prev_price, prev_date, curr_date)
        real_spread = curr_price - prev_price_adjusted

        record = {
            'parcel': parcel_id,
            'nbrhd': nbrhd,
            'zip': zipcode,
            'prev_date': prev_date,
            'prev_price': prev_price,
            'prev_price_adj': prev_price_adjusted,
            'curr_date': curr_date,
            'curr_price': curr_price,
            'nominal_spread': nominal_spread,
            'real_spread': real_spread,
            'years': years,
        }
        spreads_real.append(record)

print(f"Total resales (2020+): {len(spreads_real):,}")

# ============================================================
# Step 4: Summary comparison nominal vs real
# ============================================================
nom_spreads = sorted([s['nominal_spread'] for s in spreads_real])
real_spreads_list = sorted([s['real_spread'] for s in spreads_real])

print("\n" + "=" * 70)
print("NOMINAL vs INFLATION-ADJUSTED SPREADS (2020-2025)")
print("=" * 70)
print(f"{'Metric':<35} {'Nominal':>15} {'Real (CPI-adj)':>15}")
print("-" * 70)
print(f"{'Total resales':<35} {len(nom_spreads):>15,} {len(real_spreads_list):>15,}")
print(f"{'Median spread':<35} ${nom_spreads[len(nom_spreads)//2]:>13,.0f} ${real_spreads_list[len(real_spreads_list)//2]:>13,.0f}")
print(f"{'Mean spread':<35} ${sum(nom_spreads)/len(nom_spreads):>13,.0f} ${sum(real_spreads_list)/len(real_spreads_list):>13,.0f}")
print(f"{'% Positive':<35} {len([s for s in nom_spreads if s > 0])/len(nom_spreads)*100:>14.1f}% {len([s for s in real_spreads_list if s > 0])/len(real_spreads_list)*100:>14.1f}%")
print(f"{'Spreads > $50k':<35} {len([s for s in nom_spreads if s > 50000]):>15,} {len([s for s in real_spreads_list if s > 50000]):>15,}")
print(f"{'Spreads > $100k':<35} {len([s for s in nom_spreads if s > 100000]):>15,} {len([s for s in real_spreads_list if s > 100000]):>15,}")
print(f"{'Spreads negative':<35} {len([s for s in nom_spreads if s < 0]):>15,} {len([s for s in real_spreads_list if s < 0]):>15,}")

# ============================================================
# Step 5: Aggregate by zip (real)
# ============================================================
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

zip_stats = defaultdict(lambda: {
    'count': 0, 'positive_count': 0, 'big_gain_count': 0,
    'total_positive_spread': 0, 'spreads': [],
})

for s in spreads_real:
    z = s['zip']
    if z not in stl_city_zips:
        continue
    zs = zip_stats[z]
    zs['count'] += 1
    zs['spreads'].append(s['real_spread'])
    if s['real_spread'] > 0:
        zs['positive_count'] += 1
        zs['total_positive_spread'] += s['real_spread']
    if s['real_spread'] > 50000:
        zs['big_gain_count'] += 1

print("\n" + "=" * 100)
print("ST. LOUIS CITY - REAL (INFLATION-ADJUSTED) INVESTMENT BY ZIP CODE (2020-2025)")
print("=" * 100)

sorted_zips = sorted(
    [(z, d) for z, d in zip_stats.items()],
    key=lambda x: x[1]['total_positive_spread'], reverse=True
)

print(f"\n{'Zip':<7} {'Neighborhood':<22} {'Sales':>6} {'Gains':>6} {'>$50k':>6} {'Total Real Gain':>15} {'Median':>10} {'Avg Gain':>10} {'%Pos':>5}")
print("-" * 100)
for z, data in sorted_zips:
    sorted_s = sorted(data['spreads'])
    median = sorted_s[len(sorted_s)//2] if sorted_s else 0
    avg_gain = data['total_positive_spread'] / data['positive_count'] if data['positive_count'] > 0 else 0
    pct_pos = data['positive_count'] / data['count'] * 100 if data['count'] > 0 else 0
    label = zip_labels.get(z, z)
    print(f"{z:<7} {label:<22} {data['count']:>6} {data['positive_count']:>6} {data['big_gain_count']:>6} ${data['total_positive_spread']:>13,.0f} ${median:>8,.0f} ${avg_gain:>8,.0f} {pct_pos:>4.0f}%")

# Bar chart
print("\n" + "=" * 70)
print("TOTAL REAL INVESTMENT BY ZIP")
print("=" * 70)
max_val = max(d['total_positive_spread'] for _, d in sorted_zips) if sorted_zips else 1
for z, data in sorted_zips:
    label = zip_labels.get(z, z)
    bar_len = int(data['total_positive_spread'] / max_val * 45)
    bar = '#' * bar_len
    print(f"{z} {label:<22} {bar} ${data['total_positive_spread']/1e6:.1f}M")

# ============================================================
# Step 6: Aggregate by neighborhood (real) and build map
# ============================================================
nbrhd_stats = defaultdict(lambda: {
    'count': 0, 'positive_count': 0, 'big_gain_count': 0,
    'total_positive_spread': 0, 'total_spread': 0, 'spreads': [],
})

for s in spreads_real:
    n = s['nbrhd']
    if not n:
        continue
    ns = nbrhd_stats[n]
    ns['count'] += 1
    ns['total_spread'] += s['real_spread']
    ns['spreads'].append(s['real_spread'])
    if s['real_spread'] > 0:
        ns['positive_count'] += 1
        ns['total_positive_spread'] += s['real_spread']
    if s['real_spread'] > 50000:
        ns['big_gain_count'] += 1

# ============================================================
# Step 7: Build updated map
# ============================================================
print("\nBuilding inflation-adjusted map...")
gdf = gpd.read_file(r'C:\Users\sebas\claudeprojects\neighborhoods\Neighborhoods\Neighborhoods.shp')
gdf = gdf.to_crs(epsg=4326)

total_investments = []
median_spreads = []
resale_counts = []
pct_positives = []
big_gain_counts = []
avg_spreads = []

for idx, row in gdf.iterrows():
    nhd_num = str(int(row['NHD_NUM']))
    stats = nbrhd_stats.get(nhd_num)
    if stats and stats['count'] >= 5:
        sorted_s = sorted(stats['spreads'])
        median = sorted_s[len(sorted_s)//2]
        avg = stats['total_spread'] / stats['count']
        pct_pos = stats['positive_count'] / stats['count'] * 100
        total_investments.append(stats['total_positive_spread'])
        median_spreads.append(median)
        resale_counts.append(stats['count'])
        pct_positives.append(pct_pos)
        big_gain_counts.append(stats['big_gain_count'])
        avg_spreads.append(avg)
    else:
        total_investments.append(0)
        median_spreads.append(0)
        resale_counts.append(0)
        pct_positives.append(0)
        big_gain_counts.append(0)
        avg_spreads.append(0)

gdf['total_investment'] = total_investments
gdf['median_spread'] = median_spreads
gdf['resale_count'] = resale_counts
gdf['pct_positive'] = pct_positives
gdf['big_gain_count'] = big_gain_counts
gdf['avg_spread'] = avg_spreads

geojson_data = json.loads(gdf.to_json())

def get_color(median_spread):
    if median_spread <= -25000:
        return '#a50026'
    elif median_spread <= 0:
        return '#d73027'
    elif median_spread < 10000:
        return '#f46d43'
    elif median_spread < 25000:
        return '#fdae61'
    elif median_spread < 50000:
        return '#fee08b'
    elif median_spread < 75000:
        return '#d9ef8b'
    elif median_spread < 100000:
        return '#a6d96a'
    elif median_spread < 125000:
        return '#66bd63'
    else:
        return '#1a9850'

for feature in geojson_data['features']:
    props = feature['properties']
    median = props.get('median_spread', 0)
    resales = props.get('resale_count', 0)
    props['fill_color'] = get_color(median) if resales >= 5 else '#cccccc'
    props['total_investment_fmt'] = f"${props.get('total_investment', 0):,.0f}"
    props['median_spread_fmt'] = f"${median:,.0f}"
    props['avg_spread_fmt'] = f"${props.get('avg_spread', 0):,.0f}"
    props['pct_positive_fmt'] = f"{props.get('pct_positive', 0):.0f}%"

geojson_str = json.dumps(geojson_data)

html = f"""<!DOCTYPE html>
<html>
<head>
    <title>St. Louis City Investment Map - Inflation Adjusted (2020-2025)</title>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <style>
        body {{ margin: 0; padding: 0; font-family: 'Segoe UI', Arial, sans-serif; }}
        #map {{ position: absolute; top: 0; bottom: 0; width: 100%; }}
        .info {{
            padding: 8px 12px;
            background: rgba(255,255,255,0.92);
            box-shadow: 0 0 15px rgba(0,0,0,0.2);
            border-radius: 5px;
            font-size: 13px;
            line-height: 1.6;
            max-width: 280px;
        }}
        .info h4 {{ margin: 0 0 5px; color: #333; font-size: 15px; }}
        .legend {{
            padding: 10px 14px;
            background: rgba(255,255,255,0.95);
            box-shadow: 0 0 15px rgba(0,0,0,0.2);
            border-radius: 5px;
            line-height: 1.8;
            font-size: 12px;
        }}
        .legend h4 {{ margin: 0 0 8px; font-size: 14px; color: #333; }}
        .legend i {{
            width: 18px; height: 14px; float: left;
            margin-right: 8px; opacity: 0.85; border: 1px solid #999;
        }}
        .title-box {{
            padding: 10px 16px;
            background: rgba(255,255,255,0.95);
            box-shadow: 0 0 15px rgba(0,0,0,0.2);
            border-radius: 5px;
        }}
        .title-box h3 {{ margin: 0 0 4px; font-size: 16px; color: #1a1a1a; }}
        .title-box p {{ margin: 2px 0; color: #555; font-size: 11px; }}
        .title-box .highlight {{ color: #d73027; font-weight: 600; }}
    </style>
</head>
<body>
    <div id="map"></div>
    <script>
        var map = L.map('map').setView([38.635, -90.265], 12);
        L.tileLayer('https://{{s}}.basemaps.cartocdn.com/light_all/{{z}}/{{x}}/{{y}}{{r}}.png', {{
            attribution: '&copy; OpenStreetMap &copy; CARTO',
            maxZoom: 19
        }}).addTo(map);

        var geojsonData = {geojson_str};

        function style(feature) {{
            return {{
                fillColor: feature.properties.fill_color,
                weight: 1.5,
                opacity: 1,
                color: '#555',
                fillOpacity: (feature.properties.resale_count || 0) >= 5 ? 0.75 : 0.25
            }};
        }}

        var geojsonLayer;
        var info = L.control({{position: 'topright'}});
        info.onAdd = function(map) {{
            this._div = L.DomUtil.create('div', 'info');
            this.update();
            return this._div;
        }};
        info.update = function(props) {{
            if (props && props.resale_count > 0) {{
                this._div.innerHTML = '<h4>' + props.NHD_NAME + '</h4>' +
                    '<b>Resales (2020+):</b> ' + props.resale_count + '<br>' +
                    '<b>Median Real Spread:</b> ' + props.median_spread_fmt + '<br>' +
                    '<b>Avg Real Spread:</b> ' + props.avg_spread_fmt + '<br>' +
                    '<b>% Positive (real):</b> ' + props.pct_positive_fmt + '<br>' +
                    '<b>Sales >$50k real gain:</b> ' + props.big_gain_count + '<br>' +
                    '<b>Total Real Investment:</b> ' + props.total_investment_fmt + '<br>' +
                    '<small style="color:#888;">All values CPI-adjusted to sale date</small>';
            }} else if (props) {{
                this._div.innerHTML = '<h4>' + props.NHD_NAME + '</h4>' +
                    '<i>Insufficient data</i>';
            }} else {{
                this._div.innerHTML = '<h4>Hover over a neighborhood</h4>';
            }}
        }};
        info.addTo(map);

        function highlightFeature(e) {{
            e.target.setStyle({{ weight: 3, color: '#333', fillOpacity: 0.85 }});
            e.target.bringToFront();
            info.update(e.target.feature.properties);
        }}
        function resetHighlight(e) {{
            geojsonLayer.resetStyle(e.target);
            info.update();
        }}

        geojsonLayer = L.geoJson(geojsonData, {{
            style: style,
            onEachFeature: function(feature, layer) {{
                layer.on({{ mouseover: highlightFeature, mouseout: resetHighlight }});
            }}
        }}).addTo(map);

        // Labels
        geojsonData.features.forEach(function(feature) {{
            if (feature.properties.resale_count >= 5) {{
                var bounds = L.geoJson(feature).getBounds();
                var center = bounds.getCenter();
                L.marker(center, {{
                    icon: L.divIcon({{
                        className: 'label',
                        html: '<div style="font-size:9px;font-weight:600;color:#222;text-shadow:1px 1px 2px white,-1px -1px 2px white,1px -1px 2px white,-1px 1px 2px white;white-space:nowrap;text-align:center;pointer-events:none;">' +
                              feature.properties.NHD_NAME + '</div>',
                        iconSize: [100, 20], iconAnchor: [50, 10]
                    }})
                }}).addTo(map);
            }}
        }});

        // Legend
        var legend = L.control({{position: 'bottomright'}});
        legend.onAdd = function(map) {{
            var div = L.DomUtil.create('div', 'legend');
            div.innerHTML = '<h4>Median Real Spread<br><small>(CPI-adjusted, 2020-2025)</small></h4>';
            var grades = [
                ['#1a9850', '$125k+'],
                ['#66bd63', '$100k - $125k'],
                ['#a6d96a', '$75k - $100k'],
                ['#d9ef8b', '$50k - $75k'],
                ['#fee08b', '$25k - $50k'],
                ['#fdae61', '$10k - $25k'],
                ['#f46d43', '$1 - $10k'],
                ['#d73027', '$0 to -$25k'],
                ['#a50026', 'Below -$25k'],
                ['#cccccc', 'Insufficient data']
            ];
            for (var i = 0; i < grades.length; i++) {{
                div.innerHTML += '<i style="background:' + grades[i][0] + '"></i> ' + grades[i][1] + '<br>';
            }}
            return div;
        }};
        legend.addTo(map);

        // Title
        var title = L.control({{position: 'topleft'}});
        title.onAdd = function(map) {{
            var div = L.DomUtil.create('div', 'title-box');
            div.innerHTML = '<h3>St. Louis City Investment Map</h3>' +
                '<p class="highlight">INFLATION-ADJUSTED (CPI-U)</p>' +
                '<p>Median real sale-to-sale spread by neighborhood (2020-2025)</p>' +
                '<p>Prior sale prices inflated to current dollars before computing spread</p>' +
                '<p>Source: City of St. Louis Assessor + BLS CPI-U</p>';
            return div;
        }};
        title.addTo(map);
    </script>
</body>
</html>"""

with open(r'C:\Users\sebas\claudeprojects\stl_investment_map_real.html', 'w', encoding='utf-8') as f:
    f.write(html)

print("\nMap saved to stl_investment_map_real.html")
print("Done!")
