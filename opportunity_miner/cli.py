"""CLI: ranked automation opportunities with optional agent trace.

Usage:
    python3 -m opportunity_miner.cli [--top N] [--trace] [--json]
"""

import argparse
import json

from .pipeline import run_pipeline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top", type=int, default=10, help="opportunities to show")
    parser.add_argument("--trace", action="store_true", help="print the full agent trace")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    result = run_pipeline()
    top = result.opportunities[: args.top]

    if args.json:
        print(json.dumps({
            "period_days": result.period_days,
            "opportunities": [{
                "rank": o.rank, "workflow": o.workflow, "label": o.label,
                "tickets": o.cluster.volume,
                "avg_handling_minutes": round(o.cluster.avg_minutes, 1),
                "hours_saved_per_month": o.roi.hours_saved_per_month,
                "risk_adjusted_hours": o.roi.risk_adjusted_hours,
                "roi_score": o.roi.score, "approach": o.approach,
                "gate": o.gate, "examples": o.cluster.examples,
            } for o in top],
        }, indent=2))
        return 0

    print(f"Agentic Automation Opportunity Miner "
          f"({len(result.classified)} mock tickets, {result.period_days}-day period)\n")
    header = f"{'#':<3} {'Workflow':<34} {'Tix':>4} {'AvgMin':>7} {'Hrs/mo':>7} {'Score':>6}  Approach / Gate"
    print(header)
    print("-" * len(header))
    for o in top:
        print(f"{o.rank:<3} {o.label:<34} {o.cluster.volume:>4} "
              f"{o.cluster.avg_minutes:>7.1f} {o.roi.hours_saved_per_month:>7.2f} "
              f"{o.roi.score:>6.1f}  {o.approach} / {o.gate}")
    print("\nTop opportunity detail:")
    for o in top[:3]:
        print(f"  {o.rank}. {o.label} -- {o.rationale}")
        print(f"     Gate: {o.gate}. {' '.join(o.gate_reasons)}")
        print(f"     Examples: {'; '.join(o.cluster.examples)}")
    if args.trace:
        print("\n--- Agent trace ---")
        print("\n".join(result.trace))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
