# E01 - Frozen inputs, transport network and flow classes

| | |
|---|---|
| **Paper element** | Table 1 (tab:case); Section 5.1 (network composition and edge capacities); Section 5.2 (task classes, scenario multipliers) |
| **Engine** | `scripts/research.py prepare` |
| **Runs** | 1 (deterministic freeze; no seeds) |
| **Outputs** | results/frozen/{network,flows.npz,config.json}, tables/od_coverage.csv, manifests/environment.json, tables/network_edges.csv |

## Reproduce

```bash
python experiments/E01_frozen_inputs_and_network/run.py
```

`--python /path/to/python3.12` selects a specific interpreter; the default is
the interpreter that launched the script.

## What this experiment does

Builds the 88-position / 57-function Hammerfest instance from
`data/base/`, builds the four-class transport network, freezes the internal
origin-destination load matrices over training seeds 1-10, and writes a SHA-256
manifest of every source file under `src/`, `data/`, `config/` and `scripts/`.

This is the single entry point that defines what "the case" is, so every later
experiment reads the same frozen artefacts.  Table 1 of the submission paper
(5 floors / 88 positions / 57 departments, 16279 vs. 16280 m2 of demand and
capacity, relaxation s = 0.08, floor areas 4820 / 4370 / 3370 / 2720 / 1000 m2)
is produced from `data/base/hammerfest_case_bundle.json` and
`results/frozen/config.json`.  The network composition and edge capacities
quoted in Section 5.1 come from `results/frozen/network`; the task classes
of Section 5.2 come from `src/mf_hflp/constants.py` together with
`src/mf_hflp/sim/scenarios.py`, and the scenario multipliers from
`data/simulation/scenarios.json`.

## Reading the numbers

`results/frozen/config.json` records q = 10, rho = 10, beta = 0,
window = 1440 min, threads = 2, MIP gap = 0.01 and the train/test seed split
(1-10 versus 101-120).  Re-running this step overwrites the frozen inputs; the
hash manifest lets a reviewer verify that the frozen inputs still match the
code that consumes them.
