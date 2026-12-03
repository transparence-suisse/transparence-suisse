"""Graph-theoretic structure: centrality, clustering, communities.

Identifies the patterns the public asked about — *bridges* between politics and business
(betweenness), structurally *influential* actors (eigenvector), how *tightly knit* a neighbourhood
is (clustering coefficient), and recurring *clusters* across politics/business (communities).

Pure-Python reference implementations (Brandes, power iteration, label propagation) so they run
without a database. At scale these are computed server-side with Neo4j GDS over the same canonical
graph; results are equivalent. All DERIVED + descriptive — high centrality means structurally
central, nothing more.
"""

from __future__ import annotations

import random
from collections import defaultdict, deque
from uuid import UUID

from sl_analytics.metrics import ReadableGraph


def _adjacency(graph: ReadableGraph) -> dict[UUID, set[UUID]]:
    """Undirected projection of the canonical graph (self-loops dropped)."""
    adj: dict[UUID, set[UUID]] = {nid: set() for nid in graph.nodes}
    for e in graph.edges.values():
        if e.subject_id == e.object_id:
            continue
        if e.subject_id in adj and e.object_id in adj:
            adj[e.subject_id].add(e.object_id)
            adj[e.object_id].add(e.subject_id)
    return adj


def betweenness_centrality(graph: ReadableGraph, *, normalized: bool = True) -> dict[UUID, float]:
    """Brandes' algorithm (unweighted, undirected). High = lies on many shortest paths = bridge."""
    adj = _adjacency(graph)
    nodes = list(adj)
    cb: dict[UUID, float] = dict.fromkeys(nodes, 0.0)
    for s in nodes:
        # Phase 1 — BFS from source s. sigma[w] = number of shortest paths s→w; pred[w] = the
        # predecessors of w on those shortest paths; `stack` records visit order (farthest last).
        stack: list[UUID] = []
        pred: dict[UUID, list[UUID]] = {w: [] for w in nodes}
        sigma: dict[UUID, float] = dict.fromkeys(nodes, 0.0)
        sigma[s] = 1.0
        dist: dict[UUID, int] = dict.fromkeys(nodes, -1)
        dist[s] = 0
        queue: deque[UUID] = deque([s])
        while queue:
            v = queue.popleft()
            stack.append(v)
            for w in adj[v]:
                if dist[w] < 0:  # first time we reach w → one layer deeper
                    dist[w] = dist[v] + 1
                    queue.append(w)
                if dist[w] == dist[v] + 1:  # v is on a shortest path to w
                    sigma[w] += sigma[v]
                    pred[w].append(v)
        # Phase 2 — accumulate dependencies back-to-front (Brandes). Processing `stack` in reverse
        # BFS order guarantees a node's dependency is final before its predecessors use it.
        delta: dict[UUID, float] = dict.fromkeys(nodes, 0.0)
        while stack:
            w = stack.pop()
            for v in pred[w]:
                delta[v] += (sigma[v] / sigma[w]) * (1.0 + delta[w])
            if w != s:
                cb[w] += delta[w]
    for v in cb:  # undirected: each path counted twice
        cb[v] /= 2.0
    n = len(nodes)
    if normalized and n > 2:
        scale = 2.0 / ((n - 1) * (n - 2))
        for v in cb:
            cb[v] *= scale
    return cb


def eigenvector_centrality(
    graph: ReadableGraph, *, iterations: int = 200, tol: float = 1e-6
) -> dict[UUID, float]:
    """Power iteration. High = connected to other well-connected nodes (structural influence)."""
    adj = _adjacency(graph)
    nodes = list(adj)
    if not nodes:
        return {}
    x: dict[UUID, float] = dict.fromkeys(nodes, 1.0 / len(nodes))
    for _ in range(iterations):
        # x' = A·x : each node's new score is the sum of its neighbours' current scores.
        nxt: dict[UUID, float] = dict.fromkeys(nodes, 0.0)
        for v in nodes:
            for w in adj[v]:
                nxt[w] += x[v]
        # Normalise to unit length so the vector converges to the dominant eigenvector.
        norm = sum(val * val for val in nxt.values()) ** 0.5 or 1.0
        nxt = {v: val / norm for v, val in nxt.items()}
        if sum(abs(nxt[v] - x[v]) for v in nodes) < tol:  # converged
            x = nxt
            break
        x = nxt
    return x


