# Paper table insertion package

The explanatory tables still need supervisor review; the result tables come from the raw records of this batch.  Long CSVs should be split into a main table and an appendix table according to the research question; putting all of them into the main text is not recommended.

## T01 Research scope and key assumptions

Source / boundary: explanatory table of the earlier paper draft; must be synchronised with the new protocol

| object | treatment_in_this_paper | boundary |
| --- | --- | --- |
| building | outline, floors and main transport facilities are given | building construction and equipment procurement are not decided |
| functional layout | centres, occupancy and area shares are variable | macro allocation, not a construction plan |
| paths | pre-computed by flow-class permissions | no congestion-aware dynamic rerouting |
| operation | synthetic tasks and capacity reservation | not a clinical outcome measurement |
| safety-related evaluation | co-occupancy proxy and timeliness of key services | infection probability is not inferred |

## T02 Related work against the research scope of this paper

Source / boundary: explanatory table of the earlier paper draft; must be synchronised with the new protocol

| study | main_subject | relation_to_this_paper |
| --- | --- | --- |
| Arnolds and Nickel 2015 | location assignment inside a hospital and simulation-based optimisation ideas | an existing basis for interior layout and evaluation |
| Helber et al. 2016 | multiple transport links and hierarchical layout | an existing source for multi-flow links and staged methods |
| Kvillum and Vigerust 2018 | discrete location and area layout | a shared feasible region and a source for the case |
| Arnolds and Gartner 2018 | clinical path mining and layout | shows the importance of obtaining real demand |
| Cubukcuoglu et al. 2022 | floor, zone and path workflow | differs from the fixed-path parameters of this paper |
| Li et al. 2023 | layout optimisation and use-phase simulation | combining optimisation with simulation is not a first of this paper |
| Chen et al. 2024 | EMR-driven patient flow layout | this paper has not yet obtained equivalent measured data |
| this paper | class network, fixed-path load and operational trade-offs | there are same-data technical ablations and operational trade-offs; not a systematic novelty-search proof |

## T03 Contributions and evidence grades

Source / boundary: results/; tests/

| content | evidence | grade |
| --- | --- | --- |
| class network modelling | has implementation / enumeration / ablation / paired runs | method extension; no first claim |
| daily load penalty | zero in the ordinary case, activatable under stress conditions | the core contribution does not yet hold |
| explicit centres and tidying | mapping / timing / paired invariants pass | engineering reliability contribution |
| added local search | candidate logs / spatial audit / full scoring / run results | added in this batch; novelty awaits a literature check |

## T04 Case scale and area

Source / boundary: data/base/; the area is configured at +8 %, not an on-site retrofit quantity

| floor | n_positions | usable_area |
| --- | --- | --- |
| 1 | 26 | 5205.6 |
| 2 | 25 | 4719.6 |
| 3 | 19 | 3639.6 |
| 4 | 14 | 2937.6 |
| 5 | 4 | 1080 |

## T05 Input data and hashes

Source / boundary: manifests/frozen_inputs_and_code.json

| file | SHA256 |
| --- | --- |
| data/.gitkeep | 01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b |
| data/base/distance_matrix_88x88.csv | cfb4e29c8ea9127ecf8ae509eff000eb9ef42695824d94a3b1bd8d51583ceb93 |
| data/base/hammerfest_case_bundle.json | 69e4e839d5b2933d69b5d612e85183d7b98e0136cfec928c73827a575d73c2b3 |
| data/base/hammerfest_layout.json | 322e5db7feaf7baf562692384046f9e50cc877d05f59b478fba39f248543231a |
| data/imported/M0_historical_warm_start.json | 086d97867f1a08ee32efca3eef8f1ca91bbbb357f6482068d6da656391580098 |
| data/imported/M2_historical_reference.json | 86ba1c285bcf243c89a822ed802536ec6e9287a1f034991eb0768ac38ed781b9 |
| data/simulation/alloc_1.json | 2dac8d10cf96fb5486cf2ead370e04c1dbcd7067c6f8f09c14095fadaf2a575b |
| data/simulation/alloc_2.json | da76d920973821a653a8a5e9ae8640e6027e9d81814bb51bcdcfa0f4b4500a3e |
| data/simulation/dataset_info.json | 70e022ebdc0e990de9fe4cf5ab0d38c63d9dc53505ce0beaf31ca929d7ba80be |
| data/simulation/distance.json | 455253860de042a2a131fdaa4def931a1731dec85b846330800c56b1755b7fc2 |
| data/simulation/layout.json | 322e5db7feaf7baf562692384046f9e50cc877d05f59b478fba39f248543231a |
| data/simulation/scenarios.json | aa9cd7e22fe8b68ebb4dfd9dda1ae2b4d6b1b965281b168cf51844af55abcef6 |

## T06 Main sets, parameters and variables

Source / boundary: explanatory table of the earlier paper draft; must be synchronised with the new protocol

