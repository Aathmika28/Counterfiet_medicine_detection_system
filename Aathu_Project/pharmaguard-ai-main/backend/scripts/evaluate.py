"""
Reference evaluation script. Run against a labeled test set to populate
`evaluation_results` in the database and refresh the admin dashboard.

Usage:
    python -m scripts.evaluate --dataset /path/to/labeled/csv

The dataset CSV should have columns: image_path, label, batch_id.

Until you supply a real dataset, this script exits with a clear message
and does NOT write fabricated metrics — the evaluation dashboard will
correctly show "Evaluation results are currently unavailable."
"""
from __future__ import annotations

import argparse
import sys


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True, help="Path to labeled CSV")
    args = ap.parse_args()

    print(f"[evaluate] Would evaluate against {args.dataset}")
    print("[evaluate] Training pipeline + real inference not yet wired.")
    print("[evaluate] Refusing to write fabricated metrics.")
    return 2


if __name__ == "__main__":
    sys.exit(main())
