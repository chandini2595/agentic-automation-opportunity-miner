"""Agent 1 -- Intake + Classifier.

Normalizes raw tickets and classifies each into a workflow using weighted
keyword rules. Every classification carries the matched keywords and a
confidence score so a human can audit *why* a ticket landed where it did.
In production this agent would be an LLM classifier; the interface
(ticket -> workflow + confidence + evidence) stays the same.
"""

import re
from dataclasses import dataclass, field

# workflow -> {keyword phrase: weight}. Specific phrases outweigh generic ones.
KEYWORDS: dict[str, dict[str, float]] = {
    "password_reset": {"password": 3, "locked out": 3, "account is locked": 3,
                       "locked my account": 3, "mfa reset": 2, "sign in": 1, "log in": 1},
    "vpn_access": {"vpn": 3, "remote access": 3},
    "software_access_request": {"grant access": 3, "access to": 2, "license": 2,
                                "read-only database": 2, "repository": 1},
    "leave_balance": {"leave balance": 3, "pto balance": 3, "leave do i have": 3,
                      "sick leave": 2, "vacation balance": 3, "parental leave": 2,
                      "leave accrue": 2, "time off balance": 3},
    "payslip_copy": {"payslip": 3, "pay stub": 3},
    "address_change": {"address": 3, "moved house": 2, "emergency contact": 1},
    "invoice_status": {"invoice": 3, "remittance": 2, "purchase order": 1},
    "expense_reimbursement": {"expense": 3, "reimbursement": 3, "mileage": 2, "receipt": 1},
    "nda_review": {"nda": 3, "confidentiality clause": 2},
    "contract_clause_lookup": {"clause": 3, "contract": 2, "agreement": 2, "liability cap": 3},
    "onboarding_equipment": {"laptop": 2, "equipment": 3, "headset": 2,
                             "docking station": 3, "monitor": 1, "new starter": 1, "new joiner": 1},
}

REQUIRED_FIELDS = ("id", "department", "title", "description", "handling_minutes")


@dataclass
class ClassifiedTicket:
    ticket: dict
    workflow: str
    confidence: float
    evidence: list[str] = field(default_factory=list)


def normalize(ticket: dict) -> dict:
    """Validate and clean one raw ticket. Raises ValueError on bad input."""
    missing = [f for f in REQUIRED_FIELDS if ticket.get(f) in (None, "")]
    if missing:
        raise ValueError(f"ticket {ticket.get('id', '?')} missing fields: {missing}")
    minutes = ticket["handling_minutes"]
    if not isinstance(minutes, (int, float)) or minutes <= 0:
        raise ValueError(f"ticket {ticket['id']} handling_minutes must be positive")
    cleaned = dict(ticket)
    cleaned["title"] = " ".join(str(ticket["title"]).split())
    cleaned["description"] = " ".join(str(ticket["description"]).split())
    cleaned["department"] = str(ticket["department"]).strip()
    return cleaned


def classify(ticket: dict) -> ClassifiedTicket:
    """Classify one normalized ticket into a workflow with evidence."""
    text = f"{ticket['title']} {ticket['description']}".lower()
    scores: dict[str, float] = {}
    hits: dict[str, list[str]] = {}
    for workflow, keywords in KEYWORDS.items():
        for phrase, weight in keywords.items():
            if re.search(rf"\b{re.escape(phrase)}\b", text):
                scores[workflow] = scores.get(workflow, 0.0) + weight
                hits.setdefault(workflow, []).append(phrase)
    if not scores:
        return ClassifiedTicket(ticket, "unknown", 0.0, [])
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    best, best_score = ranked[0]
    runner_up = ranked[1][1] if len(ranked) > 1 else 0.0
    # Confidence rewards a strong absolute match and a clear margin.
    confidence = round(min(0.99, best_score / (best_score + runner_up + 1.0) + 0.25), 3)
    return ClassifiedTicket(ticket, best, confidence, hits[best])


def run_intake(tickets: list[dict]) -> tuple[list[ClassifiedTicket], list[str]]:
    """Intake agent entry point. Returns (classified, trace lines)."""
    classified, trace = [], []
    for raw in tickets:
        ticket = normalize(raw)
        result = classify(ticket)
        classified.append(result)
        trace.append(
            f"[intake] {ticket['id']} -> {result.workflow} "
            f"(conf {result.confidence:.2f}, evidence: {', '.join(result.evidence) or 'none'})"
        )
    return classified, trace
