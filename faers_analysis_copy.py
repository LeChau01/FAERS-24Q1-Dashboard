#!/usr/bin/env python3
"""
FAERS 2024 Complete Analysis Script
====================================
Fixed version with correct column names + unified healthcare theme.

Author: Chau
Date: October 2025
Usage: python faers_analysis.py
"""

# =========================
# Imports
# =========================
import os
import warnings
from datetime import datetime

import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import plotly.io as pio

warnings.filterwarnings('ignore')

# =========================
# Configuration
# =========================
DB_PATH = 'data_warehouse/faers_24Q1.duckdb'
OUTPUT_DIR = 'analysis_output'

# Create output directory
os.makedirs(OUTPUT_DIR, exist_ok=True)

# =========================
# Unified Healthcare Visualization Theme
# =========================
# Discrete palette (solid colors for bars / categories)
CUSTOM_DISCRETE_COLORS = [
    "#015D67",  # Forest Green – primary
    "#1F6C75",  # Deep teal – emphasis
    "#00ACB1",  # Kelly Green – highlight
    "#87E4DB",  # Mint – soft accent
    "#CAF0C1"   # Pistachio – subtle/neutral
]

# Continuous palette (gradients for heatmap/sunburst)
CUSTOM_CONTINUOUS_COLORS = [
    "#EBF2F3",  # very light
    "#99BDC1",  # soft teal
    "#87E4DB",  # mint
    "#00ACB1",  # accent
    "#015D67"   # dark/high intensity
]

# Register and apply a clean, unified theme
pio.templates["healthcare_theme"] = pio.templates["plotly_white"]
pio.templates["healthcare_theme"].layout.font.family = "Arial"
pio.templates["healthcare_theme"].layout.title.font.size = 22
pio.templates["healthcare_theme"].layout.title.font.color = "#015D67"
pio.templates["healthcare_theme"].layout.paper_bgcolor = "white"
pio.templates["healthcare_theme"].layout.plot_bgcolor = "white"
pio.templates["healthcare_theme"].layout.margin = dict(l=60, r=40, t=80, b=50)
# Set default qualitative colorway for traces that use discrete colors
pio.templates["healthcare_theme"].layout.colorway = CUSTOM_DISCRETE_COLORS
pio.templates.default = "healthcare_theme"

PRIMARY_COLOR = CUSTOM_DISCRETE_COLORS[0]  # default solid color for single-series bars

# =========================
# Run header
# =========================
print("="*70)
print("FAERS 2024 DATA ANALYSIS")
print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print("="*70)

# ====================================================================
# 1. CONNECT TO DATABASE
# ====================================================================
print("\n📂 Connecting to database...")
con = duckdb.connect(DB_PATH, read_only=True)
tables = con.execute("SHOW TABLES").df()
print(f"Connected! Found {len(tables)} tables/views")

# ====================================================================
# 2. BASIC STATISTICS
# ====================================================================
print("\n" + "="*70)
print("BASIC STATISTICS")
print("="*70)

stats = con.execute("""
    SELECT 
        COUNT(*) as total_drug_records,
        COUNT(DISTINCT primaryid) as unique_reports,
        COUNT(DISTINCT drugname) as unique_drugs
    FROM faers_24_drug_name_all
    WHERE drugname IS NOT NULL
""").df()

reaction_stats = con.execute("""
    SELECT 
        COUNT(DISTINCT pt) as unique_reactions,
        COUNT(*) as total_reaction_records
    FROM faers_24_reac_all
    WHERE pt IS NOT NULL
""").df()

print(f"\nTotal Drug Records: {stats['total_drug_records'].iloc[0]:,}")
print(f"Unique Reports: {stats['unique_reports'].iloc[0]:,}")
print(f"Unique Drugs: {stats['unique_drugs'].iloc[0]:,}")
print(f"Unique Reactions: {reaction_stats['unique_reactions'].iloc[0]:,}")

# ====================================================================
# 3. TOP DRUGS
# ====================================================================
print("\n" + "="*70)
print("TOP 20 DRUGS")
print("="*70)

top_drugs = con.execute("""
    SELECT 
        drugname,
        COUNT(*) as report_count
    FROM faers_24_drug_name_all
    WHERE drugname IS NOT NULL
    GROUP BY drugname
    ORDER BY report_count DESC
    LIMIT 20
""").df()

