
from pathlib import Path
import sqlite3

import pandas as pd
import streamlit as st
import altair as alt


# ==================================================
# 1. CONFIGURATION
# ==================================================

PROJECT_DIR = Path(__file__).resolve().parents[2]

COMPANY_FILE = (
    PROJECT_DIR
    / "outputs"
    / "phase3_company_monitoring_development.csv"
)

DB_DIR = PROJECT_DIR / "database"
DB_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DB_DIR / "human_review.db"

st.set_page_config(
    page_title="Alert Management",
    page_icon="🚨",
    layout="wide"
)

from utils.style import apply_global_styles, display_table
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
    "Generate, assign, monitor, and resolve "
    "complaint-related operational alerts."
)


# ==================================================
# 4. DATABASE CONNECTION
# ==================================================

def get_connection():
    return sqlite3.connect(DB_PATH)


def initialize_database():

    with get_connection() as conn:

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


# ==================================================
# 5. LOAD COMPANY MONITORING DATA
# ==================================================

@st.cache_data
def load_company_data():

    return pd.read_csv(COMPANY_FILE)


# ==================================================
# 6. ALERT RULES
# ==================================================

ALERT_RULES = {

    "Complaints unresolved for 30+ days": {
        "column": "in_progress_30_plus_days",
        "priority": "Medium",
        "description": (
            "Company has unresolved complaints aged "
            "30 days or more."
        )
    },

    "Complaints unresolved for 60+ days": {
        "column": "in_progress_60_plus_days",
        "priority": "High",
        "description": (
            "Company has unresolved complaints aged "
            "60 days or more."
        )
    },

    "Complaints unresolved for 90+ days": {
        "column": "in_progress_90_plus_days",
        "priority": "Critical",
        "description": (
            "Company has unresolved complaints aged "
            "90 days or more."
        )
    },

    "Critical severity complaints": {
        "column": "critical_count",
        "priority": "High",
        "description": (
            "Company has critical-severity complaints "
            "in the development sample."
        )
    },

    "High severity complaints": {
        "column": "high_count",
        "priority": "Medium",
        "description": (
            "Company has high-severity complaints "
            "in the development sample."
        )
    }
}


# ==================================================
# 7. LOAD ALERTS
# ==================================================

def load_alerts():

    with get_connection() as conn:

        return pd.read_sql_query("""
            SELECT *
            FROM alerts
            ORDER BY
                CASE alert_priority
                    WHEN 'Critical' THEN 1
                    WHEN 'High' THEN 2
                    WHEN 'Medium' THEN 3
                    ELSE 4
                END,
                created_at DESC
        """, conn)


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
    <div class="hero-label">OPERATIONAL MONITORING · PHASE 3</div>
    <div class="hero-title">Alert Management Center</div>
    <div class="hero-description">
        Monitor potential complaint risks, generate alerts from
        company-level indicators, assign alerts to analysts,
        and track their resolution.
    </div>
