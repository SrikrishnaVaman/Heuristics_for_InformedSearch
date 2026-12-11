# Project Scope: Generalisation of A* Heuristics Across Irregular Road Networks

**Course:** Computational Thinking for AI (SUTD MTD AI, Term 1) — Group Project
**Track:** B (Research and Innovation)
**Status:** All three experiments complete. Final report, project documentation and future-work proposal finished on 11 Dec 2026; everything published to https://github.com/SrikrishnaVaman/Heuristics_for_InformedSearch. Submission deadline: 11 Dec 2026, 11:59 pm (Singapore time).
**Last updated:** 11 Dec 2026

This file is the single reference for the project. Update it when a decision, result or piece of feedback changes the plan, and add a line to the change log (Section 17).

---

## Contents

1. Project at a glance
2. Origin of the project
3. Background
4. Problem statement
5. What we are trying to show
6. Research questions and hypothesis
7. Algorithms and models
8. Cities and data
9. Experimental design and metrics
10. Existing systems we compare with
11. Scope: core, stretch goals and extensions
12. Timeline
13. Tools
14. Research papers
15. Future research scope
16. Professor's feedback and key decisions
17. Change log

---

## 1. Project at a glance

| Item | Summary |
|---|---|
| Problem | Geometric A* heuristics guide the search poorly in irregular cities; learned heuristics may lose admissibility and may not generalise |
| Goal | Measure how classical and learned heuristics perform as cities get more irregular, and on cities never seen in training |
| Methods | Dijkstra, A* Euclidean, A* ALT, A* learned (circuity correction) |
| Data | Real road networks of about 6 cities from OpenStreetMap |
| Core cost | Distance (travel time is an extension) |
| Main metrics | Nodes expanded, optimality gap, admissibility violation rate, runtime |
| Duration | 6 weeks from approval |

## 2. Origin of the project

- The topic started from a question to the professor: *how do heuristics guarantee an optimal path?*
- The professor suggested turning this question into a research project.
- A teammate proposed a separate plan on LLM-generated metaheuristics for the TSP. We kept its methodology and its LLM idea (as an extension), but chose the A* direction because it answers the original question.

| | This project | Teammate's TSP plan |
|---|---|---|
| "Heuristic" means | A function h(n) estimating remaining cost in A* | A whole method giving good-but-not-perfect answers (GA, SA, ACO) |
| Problem | Shortest path between two points | Shortest round trip through all cities |
| Difficulty | Solvable exactly; the heuristic makes it faster | NP-hard |
| Optimality | Guaranteed if h is admissible | Not guaranteed |

Kept from the TSP plan: "reproduce, then change one thing", fair budgets, fixed seeds, Wilcoxon/Friedman tests, the weekly plan format, and the LLM-generated heuristic idea.

## 3. Background

A* selects the node with the lowest **f(n) = g(n) + h(n)**:

- **g(n)**: the known cost from the start to node n.
- **h(n)**: the heuristic, an *estimate* of the cost from n to the goal.

| Property | Meaning | Effect |
|---|---|---|
| Admissible | h never overestimates the true remaining cost | A* returns an optimal path |
| Consistent | h(n) ≤ cost(n, m) + h(m) for every edge n → m | A* never re-opens a node |
| Informative | h is close to the true remaining cost | A* expands fewer nodes |

**Key principle:** a heuristic is useful only if it is much cheaper to compute than the search it guides. The exact remaining distance (for example, Dijkstra called at every node) costs as much as solving the problem, so it is useless as a heuristic.

**Why geometric heuristics struggle:**

- **Euclidean distance** is always admissible for distance on road networks, but it is weakly informative in irregular cities (winding roads, dead ends, rivers).
- **Manhattan distance** assumes grid movement. It can overestimate on diagonal roads, which breaks admissibility.
- Heuristics carry hidden assumptions about the environment, and these assumptions do not always transfer between cities.

## 4. Problem statement

A* route planning relies on a heuristic to estimate the remaining cost. Geometric heuristics such as Euclidean distance are admissible on road networks but become weakly informative in cities with irregular, circuitous street layouts, which increases search effort. Learned heuristics can be more informative, but they may overestimate the true cost, cost more to evaluate per node, and may not generalise to cities they were not trained on.

## 5. What we are trying to show

