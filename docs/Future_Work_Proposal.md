# Future Work Proposal: A\* Heuristics Across Irregular Road Networks

11 December 2026

Computational Thinking for AI — Group Project, Track B · SUTD MTD in Artificial Intelligence

Team: Srikrishna Vaman, ShriBhakti Vibuthi, Jerrin Shaji George, Bhuvin Sai

## 1. Summary

We propose a 12-week second phase that turns our course project into a broader study and a stronger method. The first phase showed that ALT-D, a heuristic we built from feasible potentials, expands fewer nodes than ALT on every real city we tested while keeping optimality, but is not yet faster in time; and that a learned heuristic loses to a single constant. The next phase will:

1. **Measure fairly.** Evaluate heuristics only for the nodes A\* reaches, so that per-node cost is timed as it would be in practice.
2. **Scale up.** Run a case study on about 30 city areas on every continent, including London, Mumbai and New York, at two sizes.
3. **Improve the method.** Develop ALT-D+, which chooses landmarks by actual search effort and selects a few landmarks per query, and a simple rule that picks the right heuristic for a city.
4. **Give learning a fair, safe role.** Test learned corrections on top of ALT with a proven bound on route length.
5. **Test realistic conditions.** Travel time instead of distance, and road closures after preprocessing.

The intended outcomes are a reproducible benchmark, a method that aims to beat ALT in time with the same guarantee, and clear guidance on when each heuristic should be used.

## 2. Starting point: what the project has shown

The first phase ran three experiments with ten methods and checked every optimality guarantee on every query (details in `report/Final_Report.pdf` and `docs/Project_Documentation.pdf`).

| Finding | Evidence |
| --- | --- |
| Euclidean A\* weakens as cities become more circuitous | ρ = 0.93 between city circuity and nodes expanded, over 8 cities |
| ALT is the fastest optimal method in most cities | 13 of 14 real-city runs |
| ALT can fail when its landmarks are poorly placed | Singapore: 46.9% of Dijkstra's nodes, worse than Euclidean |
| ALT-D needs fewer nodes than ALT with the same memory | 8 of 8 real cities, 14 of 18 synthetic networks; 8.8% against 15.7% of Dijkstra's nodes overall |
| ALT-D is not yet faster in time | 1.3–1.4 times ALT's median time in 7 of 8 cities |
| The learned heuristic adds little over a constant | The constant used fewer nodes in all 26 networks compared, at 33–112 times less time |

**Gaps this phase closes.**

- **Timing.** Every heuristic was computed for all nodes per query. This penalises the extra Euclidean bound in ALT-D and hides its node saving.
- **Scale.** The largest network had 6,751 nodes; landmark memory and model size do not matter at this size.
- **Coverage.** Eight real cities, one random seed each.
- **Cost.** Distance only; no travel time and no changes to the map.
- **ALT-D selection.** Landmarks were scored by their average bound, not by the search effort they save.

## 3. Objectives and research questions

| Objective | Research question | Hypothesis |
| --- | --- | --- |
| O1. Fair timing | RQ6. When each heuristic is evaluated only for the nodes A\* reaches, which method is fastest? | H4. With lazy evaluation, ALT-D's node saving becomes a time saving over ALT. |
| O2. Scale and coverage | RQ7. Does the link between circuity and search effort hold across about 30 cities and two network sizes? | H5. Euclidean effort rises with circuity in every region; ALT's advantage grows with network size. |
| O3. A better guaranteed method | RQ8. Can landmarks chosen by search effort, plus a few active landmarks per query, beat ALT in time while staying optimal? | H6. ALT-D+ is faster than ALT in at least two thirds of the cities. |
| O4. Safe learning | RQ9. Can a learned correction on top of ALT, capped at (1 + ε) × ALT, cut nodes with a proven bound on route length? | H7. With ε = 0.1, nodes fall below ALT's while every route stays within 10% of optimal. |
| O5. Realistic conditions | RQ10. How do the methods compare with travel-time costs and after road closures? | H8. After closures, old ALT tables stay admissible but weaken; ALT-D degrades least. |
| O6. Generated heuristics (optional) | RQ11. Can an LLM-generated heuristic (EoH style) compete within the feasible-potential family? | No hypothesis; exploratory. |

**Why H8 is expected.** Removing a road can only make shortest paths longer. Old landmark distances then give bounds that are still valid (they come from a map with more roads), so ALT stays admissible but less informed. Adding a road can break the bounds; we will test both.

## 4. Work packages: what we will do and how

### WP1. Fair timing (O1)

**What.** Replace "compute h for every node, then search" with lazy evaluation: compute h(n) only when A\* first generates n, and cache it.

**How.**

