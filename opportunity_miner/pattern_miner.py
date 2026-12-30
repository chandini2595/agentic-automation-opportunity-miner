"""Agent 2 -- Pattern Miner.

Clusters classified tickets by workflow and summarizes each cluster:
volume, handling-time load, department/channel mix, and representative
examples. Repetition + load is the raw signal for automation value.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass

from .intake import ClassifiedTicket


@dataclass
class Cluster:
    workflow: str
    tickets: list[ClassifiedTicket]

    @property
    def volume(self) -> int:
        return len(self.tickets)

    @property
    def total_minutes(self) -> float:
        return sum(t.ticket["handling_minutes"] for t in self.tickets)

    @property
    def avg_minutes(self) -> float:
        return self.total_minutes / self.volume if self.volume else 0.0

    @property
    def avg_confidence(self) -> float:
        return sum(t.confidence for t in self.tickets) / self.volume if self.volume else 0.0

    @property
    def departments(self) -> dict[str, int]:
        return dict(Counter(t.ticket["department"] for t in self.tickets))

    @property
    def examples(self) -> list[str]:
        return [t.ticket["title"] for t in self.tickets[:3]]


def mine_patterns(classified: list[ClassifiedTicket]) -> tuple[list[Cluster], list[str]]:
    groups: dict[str, list[ClassifiedTicket]] = defaultdict(list)
    for item in classified:
        groups[item.workflow].append(item)
    clusters = [Cluster(wf, items) for wf, items in groups.items()]
    clusters.sort(key=lambda c: (-c.volume, c.workflow))
    trace = [
        f"[miner] {c.workflow}: {c.volume} tickets, {c.total_minutes:.0f} handling min, "
        f"avg {c.avg_minutes:.1f} min, depts {c.departments}"
        for c in clusters
    ]
    return clusters, trace
