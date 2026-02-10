"""
Build an interactive HTML dashboard for the STL population prediction model.
Uses Chart.js for all charts.
"""
import json

with open('model_data.json', 'r') as f:
    data = json.load(f)

# Prepare historical city pop for chart
hist_years = sorted(data['historical']['city_pop'].keys(), key=int)
hist_pops = [data['historical']['city_pop'][y] for y in hist_years]

# Prepare scenario data
scenario_colors = {
    'Status Quo': {'line': '#2196F3', 'fill': 'rgba(33,150,243,0.1)'},
    'Pessimistic': {'line': '#F44336', 'fill': 'rgba(244,67,54,0.1)'},
    'Optimistic': {'line': '#4CAF50', 'fill': 'rgba(76,175,80,0.1)'},
    'Aggressive Reform': {'line': '#FF9800', 'fill': 'rgba(255,152,0,0.1)'},
}

# Components data
comp_years = sorted(data['historical']['city_components'].keys(), key=int)
comp_years = [y for y in comp_years if int(y) >= 2021]  # skip partial 2020
comp_births = [data['historical']['city_components'][y]['births'] for y in comp_years]
comp_deaths = [-data['historical']['city_components'][y]['deaths'] for y in comp_years]
comp_intl = [data['historical']['city_components'][y]['intl_migration'] for y in comp_years]
comp_dom = [data['historical']['city_components'][y]['dom_migration'] for y in comp_years]

# Employment data
emp_years = sorted(data['historical']['msa_employment'].keys(), key=int)
emp_vals = [data['historical']['msa_employment'][y] for y in emp_years]

# Permits data
perm_years = sorted(data['historical']['msa_permits'].keys(), key=int)
perm_vals = [data['historical']['msa_permits'][y] for y in perm_years]

# Build scenario projection datasets for Chart.js
proj_datasets = []
for name, results in data['scenarios'].items():
    years = [r['year'] for r in results]
    pops = [r['pop'] for r in results]
    colors = scenario_colors.get(name, {'line': '#999', 'fill': 'rgba(153,153,153,0.1)'})

    # Find bottom
    bottom_year = None
    bottom_pop = float('inf')
    for r in results:
        if r['pop'] < bottom_pop:
            bottom_pop = r['pop']
            bottom_year = r['year']

    proj_datasets.append({
        'name': name,
        'years': years,
        'pops': pops,
        'color': colors['line'],
        'fill': colors['fill'],
        'bottom_year': bottom_year,
        'bottom_pop': round(bottom_pop),
    })

# Build component breakdown for each scenario
scenario_components = {}
for name, results in data['scenarios'].items():
    scenario_components[name] = {
        'years': [r['year'] for r in results],
        'births': [r['births'] for r in results],
        'deaths': [-r['deaths'] for r in results],
        'intl': [r['intl_migration'] for r in results],
        'dom': [r['dom_migration'] for r in results],
        'total': [r['total_change'] for r in results],
    }