1. **How much** the quality of classical heuristics drops as street layouts become more irregular, measured with real cities and a numeric irregularity score.
2. **Whether** a cheap learned heuristic can close that gap on cities it has never seen.
3. **What it costs**: how often the learned heuristic overestimates, how far from optimal the resulting routes are, and whether its per-call cost cancels the nodes it saves.
4. **When each method fits**: a clear, evidence-based rule for choosing between ALT and a learned heuristic.

**Our contribution** is the evaluation setting (heuristics across a measured range of city irregularity, tested on unseen cities), not a new algorithm. Track B allows this.

It is a valid outcome if ALT wins on static distance. The aim is to measure the trade-off honestly, not to prove the learned heuristic is better.

## 6. Research questions and hypothesis

- **RQ1.** How does the search effort of Euclidean and landmark (ALT) heuristics change as road network irregularity increases?
- **RQ2.** Can a learned heuristic trained on some cities reduce search effort on unseen cities, and how often does it overestimate the true cost?
- **RQ3.** When heuristic evaluation and preprocessing costs are included, which approach is fastest overall?

**Hypothesis.** Euclidean distance degrades steadily as irregularity increases. The learned heuristic expands fewer nodes but sometimes overestimates and costs more per call. On static distance, ALT will probably win. The learned heuristic's advantage should appear when costs or the map change, or when memory is limited.

## 7. Algorithms and models

| Method | Heuristic | Admissible? | Extra cost | Role |
|---|---|---|---|---|
| Dijkstra | None (h = 0) | Yes | None | Optimal reference |
| A* Euclidean | Straight-line distance | Yes | Negligible per call | Classical baseline |
| A* ALT | Landmark lower bounds (triangle inequality) | **Always** | k Dijkstra runs per city; O(kV) memory | Strong admissible baseline |
| A* learned | Straight-line distance × predicted circuity | Not guaranteed | Training once; model prediction per call | Method under study |

### How ALT works

1. Before any search, pick k landmarks and run Dijkstra from each one. Store the true distances.
2. During the search, compute h(n) by table look-up using the triangle inequality.
3. Example: d(L, G) = 10 km and d(L, n) = 4 km. The route L → n → G cannot be shorter than 10 km, so d(n, G) ≥ 6 km. ALT uses h(n) = 6 km and can never overestimate.

ALT is **precomputed**, not trained.

### How the learned heuristic works

1. **Offline (once):** pick many (node, goal) pairs. Run Dijkstra to get the true shortest distance for each pair. This is the **label** (correct answer).
2. **Inputs (features):** straight-line distance, direction of travel, local road density, how winding the roads are near the start and goal.
3. **Model:** a simple regression model (gradient boosting or a small neural network in scikit-learn) that predicts **circuity** = road distance / straight-line distance.
4. **Online (during A\*):** h(n) = straight-line distance × predicted circuity.

The model does not find the path. A* still finds the path; the model only guides it.

The expensive Dijkstra work is **amortised**: paid once before the search, used by many searches later. ALT and the learned heuristic share this principle.

### ALT vs. learned: when each one fits

| Situation | Better choice | Why |
|---|---|---|
| Static costs, map fits in memory | ALT | Always admissible, very informative |
| Costs change often (live traffic, time of day) | Learned may win | ALT's table goes stale |
| Map changes (new roads, growing cities) | Learned may win | ALT must recompute per change |
| Very large map, limited memory | Learned may win | ALT stores k values per node |
| Optimality must be guaranteed | ALT | Learned is not guaranteed admissible |

**Road-closure nuance:** when roads close, true distances only get longer, so ALT's old bounds stay admissible but become less informative.

### Complexity

- Dijkstra: O((V + E) log V) with a binary heap.
- A*: same worst case with a consistent heuristic; far fewer nodes in practice when h is informative.
- ALT preprocessing: O(k (V + E) log V) time and O(kV) memory for k landmarks.
- Overall cost of a query: total time ≈ nodes expanded × cost per heuristic call + preprocessing or training time.

### Why not a graph neural network?

Too heavy to build and debug for our timeline. A simple circuity model is cheaper to evaluate and easier to interpret.

## 8. Cities and data

- **Source:** real drivable road networks from OpenStreetMap, downloaded with OSMnx (about 2–3 km radius per city).
- **Graph model:** weighted directed graph G = (V, E); nodes are intersections, edges are road segments, weights are lengths in metres.
- **Candidate cities:**

| Layout type | Candidates |
|---|---|
| Grid-like | Chicago, Chandigarh, Barcelona (Eixample) |
| Mixed | Singapore |
| Organic | Rome (historic centre), Istanbul (old city), Old Delhi, Cairo, Tokyo |

