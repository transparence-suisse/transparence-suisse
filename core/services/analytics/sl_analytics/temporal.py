"""Temporal network evolution — how the structure changes over time.

Using the bitemporal validity on every edge, reconstruct the graph as-of a series of dates and
report size + density per period. Density is normalised for graph size, so growth in the number of
ties isn't mistaken for tightening structure.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sl_analytics.metrics import ReadableGraph


@dataclass(frozen=True)
class Trajectory:
    as_of: str
    nodes: int
    edges: int
    density: float

    def as_dict(self) -> dict[str, float | int | str]:
        return {
            "as_of": self.as_of,
            "nodes": self.nodes,
            "edges": self.edges,
            "density": self.density,
        }


def network_trajectory(graph: ReadableGraph, dates: list[date]) -> list[Trajectory]:
    """Graph size + density at each date (real-world validity), earliest first."""
    out: list[Trajectory] = []
    for d in sorted(dates):
        active = [e for e in graph.edges.values() if e.temporal.validity.is_current(on=d)]
        nodes: set = set()
        for e in active:
            nodes.add(e.subject_id)
            nodes.add(e.object_id)
        v = len(nodes)
        m = len(active)
        density = (2 * m) / (v * (v - 1)) if v > 1 else 0.0
        out.append(Trajectory(as_of=d.isoformat(), nodes=v, edges=m, density=round(density, 6)))
    return out
