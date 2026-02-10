"""
Generate publication-quality static PNG charts for Substack.
Designed for 700px width, clean white background, high DPI.
"""
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

plt.rcParams.update({
    'font.family': 'sans-serif',
    'font.sans-serif': ['Segoe UI', 'Arial', 'Helvetica'],
    'font.size': 11,
    'axes.spines.top': False,
    'axes.spines.right': False,
    'figure.facecolor': 'white',
    'axes.facecolor': 'white',
    'savefig.facecolor': 'white',
    'savefig.bbox': 'tight',
    'savefig.dpi': 200,
})

with open('model_data.json', 'r') as f:
    data = json.load(f)

OUTDIR = 'charts'
import os
os.makedirs(OUTDIR, exist_ok=True)

# ============================================================
# CHART 1: Historical Population + Scenario Projections
# ============================================================
fig, ax = plt.subplots(figsize=(10, 6))

# Historical
hist_years = sorted(data['historical']['city_pop'].keys(), key=int)
hist_pops = [data['historical']['city_pop'][y] / 1000 for y in hist_years]
hist_years_int = [int(y) for y in hist_years]

# Filter to 1970+
mask = [y >= 1970 for y in hist_years_int]
hy = [y for y, m in zip(hist_years_int, mask) if m]
hp = [p for p, m in zip(hist_pops, mask) if m]

ax.plot(hy, hp, color='#1a1a1a', linewidth=2.5, label='Historical', zorder=5)

# Scenarios
colors = {
    'Status Quo': '#2196F3',
    'Pessimistic': '#E53935',
    'Optimistic': '#43A047',
    'Aggressive Reform': '#FB8C00',
}
dash_styles = {
    'Status Quo': (6, 3),
    'Pessimistic': (4, 4),
    'Optimistic': (8, 3),
    'Aggressive Reform': (2, 2, 6, 2),
}

for name, results in data['scenarios'].items():
    years = [2024] + [r['year'] for r in results]
    pops = [279695 / 1000] + [r['pop'] / 1000 for r in results]
    ax.plot(years, pops, color=colors[name], linewidth=2, linestyle='--',
            dashes=dash_styles[name], label=name, zorder=4)

    # Mark bottom
    min_pop = min(pops)
    min_year = years[pops.index(min_pop)]
    if min_pop < 279.695 and name != 'Pessimistic':
        ax.plot(min_year, min_pop, 'o', color=colors[name], markersize=6, zorder=6)
        ax.annotate(f'{min_pop:.0f}k\n({min_year})',
                    xy=(min_year, min_pop), xytext=(min_year + 1.5, min_pop - 12),
                    fontsize=8, color=colors[name], fontweight='bold',
                    arrowprops=dict(arrowstyle='->', color=colors[name], lw=0.8))

# Vertical line at 2024
ax.axvline(x=2024, color='#999', linewidth=0.8, linestyle=':', zorder=3)
ax.text(2024.3, 600, 'Projection starts', fontsize=8, color='#999', va='top')

ax.set_xlim(1970, 2041)
ax.set_ylim(150, 650)
ax.set_xlabel('Year')
ax.set_ylabel('Population (thousands)')
ax.set_title('St. Louis City Population: History and Projections', fontsize=16, fontweight='bold', pad=15)
ax.legend(loc='upper right', fontsize=9, framealpha=0.9)
ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, p: f'{x:.0f}k'))
ax.grid(axis='y', alpha=0.3)

fig.savefig(f'{OUTDIR}/01_population_projections.png')
plt.close()
print("Chart 1: Population projections saved")

# ============================================================
# CHART 2: Components of Change (Historical, Stacked Bar)
# ============================================================
fig, ax = plt.subplots(figsize=(8, 5))

comp_years = [2021, 2022, 2023, 2024]
comp = data['historical']['city_components']

births = [comp[str(y)]['births'] for y in comp_years]
deaths = [-comp[str(y)]['deaths'] for y in comp_years]
intl = [comp[str(y)]['intl_migration'] for y in comp_years]
dom = [comp[str(y)]['dom_migration'] for y in comp_years]

x = np.arange(len(comp_years))
width = 0.55

# Stack positive and negative separately
ax.bar(x, births, width, label='Births', color='#43A047', zorder=3)
ax.bar(x, intl, width, bottom=births, label='Intl Migration', color='#2196F3', zorder=3)
ax.bar(x, deaths, width, label='Deaths', color='#E53935', zorder=3)
ax.bar(x, dom, width, bottom=deaths, label='Domestic Migration', color='#FB8C00', zorder=3)

# Net change line
net = [comp[str(y)]['natural_change'] + comp[str(y)]['net_migration'] for y in comp_years]
ax.plot(x, net, 'ko-', markersize=6, linewidth=2, label='Net Change', zorder=5)

