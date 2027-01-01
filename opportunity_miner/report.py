"""Export the ranked automation backlog as Markdown or CSV.

The CLI table is for a terminal; these exports are for sharing the backlog
with stakeholders (a Markdown report for docs/PRs, CSV for spreadsheets).
Both are deterministic renderings of the same pipeline result -- no new
numbers are computed here.
"""

import csv
import io

from .cost_model import estimate_payback
from .pipeline import PipelineResult

_COLUMNS = ["rank", "workflow", "label", "tickets", "avg_handling_minutes",
            "hours_saved_per_month", "risk_adjusted_hours", "roi_score",
            "approach", "gate", "build_hours",
            "payback_months", "payback_verdict"]


def _rows(result: PipelineResult, top: int | None = None,
          volume_scale: float = 1.0) -> list[dict]:
    opportunities = result.opportunities[:top] if top else result.opportunities
    rows = []
    for o in opportunities:
        payback = estimate_payback(o.workflow, o.approach,
                                   o.roi.risk_adjusted_hours, volume_scale)
        rows.append({
        "rank": o.rank, "workflow": o.workflow, "label": o.label,
        "tickets": o.cluster.volume,
        "avg_handling_minutes": round(o.cluster.avg_minutes, 1),
        "hours_saved_per_month": o.roi.hours_saved_per_month,
        "risk_adjusted_hours": o.roi.risk_adjusted_hours,
        "roi_score": o.roi.score, "approach": o.approach, "gate": o.gate,
        "_rationale": o.rationale, "_gate_reasons": o.gate_reasons,
        "_examples": o.cluster.examples,
        "build_hours": payback.build_hours,
        "payback_months": payback.payback_months,
        "payback_verdict": payback.verdict,
        })
    return rows


def to_csv(result: PipelineResult, top: int | None = None,
           volume_scale: float = 1.0) -> str:
    """Ranked backlog as CSV (one row per opportunity)."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=_COLUMNS, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(_rows(result, top, volume_scale))
    return buffer.getvalue()


def to_markdown(result: PipelineResult, top: int | None = None,
                volume_scale: float = 1.0) -> str:
    """Ranked backlog as a shareable Markdown report."""
    rows = _rows(result, top, volume_scale)
    lines = [
        "# Automation Opportunity Backlog",
        "",
        f"Mined from {len(result.classified)} tickets over a "
        f"{result.period_days}-day period by the intake, pattern-miner, ROI, "
        "architect, and guardrail agents. Blocked keep-human workflows rank "
        "last regardless of raw ROI. Payback assumes build/run hours from "
        f"cost_model.ASSUMPTIONS at {volume_scale:g}x ticket volume.",
        "",
        "| # | Workflow | Tickets | Avg min | Hrs/mo saved | Score | Approach | Gate | Payback |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- | --- | --- |",
    ]
    for r in rows:
        lines.append(
            f"| {r['rank']} | {r['label']} | {r['tickets']} | "
            f"{r['avg_handling_minutes']} | {r['hours_saved_per_month']} | "
            f"{r['roi_score']} | {r['approach']} | {r['gate']} | "
            f"{(str(r['payback_months']) + ' mo') if r['payback_months'] is not None else '—'} "
            f"({r['payback_verdict']}) |")
    lines += ["", "## Top opportunity detail", ""]
    for r in rows[:3]:
        lines += [
            f"### {r['rank']}. {r['label']}",
            "",
            f"- **Recommendation:** {r['approach']} -- {r['_rationale']}",
            f"- **Gate:** {r['gate']}. {' '.join(r['_gate_reasons'])}",
            f"- **Examples:** {'; '.join(r['_examples'])}",
            "",
        ]
    return "\n".join(lines).rstrip() + "\n"
