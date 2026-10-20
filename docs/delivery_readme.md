# Hospital multi-flow layout: reproducible experiment delivery

Recommended reading order:

1. [Operation guide](docs/operation_guide.md): environment, run commands, products, checkpoint reuse, changing parameters and re-running acceptance.
2. [Experiment results report](docs/results_report.md): real results, method increment, negative results and the boundary of what the paper may claim.
3. [Code changes and paper-synchronisation notes](docs/code_changes_and_paper_sync.md): which items are fixes, which are the method added in this batch, and where the paper has to be changed.
4. [Latest status of the paper's outstanding items](tables/paper_pending_items_status.csv): completed, partially completed and requiring external material, listed item by item.
5. [Figure index](tables/figure_index.csv), [paper table index](tables/paper_table_index.csv), [independent verification results](results/verification.json).

Python, the Gurobi software and HiGHS have been configured, the key computational definitions have been corrected, and the first round of reproducible experiments has been completed. The user-supplied Gurobi licence activation was rejected by the official server with ERROR 203, so **no unrestricted licence was obtained**; small instances use the validated restricted Gurobi build and the complete model uses HiGHS.

The results contain 22 main figures (PNG + vector PDF), 20 enlarged floor-by-floor centre layouts, 23 numbered paper-table CSVs, plus the raw solve / run JSON, logs, input hashes and delivery hashes. The one-command entry point is `bash run.command`; a full recomputation takes time, and results that already match a configuration are reused by default.

This batch has 1760 logical simulation configuration records, of which 800 were really executed and 960 are same-state reuses; there are also 20 acceptance simulations before and after fixed-centre polishing. Reused records do not count as new independent samples. 35 core tests and 14 independent verification groups passed; the concrete evidence is in the logs and the verification file.

This batch must not be read as "all paper innovations have been proved": within 120 s the complete MILP did not improve on the common initial solution and the gap is large; the ordinary day load penalty provided no incremental contribution; the added local method improves the static indicators, but some operational indicators get worse. Real hospital calibration, cross-hospital validation and a novelty check of the added method are still outstanding.

`paper_material/` provides the tables, the experiment text and the LaTeX figure-collection source. It is not an official Shanghai Jiao Tong University template, and it is not a finalised master's thesis. The earlier complete paper draft is kept unchanged and has to be revised according to the synchronisation notes before the new figures and tables can be used.

`.private/` holds the private licence records, `.venv/` the local environment and `vendor/` the local tools; these directories do not enter the shareable package. The original attachment directory was not modified.