- **Selection rule:** the final set of about 6 cities is chosen after measuring irregularity, so the cities genuinely span the range, not by reputation.
- **Irregularity measures:**

| Measure | What it shows |
|---|---|
| Circuity (main) | How much longer real routes are than straight lines |
| Orientation entropy | How disordered street directions are |
| Dead-end ratio | Share of intersections that are dead ends |
| Average node degree | Roads meeting at a typical intersection |

- **Known limitation:** OpenStreetMap often lacks speed limits, so OSMnx estimates speeds from road type. Travel-time results would reflect estimates, not real traffic.

## 9. Experimental design and metrics

- **Queries:** 500 random start–goal pairs per city, fixed seeds, same pairs for every method.
- **Generalisation test:** train on a subset of cities, test on unseen cities.
- **Metrics:**
  - Nodes expanded per query
  - Optimality gap = (found cost − optimal cost) / optimal cost × 100%
  - Admissibility violation rate = share of (node, goal) pairs where h > true remaining cost
  - Runtime per query + one-off preprocessing or training time
- **Statistics:** Wilcoxon signed-rank test for pairs; Friedman test for 3+ methods.
- **Headline figure:** nodes expanded and runtime against city circuity, one line per method.
- **Fairness:** same machine for runtimes; seeds published with the code.

## 10. Existing systems we compare with

**Implemented and run in our experiments:**

| System | Why it is included |
|---|---|
| Dijkstra | Gives the true optimal cost for every query |
| A* with Euclidean distance | The standard textbook heuristic |
| A* with ALT (Goldberg and Harrelson, 2005) | The strongest classical admissible heuristic; a fair, hard baseline |

**Compared against in the literature review (not re-implemented):**

