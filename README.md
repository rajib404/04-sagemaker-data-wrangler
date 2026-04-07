# Day 4: SageMaker Data Wrangler — Clean Missing Values in a Browser

Part of the **60-project MLOps series**. Builds on Days 1–3 by introducing
SageMaker Canvas Data Wrangler — a **visual** ETL tool. Unlike the previous
days (pure boto3 / SQL), the core learning here happens in a **browser**.
Python plays a supporting role: generate data, upload, verify infra, and
validate the cleaned output.

## What You'll Learn

- What SageMaker Data Wrangler is and where it fits in the MLOps stack
- How to use the SageMaker Canvas UI to build a data flow visually
- How Canvas serializes a flow as JSON (and why that matters for versioning)
- The many faces of "missing values" — `NaN`, `""`, `"NA"`, `"?"`, `null`
- Different strategies for handling missing values (mean, median, drop, fill)
- Cost discipline for ephemeral SageMaker compute

## ⚠️ COST WARNING (read this first)

**SageMaker Canvas costs ~$1.90/hour** while the application is running.
Forgetting to stop it costs roughly **$45/day** (~$1,400/month).

**Always** stop the Canvas application when you're done:

> Console → SageMaker → Canvas → **Log out / Stop application**

The S3 storage in this project is effectively free. Canvas compute is not.

## Architecture

```
Local CSV (with seeded nulls)
  └── S3 (datawrangler-input/customer_churn.csv)
        └── SageMaker Canvas (browser, visual flow builder)
              ├── Search-and-edit  (replace "NA"/"?" with empty)
              ├── Handle missing   (fill / drop strategies)
              └── Export → S3 (datawrangler-output/)
                    └── verify_cleaned_data.py (validate locally)
```

## Dataset

**500 rows** of synthetic customer churn data. ~100 rows have missing values
seeded across 5 columns using **5 different null representations** so the
user has to handle each kind in Canvas:

| Column | Count | Marker | What It Teaches |
|---|---|---|---|
| `age` | 30 | `""` (empty) | Native CSV null → pandas NaN |
| `monthly_charges` | 25 | `NA` (literal) | String sentinel #1 |
| `total_charges` | 20 | `?` (literal) | String sentinel #2 |
| `country` | 15 | `""` (empty) | Categorical missing |
| `num_support_calls` | 10 | `""` (empty) | Numeric-as-empty |

Reproducible via `random.seed(42)`.

## Prerequisites

- An existing **SageMaker Domain** in `eu-north-1` (or your region)
- A **user profile** in that domain with Canvas enabled
- IAM execution role with S3 read/write to the project bucket
- Python 3.10+

If you don't have a domain yet, run `check_sagemaker_setup.py` — it will
print step-by-step instructions for creating one with Quick Setup. **This
project intentionally does NOT auto-create the domain** because the resource
is shared, expensive, and risky to spin up programmatically.

## Setup

```bash
cd 04-sagemaker-data-wrangler
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # edit with your AWS credentials
```

## Run Order

This project has **three phases**: code → browser → code.

### Phase 1 — Code (local → S3 + verify infra)

```bash
python3 create_sample_data.py     # 500-row CSV with seeded nulls
python3 upload_to_s3.py           # Upload to s3://.../datawrangler-input/
python3 check_sagemaker_setup.py  # Verify domain + print Canvas URL + cost warning
```

### Phase 2 — Browser (the actual learning happens here)