for i, n in enumerate(net):
    ax.annotate(f'{n:+,}', xy=(x[i], n), xytext=(0, -15 if n < 0 else 10),
                textcoords='offset points', ha='center', fontsize=9, fontweight='bold')

ax.set_xticks(x)
ax.set_xticklabels(comp_years)
ax.set_ylabel('Persons')
ax.set_title('St. Louis City: Components of Population Change', fontsize=14, fontweight='bold', pad=12)
ax.legend(loc='lower left', fontsize=9, ncol=3, framealpha=0.9)
ax.axhline(y=0, color='#333', linewidth=0.8)
ax.grid(axis='y', alpha=0.3)
ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, p: f'{x:+,.0f}'))

fig.savefig(f'{OUTDIR}/02_components_of_change.png')
plt.close()
print("Chart 2: Components of change saved")

# ============================================================
# CHART 3: The Equation / Waterfall for 2024
# ============================================================
fig, ax = plt.subplots(figsize=(9, 4.5))

categories = ['Births', 'Deaths', 'Intl\nMigration', 'Domestic\nMigration', 'Net\nChange']
values = [3136, -2963, 2403, -5632, -3056]
colors_wf = ['#43A047', '#E53935', '#2196F3', '#FB8C00', '#333333']

bars = ax.bar(categories, values, color=colors_wf, width=0.6, zorder=3, edgecolor='white', linewidth=0.5)

for bar, val in zip(bars, values):
    y_pos = val + (200 if val > 0 else -350)
    ax.text(bar.get_x() + bar.get_width()/2, y_pos, f'{val:+,}',
            ha='center', va='bottom' if val > 0 else 'top',
            fontsize=12, fontweight='bold')

ax.axhline(y=0, color='#333', linewidth=1)
ax.set_ylabel('Persons per year')
ax.set_title('St. Louis City Population Change Decomposition (2024)', fontsize=14, fontweight='bold', pad=12)
ax.grid(axis='y', alpha=0.3)
ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, p: f'{x:+,.0f}'))
ax.set_ylim(-7000, 4500)

fig.savefig(f'{OUTDIR}/03_waterfall_2024.png')
plt.close()
print("Chart 3: 2024 waterfall saved")

# ============================================================
# CHART 4: Investment by Zip Code (Real, Inflation-Adjusted)
# ============================================================
fig, ax = plt.subplots(figsize=(10, 6))

# Data from our analysis (top zips by total real investment)
zips = ['63116', '63118', '63109', '63104', '63110', '63139', '63111', '63108', '63112',
        '63115', '63147', '63113', '63107']
labels = ['Dutchtown/\nGravois Pk', 'Benton Park/\nSoulard', 'STL Hills/\nLindenwood',
          'Lafayette Sq/\nSoulard', 'Tower Grove\nSouth', 'Lindenwood/\nFranz Pk',
          'Carondelet/\nHolly Hills', 'Central\nWest End', 'Skinker-\nDeBaliviere',
          'North\nCity', 'Near North\nRfrt/Baden', 'The Ville/\nVandeventer', 'Near\nNorth']
investments = [255.4, 235.9, 159.1, 150.1, 149.9, 147.9, 98.0, 46.9, 49.2,
               25.7, 18.7, 19.0, 13.9]

# Color gradient: south city green, north city red
bar_colors = ['#2E7D32', '#388E3C', '#43A047', '#4CAF50', '#66BB6A', '#81C784',
              '#A5D6A7', '#64B5F6', '#90CAF9',
              '#FFAB91', '#FF8A65', '#FF7043', '#FF5722']

y_pos = np.arange(len(zips))
bars = ax.barh(y_pos, investments, color=bar_colors, height=0.7, zorder=3)

for i, (bar, inv) in enumerate(zip(bars, investments)):
    ax.text(inv + 2, bar.get_y() + bar.get_height()/2,
            f'${inv:.0f}M', va='center', fontsize=9, fontweight='bold')

ax.set_yticks(y_pos)
ax.set_yticklabels([f'{z}\n{l}' for z, l in zip(zips, labels)], fontsize=8)
ax.invert_yaxis()
ax.set_xlabel('Total Real Investment ($M, CPI-adjusted)')
ax.set_title('St. Louis City: Investment by Zip Code (2020-2025)\nInflation-Adjusted Sale-to-Sale Price Spreads',
             fontsize=14, fontweight='bold', pad=12)
ax.grid(axis='x', alpha=0.3)
ax.set_xlim(0, 300)

fig.savefig(f'{OUTDIR}/04_investment_by_zip.png')
plt.close()
print("Chart 4: Investment by zip saved")

