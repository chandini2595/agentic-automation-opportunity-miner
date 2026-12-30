"""Workflow profiles: the architect's prior knowledge about each workflow.

Scores are 0..1 and deliberately explicit so every downstream decision
(ROI, build-vs-buy, guardrails) can be traced back to a stated assumption
instead of a black box.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class WorkflowProfile:
    label: str
    automatability: float   # share of handling time an agent could remove
    risk: float             # harm if the agent acts wrongly (money, legal, access)
    judgment: float         # how much human judgment each case needs
    structured_input: float # how form-like / predictable the request is
    systems: int            # systems the workflow touches
    api_available: bool     # clean APIs exist for those systems
    legacy_ui: bool         # work happens in a legacy UI with no API
    write_action: bool      # agent would change state, not just answer
    sensitive_data: bool    # PII / payroll / legal content involved


PROFILES: dict[str, WorkflowProfile] = {
    "password_reset": WorkflowProfile(
        "Password / account reset", 0.9, 0.45, 0.1, 0.9, 1, True, False, True, False),
    "vpn_access": WorkflowProfile(
        "VPN / remote access help", 0.65, 0.4, 0.45, 0.6, 2, True, False, True, False),
    "software_access_request": WorkflowProfile(
        "Software access request", 0.6, 0.65, 0.45, 0.8, 3, True, False, True, False),
    "leave_balance": WorkflowProfile(
        "Leave / PTO balance lookup", 0.95, 0.25, 0.05, 0.9, 1, True, False, False, True),
    "payslip_copy": WorkflowProfile(
        "Payslip copy request", 0.9, 0.55, 0.1, 0.9, 1, True, False, False, True),
    "address_change": WorkflowProfile(
        "Address / personal detail change", 0.75, 0.5, 0.2, 0.9, 2, True, False, True, True),
    "invoice_status": WorkflowProfile(
        "Invoice payment status", 0.8, 0.4, 0.25, 0.7, 2, True, False, False, False),
    "expense_reimbursement": WorkflowProfile(
        "Expense reimbursement help", 0.65, 0.55, 0.4, 0.7, 2, True, False, True, True),
    "nda_review": WorkflowProfile(
        "NDA review", 0.3, 0.9, 0.9, 0.3, 1, False, False, True, True),
    "contract_clause_lookup": WorkflowProfile(
        "Contract clause lookup", 0.7, 0.7, 0.55, 0.5, 1, True, False, False, True),
    "onboarding_equipment": WorkflowProfile(
        "Onboarding equipment request", 0.55, 0.3, 0.3, 0.8, 2, False, True, True, False),
    "unknown": WorkflowProfile(
        "Unclassified", 0.2, 0.6, 0.7, 0.2, 1, False, False, False, False),
}