Open the presigned URL printed by `check_sagemaker_setup.py`, then follow
the [walkthrough](#browser-walkthrough) below.

### Phase 3 — Code (validate the browser work)

```bash
python3 inspect_exported_flow.py  # Parse the .flow file you downloaded
python3 verify_cleaned_data.py    # No nulls remain in exported S3 CSV
python3 cleanup.py                # Delete S3 data + Canvas-stop reminder
```

## Browser Walkthrough

1. **Open Canvas**
   - Use the presigned URL from `check_sagemaker_setup.py` (valid 12 h)
   - Or: AWS Console → SageMaker → Domains → your domain → Launch → Studio
   - Once Studio loads, click **Canvas** in the left navigation
   - Wait ~3 minutes for the Canvas application to start

2. **Create a new Data Wrangler flow**
   - In Canvas, click **Data Wrangler** in the left nav
   - Click **Create new data flow**
   - Choose **Import data** → **Amazon S3**
   - Browse to `s3://my-ml-datalake-01/datawrangler-input/customer_churn.csv`
   - Click **Import**

3. **Add transforms** (in this order — sentinels first, then fills)

   a. **Search and edit** → *Replace substring*
      - Column: `monthly_charges`, find: `NA`, replace: *(empty)*
      - Add another: column `total_charges`, find: `?`, replace: *(empty)*

   b. **Handle missing** → *Fill with median*
      - Column: `age`

   c. **Handle missing** → *Fill with mean*
      - Column: `monthly_charges`

   d. **Handle missing** → *Drop rows*
      - Column: `country` (only 15 rows lost — acceptable for a categorical)

   e. **Handle missing** → *Fill with custom value*
      - Column: `num_support_calls`, value: `0`

4. **Export the cleaned data**
   - Click **Export** → **Save to S3**
   - Destination: `s3://my-ml-datalake-01/datawrangler-output/`
   - Format: **CSV**
   - Run the export job and wait for it to finish

5. **Save and download the flow file**
   - **Save flow** (gives it a name)
   - **Download** the `.flow` file
   - Place it locally at: `./exported/customer_churn.flow`

6. **STOP Canvas** ⚠️
   - Canvas → **Log out** (or stop the application from the Console)

## Key Concepts

**Visual vs code-based ETL.** Day 2 used a Glue Crawler (config-driven).
Day 3 used Athena SQL (query-driven). Day 4 uses Data Wrangler (visual /
GUI). All three end up writing to or reading from S3, but they target very
different personas — data scientists, analysts, and pipeline engineers.

**Why Canvas serializes flows as JSON.** A `.flow` file is just a JSON
graph of `nodes` and `edges`. This means visual flows can be:
- Versioned in git
- Diffed in code review
- Generated programmatically
- Re-imported into Canvas later
This is the bridge between "click-ops" and reproducible MLOps.

**The many faces of "missing".** Production CSVs almost never use a single
null marker. Real data has `NaN`, `""`, `"NA"`, `"N/A"`, `"?"`, `"-"`,
`"null"`, `"None"` — sometimes all in the same file. A robust pipeline
must normalize these BEFORE applying fill/drop strategies. That's why the
search-and-edit step has to come first in the flow.

**Cost discipline.** Ephemeral compute that bills per-hour (Canvas, Studio,
EMR, training jobs) is the #1 source of surprise AWS bills for individual
learners. Build the habit now: every script that touches such a resource
should print a stop reminder.

## Project Structure

```
04-sagemaker-data-wrangler/
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
├── create_sample_data.py     # Step 1: Generate churn CSV with seeded nulls
├── upload_to_s3.py           # Step 2: Upload to S3
├── check_sagemaker_setup.py  # Step 3: Verify domain + Canvas URL (READ-ONLY)
├── inspect_exported_flow.py  # Step 4: Parse downloaded .flow file
├── verify_cleaned_data.py    # Step 5: Validate cleaned S3 output
└── cleanup.py                # Step 6: Tear down S3 + Canvas reminder
```

## Cost

| Resource | Cost |
|---|---|
| S3 storage (~50 KB total) | ~$0.00 |
| SageMaker Domain at rest | $0 (no compute, no EFS bytes to speak of) |
| SageMaker Canvas (running) | **~$1.90/hour** |
| **Total if you stop Canvas after 30 min** | **< $1** |
| **Total if you forget overnight** | **~$25** |

Stop Canvas. Always.

## What This Day Does NOT Cover

Reserved for later days in the 60-project series:

- Scheduled Data Wrangler processing jobs (SageMaker Processing)
- Exporting a Wrangler flow as a Python script or SageMaker Pipeline
- Feature Store integration
- Multiple data sources joined in a single flow
- Custom PySpark / pandas transforms
