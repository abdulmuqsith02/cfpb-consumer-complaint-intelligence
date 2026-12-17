
from pathlib import Path
import textwrap

import duckdb
import pandas as pd
import streamlit as st
import altair as alt

# ============================================================
# 1. CONFIGURATION
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parent.parent

DATA_FILE = PROJECT_DIR / "outputs" / "phase3_enriched_complaints_final.parquet"
COMPANY_FILE = PROJECT_DIR / "outputs" / "phase3_company_monitoring_development.csv"
TRACKER_FILE = PROJECT_DIR / "outputs" / "phase3_in_progress_tracker_development.csv"

st.set_page_config(
    page_title="CFPB | Complaint Intelligence",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="expanded"
)

from utils.style import apply_global_styles

apply_global_styles()
# ============================================================
# 2. EDITORIAL DESIGN SYSTEM
# ============================================================

st.markdown(textwrap.dedent("""
<style>

:root {
    --ink: #202622;
    --charcoal: #171D19;
    --forest: #354B3E;
    --olive: #77836A;
    --sage: #A8B29C;
    --cream: #E9E5DA;
    --paper: #F2F0E9;
    --stone: #D8D5CA;
    --muted: #777C73;
}

/* BACKGROUND */

.stApp {
    background:
        radial-gradient(
            circle at 85% 8%,
            rgba(151,163,132,0.20),
            transparent 30%
        ),
        radial-gradient(
            circle at 10% 55%,
            rgba(75,103,83,0.09),
            transparent 30%
        ),
        linear-gradient(
            135deg,
            #E9E6DD,
            #F3F1EA 50%,
            #E4E5DB
        );
}

/* MAIN CONTENT */

.block-container {
    max-width: 1500px;
    padding-top: 2rem;
    padding-bottom: 4rem;
}

/* TYPOGRAPHY */

h1, h2, h3, h4 {
    color: var(--ink) !important;
}

h1, h2 {
    font-family: Georgia, "Times New Roman", serif !important;
    font-weight: 400 !important;
    letter-spacing: -0.8px;
}

p {
    color: #60675F;
}

[data-testid="stCaptionContainer"] {
    color: #777C73 !important;
}

/* SIDEBAR */

[data-testid="stSidebar"] {
    background: linear-gradient(
        180deg,
        #1B241F,
        #27362D 65%,
        #34463A
    );
    border-right: 1px solid rgba(255,255,255,0.10);
}

[data-testid="stSidebar"] * {
    color: #F0EEE6;
}

[data-testid="stSidebar"] hr {
    border-color: rgba(255,255,255,0.16);
}

/* KPI CARDS */

[data-testid="stMetric"] {
    background: rgba(255,255,255,0.60);
    border: 1px solid rgba(255,255,255,0.82);
    border-top: 3px solid #788A72;
    border-radius: 3px;
    padding: 20px;
    min-height: 125px;

    box-shadow: 0 8px 25px rgba(37,45,36,0.055);

    transition: transform 0.25s ease,
                box-shadow 0.25s ease;
}

[data-testid="stMetric"]:hover {
    transform: translateY(-3px);
    box-shadow: 0 12px 28px rgba(37,45,36,0.11);
}

[data-testid="stMetricLabel"] {
    color: #737A6F !important;
    font-size: 13px !important;
    font-weight: 600 !important;
}

[data-testid="stMetricValue"] {
    color: #26382C !important;
    font-family: Georgia, "Times New Roman", serif !important;
    font-size: 30px !important;
    font-weight: 500 !important;
}

/* CHART CONTAINERS
   Do not force internal chart heights through CSS.
   Python controls chart height consistently.
*/

[data-testid="stVegaLiteChart"],
[data-testid="stArrowVegaLiteChart"] {
    width: 100% !important;
    background: #F8F5EB !important;
    border: 1px solid #E5DFD0 !important;
    border-radius: 8px;
    padding: 12px;
    box-shadow: 0 5px 16px rgba(37,45,36,0.05);
    box-sizing: border-box;
}

/* TABLES */

[data-testid="stDataFrame"] {
    width: 100%;
    background: rgba(255,255,255,0.70);
    border: 1px solid rgba(255,255,255,0.85);
    border-radius: 4px;
    overflow: hidden;
}

/* BUTTONS */

.stButton > button,
.stDownloadButton > button {
    background: #354B3E;
    color: #F4F1E8;
    border: 1px solid #354B3E;
    border-radius: 2px;
    font-weight: 650;
    transition: all 0.2s ease;
}

.stButton > button:hover,
.stDownloadButton > button:hover {
    background: #526B57;
    color: white;
    border-color: #526B57;
}

/* INPUTS */

.stTextInput input,
.stNumberInput input,
.stDateInput input {
    background: rgba(255,255,255,0.75) !important;
    color: #26382C !important;
    border: 1px solid #D1D4C8 !important;
    border-radius: 3px;
}

/* SELECT BOXES */

[data-baseweb="select"] > div {
    background: rgba(255,255,255,0.75);
    border-color: #D1D4C8;
    border-radius: 3px;
}

/* EXPANDERS */

[data-testid="stExpander"] {
    background: rgba(255,255,255,0.55);
    border: 1px solid rgba(255,255,255,0.85);
    border-radius: 4px;
}

/* ALERTS */

[data-testid="stAlert"] {
    border-radius: 3px;
}

/* DIVIDERS */

hr {
    border-color: rgba(47,58,48,0.17);
}

/* EDITORIAL HERO */

.editorial-hero {
    position: relative;
    overflow: hidden;
    min-height: 390px;
    padding: 45px;

    display: flex;
    flex-direction: column;
    justify-content: space-between;

    background:
        linear-gradient(
            90deg,
            rgba(19,29,23,0.96) 0%,
            rgba(34,53,41,0.90) 52%,
            rgba(45,66,49,0.56) 100%
        ),
        radial-gradient(
            ellipse at 78% 42%,
            #87927B,
            #465B49 45%,
            #1B2820 85%
        );

    border: 1px solid rgba(255,255,255,0.35);
    border-radius: 3px;

    box-shadow: 0 18px 45px rgba(28,38,29,0.17);
}

.editorial-hero::before {
    content: "";
    position: absolute;
    right: 5%;
    top: 8%;
    width: 42%;
    height: 84%;

    border: 1px solid rgba(232,229,218,0.25);

    background:
        linear-gradient(
            90deg,
            transparent 49.5%,
            rgba(232,229,218,0.15) 50%,
            transparent 50.5%
        ),
        linear-gradient(
            0deg,
            transparent 49.5%,
            rgba(232,229,218,0.15) 50%,
            transparent 50.5%
        );

    transform: skewY(-7deg);
    pointer-events: none;
}

.hero-content {
    position: relative;
    z-index: 2;
    max-width: 760px;
}

.hero-eyebrow {
    color: #C2CDB8;
    font-size: 11px;
    letter-spacing: 3px;
    font-weight: 700;
}

.hero-title {
    color: #F1EEE5;
    font-family: Georgia, "Times New Roman", serif;
    font-size: clamp(42px, 6vw, 76px);
    font-weight: 400;
    line-height: 0.98;
    letter-spacing: -2px;
    margin: 30px 0 20px 0;
}

.hero-description {
    color: #D0D5CB;
    font-size: 15px;
    line-height: 1.8;
    max-width: 570px;
}

.hero-footer {
    position: relative;
    z-index: 2;
    color: #C2CDB8;
    font-size: 10px;
    letter-spacing: 2px;
    margin-top: 55px;
}

/* SECTION LABELS */

.section-label {
    color: #71816B;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 2px;
    text-transform: uppercase;
    margin-bottom: 7px;
}

/* FOOTER */

.footer-note {
    color: #7C8178;
    font-size: 11px;
    letter-spacing: 0.5px;
    border-top: 1px solid rgba(47,58,48,0.18);
    padding-top: 18px;
    margin-top: 30px;
}

/* RESPONSIVE */

@media (max-width: 768px) {

    .block-container {
        padding: 1rem;
    }

    .editorial-hero {
        min-height: 330px;
        padding: 25px;
    }

    .hero-title {
        font-size: 42px;
    }

    [data-testid="stMetricValue"] {
        font-size: 24px !important;
    }
}

</style>
"""), unsafe_allow_html=True)