| symbol | definition | range_or_unit |
| --- | --- | --- |
| F I K L | function, location, flow-class and floor sets | finite sets |
| P Pq | active function pairs and their filtered union | f<g; distinguished from the patient class P by context |
| N(i) | occupancy adjacency | a set of locations |
| Af Qi | required area, location capacity | square metres |
| xfi wfi | centre selection, occupancy selection | 0 or 1 |
| tfi | area share occupied at a location | 0 to 1 |
| yfigj | auxiliary quantity for a centre combination | 0 to 1 |
| Fᵏfg | mean occupancy load demand of adjacent D-D task segments | load units per transport segment per day; segments related to non-D service points are excluded |
| Dᵏij aᵏij,e | policy path length, edge incidence | distance units; 0 or 1 |
| ce T | daily throughput proxy coefficient, daily window | T=1440min; the original simulation concurrent-capacity value is used as a proxy, not a calibrated throughput |
| θe ze | over-threshold auxiliary quantities | load units |
| ωk ηk πe ρ β | demand, load, edge and penalty weights | the scale must be stated |
| δ γ Ci Ri Mf | share, centre and expansion limits | as defined by the parameters |

## T07 Sources and status of the main constraints

Source / boundary: explanatory table of the earlier paper draft; must be synchronised with the new protocol

| constraint | basis | in_current_main_model |
| --- | --- | --- |
| unique centre and occupancy linkage | existing layout representation | enabled |
| area capacity and minimum share | existing model and current parameters | enabled |
| centre neighbourhood coverage | existing model and reconstructed adjacency | enabled |
| fixed floor, centre and coverage | business lock data | the complete main experiment enables all configuration locks |
| window-adjacent positions | macro daylighting proxy | enabled depending on the function |
| right-edge linkage | strengthened in the local implementation | enabled; there is a serial repeat control, so a speed-up must not be presupposed |
| hard zoning, minimum separation | optional implementation | switched off in this batch |
| real doors and building regulations | professional material required | compliance must not be certified from the above constraints alone |

## T08 Fine-grained tasks and optimisation classes

Source / boundary: src/mf_hflp/constants.py; sim/scenarios.py; the fine-grained policy follows the source code

| task | class | optimisation_policy | daily_base_quantity |
| --- | --- | --- | --- |
| outpatient | P | public | 320 |
| emergency_patient | P | public | 70 |
| inpatient_transfer | P | public | 90 |
| visitor | P | public | 150 |
| staff | S | staff | 170 |
| clean_supply | M | clean | 65 |
| medicine | M | clean | 45 |
| blood_product | M | clean | 12 |
| meal | M | clean | 55 |
| clean_linen | M | clean | 35 |
| dirty_linen | W | dirty | 30 |
| infectious_waste | W | dirty | 30 |
| general_waste | W | dirty | 25 |
| equipment | M | clean | 16 |
| body_transport | W | dirty | 2 |

## T09 Transport edge parameters

Source / boundary: the frozen network; capacity is the original synthetic capacity, hazard is only a numeric weight

