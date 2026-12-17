
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st


# ==================================================
# 1. CONFIGURATION
# ==================================================

PROJECT_DIR = Path(__file__).resolve().parents[2]

DATA_FILE = (
    PROJECT_DIR
    / "outputs"
    / "phase3_enriched_complaints_final.parquet"
)

st.set_page_config(
    page_title="Geographic Intelligence",
    page_icon="🗺️",
    layout="wide"
)

from utils.style import apply_global_styles
apply_global_styles()


# ==================================================
# 2. PAGE-SPECIFIC STYLES
# ==================================================

st.markdown("""
<style>
.hero-label {
    color: #c7d1c4;
    text-transform: uppercase;
    letter-spacing: 2px;
    font-size: 0.72rem;
    font-weight: 700;
}
.hero-title {
    color: #f5f1e8;
    font-family: 'Playfair Display', Georgia, serif;
    font-size: 2.35rem;
    line-height: 1.2;
    margin: 12px 0;
}
.hero-description {
    color: #d8ded5;
    font-size: 0.98rem;
    max-width: 820px;
    line-height: 1.7;
}
.section-label {
    color: #788575;
    text-transform: uppercase;
    letter-spacing: 1.5px;
    font-size: 0.72rem;
    font-weight: 700;
}
</style>
""", unsafe_allow_html=True)


# ==================================================
# 3. SIDEBAR BRANDING
# ==================================================

st.sidebar.markdown("""
<div style="padding: 22px 8px 18px 8px;">
    <div style="
        font-family: Georgia, serif;
        font-size: 23px;
        font-weight: 600;
        color: #f3f0e7;
        letter-spacing: 0.5px;">
        CFPB Intelligence
    </div>
    <div style="
        color: #b9c7b9;
        font-size: 10px;
        letter-spacing: 2px;
        margin-top: 5px;">
        CONSUMER COMPLAINT ANALYTICS
    </div>
    <div style="
        height: 1px;
        background: #53675a;
        margin-top: 20px;">
    </div>
</div>
""", unsafe_allow_html=True)

st.sidebar.caption(
    "Explore complaint distribution across states "
    "and compare geographic patterns."
)


# ==================================================
# 4. STATE COORDINATES
# ==================================================

STATE_COORDINATES = {
    "AL": (32.806671, -86.791130),
    "AK": (61.370716, -152.404419),
    "AZ": (33.729759, -111.431221),
    "AR": (34.969704, -92.373123),
    "CA": (36.116203, -119.681564),
    "CO": (39.059811, -105.311104),
    "CT": (41.597782, -72.755371),
    "DE": (39.318523, -75.507141),
    "FL": (27.766279, -81.686783),
    "GA": (33.040619, -83.643074),
    "HI": (21.094318, -157.498337),
    "ID": (44.240459, -114.478828),
    "IL": (40.349457, -88.986137),
    "IN": (39.849426, -86.258278),
    "IA": (42.011539, -93.210526),
    "KS": (38.526600, -96.726486),
    "KY": (37.668140, -84.670067),
    "LA": (31.169546, -91.867805),
    "ME": (44.693947, -69.381927),
    "MD": (39.063946, -76.802101),
    "MA": (42.230171, -71.530106),
    "MI": (43.326618, -84.536095),
    "MN": (45.694454, -93.900192),
    "MS": (32.741646, -89.678696),
    "MO": (38.456085, -92.288368),
    "MT": (46.921925, -110.454353),
    "NE": (41.125370, -98.268082),
    "NV": (38.313515, -117.055374),
    "NH": (43.452492, -71.563896),
    "NJ": (40.298904, -74.521011),
    "NM": (34.840515, -106.248482),
    "NY": (42.165726, -74.948051),
    "NC": (35.630066, -79.806419),
    "ND": (47.528912, -99.784012),
    "OH": (40.388783, -82.764915),
    "OK": (35.565342, -96.928917),
    "OR": (44.572021, -122.070938),
    "PA": (40.590752, -77.209755),
    "RI": (41.680893, -71.511780),
    "SC": (33.856892, -80.945007),
    "SD": (44.299782, -99.438828),
    "TN": (35.747845, -86.692345),
    "TX": (31.054487, -97.563461),
    "UT": (40.150032, -111.862434),
    "VT": (44.045876, -72.710686),
    "VA": (37.769337, -78.169968),
    "WA": (47.400902, -121.490494),
    "WV": (38.491226, -80.954453),
    "WI": (44.268543, -89.616508),
    "WY": (42.755966, -107.302490),
    "DC": (38.907200, -77.036900),
}


# ==================================================
# 5. DUCKDB CONNECTION
# ==================================================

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


# ==================================================
# 6. FILTER OPTIONS
# ==================================================

