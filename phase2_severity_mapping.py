import re
from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parent
OUT = BASE / "outputs"
SOURCE = OUT / "issue_subissue_inventory.csv"

RULES = {
    "Critical": [
        r"debt was result of identity theft",
        r"debt resulted from identity theft",
        r"transaction was not authorized",
        r"card was charged for something you did not purchase",
        r"account opened as a result of fraud",
        r"account opened without (my )?consent",
        r"account opened as a result of identity theft",
        r"loan opened without (my )?consent",
        r"fraudulent loan",
    ],
    "High": [
        r"information belongs to someone else",
        r"account information incorrect",
        r"personal information incorrect",
        r"public record information inaccurate",
        r"their investigation did not fix an error",
        r"debt is not yours",
        r"debt is not mine",
        r"debt was paid",
        r"debt was already discharged in bankruptcy",
        r"credit inquiries.*don't recognize",
        r"credit inquiries.*do not recognize",
        r"report provided to employer without.*authorization",
        r"report improperly shared",
        r"threatened to sue.*old debt",
        r"sued you without properly notifying",
        r"seized or attempted to seize your property",
        r"^foreclosure$",
        r"^repossession$",

    ],
    "Medium": [
        r"investigation.*more than 30 days",
        r"investigation.*over 30 days",
        r"not notified.*investigation",
        r"not enough information to verify",
        r"incorrect amount",
        r"wrong amount",
        r"payment.*not credited",
        r"payment processing",
        r"overdraft",
        r"fees?",
        r"interest rate",
        r"billing dispute",
        r"escrow",
        r"loan servicing",
        r"loan modification",
        r"^forbearance$",
        r"struggling to pay",
        r"account access",
        r"repeated calls",
    ],
    "Low": [
        r"advertising",
        r"marketing",
        r"rewards",
        r"customer service",
        r"unable to get.*report",
        r"unable to get.*score",
        r"information about.*loan",
        r"information about.*balance",
    ],
}

POINTS = {
    "Critical": 100,
    "High": 75,
    "Medium": 50,
    "Low": 25,
    "Review required": None,
}


def classify(sub_issue):
    if pd.isna(sub_issue) or not str(sub_issue).strip():
        return ("Review required",
                "Sub-issue is blank; manual review needed.",
                "Manual review")

    sub_text = str(sub_issue).lower().strip()

    for level in ["Critical", "High", "Medium", "Low"]:
        for pattern in RULES[level]:
            if re.search(pattern, sub_text):
                return (
                    level,
                    f"Matched specific Sub-issue rule: {pattern}",
                    "Sub-issue rule",
                )

    return (
        "Review required",
        "No approved Sub-issue rule matched; manual review needed.",
        "Manual review",
    )


def main():
    df = pd.read_csv(SOURCE)

    required = {
        "Issue", "Sub-issue", "complaint_count", "number_of_products"
    }
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")

    results = df["Sub-issue"].apply(classify)
    df[[
        "severity_level", "severity_rationale", "classification_basis"
    ]] = pd.DataFrame(results.tolist(), index=df.index)

    df["severity_points"] = df["severity_level"].map(POINTS)
    df["requires_human_review"] = df["severity_level"].isin(
        ["Critical", "Review required"]
    )

    order = {
        "Critical": 1, "High": 2, "Medium": 3,
        "Low": 4, "Review required": 5
    }
    df["_order"] = df["severity_level"].map(order)
    df = df.sort_values(
        ["_order", "complaint_count"],
        ascending=[True, False]
    ).drop(columns="_order")

    df.to_csv(OUT / "severity_mapping.csv", index=False)

    summary = (
        df.groupby("severity_level")
        .agg(
            combination_count=("complaint_count", "size"),
            complaint_count=("complaint_count", "sum"),
            combinations_requiring_review=("requires_human_review", "sum"),
        )
        .reset_index()
    )

    summary["percentage_of_complaints"] = (
        summary["complaint_count"] / df["complaint_count"].sum() * 100
    ).round(2)

    summary.to_csv(OUT / "severity_mapping_summary.csv", index=False)

    df[df["requires_human_review"]].to_csv(
        OUT / "severity_review_queue.csv", index=False
    )

    print("\nREVISED SEVERITY MAPPING COMPLETED")
    print("=" * 65)
    print(f"Total combinations: {len(df):,}")
    print(f"Total complaints represented: {df['complaint_count'].sum():,}")
    print("\nSeverity summary:")
    print(summary.to_string(index=False))
    print("\nClassification basis:")
    print(df["classification_basis"].value_counts().to_string())
    print("\nFiles created:")
    print("1. outputs/severity_mapping.csv")
    print("2. outputs/severity_mapping_summary.csv")
    print("3. outputs/severity_review_queue.csv")
    print("\nImportant: These are proposed analytical triage labels,")
    print("not official CFPB severity classifications.")


if __name__ == "__main__":
    main()
