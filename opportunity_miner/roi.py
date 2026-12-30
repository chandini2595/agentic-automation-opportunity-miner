"""Agent 3 -- ROI Scorer.

Scores each cluster by the handling time automation could remove,
adjusted for risk and classifier confidence:

    hours_saved_per_month = volume * avg_minutes/60 * automatability
    risk_adjusted_hours   = hours_saved * (1 - 0.5 * risk) * avg_confidence

The dataset covers a 30-day mock period, so cluster volume is treated as
monthly volume. Every input is shown in the trace -- no hidden weights.
"""

import math
from dataclasses import dataclass

from .pattern_miner import Cluster
from .profiles import PROFILES


@dataclass
class RoiScore:
    workflow: str
    hours_saved_per_month: float
    risk_adjusted_hours: float
    score: float  # 0..100, log-scaled so one huge cluster cannot dominate


def score_cluster(cluster: Cluster) -> RoiScore:
    profile = PROFILES[cluster.workflow]
    hours = cluster.volume * cluster.avg_minutes / 60.0 * profile.automatability
    adjusted = hours * (1.0 - 0.5 * profile.risk) * cluster.avg_confidence
    score = round(100.0 * (1.0 - math.exp(-adjusted / 2.0)), 1)
    return RoiScore(cluster.workflow, round(hours, 2), round(adjusted, 2), score)


def run_roi(clusters: list[Cluster]) -> tuple[dict[str, RoiScore], list[str]]:
    scores, trace = {}, []
    for cluster in clusters:
        roi = score_cluster(cluster)
        scores[cluster.workflow] = roi
        p = PROFILES[cluster.workflow]
        trace.append(
            f"[roi] {cluster.workflow}: {cluster.volume} tickets x {cluster.avg_minutes:.1f} min "
            f"x automatability {p.automatability:.2f} = {roi.hours_saved_per_month:.2f} h/mo saved; "
            f"risk {p.risk:.2f} -> risk-adjusted {roi.risk_adjusted_hours:.2f} h/mo, score {roi.score}"
        )
    return scores, trace
