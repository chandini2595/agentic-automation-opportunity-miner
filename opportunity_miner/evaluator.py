"""Agent 6 -- Evaluator.

Scores the pipeline against hand-labelled golden data:
- classifier accuracy (per ticket, plus per-workflow breakdown)
- cluster purity (share of each predicted cluster matching its majority
  golden workflow)
- precision@k of the ranked opportunity list vs expected top workflows
"""

import json
from collections import Counter, defaultdict
from pathlib import Path

from .pipeline import DATA_DIR, run_pipeline


def evaluate(golden_path: Path | None = None) -> dict:
    golden = json.loads((golden_path or DATA_DIR / "golden_labels.json").read_text())
    labels: dict[str, str] = golden["ticket_workflows"]
    expected_top: list[str] = golden["expected_top_workflows"]
    result = run_pipeline()

    correct = 0
    per_workflow_total: Counter = Counter()
    per_workflow_correct: Counter = Counter()
    errors = []
    cluster_members: dict[str, list[str]] = defaultdict(list)
    for item in result.classified:
        tid, predicted = item.ticket["id"], item.workflow
        expected = labels[tid]
        per_workflow_total[expected] += 1
        cluster_members[predicted].append(expected)
        if predicted == expected:
            correct += 1
            per_workflow_correct[expected] += 1
        else:
            errors.append({"ticket": tid, "expected": expected, "predicted": predicted})

    total = len(result.classified)
    purity = {
        wf: round(Counter(members).most_common(1)[0][1] / len(members), 3)
        for wf, members in sorted(cluster_members.items())
    }
    ranked = [o.workflow for o in result.opportunities]
    k = len(expected_top)
    precision_at_k = round(len(set(ranked[:k]) & set(expected_top)) / k, 3) if k else 0.0

    return {
        "tickets": total,
        "classifier_accuracy": round(correct / total, 3) if total else 0.0,
        "per_workflow_accuracy": {
            wf: round(per_workflow_correct[wf] / per_workflow_total[wf], 3)
            for wf in sorted(per_workflow_total)
        },
        "cluster_purity": purity,
        "mean_cluster_purity": round(sum(purity.values()) / len(purity), 3) if purity else 0.0,
        f"precision_at_{k}": precision_at_k,
        "ranked_workflows": ranked,
        "expected_top_workflows": expected_top,
        "errors": errors,
    }