@st.cache_data
def get_filter_options():

    con = get_connection()

    severities = con.execute("""
        SELECT DISTINCT severity_level
        FROM complaints
        WHERE severity_level IS NOT NULL
        ORDER BY severity_level
    """).df()["severity_level"].tolist()

    categories = con.execute("""
        SELECT DISTINCT "Business Category"
        FROM complaints
        WHERE "Business Category" IS NOT NULL
        ORDER BY 1
    """).df()["Business Category"].tolist()

    years = con.execute("""
        SELECT DISTINCT
            YEAR(TRY_CAST("Date received" AS DATE)) AS year
        FROM complaints
        WHERE TRY_CAST("Date received" AS DATE) IS NOT NULL
        ORDER BY year DESC
    """).df()["year"].dropna().astype(int).tolist()

    return severities, categories, years


# ==================================================
# 7. STATE-LEVEL AGGREGATION
# ==================================================

@st.cache_data
def get_state_complaints(
    severity_filter,
    category_filter,
    year_filter
):

    con = get_connection()

    conditions = [
        '"State" IS NOT NULL',
        'TRIM("State") <> \'\''
    ]

    parameters = []

    if severity_filter != "All":

        conditions.append("severity_level = ?")
        parameters.append(severity_filter)

    if category_filter != "All":

        conditions.append('"Business Category" = ?')
        parameters.append(category_filter)

    if year_filter != "All":

        conditions.append(
            'YEAR(TRY_CAST("Date received" AS DATE)) = ?'
        )

        parameters.append(int(year_filter))

    query = f"""
        SELECT
            UPPER(TRIM("State")) AS state,

            COUNT(*) AS complaints,

            COUNT(*) FILTER (
                WHERE severity_level = 'Critical'
            ) AS critical_complaints,

            COUNT(*) FILTER (
                WHERE severity_level = 'High'
            ) AS high_complaints,

            COUNT(*) FILTER (
                WHERE requires_human_review = TRUE
            ) AS review_flags

        FROM complaints

        WHERE {" AND ".join(conditions)}

        GROUP BY 1

        ORDER BY complaints DESC
    """

    return con.execute(
        query,
        parameters
    ).df()


# ==================================================
# 8. PAGE HEADER
# ==================================================

st.html("""
<div style="
    background: linear-gradient(115deg, #263b32 0%, #3d5747 100%);
    border-radius: 18px;
    padding: 34px 38px;
    margin-bottom: 28px;
    box-shadow: 0 8px 24px rgba(37, 55, 44, 0.12);
">
    <div class="hero-label">GEOGRAPHIC ANALYSIS · FULL DATASET</div>
    <div class="hero-title">Geographic Intelligence</div>
    <div class="hero-description">
        Explore the geographic distribution of consumer complaints
        across the United States. Identify states with higher
        complaint volumes and examine the distribution of
        proposed severity levels and review flags.
    </div>
</div>
""")


# ==================================================
# 9. FILE CHECK
# ==================================================

if not DATA_FILE.exists():

    st.error(
        "The Phase 3 enriched dataset could not be found."
    )

    st.stop()


# ==================================================
# 10. MAIN APPLICATION
# ==================================================

