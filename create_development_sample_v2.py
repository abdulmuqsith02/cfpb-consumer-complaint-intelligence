from pathlib import Path
import duckdb
import pandas as pd
import math

BASE = Path(__file__).resolve().parent

SOURCE = BASE / "outputs" / "phase2_categorized_complaints.parquet"
MAPPING = BASE / "outputs" / "severity_mapping.csv"

OUTPUT = BASE / "data" / "complaints_development_200k_v2.parquet"
REPORT = BASE / "data" / "complaints_sampling_report_v2.csv"
SUMMARY = BASE / "data" / "complaints_sampling_summary_v2.txt"

TARGET_SIZE = 200_000
EXHAUSTIVE_CATEGORY = "Other Financial Services"

def allocate_largest_remainder(frame, total, count_col):
    """Allocate an exact total proportionally using largest remainders."""
    counts = frame[count_col].astype(int)
    exact = counts / counts.sum() * total
    quotas = exact.apply(math.floor).astype(int)

    remaining = total - int(quotas.sum())
    remainders = (exact - quotas).sort_values(ascending=False)

    for index in remainders.index[:remaining]:
        quotas.loc[index] += 1

    return quotas

def sql_path(path):
    return str(path).replace("'", "''")

print("1. Connecting to DuckDB...")
con = duckdb.connect()
con.execute("SET memory_limit = '3GB'")
con.execute("SET threads = 2")

print("\n2. Loading categorized complaints and severity rules...")
con.execute(f"""
    CREATE TABLE enriched AS
    SELECT
        c.*,
        COALESCE(s.severity_level, 'Review required') AS severity_level,
        COALESCE(s.severity_rationale, 'No specific severity rule matched') AS severity_rationale,
        COALESCE(s.classification_basis, 'Manual review') AS classification_basis,
        s.severity_points,
        COALESCE(s.requires_human_review, TRUE) AS requires_human_review
    FROM read_parquet('{sql_path(SOURCE)}') c
    LEFT JOIN read_csv_auto('{sql_path(MAPPING)}') s
      ON c.Issue IS NOT DISTINCT FROM s.Issue
     AND c."Sub-issue" IS NOT DISTINCT FROM s."Sub-issue"
""")

source_count = con.execute(
    'SELECT COUNT(*) FROM enriched'
).fetchone()[0]

unique_ids = con.execute(
    'SELECT COUNT(DISTINCT "Complaint ID") FROM enriched'
).fetchone()[0]

print(f"Source records: {source_count:,}")
print(f"Unique complaint IDs: {unique_ids:,}")

if source_count != unique_ids:
    raise ValueError("Complaint IDs are not unique. Stopping.")

print("\n3. Calculating category quotas...")
category_counts = con.execute("""
    SELECT "Business Category" AS category, COUNT(*) AS record_count
    FROM enriched
    GROUP BY 1
    ORDER BY 1
""").df()

other = category_counts[
    category_counts["category"] == EXHAUSTIVE_CATEGORY
]

if len(other) != 1:
    raise ValueError("Expected Other Financial Services category was not found.")

other_count = int(other.iloc[0]["record_count"])

if other_count > TARGET_SIZE:
    raise ValueError("Other Financial Services exceeds the target sample size.")

remaining_target = TARGET_SIZE - other_count

other_categories = category_counts[
    category_counts["category"] != EXHAUSTIVE_CATEGORY
].copy()

if len(other_categories) == 0:
    raise ValueError("No other categories were found.")

other_categories["quota"] = allocate_largest_remainder(
    other_categories,
    remaining_target,
    "record_count"
)

category_quotas = dict(zip(
    other_categories["category"],
    other_categories["quota"].astype(int)
))
category_quotas[EXHAUSTIVE_CATEGORY] = other_count

print("Category quotas:")
for category, count in category_quotas.items():
    print(f"  {category}: {count:,}")

if sum(category_quotas.values()) != TARGET_SIZE:
    raise ValueError("Category quotas do not total 200,000.")

print("\n4. Allocating quotas within category, severity, and status...")
strata = con.execute("""
    SELECT
        "Business Category" AS category,
        severity_level,
        COALESCE("Company response to consumer", 'Missing status') AS complaint_status,
        COUNT(*) AS record_count
    FROM enriched
    GROUP BY 1, 2, 3
""").df()

quota_rows = []

for category, category_quota in category_quotas.items():
    group = strata[strata["category"] == category].copy()

    if group.empty:
        continue

    group["quota"] = allocate_largest_remainder(
        group,
        category_quota,
        "record_count"
    )

    for _, row in group.iterrows():
        quota_rows.append({
            "category": row["category"],
            "severity_level": row["severity_level"],
            "complaint_status": row["complaint_status"],
            "quota": int(row["quota"])
        })

quotas = pd.DataFrame(quota_rows)

if int(quotas["quota"].sum()) != TARGET_SIZE:
    raise ValueError("Stratum quotas do not total 200,000.")

