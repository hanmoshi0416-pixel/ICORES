# E06 - Layout x routing-rule factorial experiment F01

| | |
|---|---|
| **Paper element** | Table 3 (tab:rules); Section 6.3; Appendix Table A.2 (tab:app-control); Section 6.4 (task-level split) |
| **Engine** | `scripts/research.py simulate then scripts/analyze.py` |
| **Runs** | F01: 1800 = 3 layouts x 6 rules x 5 scenarios x 20 seeds (74001-74020) |
| **Outputs** | tables/simulation_means.csv, tables/simulation_paired.csv, tables/F19_heatmap.csv, figures/F*.png|pdf |

## Reproduce

```bash
python experiments/E06_layout_rule_factorial/run.py
```

`--python /path/to/python3.12` selects a specific interpreter; the default is
the interpreter that launched the script.

## What this experiment does

Crosses three layouts (M0 as-built, L2 control, L* selected) with six
routing rules (R0 strategic distance, R1 transit time, R2 equal-cost
dispersion, R3 linear load, R4 inverse residual capacity, R5 convex load) over
five demand scenarios.

Table 3 of the submission paper defines the six rules by their per-edge cost.
Appendix Table A.2 is the scenario-level summary of the M0 -> L2 control
comparison taken from this factorial, and Section 6.4 breaks the same
comparison down by task type.  The interaction reported in Table 5 of the main paper comes from
the same records (see E08).

## Reading the numbers

R0 is not plain geometric shortest-path routing: it minimises the
product of edge length and the original program's strategic penalty (1.12 on
corridor edges for waste / restricted policies, 1.05 on elevator-hall edges for
clean / waste / restricted policies), while reported travel still accumulates
physical edge length.  R3, R4 and R5 share the same frozen training
utilisation and differ only in how the additional cost grows.  R5's convex penalty is
deliberately strong and makes waiting worse, so it is reported as a negative
result rather than a recommendation.

## Known discrepancy (updated 2026-12-17, third review)

The entry point above calls `scripts/research.py simulate`, whose configuration
still uses seeds 101-120 (see `configs` in that script). The paper's factorial
experiment (Table 6) uses seeds 74001-74020 and all six routing policies; its
per-run records are the ones indexed in `MAPPING.md`. A rerun package for these
1,800 runs is not yet part of this repository or of the Zenodo archive; until it
is added, this entry point does not regenerate Table 6.