| id | a | b | floor_a | floor_b | x_a | y_a | x_b | y_b | category | elevator | capacity | distance | allowed_policies | exposure_threshold | hazard |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| e0001 | 1:COR:CN_auto_01 | 1:COR:CN_auto_04 | 1 | 1 | 92.858 | 81.818 | 84.286 | 76.136 | corridor |  | 18 | 10.284 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 25920 | 1 |
| e0002 | 1:LOC:L25 | 1:COR:CN_auto_01 | 1 | 1 | 92.858 | 95.454 | 92.858 | 81.818 | door |  | 8 | 13.636 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 11520 | 0.65 |
| e0003 | 1:COR:CN_auto_02 | 1:COR:CN_auto_03 | 1 | 1 | 37.144 | 76.136 | 51.966 | 76.136 | corridor |  | 18 | 14.822 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 25920 | 1 |
| e0004 | 1:COR:CN_auto_02 | 1:COR:CN_hub_left | 1 | 1 | 37.144 | 76.136 | 21.428 | 40.91 | corridor |  | 18 | 38.573 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 25920 | 1 |
| e0005 | 1:COR:CN_auto_02 | 1:COR:CN_top_inner_left | 1 | 1 | 37.144 | 76.136 | 36.964 | 76.136 | corridor |  | 18 | 0.25 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 25920 | 1 |
| e0006 | 1:COR:CN_auto_03 | 1:COR:CN_hub_right | 1 | 1 | 51.966 | 76.136 | 67.858 | 40.91 | corridor |  | 18 | 38.645 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 25920 | 1 |
| e0007 | 1:COR:CN_auto_03 | 1:COR:CN_top_inner_right | 1 | 1 | 51.966 | 76.136 | 52.322 | 76.136 | corridor |  | 18 | 0.3569 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 25920 | 1 |
| e0008 | 1:COR:CN_auto_04 | 1:COR:CN_auto_05 | 1 | 1 | 84.286 | 76.136 | 84.465 | 76.136 | corridor |  | 18 | 0.25 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 25920 | 1 |
| e0009 | 1:COR:CN_auto_04 | 1:COR:CN_top_bar_right | 1 | 1 | 84.286 | 76.136 | 64.286 | 76.136 | corridor |  | 18 | 20 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 25920 | 1 |
| e0010 | 1:COR:CN_auto_05 | 1:COR:CN_hub_right | 1 | 1 | 84.465 | 76.136 | 67.858 | 40.91 | corridor |  | 18 | 38.944 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 25920 | 1 |
| e0011 | 1:COR:CN_auto_06 | 1:COR:CN_bottom_inner_left_floor1 | 1 | 1 | 51.966 | 5.6815 | 36.964 | 5.6815 | corridor |  | 18 | 15.002 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 25920 | 1 |
| e0012 | 1:COR:CN_auto_06 | 1:COR:CN_bottom_inner_right | 1 | 1 | 51.966 | 5.6815 | 52.322 | 5.6815 | corridor |  | 18 | 0.3569 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 25920 | 1 |
| e0013 | 1:COR:CN_auto_06 | 1:COR:CN_hub_right | 1 | 1 | 51.966 | 5.6815 | 67.858 | 40.91 | corridor |  | 18 | 38.647 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 25920 | 1 |
| e0014 | 1:COR:CN_auto_07 | 1:COR:CN_bottom_outer_right | 1 | 1 | 84.465 | 5.6815 | 84.286 | 5.6815 | corridor |  | 18 | 0.25 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 25920 | 1 |
| e0015 | 1:COR:CN_auto_07 | 1:COR:CN_hub_right | 1 | 1 | 84.465 | 5.6815 | 67.858 | 40.91 | corridor |  | 18 | 38.946 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 25920 | 1 |
| e0016 | 1:COR:CN_bottom_bar_right | 1:COR:CN_bottom_inner_right | 1 | 1 | 66.071 | 5.6815 | 52.322 | 5.6815 | corridor |  | 18 | 13.748 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 25920 | 1 |
| e0017 | 1:COR:CN_bottom_bar_right | 1:COR:CN_bottom_outer_right | 1 | 1 | 66.071 | 5.6815 | 84.286 | 5.6815 | corridor |  | 18 | 18.215 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 25920 | 1 |
| e0018 | 1:LOC:L19 | 1:COR:CN_bottom_bar_right | 1 | 1 | 66.071 | 2.2739 | 66.071 | 5.6815 | door |  | 8 | 3.4076 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 11520 | 0.65 |
| e0019 | 1:COR:CN_bottom_inner_left_floor1 | 1:COR:CN_bottom_outer_left | 1 | 1 | 36.964 | 5.6815 | 4.8215 | 5.6815 | corridor |  | 18 | 32.142 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 25920 | 1 |
| e0020 | 1:COR:CN_bottom_inner_left_floor1 | 1:COR:CN_hub_left | 1 | 1 | 36.964 | 5.6815 | 21.428 | 40.91 | corridor |  | 18 | 38.502 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 25920 | 1 |
| e0021 | 1:LOC:L13 | 1:COR:CN_bottom_inner_left_floor1 | 1 | 1 | 36.964 | 2.2739 | 36.964 | 5.6815 | door |  | 8 | 3.4076 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 11520 | 0.65 |
| e0022 | 1:LOC:L18 | 1:COR:CN_bottom_inner_left_floor1 | 1 | 1 | 28.572 | 9.0918 | 36.964 | 5.6815 | door |  | 8 | 9.058 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 11520 | 0.65 |
| e0023 | 1:LOC:L24 | 1:COR:CN_bottom_inner_right | 1 | 1 | 60.714 | 9.0918 | 52.322 | 5.6815 | door |  | 8 | 9.058 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 11520 | 0.65 |
| e0024 | 1:COR:CN_bottom_outer_left | 1:COR:CN_hub_left | 1 | 1 | 4.8215 | 5.6815 | 21.428 | 40.91 | corridor |  | 18 | 38.946 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 25920 | 1 |
| e0025 | 1:LOC:L16 | 1:COR:CN_bottom_outer_left | 1 | 1 | 11.607 | 11.364 | 4.8215 | 5.6815 | door |  | 8 | 8.85 | ['clean', 'clinical', 'dirty', 'emergency', 'public', 'restricted', 'staff'] | 11520 | 0.65 |

More than 25 rows; the full content is in the CSV.

## T10 Formal batch configuration

Source / boundary: results/frozen/config.json

| parameter | value |
| --- | --- |
| train_seeds | [1, 2, 3, 4, 5, 6, 7, 8, 9, 10] |
| test_seeds | [101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115, 116, 117, 118, 119, 120] |
| scenarios | ["baseline", "outpatient_peak", "emergency_surge", "logistics_stress", "infection_control"] |
| q | 10 |
| rho | 10 |
| beta | 0 |
| window_min | 1440 |
| threads | 2 |
| mip_gap | 0.01 |
| neighbor | {"mode": "paper_manual", "hops": 1, "source": "data/base/hammerfest_layout.json: floors.*.location_neighbors", "edge_count": 154, "adjacency_sha256": "b92f152d61125c52f00bec810a09130391aa15e5b02491420ef8b891e6e876e4", "area_increase_pct": 8.0, "addition_policy": {"automatic_additions": false, "manual_visual_confirmation_required": true, "definition": "same-floor locations visually immediately adjacent to the selected center location", "maximum_added_locations_per_center": 2, "distance_matrix_role": "audit only; never sufficient by itself"}} |
| objective | "internal load-unit distance plus total-load hinge; not infection risk" |
| engine | "chronological_edge_arrival_v1" |
| proxy_note | "Four-class routing aggregates heterogeneous task policies. External legs excluded; fixed-port task simulation includes them." |

## T11 Definitions of the static and operational metrics

Source / boundary: explanatory table of the earlier paper draft; must be synchronised with the new protocol

