"""Run the evaluator against golden labels and print honest metrics.

Usage (from repo root):
    python3 eval/run_eval.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from opportunity_miner.evaluator import evaluate  # noqa: E402


def main() -> int:
    metrics = evaluate()
    print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
