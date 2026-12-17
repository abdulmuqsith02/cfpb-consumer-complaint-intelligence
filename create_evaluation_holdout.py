from pathlib import Path
import duckdb

BASE = Path(__file__).resolve().parent

SOURCE = BASE / "outputs" / "phase2_categorized_complaints.parquet"
DEVELOPMENT = BASE / "data" / "complaints_development_200k_v2.parquet"

OUTPUT = BASE / "data" / "complaints_evaluation_holdout_50k.parquet"
SUMMARY = BASE / "data" / "evaluation_holdout_summary.txt"

TARGET_SIZE = 50_000

def sql_path(path):
    return str(path).replace("'", "''")

print("1. Connecting to DuckDB...")
con = duckdb.connect()
con.execute("SET memory_limit = '3GB'")
con.execute("SET threads = 2")
con.execute("SET preserve_insertion_order = false")

source_path = sql_path(SOURCE)
development_path = sql_path(DEVELOPMENT)
output_path = sql_path(OUTPUT)

print("\n2. Validating development dataset...")
dev_count = con.execute(
    f"SELECT COUNT(*) FROM read_parquet('{development_path}')"
).fetchone()[0]

dev_unique = con.execute(
    f"""SELECT COUNT(DISTINCT "Complaint ID")
        FROM read_parquet('{development_path}')"""
).fetchone()[0]

print(f"Development records: {dev_count:,}")
print(f"Unique development IDs: {dev_unique:,}")

if dev_count != 200_000 or dev_unique != 200_000:
    raise ValueError("Development dataset validation failed.")

print("\n3. Selecting 50,000 non-overlapping evaluation records...")
print("Using reservoir sampling with fixed seed 42.")

con.execute(f"""
    CREATE TABLE evaluation_holdout AS
    SELECT *
    FROM (
        SELECT c.*
        FROM read_parquet('{source_path}') c
        ANTI JOIN read_parquet('{development_path}') d
          ON c."Complaint ID" = d."Complaint ID"
    ) eligible
    USING SAMPLE reservoir({TARGET_SIZE} ROWS)
    REPEATABLE (42)
""")

print("\n4. Validating evaluation dataset...")
holdout_count = con.execute(
    "SELECT COUNT(*) FROM evaluation_holdout"
).fetchone()[0]

holdout_unique = con.execute(
    'SELECT COUNT(DISTINCT "Complaint ID") FROM evaluation_holdout'
).fetchone()[0]

overlap = con.execute(f"""
    SELECT COUNT(*)
    FROM evaluation_holdout h
    INNER JOIN read_parquet('{development_path}') d
      ON h."Complaint ID" = d."Complaint ID"
""").fetchone()[0]

missing_ids, missing_categories, missing_dates = con.execute("""
    SELECT
        COUNT(*) FILTER (WHERE "Complaint ID" IS NULL),
        COUNT(*) FILTER (WHERE "Business Category" IS NULL),
        COUNT(*) FILTER (WHERE "Date received" IS NULL)
    FROM evaluation_holdout
""").fetchone()

print(f"Holdout records: {holdout_count:,}")
print(f"Unique holdout IDs: {holdout_unique:,}")
print(f"Overlap with development: {overlap:,}")
print(f"Missing IDs: {missing_ids:,}")
print(f"Missing categories: {missing_categories:,}")
print(f"Missing received dates: {missing_dates:,}")

if holdout_count != TARGET_SIZE:
    raise ValueError("Holdout does not contain exactly 50,000 records.")
if holdout_unique != TARGET_SIZE or overlap != 0:
    raise ValueError("Uniqueness or overlap validation failed.")
if missing_ids or missing_categories or missing_dates:
    raise ValueError("Missing required fields detected.")

print("\n5. Saving holdout...")
con.execute(f"""
    COPY evaluation_holdout
    TO '{output_path}'
    (FORMAT PARQUET, COMPRESSION ZSTD)
""")

print("\n6. Creating distribution reports...")
category = con.execute("""
    SELECT "Business Category" AS category, COUNT(*) AS complaints
    FROM evaluation_holdout
    GROUP BY 1 ORDER BY complaints DESC
""").df()

year = con.execute("""
    SELECT YEAR("Date received") AS year, COUNT(*) AS complaints
    FROM evaluation_holdout
    GROUP BY 1 ORDER BY 1
""").df()

status = con.execute("""
    SELECT
        COALESCE("Company response to consumer", 'Missing status')
            AS complaint_status,
        COUNT(*) AS complaints
    FROM evaluation_holdout
    GROUP BY 1 ORDER BY complaints DESC
""").df()

company_count = con.execute("""
    SELECT COUNT(DISTINCT Company)
    FROM evaluation_holdout
""").fetchone()[0]

summary = f"""
EVALUATION HOLDOUT SUMMARY
==================================================
Records: {holdout_count:,}
Unique complaint IDs: {holdout_unique:,}
Overlap with development: {overlap:,}
Distinct companies: {company_count:,}
Missing complaint IDs: {missing_ids:,}
Missing categories: {missing_categories:,}
Missing received dates: {missing_dates:,}

CATEGORY DISTRIBUTION
{category.to_string(index=False)}

YEAR DISTRIBUTION
{year.to_string(index=False)}

COMPLAINT STATUS DISTRIBUTION
{status.to_string(index=False)}

Sampling method: Reservoir sampling from the full eligible
population after excluding the development dataset.
Fixed seed: 42.
"""

SUMMARY.write_text(summary, encoding="utf-8")
print(summary)

print("EVALUATION HOLDOUT CREATED")
print(f"Dataset: {OUTPUT}")
print(f"Summary: {SUMMARY}")

con.close()