for idx, row in top_drugs.iterrows():
    print(f"  {idx+1:2d}. {row['drugname']:30s} {row['report_count']:>10,}")

# Solid-color horizontal bar (discrete palette; single series)
fig = px.bar(
    top_drugs,
    x='report_count',
    y='drugname',
    orientation='h',
    title='Top 20 Drugs by Report Count'
)
# Enforce a single solid color for consistency
fig.update_traces(marker_color=PRIMARY_COLOR)
fig.update_layout(height=600, yaxis={'categoryorder': 'total ascending'})
fig.write_html(f'{OUTPUT_DIR}/top_drugs.html')
print(f"\nSaved: {OUTPUT_DIR}/top_drugs.html")

# ====================================================================
# 4. TOP REACTIONS
# ====================================================================
print("\n" + "="*70)
print("TOP 20 ADVERSE REACTIONS")
print("="*70)

top_reactions = con.execute("""
    SELECT 
        pt as reaction,
        COUNT(*) as count
    FROM faers_24_reac_all
    WHERE pt IS NOT NULL
    GROUP BY pt
    ORDER BY count DESC
    LIMIT 20
""").df()

for idx, row in top_reactions.iterrows():
    print(f"  {idx+1:2d}. {row['reaction']:40s} {row['count']:>10,}")

fig = px.bar(
    top_reactions,
    x='count',
    y='reaction',
    orientation='h',
    title='Top 20 Adverse Reactions'
)
fig.update_traces(marker_color=CUSTOM_DISCRETE_COLORS[1])  # deep teal
fig.update_layout(height=600, yaxis={'categoryorder': 'total ascending'})
fig.write_html(f'{OUTPUT_DIR}/top_reactions.html')
print(f"\nSaved: {OUTPUT_DIR}/top_reactions.html")

# ====================================================================
# 5. DRUG-REACTION HEATMAP
# ====================================================================
print("\n" + "="*70)
print("DRUG-REACTION CO-OCCURRENCE")
print("="*70)

drug_reaction_pairs = con.execute("""
    SELECT 
        d.drugname,
        r.pt as reaction,
        COUNT(*) as co_occurrence
    FROM faers_24_drug_name_all d
    JOIN faers_24_reac_all r ON d.primaryid = r.primaryid
    WHERE d.drugname IS NOT NULL AND r.pt IS NOT NULL
    GROUP BY d.drugname, r.pt
    HAVING COUNT(*) > 100
    ORDER BY co_occurrence DESC
    LIMIT 100
""").df()

print(f"Found {len(drug_reaction_pairs)} significant pairs")

top_10_drugs = drug_reaction_pairs.groupby('drugname')['co_occurrence'].sum().nlargest(10).index
top_15_reactions = drug_reaction_pairs.groupby('reaction')['co_occurrence'].sum().nlargest(15).index

filtered = drug_reaction_pairs[
    (drug_reaction_pairs['drugname'].isin(top_10_drugs)) &
    (drug_reaction_pairs['reaction'].isin(top_15_reactions))
]

if not filtered.empty:
    pivot = filtered.pivot(index='reaction', columns='drugname', values='co_occurrence').fillna(0)
    fig = px.imshow(
        pivot,
        labels=dict(x="Drug", y="Reaction", color="Co-occurrence"),
        title="Drug–Reaction Heatmap (Top 10 × Top 15)",
        color_continuous_scale=CUSTOM_CONTINUOUS_COLORS,
        aspect='auto'
    )
    fig.update_layout(height=700)
    fig.write_html(f'{OUTPUT_DIR}/drug_reaction_heatmap.html')
    print(f"Saved: {OUTPUT_DIR}/drug_reaction_heatmap.html")
else:
    print("⚠️  Skipped heatmap (insufficient data after filtering)")

# ====================================================================
# 6. DEMOGRAPHICS
# ====================================================================
print("\n" + "="*70)
print("DEMOGRAPHICS")
print("="*70)

demographics = con.execute("""
    SELECT 
        sex,
        CASE 
            WHEN age_in_days IS NULL THEN 'Unknown'
            WHEN age_in_days < 18*365 THEN '0-17 (Child)'
            WHEN age_in_days < 35*365 THEN '18-34 (Young Adult)'
            WHEN age_in_days < 50*365 THEN '35-49 (Adult)'
            WHEN age_in_days < 65*365 THEN '50-64 (Middle Age)'
            WHEN age_in_days >= 65*365 THEN '65+ (Elderly)'
            ELSE 'Unknown'
        END as age_group,
        COUNT(*) as count
    FROM faers_24_demo_all
    GROUP BY sex, age_group
""").df()

