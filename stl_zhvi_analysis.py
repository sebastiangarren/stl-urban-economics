import csv

stl_city_zips = [
    '63101','63102','63103','63104','63106','63107','63108','63109',
    '63110','63111','63112','63113','63115','63116','63118','63120',
    '63139','63147'
]

neighborhoods = {
    '63101': 'Downtown',
    '63102': 'Downtown East',
    '63103': 'Midtown/CORTEX',
    '63104': 'Lafayette Sq/Soulard',
    '63106': 'Old North/JeffVanderLou',
    '63107': 'Near North',
    '63108': 'Central West End',
    '63109': 'St. Louis Hills',
    '63110': 'Tower Grove South',
    '63111': 'Carondelet/Patch',
    '63112': 'Skinker-DeBaliviere',
    '63113': 'The Ville/Vandeventer',
    '63115': 'North City',
    '63116': 'Dutchtown/Gravois Pk',
    '63118': 'Benton Park',
    '63120': 'NW North City',
    '63139': 'Lindenwood Park',
    '63147': 'Near North Riverfront',
}

with open(r'C:\Users\sebas\claudeprojects\zhvi_zip.csv', 'r') as f:
    reader = csv.reader(f)
    header = next(reader)

    results = []
    for row in reader:
        zipcode = row[2]
        if zipcode in stl_city_zips:
            def get_val(date_str):
                if date_str in header:
                    idx = header.index(date_str)
                    if row[idx]:
                        return float(row[idx])
                return None

            v2015 = get_val('2015-01-31')
            v2020 = get_val('2020-01-31')
            v2024 = get_val('2024-01-31')
            v2025 = get_val('2025-12-31')

            chg_5yr = ((v2025 - v2020) / v2020 * 100) if v2020 and v2025 else None
            chg_10yr = ((v2025 - v2015) / v2015 * 100) if v2015 and v2025 else None
            chg_1yr = ((v2025 - v2024) / v2024 * 100) if v2024 and v2025 else None
            abs_5yr = (v2025 - v2020) if v2020 and v2025 else None

            results.append((zipcode, v2025, v2020, chg_1yr, chg_5yr, chg_10yr, abs_5yr))

    # Sort by 5-year appreciation
    results.sort(key=lambda x: x[4] if x[4] is not None else -999, reverse=True)

    def fmt(v):
        if v is None: return '---'
        return "${:,.0f}".format(v)

    def fmtp(v):
        if v is None: return '---'
        return "{:+.1f}%".format(v)

    print("RANKED BY 5-YEAR APPRECIATION (2020 -> 2025)")
    print()
    print("{:<7} {:<22} {:>10} {:>10} {:>8} {:>8} {:>8} {:>10}".format(
        "Zip", "Neighborhood", "Current", "2020", "1yr", "5yr", "10yr", "5yr $"))
    print("-" * 90)
    for zipcode, curr, v2020, c1, c5, c10, a5 in results:
        print("{:<7} {:<22} {:>10} {:>10} {:>8} {:>8} {:>8} {:>10}".format(
            zipcode, neighborhoods.get(zipcode, ''), fmt(curr), fmt(v2020),
            fmtp(c1), fmtp(c5), fmtp(c10), fmt(a5)))
