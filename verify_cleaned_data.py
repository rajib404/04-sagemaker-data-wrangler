"""
Day 4 – Step 5: Verify that the Canvas-cleaned dataset has no missing values.

Walks s3://{bucket}/datawrangler-output/, finds the cleaned CSV(s) that
Canvas exported, downloads the first CSV it finds, and validates each row.

The validation rules mirror the seeded markers from create_sample_data.py:
  - No empty fields
  - No literal "NA"
  - No literal "?"
  - No literal "null"

Prints a before/after comparison vs the original input file (if local copy
is still present), then a PASS/FAIL summary.
"""

import csv
import io
import os
import sys
from pathlib import Path

import boto3
from botocore.exceptions import ClientError
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "my-ml-datalake-01")
REGION = os.getenv("AWS_DEFAULT_REGION", "eu-north-1")
INPUT_PREFIX = "datawrangler-input/"
OUTPUT_PREFIX = "datawrangler-output/"
LOCAL_INPUT = Path(__file__).parent / "sample_data" / "customer_churn.csv"

# Columns we seeded with nulls — we expect 0 nulls in these after cleaning.
TARGET_COLUMNS = [
    "age", "monthly_charges", "total_charges", "country", "num_support_calls",
]
NULL_MARKERS = {"", "NA", "?", "null", "NULL", "None"}

s3_client = boto3.client("s3", region_name=REGION)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def find_csv_in_prefix(prefix: str) -> str | None:
    """Return the first CSV key under the given S3 prefix, or None."""
    try:
        paginator = s3_client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=BUCKET_NAME, Prefix=prefix):
            for obj in page.get("Contents", []) or []:
                key = obj["Key"]
                if key.lower().endswith(".csv"):
                    return key
    except ClientError as e:
        print(f"  FAIL     list_objects_v2({prefix}): {e.response['Error']['Message']}")
    return None


def list_keys(prefix: str) -> list[str]:
    keys: list[str] = []
    try:
        paginator = s3_client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=BUCKET_NAME, Prefix=prefix):
            for obj in page.get("Contents", []) or []:
                keys.append(obj["Key"])
    except ClientError as e:
        print(f"  WARN     {e.response['Error']['Message']}")
    return keys


def count_nulls_in_csv(rows: list[dict], columns: list[str]) -> dict[str, int]:
    counts = {c: 0 for c in columns}
    for row in rows:
        for col in columns:
            val = (row.get(col) or "").strip()
            if val in NULL_MARKERS:
                counts[col] += 1
    return counts


def load_csv_from_bytes(data: bytes) -> tuple[list[str], list[dict]]:
    text = data.decode("utf-8", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    return reader.fieldnames or [], rows


def load_csv_from_path(path: Path) -> tuple[list[str], list[dict]]:
    with open(path) as f:
        reader = csv.DictReader(f)
        return reader.fieldnames or [], list(reader)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    print("\n=== Day 4 · Step 5: Verify Cleaned Data ===\n")
    print(f"  Bucket:  {BUCKET_NAME}")
    print(f"  Output:  s3://{BUCKET_NAME}/{OUTPUT_PREFIX}")
    print()

    print("[1/4] Locating cleaned CSV in S3 ...")
    all_keys = list_keys(OUTPUT_PREFIX)
    if not all_keys:
        print(f"  MISSING  No objects found under s3://{BUCKET_NAME}/{OUTPUT_PREFIX}")
        print("           Have you exported the flow from Canvas yet?")
        sys.exit(1)

    print(f"  FOUND    {len(all_keys)} object(s) under {OUTPUT_PREFIX}")
    for k in all_keys[:10]:
        print(f"           {k}")
    if len(all_keys) > 10:
        print(f"           ... and {len(all_keys) - 10} more")

    cleaned_key = next((k for k in all_keys if k.lower().endswith(".csv")), None)
    if not cleaned_key:
        print()
        print("  WARN     No .csv file found. Canvas may have exported Parquet.")
        print("           Re-export from Canvas as CSV and re-run, or extend this")
        print("           script to handle Parquet (requires pyarrow).")
        sys.exit(1)

    print(f"  USING    {cleaned_key}")

    print("\n[2/4] Downloading cleaned CSV ...")
    try:
        obj = s3_client.get_object(Bucket=BUCKET_NAME, Key=cleaned_key)
        data = obj["Body"].read()
        print(f"  DONE     {len(data)} bytes")
    except ClientError as e:
        print(f"  FAIL     {e.response['Error']['Message']}")
        sys.exit(1)

    fieldnames, rows = load_csv_from_bytes(data)
    print(f"           Columns: {len(fieldnames)}")
    print(f"           Rows:    {len(rows)}")

    print("\n[3/4] Validating each target column for null markers ...")
    after_counts = count_nulls_in_csv(rows, [c for c in TARGET_COLUMNS if c in fieldnames])

    # Compare to before, if we still have the local pre-cleaning CSV
    before_counts: dict[str, int] = {}
    if LOCAL_INPUT.exists():
        _, before_rows = load_csv_from_path(LOCAL_INPUT)
        before_counts = count_nulls_in_csv(before_rows, TARGET_COLUMNS)
    else:
        print(f"  SKIP     Local pre-cleaning file not found ({LOCAL_INPUT.name})")
        print("           'before' counts will be shown as ?")

    print()
    print(f"  {'COLUMN':<22}{'BEFORE':<12}{'AFTER':<12}STATUS")
    print(f"  {'-'*22}{'-'*12}{'-'*12}{'-'*10}")
    overall_pass = True
    for col in TARGET_COLUMNS:
        if col not in fieldnames:
            print(f"  {col:<22}{'?':<12}{'gone':<12}REMOVED (column dropped)")
            continue
        before = str(before_counts.get(col, "?"))
        after = after_counts.get(col, 0)
        status = "PASS" if after == 0 else "FAIL"
        if after != 0:
            overall_pass = False
        print(f"  {col:<22}{before:<12}{str(after):<12}{status}")

    print("\n[4/4] Summary")
    if overall_pass:
        print("  DONE     All target columns are clean.")
        print("           Canvas successfully removed all seeded null markers.")
    else:
        print("  FAIL     Some columns still contain null markers.")
        print("           Check that Search-and-edit transforms ran BEFORE")
        print("           Handle-missing transforms in your Canvas flow.")
        sys.exit(1)

    print()


if __name__ == "__main__":
    main()
