
from pathlib import Path
import sqlite3

import pandas as pd
import streamlit as st


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parents[2]

DATA_FILE = (
    PROJECT_DIR
    / "outputs"
    / "phase3_human_review_suggestions_development.csv"
)

DB_DIR = PROJECT_DIR / "database"
DB_DIR.mkdir(exist_ok=True)

DB_FILE = DB_DIR / "human_review.db"

st.set_page_config(
    page_title="Human Review | CFPB Intelligence",
    page_icon="👥",
    layout="wide"
)

from utils.style import apply_global_styles
apply_global_styles()


# --------------------------------------------------
# PAGE-SPECIFIC STYLES
# --------------------------------------------------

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
    max-width: 780px;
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


# --------------------------------------------------
# SIDEBAR BRANDING
# --------------------------------------------------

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
    "Analyst workspace for complaint assessment, "
    "review decisions, and follow-up tracking."
)


# --------------------------------------------------
# DATABASE SETUP
# --------------------------------------------------

def initialize_database():
    with sqlite3.connect(DB_FILE) as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS human_reviews (
                complaint_id TEXT PRIMARY KEY,
                review_status TEXT NOT NULL,
                reviewer TEXT NOT NULL,
                review_notes TEXT,
                suggested_action TEXT,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)


def load_reviews():
    with sqlite3.connect(DB_FILE) as con:
        return pd.read_sql_query(
            "SELECT * FROM human_reviews",
            con
        )


def save_review(
    complaint_id,
    status,
    reviewer,
    notes,
    suggested_action
):
    with sqlite3.connect(DB_FILE) as con:
        con.execute("""
            INSERT INTO human_reviews (
                complaint_id,
                review_status,
                reviewer,
                review_notes,
                suggested_action,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)

            ON CONFLICT(complaint_id)
            DO UPDATE SET
                review_status = excluded.review_status,
                reviewer = excluded.reviewer,
                review_notes = excluded.review_notes,
                suggested_action = excluded.suggested_action,
                updated_at = CURRENT_TIMESTAMP
        """, (
            complaint_id,
            status,
            reviewer,
            notes,
            suggested_action
        ))


# --------------------------------------------------
# LOAD COMPLAINT DATA
# --------------------------------------------------

@st.cache_data
def load_data():
    df = pd.read_csv(
        DATA_FILE,
        dtype={"Complaint ID": str}
    )

    df["requires_human_review"] = (
        df["requires_human_review"]
        .astype(str)
        .str.lower()
        .isin(["true", "1"])
    )

    return df


# --------------------------------------------------
# HERO
# --------------------------------------------------

st.html("""
<div style="
    background: linear-gradient(115deg, #263b32 0%, #3d5747 100%);
    border-radius: 18px;
    padding: 34px 38px;
    margin-bottom: 28px;
    box-shadow: 0 8px 24px rgba(37, 55, 44, 0.12);
">
    <div class="hero-label">ANALYST WORKSPACE · PHASE 3</div>
    <div class="hero-title">Human Review Center</div>
    <div class="hero-description">
        Review flagged consumer complaints, document analyst decisions,
        and maintain a record of review outcomes.
    </div>
</div>
""")


# --------------------------------------------------
# INITIALIZE APPLICATION
# --------------------------------------------------

if not DATA_FILE.exists():
    st.error("Human-review dataset not found.")
    st.stop()

initialize_database()

