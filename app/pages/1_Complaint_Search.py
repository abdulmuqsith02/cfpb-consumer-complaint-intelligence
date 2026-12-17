
from pathlib import Path
import textwrap

import duckdb
import pandas as pd
import streamlit as st


# ============================================================
# 1. CONFIGURATION
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parents[2]

DATA_FILE = (
    PROJECT_DIR
    / "outputs"
    / "phase3_enriched_complaints_final.parquet"
)

st.set_page_config(
    page_title="Complaint Search | CFPB Intelligence",
    page_icon="🔎",
    layout="wide"
)


# ============================================================
# 2. SHARED GLOBAL DESIGN + PAGE-SPECIFIC COMPONENTS
# ============================================================

from utils.style import apply_global_styles

apply_global_styles()

# Keep only the page-specific hero and complaint-detail styling here.
# Background, sidebar, typography, KPI cards, panels, buttons, and shared
# chart styling are controlled centrally by app/utils/style.py.

st.markdown(textwrap.dedent("""
<style>
.search-hero {
    position: relative;
    overflow: hidden;
    min-height: 260px;
    padding: 35px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    background:
        linear-gradient(
            100deg,
            rgba(19,29,23,0.96),
            rgba(45,66,49,0.90),
            rgba(93,111,84,0.72)
        );
    border: 1px solid rgba(255,255,255,0.35);
    border-radius: 3px;
    box-shadow: 0 18px 40px rgba(28,38,29,0.14);
}

.search-hero::after {
    content: "";
    position: absolute;
    right: 7%;
    top: 12%;
    width: 30%;
    height: 76%;
    border: 1px solid rgba(232,229,218,0.25);
    transform: skewY(-8deg);
    pointer-events: none;
}

.search-hero-content {
    position: relative;
    z-index: 2;
}

.search-eyebrow {
    color: #C2CDB8;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 3px;
}

.search-title {
    color: #F1EEE5;
    font-family: Georgia, "Times New Roman", serif;
    font-size: clamp(40px, 5vw, 62px);
    font-weight: 400;
    margin: 20px 0 12px 0;
}

.search-description {
    color: #D0D5CB;
    max-width: 650px;
    font-size: 15px;
    line-height: 1.8;
}

.detail-label {
    color: #78816F;
    font-size: 10px;
    font-weight: 750;
    letter-spacing: 1.3px;
    text-transform: uppercase;
}

.detail-value {
    color: #26382C;
    font-size: 15px;
    font-weight: 600;
    overflow-wrap: anywhere;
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
# 4. COMPLAINT SEARCH FUNCTION
# ============================================================

def search_complaints(
    complaint_id,
    company,
    state,
    product,
    severity,
    issue,
    limit
):

    con = get_connection()

    conditions = []
    parameters = []

    if complaint_id.strip():

        conditions.append(
            'CAST("Complaint ID" AS VARCHAR) = ?'
        )

        parameters.append(complaint_id.strip())

    if company.strip():

        conditions.append(
            '"Company" ILIKE ?'
        )

        parameters.append(
            f"%{company.strip()}%"
        )

    if state.strip():

        conditions.append(
            '"State" ILIKE ?'
        )

        parameters.append(
            f"%{state.strip()}%"
        )

    if product.strip():

        conditions.append(
            '"Product" ILIKE ?'
        )

        parameters.append(
            f"%{product.strip()}%"
        )

    if severity != "All":

        conditions.append(
            '"severity_level" = ?'
        )

        parameters.append(severity)

    if issue.strip():

        conditions.append(
            '"Issue" ILIKE ?'
        )

        parameters.append(
            f"%{issue.strip()}%"
        )

    where_clause = (
        "WHERE " + " AND ".join(conditions)
        if conditions
        else ""
    )

    query = f"""
        SELECT
            "Complaint ID",
            "Date received",
            "Company",
            "State",
            "Product",
            "Issue",
            "Sub-issue",
            "Business Category",
            "severity_level",
            "severity_rationale",
            "Company response to consumer",
            "Timely response?",
            "requires_human_review"

        FROM complaints

        {where_clause}

        ORDER BY "Date received" DESC

        LIMIT ?
    """

    parameters.append(limit)

    return con.execute(query, parameters).df()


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
st.sidebar.caption("CONSUMER FINANCIAL COMPLAINT ANALYTICS")
st.sidebar.markdown(
    "Search and investigate individual complaint records."
)
st.sidebar.markdown("---")


# ============================================================
# 6. PAGE HEADER
# ============================================================

st.html("""
<div class="search-hero">
    <div class="search-hero-content">

        <div class="search-eyebrow">
            INVESTIGATION WORKSPACE / RECORD DISCOVERY
        </div>

        <div class="search-title">
            Complaint Search.
        </div>

        <div class="search-description">
            Explore individual consumer complaints across the
            enriched database. Investigate company responses,
            complaint classifications, and potential review flags.
        </div>

    </div>
</div>
""")

st.markdown("")
st.markdown(
    '<div class="section-label">01 / DATABASE EXPLORER</div>',
    unsafe_allow_html=True
)

st.header("Find a Complaint")

st.caption(
    "Search the complete Phase 3 enriched dataset containing "
    "18,091,520 complaint records."
)


# ============================================================
# 7. SEARCH FILTERS
# ============================================================

with st.form("complaint_search_form"):

    st.subheader("Search Filters")

    col1, col2 = st.columns(2)

    with col1:

        complaint_id = st.text_input(
            "Complaint ID",
            placeholder="Enter exact complaint ID"
        )

        company = st.text_input(
            "Company",
            placeholder="e.g. Experian"
        )

        state = st.text_input(
            "State",
            placeholder="e.g. TX"
        )

    with col2:

        product = st.text_input(
            "Financial Product",
            placeholder="Enter product name"
        )

        severity = st.selectbox(
            "Proposed Severity",
            [
                "All",
                "Critical",
                "High",
                "Medium",
                "Low",
                "Review required"
            ]
        )

        issue = st.text_input(
            "Complaint Issue",
            placeholder="Enter issue keyword"
        )

    limit = st.selectbox(
        "Maximum Results",
        [25, 50, 100]
    )

    submitted = st.form_submit_button(
        "Search Complaints  →",
        type="primary",
        use_container_width=True
    )


# ============================================================
# 8. SEARCH RESULTS
# ============================================================

if submitted:

    try:

        with st.spinner("Searching complaint database..."):

            results = search_complaints(
                complaint_id,
                company,
                state,
                product,
                severity,
                issue,
                limit
            )

        st.divider()

        st.markdown(
            '<div class="section-label">02 / SEARCH OUTPUT</div>',
            unsafe_allow_html=True
        )

        st.header("Search Results")

        if results.empty:

            st.warning(
                "No complaints found. Try changing your search filters."
            )

        else:

            st.success(
                f"Found {len(results):,} matching complaints "
                f"(showing up to {limit:,} records)."
            )

            # RESULTS TABLE

            display_columns = [
                "Complaint ID",
                "Date received",
                "Company",
                "State",
                "Product",
                "Issue",
                "severity_level"
            ]

            st.dataframe(
                results[display_columns],
                use_container_width=True,
                hide_index=True
            )

            # DOWNLOAD RESULTS

            csv_data = results.to_csv(index=False).encode("utf-8")

            st.download_button(
                label="Download Search Results (CSV)",
                data=csv_data,
                file_name="cfpb_complaint_search_results.csv",
                mime="text/csv"
            )

            st.divider()

            # =================================================
            # 9. INDIVIDUAL COMPLAINT DETAILS
            # =================================================

            st.markdown(
                '<div class="section-label">03 / CASE INVESTIGATION</div>',
                unsafe_allow_html=True
            )

            st.header("Individual Complaint Details")

            selected_id = st.selectbox(
                "Select a complaint ID",
                results["Complaint ID"].astype(str).tolist()
            )

            selected = results[
                results["Complaint ID"].astype(str) == selected_id
            ].iloc[0]

            # KEY INDICATORS

            a, b, c = st.columns(3)

            a.metric(
                "Complaint ID",
                str(selected["Complaint ID"])
            )

            b.metric(
                "Proposed Severity",
                str(selected["severity_level"])
            )

            review_required = selected["requires_human_review"]

            c.metric(
                "Human Review Required",
                "Yes" if (
                    pd.notna(review_required) and bool(review_required)
                ) else "No"
            )

            st.divider()

            # COMPLAINT INFORMATION

            st.subheader("Complaint Information")

            left, right = st.columns(2)

            with left:

                st.markdown(
                    '<div class="detail-label">Company</div>',
                    unsafe_allow_html=True
                )

                st.markdown(
                    f'<div class="detail-value">{selected["Company"]}</div>',
                    unsafe_allow_html=True
                )

                st.markdown("")

                st.markdown(
                    '<div class="detail-label">Date Received</div>',
                    unsafe_allow_html=True
                )

                st.write(selected["Date received"])

                st.markdown(
                    '<div class="detail-label">State</div>',
                    unsafe_allow_html=True
                )

                st.write(selected["State"])

                st.markdown(
                    '<div class="detail-label">Financial Product</div>',
                    unsafe_allow_html=True
                )

                st.write(selected["Product"])

            with right:

                st.markdown(
                    '<div class="detail-label">Business Category</div>',
                    unsafe_allow_html=True
                )

                st.write(selected["Business Category"])

                st.markdown(
                    '<div class="detail-label">Complaint Issue</div>',
                    unsafe_allow_html=True
                )

                st.write(selected["Issue"])

                st.markdown(
                    '<div class="detail-label">Complaint Sub-Issue</div>',
                    unsafe_allow_html=True
                )

                st.write(selected["Sub-issue"])

            st.divider()

            # CLASSIFICATION EXPLANATION

            st.subheader("Classification Explanation")

            rationale = selected["severity_rationale"]

            if pd.notna(rationale) and str(rationale).strip():

                st.info(str(rationale))

            else:

                st.caption("No classification explanation available.")

            # COMPANY RESPONSE

            st.subheader("Company Response")

            response = selected["Company response to consumer"]

            if pd.notna(response) and str(response).strip():

                st.write(str(response))

            else:

                st.caption("No response information available.")

            # RESPONSE STATUS

            response_col1, response_col2 = st.columns(2)

            with response_col1:

                st.markdown(
                    '<div class="detail-label">Timely Response</div>',
                    unsafe_allow_html=True
                )

                st.write(selected["Timely response?"])

            with response_col2:

                st.markdown(
                    '<div class="detail-label">Human Review Flag</div>',
                    unsafe_allow_html=True
                )

                st.write(
                    "Yes" if (
                        pd.notna(review_required) and bool(review_required)
                    ) else "No"
                )

            st.caption(
                "Severity classifications are proposed analytical labels, "
                "not official CFPB ratings."
            )

    except Exception as error:

        st.error(f"Search failed: {error}")
        st.exception(error)


else:

    st.info(
        "Enter one or more search filters and select "
        "'Search Complaints' to investigate records."
    )


# ============================================================
# 10. FOOTER
# ============================================================

st.html("""
<div class="footer-note">
    CFPB CONSUMER COMPLAINT DATABASE
    &nbsp; • &nbsp;
    COMPLAINT SEARCH & INVESTIGATION
</div>
""")
