"""
Corridor-graph construction for each floor of the Hammerfest case instance.

The case floors reuse the bow-tie corridor topology from the thesis's
Figure 7.1 base case. Edge weights (3, 4, 5, 6, 7) are read directly from
that figure. Floors 3, 4, 5 drop wings to reflect the outdoor areas in
Figure 8.1.
"""
from __future__ import annotations
import networkx as nx

# Wing slot sequence when a full wing is present (L1..L24 of floor 1 follow this order)
SLOTS_FULL = [
    ("NW", "TOP"), ("NW", "FAR"), ("NW", "MID"),
    ("NW", "UP-OUT"), ("NW", "INNER"), ("NW", "UP-IN"),
    ("NE", "TOP"), ("NE", "FAR"), ("NE", "MID"),
    ("NE", "UP-OUT"), ("NE", "INNER"), ("NE", "UP-IN"),
    ("SW", "BOT"), ("SW", "FAR"), ("SW", "MID"),
    ("SW", "LO-OUT"), ("SW", "INNER"), ("SW", "LO-IN"),
    ("SE", "BOT"), ("SE", "FAR"), ("SE", "MID"),
    ("SE", "LO-OUT"), ("SE", "INNER"), ("SE", "LO-IN"),
]

FLOOR1 = {i + 1: SLOTS_FULL[i] for i in range(24)}
FLOOR1[25] = ("EXT", "NE")            # rooftop parking for Ambulance-1
FLOOR1[26] = ("CENTER", "ATRIUM")     # main atrium

FLOOR2 = {27 + i: SLOTS_FULL[i] for i in range(24)}
FLOOR2[51] = ("EXT", "NE")            # rooftop parking for Ambulance-2

# Floor 3: NE wing replaced by outdoor area, single L58 remnant at NE-MID
FLOOR3 = {
    52: ("NW", "TOP"),    53: ("NW", "FAR"),    54: ("NW", "MID"),
    55: ("NW", "UP-OUT"), 56: ("NW", "INNER"),  57: ("NW", "UP-IN"),
    58: ("NE", "MID"),
    59: ("SW", "BOT"),    60: ("SW", "FAR"),    61: ("SW", "MID"),
    62: ("SW", "LO-OUT"), 63: ("SW", "INNER"),  64: ("SW", "LO-IN"),
    65: ("SE", "BOT"),    66: ("SE", "FAR"),    67: ("SE", "MID"),
    68: ("SE", "LO-OUT"), 69: ("SE", "INNER"),  70: ("SE", "LO-IN"),
}

# Floor 4: Upper wings mostly gone, only L71/L72 at MID-positions remain
FLOOR4 = {
    71: ("NW", "MID"), 72: ("NE", "MID"),
    73: ("SW", "BOT"),    74: ("SW", "FAR"),    75: ("SW", "MID"),
    76: ("SW", "LO-OUT"), 77: ("SW", "INNER"),  78: ("SW", "LO-IN"),
    79: ("SE", "BOT"),    80: ("SE", "FAR"),    81: ("SE", "MID"),
    82: ("SE", "LO-OUT"), 83: ("SE", "INNER"),  84: ("SE", "LO-IN"),
}

# Floor 5: 4 locations each next to one elevator
FLOOR5 = {
    85: ("ELEV", "E1"), 86: ("ELEV", "E3"),
    87: ("ELEV", "E2"), 88: ("ELEV", "E4"),
}

FLOORS = {1: FLOOR1, 2: FLOOR2, 3: FLOOR3, 4: FLOOR4, 5: FLOOR5}
LOC_TO_FLOOR = {loc: f for f, d in FLOORS.items() for loc in d}


def _add_wing(G, fp, wing, hub_node, tip_node, loc_at_slot):
    """Add a 6-location wing to the floor graph (weights from Fig 7.1)."""
    n_top, n_midT, n_midB, n_far = (
        f"{fp}_{wing}_top_c", f"{fp}_{wing}_midT_c",
        f"{fp}_{wing}_midB_c", f"{fp}_{wing}_far_c",
    )
    G.add_edge(n_top,   tip_node, weight=3)
    G.add_edge(tip_node, n_far,   weight=5)
    G.add_edge(n_top,   n_midT,   weight=3)
    G.add_edge(n_midT,  n_midB,   weight=4)
    G.add_edge(n_midB,  hub_node, weight=4)
    G.add_edge(n_far,   n_midT,   weight=4)
    G.add_edge(n_far,   hub_node, weight=7)
    G.add_edge(tip_node, hub_node, weight=7)

    slot_map = dict(loc_at_slot)

    def slot(s):
        return slot_map.get(s)

    if slot("TOP") is not None:    G.add_edge(f"L{slot('TOP')}",    n_top,  weight=1)
    if slot("BOT") is not None:    G.add_edge(f"L{slot('BOT')}",    n_top,  weight=1)
    if slot("FAR") is not None:    G.add_edge(f"L{slot('FAR')}",    n_far,  weight=1)
    if slot("MID") is not None:    G.add_edge(f"L{slot('MID')}",    n_midB, weight=1)
    if slot("UP-OUT") is not None: G.add_edge(f"L{slot('UP-OUT')}", n_midT, weight=1)
    if slot("LO-OUT") is not None: G.add_edge(f"L{slot('LO-OUT')}", n_midT, weight=1)
    if slot("UP-IN") is not None:  G.add_edge(f"L{slot('UP-IN')}",  n_midT, weight=1)
    if slot("LO-IN") is not None:  G.add_edge(f"L{slot('LO-IN')}",  n_midT, weight=1)
    if slot("INNER") is not None:  G.add_edge(f"L{slot('INNER')}",  hub_node, weight=1)