try:
    df = load_data()
    reviews = load_reviews()

    if df.empty:
        st.warning("The human-review dataset contains no records.")
        st.stop()

    # --------------------------------------------------
    # MERGE REVIEW STATUS
    # --------------------------------------------------

    review_status_map = dict(zip(
        reviews["complaint_id"].astype(str),
        reviews["review_status"]
    ))

    df["review_status"] = (
        df["Complaint ID"]
        .astype(str)
        .map(review_status_map)
        .fillna("Pending")
    )

    # --------------------------------------------------
    # REVIEW OVERVIEW
    # --------------------------------------------------

    st.markdown(
        '<div class="section-label">REVIEW ACTIVITY</div>',
        unsafe_allow_html=True
    )
    st.subheader("Review Overview")

    total = len(df)

    pending = (
        df["review_status"] == "Pending"
    ).sum()

    completed = (
        df["review_status"] == "Reviewed - No further action"
    ).sum()

    followup = (
        df["review_status"] == "Follow-up required"
    ).sum()

    escalated = (
        df["review_status"] == "Escalated"
    ).sum()

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Review Queue", f"{total:,}")
    c2.metric("Pending", f"{pending:,}")
    c3.metric("Reviewed", f"{completed:,}")
    c4.metric("Escalated", f"{escalated:,}")

    st.metric("Follow-up Required", f"{followup:,}")

    st.caption(
        "Queue figures represent the Phase 3 development sample. "
        "Analyst decisions are stored locally in SQLite."
    )

    st.divider()

    # --------------------------------------------------
    # FILTERS
    # --------------------------------------------------

    st.markdown(
        '<div class="section-label">INVESTIGATION</div>',
        unsafe_allow_html=True
    )
    st.subheader("Find Complaints for Review")

    with st.container(border=True):

        f1, f2 = st.columns(2)

        with f1:
            company = st.text_input(
                "Company",
                placeholder="Search company"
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

        with f2:
            suggested_action = st.selectbox(
                "Suggested Action",
                ["All"] + sorted(
                    df["suggested_review_action"]
                    .dropna()
                    .astype(str)
                    .unique()
                    .tolist()
                )
            )

            status_filter = st.selectbox(
                "Review Status",
                [
                    "All",
                    "Pending",
                    "Reviewed - No further action",
                    "Follow-up required",
                    "Escalated",
                    "Classification correction needed"
                ]
            )

    filtered = df.copy()

    if company.strip():
        filtered = filtered[
            filtered["Company"].str.contains(
                company.strip(),
                case=False,
                na=False
            )
        ]

    if severity != "All":
        filtered = filtered[
            filtered["severity_level"] == severity
        ]

    if suggested_action != "All":
        filtered = filtered[
            filtered["suggested_review_action"]
            == suggested_action
        ]

    if status_filter != "All":
        filtered = filtered[
            filtered["review_status"] == status_filter
        ]

    st.write(f"Matching complaints: **{len(filtered):,}**")

    display_columns = [
        "Complaint ID",
        "Company",
        "severity_level",
        "days_since_received",
        "suggested_review_action",
        "review_status"
    ]

    st.dataframe(
        filtered[display_columns].head(100),
        use_container_width=True,
        hide_index=True
    )

    st.caption("Showing a maximum of 100 matching complaints.")

    st.divider()

    # --------------------------------------------------
    # INDIVIDUAL COMPLAINT REVIEW
    # --------------------------------------------------

    st.markdown(
        '<div class="section-label">INDIVIDUAL ASSESSMENT</div>',
        unsafe_allow_html=True
    )
    st.subheader("Inspect and Review a Complaint")

    if filtered.empty:
        st.info("No complaints match the selected filters.")

    else:
        selected_id = st.selectbox(
            "Select Complaint ID",
            filtered["Complaint ID"].astype(str).tolist()
        )

        selected = filtered[
            filtered["Complaint ID"].astype(str) == selected_id
        ].iloc[0]

        left, right = st.columns(2)

        with left:
            with st.container(border=True):
                st.markdown("#### Complaint Information")
                st.write("**Company:**", selected["Company"])
                st.write("**Product:**", selected["Product"])
                st.write("**Issue:**", selected["Issue"])
                st.write("**Sub-issue:**", selected["Sub-issue"])
                st.write(
                    "**Business Category:**",
                    selected["Business Category"]
                )

        with right:
            with st.container(border=True):
                st.markdown("#### System Assessment")
                st.write("**Proposed Severity:**", selected["severity_level"])
                st.write("**Complaint Age:**", selected["age_group"])
                st.write(
                    "**Days Since Received:**",
                    selected["days_since_received"]
                )
                st.write(
                    "**Aging Indicator:**",
                    selected["aging_indicator"]
                )
                st.write(
                    "**Severity Indicator:**",
                    selected["severity_indicator"]
                )
                st.write(
                    "**Suggested Action:**",
                    selected["suggested_review_action"]
                )

        # --------------------------------------------------
        # EXISTING REVIEW DETAILS
        # --------------------------------------------------

        existing = reviews[
            reviews["complaint_id"].astype(str) == selected_id
        ]

        if not existing.empty:
            previous = existing.iloc[0]

            default_status = previous["review_status"]
            default_reviewer = previous["reviewer"]

            default_notes = previous["review_notes"]
            if pd.isna(default_notes):
                default_notes = ""
            else:
                default_notes = str(default_notes)

        else:
            default_status = "Pending"
            default_reviewer = ""
            default_notes = ""

        statuses = [
            "Pending",
            "Reviewed - No further action",
            "Follow-up required",
            "Escalated",
            "Classification correction needed"
        ]

        if default_status not in statuses:
            default_status = "Pending"

        st.markdown("#### Record Analyst Decision")

        with st.container(border=True):
            with st.form(f"human_review_form_{selected_id}"):

                new_status = st.selectbox(
                    "Review Decision",
                    statuses,
                    index=statuses.index(default_status)
                )

                reviewer = st.text_input(
                    "Reviewer Name",
                    value=default_reviewer,
                    placeholder="Enter analyst name"
                )

                notes = st.text_area(
                    "Review Notes",
                    value=default_notes,
                    placeholder=(
                        "Enter observations or reasons "
                        "for your decision..."
                    ),
                    height=130
                )

                save = st.form_submit_button(
                    "Save Review Decision",
                    type="primary",
                    use_container_width=True
                )

                if save:
                    if not reviewer.strip():
                        st.error("Please enter the reviewer name.")

                    else:
                        save_review(
                            selected_id,
                            new_status,
                            reviewer.strip(),
                            notes.strip(),
                            selected["suggested_review_action"]
                        )

                        st.success(
                            "Review decision saved successfully."
                        )

                        st.rerun()

    # --------------------------------------------------
    # REVIEW HISTORY
    # --------------------------------------------------

    st.divider()

    st.markdown(
        '<div class="section-label">DECISION RECORDS</div>',
        unsafe_allow_html=True
    )
    st.subheader("Saved Review History")

    updated_reviews = load_reviews()

    if updated_reviews.empty:
        st.info("No analyst decisions have been recorded yet.")

    else:
        history = updated_reviews.sort_values(
            "updated_at",
            ascending=False
        )

        st.dataframe(
            history,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "Download Review History",
            history.to_csv(index=False).encode("utf-8"),
            file_name="human_review_history.csv",
            mime="text/csv"
        )

    st.caption(
        "Analyst decisions are stored locally. "
        "System-generated recommendations remain separate "
        "from actual analyst decisions."
    )

    st.html("""
    <div style="
        margin-top: 35px;
        padding-top: 18px;
        border-top: 1px solid #d4d0c5;
        color: #788575;
        font-size: 12px;
        text-align: center;">
        CFPB CONSUMER COMPLAINT INTELLIGENCE
        &nbsp; · &nbsp; HUMAN REVIEW WORKSPACE
    </div>
    """)

except Exception as error:
    st.error(f"Human Review Center error: {error}")
    st.exception(error)