| metric | definition_summary | direction |
| --- | --- | --- |
| complete static efficiency | complete demand x unified policy distance | lower is better |
| over-threshold load | load above a threshold within a given window | lower proxy value is better |
| CDX | sum of the smaller loads of two static edge classes | co-occupancy potential proxy |
| walking time | sum of the durations of all movement segments | lower is better |
| waiting time | delay caused by capacity reservation | lower is better |
| total elapsed time | from request start to completion | lower is better |
| delivery on-time rate | the main table uses all generated delivery tasks with a deadline as the denominator, including unfinished tasks | higher is better |
| emergency total elapsed time | total duration of the emergency tasks | lower is better |
| edge-minute co-occupancy | two classes present on the same edge in the same minute | lower is better; not an infection rate |
| failure or unreachable rate | number of unfinished tasks over the total number of tasks | lower is better |

## T12 Ablation configuration

Source / boundary: demand / feasible region are identical within one group; full and local are not directly mixed in a comparison

| configuration | network | rho |
| --- | --- | --- |
| A | shared | 0 |
| B | class-wise | 0 |
| C | shared | 10 |
| D | class-wise | 10 |

## T13 Correctness on small instances

Source / boundary: tables/small_correctness.csv

| name | n_functions | n_locations | enumerated | enumerated_best | mip_objective | absolute_error | passed | status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| small_n2_A | 2 | 4 | 12 | 11057 | 11057 | 0 | True | Optimal |
| small_n2_B | 2 | 4 | 12 | 11057 | 11057 | 0 | True | Optimal |
| small_n2_C | 2 | 4 | 12 | 11057 | 11057 | 0 | True | Optimal |
| small_n2_D | 2 | 4 | 12 | 11057 | 11057 | 0 | True | Optimal |
| small_n3_A | 3 | 5 | 60 | 33638 | 33638 | 0 | True | Optimal |
| small_n3_B | 3 | 5 | 60 | 34693 | 34693 | 0 | True | Optimal |
| small_n3_C | 3 | 5 | 60 | 33638 | 33638 | 0 | True | Optimal |
| small_n3_D | 3 | 5 | 60 | 34693 | 34693 | 0 | True | Optimal |
| small_n4_A | 4 | 6 | 360 | 97689 | 97689 | 0 | True | Optimal |
| small_n4_B | 4 | 6 | 360 | 89132 | 89132 | 1.4552e-11 | True | Optimal |
| small_n4_C | 4 | 6 | 360 | 97689 | 97689 | 0 | True | Optimal |
| small_n4_D | 4 | 6 | 360 | 89132 | 89132 | 1.4552e-11 | True | Optimal |

## T14 Environment and versions

Source / boundary: manifests/environment.json

| parameter | value |
| --- | --- |
| python | "3.12.14 (main, Aug 25 2026, 13:50:33) [Clang 22.1.3 ]" |
| platform | "macOS-27.2-arm64-arm-64bit" |
| machine | "arm64" |
| cpu_logical | 10 |
| ram_gb | 24.0 |
| packages | {"gurobipy": "13.0.3", "highspy": "1.15.1", "numpy": "2.5.3", "pandas": "3.0.6", "matplotlib": "3.11.2", "pulp": "3.3.2", "scipy": "1.18.1"} |
| gurobi_license | "user-key activation rejected ERROR 203; bundled restricted license tested only for small models" |

## T15 Solve status, bound and efficiency

Source / boundary: tables/solver_results.csv; for the serial repeats see also efficiency_serial_repeats.csv

