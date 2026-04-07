"""
Day 4 – Step 4: Inspect a downloaded SageMaker Data Wrangler .flow file.

Canvas serializes a Data Wrangler flow as a JSON file. The structure is:
  {
    "metadata": {...},
    "nodes": [
      { "node_id": "...", "type": "SOURCE",      "operator": "sagemaker.s3_source_0.1", ... },
      { "node_id": "...", "type": "TRANSFORM",   "operator": "sagemaker.spark.search_and_edit_0.1", ... },
      { "node_id": "...", "type": "DESTINATION", "operator": "sagemaker.spark.s3_destination_0.1", ... }
    ],
    "edges": [...]
  }

This script reads a local .flow file and prints a human-readable summary of
the nodes — useful for understanding what the visual builder actually saved
and (eventually) for code review of versioned ETL flows.
"""

import json
import os
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
DEFAULT_FLOW = Path(__file__).parent / "exported" / "customer_churn.flow"
FLOW_PATH = Path(os.getenv("FLOW_FILE", str(DEFAULT_FLOW)))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def short_type(node: dict) -> str:
    """Map a Wrangler node to a short category label."""
    t = (node.get("type") or "").upper()
    if t == "SOURCE":
        return "source"
    if t == "DESTINATION":
        return "destination"
    if t == "TRANSFORM":
        return "transform"
    return t.lower() or "unknown"


def operator_label(node: dict) -> str:
    """Extract a readable operator name from the node's operator string."""
    op = node.get("operator") or ""
    # Examples:
    #   sagemaker.s3_source_0.1
    #   sagemaker.spark.search_and_edit_0.1
    #   sagemaker.spark.handle_missing_0.1
    #   sagemaker.spark.s3_destination_0.1
    if not op:
        return "(no operator)"
    last = op.split(".")[-2] if op.endswith(".1") or op.endswith(".0") else op.split(".")[-1]
    return last.replace("_", " ")


def detail_label(node: dict) -> str:
    """Pull a useful detail from parameters when present."""
    params = (node.get("parameters") or {})
    # S3 sources expose dataset_definition
    ds = params.get("dataset_definition") or {}
    if isinstance(ds, dict):
        s3 = ds.get("s3ExecutionContext") or {}
        s3_uri = s3.get("s3Uri") or ds.get("name") or ""
        if s3_uri:
            # Trim to filename if it's a full s3 path
            return s3_uri.rsplit("/", 1)[-1] if s3_uri.rsplit("/", 1)[-1] else s3_uri

    # Destinations
    dest = params.get("output_config") or {}
    if isinstance(dest, dict):
        out = dest.get("s3_path") or dest.get("output_path") or ""
        if out:
            return out

    # Transforms — try to surface the operation name or column
    op_name = params.get("operator") or params.get("operator_name") or ""
    column = params.get("input_column") or params.get("column") or ""
    if op_name and column:
        return f"{op_name} on {column}"
    if op_name:
        return str(op_name)
    if column:
        return f"col={column}"
    return ""


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    print("\n=== Day 4 · Step 4: Inspect Exported Flow ===\n")

    if not FLOW_PATH.exists():
        print(f"  MISSING  {FLOW_PATH}")
        print()
        print("  To produce this file:")
        print("    1. Open Canvas (run check_sagemaker_setup.py for the URL)")
        print("    2. Build your Data Wrangler flow visually")
        print("    3. Save flow -> Download .flow file")
        print(f"    4. Place it at: {FLOW_PATH}")
        print()
        print("  Or pass a custom path:")
        print("    FLOW_FILE=/path/to/file.flow python3 inspect_exported_flow.py")
        sys.exit(1)

    try:
        with open(FLOW_PATH) as f:
            flow = json.load(f)
    except json.JSONDecodeError as e:
        print(f"  FAIL     Not valid JSON: {e}")
        sys.exit(1)

    nodes = flow.get("nodes") or []
    edges = flow.get("edges") or []
    metadata = flow.get("metadata") or {}

    print(f"  FLOW     {FLOW_PATH.name}")
    print(f"  NODES    {len(nodes)}")
    print(f"  EDGES    {len(edges)}")
    if metadata:
        version = metadata.get("version", "unknown")
        print(f"  VERSION  {version}")
    print()

    if not nodes:
        print("  WARN     Flow contains no nodes — nothing to inspect.")
        return

    print(f"  {'#':<4}{'TYPE':<14}{'OPERATOR':<22}DETAIL")
    print(f"  {'-'*4}{'-'*14}{'-'*22}{'-'*40}")
    for i, node in enumerate(nodes, start=1):
        kind = short_type(node)
        op = operator_label(node)
        detail = detail_label(node)
        print(f"  {i:<4}{kind:<14}{op:<22}{detail}")

    # Quick sanity check: is there a source and a destination?
    has_source = any(short_type(n) == "source" for n in nodes)
    has_dest = any(short_type(n) == "destination" for n in nodes)
    n_transforms = sum(1 for n in nodes if short_type(n) == "transform")

    print()
    print(f"  SOURCE       {'present' if has_source else 'MISSING'}")
    print(f"  TRANSFORMS   {n_transforms}")
    print(f"  DESTINATION  {'present' if has_dest else 'MISSING — flow output will not be saved!'}")
    print()

    if has_source and has_dest and n_transforms > 0:
        print("  DONE     Flow looks well-formed.")
        print("           Next: python3 verify_cleaned_data.py")
    else:
        print("  WARN     Flow is incomplete. Make sure to add a destination node in Canvas.")


if __name__ == "__main__":
    main()
