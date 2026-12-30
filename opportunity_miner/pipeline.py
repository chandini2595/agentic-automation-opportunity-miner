"""Orchestrator: intake -> pattern miner -> ROI -> architect -> guardrails.

Produces a ranked list of automation opportunities plus a full trace so
every number in the report can be followed back to an agent decision.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from .architect import run_architect
from .guardrails import run_guardrails
from .intake import ClassifiedTicket, run_intake
from .pattern_miner import Cluster, mine_patterns
from .profiles import PROFILES
from .roi import RoiScore, run_roi

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@dataclass
class Opportunity:
    rank: int
    workflow: str
    label: str
    cluster: Cluster
    roi: RoiScore
    approach: str
    rationale: str
    gate: str
    gate_reasons: list[str]


@dataclass
class PipelineResult:
    opportunities: list[Opportunity]
    classified: list[ClassifiedTicket]
    trace: list[str]
    period_days: int


def load_tickets(path: Path | None = None) -> tuple[list[dict], int]:
    payload = json.loads((path or DATA_DIR / "tickets.json").read_text())
    return payload["tickets"], int(payload.get("period_days", 30))


def run_pipeline(tickets: list[dict] | None = None,
                 period_days: int = 30) -> PipelineResult:
    if tickets is None:
        tickets, period_days = load_tickets()
    classified, trace = run_intake(tickets)
    clusters, miner_trace = mine_patterns(classified)
    roi_scores, roi_trace = run_roi(clusters)
    recs, arch_trace = run_architect([c.workflow for c in clusters])
    gates, gate_trace = run_guardrails(
        recs, {c.workflow: c.avg_confidence for c in clusters})
    trace += miner_trace + roi_trace + arch_trace + gate_trace

    # Actionable opportunities first (by ROI score); guardrail-blocked
    # keep-human workflows rank last no matter how large their raw ROI is.
    ranked = sorted(
        clusters,
        key=lambda c: (gates[c.workflow].decision == "blocked_keep_human",
                       -roi_scores[c.workflow].score, c.workflow))
    opportunities = [
        Opportunity(
            rank=i + 1,
            workflow=c.workflow,
            label=PROFILES[c.workflow].label,
            cluster=c,
            roi=roi_scores[c.workflow],
            approach=recs[c.workflow].approach,
            rationale=recs[c.workflow].rationale,
            gate=gates[c.workflow].decision,
            gate_reasons=gates[c.workflow].reasons,
        )
        for i, c in enumerate(ranked)
    ]
    return PipelineResult(opportunities, classified, trace, period_days)