# ============================================================
# 3. DATABASE CONNECTION
# ============================================================

@st.cache_resource
def get_connection():

    con = duckdb.connect()

    con.execute("SET memory_limit = '2GB'")
    con.execute("SET threads = 2")

    path = str(DATA_FILE).replace("'", "''")

    con.execute(f"""
        CREATE VIEW complaints AS
        SELECT *
        FROM read_parquet('{path}')
    """)

    return con


# ============================================================
# 4. LOAD DASHBOARD DATA
# ============================================================

@st.cache_data
def load_dashboard_data():

    con = get_connection()

    overview = con.execute("""
        SELECT
            COUNT(*) AS total_complaints,
            COUNT(DISTINCT Company) AS total_companies,
            COUNT(DISTINCT "Business Category") AS total_categories,

            COUNT(*) FILTER (
                WHERE severity_level = 'High'
            ) AS high_severity,

            COUNT(*) FILTER (
                WHERE severity_level = 'Critical'
            ) AS critical_severity,

            COUNT(*) FILTER (
                WHERE requires_human_review = TRUE
            ) AS needs_review

        FROM complaints
    """).df()

    severity = con.execute("""
        SELECT
            severity_level,
            COUNT(*) AS complaints
        FROM complaints
        GROUP BY severity_level
        ORDER BY complaints DESC
    """).df()

    categories = con.execute("""
        SELECT
            "Business Category" AS category,
            COUNT(*) AS complaints
        FROM complaints
        GROUP BY 1
        ORDER BY complaints DESC
    """).df()

    yearly = con.execute("""
        SELECT
            YEAR(TRY_CAST("Date received" AS DATE)) AS year,
            COUNT(*) AS complaints
        FROM complaints
        WHERE TRY_CAST("Date received" AS DATE) IS NOT NULL
        GROUP BY 1
        ORDER BY 1
    """).df()

    return overview, severity, categories, yearly


