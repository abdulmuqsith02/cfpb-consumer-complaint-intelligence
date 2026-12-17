
from pathlib import Path
import duckdb
import pandas as pd
import matplotlib.pyplot as plt
import re

# ==========================================================
# CFPB PHASE 1: DATA CLEANING AND EXPLORATORY DATA ANALYSIS
# ==========================================================

BASE = Path(__file__).resolve().parent
INPUT = BASE / "data" / "complaints.csv"
OUTPUT = BASE / "outputs"
CHARTS = OUTPUT / "charts"
TEMP = OUTPUT / "duckdb_temp"

OUTPUT.mkdir(exist_ok=True)
CHARTS.mkdir(exist_ok=True)
TEMP.mkdir(exist_ok=True)

PARQUET = OUTPUT / "cleaned_complaints.parquet"

if not INPUT.exists():
    raise FileNotFoundError(f"Dataset not found: {INPUT}")

print("=" * 65)
print("CFPB PHASE 1: DATA CLEANING AND INITIAL ANALYSIS")
print("=" * 65)

# ----------------------------------------------------------
# 1. CONFIGURE DUCKDB FOR 8 GB MACBOOK
# ----------------------------------------------------------

con = duckdb.connect()

con.execute("SET memory_limit = '3GB'")
con.execute("SET threads = 2")
con.execute(f"SET temp_directory = '{TEMP.as_posix()}'")
con.execute("SET max_temp_directory_size = '8GB'")

# ----------------------------------------------------------
# 2. READ ORIGINAL DATA
# ----------------------------------------------------------

print("\n[1/7] Reading original dataset...")

file_path = INPUT.as_posix().replace("'", "''")

con.execute(f"""
    CREATE VIEW raw_data AS
    SELECT *
    FROM read_csv(
        '{file_path}',
        header = true,
        all_varchar = true
    )
""")

columns = [
    row[0] for row in
    con.execute("DESCRIBE raw_data").fetchall()
]

total_records = con.execute(
    "SELECT COUNT(*) FROM raw_data"
).fetchone()[0]

print(f"Total records: {total_records:,}")
print(f"Total columns: {len(columns)}")

# ----------------------------------------------------------
# 3. DATA CLEANING
# ----------------------------------------------------------

print("\n[2/7] Cleaning and standardizing data...")

def quote_identifier(name):
    return '"' + name.replace('"', '""') + '"'

expressions = []

for col in columns:

    q = quote_identifier(col)

    if col.lower() in ["date received", "date sent to company"]:

        expressions.append(f"""
            TRY_CAST(
                NULLIF(TRIM({q}), '')
                AS DATE
            ) AS {q}
        """)

    else:

        expressions.append(f"""
            NULLIF(
                NULLIF(
                    NULLIF(
                        NULLIF(
                            NULLIF(TRIM(CAST({q} AS VARCHAR)), ''),
                            'N/A'
                        ),
                        'NA'
                    ),
                    'NULL'
                ),
                'null'
            ) AS {q}
        """)

select_expression = ", ".join(expressions)

# Do not remove complaint records during initial cleaning.
# Duplicate IDs are measured separately for review.

if PARQUET.exists():
    print("Removing previous Parquet output...")
    PARQUET.unlink()

parquet_path = PARQUET.as_posix().replace("'", "''")

con.execute(f"""
    COPY (
        SELECT {select_expression}
        FROM raw_data
    )
    TO '{parquet_path}'
    (FORMAT PARQUET, COMPRESSION ZSTD)
""")

print("Cleaned Parquet file created.")

# ----------------------------------------------------------
# 4. ANALYZE CLEANED DATA
# ----------------------------------------------------------

print("\n[3/7] Creating cleaned analytical view...")

parquet_sql = parquet_path.replace("'", "''")

con.execute(f"""
    CREATE VIEW clean_data AS
    SELECT *
    FROM read_parquet('{parquet_sql}')
""")

clean_count = con.execute(
    "SELECT COUNT(*) FROM clean_data"
).fetchone()[0]

# Data quality: missing values
print("Checking missing values...")

missing_results = []

for col in columns:

    q = quote_identifier(col)

    result = con.execute(f"""
        SELECT COUNT(*)
        FROM clean_data
        WHERE {q} IS NULL
    """).fetchone()[0]

    missing_results.append({
        "column": col,
        "missing_count": result,
        "missing_percentage": round(
            result / clean_count * 100, 2
        )
    })

