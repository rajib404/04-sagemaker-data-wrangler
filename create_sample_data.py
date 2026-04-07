"""
Day 4 – Step 1: Generate customer churn dataset with seeded missing values.

Creates a 500-row CSV simulating customer churn data, with ~100 rows that have
missing values across 5 columns. Critically, the missing values use 5 DIFFERENT
representations to teach how messy real-world CSVs actually are:

  age              -> empty string ""    (native CSV null -> pandas NaN)
  monthly_charges  -> literal "NA"       (string sentinel)
  total_charges    -> literal "?"        (alternate string sentinel)
  country          -> empty string ""    (categorical missing)
  num_support_calls-> empty string ""    (numeric-as-empty)

The user will then clean these in SageMaker Canvas Data Wrangler in a browser.
Reproducible via random.seed(42).
"""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
SEED = 42
TOTAL_ROWS = 500
OUTPUT_DIR = Path(__file__).parent / "sample_data"
OUTPUT_FILE = OUTPUT_DIR / "customer_churn.csv"

GENDERS = ["M", "F", "Other"]
COUNTRIES = ["US", "UK", "DE", "FR", "ES", "IT", "NL", "SE", "PL", "JP"]
CONTRACT_TYPES = ["month-to-month", "one-year", "two-year"]
PAYMENT_METHODS = ["credit_card", "bank_transfer", "paypal", "mailed_check"]

COLUMNS = [
    "customer_id", "signup_date", "age", "gender", "country",
    "tenure_months", "monthly_charges", "total_charges",
    "contract_type", "payment_method", "num_support_calls", "churned",
]

# How many rows to nullify per column, and what marker to use.
# Total affected rows ~= 100 (20% of dataset). Some rows may be hit twice.
MISSING_PLAN = [
    ("age",                30, ""),    # native CSV empty
    ("monthly_charges",    25, "NA"),  # literal NA marker
    ("total_charges",      20, "?"),   # literal ? marker
    ("country",            15, ""),    # categorical empty
    ("num_support_calls",  10, ""),    # numeric empty
]


# ---------------------------------------------------------------------------
# Generators
# ---------------------------------------------------------------------------
def _random_signup_date(rng: random.Random) -> str:
    start = datetime(2020, 1, 1)
    offset = timedelta(days=rng.randint(0, 365 * 4))
    return (start + offset).strftime("%Y-%m-%d")


def _normal_row(rng: random.Random, customer_id: int) -> dict:
    tenure = rng.randint(1, 72)
    monthly = round(rng.uniform(20.0, 150.0), 2)
    return {
        "customer_id": f"cust-{customer_id:05d}",
        "signup_date": _random_signup_date(rng),
        "age": rng.randint(18, 85),
        "gender": rng.choice(GENDERS),
        "country": rng.choice(COUNTRIES),
        "tenure_months": tenure,
        "monthly_charges": monthly,
        "total_charges": round(monthly * tenure, 2),
        "contract_type": rng.choice(CONTRACT_TYPES),
        "payment_method": rng.choice(PAYMENT_METHODS),
        "num_support_calls": rng.randint(0, 12),
        "churned": rng.choices([0, 1], weights=[0.75, 0.25])[0],
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    print("\n=== Day 4 · Step 1: Generate Customer Churn Dataset ===\n")

    rng = random.Random(SEED)

    # Build all rows
    rows: list[dict] = [_normal_row(rng, cid) for cid in range(1, TOTAL_ROWS + 1)]

    # Inject missing values per the plan
    affected_rows: set[int] = set()
    for column, count, marker in MISSING_PLAN:
        # Pick `count` distinct row indices to nullify in this column
        indices = rng.sample(range(TOTAL_ROWS), count)
        for idx in indices:
            rows[idx][column] = marker
            affected_rows.add(idx)

    # Write CSV
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    # Summary
    print(f"  CREATED  {OUTPUT_FILE}")
    print(f"           Total rows:    {len(rows)}")
    print(f"           Rows w/ nulls: {len(affected_rows)} (~{len(affected_rows)*100//TOTAL_ROWS}%)")
    print()
    print("  Missing values seeded:")
    print(f"  {'COLUMN':<22}{'COUNT':<8}{'MARKER':<12}TEACHES")
    print(f"  {'-'*22}{'-'*8}{'-'*12}{'-'*30}")
    teaches = {
        "age":               "native CSV empty -> NaN",
        "monthly_charges":   "literal NA marker",
        "total_charges":     "literal ? marker",
        "country":           "categorical empty",
        "num_support_calls": "numeric empty",
    }
    for column, count, marker in MISSING_PLAN:
        marker_display = '""' if marker == "" else marker
        print(f"  {column:<22}{count:<8}{marker_display:<12}{teaches[column]}")

    print(f"\n  DONE     {OUTPUT_FILE.name} ready for upload\n")


if __name__ == "__main__":
    main()
