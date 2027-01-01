"""Cost / payback model for ranked automation opportunities.

ROI alone rewards automating anything with volume. This module adds the
other side of the ledger -- what the automation costs to build and run --
using explicit, challengeable assumptions per approach:

    net_hours_per_month = risk_adjusted_hours * volume_scale - run_hours_per_month

``volume_scale`` is a sensitivity knob: the bundled mock queue is only
65 tickets/month, so at face value almost nothing pays back -- which is
itself the honest finding. Scaling volume (e.g. 20x for a real enterprise
queue) shows which opportunities pay back first as volume grows.
    payback_months      = build_hours / net_hours_per_month

Build/run figures are stated assumptions for the mock demo (engineering
hours, not dollars), in one place so a reviewer can change them and
re-run. Keep-human workflows have no build and no payback: the guardrail
gate has already decided a human stays in charge.
"""

from dataclasses import dataclass

from .architect import COPILOT_STUDIO, CUSTOM_AGENT, KEEP_HUMAN, RPA

# approach -> (one-time build hours, run/maintenance hours per month)
ASSUMPTIONS: dict[str, tuple[float, float]] = {
    COPILOT_STUDIO: (16.0, 1.0),   # low-code agent + connector + testing
    RPA: (40.0, 3.0),              # bot build + screen-change maintenance
    CUSTOM_AGENT: (80.0, 4.0),     # APIs, guardrails, eval, deployment
    KEEP_HUMAN: (0.0, 0.0),
}


@dataclass
class Payback:
    workflow: str
    approach: str
    build_hours: float
    run_hours_per_month: float
    net_hours_per_month: float
    payback_months: float | None  # None = never pays back / keep-human
    verdict: str  # quick_win | worthwhile | slow | not_worthwhile | keep_human


def estimate_payback(workflow: str, approach: str,
                     risk_adjusted_hours: float,
                     volume_scale: float = 1.0) -> Payback:
    build, run = ASSUMPTIONS[approach]
    if approach == KEEP_HUMAN:
        return Payback(workflow, approach, 0.0, 0.0, 0.0, None, "keep_human")
    net = round(risk_adjusted_hours * volume_scale - run, 2)
    if net <= 0:
        return Payback(workflow, approach, build, run, net, None,
                       "not_worthwhile")
    months = round(build / net, 1)
    verdict = ("quick_win" if months <= 3 else
               "worthwhile" if months <= 12 else "slow")
    return Payback(workflow, approach, build, run, net, months, verdict)
