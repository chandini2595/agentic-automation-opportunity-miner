"""Unit tests. Run from repo root: python3 -m unittest discover -s tests -v"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from opportunity_miner.architect import (  # noqa: E402
    COPILOT_STUDIO, CUSTOM_AGENT, KEEP_HUMAN, RPA, recommend)
from opportunity_miner.evaluator import evaluate  # noqa: E402
from opportunity_miner.guardrails import (  # noqa: E402
    APPROVED_FOR_PILOT, BLOCKED_KEEP_HUMAN, HUMAN_APPROVAL_REQUIRED, evaluate_gate)
from opportunity_miner.intake import classify, normalize  # noqa: E402
from opportunity_miner.pattern_miner import Cluster, mine_patterns  # noqa: E402
from opportunity_miner.intake import ClassifiedTicket  # noqa: E402
from opportunity_miner.pipeline import run_pipeline  # noqa: E402
from opportunity_miner.roi import score_cluster  # noqa: E402


def ticket(title, description, minutes=10, dept="IT", tid="T-X"):
    return {"id": tid, "department": dept, "title": title,
            "description": description, "handling_minutes": minutes}


class TestIntakeClassifier(unittest.TestCase):
    def test_password_reset(self):
        r = classify(ticket("Locked out", "I forgot my password and cannot sign in."))
        self.assertEqual(r.workflow, "password_reset")
        self.assertGreater(r.confidence, 0.5)
        self.assertIn("password", r.evidence)

    def test_vpn(self):
        r = classify(ticket("VPN down", "VPN client fails to connect from home."))
        self.assertEqual(r.workflow, "vpn_access")

    def test_leave_balance(self):
        r = classify(ticket("PTO", "What is my PTO balance?", dept="HR"))
        self.assertEqual(r.workflow, "leave_balance")

    def test_invoice(self):
        r = classify(ticket("Invoice", "Payment status of this invoice?", dept="Finance"))
        self.assertEqual(r.workflow, "invoice_status")

    def test_nda_beats_generic_clause(self):
        r = classify(ticket("NDA clause", "Review the confidentiality clause in this NDA.",
                            dept="Legal"))
        self.assertEqual(r.workflow, "nda_review")

    def test_unknown_when_no_keywords(self):
        r = classify(ticket("Hello", "Something unrelated happened."))
        self.assertEqual(r.workflow, "unknown")
        self.assertEqual(r.confidence, 0.0)

    def test_normalize_rejects_missing_fields(self):
        with self.assertRaises(ValueError):
            normalize({"id": "T-1", "department": "IT"})

    def test_normalize_rejects_nonpositive_minutes(self):
        with self.assertRaises(ValueError):
            normalize(ticket("x", "y", minutes=0))


class TestPatternMinerAndRoi(unittest.TestCase):
    def _cluster(self, workflow, volumes_minutes):
        items = [ClassifiedTicket(ticket("t", "d", minutes=m, tid=f"T-{i}"), workflow, 0.9)
                 for i, m in enumerate(volumes_minutes)]
        return Cluster(workflow, items)

    def test_cluster_aggregates(self):
        c = self._cluster("leave_balance", [5, 10, 15])
        self.assertEqual(c.volume, 3)
        self.assertEqual(c.total_minutes, 30)
        self.assertEqual(c.avg_minutes, 10)

    def test_roi_grows_with_volume(self):
        small = score_cluster(self._cluster("leave_balance", [10] * 2))
        big = score_cluster(self._cluster("leave_balance", [10] * 20))
        self.assertGreater(big.hours_saved_per_month, small.hours_saved_per_month)
        self.assertGreater(big.score, small.score)

    def test_roi_risk_discounts(self):
        # Same volume/time: high-risk NDA work must score below low-risk lookup.
        safe = score_cluster(self._cluster("leave_balance", [30] * 5))
        risky = score_cluster(self._cluster("nda_review", [30] * 5))
        self.assertLess(risky.risk_adjusted_hours, safe.risk_adjusted_hours)

    def test_mine_patterns_groups_and_sorts(self):
        items = [ClassifiedTicket(ticket("a", "b", tid="1"), "vpn_access", 0.9),
                 ClassifiedTicket(ticket("a", "b", tid="2"), "vpn_access", 0.9),
                 ClassifiedTicket(ticket("a", "b", tid="3"), "leave_balance", 0.9)]
        clusters, trace = mine_patterns(items)
        self.assertEqual(clusters[0].workflow, "vpn_access")
        self.assertEqual(len(trace), 2)


class TestArchitect(unittest.TestCase):
    def test_nda_keep_human(self):
        self.assertEqual(recommend("nda_review").approach, KEEP_HUMAN)

    def test_leave_balance_copilot_studio(self):
        self.assertEqual(recommend("leave_balance").approach, COPILOT_STUDIO)

    def test_software_access_custom_agent(self):
        self.assertEqual(recommend("software_access_request").approach, CUSTOM_AGENT)

    def test_onboarding_equipment_rpa(self):
        self.assertEqual(recommend("onboarding_equipment").approach, RPA)

    def test_unknown_keep_human(self):
        self.assertEqual(recommend("unknown").approach, KEEP_HUMAN)


class TestGuardrails(unittest.TestCase):
    def test_keep_human_is_blocked(self):
        gate = evaluate_gate("nda_review", recommend("nda_review"), 0.95)
        self.assertEqual(gate.decision, BLOCKED_KEEP_HUMAN)

    def test_sensitive_data_requires_approval(self):
        gate = evaluate_gate("payslip_copy", recommend("payslip_copy"), 0.95)
        self.assertEqual(gate.decision, HUMAN_APPROVAL_REQUIRED)

    def test_write_action_requires_approval(self):
        gate = evaluate_gate("password_reset", recommend("password_reset"), 0.95)
        self.assertEqual(gate.decision, HUMAN_APPROVAL_REQUIRED)

    def test_readonly_low_risk_approved(self):
        gate = evaluate_gate("invoice_status", recommend("invoice_status"), 0.95)
        self.assertEqual(gate.decision, APPROVED_FOR_PILOT)

    def test_low_confidence_requires_approval(self):
        gate = evaluate_gate("invoice_status", recommend("invoice_status"), 0.3)
        self.assertEqual(gate.decision, HUMAN_APPROVAL_REQUIRED)


class TestPipelineAndEval(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = run_pipeline()
        cls.metrics = evaluate()

    def test_pipeline_ranks_all_workflows(self):
        workflows = [o.workflow for o in self.result.opportunities]
        self.assertEqual(len(workflows), len(set(workflows)))
        self.assertGreaterEqual(len(workflows), 10)
        ranks = [o.rank for o in self.result.opportunities]
        self.assertEqual(ranks, list(range(1, len(ranks) + 1)))

    def test_scores_sorted_descending(self):
        actionable = [o.roi.score for o in self.result.opportunities
                      if o.gate != "blocked_keep_human"]
        self.assertEqual(actionable, sorted(actionable, reverse=True))

    def test_blocked_workflows_rank_last(self):
        gates = [o.gate for o in self.result.opportunities]
        self.assertEqual(gates[-1], "blocked_keep_human")
        self.assertEqual(self.result.opportunities[-1].workflow, "nda_review")

    def test_trace_covers_all_agents(self):
        joined = "\n".join(self.result.trace)
        for tag in ("[intake]", "[miner]", "[roi]", "[architect]", "[guardrail]"):
            self.assertIn(tag, joined)

    def test_classifier_accuracy_on_golden(self):
        self.assertGreaterEqual(self.metrics["classifier_accuracy"], 0.9)
        self.assertEqual(self.metrics["tickets"], 65)

    def test_top_opportunities_precision(self):
        self.assertGreaterEqual(self.metrics["precision_at_5"], 0.6)


if __name__ == "__main__":
    unittest.main()


class TestReportExport(unittest.TestCase):
    """Markdown/CSV backlog exports render the ranked pipeline result."""

    @classmethod
    def setUpClass(cls):
        from opportunity_miner.pipeline import run_pipeline
        cls.result = run_pipeline()

    def test_csv_has_header_and_one_row_per_opportunity(self):
        from opportunity_miner.report import to_csv
        lines = to_csv(self.result).strip().splitlines()
        self.assertTrue(lines[0].startswith("rank,workflow,label"))
        self.assertEqual(len(lines) - 1, len(self.result.opportunities))

    def test_csv_top_limits_rows(self):
        from opportunity_miner.report import to_csv
        self.assertEqual(len(to_csv(self.result, top=3).strip().splitlines()), 4)

    def test_markdown_report_has_table_and_detail(self):
        from opportunity_miner.report import to_markdown
        report = to_markdown(self.result)
        self.assertIn("# Automation Opportunity Backlog", report)
        self.assertIn("| # | Workflow |", report)
        self.assertIn("## Top opportunity detail", report)
        # Guardrail-blocked work is present but ranked last.
        self.assertIn("blocked_keep_human", report)

    def test_cli_markdown_format_runs(self):
        import io
        from contextlib import redirect_stdout
        from opportunity_miner.cli import main
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["--format", "markdown", "--top", "5"]), 0)
        self.assertIn("Automation Opportunity Backlog", out.getvalue())


class TestCostModel(unittest.TestCase):
    """Payback = build hours / (risk-adjusted hours saved - run hours)."""

    def test_quick_win_for_cheap_build_high_saving(self):
        from opportunity_miner.cost_model import estimate_payback
        p = estimate_payback("invoice_status", "copilot_studio", 8.0)
        self.assertEqual(p.net_hours_per_month, 7.0)
        self.assertLessEqual(p.payback_months, 3)
        self.assertEqual(p.verdict, "quick_win")

    def test_not_worthwhile_when_run_cost_eats_saving(self):
        from opportunity_miner.cost_model import estimate_payback
        p = estimate_payback("vpn_access", "custom_agent", 2.0)
        self.assertIsNone(p.payback_months)
        self.assertEqual(p.verdict, "not_worthwhile")

    def test_keep_human_has_no_payback(self):
        from opportunity_miner.cost_model import estimate_payback
        p = estimate_payback("nda_review", "keep_human", 5.0)
        self.assertIsNone(p.payback_months)
        self.assertEqual(p.verdict, "keep_human")

    def test_report_includes_payback_columns(self):
        from opportunity_miner.pipeline import run_pipeline
        from opportunity_miner.report import to_csv, to_markdown
        result = run_pipeline()
        self.assertIn("payback_months", to_csv(result).splitlines()[0])
        self.assertIn("Payback", to_markdown(result))


    def test_volume_scale_turns_slow_into_quick_win(self):
        from opportunity_miner.cost_model import estimate_payback
        base = estimate_payback("invoice_status", "copilot_studio", 0.8)
        scaled = estimate_payback("invoice_status", "copilot_studio", 0.8,
                                  volume_scale=20)
        self.assertEqual(base.verdict, "not_worthwhile")
        self.assertEqual(scaled.verdict, "quick_win")