con.register("sampling_quotas", quotas)

print(f"Number of strata: {len(quotas)}")
print(f"Total quota: {quotas['quota'].sum():,}")

print("\n5. Selecting records deterministically...")
con.execute("""
    CREATE TABLE development_sample AS
    SELECT selected.* EXCLUDE (sample_rank)
    FROM (
        SELECT
            e.*,
            COALESCE(e."Company response to consumer", 'Missing status')
                AS sampling_status,
            ROW_NUMBER() OVER (
                PARTITION BY
                    e."Business Category",
                    e.severity_level,
                    COALESCE(e."Company response to consumer", 'Missing status')
                ORDER BY md5(CAST(e."Complaint ID" AS VARCHAR))
            ) AS sample_rank
        FROM enriched e
    ) selected
    INNER JOIN sampling_quotas q
      ON selected."Business Category" = q.category
     AND selected.severity_level = q.severity_level
     AND selected.sampling_status = q.complaint_status
    WHERE selected.sample_rank <= q.quota
""")

selected_count = con.execute(
    "SELECT COUNT(*) FROM development_sample"
).fetchone()[0]

selected_unique = con.execute(
    'SELECT COUNT(DISTINCT "Complaint ID") FROM development_sample'
).fetchone()[0]

print(f"Selected records: {selected_count:,}")
print(f"Unique IDs: {selected_unique:,}")

if selected_count != TARGET_SIZE or selected_unique != TARGET_SIZE:
    raise ValueError("Sample size or unique ID validation failed.")

print("\n6. Saving revised development dataset...")
con.execute(f"""
    COPY development_sample
    TO '{sql_path(OUTPUT)}'
    (FORMAT PARQUET, COMPRESSION ZSTD)
""")

print("\n7. Creating sampling reports...")
category_report = con.execute("""
    SELECT "Business Category" AS category, COUNT(*) AS complaints
    FROM development_sample
    GROUP BY 1
    ORDER BY complaints DESC
""").df()

severity_report = con.execute("""
    SELECT severity_level, COUNT(*) AS complaints
    FROM development_sample
    GROUP BY 1
    ORDER BY complaints DESC
""").df()

status_report = con.execute("""
    SELECT
        COALESCE("Company response to consumer", 'Missing status')
            AS complaint_status,
        COUNT(*) AS complaints
    FROM development_sample
    GROUP BY 1
    ORDER BY complaints DESC
""").df()

year_report = con.execute("""
    SELECT
        YEAR("Date received") AS year,
        COUNT(*) AS complaints
    FROM development_sample
    GROUP BY 1
    ORDER BY 1
""").df()

company_count = con.execute("""
    SELECT COUNT(DISTINCT Company)
    FROM development_sample
""").fetchone()[0]

con.execute(f"""
    COPY (
        SELECT
            "Business Category" AS category,
            severity_level,
            COALESCE("Company response to consumer", 'Missing status')
                AS complaint_status,
            COUNT(*) AS selected_records
        FROM development_sample
        GROUP BY 1, 2, 3
        ORDER BY 1, 2, 3
    )
    TO '{sql_path(REPORT)}'
    (HEADER, DELIMITER ',')
""")

missing_check = con.execute("""
    SELECT
        COUNT(*) FILTER (WHERE "Complaint ID" IS NULL) AS missing_ids,
        COUNT(*) FILTER (WHERE "Business Category" IS NULL) AS missing_categories,
        COUNT(*) FILTER (WHERE "Date received" IS NULL) AS missing_dates
    FROM development_sample
""").fetchone()

lines = [
    "REVISED DEVELOPMENT SAMPLE — SAMPLING SUMMARY",
    "=" * 55,
    f"Total records: {selected_count:,}",
    f"Unique complaint IDs: {selected_unique:,}",
    f"Distinct companies: {company_count:,}",
    f"Other Financial Services records included: {other_count:,}",
    "",
    "CATEGORY DISTRIBUTION",
    category_report.to_string(index=False),
    "",
    "SEVERITY DISTRIBUTION",
    severity_report.to_string(index=False),
    "",
    "STATUS DISTRIBUTION",
    status_report.to_string(index=False),
    "",
    "YEAR DISTRIBUTION",
    year_report.to_string(index=False),
    "",
    "VALIDATION",
    f"Missing complaint IDs: {missing_check[0]}",
    f"Missing categories: {missing_check[1]}",
    f"Missing received dates: {missing_check[2]}",
    "",
    "Note: This is a development sample with all Other Financial Services",
    "records included. It is not a purely proportional population sample."
]

SUMMARY.write_text("\n".join(lines), encoding="utf-8")

print("\n" + "\n".join(lines))
print("\nREVISED DEVELOPMENT SAMPLE CREATED")
print(f"Dataset: {OUTPUT}")
print(f"Strata report: {REPORT}")
print(f"Summary report: {SUMMARY}")

con.close()