def clustering_coefficient(graph: ReadableGraph) -> tuple[dict[UUID, float], float]:
    """Local clustering per node + the network average (over nodes with degree ≥ 2)."""
    adj = _adjacency(graph)
    local: dict[UUID, float] = {}
    for v, nbrs in adj.items():
        k = len(nbrs)
        if k < 2:
            local[v] = 0.0
            continue
        links = sum(1 for a in nbrs for b in nbrs if a < b and b in adj[a])
        local[v] = links / (k * (k - 1) / 2)
    eligible = [c for v, c in local.items() if len(adj[v]) >= 2]
    avg = sum(eligible) / len(eligible) if eligible else 0.0
    return local, avg


def communities(graph: ReadableGraph, *, iterations: int = 50, seed: int = 0) -> dict[UUID, int]:
    """Asynchronous label propagation (Raghavan et al.) → community id per node.

    Seeded so it is reproducible. On ties a node keeps its own label if that label is among the
    most-frequent neighbour labels, otherwise picks randomly among the leaders — this avoids the
    classic degeneracy where a naive smallest-label rule collapses connected cliques into one
    community.
    """
    adj = _adjacency(graph)
    nodes = sorted(adj, key=str)
    rng = random.Random(seed)  # noqa: S311 — symmetry-breaking, not cryptographic
    label: dict[UUID, int] = {v: i for i, v in enumerate(nodes)}
    order = list(nodes)
    for _ in range(iterations):
        rng.shuffle(order)
        changed = False
        for v in order:  # asynchronous: uses labels updated earlier this pass
            if not adj[v]:
                continue
            counts: dict[int, int] = defaultdict(int)
            for w in adj[v]:
                counts[label[w]] += 1
            top = max(counts.values())
            leaders = sorted(lab for lab, c in counts.items() if c == top)
            choice = label[v] if label[v] in leaders else rng.choice(leaders)
            if choice != label[v]:
                label[v] = choice
                changed = True
        if not changed:
            break
    remap: dict[int, int] = {}
    for v in nodes:
        remap.setdefault(label[v], len(remap))
    return {v: remap[label[v]] for v in nodes}


def modularity(graph: ReadableGraph, labels: dict[UUID, int]) -> float:
    """Newman modularity Q of a partition (undirected). Higher = stronger community structure.

    Computed in O(V + E) using the well-known reformulation: for every community c with internal
    edge mass ``L_c`` and degree sum ``D_c``, ``Q = Σ_c (L_c/m − (D_c/2m)²)`` where ``m`` is the
    total edge count. The naive O(V²) double-loop over all node pairs gives the same answer but
    runs ~1000× slower on a few-thousand-node graph.
    """
    adj = _adjacency(graph)
    deg = {v: len(n) for v, n in adj.items()}
    m = sum(deg.values()) / 2.0
    if m == 0:
        return 0.0
    internal: dict[int, float] = {}
    degree_sum: dict[int, float] = {}
    for v, lab in labels.items():
        degree_sum[lab] = degree_sum.get(lab, 0.0) + deg.get(v, 0)
    seen: set[tuple[UUID, UUID]] = set()
    for v, nbrs in adj.items():
        lv = labels.get(v)
        for w in nbrs:
            if labels.get(w) != lv:
                continue
            key = (v, w) if str(v) < str(w) else (w, v)
            if key in seen:
                continue
            seen.add(key)
            internal[lv] = internal.get(lv, 0.0) + 1.0  # one undirected edge inside community
    q = 0.0
    for lab, lc in internal.items():
        dc = degree_sum.get(lab, 0.0)
        q += lc / m - (dc / (2.0 * m)) ** 2
    # Communities without internal edges still contribute the −(D_c/2m)² shrinkage term.
    for lab, dc in degree_sum.items():
        if lab not in internal:
            q -= (dc / (2.0 * m)) ** 2
    return q
