"""
Day 4 – Step 3: Verify SageMaker domain & user profile (READ-ONLY).

This script does NOT create any SageMaker resources. SageMaker domains are
expensive and shared, so we check what already exists and tell the user
exactly what to do next.

Behavior:
  1. List SageMaker Domains in the region
  2. For each domain, list user profiles (Canvas-enabled where possible)
  3. If a domain exists, generate a presigned URL to launch Studio/Canvas
  4. If no domain exists, print step-by-step Console instructions
  5. Always print the cost warning banner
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
REGION = os.getenv("AWS_DEFAULT_REGION", "eu-north-1")
BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "my-ml-datalake-01")
ENV_DOMAIN_ID = os.getenv("SAGEMAKER_DOMAIN_ID", "").strip()
ENV_USER_PROFILE = os.getenv("SAGEMAKER_USER_PROFILE", "").strip()

sm_client = boto3.client("sagemaker", region_name=REGION)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def list_domains() -> list[dict]:
    """Return summary dicts of all SageMaker domains in the region."""
    try:
        resp = sm_client.list_domains()
        return resp.get("Domains", [])
    except ClientError as e:
        print(f"  FAIL     list_domains: {e.response['Error']['Message']}")
        return []


def describe_domain(domain_id: str) -> dict | None:
    try:
        return sm_client.describe_domain(DomainId=domain_id)
    except ClientError as e:
        print(f"  WARN     describe_domain({domain_id}): {e.response['Error']['Message']}")
        return None


def list_user_profiles(domain_id: str) -> list[dict]:
    try:
        resp = sm_client.list_user_profiles(DomainIdEquals=domain_id)
        return resp.get("UserProfiles", [])
    except ClientError as e:
        print(f"  WARN     list_user_profiles({domain_id}): {e.response['Error']['Message']}")
        return []


def describe_user_profile(domain_id: str, user_name: str) -> dict | None:
    try:
        return sm_client.describe_user_profile(
            DomainId=domain_id, UserProfileName=user_name
        )
    except ClientError as e:
        print(f"  WARN     describe_user_profile({user_name}): {e.response['Error']['Message']}")
        return None


def canvas_status(profile: dict) -> str:
    """Best-effort detection of Canvas in user profile or domain settings."""
    settings = profile.get("UserSettings", {}) or {}
    canvas = settings.get("CanvasAppSettings")
    if canvas is None:
        return "unknown (inherits domain default)"
    # Presence of CanvasAppSettings means it's been configured.
    return "enabled"


def make_presigned_url(domain_id: str, user_name: str) -> str | None:
    """Create a presigned URL to launch Studio (Canvas lives inside Studio)."""
    try:
        resp = sm_client.create_presigned_domain_url(
            DomainId=domain_id,
            UserProfileName=user_name,
            SessionExpirationDurationInSeconds=43200,  # 12 hours
        )
        return resp.get("AuthorizedUrl")
    except ClientError as e:
        print(f"  WARN     create_presigned_domain_url: {e.response['Error']['Message']}")
        return None


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------
def print_cost_warning() -> None:
    print()
    print("  " + "=" * 66)
    print("  COST WARNING")
    print("  " + "-" * 66)
    print("  SageMaker Canvas costs ~$1.90/hour while running.")
    print("  ALWAYS stop the Canvas application when you're done:")
    print("    Console -> SageMaker -> Canvas -> 'Log out' / Stop application")
    print("  Forgetting to stop costs roughly $45/day (~$1,400/month).")
    print("  " + "=" * 66)
    print()


def print_no_domain_instructions() -> None:
    print()
    print("  No SageMaker Domain found in this region.")
    print("  Create one manually (Quick Setup is fine for learning):")
    print()
    print("  1. Open AWS Console -> SageMaker AI -> Domains -> Create domain")
    print(f"  2. Region: {REGION}")
    print("  3. Choose 'Set up for single user (Quick setup)'")
    print("  4. Wait ~5 minutes for the domain to become InService")
    print("  5. Make sure Canvas is enabled in the user profile")
    print("  6. Re-run this script — it will discover the new domain.")
    print()
    print("  Quick-setup creates: VPC config, IAM execution role, EFS volume,")
    print("  and a default user profile. None of these cost money at rest;")
    print("  Canvas only bills when its application is RUNNING.")


def print_browser_instructions(launch_url: str | None) -> None:
    print()
    print("  Next steps (browser):")
    print("  ----------------------")
    if launch_url:
        print("  1. Open this presigned URL in your browser:")
        print()
        print(f"     {launch_url}")
        print()
        print("     (URL is valid for 12 hours)")
    else:
        print("  1. Open the SageMaker Console -> Domains -> your domain -> Launch -> Studio")
    print("  2. In Studio, click 'Canvas' in the left navigation")
    print("  3. Wait for the Canvas app to start (~3 minutes)")
    print("  4. Click 'Data Wrangler' -> 'Create new data flow'")
    print(f"  5. Import data from S3:  s3://{BUCKET_NAME}/datawrangler-input/customer_churn.csv")
    print("  6. Add transforms (see README walkthrough):")
    print("       - Search and edit -> Replace 'NA' with empty, '?' with empty")
    print("       - Handle missing  -> Fill age (median)")
    print("       - Handle missing  -> Fill monthly_charges (mean)")
    print("       - Handle missing  -> Drop rows where country is null")
    print("       - Handle missing  -> Fill num_support_calls with 0")
    print("  7. Export -> to S3 -> destination 'datawrangler-output/' as CSV")
    print("  8. Save flow -> Download .flow file -> place at:")
    print("     ./exported/customer_churn.flow")
    print()
    print("  When done in the browser:")
    print("    python3 inspect_exported_flow.py")
    print("    python3 verify_cleaned_data.py")
    print("    python3 cleanup.py")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    print("\n=== Day 4 · Step 3: Check SageMaker Setup ===\n")
    print(f"  Region:  {REGION}")
    print(f"  Bucket:  {BUCKET_NAME}")
    print()

    print("[1/3] Listing SageMaker Domains ...")
    domains = list_domains()

    if not domains:
        print("  MISSING  No SageMaker Domains found in region")
        print_no_domain_instructions()
        print_cost_warning()
        sys.exit(0)

    for d in domains:
        print(f"  FOUND    DOMAIN {d['DomainId']}  name={d['DomainName']}  status={d['Status']}")

    # If user pinned a domain in .env, prefer it; otherwise pick first InService.
    target_domain = None
    if ENV_DOMAIN_ID:
        target_domain = next((d for d in domains if d["DomainId"] == ENV_DOMAIN_ID), None)
        if not target_domain:
            print(f"  WARN     SAGEMAKER_DOMAIN_ID={ENV_DOMAIN_ID} not found in this region")
    if not target_domain:
        target_domain = next((d for d in domains if d["Status"] == "InService"), domains[0])

    domain_id = target_domain["DomainId"]
    print(f"\n  USING    {domain_id}")

    print("\n[2/3] Listing user profiles ...")
    profiles = list_user_profiles(domain_id)
    if not profiles:
        print("  MISSING  No user profiles in this domain")
        print("           Create one in Console -> SageMaker -> Domains -> User profiles")
        print_cost_warning()
        sys.exit(0)

    target_profile = None
    for p in profiles:
        full = describe_user_profile(domain_id, p["UserProfileName"])
        canvas = canvas_status(full) if full else "unknown"
        print(f"  FOUND    USER {p['UserProfileName']:<32}  canvas={canvas}")
        if ENV_USER_PROFILE and p["UserProfileName"] == ENV_USER_PROFILE:
            target_profile = p["UserProfileName"]
    if not target_profile:
        target_profile = profiles[0]["UserProfileName"]

    print(f"\n  USING    {target_profile}")

    print("\n[3/3] Generating Canvas launch URL ...")
    launch_url = make_presigned_url(domain_id, target_profile)
    if launch_url:
        print("  CREATED  presigned URL (valid 12h)")
    else:
        print("  WARN     Could not create presigned URL — open Console manually")

    # Helpful echo so user can paste back into .env
    if not ENV_DOMAIN_ID or not ENV_USER_PROFILE:
        print()
        print("  TIP      Add these to .env to skip auto-discovery next time:")
        print(f"           SAGEMAKER_DOMAIN_ID={domain_id}")
        print(f"           SAGEMAKER_USER_PROFILE={target_profile}")

    print_browser_instructions(launch_url)
    print_cost_warning()


if __name__ == "__main__":
    main()
