# E10 - Department-pair decomposition of the objective





| | |


|---|---|


| **Paper element** | Appendix Table A.3 (tab:app-pairs); Section 4.3 (net-effect reading) |


| **Engine** | `scripts/analyze.py (reproducible batch) over the archived solutions` |


| **Runs** | 1 (deterministic recomputation over 1596 department pairs) |


| **Outputs** | existing_objective_decomposition.csv, formal_experiments/best_observed_all_department_pairs.csv |





## Reproduce





```bash


python experiments/E10_objective_decomposition/run.py


```





`--python /path/to/python3.12` selects a specific interpreter; the default is


the interpreter that launched the script.





## What this experiment does





Recomputes the full origin-destination objective pair by pair and splits


the 1596 department pairs of the control comparison L2 into improved, worsened


and unchanged groups: 28 pairs improve and contribute -1139, 19 pairs worsen


and contribute +576, 1549 pairs are unchanged, net -563, taking the objective


from 13670 to 13107.





Appendix Table A.3 is this decomposition.  It shows that the gain is a


weighted net change - some high-weight links are shortened while others are


lengthened - rather than a uniform improvement.





## Reading the numbers





The same decomposition for the *selected* layout L* (35 moved centres) is


72 pairs improved (-2972), 42 pairs worsened (+1645),


1482 unchanged, net -1327, i.e. 9.707 % of improvement.  Neither decomposition


accounts for relocation cost, equipment re-installation or lost clinic


sessions, so the net figure is a spatial objective change and not a


cost-benefit result.


