"""
Post-solution analysis routines — computes metrics used in Tables 8.7-8.9
and Figures 8.2, 8.3.
"""
from __future__ import annotations
from collections import defaultdict
import numpy as np
from .data import Instance


def evaluate_objective(inst: Instance, centers: dict[int, int]) -> float:
    """
    Compute the Stage 2 objective value for given center placements:
       z = sum_{f<g}  P_{fg} * D_{c(f), c(g)}
    (Aggregated B-terms are zero once every function is placed.)
    """
    total = 0.0
    funs = list(centers.keys())
    for i, f in enumerate(funs):
        cf = centers[f]
        for g in funs[i + 1:]:
            p = inst.prox(f, g)
            if p == 0:
                continue
            total += p * inst.dist(cf, centers[g])
    return total


def objective_with_alt_proximity(inst: Instance, centers: dict[int, int],
                                   P_alt: np.ndarray) -> float:
    """Re-evaluate objective using an alternative proximity matrix."""
    total = 0.0
    funs = list(centers.keys())
    for i, f in enumerate(funs):
        cf = centers[f]
        for g in funs[i + 1:]:
            p = float(P_alt[f - 1, g - 1])
            if p == 0:
                continue
            total += p * inst.dist(cf, centers[g])
    return total


def same_floor_share_by_prox(inst: Instance, assignment: dict[int, int]) -> dict[int, tuple[int, int]]:
    """
    Count for each nonzero proximity value: (# pairs on SAME floor, # pairs on DIFFERENT floor).
    Reproduces Figure 8.2 data.

    Parameters
    ----------
    assignment : dict fn -> floor   (Stage 1 output)

    Returns
    -------
    dict proximity_value -> (same, different)
    """
    out = defaultdict(lambda: [0, 0])
    F = inst.functions
    for i, f in enumerate(F):
        for g in F[i + 1:]:
            p = inst.prox(f, g)
            if p == 0:
                continue
            same = (assignment.get(f) == assignment.get(g))
            out[p][0 if same else 1] += 1
    return {p: tuple(v) for p, v in sorted(out.items())}


def avg_distance_by_prox(inst: Instance, centers: dict[int, int]) -> dict[int, tuple[float, int]]:
    """
    Average distance between pairs of functions of equal proximity value.
    Reproduces Table 8.9 / Figure 8.3 data.

    Returns
    -------
    dict proximity_value -> (mean distance, count of pairs)
    Includes proximity=0 as well.
    """
    buckets = defaultdict(list)
    F = list(centers.keys())
    for i, f in enumerate(F):
        cf = centers[f]
        for g in F[i + 1:]:
            p = inst.prox(f, g)
            buckets[p].append(inst.dist(cf, centers[g]))
    return {p: (float(np.mean(v)), len(v)) for p, v in sorted(buckets.items())}


def count_functions_per_floor(inst: Instance, assignment: dict[int, int]) -> dict[int, int]:
    counts = {e: 0 for e in inst.floors}
    for f, e in assignment.items():
        counts[e] += 1
    return counts