print("\nDistribution:")
print(demographics.sort_values('count', ascending=False).head(10).to_string(index=False))

# Normalize missing/blank labels (categorical-safe)
for col in ['sex', 'age_group']:
    if pd.api.types.is_categorical_dtype(demographics[col]):
        demographics[col] = demographics[col].cat.add_categories(['Unknown'])
    demographics[col] = demographics[col].astype(object).fillna('Unknown')
    demographics[col] = demographics[col].replace('', 'Unknown')

demographics_clean = demographics.copy()

if not demographics_clean.empty:
    fig = px.sunburst(
        demographics_clean,
        path=['sex', 'age_group'],
        values='count',
        title='Demographics (Sex → Age Group)',
        color='count',
        color_continuous_scale=CUSTOM_CONTINUOUS_COLORS
    )
    fig.update_layout(height=600)
    fig.write_html(f'{OUTPUT_DIR}/demographics.html')
    print(f"\nSaved: {OUTPUT_DIR}/demographics.html")
else:
    print("\n⚠️  Skipped demographics chart (insufficient data)")

# Also create a simple bar chart as backup (solid colors; age_group as legend)
fig_bar = px.bar(
    demographics.sort_values('count', ascending=False).head(15),
    x='count',
    y='sex',
    color='age_group',
    orientation='h',
    title='Demographics by Sex and Age Group',
    labels={'count': 'Number of Reports', 'sex': 'Sex'},
    color_discrete_sequence=CUSTOM_DISCRETE_COLORS
)
fig_bar.update_layout(height=500, legend_title_text='Age Group')
fig_bar.write_html(f'{OUTPUT_DIR}/demographics_bar.html')
print(f"Saved: {OUTPUT_DIR}/demographics_bar.html")

# ====================================================================
# 7. GEOGRAPHY
# ====================================================================
print("\n" + "="*70)
print("GEOGRAPHY")
print("="*70)

countries = con.execute("""
    SELECT 
        reporter_country,
        COUNT(DISTINCT primaryid) as reports
    FROM faers_24_demo_all
    WHERE reporter_country IS NOT NULL
    GROUP BY reporter_country
    ORDER BY reports DESC
    LIMIT 20
""").df()

for idx, row in countries.iterrows():
    print(f"  {idx+1:2d}. {row['reporter_country']:30s} {row['reports']:>10,}")

fig = px.bar(
    countries,
    x='reports',
    y='reporter_country',
    orientation='h',
    title='Top 20 Reporter Countries'
)
fig.update_traces(marker_color=CUSTOM_DISCRETE_COLORS[2])  # medium teal
fig.update_layout(height=600, yaxis={'categoryorder': 'total ascending'})
fig.write_html(f'{OUTPUT_DIR}/geography.html')
print(f"\nSaved: {OUTPUT_DIR}/geography.html")

# ====================================================================
# 8. OUTcomes
# ====================================================================
print("\n" + "="*70)
print("OUTCOMES")
print("="*70)

outcomes = con.execute("""
    SELECT 
        outc_cod as outcome,
        COUNT(*) as count
    FROM faers_24_outc_all
    WHERE outc_cod IS NOT NULL
    GROUP BY outc_cod
    ORDER BY count DESC
""").df()

outcome_labels = {
    'DE': 'Death',
    'LT': 'Life-Threatening',
    'HO': 'Hospitalization',
    'DS': 'Disability',
    'CA': 'Congenital Anomaly',
    'RI': 'Required Intervention',
    'OT': 'Other Serious'
}

# Ensure we’re not mixing incompatible Categoricals
outcomes['outcome_label'] = (
    outcomes['outcome']
    .astype(str)
    .map(outcome_labels)
    .fillna(outcomes['outcome'].astype(str))
)

for idx, row in outcomes.iterrows():
    pct = (row['count'] / outcomes['count'].sum()) * 100
    print(f"  {row['outcome_label']:25s} {row['count']:>10,} ({pct:>5.1f}%)")