| name | backend | status | has_solution | objective | bound | gap | runtime | wall | variables | constraints | requested_budget |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bench_n4_A | highs | Optimal | True | 83528 | 82998 | 0.0063464 | 0.078925 | 0.082267 | 288 | 444 | 20 |
| bench_n4_B | highs | Optimal | True | 79773 | 79018 | 0.0094669 | 0.069166 | 0.072675 | 288 | 444 | 20 |
| bench_n4_C | highs | Optimal | True | 83528 | 83528 | 0 | 0.11716 | 0.13292 | 474 | 630 | 20 |
| bench_n4_D | highs | Optimal | True | 79773 | 79053 | 0.0090319 | 0.0807 | 0.096328 | 513 | 669 | 20 |
| bench_n6_A | highs | Optimal | True | 2.3968e+05 | 2.3733e+05 | 0.0097921 | 5.8032 | 5.8164 | 1377 | 1815 | 30 |
| bench_n6_B | highs | Optimal | True | 2.0737e+05 | 2.0536e+05 | 0.0097234 | 4.1155 | 4.1288 | 1377 | 1815 | 30 |
| bench_n6_C | highs | Optimal | True | 2.3968e+05 | 2.3746e+05 | 0.0092517 | 6.7676 | 6.8576 | 1695 | 2133 | 30 |
| bench_n6_D | highs | Optimal | True | 2.0737e+05 | 2.0552e+05 | 0.008951 | 4.5482 | 4.6357 | 1746 | 2184 | 30 |
| bench_n8_A | highs | Time limit reached | True | 5.3813e+05 | 4.3953e+05 | 0.18323 | 45.036 | 45.079 | 4320 | 5272 | 45 |
| bench_n8_B | highs | Time limit reached | True | 4.4513e+05 | 3.957e+05 | 0.11104 | 45.032 | 45.076 | 4320 | 5272 | 45 |
| bench_n8_C | highs | Time limit reached | True | 5.4013e+05 | 4.4063e+05 | 0.18423 | 45.084 | 45.431 | 4746 | 5698 | 45 |
| bench_n8_D | highs | Time limit reached | True | 4.4177e+05 | 3.886e+05 | 0.12036 | 45.085 | 45.428 | 4866 | 5818 | 45 |
| efficiency_r0_s0 | highs | Optimal | True | 2.0737e+05 | 2.0534e+05 | 0.0098241 | 4.2462 | 4.2628 | 1377 | 1680 | 30 |
| efficiency_r0_s1 | highs | Optimal | True | 2.0737e+05 | 2.0536e+05 | 0.0097234 | 4.3135 | 4.3276 | 1377 | 1815 | 30 |
| efficiency_r1_s0 | highs | Optimal | True | 2.0737e+05 | 2.0534e+05 | 0.0098241 | 4.2314 | 4.2458 | 1377 | 1680 | 30 |
| efficiency_r1_s1 | highs | Optimal | True | 2.0737e+05 | 2.0536e+05 | 0.0097234 | 4.3317 | 4.3461 | 1377 | 1815 | 30 |
| efficiency_r2_s0 | highs | Optimal | True | 2.0737e+05 | 2.0534e+05 | 0.0098241 | 4.2312 | 4.2456 | 1377 | 1680 | 30 |
| efficiency_r2_s1 | highs | Optimal | True | 2.0737e+05 | 2.0536e+05 | 0.0097234 | 4.3099 | 4.3243 | 1377 | 1815 | 30 |
| full_A | highs | Time limit reached | True | 56807 | 13761 | 0.75777 | 121.29 | 122.92 | 1.3895e+05 | 1.5354e+05 | 120 |
| full_B | highs | Time limit reached | True | 58608 | 13678 | 0.76661 | 121.28 | 122.88 | 1.3895e+05 | 1.5354e+05 | 120 |
| full_C | highs | Time limit reached | True | 56807 | 13633 | 0.76002 | 122.25 | 126.47 | 1.4058e+05 | 1.5516e+05 | 120 |
| full_D | highs | Time limit reached | True | 58608 | 13073 | 0.77694 | 121.91 | 126.09 | 1.4068e+05 | 1.5526e+05 | 120 |
| local_A | HiGHS oracle | FeasibleHeuristic | True | 1.8008e+05 |  |  | 9.4636 |  |  |  |  |
| local_B | HiGHS oracle | FeasibleHeuristic | True | 1.8454e+05 |  |  | 12.67 |  |  |  |  |
| local_C | HiGHS oracle | FeasibleHeuristic | True | 1.8008e+05 |  |  | 9.5505 |  |  |  |  |

More than 25 rows; the full content is in the CSV.

## T16 Screening coverage and quality

Source / boundary: complete OD coverage; for quality / time see also technical_sensitivity.csv

| q | flow_class | total_daily_load | candidate_pairs | retained_pairs | retained_share |
| --- | --- | --- | --- | --- | --- |
| 10 | P | 1219.4 | 71 | 8 | 0.27536 |
| 10 | S | 170 | 14 | 2 | 0.15706 |
| 10 | M | 480.5 | 33 | 4 | 0.34651 |
| 10 | W | 201.5 | 15 | 2 | 0.22655 |
| 25 | P | 1219.4 | 71 | 18 | 0.52204 |
| 25 | S | 170 | 14 | 4 | 0.31059 |
| 25 | M | 480.5 | 33 | 9 | 0.62901 |
| 25 | W | 201.5 | 15 | 4 | 0.43717 |
| 50 | P | 1219.4 | 71 | 36 | 0.74692 |
| 50 | S | 170 | 14 | 7 | 0.53235 |
| 50 | M | 480.5 | 33 | 17 | 0.80812 |
| 50 | W | 201.5 | 15 | 8 | 0.76739 |
| 100 | P | 1219.4 | 71 | 71 | 1 |
| 100 | S | 170 | 14 | 14 | 1 |
| 100 | M | 480.5 | 33 | 33 | 1 |
| 100 | W | 201.5 | 15 | 15 | 1 |

## T17 Fixed-centre assignment tidying

Source / boundary: tables/polishing.csv; the already-tidied initial solutions of this batch are mostly idempotence checks

| name | before | after | center_changes | valid |
| --- | --- | --- | --- | --- |
| M0_historical_warm_start | 119 | 119 | 0 | True |
| M2_historical_reference | 118 | 118 | 0 | True |
| full_D | 119 | 119 | 0 | True |
| full_C | 119 | 119 | 0 | True |
| full_B | 119 | 119 | 0 | True |
| full_A | 119 | 119 | 0 | True |
| local_A | 121 | 121 | 0 | True |
| local_D | 119 | 119 | 0 | True |
| local_C | 121 | 121 | 0 | True |
| local_B | 119 | 119 | 0 | True |

## T18 Ablation and sensitivity

Source / boundary: technical instances; for the complete operational pairing see T20

