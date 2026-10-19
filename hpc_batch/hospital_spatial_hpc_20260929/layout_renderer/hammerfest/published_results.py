"""
Published reference results transcribed from the thesis appendices.
"""
from __future__ import annotations


PUBLISHED_STAGE1_ASSIGNMENTS: dict[int, dict[int, list[int]]] = {
    1: {
        1: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13, 14, 15, 16, 31, 44, 45],
        2: [11, 17, 18, 24, 25, 28, 29, 30, 32, 33, 35, 36, 37, 38, 41, 43, 55],
        3: [23, 27, 34, 39, 40, 42, 46, 47, 51, 52, 53, 54, 56, 57],
        4: [19, 20, 21, 26, 48, 50],
        5: [22, 49],
    },
    2: {
        1: [1, 2, 4, 5, 6, 7, 9, 10, 16, 18, 24, 25, 27, 28, 29, 33, 44, 45],
        2: [3, 17, 23, 30, 31, 32, 35, 41, 42, 43, 48, 49, 55],
        3: [8, 11, 26, 34, 36, 37, 38, 39, 40, 50, 51, 52, 53],
        4: [12, 13, 14, 15, 20, 22, 46, 47, 54, 56, 57],
        5: [19, 21],
    },
    3: {
        1: [1, 2, 3, 4, 5, 6, 7, 9, 12, 13, 14, 15, 16, 26, 27, 41, 42, 55],
        2: [8, 10, 17, 18, 28, 29, 30, 31, 32, 33, 35, 36, 37, 38, 40, 44, 45, 54],
        3: [11, 23, 25, 34, 39, 43, 46, 47, 50, 51, 52, 53],
        4: [19, 20, 21, 22, 24, 49, 56, 57],
        5: [48],
    },
    4: {
        1: [1, 5, 6, 7, 9, 10, 16, 19, 36, 42, 47, 50, 51, 53, 54],
        2: [2, 17, 18, 21, 32, 35, 37, 38, 39, 40, 41, 45, 46, 49, 52, 55],
        3: [3, 11, 12, 14, 22, 24, 25, 31, 33, 34, 44, 48, 57],
        4: [4, 13, 20, 23, 28, 30, 43, 56],
        5: [8, 15, 26, 27, 29],
    },
    5: {
        1: [1, 2, 3, 6, 7, 8, 9, 12, 13, 14, 15, 16, 23, 26, 37, 41, 42, 43, 55],
        2: [4, 5, 11, 17, 18, 24, 27, 28, 29, 30, 31, 32, 33, 35, 39, 40],
        3: [10, 25, 34, 36, 38, 44, 45, 46, 47, 48, 51, 54],
        4: [19, 20, 21, 22, 50, 52, 53, 56, 57],
        5: [49],
    },
    6: {
        1: [1, 3, 6, 7, 8, 9, 11, 16, 20, 21, 22, 24, 26, 27, 28, 29, 34, 37, 38, 42],
        2: [4, 14, 15, 17, 18, 19, 25, 31, 32, 39, 40, 41, 44, 45, 46, 48],
        3: [2, 33, 35, 36, 47, 50, 51, 52, 53, 54, 55],
        4: [5, 10, 12, 23, 49, 57],
        5: [13, 30, 43, 56],
    },
}


PUBLISHED_TABLE_8_7: dict[int, tuple[int, int]] = {
    1: (1110, 13862),
    2: (1089, 14572),
    3: (1365, 16175),
    4: (1085, 15619),
    5: (490, 6508),
    6: (435, 5691),
}


BEST_KNOWN_CALIBRATIONS: dict[str, dict[str, object]] = {
    # Best numeric match found so far against Table 8.7 Case Instance 1
    # under the reconstructed data/model stack in this repository.
    "case1_objective_closest": {
        "case_instance": 1,
        "approach": 2,
        "stage1_source": "published",
        "neighbor_mode": "distance_threshold",
        "neighbor_distance_threshold": 14,
        "area_increase_pct": 7.0,
        "expected_stage2_objective": 13744.0,
    },
    "case1_approach3_closest": {
        # Legacy numeric calibration.  This deliberately uses two F1/F2 passes
        # and is not the paper-default Section 8.4 reproduction (which uses 1).
        "case_instance": 1,
        "approach": 3,
        "reruns": 2,
        "stage1_source": "published",
        "neighbor_mode": "distance_threshold",
        "neighbor_distance_threshold": 14,
        "area_increase_pct": 6.0,
        "expected_stage2_objective": 11725.0,
    },
}


def published_stage1_assignment(instance_id: int) -> dict[int, int]:
    """Return the published Stage 1 function-to-floor assignment."""
    if instance_id not in PUBLISHED_STAGE1_ASSIGNMENTS:
        raise KeyError(f"No published Stage 1 assignment for instance {instance_id}")
    assignment: dict[int, int] = {}
    for floor, functions in PUBLISHED_STAGE1_ASSIGNMENTS[instance_id].items():
        for function_id in functions:
            assignment[function_id] = floor
    return assignment