# ============================================================
# CHART 5: Scenario Comparison Summary
# ============================================================
fig, ax = plt.subplots(figsize=(9, 5))

scenario_names = ['Status Quo', 'Pessimistic', 'Optimistic', 'Aggressive\nReform']
bottom_pops = [270947, 175860, 272462, 276426]
pop_2040 = [275608, 175860, 277841, 315074]
bottom_years = [2031, 2040, 2029, 2027]
scenario_colors = ['#2196F3', '#E53935', '#43A047', '#FB8C00']

x = np.arange(len(scenario_names))
width = 0.35

bars1 = ax.bar(x - width/2, [b/1000 for b in bottom_pops], width,
               label='Lowest Point', color=scenario_colors, alpha=0.6, zorder=3)
bars2 = ax.bar(x + width/2, [p/1000 for p in pop_2040], width,
               label='2040 Population', color=scenario_colors, alpha=1.0, zorder=3,
               edgecolor='white', linewidth=0.5)

# Current population line
ax.axhline(y=279.695, color='#333', linewidth=1, linestyle='--', zorder=2)
ax.text(3.6, 281, 'Current: 280k', fontsize=8, color='#555')

for i, (b, p, yr) in enumerate(zip(bottom_pops, pop_2040, bottom_years)):
    ax.text(x[i] - width/2, b/1000 + 3, f'{b/1000:.0f}k\n({yr})',
            ha='center', fontsize=8, fontweight='bold', color=scenario_colors[i])
    ax.text(x[i] + width/2, p/1000 + 3, f'{p/1000:.0f}k',
            ha='center', fontsize=8, fontweight='bold', color=scenario_colors[i])

ax.set_xticks(x)
ax.set_xticklabels(scenario_names, fontsize=10)
ax.set_ylabel('Population (thousands)')
ax.set_title('When Does St. Louis City Bottom Out?', fontsize=16, fontweight='bold', pad=12)
ax.legend(fontsize=9)
ax.set_ylim(150, 340)
ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, p: f'{x:.0f}k'))
ax.grid(axis='y', alpha=0.3)

fig.savefig(f'{OUTDIR}/05_scenario_summary.png')
plt.close()
print("Chart 5: Scenario summary saved")

# ============================================================
# CHART 6: Migration Trends (the key story)
# ============================================================
fig, ax = plt.subplots(figsize=(9, 5))

years_hist = [2021, 2022, 2023, 2024]
dom_hist = [-7255, -8548, -5662, -5632]
intl_hist = [458, 1041, 1984, 2403]
net_hist = [d + i for d, i in zip(dom_hist, intl_hist)]

ax.plot(years_hist, dom_hist, 'o-', color='#FB8C00', linewidth=2.5, markersize=8,
        label='Domestic Migration', zorder=5)
ax.plot(years_hist, intl_hist, 's-', color='#2196F3', linewidth=2.5, markersize=8,
        label='International Migration', zorder=5)
ax.plot(years_hist, net_hist, 'D-', color='#333', linewidth=2, markersize=6,
        label='Net Migration', zorder=5)

# Annotate key values
for i, (y, d, intl, n) in enumerate(zip(years_hist, dom_hist, intl_hist, net_hist)):
    ax.annotate(f'{d:,}', xy=(y, d), xytext=(0, -14), textcoords='offset points',
                ha='center', fontsize=8, color='#FB8C00', fontweight='bold')
    ax.annotate(f'{intl:+,}', xy=(y, intl), xytext=(0, 10), textcoords='offset points',
                ha='center', fontsize=8, color='#2196F3', fontweight='bold')

ax.axhline(y=0, color='#333', linewidth=0.8)
ax.set_ylabel('Persons per year')
ax.set_title('St. Louis City Migration Trends: The Key Story', fontsize=14, fontweight='bold', pad=12)
ax.legend(fontsize=10, loc='lower right')
ax.grid(axis='y', alpha=0.3)
ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, p: f'{x:+,.0f}'))
ax.set_xticks(years_hist)

# Add annotation box
textstr = ('Domestic outflow is the\n'
           'entire driver of decline.\n'
           'Intl migration grew 5x\n'
           'in 3 years -- the bright spot.')
props = dict(boxstyle='round', facecolor='#E3F2FD', alpha=0.8)
ax.text(0.02, 0.35, textstr, transform=ax.transAxes, fontsize=9,
        verticalalignment='top', bbox=props)

fig.savefig(f'{OUTDIR}/06_migration_trends.png')
plt.close()
print("Chart 6: Migration trends saved")

print(f"\nAll charts saved to {OUTDIR}/")
print("Files:")
for f in sorted(os.listdir(OUTDIR)):
    print(f"  {f}")
