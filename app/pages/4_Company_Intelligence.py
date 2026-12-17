
from pathlib import Path
import sqlite3

import duckdb
import pandas as pd
import streamlit as st
import altair as alt


# ==================================================
# 1. CONFIGURATION
# ==================================================

PROJECT_DIR = Path(__file__).resolve().parents[2]

DATA_FILE = (
    PROJECT_DIR
    / "outputs"
    / "phase3_enriched_complaints_final.parquet"
)

DB_PATH = PROJECT_DIR / "database" / "human_review.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

st.set_page_config(
    page_title="Trend & Anomaly Detection",
    page_icon="📈",
    layout="wide"
)

from utils.style import apply_global_styles
apply_global_styles()

DIMENSIONS = {
    "Company": "Company",
    "Product": "Product",
    "Issue": "Issue",
    "Business Category": '"Business Category"'
}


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
    "Explore complaint trends, identify unusual volume "
    "changes, and create investigation alerts."
)


# ==================================================
# 4. DUCKDB CONNECTION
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
# 5. GET DIMENSION OPTIONS
# ==================================================

@st.cache_data
def get_dimension_options(dimension):

    con = get_connection()
    column = DIMENSIONS[dimension]

    query = f"""
        SELECT
            TRIM(CAST({column} AS VARCHAR)) AS dimension_value,
            COUNT(*) AS complaint_count
        FROM complaints
        WHERE {column} IS NOT NULL
          AND TRIM(CAST({column} AS VARCHAR)) <> ''
        GROUP BY 1
        ORDER BY complaint_count DESC
        LIMIT 200
    """

    return con.execute(query).df()


# ==================================================
# 6. MONTHLY COMPLAINT AGGREGATION
# ==================================================

@st.cache_data
def get_monthly_trend(dimension, selected_value):

    con = get_connection()
    column = DIMENSIONS[dimension]

    query = f"""
        SELECT
            DATE_TRUNC(
                'month',
                TRY_CAST("Date received" AS DATE)
            ) AS complaint_month,
            COUNT(*) AS complaint_count
        FROM complaints
        WHERE TRY_CAST("Date received" AS DATE) IS NOT NULL
          AND TRIM(CAST({column} AS VARCHAR)) = ?
        GROUP BY 1
        ORDER BY 1
    """

    return con.execute(
        query,
        [selected_value]
    ).df()


# ==================================================
# 7. DATASET COVERAGE
# ==================================================

@st.cache_data
def get_data_coverage():

    con = get_connection()

    return con.execute("""
        SELECT
            MIN(TRY_CAST("Date received" AS DATE)) AS first_date,
            MAX(TRY_CAST("Date received" AS DATE)) AS latest_date
        FROM complaints
    """).df()


# ==================================================
# 8. CALCULATE ANOMALIES
# ==================================================

def calculate_anomalies(monthly_data):

    data = monthly_data.copy()

    if data.empty:
        return data

    data["complaint_month"] = pd.to_datetime(
        data["complaint_month"]
    )

    data = data.sort_values("complaint_month")

    # Create continuous monthly timeline.
    # Months without complaints receive zero.

    data = data.set_index("complaint_month")

    full_months = pd.date_range(
        start=data.index.min(),
        end=data.index.max(),
        freq="MS"
    )

    data = data.reindex(full_months)
    data.index.name = "complaint_month"

    data["complaint_count"] = (
        data["complaint_count"]
        .fillna(0)
        .astype(int)
    )

    data = data.reset_index()

    # Historical baseline:
    # Previous six calendar months, excluding current month.

    data["baseline"] = (
        data["complaint_count"]
        .shift(1)
        .rolling(window=6, min_periods=6)
        .mean()
    )

    data["historical_std"] = (
        data["complaint_count"]
        .shift(1)
        .rolling(window=6, min_periods=6)
        .std()
        .fillna(0)
    )

    # Two-standard-deviation threshold
    # and minimum 50% increase.

    data["anomaly_threshold"] = (
        data["baseline"] + 2 * data["historical_std"]
    )

    data["anomaly_threshold"] = data[
        "anomaly_threshold"
    ].combine(
        data["baseline"] * 1.5,
        max
    )

    data["anomaly_threshold"] = data[
        "anomaly_threshold"
    ].apply(lambda value: max(value, 20))

    # Flag sufficiently large increases.

    data["is_anomaly"] = (
        data["baseline"].notna()
        & (
            data["complaint_count"]
            >= data["anomaly_threshold"]
        )
        & (
            data["complaint_count"]
            > data["baseline"]
        )
    )

    data["percentage_change"] = (
        (
            data["complaint_count"] - data["baseline"]
        )
        / data["baseline"].replace(0, pd.NA)
    ) * 100

    data["percentage_change"] = (
        data["percentage_change"].fillna(0)
    )

    return data


