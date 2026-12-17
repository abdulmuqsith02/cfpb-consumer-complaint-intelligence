
from pathlib import Path
import sqlite3

import pandas as pd
import streamlit as st


# ==================================================
# 1. CONFIGURATION
# ==================================================

ROOT = Path(__file__).resolve().parents[2]

DB_DIR = ROOT / "database"
DB_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DB_DIR / "human_review.db"

SOURCE_PATH = (
    ROOT
    / "outputs"
    / "phase3_human_review_suggestions_development.csv"
)

st.set_page_config(
    page_title="Complaint Archive",
    page_icon="🗄️",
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
    "Maintain a local archive of reviewed complaints "
    "for future reference."
)


# ==================================================
# 4. DATABASE CONNECTION
# ==================================================

def get_connection():
    return sqlite3.connect(DB_PATH)


def initialize_archive_table():

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS complaint_archive (
                complaint_id TEXT PRIMARY KEY,
                reviewer TEXT,
                archive_reason TEXT,
                archived_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()


# ==================================================
# 5. LOAD DATA
# ==================================================

@st.cache_data
def load_complaints():

    return pd.read_csv(
        SOURCE_PATH,
        dtype={"Complaint ID": str}
    )


def load_archived_records():

    with get_connection() as conn:

        return pd.read_sql_query("""
            SELECT *
            FROM complaint_archive
            ORDER BY archived_at DESC
        """, conn)


def load_reviewed_records():

    with get_connection() as conn:

        return pd.read_sql_query("""
            SELECT
                complaint_id,
                reviewer,
                review_status
            FROM human_reviews
            WHERE review_status != 'Pending'
            ORDER BY updated_at DESC
        """, conn)


# ==================================================
# 6. DATABASE INITIALIZATION
# ==================================================

initialize_archive_table()


# ==================================================
# 7. FILE CHECK
# ==================================================

if not SOURCE_PATH.exists():

    st.error(
        "The Phase 3 human-review dataset could not be found."
    )

    st.stop()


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
    <div class="hero-label">RECORD MANAGEMENT · PHASE 3</div>
    <div class="hero-title">Complaint Archive</div>
    <div class="hero-description">
        Preserve reviewed complaints for future reference.
        Manage archived records, document archive reasons,
        and restore records when they need further attention.
    </div>
</div>
""")


# ==================================================
# 9. MAIN APPLICATION
# ==================================================

try:

    complaints = load_complaints()
    archived = load_archived_records()

    # --------------------------------------------------
    # KPI METRICS
    # --------------------------------------------------

    st.markdown(
        '<div class="section-label">ARCHIVE OVERVIEW</div>',
        unsafe_allow_html=True
    )

    st.subheader("Archive Summary")

    total_archived = len(archived)
    total_available = len(complaints)

    total_not_archived = max(
        total_available - total_archived,
        0
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Archived Complaints",
        f"{total_archived:,}"
    )

    col2.metric(
        "Available Development Records",
        f"{total_available:,}"
    )

    col3.metric(
        "Not Archived",
        f"{total_not_archived:,}"
    )

    st.caption(
        "Archive records are stored locally in SQLite. "
        "Archiving does not modify or delete original CFPB records."
    )

    st.divider()

    # --------------------------------------------------
    # ARCHIVE A COMPLAINT
    # --------------------------------------------------

    st.markdown(
        '<div class="section-label">RECORD PRESERVATION</div>',
        unsafe_allow_html=True
    )

    st.subheader("Archive a Reviewed Complaint")

    reviewed = load_reviewed_records()

    if reviewed.empty:

        st.info(
            "No reviewed complaints are available yet. "
            "Complete a review in the Human Review Center first."
        )

    else:

        reviewed["complaint_id"] = (
            reviewed["complaint_id"].astype(str)
        )

        archived_ids = set(
            archived["complaint_id"].astype(str)
        )

        eligible = reviewed[
            ~reviewed["complaint_id"].isin(archived_ids)
        ].copy()

        if eligible.empty:

            st.info(
                "All currently reviewed complaints have been archived."
            )

        else:

            with st.container(border=True):

                complaint_options = eligible[
                    "complaint_id"
                ].tolist()

                selected_id = st.selectbox(
                    "Select a reviewed complaint",
                    complaint_options
                )

                selected_review = eligible[
                    eligible["complaint_id"] == selected_id
                ].iloc[0]

                complaint_match = complaints[
                    complaints["Complaint ID"].astype(str)
                    == selected_id
                ]

                if not complaint_match.empty:

                    record = complaint_match.iloc[0]

                    st.markdown("#### Complaint Details")

                    detail1, detail2 = st.columns(2)

                    with detail1:
                        st.write(
                            "**Company:**",
                            record.get("Company", "N/A")
                        )

                        st.write(
                            "**Issue:**",
                            record.get("Issue", "N/A")
                        )

                    with detail2:
                        st.write(
                            "**Proposed Severity:**",
                            record.get("severity_level", "N/A")
                        )

                        st.write(
                            "**Review Status:**",
                            selected_review["review_status"]
                        )

                else:

                    st.warning(
                        "Complaint details could not be matched "
                        "to the development dataset."
                    )

                reviewer_default = selected_review["reviewer"]

                if pd.isna(reviewer_default):
                    reviewer_default = ""

                reviewer = st.text_input(
                    "Archived by",
                    value=str(reviewer_default)
                )

                reason = st.text_area(
                    "Archive Reason",
                    placeholder=(
                        "Explain why this complaint is being "
                        "archived..."
                    ),
                    height=110
                )

                if st.button(
                    "Archive Complaint",
                    type="primary"
                ):

                    if not reason.strip():

                        st.error(
                            "Please enter an archive reason."
                        )

                    else:

                        try:

                            with get_connection() as conn:

                                conn.execute("""
                                    INSERT INTO complaint_archive (
                                        complaint_id,
                                        reviewer,
                                        archive_reason
                                    )
                                    VALUES (?, ?, ?)
                                """, (
                                    selected_id,
                                    reviewer.strip(),
                                    reason.strip()
                                ))

                                conn.commit()

                            st.success(
                                "Complaint archived successfully."
                            )

                            st.rerun()

                        except sqlite3.IntegrityError:

                            st.warning(
                                "This complaint is already archived."
                            )

    st.divider()

    # --------------------------------------------------
    # ARCHIVED RECORDS
    # --------------------------------------------------

    st.markdown(
        '<div class="section-label">PRESERVED RECORDS</div>',
        unsafe_allow_html=True
    )

    st.subheader("Archived Complaint Records")

    if archived.empty:

        st.info(
            "No complaints have been archived yet."
        )

    else:

        search_id = st.text_input(
            "Search archived complaints by Complaint ID",
            placeholder="Enter a complaint ID"
        )

        display_archived = archived.copy()

        if search_id.strip():

            display_archived = display_archived[
                display_archived["complaint_id"].str.contains(
                    search_id.strip(),
                    case=False,
                    na=False
                )
            ]

        st.write(
            f"Matching archived records: "
            f"**{len(display_archived):,}**"
        )

        if display_archived.empty:

            st.info(
                "No archived complaints match that Complaint ID."
            )

        else:

            st.dataframe(
                display_archived,
                use_container_width=True,
                hide_index=True
            )

            st.download_button(
                "Download Archive CSV",
                data=display_archived.to_csv(
                    index=False
                ).encode("utf-8"),
                file_name="complaint_archive.csv",
                mime="text/csv"
            )

            # --------------------------------------------------
            # RESTORE AN ARCHIVED COMPLAINT
            # --------------------------------------------------

            st.divider()

            st.markdown(
                '<div class="section-label">RECORD RESTORATION</div>',
                unsafe_allow_html=True
            )

            st.subheader("Restore an Archived Complaint")

            with st.container(border=True):

                restore_id = st.selectbox(
                    "Select a complaint to restore",
                    display_archived["complaint_id"].tolist()
                )

                st.caption(
                    "Restoring removes the archive entry only. "
                    "It does not delete the original complaint "
                    "or its analyst review history."
                )

                if st.button("Restore Complaint"):

                    with get_connection() as conn:

                        conn.execute(
                            """
                            DELETE FROM complaint_archive
                            WHERE complaint_id = ?
                            """,
                            (restore_id,)
                        )

                        conn.commit()

                    st.success(
                        "Complaint restored from the archive."
                    )

                    st.rerun()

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
        &nbsp; · &nbsp; COMPLAINT ARCHIVE
    </div>
    """)


except Exception as error:

    st.error(
        f"Complaint Archive error: {error}"
    )

    st.exception(error)
