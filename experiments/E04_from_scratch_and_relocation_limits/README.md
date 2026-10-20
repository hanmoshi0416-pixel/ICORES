# E04 - From-scratch floor assignment and relocation-count limits



| | |

|---|---|

| **Paper element** | Section 3.5; Section 7.2; Appendix Table A.1 (tab:app-coverage, rows 1 and 4) |

| **Engine** | `completion_suite/{prepare.py,run_job.py,analyze.py} with protocol.json groups E08 and E11` |

| **Runs** | E08: 3 method variants x 10 seeds = 30; E11: 6 centre-change limits x 3 seeds = 18 |

| **Outputs** | hpc_batch/spatial_experiment_redesign_20260929/all_supplementary_experiments/ |



## Reproduce



```bash

python experiments/E04_from_scratch_and_relocation_limits/run.py --help

```



`--python /path/to/python3.12` selects a specific interpreter; the default is

the interpreter that launched the script.



## What this experiment does



Two archived cluster groups.  E08 asks whether a full floor assignment

can be generated from scratch - without reading the historical floor

assignment - under a 600 s budget, using three upper-level variants

(single candidate, multi-candidate, diagnosis-feedback).  E11 constrains the

number of department centres that may move relative to the historical layout

(0 / 4 / 8 / 12 / 16 / unlimited) and records the objective reached under a

600 s budget.



Both groups bound what the paper claims: the submission paper never claims that

the reported layout is globally optimal, and Section 7.2 uses E11 to show that

the achievable improvement is not a monotone function of a simple

"how many departments moved" proxy.



## Reading the numbers



E08's upper level minimises weighted floor distance plus a small fixed

seed perturbation and never reads historical floors or centres; its feasibility

rate is a property of the search budget, not a proof that from-scratch

generation must succeed.  E11's centre-change count is a proxy for the scale of

a refit, not a construction area, investment or hospital-retrofit cost.

Both groups were executed on the cluster; this entry point re-runs the

analysis only.

