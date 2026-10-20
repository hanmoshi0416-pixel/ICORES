# Spatial layout development pilot results

All 12/12 runs completed. Everything below is a local development trial and is not pooled with the formal cluster experiments.
Each run had a total budget of 180 s and 2 threads; two processes ran concurrently on the local machine. The initial solution had an objective of 13670.
The common model linearises the two-sided marginal balance; when compared against the older version, both the model implementation and the budget have changed, so a difference cannot be attributed to the algorithm alone.

|method|seed|final objective|improvement rate|actual s|changed centres|peak memory MB|complete audit|
|---|---:|---:|---:|---:|---:|---:|---|
|B1|101|12719|6.957%|146.16|39|1134.1|True|
|B1|102|12648|7.476%|151.22|36|954.9|True|
|B1|103|12859|5.933%|171.94|39|1036.9|True|
|B2|101|12841|6.064%|180.04|22|1020.2|True|
|B2|102|12947|5.289%|180.04|38|950.0|True|
|B2|103|12829|6.152%|180.04|39|997.5|True|
|B3|101|13138|3.892%|6.11|11|77.5|True|
|B3|102|13188|3.526%|6.09|10|74.5|True|
|B3|103|13316|2.590%|6.01|9|70.1|True|
|P1|101|13496|1.273%|26.13|3|245.9|True|
|P1|102|13496|1.273%|23.66|3|160.9|True|
|P1|103|13496|1.273%|21.29|3|203.8|True|

## Scope of the current interpretation

- B1 is a single pass over the floors, B2 a multi-pass over the floors, B3 joint adjustment over randomly drawn department groups, and P1 joint adjustment over the groups with the highest coupling cost.
- The methods share one constraint set and one solver interface; the optimal status or gap of a restricted subproblem does not represent a global optimum for the whole hospital.
- One building, one start point, 3 search seeds per method. This round checks the program, the search behaviour and the resource demand only; no generalisation or significance is claimed.
- Every run is kept, including the ones without improvement; P1 beating the baseline is not a precondition of the experiment.
- The iteration cap is 200, and reaching it stops the run early; the formal protocol has to state this stopping rule explicitly.
- This trial did not evaluate multi-stream operations, so a lower spatial objective does not say that delivery or emergency performance improves.
