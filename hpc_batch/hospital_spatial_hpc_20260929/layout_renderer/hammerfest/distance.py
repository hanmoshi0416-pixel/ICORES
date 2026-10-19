"""
Distance matrix via all-pairs Dijkstra on the corridor graph.
Caches result to disk for quick reuse.
"""
from __future__ import annotations
import os, numpy as np, networkx as nx
from .graph import build_building_graph


def compute_distance_matrix(cache_path: str | None = None) -> np.ndarray:
    """
    Return the 88x88 integer distance matrix D where
      D[i-1, j-1] = shortest-path length between L_i and L_j (1-indexed IDs).

    Cross-floor paths use the thesis rule: wait=2 + |Δfloor| per elevator trip.
    """
    if cache_path and os.path.exists(cache_path):
        return np.loadtxt(cache_path, delimiter=",", skiprows=1, dtype=int)

    G = build_building_graph()
    locs = [f"L{i}" for i in range(1, 89)]
    D = np.full((88, 88), np.inf)
    for i, src in enumerate(locs):
        lengths = nx.single_source_dijkstra_path_length(G, src, weight="weight")
        for j, tgt in enumerate(locs):
            D[i, j] = lengths[tgt]
    D = D.astype(int)
    assert (D == D.T).all() and (np.diag(D) == 0).all()

    if cache_path:
        header = ",".join(locs)
        np.savetxt(cache_path, D, fmt="%d", delimiter=",", header=header, comments="")
    return D


def floor_distance_matrix(D: np.ndarray, loc_to_floor: dict) -> np.ndarray:
    """
    Stage-1 uses a 5x5 floor-to-floor distance matrix D^E.
    We take D^E[e,d] = |e-d| * 1 + (2 if e!=d else 0)     — thesis Sec 8.2
    """
    nF = 5
    DE = np.zeros((nF, nF), int)
    for e in range(nF):
        for d in range(nF):
            if e != d:
                DE[e, d] = 2 + abs(e - d)
    return DE
