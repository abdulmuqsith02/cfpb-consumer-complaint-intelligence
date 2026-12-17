
import duckdb
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INPUT_FILE = BASE_DIR / "outputs" / "cleaned_complaints.parquet"
OUTPUT_FILE = BASE_DIR / "outputs" / "phase2_categorized_complaints.parquet"
SUMMARY_FILE = BASE_DIR / "outputs" / "category_summary.csv"
MAPPING_FILE = BASE_DIR / "outputs" / "category_mapping.csv"

con = duckdb.connect()
con.execute("SET memory_limit='3GB'")
con.execute("SET threads=2")

# Explicit, auditable mapping of original product labels
categories = {
    "Credit Reporting & Credit Management": [
        "Credit reporting or other personal consumer reports",
        "Credit reporting, credit repair services, or other personal consumer reports",
        "Credit reporting",
        "Debt or credit management",
    ],
    "Debt Collection": [
        "Debt collection",
    ],
    "Banking, Cards & Payments": [
        "Checking or savings account",
        "Credit card",
        "Credit card or prepaid card",
        "Bank account or service",
        "Prepaid card",
        "Money transfer, virtual currency, or money service",
        "Money transfers",
        "Virtual currency",
    ],
    "Loans & Mortgages": [
        "Mortgage",
        "Student loan",
        "Vehicle loan or lease",
        "Payday loan, title loan, personal loan, or advance loan",
        "Consumer Loan",
        "Payday loan, title loan, or personal loan",
        "Payday loan",
    ],
    "Other Financial Services": [
        "Other financial service",
    ],
}

# Build SQL CASE expression from the mapping
case_parts = []
mapping_rows = []

for category, products in categories.items():
    for product in products:
        escaped_product = product.replace("'", "''")
        escaped_category = category.replace("'", "''")

        case_parts.append(
            f"WHEN Product = '{escaped_product}' "
            f"THEN '{escaped_category}'"
        )

        mapping_rows.append((product, category))

case_sql = "CASE " + " ".join(case_parts) + " ELSE 'UNMAPPED' END"

print("PHASE 2.2 — COMPLAINT CATEGORIZATION")
print("=" * 55)
print("Reading cleaned complaint data...")

con.execute(
    f"""
    CREATE OR REPLACE TABLE categorized AS
    SELECT *,
           {case_sql} AS "Business Category"
    FROM read_parquet(?)
    """,
    [str(INPUT_FILE)],
)

# Check that every product received a category
unmapped = con.execute("""
    SELECT Product, COUNT(*) AS complaint_count
    FROM categorized
    WHERE "Business Category" = 'UNMAPPED'
    GROUP BY Product
""").df()

if not unmapped.empty:
    print("\nERROR: Unmapped products found:")
    print(unmapped.to_string(index=False))
    raise SystemExit("Fix the product mapping before continuing.")

# Create category summary
con.execute("""
    COPY (
        SELECT
            "Business Category",
            COUNT(*) AS complaint_count,
            ROUND(
                COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (),
                2
            ) AS percentage
        FROM categorized
        GROUP BY "Business Category"
        ORDER BY complaint_count DESC
    )
    TO ?
    (HEADER, DELIMITER ',')
""", [str(SUMMARY_FILE)])

# Save the full categorized dataset
con.execute("""
    COPY categorized
    TO ?
    (FORMAT PARQUET, COMPRESSION ZSTD)
""", [str(OUTPUT_FILE)])

# Save the explicit product-to-category mapping
import csv

with open(MAPPING_FILE, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["Product", "Business Category"])
    writer.writerows(mapping_rows)

# Print validation and results
total_records = con.execute(
    "SELECT COUNT(*) FROM categorized"
).fetchone()[0]

category_count = con.execute(
    'SELECT COUNT(DISTINCT "Business Category") FROM categorized'
).fetchone()[0]

print("\nCATEGORY SUMMARY")
print("=" * 55)
summary = con.execute(
    f"SELECT * FROM read_csv_auto('{str(SUMMARY_FILE)}')"
).df()
print(summary.to_string(index=False))

print("\nVALIDATION")
print("=" * 55)
print(f"Total categorized records: {total_records:,}")
print(f"Number of business categories: {category_count}")
print(f"Unmapped products: {len(unmapped)}")
print("\nOUTPUT FILES")
print(OUTPUT_FILE)
print(SUMMARY_FILE)
print(MAPPING_FILE)

con.close()
print("\nPhase 2.2 completed successfully.")
