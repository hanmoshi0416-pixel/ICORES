# E03 - Area-relaxation feasibility sweep



| | |

|---|---|

| **Paper element** | Appendix Table A.4 (tab:app-feas); Section 4.4 (sec:feas) |

| **Engine** | `scripts/area_sensitivity.py (reproducible batch) and completion_suite/protocol.json job group E07 (cluster batch)` |

| **Runs** | 42 = 7 relaxations x 2 centre settings (frozen / released) x 3 repeats (seeds 301-303) |

| **Outputs** | tables/area_fixed_centers.csv, results/area/*.json, hpc_batch/spatial_experiment_redesign_20260929/all_supplementary_experiments/ |



## Reproduce



```bash

python experiments/E03_area_relaxation_feasibility/run.py

```



`--python /path/to/python3.12` selects a specific interpreter; the default is

the interpreter that launched the script.



## What this experiment does



Holds the floor assignment fixed and asks, for each capacity relaxation

level, whether a spatially feasible allocation exists at all - with the

historical centres frozen, and with the centres released to any of their

allowed positions.  This is a pure feasibility solve, not a distance

minimisation.



Appendix Table A.4 reports, for 0 / 4 / 6 / 7 / 8 / 10 / 12 %, whether all

three repeats were feasible.  Frozen centres first become feasible at 8 %;

released centres already at 6 %.  The submission paper uses s = 0.08 for all

method comparisons so that every method sees the same feasible region.



## Reading the numbers



The archived 7-level x 2-setting x 3-repeat sweep was executed on the

cluster as completion-suite group E07 (`completion_suite/protocol.json`, 42

jobs, 600 s each).  `scripts/area_sensitivity.py` in the reproducible batch

re-runs the same feasibility check locally for the 0 / 4 / 8 / 12 % subset with

a 20 s allocation polish; its output is `tables/area_fixed_centers.csv`.  The

feasibility objective is not comparable across relaxation levels - the paper

never compares "best objective" between columns of A.4.