try:

    # --------------------------------------------------
    # FILTERS
    # --------------------------------------------------

    severities, categories, years = get_filter_options()

    st.markdown(
        '<div class="section-label">ANALYSIS CONFIGURATION</div>',
        unsafe_allow_html=True
    )

    st.subheader("Geographic Filters")

    with st.container(border=True):

        f1, f2, f3 = st.columns(3)

        with f1:

            selected_severity = st.selectbox(
                "Severity Level",
                ["All"] + severities
            )

        with f2:

            selected_category = st.selectbox(
                "Business Category",
                ["All"] + categories
            )

        with f3:

            selected_year = st.selectbox(
                "Complaint Year",
                ["All"] + years
            )

    # --------------------------------------------------
    # LOAD STATE DATA
    # --------------------------------------------------

    state_data = get_state_complaints(
        selected_severity,
        selected_category,
        selected_year
    )

    if state_data.empty:

        st.warning(
            "No state-level complaint records match "
            "the selected filters."
        )

        st.stop()

    # --------------------------------------------------
    # PREPARE MAP DATA
    # --------------------------------------------------

    state_data["latitude"] = state_data["state"].map(
        lambda state: STATE_COORDINATES.get(
            state, (None, None)
        )[0]
    )

    state_data["longitude"] = state_data["state"].map(
        lambda state: STATE_COORDINATES.get(
            state, (None, None)
        )[1]
    )

    map_data = state_data.dropna(
        subset=["latitude", "longitude"]
    ).copy()

    # --------------------------------------------------
    # GEOGRAPHIC SUMMARY
    # --------------------------------------------------

    st.divider()

    st.markdown(
        '<div class="section-label">GEOGRAPHIC OVERVIEW</div>',
        unsafe_allow_html=True
    )

    st.subheader("Geographic Summary")

    total_complaints = int(
        state_data["complaints"].sum()
    )

    total_states = int(
        state_data["state"].nunique()
    )

    total_critical = int(
        state_data["critical_complaints"].sum()
    )

    total_high = int(
        state_data["high_complaints"].sum()
    )

    k1, k2, k3, k4 = st.columns(4)

    k1.metric(
        "Complaints in Selection",
        f"{total_complaints:,}"
    )

    k2.metric(
        "States / Jurisdictions",
        f"{total_states:,}"
    )

    k3.metric(
        "Critical Complaints",
        f"{total_critical:,}"
    )

    k4.metric(
        "High Severity Complaints",
        f"{total_high:,}"
    )

    # --------------------------------------------------
    # INTERACTIVE MAP
    # --------------------------------------------------

    st.divider()

    st.markdown(
        '<div class="section-label">SPATIAL DISTRIBUTION</div>',
        unsafe_allow_html=True
    )

    st.subheader(
        "Complaint Concentration Across the United States"
    )

    st.caption(
        "Larger circles represent states with higher complaint "
        "volumes. Each marker is positioned at an approximate "
        "state geographic center, not at individual complaint "
        "addresses."
    )

    with st.container(border=True):

        if not map_data.empty:

            st.map(
                map_data,
                latitude="latitude",
                longitude="longitude",
                size="complaints",
                height=400,
                use_container_width=True
            )

        else:

            st.warning(
                "No mappable state records were found "
                "for these filters."
            )

    # --------------------------------------------------
    # STATE RANKINGS
    # --------------------------------------------------

    st.divider()

    st.markdown(
        '<div class="section-label">COMPARATIVE ANALYSIS</div>',
        unsafe_allow_html=True
    )

    st.subheader("State Complaint Rankings")

    st.caption(
        "Top 15 states or jurisdictions ranked by complaint "
        "volume for the selected filters."
    )

    top_states = state_data.head(15).copy()

    top_states = top_states.rename(
        columns={
            "state": "State",
            "complaints": "Total Complaints",
            "critical_complaints": "Critical",
            "high_complaints": "High",
            "review_flags": "Human Review Flags"
        }
    )

    with st.container(border=True):

        st.dataframe(
            top_states,
            use_container_width=True,
            hide_index=True
        )

    # --------------------------------------------------
    # INDIVIDUAL STATE DETAIL
    # --------------------------------------------------

    st.divider()

    st.markdown(
        '<div class="section-label">STATE PROFILE</div>',
        unsafe_allow_html=True
    )

    st.subheader("Explore an Individual State")

    state_options = state_data["state"].tolist()

    selected_state = st.selectbox(
        "Select a state",
        state_options
    )

    selected_row = state_data[
        state_data["state"] == selected_state
    ].iloc[0]

    with st.container(border=True):

        st.markdown(
            f"#### State: {selected_state}"
        )

        s1, s2, s3, s4 = st.columns(4)

        s1.metric(
            "Total Complaints",
            f"{int(selected_row['complaints']):,}"
        )

        s2.metric(
            "Critical",
            f"{int(selected_row['critical_complaints']):,}"
        )

        s3.metric(
            "High",
            f"{int(selected_row['high_complaints']):,}"
        )

        s4.metric(
            "Human Review Flags",
            f"{int(selected_row['review_flags']):,}"
        )

    # --------------------------------------------------
    # DOWNLOAD
    # --------------------------------------------------

    st.divider()

    st.markdown(
        '<div class="section-label">DATA EXPORT</div>',
        unsafe_allow_html=True
    )

    st.subheader("Export Geographic Analysis")

    csv_data = state_data.to_csv(
        index=False
    ).encode("utf-8")

    st.download_button(
        "Download State Complaint Summary",
        data=csv_data,
        file_name="geographic_complaint_summary.csv",
        mime="text/csv"
    )

    # --------------------------------------------------
    # METHODOLOGY
    # --------------------------------------------------

    st.divider()

    st.markdown(
        '<div class="section-label">METHODOLOGY & LIMITATIONS</div>',
        unsafe_allow_html=True
    )

    with st.container(border=True):

        st.markdown("""
        **Data source**

        CFPB Consumer Complaint Database, using the Phase 3
        enriched dataset.

        **Geographic approach**

        - Complaints are grouped by the reported state.
        - State markers use approximate geographic center
          coordinates.
        - Map circle sizes represent complaint counts.
        - Severity and year filters update the geographic
          aggregation.

        **Important limitations**

        - State-level complaint counts are not population-adjusted
          complaint rates.
        - Map markers represent approximate state centers,
          not individual complaint locations.
        - Higher complaint volume does not establish geographic
          risk, company wrongdoing, or the cause of a complaint.
        - Proposed severity labels and human-review flags are
          analytical indicators, not official CFPB classifications.
        """)

    # --------------------------------------------------
    # FOOTER
    # --------------------------------------------------

    st.html("""
    <div style="
        margin-top: 35px;
        padding-top: 18px;
        border-top: 1px solid #d4d0c5;
        color: #788575;
        font-size: 12px;
        text-align: center;">
        CFPB CONSUMER COMPLAINT INTELLIGENCE
        &nbsp; · &nbsp; GEOGRAPHIC INTELLIGENCE
    </div>
    """)


except Exception as error:

    st.error(
        f"Geographic Intelligence error: {error}"
    )

    st.exception(error)
