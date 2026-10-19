"""Hammerfest Hospital facility-layout reproduction of Kvillum & Vigerust (2018)."""

from .data import Instance, load_instance

__all__ = ["Instance", "load_instance", "build_building_graph", "compute_distance_matrix"]
__version__ = "1.0.0"


def build_building_graph(*args, **kwargs):
    from .graph import build_building_graph as _build_building_graph

    return _build_building_graph(*args, **kwargs)


def compute_distance_matrix(*args, **kwargs):
    from .distance import compute_distance_matrix as _compute_distance_matrix

    return _compute_distance_matrix(*args, **kwargs)
