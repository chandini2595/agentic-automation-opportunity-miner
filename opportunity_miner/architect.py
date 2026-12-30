"""Agent 4 -- Solution Architect.

Recommends *how* to automate each workflow -- Copilot Studio (low-code
agent on existing SaaS), a custom agent (APIs, reasoning, multi-system),
RPA (legacy UI, no API), or keep-human -- with the rationale spelled out.
Decision order matters: safety first, then fit.
"""

from dataclasses import dataclass

from .profiles import PROFILES

COPILOT_STUDIO = "copilot_studio"
CUSTOM_AGENT = "custom_agent"
RPA = "rpa"
KEEP_HUMAN = "keep_human"


@dataclass
class Recommendation:
    workflow: str
    approach: str
    rationale: str


def recommend(workflow: str) -> Recommendation:
    p = PROFILES[workflow]
    if workflow == "unknown":
        return Recommendation(workflow, KEEP_HUMAN,
                              "Unclassified tickets need human triage before any automation.")
    if p.risk >= 0.85 or p.judgment >= 0.85:
        return Recommendation(
            workflow, KEEP_HUMAN,
            f"Risk {p.risk:.2f} / judgment {p.judgment:.2f} too high for autonomous handling; "
            "agent may assist (summarize, draft) but a human decides.")
    if p.legacy_ui and not p.api_available:
        return Recommendation(
            workflow, RPA,
            "Work happens in a legacy UI with no API; an RPA bot following the "
            "existing screens is the pragmatic path.")
    if p.systems >= 3 or (p.judgment >= 0.4 and p.api_available):
        return Recommendation(
            workflow, CUSTOM_AGENT,
            f"Touches {p.systems} system(s) with judgment {p.judgment:.2f}; needs tool "
            "calling, policy checks, and orchestration beyond a low-code bot.")
    if p.structured_input >= 0.7 and p.systems <= 2:
        return Recommendation(
            workflow, COPILOT_STUDIO,
            f"Structured input ({p.structured_input:.2f}), {p.systems} system(s), "
            "standard SaaS data -- a Copilot Studio agent with a connector covers it.")
    return Recommendation(
        workflow, CUSTOM_AGENT,
        "Does not fit the low-code pattern cleanly; a small custom agent gives "
        "the needed control over retrieval and guardrails.")


def run_architect(workflows: list[str]) -> tuple[dict[str, Recommendation], list[str]]:
    recs, trace = {}, []
    for wf in workflows:
        rec = recommend(wf)
        recs[wf] = rec
        trace.append(f"[architect] {wf} -> {rec.approach}: {rec.rationale}")
    return recs, trace
