#!/usr/bin/env python3
"""E01 - Frozen inputs, transport network and flow classes

Paper:  Table 1 (tab:case); Suppl. Table A.7 (tab:app-network), A.8 (tab:app-flows), A.9 (tab:app-scen)
Evidence: data/base/ (frozen case), data/imported/ (archived inputs), tables/network_edges.csv, manifests/frozen_inputs_and_code.json
Engine: scripts/research.py prepare
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _common as C

def main():
    return C.batch("research.py", "prepare")

if __name__ == "__main__":
    raise SystemExit(main())