</div>
""")


# ==================================================
# 9. FILE CHECK AND INITIALIZATION
# ==================================================

if not COMPANY_FILE.exists():

    st.error(
        "Company monitoring data could not be found."
    )

    st.stop()


initialize_database()

try:

    company_data = load_company_data()

    if company_data.empty:

        st.warning(
            "The company monitoring dataset contains no records."
        )

        st.stop()

    # ==================================================
    # 10. KPI OVERVIEW
    # ==================================================

    alerts = load_alerts()

    total_alerts = len(alerts)

    open_alerts = (
        len(alerts[alerts["status"] == "Open"])
        if not alerts.empty else 0
    )

    acknowledged_alerts = (
        len(alerts[alerts["status"] == "Acknowledged"])
        if not alerts.empty else 0
    )

    resolved_alerts = (
        len(alerts[alerts["status"] == "Resolved"])
        if not alerts.empty else 0
    )

    critical_alerts = (
        len(alerts[alerts["alert_priority"] == "Critical"])
        if not alerts.empty else 0
    )

    st.markdown(
        '<div class="section-label">ALERT ACTIVITY</div>',
        unsafe_allow_html=True
    )

    st.subheader("Alert Overview")

    c1, c2, c3, c4, c5 = st.columns(5)

    c1.metric(
        "Total Alerts",
        f"{total_alerts:,}"
    )

    c2.metric(
        "Open",
        f"{open_alerts:,}"
    )

    c3.metric(
        "Acknowledged",
        f"{acknowledged_alerts:,}"
    )

    c4.metric(
        "Resolved",
        f"{resolved_alerts:,}"
    )

    c5.metric(
        "Critical Priority",
        f"{critical_alerts:,}"
    )

    st.caption(
        "Alert counts include all records in the local alert database."
    )

    # ==================================================
    # 11. GENERATE NEW ALERTS
    # ==================================================

    st.divider()

    st.markdown(
        '<div class="section-label">ALERT GENERATION</div>',
        unsafe_allow_html=True
    )

    st.subheader("Generate Alerts")

    st.caption(
        "Select an indicator and threshold to identify companies "
        "that meet the selected alert condition."
    )

    with st.container(border=True):

        rule_name = st.selectbox(
            "Select Alert Condition",
            list(ALERT_RULES.keys())
        )

        selected_rule = ALERT_RULES[rule_name]

        threshold = st.number_input(
            "Minimum number of complaints required",
            min_value=1,
            max_value=100000,
            value=1,
            step=1
        )

        st.write(
            f"**Assigned alert priority:** "
            f"{selected_rule['priority']}"
        )

        st.caption(
            selected_rule["description"]
        )

        if st.button(
            "Generate Alerts",
            type="primary"
        ):

            metric_column = selected_rule["column"]

            if metric_column not in company_data.columns:

                st.error(
                    f"The required column '{metric_column}' "
                    "was not found in the monitoring file."
                )

            elif "Company" not in company_data.columns:

                st.error(
                    "The Company column was not found "
                    "in the monitoring file."
                )

            else:

                metric_values = pd.to_numeric(
                    company_data[metric_column],
                    errors="coerce"
                ).fillna(0)

                matches = company_data[
                    metric_values >= threshold
                ].copy()

                generated = 0
                skipped = 0

                with get_connection() as conn:

                    for _, row in matches.iterrows():

                        company = str(row["Company"])
                        metric_value = int(
                            pd.to_numeric(
                                row[metric_column],
                                errors="coerce"
                            )
                        )

                        # Avoid duplicate active alerts.

                        existing = conn.execute("""
                            SELECT alert_id
                            FROM alerts
                            WHERE company = ?
                              AND alert_type = ?
                              AND status != 'Resolved'
                            LIMIT 1
                        """, (
                            company,
                            rule_name
                        )).fetchone()

                        if existing:

                            skipped += 1
                            continue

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
                            company,
                            rule_name,
                            metric_value,
                            int(threshold),
                            selected_rule["priority"],
                            selected_rule["description"]
                        ))

                        generated += 1

                    conn.commit()

                st.success(
                    f"{generated:,} new alerts generated. "
                    f"{skipped:,} existing active alerts skipped."
                )

                st.rerun()

    # ==================================================
    # 12. ALERT PRIORITY DISTRIBUTION
    # ==================================================

    st.divider()

    st.markdown(
        '<div class="section-label">PRIORITY ANALYSIS</div>',
        unsafe_allow_html=True
    )

    st.subheader("Alert Priority Distribution")

    alerts = load_alerts()

    if not alerts.empty:

        priority_counts = (
            alerts["alert_priority"]
            .value_counts()
            .reindex(
                ["Critical", "High", "Medium"],
                fill_value=0
            )
        )

        priority_chart_data = (
            priority_counts.rename_axis("Priority")
            .reset_index(name="Alert Count")
        )

        priority_chart = (
            alt.Chart(priority_chart_data)
            .mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
            .encode(
                x=alt.X(
                    "Priority:N",
                    sort=["Critical", "High", "Medium"],
                    title="Alert Priority"
                ),
                y=alt.Y("Alert Count:Q", title="Number of Alerts"),
                color=alt.Color("Priority:N", legend=None),
                tooltip=[
                    alt.Tooltip("Priority:N", title="Priority"),
                    alt.Tooltip("Alert Count:Q", title="Alerts", format=",")
                ]
            )
            .properties(height=400)
        )

        with st.container(border=True):
            st.altair_chart(priority_chart, use_container_width=True)

    else:

        st.info(
            "No alerts have been generated yet. "
            "Use the alert generator above to create your first alerts."
        )

    # ==================================================
    # 13. FILTER ALERTS
    # ==================================================

    st.divider()

    st.markdown(
        '<div class="section-label">ALERT REGISTER</div>',
        unsafe_allow_html=True
    )

    st.subheader("Manage Alert Register")

    if not alerts.empty:

        with st.container(border=True):

            f1, f2, f3 = st.columns(3)

            with f1:

                status_filter = st.selectbox(
                    "Filter by Status",
                    [
                        "All",
                        "Open",
                        "Acknowledged",
                        "Resolved"
                    ]
                )

            with f2:

                priority_filter = st.selectbox(
                    "Filter by Priority",
                    [
                        "All",
                        "Critical",
                        "High",
                        "Medium"
                    ]
                )

            with f3:

                company_filter = st.text_input(
                    "Search Company",
                    placeholder="Enter company name"
                )

        filtered = alerts.copy()

        if status_filter != "All":

            filtered = filtered[
                filtered["status"] == status_filter
            ]

        if priority_filter != "All":

            filtered = filtered[
                filtered["alert_priority"] == priority_filter
            ]

        if company_filter.strip():

            filtered = filtered[
                filtered["company"].str.contains(
                    company_filter.strip(),
                    case=False,
                    na=False
                )
            ]

        st.write(
            f"Matching alerts: **{len(filtered):,}**"
        )

        if filtered.empty:

            st.info(
                "No alerts match the selected filters."
            )

        else:

            display_table(
                filtered,
                use_container_width=True,
                hide_index=True
            )

        st.download_button(
            "Download Alert Register",
            data=filtered.to_csv(
                index=False
            ).encode("utf-8"),
            file_name="complaint_alert_register.csv",
            mime="text/csv"
        )

    else:

        filtered = pd.DataFrame()

        st.info(
            "The alert register is empty. "
            "Generate an alert to begin tracking."
        )

    # ==================================================
    # 14. UPDATE ALERT STATUS
    # ==================================================

    st.divider()

    st.markdown(
        '<div class="section-label">ANALYST WORKFLOW</div>',
        unsafe_allow_html=True
    )

    st.subheader("Manage an Alert")

    if not alerts.empty:

        alert_options = {
            (
                f"#{row['alert_id']} | "
                f"{row['company']} | "
                f"{row['alert_type']}"
            ): int(row["alert_id"])

            for _, row in alerts.iterrows()
        }

        with st.container(border=True):

            selected_label = st.selectbox(
                "Select Alert",
                list(alert_options.keys())
            )

            selected_alert_id = alert_options[selected_label]

            selected_alert = alerts[
                alerts["alert_id"] == selected_alert_id
            ].iloc[0]

            st.markdown("#### Selected Alert Details")

            d1, d2 = st.columns(2)

            with d1:

                st.write(
                    "**Company:**",
                    selected_alert["company"]
                )

                st.write(
                    "**Alert Type:**",
                    selected_alert["alert_type"]
                )

                st.write(
                    "**Priority:**",
                    selected_alert["alert_priority"]
                )

            with d2:

                st.write(
                    "**Metric Value:**",
                    selected_alert["metric_value"]
                )

                st.write(
                    "**Threshold:**",
                    selected_alert["threshold_value"]
                )

                st.write(
                    "**Current Status:**",
                    selected_alert["status"]
                )

            if pd.notna(selected_alert["description"]):

                st.write(
                    "**Description:**",
                    selected_alert["description"]
                )

            current_assignee = selected_alert["assigned_to"]

            if pd.isna(current_assignee):
                current_assignee = ""

            allowed_statuses = [
                "Open",
                "Acknowledged",
                "Resolved"
            ]

            current_status = selected_alert["status"]

            if current_status not in allowed_statuses:
                current_status = "Open"

            with st.form("update_alert_form"):

                assigned_to = st.text_input(
                    "Assign to Analyst",
                    value=str(current_assignee)
                )

                new_status = st.selectbox(
                    "Update Status",
                    allowed_statuses,
                    index=allowed_statuses.index(current_status)
                )

                submitted = st.form_submit_button(
                    "Save Alert Update",
                    type="primary",
                    use_container_width=True
                )

                if submitted:

                    with get_connection() as conn:

                        conn.execute("""
                            UPDATE alerts
                            SET
                                assigned_to = ?,
                                status = ?,
                                updated_at = CURRENT_TIMESTAMP
                            WHERE alert_id = ?
                        """, (
                            assigned_to.strip(),
                            new_status,
                            selected_alert_id
                        ))

                        conn.commit()

                    st.success(
                        "Alert updated successfully."
                    )

                    st.rerun()

    else:

        st.info(
            "Generate an alert before managing it."
        )

    # ==================================================
    # 15. METHODOLOGY
    # ==================================================

    st.divider()

    st.markdown(
        '<div class="section-label">OPERATIONAL FRAMEWORK</div>',
        unsafe_allow_html=True
    )

    st.subheader("Alert Management Methodology")

    with st.container(border=True):

        st.markdown("""
        **How alerts work**

        1. The system reads company monitoring indicators from
           the development sample.
        2. An analyst selects an alert condition and threshold.
        3. Companies meeting the threshold are identified.
        4. New alerts are stored in the local SQLite database.
        5. Analysts can assign, acknowledge, and resolve alerts.

        **Priority interpretation**

        - Critical: 90+ day unresolved complaint indicator.
        - High: 60+ day unresolved complaint indicator or critical
          severity complaint indicator.
        - Medium: 30+ day unresolved complaint indicator or
          high severity complaint indicator.

        These are proposed operational alert priorities, not
        official CFPB risk ratings or findings of wrongdoing.
        """)

    st.caption(
        "Alert source: Phase 3 company monitoring development sample. "
        "Alert history: Local SQLite database."
    )

    # ==================================================
    # 16. FOOTER
    # ==================================================

    st.html("""
    <div style="
        margin-top: 35px;
        padding-top: 18px;
        border-top: 1px solid #d4d0c5;
        color: #788575;
        font-size: 12px;
        text-align: center;">
        CFPB CONSUMER COMPLAINT INTELLIGENCE
        &nbsp; · &nbsp; ALERT MANAGEMENT CENTER
    </div>
    """)


except Exception as error:

    st.error(
        f"Alert Management error: {error}"
    )

    st.exception(error)
