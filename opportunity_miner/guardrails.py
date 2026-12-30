"""Agent 5 -- Guardrail / Approval Gate.

Decides what may ship as an autonomous pilot, what needs a named human
approver first, and what is blocked from automation. Rules are explicit
and ordered; the gate can only *restrict* the architect's recommendation,
never loosen it.
"""

from dataclasses import dataclass

from .architect import KEEP_HUMAN, Recommendation
from .profiles import PROFILES

APPROVED_FOR_PILOT = "approved_for_pilot"
HUMAN_APPROVAL_REQUIRED = "human_approval_required"
BLOCKED_KEEP_HUMAN = "blocked_keep_human"


@dataclass
class GateDecision:
    workflow: str
    decision: str
    reasons: list[str]


def evaluate_gate(workflow: str, rec: Recommendation, avg_confidence: float) -> GateDecision:
    p = PROFILES[workflow]
    if rec.approach == KEEP_HUMAN:
        return GateDecision(workflow, BLOCKED_KEEP_HUMAN,
                            ["Architect recommended keep-human; automation blocked."])
    reasons: list[str] = []
    if p.sensitive_data:
        reasons.append("Touches sensitive/personal data: require identity verification, "
                       "least-privilege access, and audit logging.")
    if p.write_action:
        reasons.append("Performs write actions: require human approval for the pilot "
                       "and a rollback path.")
    if p.risk >= 0.6:
        reasons.append(f"Risk {p.risk:.2f} >= 0.60: named approver required before go-live.")
    if avg_confidence < 0.6:
        reasons.append(f"Classifier confidence {avg_confidence:.2f} is low: "
                       "route low-confidence cases to humans.")
    if reasons:
        return GateDecision(workflow, HUMAN_APPROVAL_REQUIRED, reasons)
    return GateDecision(workflow, APPROVED_FOR_PILOT,
                        ["Read-only, low risk, confident classification: safe pilot."])


def run_guardrails(recs: dict[str, Recommendation],
                   confidence: dict[str, float]) -> tuple[dict[str, GateDecision], list[str]]:
    decisions, trace = {}, []
    for wf, rec in recs.items():
        gate = evaluate_gate(wf, rec, confidence.get(wf, 0.0))
        decisions[wf] = gate
        trace.append(f"[guardrail] {wf} -> {gate.decision}: {' '.join(gate.reasons)}")
    return decisions, trace
