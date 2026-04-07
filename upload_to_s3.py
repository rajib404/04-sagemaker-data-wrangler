"""
Day 4 – Step 2: Upload customer churn CSV to S3.

Uploads to s3://{bucket}/datawrangler-input/customer_churn.csv
(separate prefix from Day 2 glue-crawler-demo/ and Day 3 athena-outliers/).
"""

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
S3_PREFIX = "datawrangler-input"
LOCAL_FILE = Path(__file__).parent / "sample_data" / "customer_churn.csv"

s3_client = boto3.client("s3", region_name=REGION)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    print("\n=== Day 4 · Step 2: Upload Customer Churn to S3 ===\n")

    if not LOCAL_FILE.exists():
        print(f"  MISSING  {LOCAL_FILE}")
        print("           Run create_sample_data.py first.")
        sys.exit(1)

    s3_key = f"{S3_PREFIX}/{LOCAL_FILE.name}"
    target = f"s3://{BUCKET_NAME}/{s3_key}"

    try:
        s3_client.upload_file(str(LOCAL_FILE), BUCKET_NAME, s3_key)
        print(f"  UPLOAD   {target}")
    except ClientError as e:
        print(f"  FAIL     {e.response['Error']['Message']}")
        sys.exit(1)

    # Verify
    try:
        resp = s3_client.head_object(Bucket=BUCKET_NAME, Key=s3_key)
        size_kb = resp["ContentLength"] / 1024
        print(f"  VERIFY   Size: {size_kb:.1f} KB")
    except ClientError:
        print("  WARN     Could not verify upload")

    print(f"\n  DONE     Data available at {target}")
    print(f"           Next: python3 check_sagemaker_setup.py\n")


if __name__ == "__main__":
    main()
