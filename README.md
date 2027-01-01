# Agentic Automation Opportunity Miner

A multi-agent system that mines enterprise service tickets (HR / IT / Legal /
Finance), clusters the repetitive workflows hiding in them, scores each
cluster's automation ROI, recommends *how* to automate it (Copilot Studio vs
custom agent vs RPA vs keep-human), applies guardrail / human-approval
gates, and evaluates itself against hand-labelled golden data.

> **Honest scope:** this is a mock-data demo. The 65 tickets are synthetic,
> and the "agents" are deterministic, explainable rule-based stand-ins for
> LLM agents -- Python standard library only, no API keys, no network calls.
> It is not a production system and is not affiliated with any employer.
> The point is the architecture: each agent has a clear interface, emits a
> trace of its decisions, and can be swapped for a real LLM/tool-calling
> implementation without changing the pipeline.

## Problem

Automation teams usually pick projects by anecdote ("everyone hates password
resets") instead of evidence. The ticket queue already contains the evidence:
volume × handling time × repetitiveness. This project turns a month of
tickets into a ranked, risk-adjusted automation backlog where every ranking
can be traced back to stated assumptions -- and where high-ROI but dangerous
work (e.g. NDA review) is explicitly blocked from autonomous handling.

## Architecture

```mermaid
flowchart LR
    T[Mock tickets<br/>data/tickets.json] --> A1[1. Intake + Classifier]
    A1 --> A2[2. Pattern Miner]
    A2 --> A3[3. ROI Scorer]
    A3 --> A4[4. Solution Architect]
    A4 --> A5[5. Guardrail / Approval Gate]
    A5 --> R[Ranked opportunities<br/>CLI + web dashboard]
    G[Golden labels<br/>data/golden_labels.json] --> A6[6. Evaluator]
    R --> A6
    A1 -. trace .-> TR[Full agent trace]
    A2 -. trace .-> TR
    A3 -. trace .-> TR
    A4 -. trace .-> TR
    A5 -. trace .-> TR
```

## Agents

| # | Agent | Module | What it does |
|---|-------|--------|--------------|
| 1 | Intake + Classifier | `opportunity_miner/intake.py` | Validates/normalizes tickets; classifies each into a workflow with weighted keyword rules, returning confidence + matched-keyword evidence |
| 2 | Pattern Miner | `opportunity_miner/pattern_miner.py` | Clusters tickets by workflow; volume, handling-time load, department mix, examples |
| 3 | ROI Scorer | `opportunity_miner/roi.py` | `hours_saved = volume × avg_minutes/60 × automatability`, discounted by risk and classifier confidence; log-scaled 0–100 score |
| 4 | Solution Architect | `opportunity_miner/architect.py` | Build-vs-buy decision: Copilot Studio / custom agent / RPA / keep-human, with written rationale |
| 5 | Guardrail Gate | `opportunity_miner/guardrails.py` | Approves a pilot, requires human approval, or blocks automation; can only restrict the architect, never loosen |
| 6 | Evaluator | `opportunity_miner/evaluator.py` | Classifier accuracy, cluster purity, and precision@5 of the ranking vs golden labels |

Workflow assumptions (automatability, risk, judgment, systems touched, API
availability, sensitive data, write actions) live in
`opportunity_miner/profiles.py` as explicit 0–1 scores, so every downstream
decision is auditable.

## Quick start

No dependencies. Python 3.10+.

```bash
# Ranked opportunities (CLI)
python3 -m opportunity_miner.cli --top 11

# Same, with the full agent trace
python3 -m opportunity_miner.cli --trace

# Machine-readable output
python3 -m opportunity_miner.cli --json

# Shareable backlog report (Markdown for docs, CSV for spreadsheets;
# both include build-hours and payback-period estimates per opportunity)
python3 -m opportunity_miner.cli --format markdown --output backlog.md
python3 -m opportunity_miner.cli --format csv --top 11

# Payback sensitivity at enterprise-queue volume (mock queue is tiny:
# at 1x almost nothing pays back, which is itself the honest finding)
python3 -m opportunity_miner.cli --format markdown --volume-scale 20

# Web dashboard (then open http://127.0.0.1:8000)
python3 -m opportunity_miner.web --port 8000

# Tests (37 unit tests)
python3 -m unittest discover -s tests -v

# Evaluation against golden labels
python3 eval/run_eval.py
```

## Example output (actual run)

```
Agentic Automation Opportunity Miner (65 mock tickets, 30-day period)

#   Workflow                            Tix  AvgMin  Hrs/mo  Score  Approach / Gate
-----------------------------------------------------------------------------------
1   VPN / remote access help              7    14.3    1.08   34.9  custom_agent / human_approval_required
2   Onboarding equipment request          5    21.0    0.96   32.9  rpa / human_approval_required
3   Invoice payment status                7    10.6    0.99   32.3  copilot_studio / approved_for_pilot
4   Contract clause lookup                4    24.5    1.14   30.8  custom_agent / human_approval_required
5   Password / account reset              8     8.6    1.03   30.7  copilot_studio / human_approval_required
...
11  NDA review                            5    51.0    1.27   28.4  keep_human / blocked_keep_human
```

Note the last row: NDA review has the largest raw hours-saved (long handling
times) but ranks last because the guardrail gate blocks it -- ROI never
overrides safety.

## Evaluation results (actual run)

From `python3 eval/run_eval.py` on the bundled mock data:

| Metric | Result |
|--------|--------|
| Tickets evaluated | 65 |
| Classifier accuracy vs golden labels | 1.000 (65/65) |
| Mean cluster purity | 1.000 |
| Precision@5 (ranked top-5 vs expected top-5) | 0.600 (3/5) |
| Unit tests | 37 passing |

The precision@5 gap is informative, not hidden: the golden "expected top"
list was written from volume × automatability intuition (password resets,
leave balance, payslips), while the ROI scorer also weighs handling minutes
and risk -- so long-handling workflows (VPN help, onboarding equipment,
contract clause lookup) outrank quick lookups. On real data this is exactly
the disagreement a human reviewer should adjudicate; the trace shows both
sides' numbers.

Classifier accuracy of 1.0 reflects clean synthetic tickets with distinctive
vocabulary; it would not hold on messy real tickets, which is why confidence
scores and low-confidence human routing are built in.

## Guardrails

- **Keep-human block:** risk ≥ 0.85 or judgment ≥ 0.85 (e.g. NDA review) is
  blocked from autonomous handling; an agent may summarize/draft only.
- **Human approval required:** sensitive/personal data, write actions,
  risk ≥ 0.60, or low classifier confidence each force a named approver,
  identity verification, least-privilege access, audit logging, and a
  rollback path before go-live.
- **Approved pilot:** only read-only, low-risk, confidently classified
  workflows (e.g. invoice status lookup) pass without approval.
- The gate can only restrict the architect's recommendation, never loosen it,
  and blocked workflows rank last regardless of ROI.

## Design decisions

- **Deterministic agents first.** Rule-based stand-ins make the demo runnable
  anywhere and every decision reproducible; each agent's interface
  (input → decision + confidence + evidence/trace) mirrors what an LLM agent
  would return.
- **Assumptions as data.** Workflow profiles are explicit scores in one file,
  not constants buried in logic, so reviewers can challenge an assumption
  and re-run.
- **Risk-adjusted ROI.** Raw hours-saved rewards automating long, dangerous
  work; discounting by risk and confidence, plus the hard guardrail block,
  keeps the ranking honest.
- **Eval from day one.** Golden labels ship with the data; accuracy, purity,
  and ranking precision are reported even when unflattering (precision@5).

## Limitations

- Synthetic tickets (65, one 30-day period, 11 workflows); no real ticket
  noise, duplicates, or multi-intent requests.
- Keyword classifier, not semantic; paraphrases outside its vocabulary land
  in `unknown` and route to humans.
- ROI uses handling time only -- no build/run cost, error cost, or employee
  experience value; monthly volume assumes the mock period is representative.
- Workflow profile scores are stated assumptions, not measured values.

## Future work

- Swap the classifier and architect for LLM agents (structured outputs,
  tool calling) behind the same interfaces; keep the deterministic gate.
- Real connectors: ServiceNow / Workday / Jira ticket ingestion; identity
  and approval integrations for write actions.
- Embedding-based clustering to discover workflows not in the known catalog.
- Error-cost modelling on top of the build/run payback model (cost of a wrong automated answer, by workflow).
- Feedback loop: pilot outcomes (deflection rate, escalation rate, CSAT)
  fed back into profile scores and the evaluator.

## Project structure

```
agentic-automation-opportunity-miner/
├── data/
│   ├── tickets.json          # 65 synthetic tickets, 30-day period
│   └── golden_labels.json    # hand-labelled workflows + expected top-5
├── opportunity_miner/
│   ├── intake.py             # Agent 1: intake + classifier
│   ├── pattern_miner.py      # Agent 2: clustering
│   ├── roi.py                # Agent 3: ROI scorer
│   ├── architect.py          # Agent 4: Copilot vs custom vs RPA vs human
│   ├── guardrails.py         # Agent 5: approval gate
│   ├── evaluator.py          # Agent 6: golden-label evaluation
│   ├── profiles.py           # explicit workflow assumptions
│   ├── pipeline.py           # orchestrator + trace
│   ├── cli.py                # command-line report
│   ├── report.py             # Markdown/CSV backlog export
│   ├── cost_model.py         # build/run cost + payback estimate
│   └── web.py                # stdlib web dashboard
├── eval/run_eval.py
└── tests/test_miner.py       # 37 unit tests
```

## Author

Chandini Saisri Uppuganti. MIT License -- see `LICENSE`.
