"""
FAERS 2024 Interactive Dashboard
=================================
Streamlit dashboard for FAERS data warehouse.

Author: Chau
Date: October 2025
Usage: streamlit run visualize_faers_dashboard.py
"""

import streamlit as st
import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path
import warnings

warnings.filterwarnings('ignore')


# Page config
st.set_page_config(
    page_title="DiAna Dashboard - FAERS Interactive Visualizations",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 1rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
    }
</style>
""", unsafe_allow_html=True)


@st.cache_resource
def get_connection(db_path):
    """Create DuckDB connection."""
    return duckdb.connect(db_path, read_only=True)


@st.cache_data(ttl=3600)
def load_overview_stats(_con):
    """Load overview statistics."""
    stats = _con.execute("""
        SELECT 
            COUNT(*) as total_records,
            COUNT(DISTINCT drugname) as unique_drugs
        FROM faers_24_drug_name_all
        WHERE drugname IS NOT NULL
    """).fetchone()
    
    reactions = _con.execute("""
        SELECT COUNT(DISTINCT pt) as unique_reactions
        FROM faers_24_reac_all
        WHERE pt IS NOT NULL
    """).fetchone()
    
    reports = _con.execute("""
        SELECT COUNT(DISTINCT primaryid) as unique_reports
        FROM faers_24_demo_all
    """).fetchone()
    
    return {
        'total_records': stats[0],
        'unique_drugs': stats[1],
        'unique_reactions': reactions[0],
        'unique_reports': reports[0]
    }


@st.cache_data(ttl=3600)
def load_top_drugs(_con, limit=20):
    """Load top drugs."""
    query = f"""
    SELECT drugname, COUNT(*) as count
    FROM faers_24_drug_name_all
    WHERE drugname IS NOT NULL
    GROUP BY drugname
    ORDER BY count DESC
    LIMIT {limit}
    """
    return _con.execute(query).df()


@st.cache_data(ttl=3600)
def load_top_reactions(_con, limit=20):
    """Load top reactions."""
    query = f"""
    SELECT pt as reaction, COUNT(*) as count
    FROM faers_24_reac_all
    WHERE pt IS NOT NULL
    GROUP BY pt
    ORDER BY count DESC
    LIMIT {limit}
    """
    return _con.execute(query).df()


@st.cache_data(ttl=3600)
def load_demographics(_con):
    """Load demographics."""
    query = """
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
    WHERE sex IS NOT NULL
    GROUP BY sex, age_group
    """
    return _con.execute(query).df()


@st.cache_data(ttl=3600)
def load_countries(_con, limit=15):
    """Load top countries."""
    query = f"""
    SELECT reporter_country, COUNT(DISTINCT primaryid) as count
    FROM faers_24_demo_all
    WHERE reporter_country IS NOT NULL
    GROUP BY reporter_country
    ORDER BY count DESC
    LIMIT {limit}
    """
    return _con.execute(query).df()


@st.cache_data(ttl=3600)
def load_outcomes(_con):
    """Load outcome distribution."""
    query = """
    SELECT outc_cod, COUNT(*) as count
    FROM faers_24_outc_all
    WHERE outc_cod IS NOT NULL
    GROUP BY outc_cod
    ORDER BY count DESC
    """
    return _con.execute(query).df()


@st.cache_data(ttl=3600)
def search_drug(_con, drug_name):
    """Search for drug."""
    query = f"""
    SELECT drugname, COUNT(*) as count
    FROM faers_24_drug_name_all
    WHERE drugname ILIKE '%{drug_name}%'
    GROUP BY drugname
    ORDER BY count DESC
    LIMIT 20
    """
    return _con.execute(query).df()


@st.cache_data(ttl=3600)
def get_drug_reactions(_con, drug_name):
    """Get reactions for a drug."""
    query = f"""
    SELECT r.pt as reaction, COUNT(*) as count
    FROM faers_24_drug_name_all d
    JOIN faers_24_reac_all r ON d.primaryid = r.primaryid
    WHERE d.drugname = '{drug_name}' AND r.pt IS NOT NULL
    GROUP BY r.pt
    ORDER BY count DESC
    LIMIT 30
    """
    return _con.execute(query).df()


def plot_bar(df, x_col, y_col, title, color='#1f77b4'):
    """Create horizontal bar chart."""
    fig = px.bar(df, x=y_col, y=x_col, orientation='h',
                title=title, color_discrete_sequence=[color])
    fig.update_layout(height=600, yaxis={'categoryorder': 'total ascending'})
    return fig


def plot_sunburst(df, path, values, title):
    """Create sunburst chart."""
    fig = px.sunburst(df, path=path, values=values, title=title,
                     color=values, color_continuous_scale='Blues')
    fig.update_layout(height=600)
    return fig


def main():
    """Main dashboard."""
    
    # Header
    st.markdown('<h1 class="main-header">💊 FAERS 2024 Dashboard</h1>', unsafe_allow_html=True)
    st.markdown("### Explore FDA Adverse Event Reporting System Data")
    
    # Sidebar
    with st.sidebar:
        st.markdown("## 📂 Configuration")
        
        db_path = st.text_input("Database Path", "data_warehouse/faers_24Q1.duckdb")
        
        if not Path(db_path).exists():
            st.error("❌ Database not found!")
            st.info(f"Looking for: {Path(db_path).absolute()}")
            st.stop()
        
        st.success("✅ Database connected!")
        
        st.markdown("---")
        st.markdown("## 🧭 Navigation")
        
        page = st.radio("Select Page:", [
            "📊 Overview",
            "💊 Top Drugs",
            "⚠️ Top Reactions",
            "👥 Demographics",
            "🏥 Outcomes",
            "🔍 Drug Search"
        ])
        
        st.markdown("---")
        st.markdown("## ℹ️ About")
        st.info("""
        **FAERS 2024 Dashboard**
        
        Interactive visualization of FDA Adverse Event Reporting System data.
        
        Built with:
        - DuckDB (database)
        - Streamlit (dashboard)
        - Plotly (charts)
        """)
    
    # Connect to database
    try:
        con = get_connection(db_path)
        stats = load_overview_stats(con)
    except Exception as e:
        st.error(f"❌ Database error: {e}")
        st.stop()
    
    # Metrics bar (always visible)
    st.markdown("### 📈 Key Metrics")
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Records", f"{stats['total_records']:,}")
    with col2:
        st.metric("Unique Reports", f"{stats['unique_reports']:,}")
    with col3:
        st.metric("Unique Drugs", f"{stats['unique_drugs']:,}")
    with col4:
        st.metric("Unique Reactions", f"{stats['unique_reactions']:,}")
    
    st.markdown("---")
    
    # Page content
    if page == "📊 Overview":
        st.markdown("## 📊 Overview & Highlights")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("### 💊 Top 10 Drugs")
            drugs = load_top_drugs(con, 10)
            fig = plot_bar(drugs, 'drugname', 'count', 'Top 10 Drugs', '#2ca02c')
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            st.markdown("### ⚠️ Top 10 Reactions")
            reactions = load_top_reactions(con, 10)
            fig = plot_bar(reactions, 'reaction', 'count', 'Top 10 Reactions', '#d62728')
            st.plotly_chart(fig, use_container_width=True)
    
    elif page == "💊 Top Drugs":
        st.markdown("## 💊 Top Drugs by Report Count")
        
        limit = st.slider("Number of drugs to display", 10, 50, 20)
        
        drugs = load_top_drugs(con, limit)
        fig = plot_bar(drugs, 'drugname', 'count', f'Top {limit} Drugs', '#2ca02c')
        st.plotly_chart(fig, use_container_width=True)
        
        st.markdown("### 📋 Data Table")
        st.dataframe(drugs.style.format({'count': '{:,}'}), use_container_width=True)
        
        # Download button
        csv = drugs.to_csv(index=False)
        st.download_button("📥 Download CSV", csv, "top_drugs.csv", "text/csv")
    
    elif page == "⚠️ Top Reactions":
        st.markdown("## ⚠️ Top Adverse Reactions")
        
        limit = st.slider("Number of reactions", 10, 50, 20)
        
        reactions = load_top_reactions(con, limit)
        fig = plot_bar(reactions, 'reaction', 'count', f'Top {limit} Reactions', '#d62728')
        st.plotly_chart(fig, use_container_width=True)
        
        st.markdown("### 📋 Data Table")
        st.dataframe(reactions.style.format({'count': '{:,}'}), use_container_width=True)
        
        csv = reactions.to_csv(index=False)
        st.download_button("📥 Download CSV", csv, "top_reactions.csv", "text/csv")
    
    elif page == "👥 Demographics":
        st.markdown("## 👥 Demographics Analysis")
        
        demo = load_demographics(con)
        
        col1, col2 = st.columns([2, 1])
        
        with col1:
            try:
                fig = plot_sunburst(demo, ['sex', 'age_group'], 'count',
                                  'Demographics Distribution')
                st.plotly_chart(fig, use_container_width=True)
            except:
                # Fallback to bar chart
                fig = px.bar(demo.sort_values('count', ascending=False).head(15),
                           x='count', y='sex', color='age_group', orientation='h',
                           title='Demographics by Sex and Age Group')
                st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            st.markdown("### 📊 Summary")
            
            sex_total = demo.groupby('sex')['count'].sum().sort_values(ascending=False)
            st.markdown("#### By Sex")
            for sex, count in sex_total.items():
                pct = (count / sex_total.sum()) * 100
                st.write(f"**{sex}**: {count:,} ({pct:.1f}%)")
            
            age_total = demo.groupby('age_group')['count'].sum().sort_values(ascending=False)
            st.markdown("#### By Age Group")
            for age, count in age_total.head(5).items():
                pct = (count / age_total.sum()) * 100
                st.write(f"**{age}**: {count:,} ({pct:.1f}%)")
    
    elif page == "🏥 Outcomes":
        st.markdown("## 🏥 Outcome Analysis")
        
        outcomes = load_outcomes(con)
        
        # Outcome labels
        outcome_map = {
            'DE': 'Death',
            'LT': 'Life-Threatening',
            'HO': 'Hospitalization',
            'DS': 'Disability',
            'CA': 'Congenital Anomaly',
            'RI': 'Required Intervention',
            'OT': 'Other Serious'
        }
        
        # FIX: Convert to string first to avoid categorical issues
        outcomes['outc_cod'] = outcomes['outc_cod'].astype(str)
        outcomes['outcome_label'] = outcomes['outc_cod'].map(outcome_map).fillna(outcomes['outc_cod'])
        
        col1, col2 = st.columns([2, 1])
        
        with col1:
            fig = px.pie(outcomes, names='outcome_label', values='count',
                        title='Outcome Distribution', hole=0.4,
                        color_discrete_sequence=px.colors.qualitative.Set3)
            fig.update_traces(textposition='inside', textinfo='percent+label')
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            st.markdown("### 📊 Statistics")
            total = outcomes['count'].sum()
            for _, row in outcomes.iterrows():
                pct = (row['count'] / total) * 100
                st.write(f"**{row['outcome_label']}**")
                st.write(f"{row['count']:,} ({pct:.1f}%)")
                st.write("---")
    
    elif page == "🔍 Drug Search":
        st.markdown("## 🔍 Drug Search & Analysis")
        
        drug_name = st.text_input("🔎 Enter drug name", placeholder="e.g., aspirin, zantac")
        
        if drug_name:
            with st.spinner(f"Searching for '{drug_name}'..."):
                results = search_drug(con, drug_name)
            
            if not results.empty:
                st.success(f"✅ Found {len(results)} matching drugs")
                
                selected = st.selectbox("Select drug to analyze", results['drugname'].tolist())
                
                col1, col2 = st.columns([3, 1])
                
                with col2:
                    drug_count = results[results['drugname'] == selected]['count'].iloc[0]
                    st.metric("Total Reports", f"{drug_count:,}")
                
                with col1:
                    reactions = get_drug_reactions(con, selected)
                    
                    if not reactions.empty:
                        fig = plot_bar(reactions.head(20), 'reaction', 'count',
                                     f'Top 20 Reactions for {selected}', '#9467bd')
                        st.plotly_chart(fig, use_container_width=True)
                        
                        st.markdown("### 📋 All Reactions")
                        st.dataframe(reactions.style.format({'count': '{:,}'}),
                                   use_container_width=True)
                    else:
                        st.info("No reaction data found")
            else:
                st.warning(f"❌ No drugs found matching '{drug_name}'")
        else:
            st.info("👆 Enter a drug name to start searching")
            
            st.markdown("### 💡 Try searching for:")
            st.write("• zantac, humira, revlimid")
            st.write("• aspirin, ibuprofen, metformin")
            st.write("• Or any drug name from the Top Drugs page")
    
    # Footer
    st.markdown("---")
    st.markdown("""
    <div style='text-align: center; color: gray; padding: 1rem;'>
        <small>FAERS 2024 Dashboard | Built with DuckDB + Streamlit + Plotly</small>
    </div>
    """, unsafe_allow_html=True)


if __name__ == "__main__":
    main()