1. Change `astar()` to call a heuristic function per node, with a dictionary cache.
2. For ALT and ALT-D, keep the distance tables as NumPy arrays and read 2k values per node; for the learned model, batch the nodes generated in each expansion step.
3. Port the inner loop to a compiled form (Numba first; C++ only if needed) and report Python and compiled timings side by side.
4. Re-run Experiments 2 and 3 with the new timing and confirm that node counts are unchanged.

**Output.** A timing method that reflects per-call cost, and an answer to RQ6.

### WP2. City case study (O2)

**What.** A benchmark of about 30 city areas, chosen to span continents and irregularity.

**How.**

1. Select cities in a grid of region × expected layout: for example London, Paris, New York, Manhattan's grid against Boston's organic core, Mumbai, Bangalore, Cairo, Lagos, São Paulo, Mexico City, Sydney, Seoul, plus the eight cities we already have.
2. Download each at 3 km and 6 km radius with OSMnx, and save the graphs as GraphML files so later runs need no download.
3. Run all methods with 5 random seeds per city (500 queries each).
4. Analyse effort against circuity, orientation order, density and network size with rank correlations and a mixed-effects model (city as a random effect).

**Output.** A "difficulty atlas" of cities for A\*, a public dataset, and an answer to RQ7.

### WP3. ALT-D+, the proposed method (O3)

**What.** Improve ALT-D in three ways, keeping its guarantee.

**How.**

1. **Selection by search effort.** Score candidate landmarks by the nodes A\* expands on a sample of training queries, not by their mean bound.
2. **Active landmarks.** At query time, use only the 2–4 landmarks that give the best bound for that start and goal, as in the ALT literature \[Goldberg and Harrelson 2005\]. This cuts the per-node cost.
3. **Wider pool.** Add more border sets (16 directions, two depths) and landmarks near bridges and other bottlenecks.
4. **Heuristic-selection rule.** From WP2's results, fit a simple rule that picks Euclidean, ALT or ALT-D+ from the city's circuity, size and preparation budget.
5. Compare against ALT, ALT+E, ALT-D and the "avoid" landmark selection of Goldberg and Werneck (2005), with every guarantee check kept.

**Output.** ALT-D+ and a selection rule, with an answer to RQ8.

### WP4. Safe learning (O4)

**What.** Give learned heuristics a role that keeps a proven bound.

**How.**

1. **Bounded correction.** h = max(h\_ALT, min(h\_learned, (1 + ε) × h\_ALT)). Then h ≤ (1 + ε) × d(n, t), so every route is within (1 + ε) of optimal, the idea behind LHA\* \[Kim and An 2020\].
2. **Learn a correction to ALT** rather than to the straight line: the model predicts d(n, t) ÷ h\_ALT(n).
3. **Richer features.** Add route-level features (barriers between n and t) and test a small graph neural network, timed with WP1's method.
4. Test ε = 0.05, 0.1 and 0.2, and compare against weighted A\* with the same bound.

**Output.** An answer to RQ9: whether learning helps once it competes fairly against a constant with the same bound.

### WP5. Travel time and road closures (O5)

**What.** Test the methods under realistic costs and a changing map.

**How.**

1. **Travel time.** Use OSMnx speed imputation (`add_edge_speeds`, `add_edge_travel_times`) for edge times. Make the straight-line heuristic admissible by dividing by the highest speed in the network.
2. **Closures.** After preprocessing, remove 1%, 5% and 10% of roads (random, and along a chosen corridor). Run all methods with their old tables and models.
3. **Openings.** Add roads after preprocessing to show when old ALT bounds can overestimate.

**Output.** An answer to RQ10 and to the question in our proposal: when does a learned heuristic pay off on a changing map?

### WP6. LLM-generated heuristics (O6, optional)

**What.** Let a large language model write heuristic code in an Evolution-of-Heuristics loop \[Liu et al. 2024\].

**How.** Restrict the search to feasible potentials, so that every generated heuristic is safe by construction, and score candidates by nodes expanded on training queries.

**Output.** A first look at RQ11.

### WP7. Write-up and release

**What.** A paper-style report, an updated GitHub repository with the benchmark, and a short talk.

**How.** Keep the reproduce-then-extend structure, the paired statistics and the built-in checks from phase 1.

## 5. Evaluation plan and success criteria

**Method.** The same paired design as phase 1: every method on the same queries, fixed seeds, and the built-in checks that stop a run if a guaranteed method returns a non-optimal route or a bounded method breaks its bound. Five seeds per city. Friedman and Wilcoxon signed-rank tests with Holm correction for multiple comparisons; rank correlations and a mixed-effects model for city-level effects.

**Metrics.** Nodes expanded (% of Dijkstra), optimal-route share, mean and worst gap, admissibility and consistency violations, median time per query with lazy evaluation, preparation time and memory.