# ==================================================
# 9. SQLITE ALERT DATABASE
# ==================================================

def initialize_alert_database():

    with sqlite3.connect(DB_PATH) as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS alerts (
                alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
                company TEXT NOT NULL,
                alert_type TEXT NOT NULL,
                metric_value INTEGER NOT NULL,
                threshold_value INTEGER NOT NULL,
                alert_priority TEXT NOT NULL,
                description TEXT,
                status TEXT DEFAULT 'Open',
                assigned_to TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()


def send_anomaly_to_alerts(
    dimension,
    selected_value,
    anomaly_row
):

    initialize_alert_database()

    entity_name = f"{dimension}: {selected_value}"

    alert_type = (
        f"Complaint Volume Anomaly - {dimension}"
    )

    priority = (
        "Critical"
        if anomaly_row["complaint_count"]
        >= max(
            anomaly_row["anomaly_threshold"] * 2,
            anomaly_row["baseline"] * 3
        )
        else "High"
    )

    month_label = anomaly_row[
        "complaint_month"
    ].strftime("%B %Y")

    description = (
        f"Unusual complaint increase detected for {entity_name} "
        f"during {month_label}. "
        f"Observed complaints: "
        f"{int(anomaly_row['complaint_count']):,}. "
        f"Historical baseline: {anomaly_row['baseline']:.1f}. "
        f"Anomaly threshold: "
        f"{anomaly_row['anomaly_threshold']:.1f}. "
        f"Percentage change: "
        f"{anomaly_row['percentage_change']:.1f}%. "
        "This is an analytical signal requiring human investigation."
    )

    with sqlite3.connect(DB_PATH) as conn:

        existing = conn.execute("""
            SELECT alert_id
            FROM alerts
            WHERE company = ?
              AND alert_type = ?
              AND description = ?
              AND status != 'Resolved'
            LIMIT 1
        """, (
            entity_name,
            alert_type,
            description
        )).fetchone()

        if existing:
            return False

        conn.execute("""
            INSERT INTO alerts (
                company,
                alert_type,
                metric_value,
                threshold_value,
                alert_priority,
                description,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, 'Open')
        """, (
            entity_name,
            alert_type,
            int(anomaly_row["complaint_count"]),
            int(anomaly_row["anomaly_threshold"]),
            priority,
            description
        ))

        conn.commit()

    return True


# ==================================================
# 10. PAGE HEADER
# ==================================================

st.html("""
<div style="
    background: linear-gradient(115deg, #263b32 0%, #3d5747 100%);
    border-radius: 18px;
    padding: 34px 38px;
    margin-bottom: 28px;
    box-shadow: 0 8px 24px rgba(37, 55, 44, 0.12);
">
    <div class="hero-label">PATTERN ANALYSIS · FULL DATASET</div>
    <div class="hero-title">Trend & Anomaly Detection</div>
    <div class="hero-description">
        Identify unusual increases in consumer complaints by company,
        product, issue, and business category. Compare monthly activity
        with historical patterns to identify areas requiring
        further investigation.
    </div>
</div>
""")


# ==================================================
# 11. FILE CHECK
# ==================================================

if not DATA_FILE.exists():

    st.error(
        "The Phase 3 enriched dataset could not be found."
    )

    st.stop()


# ==================================================
# 12. MAIN APPLICATION
# ==================================================

try:

    # --------------------------------------------------
    # DATA COVERAGE
    # --------------------------------------------------

    coverage = get_data_coverage()

    first_date = coverage.iloc[0]["first_date"]
    latest_date = coverage.iloc[0]["latest_date"]

    st.markdown(
        '<div class="section-label">DATA COVERAGE</div>',
        unsafe_allow_html=True
    )

    st.caption(
        f"Full enriched dataset: {first_date} to {latest_date}"
    )

    # --------------------------------------------------
    # ANALYSIS FILTERS
    # --------------------------------------------------

    st.markdown(
        '<div class="section-label">ANALYSIS CONFIGURATION</div>',
        unsafe_allow_html=True
    )

    st.subheader("Select Analysis Dimension")

    with st.container(border=True):

        dimension = st.selectbox(
            "Analyze complaint trends by",
            list(DIMENSIONS.keys())
        )

        options = get_dimension_options(dimension)

        if options.empty:

            st.warning(
                "No values were found for this dimension."
            )

            st.stop()

        st.caption(
            f"Choose from the top {len(options)} values "
            "ranked by complaint volume."
        )

        selected_value = st.selectbox(
            f"Select {dimension}",
            options["dimension_value"].tolist()
        )

    # --------------------------------------------------
    # LOAD MONTHLY TREND
    # --------------------------------------------------

    monthly_data = get_monthly_trend(
        dimension,
        selected_value
    )

    if monthly_data.empty:

        st.warning(
            "No complaint records were found for this selection."
        )

        st.stop()

    analysis = calculate_anomalies(monthly_data)

    # --------------------------------------------------
    # TREND OVERVIEW
    # --------------------------------------------------

    st.divider()

    st.markdown(
        '<div class="section-label">PERFORMANCE OVERVIEW</div>',
        unsafe_allow_html=True
    )

    st.subheader(
        f"{dimension}: {selected_value}"
    )

    total_complaints = int(
        analysis["complaint_count"].sum()
    )

    anomaly_count = int(
        analysis["is_anomaly"].sum()
    )

    latest_month = analysis.iloc[-1]

    latest_count = int(
        latest_month["complaint_count"]
    )

    k1, k2, k3, k4 = st.columns(4)

    k1.metric(
        "Total Complaints",
        f"{total_complaints:,}"
    )

    k2.metric(
        "Months Analyzed",
        f"{len(analysis):,}"
    )

    k3.metric(
        "Anomalies Detected",
        f"{anomaly_count:,}"
    )

    k4.metric(
        "Latest Month Complaints",
        f"{latest_count:,}"
    )

    st.caption(
        "Metrics represent the selected dimension value "
        "across the full available dataset period."
    )

    # --------------------------------------------------
    # MONTHLY TREND CHART
    # --------------------------------------------------

    st.divider()

    st.markdown(
        '<div class="section-label">HISTORICAL PATTERNS</div>',
        unsafe_allow_html=True
    )

    st.subheader("Monthly Complaint Trend")

    chart_data = analysis[
        [
            "complaint_month",
            "complaint_count",
            "baseline",
            "anomaly_threshold"
        ]
    ].rename(
        columns={
            "complaint_month": "Month",
            "complaint_count": "Actual Complaints",
            "baseline": "Six-Month Baseline",
            "anomaly_threshold": "Anomaly Threshold"
        }
    ).melt(
        id_vars="Month",
        var_name="Measure",
        value_name="Complaints"
    ).dropna(subset=["Complaints"])

    trend_chart = (
        alt.Chart(chart_data)
        .mark_line(point=True, strokeWidth=2.5)
        .encode(
            x=alt.X("Month:T", title="Month"),
            y=alt.Y("Complaints:Q", title="Complaint Count"),
            color=alt.Color("Measure:N", title="Measure"),
            tooltip=[
                alt.Tooltip("Month:T", title="Month"),
                alt.Tooltip("Measure:N", title="Measure"),
                alt.Tooltip("Complaints:Q", title="Complaints", format=",.1f")
            ]
        )
        .properties(height=400)
    )

    st.altair_chart(trend_chart, use_container_width=True)

    st.caption(
        "The baseline is the average of the previous six calendar "
        "months. The anomaly threshold is the greatest of the "
        "baseline plus two standard deviations, 150% of baseline, "
        "or 20 complaints."
    )

    # --------------------------------------------------
    # ANOMALY RESULTS
    # --------------------------------------------------

    st.divider()

    st.markdown(
        '<div class="section-label">DETECTION RESULTS</div>',
        unsafe_allow_html=True
    )

    st.subheader("Detected Complaint Anomalies")

    anomalies = analysis[
        analysis["is_anomaly"]
    ].copy()

    if anomalies.empty:

        st.success(
            "No unusual complaint increases were detected "
            "for this selection under the current rules."
        )

    else:

        anomalies["month"] = anomalies[
            "complaint_month"
        ].dt.strftime("%B %Y")

        anomaly_display = anomalies[
            [
                "month",
                "complaint_count",
                "baseline",
                "anomaly_threshold",
                "percentage_change"
            ]
        ].copy()

        anomaly_display = anomaly_display.rename(
            columns={
                "month": "Month",
                "complaint_count": "Actual Complaints",
                "baseline": "Historical Baseline",
                "anomaly_threshold": "Anomaly Threshold",
                "percentage_change": "Change (%)"
            }
        )

        anomaly_display["Historical Baseline"] = (
            anomaly_display["Historical Baseline"].round(1)
        )

        anomaly_display["Anomaly Threshold"] = (
            anomaly_display["Anomaly Threshold"].round(1)
        )

        anomaly_display["Change (%)"] = (
            anomaly_display["Change (%)"].round(1)
        )

        st.dataframe(
            anomaly_display,
            use_container_width=True,
            hide_index=True
        )

        st.warning(
            "An anomaly means complaint volume was unusually high "
            "compared with its historical baseline. It does not "
            "prove misconduct or establish the cause of the increase."
        )

        # --------------------------------------------------
        # SEND TO ALERT MANAGEMENT
        # --------------------------------------------------

        st.subheader("Send Anomaly to Alert Management")

        anomaly_labels = {
            row["complaint_month"].strftime("%B %Y"): index
            for index, row in anomalies.iterrows()
        }

        selected_anomaly_label = st.selectbox(
            "Select an anomaly to create an alert",
            list(anomaly_labels.keys())
        )

        selected_anomaly = anomalies.loc[
            anomaly_labels[selected_anomaly_label]
        ]

        with st.container(border=True):

            st.write(
                f"**Selected period:** {selected_anomaly_label}"
            )

            st.write(
                f"**Observed complaints:** "
                f"{int(selected_anomaly['complaint_count']):,}"
            )

            st.write(
                f"**Historical baseline:** "
                f"{selected_anomaly['baseline']:.1f}"
            )

            st.write(
                f"**Anomaly threshold:** "
                f"{selected_anomaly['anomaly_threshold']:.1f}"
            )

            if st.button(
                "Create Alert from Selected Anomaly",
                type="primary"
            ):

                created = send_anomaly_to_alerts(
                    dimension,
                    selected_value,
                    selected_anomaly
                )

                if created:

                    st.success(
                        "Anomaly successfully sent to Alert Management."
                    )

                else:

                    st.info(
                        "An active matching alert already exists."
                    )

    # --------------------------------------------------
    # MONTHLY DATA TABLE
    # --------------------------------------------------

    st.divider()

    st.markdown(
        '<div class="section-label">DETAILED RECORDS</div>',
        unsafe_allow_html=True
    )

    st.subheader("Monthly Complaint Data")

    monthly_display = analysis.copy()

    monthly_display["complaint_month"] = (
        monthly_display["complaint_month"].dt.strftime("%B %Y")
    )

    monthly_display = monthly_display.rename(
        columns={
            "complaint_month": "Month",
            "complaint_count": "Actual Complaints",
            "baseline": "Six-Month Baseline",
            "anomaly_threshold": "Anomaly Threshold",
            "is_anomaly": "Anomaly Detected",
            "percentage_change": "Change (%)"
        }
    )

    st.dataframe(
        monthly_display[
            [
                "Month",
                "Actual Complaints",
                "Six-Month Baseline",
                "Anomaly Threshold",
                "Anomaly Detected",
                "Change (%)"
            ]
        ].round(1),
        use_container_width=True,
        hide_index=True
    )

    # --------------------------------------------------
    # DOWNLOAD RESULTS
    # --------------------------------------------------

    st.download_button(
        "Download Trend & Anomaly Analysis",
        data=analysis.to_csv(index=False).encode("utf-8"),
        file_name="trend_anomaly_analysis.csv",
        mime="text/csv"
    )

    # --------------------------------------------------
    # METHODOLOGY
    # --------------------------------------------------

    st.divider()

    st.markdown(
        '<div class="section-label">ANALYTICAL FRAMEWORK</div>',
        unsafe_allow_html=True
    )

    st.subheader("Detection Methodology")

    with st.container(border=True):

        st.markdown("""
        **Analysis approach**

        1. Group complaints into calendar months.
        2. Calculate the average complaint volume over the
           preceding six months.
        3. Calculate the standard deviation over those same months.
        4. Set the anomaly threshold to the greatest of:
           - Six-month average plus two standard deviations.
           - 150% of the six-month average.
           - 20 complaints.
        5. Flag a month when its complaint volume meets or exceeds
           that threshold and exceeds the historical baseline.

        **Important limitations**

        - The first six months cannot be evaluated because there
          is not enough historical baseline data.
        - The latest available dataset month may be incomplete.
        - These are statistical screening indicators, not
          validated predictions or proof of misconduct.
        - An analyst should investigate flagged patterns before
          making conclusions.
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
        &nbsp; · &nbsp; TREND & ANOMALY DETECTION
    </div>
    """)


except Exception as error:

    st.error(
        f"Trend & Anomaly Detection error: {error}"
    )

    st.exception(error)
