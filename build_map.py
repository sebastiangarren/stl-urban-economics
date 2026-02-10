"""
Build an interactive Leaflet map of St. Louis City neighborhoods
colored by investment level (cumulative sale-to-sale price spreads, 2020-2025).
"""
import pyodbc
import csv
import json
import geopandas as gpd
from collections import defaultdict

# ============================================================
# Step 1: Recompute investment data by neighborhood number
# ============================================================
print("Loading parcel-to-neighborhood mapping...")
parcel_nbrhd = {}
with open(r'C:\Users\sebas\claudeprojects\parcels-basic-info.csv', 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        pid = row.get('ParcelId', '').strip()
        nbrhd = row.get('NBRHD', '').strip()
        if pid and nbrhd:
            parcel_nbrhd[pid] = nbrhd

print(f"  Mapped {len(parcel_nbrhd):,} parcels to neighborhoods")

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

print("Computing spreads by neighborhood...")
nbrhd_stats = defaultdict(lambda: {
    'count': 0,
    'positive_count': 0,
    'big_gain_count': 0,
    'total_positive_spread': 0,
    'total_spread': 0,
    'spreads': [],
})

for parcel_id, sales in parcels.items():
    sales.sort(key=lambda x: x[0])
    nbrhd = parcel_nbrhd.get(parcel_id, '')
    if not nbrhd:
        continue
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

        spread = curr_price - prev_price
        ns = nbrhd_stats[nbrhd]
        ns['count'] += 1
        ns['total_spread'] += spread
        ns['spreads'].append(spread)
        if spread > 0:
            ns['positive_count'] += 1
            ns['total_positive_spread'] += spread
        if spread > 50000:
            ns['big_gain_count'] += 1

# ============================================================
# Step 2: Load neighborhood boundaries and convert to GeoJSON
# ============================================================
print("Loading neighborhood boundaries...")
gdf = gpd.read_file(r'C:\Users\sebas\claudeprojects\neighborhoods\Neighborhoods\Neighborhoods.shp')
gdf = gdf.to_crs(epsg=4326)  # convert to lat/lon

# ============================================================
# Step 3: Join investment data to geometry
# ============================================================

# The shapefile uses NHD_NUM (int). Our stats use string neighborhood codes.
# Need to map between them. The NHD_NUM in shapefile is the neighborhood number.
# Our parcel data NBRHD field should correspond.

# Let's check the mapping
print("\nMatching neighborhoods...")
matched = 0
unmatched = []
for idx, row in gdf.iterrows():
    nhd_num = str(int(row['NHD_NUM']))
    if nhd_num in nbrhd_stats:
        matched += 1
    else:
        unmatched.append((nhd_num, row['NHD_NAME']))

print(f"  Matched: {matched}, Unmatched: {len(unmatched)}")
if unmatched:
    print(f"  Unmatched neighborhoods (likely parks/cemeteries): {unmatched[:10]}")

# Add stats to geodataframe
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

# ============================================================
# Step 4: Build HTML map
# ============================================================
print("Building map...")

# Convert to GeoJSON
geojson_data = json.loads(gdf.to_json())

# Color scale based on median spread
# We'll use a diverging scale: red for negative/low, yellow for moderate, green for high
def get_color(median_spread):
    if median_spread <= 0:
        return '#d73027'  # red - declining
    elif median_spread < 10000:
        return '#f46d43'  # orange-red
    elif median_spread < 25000:
        return '#fdae61'  # orange
    elif median_spread < 50000:
        return '#fee08b'  # light orange
    elif median_spread < 75000:
        return '#d9ef8b'  # light green
    elif median_spread < 100000:
        return '#a6d96a'  # green
    elif median_spread < 150000:
        return '#66bd63'  # darker green
    else:
        return '#1a9850'  # darkest green

# Add color to each feature
for feature in geojson_data['features']:
    props = feature['properties']
    median = props.get('median_spread', 0)
    resales = props.get('resale_count', 0)
    props['fill_color'] = get_color(median) if resales >= 5 else '#cccccc'
    # Format numbers for tooltip
    props['total_investment_fmt'] = f"${props.get('total_investment', 0):,.0f}"
    props['median_spread_fmt'] = f"${median:,.0f}"
    props['avg_spread_fmt'] = f"${props.get('avg_spread', 0):,.0f}"
    props['pct_positive_fmt'] = f"{props.get('pct_positive', 0):.0f}%"

geojson_str = json.dumps(geojson_data)

html = f"""<!DOCTYPE html>
<html>
<head>
    <title>St. Louis City Investment Map (2020-2025)</title>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <style>
        body {{ margin: 0; padding: 0; font-family: 'Segoe UI', Arial, sans-serif; }}
        #map {{ position: absolute; top: 0; bottom: 0; width: 100%; }}
        .info {{
            padding: 8px 12px;
            background: white;
            background: rgba(255,255,255,0.92);
            box-shadow: 0 0 15px rgba(0,0,0,0.2);
            border-radius: 5px;
            font-size: 13px;
            line-height: 1.6;
        }}
        .info h4 {{
            margin: 0 0 5px;
            color: #333;
            font-size: 15px;
        }}
        .legend {{
            padding: 10px 14px;
            background: rgba(255,255,255,0.95);
            box-shadow: 0 0 15px rgba(0,0,0,0.2);
            border-radius: 5px;
            line-height: 1.8;
            font-size: 12px;
        }}
        .legend h4 {{
            margin: 0 0 8px;
            font-size: 14px;
            color: #333;
        }}
        .legend i {{
            width: 18px;
            height: 14px;
            float: left;
            margin-right: 8px;
            opacity: 0.85;
            border: 1px solid #999;
        }}
        .title-box {{
            padding: 10px 16px;
            background: rgba(255,255,255,0.95);
            box-shadow: 0 0 15px rgba(0,0,0,0.2);
            border-radius: 5px;
            font-size: 13px;
        }}
        .title-box h3 {{
            margin: 0 0 4px;
            font-size: 16px;
            color: #1a1a1a;
        }}
        .title-box p {{
            margin: 0;
            color: #555;
            font-size: 11px;
        }}
    </style>
</head>
<body>
    <div id="map"></div>
    <script>
        var map = L.map('map').setView([38.635, -90.265], 12);

        L.tileLayer('https://{{s}}.basemaps.cartocdn.com/light_all/{{z}}/{{x}}/{{y}}{{r}}.png', {{
            attribution: '&copy; OpenStreetMap contributors &copy; CARTO',
            maxZoom: 19
        }}).addTo(map);

        var geojsonData = {geojson_str};

        function style(feature) {{
            var resales = feature.properties.resale_count || 0;
            return {{
                fillColor: feature.properties.fill_color,
                weight: 1.5,
                opacity: 1,
                color: '#666',
                fillOpacity: resales >= 5 ? 0.75 : 0.3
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
                    '<b>Median Spread:</b> ' + props.median_spread_fmt + '<br>' +
                    '<b>Avg Spread:</b> ' + props.avg_spread_fmt + '<br>' +
                    '<b>% Positive:</b> ' + props.pct_positive_fmt + '<br>' +
                    '<b>Sales >$50k gain:</b> ' + props.big_gain_count + '<br>' +
                    '<b>Total Investment:</b> ' + props.total_investment_fmt;
            }} else if (props) {{
                this._div.innerHTML = '<h4>' + props.NHD_NAME + '</h4>' +
                    '<i>Insufficient data (park/cemetery/few sales)</i>';
            }} else {{
                this._div.innerHTML = '<h4>Hover over a neighborhood</h4>';
            }}
        }};
        info.addTo(map);

        function highlightFeature(e) {{
            var layer = e.target;
            layer.setStyle({{
                weight: 3,
                color: '#333',
                fillOpacity: 0.85
            }});
            layer.bringToFront();
            info.update(layer.feature.properties);
        }}

        function resetHighlight(e) {{
            geojsonLayer.resetStyle(e.target);
            info.update();
        }}

        function onEachFeature(feature, layer) {{
            layer.on({{
                mouseover: highlightFeature,
                mouseout: resetHighlight
            }});
        }}

        geojsonLayer = L.geoJson(geojsonData, {{
            style: style,
            onEachFeature: onEachFeature
        }}).addTo(map);

        // Add neighborhood labels
        geojsonData.features.forEach(function(feature) {{
            if (feature.properties.resale_count >= 5) {{
                var bounds = L.geoJson(feature).getBounds();
                var center = bounds.getCenter();
                var label = L.marker(center, {{
                    icon: L.divIcon({{
                        className: 'neighborhood-label',
                        html: '<div style="font-size:9px;font-weight:600;color:#222;text-shadow:1px 1px 2px white,-1px -1px 2px white,1px -1px 2px white,-1px 1px 2px white;white-space:nowrap;text-align:center;pointer-events:none;">' +
                              feature.properties.NHD_NAME + '</div>',
                        iconSize: [100, 20],
                        iconAnchor: [50, 10]
                    }})
                }}).addTo(map);
            }}
        }});

        // Legend
        var legend = L.control({{position: 'bottomright'}});
        legend.onAdd = function(map) {{
            var div = L.DomUtil.create('div', 'legend');
            div.innerHTML = '<h4>Median Sale-to-Sale Spread</h4>';
            var grades = [
                ['#1a9850', '$150k+'],
                ['#66bd63', '$100k - $150k'],
                ['#a6d96a', '$75k - $100k'],
                ['#d9ef8b', '$50k - $75k'],
                ['#fee08b', '$25k - $50k'],
                ['#fdae61', '$10k - $25k'],
                ['#f46d43', '$1 - $10k'],
                ['#d73027', '$0 or negative'],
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
                '<p>Median sale-to-sale price spread by neighborhood (2020-2025)</p>' +
                '<p>Source: City of St. Louis Assessor Property Sales + Parcel Data</p>';
            return div;
        }};
        title.addTo(map);
    </script>
</body>
</html>"""

with open(r'C:\Users\sebas\claudeprojects\stl_investment_map.html', 'w', encoding='utf-8') as f:
    f.write(html)

print(f"\nMap saved to stl_investment_map.html")
print("Done!")