missing_df = pd.DataFrame(missing_results)
missing_df = missing_df.sort_values(
    "missing_percentage", ascending=False
)

missing_df.to_csv(
    OUTPUT / "missing_values.csv",
    index=False
)

# Duplicate complaint IDs
duplicate_count = con.execute("""
    SELECT
        COUNT(*) - COUNT(DISTINCT "Complaint ID")
    FROM clean_data
""").fetchone()[0]

# Date statistics
date_stats = con.execute("""
    SELECT
        MIN("Date received"),
        MAX("Date received"),
        COUNT("Date received")
    FROM clean_data
""").fetchone()

# Company statistics
company_stats = con.execute("""
    SELECT
        COUNT(DISTINCT Company),
        COUNT(*) FILTER (
            WHERE Company IS NULL
        )
    FROM clean_data
""").fetchone()

# ----------------------------------------------------------
# 5. EXPORT SUMMARY TABLES
# ----------------------------------------------------------

print("\n[4/7] Creating summary tables...")

def export_summary(sql, filename):
    df = con.execute(sql).df()
    df.to_csv(OUTPUT / filename, index=False)
    return df

# Products
products = export_summary("""
    SELECT
        Product,
        COUNT(*) AS complaint_count
    FROM clean_data
    GROUP BY Product
    ORDER BY complaint_count DESC
""", "product_summary.csv")

# Issues
issues = export_summary("""
    SELECT
        Issue,
        COUNT(*) AS complaint_count
    FROM clean_data
    GROUP BY Issue
    ORDER BY complaint_count DESC
""", "issue_summary.csv")

# Sub-issues
subissues = export_summary("""
    SELECT
        "Sub-issue" AS sub_issue,
        COUNT(*) AS complaint_count
    FROM clean_data
    GROUP BY 1
    ORDER BY complaint_count DESC
""", "sub_issue_summary.csv")

# Companies
companies = export_summary("""
    SELECT
        Company,
        COUNT(*) AS complaint_count
    FROM clean_data
    GROUP BY Company
    ORDER BY complaint_count DESC
    LIMIT 100
""", "company_summary.csv")

# Response status
statuses = export_summary("""
    SELECT
        "Company response to consumer" AS response_status,
        COUNT(*) AS complaint_count
    FROM clean_data
    GROUP BY 1
    ORDER BY complaint_count DESC
""", "response_status_summary.csv")

# Timely responses
timely = export_summary("""
    SELECT
        "Timely response?" AS timely_response,
        COUNT(*) AS complaint_count
    FROM clean_data
    GROUP BY 1
    ORDER BY complaint_count DESC
""", "timely_response_summary.csv")

# Yearly trends
yearly = export_summary("""
    SELECT
        YEAR("Date received") AS year,
        COUNT(*) AS complaint_count
    FROM clean_data
    WHERE "Date received" IS NOT NULL
    GROUP BY 1
    ORDER BY 1
""", "yearly_complaints.csv")

# Monthly trends
monthly = export_summary("""
    SELECT
        DATE_TRUNC('month', "Date received") AS month,
        COUNT(*) AS complaint_count
    FROM clean_data
    WHERE "Date received" IS NOT NULL
    GROUP BY 1
    ORDER BY 1
""", "monthly_complaints.csv")

# ----------------------------------------------------------
# 6. GENERATE CHARTS
# ----------------------------------------------------------

print("\n[5/7] Generating visualizations...")

def save_bar_chart(df, x, y, title, xlabel, ylabel, filename,
                   horizontal=False):

    plt.figure(figsize=(12, 7))

    if horizontal:
        data = df.sort_values(y, ascending=True)
        plt.barh(data[x].astype(str), data[y])
    else:
        plt.bar(df[x].astype(str), df[y])
        plt.xticks(rotation=45, ha="right")

    plt.title(title)
    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    plt.tight_layout()
    plt.savefig(CHARTS / filename, dpi=200)
    plt.close()