# ============================================================
# 5. SIDEBAR BRANDING
# ============================================================

st.sidebar.markdown(textwrap.dedent("""
<div style="padding:18px 0 20px 0;">
    <div style="font-family:Georgia,serif;
                font-size:29px;letter-spacing:1px;">
        CFPB<span style="color:#B6C5A7;">.</span>
    </div>
    <div style="font-size:10px;letter-spacing:2px;
                color:#C2CDB8;margin-top:5px;">
        INTELLIGENCE PLATFORM
    </div>
</div>
"""), unsafe_allow_html=True)

st.sidebar.markdown("---")

st.sidebar.caption(
    "CONSUMER FINANCIAL COMPLAINT ANALYTICS"
)

st.sidebar.markdown(
    "Explore complaint patterns, risk indicators, "
    "and analyst review activity."
)

st.sidebar.markdown("---")


# ============================================================
# 6. EDITORIAL HERO
# ============================================================

st.html("""
<div class="editorial-hero">

    <div class="hero-content">

        <div class="hero-eyebrow">
            CONSUMER FINANCIAL PROTECTION
            &nbsp; / &nbsp; DATA INTELLIGENCE
        </div>

        <div class="hero-title">
            Complaint<br>
            Intelligence.
        </div>

        <div class="hero-description">
            An analytical perspective on consumer financial complaints.
            Discover patterns, identify potential warning signals,
            and support evidence-based investigation.
        </div>

    </div>

    <div class="hero-footer">
        RESEARCH &nbsp; • &nbsp;
        MONITORING &nbsp; • &nbsp;
        ANALYST INTELLIGENCE
    </div>

</div>
""")


# ============================================================
# 7. CHECK REQUIRED FILES
# ============================================================

required_files = [
    (DATA_FILE, "Phase 3 enriched dataset"),
    (COMPANY_FILE, "Company monitoring development file"),
    (TRACKER_FILE, "In-progress complaint tracker")
]

for file_path, description in required_files:

    if not file_path.exists():
        st.error(f"{description} could not be found: {file_path}")
        st.stop()


# ============================================================
# 8. LOAD DATA
# ============================================================

