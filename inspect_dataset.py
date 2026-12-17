import duckdb
import re

FILE = "data/complaints.csv"

con = duckdb.connect()
con.execute("SET memory_limit = '3GB'")
con.execute("SET threads = 2")

print("=" * 65)
print("CFPB CONSUMER COMPLAINT DATASET INSPECTION")
print("=" * 65)

# Read dataset through a view
print("\nLoading CSV metadata...")

con.execute(f"""
    CREATE VIEW complaints AS
    SELECT *
    FROM read_csv_auto(
        '{FILE}',
        header=true,
        all_varchar=true
    )
""")

# Inspect columns
print("\n1. DATASET COLUMNS")
print("-" * 65)

schema = con.execute("DESCRIBE complaints").fetchall()

columns = [row[0] for row in schema]

for i, row in enumerate(schema, 1):
    print(f"{i:02d}. {row[0]}")

# Match columns regardless of spaces or capitalization
def normalize(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())

column_map = {normalize(c): c for c in columns}

def quote_identifier(name):
    return '"' + name.replace('"', '""') + '"'

def get_column(name):
    return column_map.get(normalize(name))

# Total records
print("\n2. TOTAL RECORDS")
print("-" * 65)

total = con.execute(
    "SELECT COUNT(*) FROM complaints"
).fetchone()[0]

print(f"Total complaints: {total:,}")

# Date range
print("\n3. COMPLAINT DATE RANGE")
print("-" * 65)

date_col = get_column("Date received")

if date_col:
    q = quote_identifier(date_col)

    result = con.execute(f"""
        SELECT
            MIN(TRY_CAST({q} AS DATE)),
            MAX(TRY_CAST({q} AS DATE)),
            COUNT(TRY_CAST({q} AS DATE))
        FROM complaints
    """).fetchone()

    print(f"Earliest date: {result[0]}")
    print(f"Latest date:   {result[1]}")
    print(f"Valid dates:   {result[2]:,}")
else:
    print("Date received column not found.")

# Response status
print("\n4. COMPANY RESPONSE STATUS")
print("-" * 65)

response_col = get_column("Company response to consumer")

if response_col:
    q = quote_identifier(response_col)

    result = con.execute(f"""
        SELECT
            COALESCE({q}, 'Missing') AS response_status,
            COUNT(*) AS complaint_count
        FROM complaints
        GROUP BY 1
        ORDER BY 2 DESC
    """).fetchall()

    for status, count in result:
        print(f"{status}: {count:,}")
else:
    print("Response status column not found.")

# Timely responses
print("\n5. TIMELY RESPONSE")
print("-" * 65)

timely_col = get_column("Timely response?")

if timely_col:
    q = quote_identifier(timely_col)

    result = con.execute(f"""
        SELECT
            COALESCE({q}, 'Missing'),
            COUNT(*)
        FROM complaints
        GROUP BY 1
        ORDER BY 2 DESC
    """).fetchall()

    for status, count in result:
        print(f"{status}: {count:,}")
else:
    print("Timely response column not found.")

# Narrative availability
print("\n6. COMPLAINT NARRATIVE")
print("-" * 65)

narrative_col = next(
    (c for c in columns if "narrative" in c.lower()),
    None
)

if narrative_col:
    q = quote_identifier(narrative_col)

    result = con.execute(f"""
        SELECT
            COUNT(*) AS total,
            COUNT({q}) AS non_missing,
            COUNT(*) FILTER (
                WHERE {q} IS NOT NULL AND TRIM({q}) <> ''
            ) AS non_empty
        FROM complaints
    """).fetchone()

    print(f"Narrative column: {narrative_col}")
    print(f"Non-empty narratives: {result[2]:,}")
else:
    print("No narrative column found.")

# Product distribution
print("\n7. TOP PRODUCTS")
print("-" * 65)

product_col = get_column("Product")

if product_col:
    q = quote_identifier(product_col)

    result = con.execute(f"""
        SELECT
            COALESCE({q}, 'Missing'),
            COUNT(*)
        FROM complaints
        GROUP BY 1
        ORDER BY 2 DESC
        LIMIT 15
    """).fetchall()

    for product, count in result:
        print(f"{product}: {count:,}")

# Issue distribution
print("\n8. TOP COMPLAINT ISSUES")
print("-" * 65)

issue_col = get_column("Issue")

if issue_col:
    q = quote_identifier(issue_col)

    result = con.execute(f"""
        SELECT
            COALESCE({q}, 'Missing'),
            COUNT(*)
        FROM complaints
        GROUP BY 1
        ORDER BY 2 DESC
        LIMIT 20
    """).fetchall()

    for issue, count in result:
        print(f"{issue}: {count:,}")

# Company count
print("\n9. COMPANY STATISTICS")
print("-" * 65)

company_col = get_column("Company")

if company_col:
    q = quote_identifier(company_col)

    result = con.execute(f"""
        SELECT
            COUNT(DISTINCT {q}),
            COUNT(*) FILTER (
                WHERE {q} IS NULL OR TRIM({q}) = ''
            )
        FROM complaints
    """).fetchone()

    print(f"Unique companies: {result[0]:,}")
    print(f"Missing company names: {result[1]:,}")

print("\n" + "=" * 65)
print("DATASET INSPECTION COMPLETED")
print("=" * 65)

con.close()
