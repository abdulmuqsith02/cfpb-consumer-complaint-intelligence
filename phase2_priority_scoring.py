
import duckdb
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INPUT_FILE = BASE_DIR / "outputs" / "phase2_categorized_complaints.parquet"
OUTPUT_FILE = BASE_DIR / "outputs" / "phase2_prioritized_complaints.parquet"
SUMMARY_FILE = BASE_DIR / "outputs" / "priority_summary.csv"
AGING_FILE = BASE_DIR / "outputs" / "in_progress_aging_summary.csv"

# Use the dataset's latest date as the historical reference date
AS_OF_DATE = "2026-09-30"

con = duckdb.connect()
con.execute("SET memory_limit='3GB'")
con.execute("SET threads=2")

print("PHASE 2.3 — PRIORITY SCORING")
print("=" * 55)
print("Reading categorized complaints...")

con.execute("""
    CREATE OR REPLACE TABLE prioritized AS
    SELECT
        *,
        CASE
            WHEN "Company response to consumer" = 'In progress'
            THEN date_diff(
                'day',
                TRY_CAST("Date received" AS DATE),
                DATE '2026-09-30'
            )
            ELSE NULL
        END AS "Age in Days",

        CASE
            WHEN "Company response to consumer" <> 'In progress'
                OR "Company response to consumer" IS NULL
                THEN 'Not in progress'

            WHEN date_diff(
                'day',
                TRY_CAST("Date received" AS DATE),
                DATE '2026-09-30'
            ) >= 30
                THEN 'High'

            WHEN date_diff(
                'day',
                TRY_CAST("Date received" AS DATE),
                DATE '2026-09-30'
            ) >= 15
                THEN 'Medium'

            ELSE 'Low'
        END AS "Priority",

        CASE
            WHEN "Timely response?" = 'No' THEN 'Late response'
            WHEN "Timely response?" = 'Yes' THEN 'Timely response'
            ELSE 'Unknown'
        END AS "Timeliness Flag"

    FROM read_parquet(?)
""", [str(INPUT_FILE)])

# Save the complete prioritized dataset
con.execute("""
    COPY prioritized
    TO ?
    (FORMAT PARQUET, COMPRESSION ZSTD)
""", [str(OUTPUT_FILE)])

# Priority distribution
con.execute("""
    COPY (
        SELECT
            "Priority",
            COUNT(*) AS complaint_count,
            ROUND(
                COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (),
                2
            ) AS percentage
        FROM prioritized
        GROUP BY "Priority"
        ORDER BY
            CASE "Priority"
                WHEN 'High' THEN 1
                WHEN 'Medium' THEN 2
                WHEN 'Low' THEN 3
                ELSE 4
            END
    )
    TO ?
    (HEADER, DELIMITER ',')
""", [str(SUMMARY_FILE)])

# Aging summary for in-progress complaints
con.execute("""
    COPY (
        SELECT
            "Priority",
            COUNT(*) AS complaint_count,
            ROUND(AVG("Age in Days"), 1) AS average_age_days,
            MEDIAN("Age in Days") AS median_age_days,
            MIN("Age in Days") AS minimum_age_days,
            MAX("Age in Days") AS maximum_age_days
        FROM prioritized
        WHERE "Priority" IN ('High', 'Medium', 'Low')
        GROUP BY "Priority"
        ORDER BY
            CASE "Priority"
                WHEN 'High' THEN 1
                WHEN 'Medium' THEN 2
                WHEN 'Low' THEN 3
            END
    )
    TO ?
    (HEADER, DELIMITER ',')
""", [str(AGING_FILE)])

# Validate record counts and priority totals
total = con.execute(
    "SELECT COUNT(*) FROM prioritized"
).fetchone()[0]

in_progress = con.execute("""
    SELECT COUNT(*)
    FROM prioritized
    WHERE "Priority" IN ('High', 'Medium', 'Low')
""").fetchone()[0]

high_medium_low = con.execute("""
    SELECT
        SUM(CASE WHEN "Priority" = 'High' THEN 1 ELSE 0 END),
        SUM(CASE WHEN "Priority" = 'Medium' THEN 1 ELSE 0 END),
        SUM(CASE WHEN "Priority" = 'Low' THEN 1 ELSE 0 END)
    FROM prioritized
""").fetchone()

print("\nPRIORITY SUMMARY")
print("=" * 55)
print(con.execute(
    "SELECT * FROM read_csv_auto(?)",
    [str(SUMMARY_FILE)]
).df().to_string(index=False))

print("\nIN-PROGRESS AGING SUMMARY")
print("=" * 55)
print(con.execute(
    "SELECT * FROM read_csv_auto(?)",
    [str(AGING_FILE)]
).df().to_string(index=False))

print("\nVALIDATION")
print("=" * 55)
print(f"Total records: {total:,}")
print(f"In-progress records assigned a priority: {in_progress:,}")
print(f"High: {high_medium_low[0]:,}")
print(f"Medium: {high_medium_low[1]:,}")
print(f"Low: {high_medium_low[2]:,}")
print(f"Reference date: {AS_OF_DATE}")

assert total == 18_091_520, "Unexpected total record count"
assert in_progress == 617_525, "In-progress count does not match Phase 2.2 inspection"

print("\nOUTPUT FILES")
print(OUTPUT_FILE)
print(SUMMARY_FILE)
print(AGING_FILE)

con.close()
print("\nPhase 2.3 completed successfully.")