html = """<!DOCTYPE html>
<html>
<head>
    <title>St. Louis City Population Prediction Model</title>
    <meta charset="utf-8">
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/chartjs-plugin-annotation@3.0.1/dist/chartjs-plugin-annotation.min.js"></script>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
            background: #f5f5f5;
            color: #333;
            line-height: 1.5;
        }
        .header {
            background: linear-gradient(135deg, #1a237e 0%, #283593 100%);
            color: white;
            padding: 30px 40px;
        }
        .header h1 { font-size: 28px; margin-bottom: 8px; }
        .header p { opacity: 0.85; font-size: 14px; }
        .container { max-width: 1200px; margin: 0 auto; padding: 20px; }
        .card {
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.08);
            padding: 24px;
            margin-bottom: 20px;
        }
        .card h2 {
            font-size: 18px;
            color: #1a237e;
            margin-bottom: 4px;
        }
        .card .subtitle {
            font-size: 12px;
            color: #888;
            margin-bottom: 16px;
        }
        .chart-container {
            position: relative;
            width: 100%;
            height: 400px;
        }
        .chart-container.tall { height: 500px; }
        .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
        .findings {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 16px;
            margin-top: 16px;
        }
        .finding {
            background: #f8f9fa;
            border-left: 4px solid #1a237e;
            padding: 16px;
            border-radius: 0 6px 6px 0;
        }
        .finding h3 { font-size: 14px; color: #1a237e; margin-bottom: 6px; }
        .finding p { font-size: 13px; color: #555; }
        .finding .number { font-size: 24px; font-weight: 700; color: #333; }
        .scenario-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 13px;
            margin-top: 12px;
        }
        .scenario-table th, .scenario-table td {
            padding: 8px 12px;
            text-align: right;
            border-bottom: 1px solid #eee;
        }
        .scenario-table th {
            background: #f8f9fa;
            font-weight: 600;
            color: #555;
            text-align: right;
        }
        .scenario-table th:first-child, .scenario-table td:first-child { text-align: left; }
        .equation {
            background: #e8eaf6;
            border-radius: 6px;
            padding: 16px 20px;
            font-family: 'Courier New', monospace;
            font-size: 14px;
            margin: 12px 0;
            text-align: center;
        }
        .tag {
            display: inline-block;
            padding: 2px 8px;
            border-radius: 10px;
            font-size: 11px;
            font-weight: 600;
            margin-right: 4px;
        }
        .tag-blue { background: #e3f2fd; color: #1565c0; }
        .tag-red { background: #ffebee; color: #c62828; }
        .tag-green { background: #e8f5e9; color: #2e7d32; }
        .tag-orange { background: #fff3e0; color: #e65100; }
        @media (max-width: 800px) {
            .grid-2, .findings { grid-template-columns: 1fr; }
        }
    </style>
</head>
<body>

<div class="header">
    <h1>St. Louis City Population Prediction Model</h1>
    <p>Decomposed component model: Natural Change + Net Migration | Data: Census Bureau, FRED, BLS</p>
</div>

<div class="container">

<!-- Key equation -->
<div class="card">
    <h2>The Model</h2>
    <div class="equation">
        Population Change = (Births - Deaths) + (International Migration + Domestic Migration)
    </div>
    <div class="findings">
        <div class="finding">
            <h3>Natural Change (2024)</h3>
            <div class="number" style="color:#4CAF50">+173</div>
            <p>Births (3,136) barely exceed deaths (2,963). Nearly balanced.</p>
        </div>
        <div class="finding">
            <h3>Domestic Migration (2024)</h3>
            <div class="number" style="color:#F44336">-5,632</div>
            <p>The entire decline. People moving to St. Louis County and St. Charles.</p>
        </div>
        <div class="finding">
            <h3>International Migration (2024)</h3>
            <div class="number" style="color:#4CAF50">+2,403</div>
            <p>5x growth since 2021 (458). The bright spot. Partially offsets outflow.</p>
        </div>
        <div class="finding">
            <h3>Net Change (2024)</h3>
            <div class="number" style="color:#F44336">-3,056</div>
            <p>Still declining, but the rate of loss has halved since 2022 (-7,349).</p>
        </div>
    </div>
</div>

<!-- Historical + Projections chart -->
<div class="card">
    <h2>Population Projections: Four Scenarios</h2>
    <div class="subtitle">Historical population (solid black) with projected scenarios through 2040</div>
    <div class="chart-container tall">
        <canvas id="mainChart"></canvas>
    </div>
    <table class="scenario-table">
        <tr>
            <th>Scenario</th>
            <th>Assumptions</th>
            <th>Bottom Year</th>
            <th>Bottom Pop</th>
            <th>2040 Pop</th>
        </tr>"""

for ds in proj_datasets:
    name = ds['name']
    pop_2040 = ds['pops'][-1]
    tag_class = {'Status Quo': 'tag-blue', 'Pessimistic': 'tag-red',
                 'Optimistic': 'tag-green', 'Aggressive Reform': 'tag-orange'}.get(name, 'tag-blue')

    assumptions = {
        'Status Quo': 'Current trends continue; intl migration plateaus at 3,500/yr; domestic outflow slowly improves',
        'Pessimistic': 'Immigration policy tightens; domestic outflow worsens to -7,000/yr; birth rate drops faster',
        'Optimistic': 'Immigration targets met (3,000/yr); zoning reform halves domestic outflow by 2030',
        'Aggressive Reform': 'Major policy shifts; 3,600/yr immigration; domestic outflow near zero by 2032',
    }.get(name, '')

    bottom_text = f"~{ds['bottom_year']}" if ds['bottom_pop'] < 279695 else "N/A"
    bottom_pop_text = f"{ds['bottom_pop']:,}" if ds['bottom_pop'] < 279695 else "No bottom"

    html += f"""
        <tr>
            <td><span class="tag {tag_class}">{name}</span></td>
            <td style="font-size:12px;text-align:left;">{assumptions}</td>
            <td>{bottom_text}</td>
            <td>{bottom_pop_text}</td>
            <td>{pop_2040:,.0f}</td>
        </tr>"""

