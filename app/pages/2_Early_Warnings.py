
from pathlib import Path
import textwrap

import altair as alt
import pandas as pd
import streamlit as st


# ============================================================
# 1. CONFIGURATION
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parents[2]

DATA_FILE = (
    PROJECT_DIR
    / "outputs"
    / "phase3_early_warning_indicators_development.csv"
)

st.set_page_config(
    page_title="Early Warnings | CFPB Intelligence",
    page_icon="🚨",
    layout="wide"
)


# ============================================================
# 2. SHARED GLOBAL DESIGN + PAGE-SPECIFIC HERO
# ============================================================

from utils.style import apply_global_styles

apply_global_styles()

# Background, sidebar, typography, KPI cards, panels, buttons,
# and the shared Altair chart theme are controlled by utils/style.py.
# Only this page's unique hero styling remains here.

st.markdown(textwrap.dedent("""
<style>
.warning-hero {
    position: relative;
    overflow: hidden;
    min-height: 270px;
    padding: 36px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    background:
        linear-gradient(
            105deg,
            rgba(27,39,30,0.97),
            rgba(53,75,62,0.91),
            rgba(108,125,91,0.72)
        );
    border: 1px solid rgba(255,255,255,0.35);
    border-radius: 3px;
    box-shadow: 0 18px 40px rgba(28,38,29,0.14);
}

.warning-eyebrow {
    color: #C2CDB8;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 3px;
}

.warning-title {
    color: #F1EEE5;
    font-family: Georgia, "Times New Roman", serif;
    font-size: clamp(40px, 5vw, 62px);
    font-weight: 400;
    margin: 20px 0 12px 0;
}

.warning-description {
    color: #D0D5CB;
    max-width: 680px;
    font-size: 15px;
    line-height: 1.8;
}
</style>
"""), unsafe_allow_html=True)


# ============================================================
# 3. LOAD DATA
# ============================================================

@st.cache_data
def load_data():

    df = pd.read_csv(DATA_FILE)

    df["days_since_received"] = pd.to_numeric(
        df["days_since_received"],
        errors="coerce"
    )

    return df


# ============================================================
# 4. SIDEBAR BRANDING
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

st.sidebar.caption("CONSUMER FINANCIAL COMPLAINT ANALYTICS")

st.sidebar.markdown(
    "Monitor complaint aging, proposed severity signals, "
    "and human review requirements."
)

st.sidebar.markdown("---")


# ============================================================
# 5. PAGE HEADER
# ============================================================

st.html("""
<div class="warning-hero">

    <div class="warning-eyebrow">
        RISK MONITORING / EARLY DETECTION
    </div>

    <div class="warning-title">
        Early-Warning Center.
    </div>

    <div class="warning-description">
        Identify complaints that may require additional attention
        through aging patterns, proposed severity classifications,
        and human-review indicators.
    </div>

</div>
""")

st.markdown("")

st.markdown(
    '<div class="section-label">01 / MONITORING OVERVIEW</div>',
    unsafe_allow_html=True
)

st.header("Warning Overview")

st.caption(
    "Source: Phase 3 development sample | "
    "Rule-based analytical indicators"
)


# ============================================================
# 6. CHECK FILE AND LOAD DATA
# ============================================================

if not DATA_FILE.exists():

    st.error("Early-warning dataset not found.")

    st.stop()