| Objective | Success criterion |
| --- | --- |
| O1. Fair timing | Node counts identical to phase 1; timings reported for Python and compiled code |
| O2. Scale | At least 25 city areas on 5 continents, at 3 km and 6 km, all checks passed |
| O3. ALT-D+ | Lower median time than ALT in at least two thirds of cities, with 100% optimal routes and the same memory |
| O4. Safe learning | Fewer nodes than ALT with every route within (1 + ε) of optimal, and better than weighted A\* with the same bound |
| O5. Realistic conditions | Results for travel time and for 1%, 5% and 10% closures on every city |
| O6. Generated heuristics | At least one generated heuristic evaluated on the benchmark (optional) |

## 6. Timeline and milestones

The plan takes 12 weeks from its start. Fair timing (WP1) comes first because every later comparison of time depends on it.

| Work package | Weeks |
| --- | --- |
| WP1 Fair timing | 1–2 |
| WP2 City case study | 2–7 |
| WP3 ALT-D+ method | 4–8 |
| WP4 Safe learning | 6–9 |
| WP5 Travel time and closures | 8–10 |
| WP6 LLM heuristics (optional) | 9–11 |
| WP7 Write-up and release | 10–12 |

Milestones: timing fixed (end of week 2), benchmark complete (week 7), all tests done (week 10), report and release (week 12).

WP2 overlaps with WP3 and WP4: the downloaded city graphs are reused by every later package. WP6 is optional and can be dropped without affecting the others.

## 7. Risks and mitigations

| Risk | Effect | Mitigation |
| --- | --- | --- |
| OpenStreetMap downloads fail or time out | Cities missing from the benchmark | Retry with waits (already in the notebook); save every graph as GraphML once and reuse it |
| Large networks exceed Colab memory | Runs stop for 6 km areas | Landmark tables at 100,000 nodes need about 13 MB, so memory is a risk only for the learned model's features; run large cities one at a time |
| Lazy evaluation does not make ALT-D faster | H4 rejected | Still publish the node saving; combine with active landmarks (WP3), which cut per-node cost |
| OSM speed data are poor in some cities | Travel-time results unreliable | Use OSMnx speed imputation by road type; report results with and without imputed speeds |
| Learned models need GPUs (GNN) | WP4 slows down | Start with gradient-boosted trees on route-level features; GNN only if time allows |
| Team time in later terms | Work packages slip | WP6 is optional; WP1–WP3 alone give a complete result |

## 8. Resources, roles and references

**Compute.** Google Colab and the team's laptops are enough for WP1–WP3 and WP5. A GPU is needed only for the optional GNN in WP4.

**Data and software.** OpenStreetMap through OSMnx; Python with NumPy, pandas, SciPy, scikit-learn, NetworkX and Matplotlib, as in phase 1; Numba for compiled timing.

**Starting code.** The phase-1 repository: <https://github.com/SrikrishnaVaman/Heuristics_for_InformedSearch>.

**Proposed roles.** The phase-1 split continues: Srikrishna Vaman and ShriBhakti Vibuthi on implementation and review (WP1–WP6); Jerrin Shaji George and Bhuvin Sai on documentation, the benchmark write-up and the release (WP2 reporting, WP7).

**References.**

1. P. E. Hart, N. J. Nilsson, B. Raphael, "A Formal Basis for the Heuristic Determination of Minimum Cost Paths," IEEE Transactions on Systems Science and Cybernetics, 4(2), 1968.
2. I. Pohl, "Heuristic Search Viewed as Path Finding in a Graph," Artificial Intelligence, 1(3–4), 1970.
3. A. V. Goldberg, C. Harrelson, "Computing the Shortest Path: A\* Search Meets Graph Theory," SODA, 2005.
4. A. V. Goldberg, R. F. Werneck, "Computing Point-to-Point Shortest Paths from External Memory," ALENEX, 2005.
5. S. Kim, B. An, "Learning Heuristic A\*: Efficient Graph Search using Neural Network," IEEE ICRA, 2020.
6. E. Futuhi, N. R. Sturtevant, "Learning Admissible Heuristics for A\*: Theory and Practice," ICLR, 2026.
7. F. Liu et al., "Evolution of Heuristics: Towards Efficient Automatic Algorithm Design Using Large Language Model," ICML, 2024.
8. G. Boeing, "OSMnx: New Methods for Acquiring, Constructing, Analyzing, and Visualizing Complex Street Networks," Computers, Environment and Urban Systems, 65, 2017.
9. G. Boeing, "Urban Spatial Order: Street Network Orientation, Configuration, and Entropy," Applied Network Science, 4, 2019.

*Prepared with AI assistance (Claude, Anthropic), as for the rest of the project; reviewed by the team.*