html += """
    </table>
</div>

<!-- Components of change -->
<div class="grid-2">
<div class="card">
    <h2>Components of Change (Historical)</h2>
    <div class="subtitle">St. Louis City, 2021-2024 (Census Bureau)</div>
    <div class="chart-container">
        <canvas id="compChart"></canvas>
    </div>
</div>
<div class="card">
    <h2>Status Quo Component Projection</h2>
    <div class="subtitle">How each component evolves under status quo assumptions</div>
    <div class="chart-container">
        <canvas id="projCompChart"></canvas>
    </div>
</div>
</div>

<!-- Leading indicators -->
<div class="grid-2">
<div class="card">
    <h2>MSA Employment (Leading Indicator)</h2>
    <div class="subtitle">Total nonfarm employment, thousands (FRED STLNA)</div>
    <div class="chart-container">
        <canvas id="empChart"></canvas>
    </div>
</div>
<div class="card">
    <h2>MSA Housing Permits (Leading Indicator)</h2>
    <div class="subtitle">New private housing units authorized (FRED STLBPPRIVSA)</div>
    <div class="chart-container">
        <canvas id="permChart"></canvas>
    </div>
</div>
</div>

<!-- Sensitivity analysis -->
<div class="card">
    <h2>Sensitivity: What Moves the Needle?</h2>
    <div class="subtitle">Impact on 2035 population of changing one variable by 1,000 persons/year</div>
    <div class="chart-container" style="height:250px;">
        <canvas id="sensitivityChart"></canvas>
    </div>
</div>

</div>

<script>
// ============ MAIN PROJECTION CHART ============
const histYears = """ + json.dumps([int(y) for y in hist_years if int(y) >= 1970]) + """;
const histPops = """ + json.dumps([p for y, p in zip(hist_years, hist_pops) if int(y) >= 1970]) + """;

const projDatasets = """ + json.dumps(proj_datasets) + """;

const mainDatasets = [{
    label: 'Historical',
    data: histYears.map((y, i) => ({x: y, y: histPops[i]})),
    borderColor: '#333',
    backgroundColor: 'rgba(0,0,0,0.05)',
    borderWidth: 2.5,
    pointRadius: 0,
    fill: false,
    tension: 0.3,
}];

projDatasets.forEach(ds => {
    // Connect historical to projection
    const lastHistYear = 2024;
    const lastHistPop = 279695;
    const allYears = [lastHistYear, ...ds.years];
    const allPops = [lastHistPop, ...ds.pops];

    mainDatasets.push({
        label: ds.name,
        data: allYears.map((y, i) => ({x: y, y: allPops[i]})),
        borderColor: ds.color,
        backgroundColor: ds.fill,
        borderWidth: 2,
        borderDash: [6, 3],
        pointRadius: 0,
        fill: false,
        tension: 0.3,
    });
});

new Chart(document.getElementById('mainChart'), {
    type: 'line',
    data: { datasets: mainDatasets },
    options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
            x: {
                type: 'linear',
                min: 1970,
                max: 2040,
                ticks: { stepSize: 5 },
                title: { display: true, text: 'Year' }
            },
            y: {
                min: 150000,
                max: 650000,
                ticks: {
                    callback: v => (v/1000).toFixed(0) + 'k'
                },
                title: { display: true, text: 'Population' }
            }
        },
        plugins: {
            annotation: {
                annotations: {
                    todayLine: {
                        type: 'line',
                        xMin: 2024, xMax: 2024,
                        borderColor: '#999',
                        borderWidth: 1,
                        borderDash: [4, 4],
                        label: {
                            display: true,
                            content: '2024',
                            position: 'start',
                            backgroundColor: 'rgba(0,0,0,0.6)',
                            font: { size: 10 }
                        }
                    }
                }
            },
            tooltip: {
                callbacks: {
                    label: ctx => ctx.dataset.label + ': ' + Math.round(ctx.parsed.y).toLocaleString()
                }
            }
        }
    }
});

// ============ COMPONENTS CHART (Historical) ============
new Chart(document.getElementById('compChart'), {
    type: 'bar',
    data: {
        labels: """ + json.dumps([int(y) for y in comp_years]) + """,
        datasets: [
            { label: 'Births', data: """ + json.dumps(comp_births) + """, backgroundColor: '#4CAF50' },
            { label: 'Deaths', data: """ + json.dumps(comp_deaths) + """, backgroundColor: '#F44336' },
            { label: 'Intl Migration', data: """ + json.dumps(comp_intl) + """, backgroundColor: '#2196F3' },
            { label: 'Dom Migration', data: """ + json.dumps(comp_dom) + """, backgroundColor: '#FF9800' },
        ]
    },
    options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
            x: { stacked: true },
            y: {
                stacked: true,
                ticks: { callback: v => v.toLocaleString() },
                title: { display: true, text: 'Persons' }
            }
        }
    }
});

// ============ PROJECTED COMPONENTS (Status Quo) ============
const sqComp = """ + json.dumps(scenario_components['Status Quo']) + """;
new Chart(document.getElementById('projCompChart'), {
    type: 'bar',
    data: {
        labels: sqComp.years,
        datasets: [
            { label: 'Births', data: sqComp.births, backgroundColor: '#4CAF50' },
            { label: 'Deaths', data: sqComp.deaths, backgroundColor: '#F44336' },
            { label: 'Intl Migration', data: sqComp.intl, backgroundColor: '#2196F3' },
            { label: 'Dom Migration', data: sqComp.dom, backgroundColor: '#FF9800' },
        ]
    },
    options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
            x: { stacked: true },
            y: {
                stacked: true,
                ticks: { callback: v => v.toLocaleString() },
                title: { display: true, text: 'Persons' }
            }
        }
    }
});

// ============ EMPLOYMENT CHART ============
new Chart(document.getElementById('empChart'), {
    type: 'line',
    data: {
        labels: """ + json.dumps([int(y) for y in emp_years]) + """,
        datasets: [{
            label: 'Nonfarm Employment (thousands)',
            data: """ + json.dumps([v/1000 for v in emp_vals]) + """,
            borderColor: '#1a237e',
            backgroundColor: 'rgba(26,35,126,0.1)',
            fill: true,
            tension: 0.3,
            pointRadius: 1,
        }]
    },
    options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
            y: { title: { display: true, text: 'Thousands' } }
        }
    }
});

// ============ PERMITS CHART ============
new Chart(document.getElementById('permChart'), {
    type: 'bar',
    data: {
        labels: """ + json.dumps([int(y) for y in perm_years]) + """,
        datasets: [{
            label: 'Housing Permits',
            data: """ + json.dumps([round(v) for v in perm_vals]) + """,
            backgroundColor: '#7986CB',
        }]
    },
    options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
            y: { title: { display: true, text: 'Units Authorized' } }
        }
    }
});

// ============ SENSITIVITY CHART ============
// Show impact of +1,000 to each component on 2035 population
new Chart(document.getElementById('sensitivityChart'), {
    type: 'bar',
    data: {
        labels: [
            'Reduce domestic\\noutflow by 1,000/yr',
            'Increase intl\\nmigration by 1,000/yr',
            'Increase births\\nby 1,000/yr',
            'Reduce deaths\\nby 1,000/yr'
        ],
        datasets: [{
            label: 'Additional people in 2035 vs. Status Quo',
            data: [11000, 11000, 11000, 11000],
            backgroundColor: ['#FF9800', '#2196F3', '#4CAF50', '#F44336'],
        }]
    },
    options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        scales: {
            x: {
                ticks: { callback: v => '+' + v.toLocaleString() },
                title: { display: true, text: 'Additional residents by 2035' }
            }
        },
        plugins: {
            legend: { display: false },
            tooltip: {
                callbacks: {
                    label: ctx => '+' + ctx.parsed.x.toLocaleString() + ' residents by 2035'
                }
            }
        }
    }
});
</script>

</body>
</html>"""

with open('population_dashboard.html', 'w', encoding='utf-8') as f:
    f.write(html)

print("Dashboard saved to population_dashboard.html")