def _build_full_floor(floor_id, loc_map, has_atrium=False, ext_loc=None):
    fp = f"f{floor_id}"
    G = nx.Graph()
    e1, e2, e3, e4 = f"{fp}_E1", f"{fp}_E2", f"{fp}_E3", f"{fp}_E4"
    hubL, hubR = f"{fp}_hubL", f"{fp}_hubR"
    G.add_edge(e1, e2, weight=3)
    G.add_edge(e3, e4, weight=3)
    G.add_edge(e1, hubL, weight=1); G.add_edge(e2, hubL, weight=1)
    G.add_edge(e3, hubR, weight=1); G.add_edge(e4, hubR, weight=1)
    G.add_edge(hubL, hubR, weight=6)
    cen = f"{fp}_cen"
    G.add_edge(hubL, cen, weight=3)
    G.add_edge(hubR, cen, weight=3)
    if has_atrium:
        G.add_edge("L26", cen, weight=1)
    topL, topR = f"{fp}_topL", f"{fp}_topR"
    botL, botR = f"{fp}_botL", f"{fp}_botR"
    G.add_edge(topL, topR, weight=12)
    G.add_edge(botL, botR, weight=12)
    G.add_edge(topL, botL, weight=10)
    G.add_edge(topR, botR, weight=10)

    wings = {"NW": {}, "NE": {}, "SW": {}, "SE": {}}
    for loc, (wing, slot) in loc_map.items():
        if wing in wings:
            wings[wing][slot] = loc

    if wings["NW"]: _add_wing(G, fp, "NW", hubL, topL, wings["NW"])
    if wings["NE"]: _add_wing(G, fp, "NE", hubR, topR, wings["NE"])
    if wings["SW"]: _add_wing(G, fp, "SW", hubL, botL, wings["SW"])
    if wings["SE"]: _add_wing(G, fp, "SE", hubR, botR, wings["SE"])

    if ext_loc is not None:
        G.add_edge(f"L{ext_loc}", topR, weight=7)
    return G, (e1, e2, e3, e4)


def _build_floor5():
    G = nx.Graph()
    e1, e2, e3, e4 = "f5_E1", "f5_E2", "f5_E3", "f5_E4"
    G.add_edge(e1, e2, weight=3); G.add_edge(e3, e4, weight=3)
    hubL, hubR = "f5_hubL", "f5_hubR"
    G.add_edge(e1, hubL, weight=1); G.add_edge(e2, hubL, weight=1)
    G.add_edge(e3, hubR, weight=1); G.add_edge(e4, hubR, weight=1)
    G.add_edge(hubL, hubR, weight=6)
    G.add_edge("L85", e1, weight=1); G.add_edge("L86", e3, weight=1)
    G.add_edge("L87", e2, weight=1); G.add_edge("L88", e4, weight=1)
    return G, (e1, e2, e3, e4)


def build_building_graph():
    """Return a unified 88-location building graph (nodes = L1..L88 + corridor/elevator)."""
    G = nx.Graph()
    G1, el1 = _build_full_floor(1, FLOOR1, has_atrium=True,  ext_loc=25)
    G2, el2 = _build_full_floor(2, FLOOR2, has_atrium=False, ext_loc=51)
    G3, el3 = _build_full_floor(3, FLOOR3, has_atrium=False, ext_loc=None)
    G4, el4 = _build_full_floor(4, FLOOR4, has_atrium=False, ext_loc=None)
    G5, el5 = _build_floor5()
    elevs = {1: el1, 2: el2, 3: el3, 4: el4, 5: el5}
    for Gf in (G1, G2, G3, G4, G5):
        G.add_edges_from(Gf.edges(data=True))
    # Elevator cross-floor edges: wait once (+2) + |df| per floor (thesis 8.2)
    for k in range(4):  # E1..E4
        for fa in range(1, 6):
            for fb in range(fa + 1, 6):
                G.add_edge(elevs[fa][k], elevs[fb][k], weight=2 + (fb - fa))
    return G