| name | kind | value | efficiency | hinge | runtime | gap | bound | objective | status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| q10 | q | 10 | 2.2681e+05 | 0 | 0.14911 | 0.0069775 | 31366 | 31586 | Optimal |
| q100 | q | 100 | 2.0737e+05 | 0 | 4.7481 | 0.008951 | 2.0552e+05 | 2.0737e+05 | Optimal |
| q25 | q | 25 | 2.0966e+05 | 0 | 0.44896 | 0.0052329 | 67479 | 67834 | Optimal |
| q50 | q | 50 | 2.088e+05 | 0 | 1.4421 | 0.0095394 | 1.3514e+05 | 1.3644e+05 | Optimal |
| rho0 | rho | 0 | 2.0737e+05 | 0 | 4.4714 | 0.0097234 | 2.0536e+05 | 2.0737e+05 | Optimal |
| rho1 | rho | 1 | 2.0737e+05 | 0 | 4.7525 | 0.008951 | 2.0552e+05 | 2.0737e+05 | Optimal |
| rho10 | rho | 10 | 2.0737e+05 | 0 | 4.7294 | 0.008951 | 2.0552e+05 | 2.0737e+05 | Optimal |
| rho100 | rho | 100 | 2.0737e+05 | 0 | 4.7248 | 0.008951 | 2.0552e+05 | 2.0737e+05 | Optimal |
| stress_rho0 | stress_rho | 0 | 2.0737e+05 | 14771 | 4.4359 | 0.0097234 | 2.0536e+05 | 2.0737e+05 | Optimal |
| stress_rho1 | stress_rho | 1 | 2.0737e+05 | 14771 | 6.1038 | 0.0094226 | 2.2005e+05 | 2.2214e+05 | Optimal |
| stress_rho10 | stress_rho | 10 | 2.0792e+05 | 14459 | 11.516 | 0.0098232 | 3.4905e+05 | 3.5251e+05 | Optimal |
| stress_rho100 | stress_rho | 100 | 2.5953e+05 | 12638 | 25.632 | 0.0098452 | 1.5083e+06 | 1.5233e+06 | Optimal |
| strength_0 | strength_ | 0 | 2.0737e+05 | 0 | 4.3711 | 0.0098241 | 2.0534e+05 | 2.0737e+05 | Optimal |
| strength_1 | strength_ | 1 | 2.0737e+05 | 0 | 4.4346 | 0.0097234 | 2.0536e+05 | 2.0737e+05 | Optimal |

## T19 Run record counts

Source / boundary: aliases are not independent samples; training / test seeds are separated

| layout | engine | execution | n_records |
| --- | --- | --- | --- |
| as_built | event | executed | 150 |
| as_built | legacy | executed | 10 |
| full_A | event | reused_identical_state | 150 |
| full_A | legacy | reused_identical_state | 10 |
| full_B | event | reused_identical_state | 150 |
| full_B | legacy | reused_identical_state | 10 |
| full_C | event | reused_identical_state | 150 |
| full_C | legacy | reused_identical_state | 10 |
| full_D | event | reused_identical_state | 150 |
| full_D | legacy | reused_identical_state | 10 |
| historical_M0 | event | executed | 150 |
| historical_M0 | legacy | executed | 10 |
| historical_M2 | event | executed | 150 |
| historical_M2 | legacy | executed | 10 |
| local_A | event | executed | 150 |
| local_A | legacy | executed | 10 |
| local_B | event | executed | 150 |
| local_B | legacy | executed | 10 |
| local_C | event | reused_identical_state | 150 |
| local_C | legacy | reused_identical_state | 10 |
| local_D | event | reused_identical_state | 150 |
| local_D | legacy | reused_identical_state | 10 |

## T20 Paired effects in the five scenarios

Source / boundary: tables/simulation_paired.csv