# Use discrete palette for pie
fig = px.pie(
    outcomes,
    names='outcome_label',
    values='count',
    title='Outcome Distribution',
    hole=0.4,
    color_discrete_sequence=CUSTOM_DISCRETE_COLORS
)
fig.update_traces(textposition='inside', textinfo='percent+label')
fig.write_html(f'{OUTPUT_DIR}/outcomes.html')
print(f"\nSaved: {OUTPUT_DIR}/outcomes.html")

# ====================================================================
# 9. SPECIFIC DRUG ANALYSES
# ====================================================================
print("\n" + "="*70)
print("ANALYZING TOP 3 DRUGS")
print("="*70)

for idx, drug in enumerate(top_drugs.head(3)['drugname'], 1):
    print(f"\n{idx}. Analyzing: {drug}")
    reactions = con.execute(f"""
        SELECT 
            r.pt as reaction,
            COUNT(*) as count
        FROM faers_24_drug_name_all d
        JOIN faers_24_reac_all r ON d.primaryid = r.primaryid
        WHERE d.drugname = '{drug.replace("'", "''")}' AND r.pt IS NOT NULL
        GROUP BY r.pt
        ORDER BY count DESC
        LIMIT 15
    """).df()
    
    if not reactions.empty:
        print(f"   Top 3 reactions: {', '.join(reactions.head(3)['reaction'].tolist())}")
        fig = px.bar(
            reactions,
            x='count',
            y='reaction',
            orientation='h',
            title=f'Top Reactions: {drug}'
        )
        # Use another solid color to differentiate from global bars
        fig.update_traces(marker_color=CUSTOM_DISCRETE_COLORS[3])  # mint
        fig.update_layout(height=500, yaxis={'categoryorder': 'total ascending'})
        
        safe_name = drug.replace(' ', '_').replace('/', '_')
        fig.write_html(f'{OUTPUT_DIR}/drug_{safe_name}.html')
        print(f"Saved: {OUTPUT_DIR}/drug_{safe_name}.html")

# ====================================================================
# 10. SUMMARY REPORT
# ====================================================================
print("\n" + "="*70)
print("GENERATING SUMMARY REPORT")
print("="*70)

with open(f'{OUTPUT_DIR}/summary_report.txt', 'w', encoding='utf-8') as f:
    f.write("FAERS 2024 ANALYSIS SUMMARY\n")
    f.write("="*70 + "\n\n")
    f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
    
    f.write("OVERVIEW STATISTICS\n")
    f.write("-"*70 + "\n")
    f.write(f"Total Drug Records:      {stats['total_drug_records'].iloc[0]:>15,}\n")
    f.write(f"Unique Reports:          {stats['unique_reports'].iloc[0]:>15,}\n")
    f.write(f"Unique Drugs:            {stats['unique_drugs'].iloc[0]:>15,}\n")
    f.write(f"Unique Reactions:        {reaction_stats['unique_reactions'].iloc[0]:>15,}\n\n")
    
    f.write("TOP 10 DRUGS\n")
    f.write("-"*70 + "\n")
    for idx, row in top_drugs.head(10).iterrows():
        f.write(f"{idx+1:2d}. {row['drugname']:30s} {row['report_count']:>12,}\n")
    
    f.write("\nTOP 10 REACTIONS\n")
    f.write("-"*70 + "\n")
    for idx, row in top_reactions.head(10).iterrows():
        f.write(f"{idx+1:2d}. {row['reaction']:40s} {row['count']:>10,}\n")
    
    f.write("\nTOP 5 COUNTRIES\n")
    f.write("-"*70 + "\n")
    for idx, row in countries.head(5).iterrows():
        f.write(f"{idx+1}. {row['reporter_country']:30s} {row['reports']:>10,}\n")

print(f"Saved: {OUTPUT_DIR}/summary_report.txt")

# ====================================================================
# COMPLETION
# ====================================================================
con.close()

print("\n" + "="*70)
print("ANALYSIS COMPLETED!")
print("="*70)
print(f"\nAll outputs saved to: {OUTPUT_DIR}/\n")
print("Generated files:")
print("  • top_drugs.html")
print("  • top_reactions.html")
print("  • drug_reaction_heatmap.html")
print("  • demographics.html")
print("  • demographics_bar.html")
print("  • geography.html")
print("  • outcomes.html")
print("  • drug_*.html (3 files)")
print("  • summary_report.txt")
print("\nOpen HTML files in browser for interactive charts!")
print("\nNext: streamlit run visualize_faers_dashboard.py")
print("="*70)