try:

    df = load_data()

    if df.empty:

        st.warning("The early-warning dataset contains no records.")

        st.stop()


    # ========================================================
    # 7. KPI METRICS
    # ========================================================

    total = len(df)

    aging_count = (
        df["aging_indicator"] != "No age-based warning"
    ).sum()

    severity_count = (
        df["severity_indicator"] != "No severity-based warning"
    ).sum()

    human_review = (
        df["requires_human_review"]
        .astype(str)
        .str.lower()
        .isin(["true", "1"])
        .sum()
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Monitored Complaints",
        f"{total:,}"
    )

    c2.metric(
        "Aging Warnings",
        f"{aging_count:,}"
    )

    c3.metric(
        "Severity Warnings",
        f"{severity_count:,}"
    )

    c4.metric(
        "Human Review Flags",
        f"{human_review:,}"
    )

    st.caption(
        "All figures on this page represent the development sample, "
        "not the complete 18-million-record dataset."
    )

    st.divider()


    # ========================================================
    # 8. WARNING DISTRIBUTIONS
    # ========================================================

    st.markdown(
        '<div class="section-label">02 / WARNING DISTRIBUTION</div>',
        unsafe_allow_html=True
    )

    st.header("Warning Signals")

    left, right = st.columns(2)

    with left:

        st.subheader("Aging-Based Indicators")

        aging_summary = (
            df["aging_indicator"]
            .value_counts()
            .rename_axis("Indicator")
            .to_frame("Complaints")
        )

        aging_plot = aging_summary.reset_index()

        aging_chart = (
            alt.Chart(aging_plot)
            .mark_bar(color="#78866B", cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X("Indicator:N", title=None, sort="-y",
                        axis=alt.Axis(labelAngle=-35)),
                y=alt.Y("Complaints:Q", title="Complaints"),
                tooltip=[
                    alt.Tooltip("Indicator:N", title="Aging Indicator"),
                    alt.Tooltip("Complaints:Q", title="Complaints", format=",.0f")
                ]
            )
            .properties(height=400)
        )

        st.altair_chart(
            aging_chart,
            use_container_width=True
        )

    with right:

        st.subheader("Severity-Based Indicators")

        severity_summary = (
            df["severity_indicator"]
            .value_counts()
            .rename_axis("Indicator")
            .to_frame("Complaints")
        )

        severity_plot = severity_summary.reset_index()

        severity_chart = (
            alt.Chart(severity_plot)
            .mark_bar(color="#526B57", cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X("Indicator:N", title=None, sort="-y",
                        axis=alt.Axis(labelAngle=-35)),
                y=alt.Y("Complaints:Q", title="Complaints"),
                tooltip=[
                    alt.Tooltip("Indicator:N", title="Severity Indicator"),
                    alt.Tooltip("Complaints:Q", title="Complaints", format=",.0f")
                ]
            )
            .properties(height=400)
        )

        st.altair_chart(
            severity_chart,
            use_container_width=True
        )

    st.caption(
        "Warning categories are rule-based indicators intended "
        "to prioritize analyst attention."
    )

    st.divider()


    # ========================================================
    # 9. INVESTIGATION FILTERS
    # ========================================================

    st.markdown(
        '<div class="section-label">03 / INVESTIGATION WORKSPACE</div>',
        unsafe_allow_html=True
    )

    st.header("Investigate Warning Signals")

    with st.container(border=True):

        f1, f2 = st.columns(2)

        with f1:

            company = st.text_input(
                "Search Company",
                placeholder="Enter company name"
            )

            age_group = st.selectbox(
                "Complaint Age",
                ["All"] + sorted(
                    df["age_group"].dropna().unique().tolist()
                )
            )

            severity = st.selectbox(
                "Proposed Severity",
                ["All"] + sorted(
                    df["severity_level"].dropna().unique().tolist()
                )
            )

        with f2:

            aging = st.selectbox(
                "Aging Indicator",
                ["All"] + sorted(
                    df["aging_indicator"].dropna().unique().tolist()
                )
            )

            severity_warning = st.selectbox(
                "Severity Indicator",
                ["All"] + sorted(
                    df["severity_indicator"].dropna().unique().tolist()
                )
            )

            review = st.selectbox(
                "Human Review Required",
                ["All", "Yes", "No"]
            )


    # ========================================================
    # 10. APPLY FILTERS
    # ========================================================

    filtered = df.copy()

    if company.strip():

        filtered = filtered[
            filtered["Company"].str.contains(
                company.strip(),
                case=False,
                na=False
            )
        ]

    if age_group != "All":

        filtered = filtered[
            filtered["age_group"] == age_group
        ]

    if severity != "All":

        filtered = filtered[
            filtered["severity_level"] == severity
        ]

    if aging != "All":

        filtered = filtered[
            filtered["aging_indicator"] == aging
        ]

    if severity_warning != "All":

        filtered = filtered[
            filtered["severity_indicator"] == severity_warning
        ]

    if review == "Yes":

        filtered = filtered[
            filtered["requires_human_review"]
            .astype(str)
            .str.lower()
            .isin(["true", "1"])
        ]

    elif review == "No":

        filtered = filtered[
            filtered["requires_human_review"]
            .astype(str)
            .str.lower()
            .isin(["false", "0"])
        ]


    # ========================================================
    # 11. FILTERED RESULTS
    # ========================================================

    st.divider()

    st.markdown(
        '<div class="section-label">04 / FILTERED RECORDS</div>',
        unsafe_allow_html=True
    )

    st.header("Filtered Complaints")

    st.metric(
        "Matching Complaints",
        f"{len(filtered):,}"
    )

    display_columns = [
        "Complaint ID",
        "Company",
        "Business Category",
        "Product",
        "severity_level",
        "days_since_received",
        "age_group",
        "aging_indicator",
        "severity_indicator",
        "requires_human_review"
    ]

    available_columns = [
        column
        for column in display_columns
        if column in filtered.columns
    ]

    st.dataframe(
        filtered[available_columns],
        use_container_width=True,
        hide_index=True
    )


    # ========================================================
    # 12. DOWNLOAD RESULTS
    # ========================================================

    csv = filtered.to_csv(index=False).encode("utf-8")

    st.download_button(
        label="Download Filtered Complaints",
        data=csv,
        file_name="filtered_early_warning_complaints.csv",
        mime="text/csv"
    )

    st.caption(
        "Early-warning indicators are proposed analytical signals. "
        "They support human review and do not establish wrongdoing."
    )


except Exception as error:

    st.error(f"Unable to load early-warning data: {error}")

    st.exception(error)


# ============================================================
# 13. FOOTER
# ============================================================

st.html("""
<div class="footer-note">
    CFPB CONSUMER COMPLAINT DATABASE
    &nbsp; • &nbsp;
    EARLY-WARNING & RISK MONITORING
</div>
""")