try:

    overview, severity, categories, yearly = load_dashboard_data()

    company_data = pd.read_csv(COMPANY_FILE)

    tracker = pd.read_csv(
        TRACKER_FILE,
        dtype={"Complaint ID": str}
    )

    total = int(overview.iloc[0]["total_complaints"])
    companies = int(overview.iloc[0]["total_companies"])
    total_categories = int(overview.iloc[0]["total_categories"])

    high = int(overview.iloc[0]["high_severity"])
    critical = int(overview.iloc[0]["critical_severity"])
    review = int(overview.iloc[0]["needs_review"])

    in_progress = len(tracker)

    development_sample = int(
        company_data["sample_complaint_count"].sum()
    )


    # ========================================================
    # 9. PLATFORM OVERVIEW
    # ========================================================

    st.markdown(
        '<div class="section-label">01 / THE BIG PICTURE</div>',
        unsafe_allow_html=True
    )

    st.header("Platform Overview")

    st.caption(
        "A snapshot of the complete Phase 3 enriched complaint dataset."
    )

    c1, c2, c3 = st.columns(3)

    c1.metric("Total Complaints", f"{total:,}")
    c2.metric("Companies", f"{companies:,}")
    c3.metric("Business Categories", f"{total_categories:,}")

    c4, c5, c6 = st.columns(3)

    c4.metric("High Severity", f"{high:,}")
    c5.metric("Critical Severity", f"{critical:,}")
    c6.metric("Human Review Flags", f"{review:,}")

    st.caption(
        "Severity and human-review indicators are proposed analytical "
        "outputs, not official CFPB classifications."
    )

    st.divider()


    # ========================================================
    # 10. OPERATIONAL MONITORING
    # ========================================================

    st.markdown(
        '<div class="section-label">02 / OPERATIONAL MONITORING</div>',
        unsafe_allow_html=True
    )

    st.header("Development Sample")

    st.caption(
        "Separate operational monitoring figures from the "
        "200,000-record development sample."
    )

    d1, d2 = st.columns(2)

    d1.metric(
        "Development Sample Complaints",
        f"{development_sample:,}"
    )

    d2.metric(
        "In-Progress Complaints",
        f"{in_progress:,}"
    )

    st.info(
        "Development sample metrics and full-dataset metrics represent "
        "different populations and should not be directly compared."
    )

    st.divider()


    # ========================================================
    # 11. SEVERITY ANALYSIS
    # ========================================================

    st.markdown(
        '<div class="section-label">03 / RISK LANDSCAPE</div>',
        unsafe_allow_html=True
    )

    st.header("Complaint Severity Analysis")

    st.subheader("Severity Distribution")

    severity_chart = severity.set_index(
        "severity_level"
    )["complaints"]

    severity_plot = (
        severity_chart
        .rename_axis("Severity")
        .reset_index(name="Complaints")
    )

    severity_visual = (
        alt.Chart(severity_plot)
        .mark_bar(
            cornerRadiusTopLeft=5,
            cornerRadiusTopRight=5,
            color="#78866B"
        )
        .encode(
            x=alt.X(
                "Severity:N",
                title=None,
                sort=None,
                axis=alt.Axis(labelAngle=0)
            ),
            y=alt.Y(
                "Complaints:Q",
                title="Number of Complaints",
                axis=alt.Axis(format=",.0f")
            ),
            tooltip=[
                alt.Tooltip("Severity:N", title="Severity"),
                alt.Tooltip("Complaints:Q", title="Complaints", format=",.0f")
            ]
        )
        .properties(height=400, background="#F8F5EB")
        .configure_view(fill="#F8F5EB", stroke=None)
        .configure_axis(
            labelColor="#687168",
            titleColor="#263B32",
            gridColor="#E5DFD0",
            domainColor="#B8B5A8",
            tickColor="#B8B5A8"
        )
    )

    st.altair_chart(
        severity_visual,
        use_container_width=True,
        theme=None
    )

    st.caption(
        "Distribution of proposed severity classifications "
        "across the full enriched dataset."
    )

    st.divider()


    # ========================================================
    # 12. BUSINESS CATEGORY ANALYSIS
    # ========================================================

    st.header("Business Category Landscape")

    st.caption(
        "How complaint volume is distributed across financial service areas."
    )

    category_chart = categories.set_index(
        "category"
    )["complaints"]

    category_plot = (
        category_chart
        .rename_axis("Business Category")
        .reset_index(name="Complaints")
    )

    category_visual = (
        alt.Chart(category_plot)
        .mark_bar(
            cornerRadiusTopLeft=5,
            cornerRadiusTopRight=5,
            color="#526B57"
        )
        .encode(
            x=alt.X(
                "Business Category:N",
                title=None,
                sort=None,
                axis=alt.Axis(labelAngle=0)
            ),
            y=alt.Y(
                "Complaints:Q",
                title="Number of Complaints",
                axis=alt.Axis(format=",.0f")
            ),
            tooltip=[
                alt.Tooltip("Business Category:N", title="Business Category"),
                alt.Tooltip("Complaints:Q", title="Complaints", format=",.0f")
            ]
        )
        .properties(height=400, background="#F8F5EB")
        .configure_view(fill="#F8F5EB", stroke=None)
        .configure_axis(
            labelColor="#687168",
            titleColor="#263B32",
            gridColor="#E5DFD0",
            domainColor="#B8B5A8",
            tickColor="#B8B5A8"
        )
    )

    st.altair_chart(
        category_visual,
        use_container_width=True,
        theme=None
    )

    st.divider()


    # ========================================================
    # 13. HISTORICAL TRENDS
    # ========================================================

    st.markdown(
        '<div class="section-label">04 / HISTORICAL PERSPECTIVE</div>',
        unsafe_allow_html=True
    )

    st.header("Annual Complaint Trends")

    yearly_chart = yearly.dropna(
        subset=["year"]
    ).copy()

    if not yearly_chart.empty:

        yearly_chart["year"] = (
            yearly_chart["year"].astype(int)
        )

        yearly_chart = yearly_chart.sort_values("year")

        yearly_visual = (
            alt.Chart(yearly_chart)
            .mark_line(
                color="#526B57",
                strokeWidth=3,
                point=True
            )
            .encode(
                x=alt.X("year:O", title="Year", axis=alt.Axis(labelAngle=0)),
                y=alt.Y(
                    "complaints:Q",
                    title="Number of Complaints",
                    axis=alt.Axis(format=",.0f")
                ),
                tooltip=[
                    alt.Tooltip("year:O", title="Year"),
                    alt.Tooltip("complaints:Q", title="Complaints", format=",.0f")
                ]
            )
            .properties(height=400, background="#F8F5EB")
            .configure_view(fill="#F8F5EB", stroke=None)
            .configure_axis(
                labelColor="#687168",
                titleColor="#263B32",
                gridColor="#E5DFD0",
                domainColor="#B8B5A8",
                tickColor="#B8B5A8"
            )
        )

        st.altair_chart(
            yearly_visual,
            use_container_width=True,
            theme=None
        )

        st.caption(
            "Annual complaint volume based on Date received. "
            "The latest year may represent a partial year."
        )

    else:

        st.info("No valid complaint dates are available.")

    st.divider()


    # ========================================================
    # 14. COMPANY MONITORING
    # ========================================================

    st.markdown(
        '<div class="section-label">05 / COMPANY MONITORING</div>',
        unsafe_allow_html=True
    )

    st.header("Company Intelligence")

    st.caption(
        "Top companies by complaint volume in the development sample."
    )

    company_display = company_data.sort_values(
        "sample_complaint_count",
        ascending=False
    ).head(10)

    st.dataframe(
        company_display,
        use_container_width=True,
        hide_index=True
    )

    st.divider()


    # ========================================================
    # 15. IN-PROGRESS COMPLAINTS
    # ========================================================

    st.markdown(
        '<div class="section-label">06 / OPEN CASE MONITORING</div>',
        unsafe_allow_html=True
    )

    st.header("In-Progress Complaints")

    st.caption(
        "Recent records from the development sample's in-progress tracker."
    )

    display_columns = [
        "Complaint ID",
        "Company",
        "Business Category",
        "severity_level",
        "days_since_received",
        "age_group"
    ]

    available_columns = [
        column
        for column in display_columns
        if column in tracker.columns
    ]

    if not tracker.empty:

        recent = tracker.copy()

        if "Date received" in recent.columns:

            recent["Date received"] = pd.to_datetime(
                recent["Date received"],
                errors="coerce"
            )

            recent = recent.sort_values(
                "Date received",
                ascending=False
            )

        st.dataframe(
            recent[available_columns].head(10),
            use_container_width=True,
            hide_index=True
        )

    else:

        st.success(
            "No in-progress complaints found in the development sample."
        )

    st.divider()


    # ========================================================
    # 16. PLATFORM INFORMATION
    # ========================================================

    st.markdown(
        '<div class="section-label">07 / ABOUT THE PLATFORM</div>',
        unsafe_allow_html=True
    )

    st.header("An Integrated Intelligence System")

    a1, a2 = st.columns(2)

    with a1:
        st.markdown("""
        **ANALYTICS & DISCOVERY**

        - Historical complaint analysis
        - Business category classification
        - Proposed severity assessment
        - Geographic complaint intelligence
        - Trend and anomaly detection
        - Early-warning monitoring
        """)

    with a2:
        st.markdown("""
        **INVESTIGATION & OVERSIGHT**

        - Individual complaint search
        - Human review and decision tracking
        - Alert generation and management
        - Complaint archiving
        - Analyst investigation support
        """)

    st.warning(
        "Severity levels and warning indicators are proposed analytical "
        "tools. They do not establish company wrongdoing, replace human "
        "judgment, or represent official CFPB ratings."
    )

    st.html("""
    <div class="footer-note">
        CFPB CONSUMER COMPLAINT DATABASE
        &nbsp; • &nbsp;
        RESEARCH & ANALYTICAL DEMONSTRATION PLATFORM
    </div>
    """)


except Exception as error:

    st.error(f"Dashboard loading error: {error}")
    st.exception(error)
