# Reporting conventions and rerun differences (supplement to the paper)

## 1. Scenario weighting
Main indicators (Tables 5, 6, 9; abstract) average the five scenarios with equal
weights. Task-type descriptions in Section 6.4 pool all tasks of a type across
scenarios and seeds. The two conventions differ when scenarios contain different
numbers of tasks of a type (the outpatient peak has more visitors).

| Visitor total duration, R3, L* minus M0 (min) | scenario-equal | task-pooled |
|---|---|---|
| Independent test (72001-72020) | +0.260 | +0.238 |
| Factorial experiment (74001-74020) | +0.274 | +0.257 (reported) |

Co-occupancy (edge-minutes per run):

| Indicator | Independent test | Factorial (reported) |
|---|---|---|
| R0 public-waste, L* minus M0 | +94.3 | +88.9 |
| L* public-waste, R0 -> R3 | 274.9 -> 79.3 | 264.8 -> 73.9 |
| L* clean-waste, R0 -> R3 | 166.2 -> 196.2 | 156.7 -> 188.8 |

## 2. Punctuality precision
Punctuality = completed-by-deadline deliveries / all generated deliveries.
Tables 5 and 9 aggregate run-level percentages as recorded by the engine (one
decimal place); Table 6 uses unrounded run-level proportions.

| Difference (pp) | run-level % (1 d.p.) | from restored counts |
|---|---|---|
| Table 5, independent test R3 | +0.731 (reported) | +0.733 |
| Table 6, interaction | -0.357 | -0.355 (reported) |
| Table 9, combined stress R0 | +13.550 (reported as +13.6) | +13.538 |

## 3. Table 6 intervals under a new resampling seed
Point estimates were reproduced in an independent rerun of the 1,800 factorial
runs. Bootstrap intervals depend on the resampling seed; with a new seed the
mean-waiting interval was [0.328, 0.521] (paper: [0.328, 0.523]) and the
punctuality interval [-0.543, -0.190] (paper: [-0.540, -0.187]); Holm p for
waiting remained 0.0002. The paper reports the original inference.

Source of sections 1-3: third-round independent rerun by the reviewer; the rerun
package itself is not yet included in this repository.
