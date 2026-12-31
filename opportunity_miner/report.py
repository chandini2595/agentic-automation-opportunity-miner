"""Export the ranked automation backlog as Markdown or CSV.

The CLI table is for a terminal; these exports are for sharing the backlog
with stakeholders (a Markdown report for docs/PRs, CSV for spreadsheets).
Both are deterministic renderings of the same pipeline result -- no new
numbers are computed here.
"""

import csv
import io

from .pipeline import PipelineResult

_COLUMNS = ["rank", "workflow", "label", "tickets", "avg_handling_minutes",
            "hours_saved_per_month", "risk_adjusted_hours", "roi_score",
            "approach", "gate"]


def _rows(result: PipelineResult, top: int | None = None) -> list[dict]:
    opportunities = result.opportunities[:top] if top else result.opportunities
    return [{
        "rank": o.rank, "workflow": o.workflow, "label": o.label,
        "tickets": o.cluster.volume,
        "avg_handling_minutes": round(o.cluster.avg_minutes, 1),
        "hours_saved_per_month": o.roi.hours_saved_per_month,
        "risk_adjusted_hours": o.roi.risk_adjusted_hours,
        "roi_score": o.roi.score, "approach": o.approach, "gate": o.gate,
        "_rationale": o.rationale, "_gate_reasons": o.gate_reasons,
        "_examples": o.cluster.examples,
    } for o in opportunities]


def to_csv(result: PipelineResult, top: int | None = None) -> str:
    """Ranked backlog as CSV (one row per opportunity)."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=_COLUMNS, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(_rows(result, top))
    return buffer.getvalue()


def to_markdown(result: PipelineResult, top: int | None = None) -> str:
    """Ranked backlog as a shareable Markdown report."""
    rows = _rows(result, top)
    lines = [
        "# Automation Opportunity Backlog",
        "",
        f"Mined from {len(result.classified)} tickets over a "
        f"{result.period_days}-day period by the intake, pattern-miner, ROI, "
        "architect, and guardrail agents. Blocked keep-human workflows rank "
        "last regardless of raw ROI.",
        "",
        "| # | Workflow | Tickets | Avg min | Hrs/mo saved | Score | Approach | Gate |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- | --- |",
    ]
    for r in rows:
        lines.append(
            f"| {r['rank']} | {r['label']} | {r['tickets']} | "
            f"{r['avg_handling_minutes']} | {r['hours_saved_per_month']} | "
            f"{r['roi_score']} | {r['approach']} | {r['gate']} |")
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