# Chart 1: Yearly complaint trend
plt.figure(figsize=(12, 6))
plt.plot(
    yearly["year"],
    yearly["complaint_count"],
    marker="o"
)
plt.title("CFPB Consumer Complaints by Year")
plt.xlabel("Year")
plt.ylabel("Number of Complaints")
plt.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig(CHARTS / "01_yearly_trend.png", dpi=200)
plt.close()

# Chart 2: Monthly complaint trend
plt.figure(figsize=(14, 6))
plt.plot(
    pd.to_datetime(monthly["month"]),
    monthly["complaint_count"]
)
plt.title("Monthly Consumer Complaint Trends")
plt.xlabel("Month")
plt.ylabel("Number of Complaints")
plt.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig(CHARTS / "02_monthly_trend.png", dpi=200)
plt.close()

# Chart 3: Top complaint issues
save_bar_chart(
    issues.head(15),
    "Issue",
    "complaint_count",
    "Top 15 Consumer Complaint Issues",
    "Complaint Issue",
    "Number of Complaints",
    "03_top_issues.png",
    horizontal=True
)

# Chart 4: Product distribution
save_bar_chart(
    products.head(12),
    "Product",
    "complaint_count",
    "Top Consumer Financial Products",
    "Product",
    "Number of Complaints",
    "04_product_distribution.png",
    horizontal=True
)

# Chart 5: Company response status
save_bar_chart(
    statuses,
    "response_status",
    "complaint_count",
    "Company Response Status Distribution",
    "Response Status",
    "Number of Complaints",
    "05_response_status.png",
    horizontal=True
)

# Chart 6: Top companies
save_bar_chart(
    companies.head(15),
    "Company",
    "complaint_count",
    "Top 15 Companies by Complaint Volume",
    "Company",
    "Number of Complaints",
    "06_top_companies.png",
    horizontal=True
)

# Chart 7: Timely versus untimely responses
save_bar_chart(
    timely,
    "timely_response",
    "complaint_count",
    "Timely versus Untimely Company Responses",
    "Timely Response",
    "Number of Complaints",
    "07_timely_responses.png",
    horizontal=True
)

# ----------------------------------------------------------
# 7. DATASET PROFILE REPORT
# ----------------------------------------------------------

print("\n[6/7] Writing dataset profile...")

with open(
    OUTPUT / "phase1_dataset_profile.txt",
    "w",
    encoding="utf-8"
) as f:

    f.write("CFPB CONSUMER COMPLAINT DATABASE\n")
    f.write("PHASE 1: DATA PROFILE AND INITIAL ANALYSIS\n")
    f.write("=" * 60 + "\n\n")

    f.write(f"Original records: {total_records:,}\n")
    f.write(f"Cleaned records: {clean_count:,}\n")
    f.write(f"Columns: {len(columns)}\n")
    f.write(f"Unique companies: {company_stats[0]:,}\n")
    f.write(f"Missing company names: {company_stats[1]:,}\n")
    f.write(f"Duplicate complaint IDs: {duplicate_count:,}\n")
    f.write(f"Earliest date: {date_stats[0]}\n")
    f.write(f"Latest date: {date_stats[1]}\n")
    f.write(f"Valid dates: {date_stats[2]:,}\n")

    f.write("\nCOLUMN NAMES\n")
    for col in columns:
        f.write(f"- {col}\n")

    f.write("\nMISSING VALUES\n")
    f.write(missing_df.to_string(index=False))

# ----------------------------------------------------------
# 8. FINAL SUMMARY
# ----------------------------------------------------------

print("\n[7/7] Phase 1 completed!")

print("\nDATASET SUMMARY")
print("-" * 50)
print(f"Original records: {total_records:,}")
print(f"Cleaned records: {clean_count:,}")
print(f"Duplicate IDs found: {duplicate_count:,}")
print(f"Unique companies: {company_stats[0]:,}")
print(f"Earliest date: {date_stats[0]}")
print(f"Latest date: {date_stats[1]}")

print("\nOUTPUTS")
print("-" * 50)
print(f"Cleaned Parquet: {PARQUET}")
print(f"Summary reports: {OUTPUT}")
print(f"Charts: {CHARTS}")

print("\nCharts generated:")
for chart in sorted(CHARTS.glob("*.png")):
    print(f"- {chart.name}")

print("\nOriginal CSV was not modified.")

con.close()
find outputs -maxdepth 2 -type f | sort