| System | What it does | How our project differs |
|---|---|---|
| PHIL (Pándy et al., 2022) | GNN heuristic trained by imitation learning | We use a cheap regression model, not a GNN |
| Learning heuristics for A* (Numeroso et al., 2022) | Learns Dijkstra and a consistent heuristic together | We test transfer across real cities |
| LHA* (Kim and An, 2020) | Learned heuristic + admissible stopping rule, bounded suboptimality | Basis for our optional safeguard extension |
| CEA loss (Futuhi and Sturtevant, 2026) | Training loss that enforces admissibility (Rubik's Cube) | We measure violations on road networks instead |
| UPath (Ananikian et al., 2026) | One heuristic model that generalises across grid maps | We study real road networks, not grids |
| A-CEoH (Bömer et al., 2026) | LLM-evolved heuristics for A* | Basis for our optional LLM extension |
| LLM-A* (Meng et al., 2024) | LLM-generated waypoints guide A* | Different idea: waypoints, not a heuristic function |

**Real-world route planners (context only, verify before citing):** production engines such as OSRM and GraphHopper rely mainly on precomputation techniques like contraction hierarchies, and GraphHopper also offers a landmark (ALT-style) mode. This supports our choice of ALT as a realistic baseline.

## 11. Scope: core, stretch goals and extensions

| Core (committed) | Stretch goals and extensions (only if core is done by week 4) |
|---|---|
| About 6 cities with irregularity scores | More cities; leave-one-city-out evaluation |
| Dijkstra, A* Euclidean, A* ALT, A* learned | Bounded-suboptimality safeguard (LHA*-style) |
| Distance as the edge cost | Travel time as a second edge cost |
| Nodes expanded, optimality gap, violation rate, runtime | City-level irregularity scores as model inputs |
| | **Road-closure test:** delete edges after ALT builds its table; compare stale ALT vs. learned |
| | LLM-generated heuristic (EoH-style) as a fifth method |

**Out of scope:** optimising distance and time together (bi-objective search), graph neural networks, live traffic data.

## 12. Timeline (6 weeks from approval)

| Week | Phase | Main output |
|---|---|---|
| 1 | Literature review; download cities; compute irregularity scores | Final research questions and city set |
| 2 | Implement Dijkstra, A* Euclidean, A* ALT; generate queries | Baseline results |
| 3 | Build training data; train the learned heuristic; integrate into A* | First learned-heuristic results |
| 4 | Generalisation tests on unseen cities; decide on extensions | Comparison runs |
| 5 | Statistical tests; figures | Results tables and plots |
| 6 | Report writing; release code and seeds | Final report |

Adjust to the confirmed submission date.

## 13. Tools

Python in Google Colab: OSMnx, NetworkX (`astar_path` accepts a custom heuristic), scikit-learn, NumPy, pandas, Matplotlib, SciPy. The LLM extension needs an API key and a small budget.

## 14. Research papers

**Found through search:**

1. Futuhi and Sturtevant, *Learning Admissible Heuristics for A\*: Theory and Practice*, ICLR 2026. https://arxiv.org/abs/2509.22626
2. Kim and An, *Learning Heuristic A\*: Efficient Graph Search using Neural Network*, ICRA 2020. https://pubs.kist.re.kr/handle/201004/77932
3. Numeroso, Bacciu, Veličković, *Learning Heuristics for A\**, ICLR 2022 GroundedML Workshop. https://arxiv.org/abs/2204.08938
4. Pándy et al., *Learning Graph Search Heuristics (PHIL)*, 2022. https://arxiv.org/abs/2212.03978
5. Ananikian, Drozdov, Yakovlev, *UPath: Universal Planner Across Topological Heterogeneity for Grid-Based Pathfinding*, 2026. https://arxiv.org/abs/2602.23789
6. Bömer et al., *Algorithmic Prompt-Augmentation for Efficient LLM-Based Heuristic Design for A\* Search*, 2026. https://arxiv.org/abs/2601.19622
7. Phung, Drexler, Lequen, Seipp, *LLM-Evolved Pattern Generators for Optimal Classical Planning*, 2026.
8. Meng et al., *LLM-A\*: Large Language Model Enhanced Incremental Heuristic Search on Path Planning*, 2024. https://arxiv.org/abs/2407.02511

**Cited from memory (check before citing):**

9. Hart, Nilsson, Raphael, *A Formal Basis for the Heuristic Determination of Minimum Cost Paths*, IEEE Trans. Systems Science and Cybernetics, 1968.
10. Goldberg and Harrelson, *Computing the Shortest Path: A\* Search Meets Graph Theory*, SODA 2005.
11. Boeing, *OSMnx: New Methods for Acquiring, Constructing, Analyzing, and Visualizing Complex Street Networks*, Computers, Environment and Urban Systems, 2017.
12. Boeing, *Urban Spatial Order: Street Network Orientation, Configuration, and Entropy*, Applied Network Science, 2019.
13. Liu et al., *Evolution of Heuristics (EoH)*, ICML 2024. https://arxiv.org/abs/2401.02051
14. Derrac et al., *A Practical Tutorial on the Use of Nonparametric Statistical Tests*, Swarm and Evolutionary Computation, 2011. https://doi.org/10.1016/j.swevo.2011.02.002

## 15. Future research scope

Ideas beyond this course project, for the discussion section or a later project:

- **Dynamic costs:** time-dependent travel times from real traffic data, where ALT's precomputed table goes stale.
- **Admissibility by design:** train the circuity model with an admissibility-enforcing loss (CEA-style) and measure the loss in informativeness.
- **Hybrid heuristics:** use ALT for guaranteed bounds and the learned model for search ordering, aiming for bounded suboptimality.
- **Scale:** country-scale networks with millions of nodes, where ALT's O(kV) memory becomes a real limit.
- **Map updates:** growing cities and planned closures (events, construction), tested as repeated edge deletions and additions.
- **Richer models:** graph neural networks or LLM-evolved heuristic code, compared on the same benchmark.
- **Speed-up techniques:** comparison with contraction hierarchies, which production route planners use.
- **Public benchmark:** release the city set, queries and seeds as a reusable benchmark for heuristic generalisation.

## 16. Professor's feedback and key decisions

### Questions sent to the professor (22 Oct 2026)

1. Is the topic suitable for Track B, given that the contribution is mainly the evaluation setting rather than a new algorithm?
2. Is the core scope right for the project's weight and timeline?
3. Is a simple learned model acceptable, or should we focus on LLM-generated heuristics?
4. Is distance as the core cost (travel time as an extension) acceptable?
5. Are there specific papers or methods to include?

**Professor's feedback:** _(fill in when received)_

### Key decisions

| Decision | Reason |
|---|---|
| Track B | Research question on heuristic design and generalisation |
| A* heuristics, not TSP metaheuristics | Answers the original question about optimality guarantees |
| Not India-specific; cities chosen by measured irregularity | "Difficult" must be measurable, not based on reputation |
| Distance as core, travel time as extension | Speed data in OSM is weak |
| ALT kept as a strong baseline | A strong project includes the strongest baseline, even if it wins |
| Circuity-correction model, not a GNN | Cheap, interpretable, feasible for the team |
| Contribution = evaluation setting, not a new algorithm | Track B allows reproducing and evaluating techniques |

## 17a. Experiment 1: real cities (Colab run of 15 Nov 2026)

Six cities (Tokyo, Barcelona, Old Delhi, Chandigarh, Singapore, Rome), 2 km radius, 1,230-3,022 nodes, 500 queries each. Chicago and Istanbul are missing from the run. Dijkstra, Euclidean and ALT were optimal on all 3,000 queries.

| Method | Nodes (% of Dijkstra) | Optimal routes | Mean gap | Nodes where h too high | Time per query |
|---|---|---|---|---|---|
| A* Euclidean | 27.9% | 100% | 0% | 0% | 0.68 ms |
| A* ALT | 13.6% | 100% | 0% | 0% | 0.47 ms |
| A* Learned | 23.4% | 43.6% | 3.35% | 54.9% | 33.2 ms |
| A* Learned-low | 19.4% | 80.9% | 0.24% | 12.9% | 37.1 ms |
| A* Learned (same city) | 23.8% | 46.1% | 2.70% | 54.1% | 22.9 ms |

- H1 supported (Euclidean 22% -> 35% of Dijkstra as circuity rises; rho = 0.77 across cities, p = 0.07; 0.45 across queries).
- H2 supported (learned fewer nodes than Euclidean in 6 of 6 cities; overestimates at 29-85% of nodes, worst in Tokyo and Barcelona).
- H3 supported (ALT fastest; unseen-city learned models 61-84x slower; model evaluation 98% of their time).
- Street-orientation order does not predict difficulty: Tokyo (order 0.07) has the lowest circuity; Chandigarh (order 0.71) has 1.55.

## 17b. Notebook version 2 and Experiment 2 (synthetic, 11 Dec 2026)

Version 2 adds: robust city download (3 tries, missing cities listed), 3 km radius, weighted-A* controls (Constant, Constant-low), and two guaranteed heuristics (ALT+E, ALT-D). Feasible-potential rule: if p(v) - p(u) <= w(u, v) for every edge, h(n) = p(t) - p(n) is consistent; the maximum of such heuristics is consistent.

Experiment 2: 6 synthetic layouts x 3 seeds (42, 43, 44) = 18 networks, 2,243-2,500 nodes, 9,000 queries per method. All guarantee checks passed.

| Method | Nodes (% of Dijkstra) | Optimal routes | Mean gap | Time per query |
|---|---|---|---|---|
| A* ALT | 8.71% | 100% | 0% | 0.17 ms |
| A* ALT+E | 8.52% | 100% | 0% | 0.22 ms |
| A* ALT-D | 8.13% | 100% | 0% | 0.21 ms |
| A* Learned | 15.5% | 32.0% | 1.54% | 4.58 ms |
| A* Constant | 10.5% | 36.1% | 1.12% | 0.14 ms |
| A* Learned-low | 19.3% | 73.3% | 0.29% | 9.66 ms |
| A* Constant-low | 22.2% | 76.9% | 0.07% | 0.21 ms |

- RQ4: Constant beat Learned on nodes in 18 of 18 networks and ran ~33x faster; the model adds little over a constant.
- RQ5: ALT-D fewer nodes than ALT in 14 of 18 networks; -11 to -12% on sparse and river layouts, +2 to 3% on the perfect grid; saving grows with circuity (rho = -0.58, p = 0.011). ALT+E never expanded more nodes than ALT. Not yet faster in time at this graph size.
- Earlier test on a Monaco OSM extract: ALT-D 11.1% vs ALT 16.6% of Dijkstra's nodes.
- ALT-D novelty not fully checked: data-driven landmark selection exists (Goldberg and Werneck 2005); border-set landmarks not seen described.

## 17d. Experiment 3: eight real cities, all ten methods (Colab run, 11 Dec 2026)

Notebook version 2, default settings: 8 cities, 3 km radius, 2,023-6,751 nodes, circuity 1.27-1.51, 500 queries per city (4,000 per method), leave-one-city-out. All guarantee checks passed; constant controls stayed inside their bound (worst 1.25x vs c = 1.44-1.48).

| Method | Nodes (% of Dijkstra) | Optimal routes | Mean gap | Time per query |
|---|---|---|---|---|
| A* Euclidean | 25.1% | 100% | 0% | 0.84 ms |
| A* ALT | 15.7% | 100% | 0% | 0.56 ms |
| A* ALT+E | 11.5% | 100% | 0% | 0.75 ms |
| A* ALT-D | 8.8% | 100% | 0% | 0.70 ms |
| A* Learned | 21.0% | 34.9% | 3.14% | 51.2 ms |
| A* Learned-low | 16.7% | 77.1% | 0.21% | 54.9 ms |
| A* Constant | 11.6% | 36.7% | 1.86% | 0.54 ms |
| A* Constant-low | 19.0% | 80.5% | 0.11% | 0.73 ms |

- RQ1: Euclidean nodes rise with circuity, 20.2% (Tokyo) to 29.8% (Istanbul); rho = 0.93, p = 0.001. Chicago (most grid-like, order 0.87) sits mid-table.
- ALT failed in Singapore: 46.9% of Dijkstra's nodes (worse than Euclidean 24.8%); its bounds averaged 0.48 of true distance. ALT-D 9.6% there.
- RQ5: ALT-D fewer nodes than ALT in 8 of 8 cities (12-31% fewer; 80% in Singapore). ALT+E never worse than ALT. ALT-D 1.3-1.4x ALT's time in 7 cities, faster only in Singapore.
- RQ2/RQ3: Learned beat Euclidean on nodes in 6 of 8 cities; overestimation 30-90% of nodes, falling with circuity (rho = -0.95); 45-115x slower than ALT.
- RQ4: Constant fewer nodes than Learned in 8 of 8 cities, smaller gap in 5, 48-112x faster.

## 17c. Final deliverables (11 Dec 2026)

- Final report (Claude Doc, exportable to PDF): https://claude.ai/artifact/WV4Rr7wQR9TdNJFrPUyMrG
- Submission zip: notebook v2, Final_Report.pdf, results for Experiments 1, 2 (three seeds) and 3.
- Report includes a "Use of AI tools" statement (AI permitted by the course).
- GitHub repo: to be created under the user's own account; no AI collaborator or co-author on commits.
- Still open: team names in the report header and the proposal's team table.


## 17e. Team, documents and repository (11 Dec 2026)

- Team: Srikrishna Vaman and ShriBhakti Vibuthi (implementation and review: coding, running experiments, reviewing code and results); Jerrin Shaji George and Bhuvin Sai (documentation: proposal, report drafts, submission materials).
- Final report reformatted to a formal structure (title block with authors, contents, computational-thinking table, city irregularity table, cross-experiment chart, Section 12 Proposed future work, Team contributions, Use of AI tools, Appendix B with the notebook figures), following the layout of Jerrin's draft report.
- New documents: Project Documentation (all models, heuristic calculations, city choices, design decisions and what was dropped, code walkthrough, glossary) and Future Work Proposal (12-week phase 2: WP1 fair timing, WP2 30-city case study incl. London, Mumbai, New York, WP3 ALT-D+ method, WP4 safe learning with (1 + eps) bound, WP5 travel time and road closures, WP6 optional LLM-generated heuristics, WP7 write-up).
- GitHub repository SrikrishnaVaman/Heuristics_for_InformedSearch: notebooks, script, results of all three experiments, report, proposal, documentation, future-work proposal, this scope file. Commits authored by Srikrishna only; no AI co-author or collaborator.

## 17. Change log

| Date | Change |
|---|---|
| 17 Oct 2026 | Topic refined to Track B learned A* heuristics; research plan drafted |
| 22 Oct 2026 | Proposal emailed to the professor |
| 22 Oct 2026 | Road-closure test added as an extension |
| 22 Oct 2026 | Added: project at a glance, what we are trying to show, existing systems, future research scope, change log |
| 11 Nov 2026 | Final proposal written (objectives O1-O6, hypotheses H1-H3) |
| 15 Nov 2026 | Notebook v1 delivered; real-city run in Colab (6 cities) |
| 17 Nov 2026 | First real-city results recorded (17a); notebook v2 delivered (controls, ALT+E, ALT-D) |
| 11 Dec 2026 | Experiment 2 run (18 synthetic networks); final report and submission package produced (17b, 17c) |
| 11 Dec 2026 | Deadline corrected to 11 Dec, 11:59 pm. Experiment 3 (8 real cities, v2) added to the report (17d); AI-use statement added; repo prepared |
| 11 Dec 2026 | Team contributions added; report formalised; Project Documentation and Future Work Proposal written; repository published on GitHub (17e) |