| comparison | scenario | demand_scale | capacity_scale | elevator_E1_closed | engine | metric | n | left_mean | right_mean | mean_difference | ci_low | ci_high | bootstrap_seed | resamples |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| local_D - as_built | baseline | 1 | 1 | False | event | average_travel_time_min | 20 | 40.566 | 35.734 | 4.8315 | 4.6845 | 4.982 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 1 | False | event | average_wait_min | 20 | 1.6865 | 0.7455 | 0.941 | 0.78199 | 1.119 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 1 | False | event | p95_wait_min | 20 | 8.85 | 3.85 | 5 | 4 | 6.15 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 1 | False | event | emergency_average_total_min | 20 | 49.862 | 49.3 | 0.5625 | -0.1325 | 1.2815 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 1 | False | event | delivery_on_time_all_generated_pct | 20 | 93.185 | 95.095 | -1.91 | -2.46 | -1.325 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 1 | False | event | clean_dirty_edge_minute_conflicts | 20 | 240.2 | 231.95 | 8.25 | -2.6512 | 17.8 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 1 | False | event | completion_rate_pct | 20 | 100 | 100 | 0 | 0 | 0 | 20260925 | 10000 |
| local_D - as_built | emergency_surge | 1 | 1 | False | event | average_travel_time_min | 20 | 39.285 | 34.519 | 4.7665 | 4.5975 | 4.9375 | 20260925 | 10000 |
| local_D - as_built | emergency_surge | 1 | 1 | False | event | average_wait_min | 20 | 2.021 | 1.5135 | 0.5075 | 0.24049 | 0.784 | 20260925 | 10000 |
| local_D - as_built | emergency_surge | 1 | 1 | False | event | p95_wait_min | 20 | 11.1 | 8.6 | 2.5 | 0.45 | 4.8 | 20260925 | 10000 |
| local_D - as_built | emergency_surge | 1 | 1 | False | event | emergency_average_total_min | 20 | 49.92 | 50.471 | -0.5505 | -1.272 | 0.20605 | 20260925 | 10000 |
| local_D - as_built | emergency_surge | 1 | 1 | False | event | delivery_on_time_all_generated_pct | 20 | 90.545 | 92.75 | -2.205 | -3.11 | -1.4 | 20260925 | 10000 |
| local_D - as_built | emergency_surge | 1 | 1 | False | event | clean_dirty_edge_minute_conflicts | 20 | 266.9 | 245.5 | 21.4 | 9.9 | 33.4 | 20260925 | 10000 |
| local_D - as_built | emergency_surge | 1 | 1 | False | event | completion_rate_pct | 20 | 100 | 100 | 0 | 0 | 0 | 20260925 | 10000 |
| local_D - as_built | infection_control | 1 | 1 | False | event | average_travel_time_min | 20 | 39.658 | 35.311 | 4.347 | 4.2085 | 4.4825 | 20260925 | 10000 |
| local_D - as_built | infection_control | 1 | 1 | False | event | average_wait_min | 20 | 2.198 | 1.048 | 1.15 | 0.95699 | 1.3785 | 20260925 | 10000 |
| local_D - as_built | infection_control | 1 | 1 | False | event | p95_wait_min | 20 | 10.85 | 5.3 | 5.55 | 4.5 | 6.8 | 20260925 | 10000 |
| local_D - as_built | infection_control | 1 | 1 | False | event | emergency_average_total_min | 20 | 49.917 | 49.342 | 0.576 | -0.032562 | 1.178 | 20260925 | 10000 |
| local_D - as_built | infection_control | 1 | 1 | False | event | delivery_on_time_all_generated_pct | 20 | 92.99 | 95.285 | -2.295 | -3.0401 | -1.585 | 20260925 | 10000 |
| local_D - as_built | infection_control | 1 | 1 | False | event | clean_dirty_edge_minute_conflicts | 20 | 610.1 | 556.8 | 53.3 | 36.05 | 69.451 | 20260925 | 10000 |
| local_D - as_built | infection_control | 1 | 1 | False | event | completion_rate_pct | 20 | 100 | 100 | 0 | 0 | 0 | 20260925 | 10000 |
| local_D - as_built | logistics_stress | 1 | 1 | False | event | average_travel_time_min | 20 | 38.536 | 34.059 | 4.478 | 4.3545 | 4.606 | 20260925 | 10000 |
| local_D - as_built | logistics_stress | 1 | 1 | False | event | average_wait_min | 20 | 5.4325 | 2.641 | 2.7915 | 2.4175 | 3.2195 | 20260925 | 10000 |
| local_D - as_built | logistics_stress | 1 | 1 | False | event | p95_wait_min | 20 | 30.4 | 13.65 | 16.75 | 13.6 | 20.3 | 20260925 | 10000 |
| local_D - as_built | logistics_stress | 1 | 1 | False | event | emergency_average_total_min | 20 | 49.885 | 49.312 | 0.573 | -0.12701 | 1.285 | 20260925 | 10000 |

More than 25 rows; the full content is in the CSV.

## T21 Mean and peak load on the key corridors

Source / boundary: tables/F19_heatmap.csv; 5-minute aggregated values, not one-minute peaks

| layout | edge | mean | max |
| --- | --- | --- | --- |
| local_A | 1:COR:CN_hex_left/1:COR:CN_hub_left | 0.94889 | 4.44 |
| local_A | 1:COR:CN_hex_right/1:COR:CN_hub_right | 0.56844 | 5.24 |
| local_A | 1:COR:CN_hub_left/1:LOC:L17 | 1.1536 | 6.12 |
| local_A | 1:COR:CN_hub_left/1:LOC:L5 | 1.9375 | 7.1 |
| local_A | 1:ELEVATOR:E1/3:ELEVATOR:E1 | 1.2756 | 4 |
| local_A | 1:LOC:L26/1:LOC:L3 | 1.4817 | 7.8 |
| local_A | 1:LOC:L3/1:LOC:L5 | 1.1297 | 4.84 |
| local_A | 1:LOC:L3/1:LOC:L9 | 0.238 | 2.28 |
| local_A | 3:COR:C13/3:COR:C14 | 0.81711 | 5.16 |
| local_A | 3:COR:C13/3:LOC:L56 | 0.77378 | 4.72 |
| local_D | 1:COR:CN_hex_left/1:COR:CN_hub_left | 0.69544 | 4.6 |
| local_D | 1:COR:CN_hex_right/1:COR:CN_hub_right | 0.93022 | 6.84 |
| local_D | 1:COR:CN_hub_left/1:LOC:L17 | 0.388 | 4.12 |
| local_D | 1:COR:CN_hub_left/1:LOC:L5 | 0.97956 | 5.4 |
| local_D | 1:ELEVATOR:E1/3:ELEVATOR:E1 | 1.2756 | 4 |
| local_D | 1:LOC:L26/1:LOC:L3 | 1.22 | 6.8 |
| local_D | 1:LOC:L3/1:LOC:L5 | 1.4387 | 7.3 |
| local_D | 1:LOC:L3/1:LOC:L9 | 1.8246 | 8.6 |
| local_D | 3:COR:C13/3:COR:C14 | 0.81711 | 4.52 |
| local_D | 3:COR:C13/3:LOC:L56 | 0.77378 | 5.2 |

