"""
Day 4 – Step 6: Clean up Day 4 resources.

Removes:
  - S3 objects under datawrangler-input/
  - S3 objects under datawrangler-output/

Does NOT delete:
  - SageMaker Domain (shared, expensive — used by other days)
  - User profiles
  - Canvas application (must be stopped manually in the Console)

ALWAYS prints a reminder to stop the Canvas application — failing to stop
it costs ~$45/day.
"""

import os
import sys

import boto3
from botocore.exceptions import ClientError
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "my-ml-datalake-01")
REGION = os.getenv("AWS_DEFAULT_REGION", "eu-north-1")

S3_PREFIXES_TO_DELETE = ["datawrangler-input/", "datawrangler-output/"]

s3_client = boto3.client("s3", region_name=REGION)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def delete_s3_prefix(prefix: str) -> int:
    """Delete every object under a prefix. Returns number of objects deleted."""
    deleted = 0
    try:
        paginator = s3_client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=BUCKET_NAME, Prefix=prefix):
            objects = page.get("Contents", []) or []
            if not objects:
                continue
            delete_keys = [{"Key": obj["Key"]} for obj in objects]
            s3_client.delete_objects(
                Bucket=BUCKET_NAME,
                Delete={"Objects": delete_keys},
            )
            deleted += len(delete_keys)
    except ClientError as e:
        print(f"  WARN     {prefix}: {e.response['Error']['Message']}")
    return deleted


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    print("\n=== Day 4 · Step 6: Cleanup ===\n")
    print(f"  Bucket:  {BUCKET_NAME}")
    print(f"  Region:  {REGION}")
    print()
    print("  This script removes Day 4 S3 objects only.")
    print("  SageMaker Domain & user profiles are PRESERVED (shared resources).")
    print()

    print("[1/2] Removing S3 objects ...")
    total = 0
    for prefix in S3_PREFIXES_TO_DELETE:
        n = delete_s3_prefix(prefix)
        if n > 0:
            print(f"  DELETED  s3://{BUCKET_NAME}/{prefix} ({n} objects)")
        else:
            print(f"  SKIP     s3://{BUCKET_NAME}/{prefix} (no objects)")
        total += n
    print(f"           Total deleted: {total}")

    print("\n[2/2] Canvas reminder ...")
    print()
    print("  " + "=" * 66)
    print("  REMINDER  Canvas app is STILL RUNNING if you didn't stop it!")
    print("  " + "-" * 66)
    print("  Stop it now in the Console:")
    print("    AWS Console -> SageMaker -> Canvas -> 'Log out' / Stop application")
    print()
    print("  Why this matters:")
    print("    - Canvas billing is per-hour (~$1.90/hr) while the app is up.")
    print("    - Forgetting to stop = ~$45/day = ~$1,400/month.")
    print("    - This script CANNOT stop Canvas for you because doing so could")
    print("      affect work other people in the domain are doing.")
    print("  " + "=" * 66)
    print()
    print("  DONE     Day 4 S3 cleanup complete.")
    print()


if __name__ == "__main__":
    main()
