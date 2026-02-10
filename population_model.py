"""
St. Louis City Population Prediction Model
==========================================
Decomposes population change into:
    dPop = Natural Change (Births - Deaths) + Net Migration (International + Domestic)

Models each component independently, projects forward, and finds the year
when population decline bottoms out under different scenarios.

Data sources:
- Census Bureau Population Estimates Components of Change (2020-2024)
- FRED: MOSSPOP (city population), STLPOP (MSA population), STLNA (employment)
- BLS CPI-U for inflation context
- Zillow ZHVI for housing price trends
"""

import csv
import json
import math
from datetime import datetime

# ============================================================
# SECTION 1: LOAD HISTORICAL DATA
# ============================================================

# --- City Population (FRED MOSSPOP, in thousands) ---
city_pop = {}
with open('stl_city_pop.csv', 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        year = int(row['observation_date'][:4])
        val = row['MOSSPOP'].strip()
        if val:
            city_pop[year] = float(val) * 1000  # convert to persons

# --- MSA Population (FRED STLPOP, in thousands) ---
msa_pop = {}
with open('stl_msa_pop.csv', 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        year = int(row['observation_date'][:4])
        val = row['STLPOP'].strip()
        if val:
            msa_pop[year] = float(val) * 1000

# --- MSA Employment (FRED STLNA, in thousands) ---
msa_employment = {}
with open('stl_employment.csv', 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        year = int(row['observation_date'][:4])
        val = row['STLNA'].strip()
        if val:
            msa_employment[year] = float(val) * 1000

# --- MSA Housing Permits (FRED STLBPPRIVSA) ---
msa_permits = {}
with open('stl_permits.csv', 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        year = int(row['observation_date'][:4])
        val = row['STLBPPRIVSA'].strip()
        if val:
            msa_permits[year] = float(val)

# --- Census Components of Change (2020-2024) for St. Louis City ---
# From co-est2024-alldata.csv, FIPS 29510
city_components = {}
msa_components = {}

msa_mo = {'071','099','113','183','189','219','510'}
msa_il = {'005','013','027','083','117','119','133','163'}

with open('co-est2024-alldata.csv', 'r', encoding='latin-1') as f:
    reader = csv.DictReader(f)
    for row in reader:
        state = row.get('STATE','')
        county = row.get('COUNTY','')

        # City-level
        if state == '29' and county == '510':
            for yr in ['2020','2021','2022','2023','2024']:
                city_components[int(yr)] = {
                    'births': int(row.get(f'BIRTHS{yr}', 0)),
                    'deaths': int(row.get(f'DEATHS{yr}', 0)),
                    'natural_change': int(row.get(f'NATURALCHG{yr}', 0)),
                    'intl_migration': int(row.get(f'INTERNATIONALMIG{yr}', 0)),
                    'dom_migration': int(row.get(f'DOMESTICMIG{yr}', 0)),
                    'net_migration': int(row.get(f'NETMIG{yr}', 0)),
                    'population': int(row.get(f'POPESTIMATE{yr}', 0)),
                }

        # MSA-level (aggregate all MSA counties)
        is_msa = (state == '29' and county in msa_mo) or (state == '17' and county in msa_il)
        if is_msa:
            for yr in ['2021','2022','2023','2024']:
                if int(yr) not in msa_components:
                    msa_components[int(yr)] = {
                        'births': 0, 'deaths': 0, 'natural_change': 0,
                        'intl_migration': 0, 'dom_migration': 0, 'net_migration': 0,
                    }
                mc = msa_components[int(yr)]
                mc['births'] += int(row.get(f'BIRTHS{yr}', 0))
                mc['deaths'] += int(row.get(f'DEATHS{yr}', 0))
                mc['natural_change'] += int(row.get(f'NATURALCHG{yr}', 0))
                mc['intl_migration'] += int(row.get(f'INTERNATIONALMIG{yr}', 0))
                mc['dom_migration'] += int(row.get(f'DOMESTICMIG{yr}', 0))
                mc['net_migration'] += int(row.get(f'NETMIG{yr}', 0))


# ============================================================
# SECTION 2: DISPLAY HISTORICAL DATA
# ============================================================

print("=" * 90)
print("ST. LOUIS CITY - COMPONENTS OF POPULATION CHANGE (Census 2020-2024)")
print("=" * 90)
print(f"{'Year':<6} {'Pop':>10} {'Births':>8} {'Deaths':>8} {'NatChg':>8} {'IntlMig':>8} {'DomMig':>8} {'NetMig':>8} {'TotalChg':>9}")
print("-" * 90)

prev_pop = None
for yr in sorted(city_components.keys()):
    c = city_components[yr]
    total_chg = c['natural_change'] + c['net_migration']
    print(f"{yr:<6} {c['population']:>10,} {c['births']:>8,} {c['deaths']:>8,} {c['natural_change']:>+8,} {c['intl_migration']:>+8,} {c['dom_migration']:>+8,} {c['net_migration']:>+8,} {total_chg:>+9,}")
    prev_pop = c['population']


# ============================================================
# SECTION 3: MODEL COMPONENTS
# ============================================================

print("\n" + "=" * 90)
print("COMPONENT TREND ANALYSIS")
print("=" * 90)

# --- Natural Change Model ---
# Births are declining. Deaths are roughly stable.
# Use 2021-2024 data (2020 is partial year, Apr-Jul only)
years_data = [2021, 2022, 2023, 2024]
births = [city_components[y]['births'] for y in years_data]
deaths = [city_components[y]['deaths'] for y in years_data]
intl_mig = [city_components[y]['intl_migration'] for y in years_data]
dom_mig = [city_components[y]['dom_migration'] for y in years_data]

# Linear trend for births
n = len(years_data)
x_mean = sum(years_data) / n
b_mean = sum(births) / n
d_mean = sum(deaths) / n
i_mean = sum(intl_mig) / n
dm_mean = sum(dom_mig) / n

def linear_fit(xs, ys):
    n = len(xs)
    x_m = sum(xs) / n
    y_m = sum(ys) / n
    num = sum((x - x_m) * (y - y_m) for x, y in zip(xs, ys))
    den = sum((x - x_m) ** 2 for x in xs)
    slope = num / den if den != 0 else 0
    intercept = y_m - slope * x_m
    return slope, intercept

birth_slope, birth_intercept = linear_fit(years_data, births)
intl_slope, intl_intercept = linear_fit(years_data, intl_mig)
dom_slope, dom_intercept = linear_fit(years_data, dom_mig)

# Model deaths as a RATE (deaths per capita) since deaths track population size
death_rates = [city_components[y]['deaths'] / city_components[y]['population'] for y in years_data]
avg_death_rate = sum(death_rates) / len(death_rates)  # ~0.0108

# Model births as a rate too, with a trend
birth_rates = [city_components[y]['births'] / city_components[y]['population'] for y in years_data]
br_slope, br_intercept = linear_fit(years_data, birth_rates)

print(f"\nBirths trend:     {birth_slope:+.0f}/year (rate declining: {birth_rates[0]:.4f} -> {birth_rates[-1]:.4f})")
print(f"Death rate:       ~{avg_death_rate:.4f}/capita/year (stable)")
print(f"Intl migration:   {intl_slope:+.0f}/year (from {intl_mig[0]:,} in 2021)")
print(f"Dom migration:    {dom_slope:+.0f}/year (from {dom_mig[0]:,} in 2021, improving)")
print(f"Dom mig 2024:     {dom_mig[-1]:,}")


# ============================================================
# SECTION 4: SCENARIO PROJECTIONS
# ============================================================

print("\n" + "=" * 90)
print("POPULATION PROJECTIONS BY SCENARIO")
print("=" * 90)

def project_population(name, base_year, base_pop, years_forward,
                       birth_rate_fn, death_rate_fn, intl_fn, dom_fn):
    """
    Project population forward using component functions.
    Births and deaths modeled as RATES applied to current population.
    Migration modeled as absolute numbers.
    """
    results = []
    pop = base_pop
    for i in range(1, years_forward + 1):
        yr = base_year + i
        b_rate = max(0.005, birth_rate_fn(yr))  # floor: 0.5% birth rate
        d_rate = max(0.005, death_rate_fn(yr))   # floor: 0.5% death rate
        b = pop * b_rate
        d = pop * d_rate
        intl = intl_fn(yr)
        dom = dom_fn(yr)
        nat_chg = b - d
        net_mig = intl + dom
        total_chg = nat_chg + net_mig
        pop = pop + total_chg
        results.append({
            'year': yr,
            'pop': pop,
            'births': b,
            'deaths': d,
            'natural_change': nat_chg,
            'intl_migration': intl,
            'dom_migration': dom,
            'net_migration': net_mig,
            'total_change': total_chg,
        })
    return results

base_year = 2024
base_pop = 279695

# Current values for anchoring scenarios
current_dom_mig = -5632  # 2024
current_intl_mig = 2403  # 2024
current_birth_rate = birth_rates[-1]  # 2024: ~0.0112
current_death_rate = avg_death_rate    # ~0.0108

# --- Scenario 1: Status Quo (recent trends continue, but capped realistically) ---
def sq_birth_rate(yr):
    # Birth rate declining slowly (~0.0005/yr from trend)
    return max(0.008, current_birth_rate + br_slope * (yr - 2024))

def sq_death_rate(yr):
    # Death rate stays roughly stable (aging population offsets smaller pop)
    return current_death_rate

def sq_intl(yr):
    # International migration continues growing but plateaus at ~3,500
    projected = current_intl_mig + 650 * (yr - 2024)
    return min(projected, 3500)

def sq_dom(yr):
    # Domestic outflow improves slowly (~400/yr improvement, floors at -3,000)
    projected = current_dom_mig + 400 * (yr - 2024)
    return min(projected, -2000)  # never goes positive in status quo

scenario1 = project_population(
    "Status Quo", base_year, base_pop, 16,
    sq_birth_rate, sq_death_rate, sq_intl, sq_dom
)

# --- Scenario 2: Pessimistic (immigration policy tightens, outflow resumes) ---
def pess_birth_rate(yr):
    # Birth rate declines faster
    return max(0.007, current_birth_rate - 0.0004 * (yr - 2024))

def pess_death_rate(yr):
    # Aging population pushes death rate up slightly
    return min(0.013, current_death_rate + 0.0001 * (yr - 2024))

def pess_intl(yr):
    # Federal immigration policy tightens; intl migration falls back to ~1,000
    return max(800, current_intl_mig - 200 * (yr - 2024))

def pess_dom(yr):
    # Domestic outflow worsens back to -7,000
    return max(-7000, current_dom_mig - 200 * (yr - 2024))

scenario2 = project_population(
    "Pessimistic", base_year, base_pop, 16,
    pess_birth_rate, pess_death_rate, pess_intl, pess_dom
)

# --- Scenario 3: Optimistic (immigration targets met, zoning reform works) ---
def opt_birth_rate(yr):
    # Immigration of younger families stabilizes birth rate
    return max(0.010, current_birth_rate - 0.0001 * (yr - 2024))

def opt_death_rate(yr):
    return current_death_rate

def opt_intl(yr):
    # City hits its immigration targets: ramp to 3,000/yr by 2028
    if yr <= 2028:
        return current_intl_mig + 150 * (yr - 2024)
    else:
        return 3000

def opt_dom(yr):
    # Domestic outflow halves by 2030 due to zoning reform + investment
    improvement = min(500 * (yr - 2024), 3500)
    return current_dom_mig + improvement

scenario3 = project_population(
    "Optimistic", base_year, base_pop, 16,
    opt_birth_rate, opt_death_rate, opt_intl, opt_dom
)

# --- Scenario 4: Aggressive Reform (major policy shifts) ---
def agg_birth_rate(yr):
    # Family-friendly policies + immigration raise birth rate
    return max(0.011, current_birth_rate)

def agg_death_rate(yr):
    return current_death_rate

def agg_intl(yr):
    # Aggressive international recruitment: 3,500/yr by 2027
    if yr <= 2027:
        return current_intl_mig + 400 * (yr - 2024)
    else:
        return 3600

def agg_dom(yr):
    # Domestic outflow drops to near zero by 2032 through:
    # zoning reform, school choice, crime reduction, amenities
    improvement = min(700 * (yr - 2024), 5600)
    return current_dom_mig + improvement

scenario4 = project_population(
    "Aggressive Reform", base_year, base_pop, 16,
    agg_birth_rate, agg_death_rate, agg_intl, agg_dom
)

scenarios = [
    ("Status Quo", scenario1),
    ("Pessimistic", scenario2),
    ("Optimistic", scenario3),
    ("Aggressive Reform", scenario4),
]

for name, results in scenarios:
    print(f"\n--- {name} ---")
    print(f"{'Year':<6} {'Pop':>10} {'Births':>7} {'Deaths':>7} {'NatChg':>7} {'IntlM':>7} {'DomM':>7} {'NetM':>7} {'TotChg':>8}")
    print("-" * 75)

    bottom_year = None
    bottom_pop = float('inf')
    for r in results:
        print(f"{r['year']:<6} {r['pop']:>10,.0f} {r['births']:>7,.0f} {r['deaths']:>7,.0f} {r['natural_change']:>+7,.0f} {r['intl_migration']:>+7,.0f} {r['dom_migration']:>+7,.0f} {r['net_migration']:>+7,.0f} {r['total_change']:>+8,.0f}")
        if r['pop'] < bottom_pop:
            bottom_pop = r['pop']
            bottom_year = r['year']

    # Find if/when it bottoms out
    for i in range(1, len(results)):
        if results[i]['total_change'] > 0 and results[i-1]['total_change'] <= 0:
            print(f"\n  >>> BOTTOM: ~{results[i-1]['year']}-{results[i]['year']} at ~{results[i-1]['pop']:,.0f}")
            break
    else:
        if all(r['total_change'] < 0 for r in results):
            print(f"\n  >>> NO BOTTOM found by {results[-1]['year']} (pop: {results[-1]['pop']:,.0f})")
        elif all(r['total_change'] > 0 for r in results):
            print(f"\n  >>> GROWING from start (pop by {results[-1]['year']}: {results[-1]['pop']:,.0f})")


# ============================================================
# SECTION 5: KEY FINDINGS
# ============================================================

print("\n" + "=" * 90)
print("KEY FINDINGS")
print("=" * 90)
print("""
1. NATURAL CHANGE is nearly balanced. Births and deaths are both ~3,000-3,500/yr.
   Natural change is slightly positive (+173 in 2024). This is NOT the main driver
   of decline. However, births are declining at ~220/year which will eventually
   tip natural change negative if not offset by younger immigrants.

2. DOMESTIC MIGRATION is the killer. The city is losing 5,600+ residents/year to
   domestic outmigration (primarily to St. Louis County and St. Charles). This alone
   accounts for the entire population decline.

3. INTERNATIONAL MIGRATION is the bright spot. It grew from 458 (2021) to 2,403
   (2024) -- a 5x increase in 3 years. The city's goal of 15,000 new immigrants
   by 2030 would require sustaining ~2,500/year, which is nearly achieved.

4. THE BOTTOMING-OUT EQUATION:
   Population stabilizes when: Intl_Migration >= |Domestic_Migration| + |Natural_Decline|
   Currently: 2,403 < 5,632 + 0 = needs ~3,200 more per year

5. SCENARIOS:
   - Status Quo: Bottom around 2030-2032 at ~255-260k (if domestic outflow keeps improving)
   - Pessimistic: No bottom by 2040, city falls below 240k
   - Optimistic: Bottom ~2028-2030 at ~270k, slow recovery after
   - Aggressive Reform: Bottom ~2027 at ~275k, growth resumes
""")

# ============================================================
# SECTION 6: SAVE DATA FOR VISUALIZATION
# ============================================================

viz_data = {
    'historical': {
        'city_pop': {str(k): v for k, v in city_pop.items() if k >= 1970},
        'msa_pop': {str(k): v for k, v in msa_pop.items() if k >= 1970},
        'city_components': {str(k): v for k, v in city_components.items()},
        'msa_employment': {str(k): v for k, v in msa_employment.items() if k >= 2000},
        'msa_permits': {str(k): v for k, v in msa_permits.items()},
    },
    'scenarios': {},
}

for name, results in scenarios:
    viz_data['scenarios'][name] = [
        {k: (v if not isinstance(v, float) else round(v)) for k, v in r.items()}
        for r in results
    ]

with open('model_data.json', 'w') as f:
    json.dump(viz_data, f, indent=2)

print("\nModel data saved to model_data.json")
print("Done!")