## T22 Demand, capacity and elevator-outage perturbations

Source / boundary: synthetic perturbations; for fixed-centre area sensitivity see also tables/area_fixed_centers.csv; cross-hospital validation not done

| comparison | scenario | demand_scale | capacity_scale | elevator_E1_closed | engine | metric | n | left_mean | right_mean | mean_difference | ci_low | ci_high | bootstrap_seed | resamples |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| local_D - as_built | baseline | 0.8 | 1 | False | event | average_travel_time_min | 10 | 40.599 | 35.672 | 4.927 | 4.721 | 5.151 | 20260925 | 10000 |
| local_D - as_built | baseline | 0.8 | 1 | False | event | average_wait_min | 10 | 0.805 | 0.408 | 0.397 | 0.34097 | 0.454 | 20260925 | 10000 |
| local_D - as_built | baseline | 0.8 | 1 | False | event | p95_wait_min | 10 | 4.3 | 2.4 | 1.9 | 1.6 | 2.2 | 20260925 | 10000 |
| local_D - as_built | baseline | 0.8 | 1 | False | event | emergency_average_total_min | 10 | 49.831 | 48.737 | 1.094 | -0.87702 | 3.014 | 20260925 | 10000 |
| local_D - as_built | baseline | 0.8 | 1 | False | event | delivery_on_time_all_generated_pct | 10 | 93.77 | 96.55 | -2.78 | -4.6 | -1.26 | 20260925 | 10000 |
| local_D - as_built | baseline | 0.8 | 1 | False | event | clean_dirty_edge_minute_conflicts | 10 | 146.5 | 152.8 | -6.3 | -16.8 | 3.5 | 20260925 | 10000 |
| local_D - as_built | baseline | 0.8 | 1 | False | event | completion_rate_pct | 10 | 100 | 100 | 0 | 0 | 0 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 0.8 | False | event | average_travel_time_min | 10 | 40.602 | 35.762 | 4.84 | 4.632 | 5.063 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 0.8 | False | event | average_wait_min | 10 | 8.407 | 2.357 | 6.05 | 5.0789 | 6.975 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 0.8 | False | event | p95_wait_min | 10 | 42.8 | 11.1 | 31.7 | 24.4 | 39.7 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 0.8 | False | event | emergency_average_total_min | 10 | 50.069 | 50.822 | -0.753 | -1.939 | 0.48007 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 0.8 | False | event | delivery_on_time_all_generated_pct | 10 | 92.71 | 94.54 | -1.83 | -2.9503 | -0.83 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 0.8 | False | event | clean_dirty_edge_minute_conflicts | 10 | 238.3 | 240.5 | -2.2 | -13.3 | 8.4 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 0.8 | False | event | completion_rate_pct | 10 | 100 | 100 | 0 | 0 | 0 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 1 | True | event | average_travel_time_min | 10 | 34.41 | 27.792 | 6.618 | 6.429 | 6.858 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 1 | True | event | average_wait_min | 10 | 1.515 | 0.707 | 0.808 | 0.56497 | 1.093 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 1 | True | event | p95_wait_min | 10 | 8.9 | 4.7 | 4.2 | 2.6 | 6.2 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 1 | True | event | emergency_average_total_min | 10 | 49.649 | 49.047 | 0.602 | -0.353 | 1.588 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 1 | True | event | delivery_on_time_all_generated_pct | 10 | 93.65 | 95.48 | -1.83 | -2.58 | -1.06 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 1 | True | event | clean_dirty_edge_minute_conflicts | 10 | 237 | 239.1 | -2.1 | -17.9 | 10.5 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 1 | True | event | completion_rate_pct | 10 | 60.45 | 60.59 | -0.14 | -0.41 | 0.16 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 1.2 | False | event | average_travel_time_min | 10 | 40.602 | 35.762 | 4.84 | 4.631 | 5.069 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 1.2 | False | event | average_wait_min | 10 | 1.223 | 0.437 | 0.786 | 0.574 | 1.067 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 1.2 | False | event | p95_wait_min | 10 | 7.3 | 2.6 | 4.7 | 3.1 | 6.9 | 20260925 | 10000 |
| local_D - as_built | baseline | 1 | 1.2 | False | event | emergency_average_total_min | 10 | 49.634 | 49.15 | 0.484 | -0.50005 | 1.445 | 20260925 | 10000 |

More than 25 rows; the full content is in the CSV.

## T23 Engineering application conditions and review

Source / boundary: explanatory table of the earlier paper draft; must be synchronised with the new protocol

| condition | existing_evidence | review_outcome |
| --- | --- | --- |
| real doors and transport edges | reconstructed inputs | to be verified |
| main entrances of the functions | explicit mapping and business confirmation required | to be verified |
| area and room availability | model capacity and share | pending professional review |
| daylighting and evacuation | macro proxies are not sufficient to decide | pending professional review |
| demand and resource capacity | synthetic task and scenario parameters | pending measurement or calibration |
| relocation and construction cost | not fully modelled in the main objective | not verified |
| expert or hospital feedback | no verifiable evidence in this batch | to be supplied |
