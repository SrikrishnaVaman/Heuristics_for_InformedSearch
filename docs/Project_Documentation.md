# Project Documentation: A\* Heuristics Across Irregular Road Networks

11 December 2026

Computational Thinking for AI — Group Project, Track B (Research and Innovation) · SUTD MTD in Artificial Intelligence

Team: Srikrishna Vaman, ShriBhakti Vibuthi, Jerrin Shaji George, Bhuvin Sai

## 1. Purpose of this document

This document records everything the team has done on the project up to 11 December 2026, so that any reader can understand the work, check it and continue it. The Final Report presents the findings and the argument. This document explains how the work was built: the models, how each heuristic is calculated, which cities we chose and why, what we changed or dropped along the way, and how to run the code.

| If you want to… | Read |
| --- | --- |
| Understand the project in five minutes | Section 2 |
| See how the project changed over time | Section 3 |
| Learn the theory behind admissible heuristics | Section 4 |
| Know how the road networks are built | Sections 5 and 6 |
| Know how each heuristic is calculated | Section 8 |
| Know why a parameter or idea was dropped | Section 9 |
| See the results | Section 11 |
| Run the code | Section 12 |
| Look up a term | Section 13 |

Companion files in the [GitHub repository](https://github.com/SrikrishnaVaman/Heuristics_for_InformedSearch): `report/Final_Report.pdf` (the final report), `report/Project_Proposal.pdf` (the approved proposal), `docs/Future_Work_Proposal.pdf` (the plan for the next phase), the notebook `notebooks/astar_heuristics_experiment_v2.ipynb` and all result files under `results/`.

## 2. Project summary

**Question.** A\* finds the shortest route only if its heuristic never overestimates the remaining distance, and it finds it fast only if the heuristic is close to that distance. We asked how well common heuristics keep both properties as city street networks become more irregular, and whether a machine-learned heuristic can do better on cities it has never seen.

**What we built.** One Python notebook that downloads real road networks from OpenStreetMap (or generates synthetic ones), runs ten route-planning methods on the same start–goal queries, checks every optimality guarantee on every query, and reports search effort, route quality and time.

**What we ran.**

| Experiment | Networks | Queries per method | Methods |
| --- | --- | --- | --- |
| 1. Real cities, first run | 6 cities, 2 km radius | 3,000 | 6 (baselines and learned) |
| 2. Synthetic networks | 6 layouts × 3 seeds = 18 | 9,000 | All 10 |
| 3. Real cities, all methods | 8 cities, 3 km radius | 4,000 | All 10 |

**What we found.**

- Euclidean distance gets weaker as routes become more circuitous: from 20% to 30% of Dijkstra's search effort across eight cities (Spearman ρ = 0.93).
- ALT, a landmark heuristic, was the fastest method that always finds the optimal route in 13 of the 14 real-city runs.
- The learned heuristic expanded fewer nodes than Euclidean in most unseen cities, but it overestimated at 29–90% of nodes, found the optimal route in only 35–44% of queries, and was 45–115 times slower than ALT.
- A single constant multiplier, learned from the same data, did as well as the learned model or better in every network.
- ALT-D, our own heuristic that stays admissible and consistent by construction, expanded fewer nodes than ALT in all eight real cities and in 14 of 18 synthetic networks, with the same memory.

**Main lesson.** Data is most useful for choosing among heuristics that are already guaranteed to be safe, not for predicting the remaining distance directly.

## 3. How the project evolved

The project grew from one classroom question into three experiments and a new heuristic. Each stage below changed the plan for the next one.

| When | Stage | What happened | Decision it led to |
| --- | --- | --- | --- |
| Early Oct 2026 | The question | We asked the professor how a heuristic can guarantee an optimal path. The professor suggested turning the question into a research project. | Track B (Research and Innovation) on A\* heuristics. |
| Mid Oct 2026 | Choosing the topic | We compared two ideas: learned A\* heuristics, and a teammate's plan on LLM-generated metaheuristics for the travelling salesman problem (ReEvo/EoH). | Keep the A\* topic. Borrow the teammate's method: reproduce known results first, then change one thing; fixed seeds; Wilcoxon and Friedman tests. Keep LLM-generated heuristics as an extension. |
| Mid Oct 2026 | Scope | The first idea focused on Indian cities. | Widen to cities worldwide, chosen by measured irregularity rather than by country. |
| 22 Oct 2026 | Proposal | Proposal sent to the professor: Euclidean, ALT and a learned heuristic on about six cities; distance as the cost. | Travel time, road closures and LLM-generated heuristics listed as extensions. |
| 11 Nov 2026 | Final proposal | Objectives O1–O6 and hypotheses H1–H3 fixed. | Implementation starts. |
| 15 Nov 2026 | Notebook version 1 | Six methods implemented; run in Google Colab on real cities (Experiment 1). Chicago and Istanbul failed to download. | Results recorded. |
| 17 Nov 2026 | Reviewing Experiment 1 | ALT won on effort and time. The learned heuristic beat Euclidean on nodes but was 61–84 times slower than ALT and often not optimal. | Three next steps, in order: (1) complete the city set with download retries; (2) add a constant-multiplier control; (3) design new heuristics that stay admissible and consistent. All three went into notebook version 2. |
| 11 Dec 2026 | Experiment 2 | Version 2 run on 18 synthetic networks (3 seeds). | Extensions tested under control. |
| 11 Dec 2026 | Experiment 3 | Version 2 run in Colab on all 8 cities at a 3 km radius. | Final report, this documentation, the future-work proposal and the GitHub repository. |

## 4. Key concepts

### 4.1 A\* search

A\* explores a graph from a start s towards a goal t. It always expands next the node with the smallest value of

> f(n) = g(n) + h(n)

Here g(n) is the length of the best route found so far from s to n, and h(n) is the heuristic: an estimate of the remaining distance d(n, t). With h = 0, A\* is Dijkstra's algorithm, which expands nodes in every direction. A good h pulls the search towards the goal, so fewer nodes are expanded.

### 4.2 Admissibility and consistency

> Admissible: h(n) ≤ d(n, t) for every node n

> Consistent: h(u) ≤ w(u, v) + h(v) for every road (u, v), and h(t) = 0

An admissible heuristic never overestimates, so A\* returns an optimal route. A consistent heuristic never drops by more than the length of a road; then every node is expanded at most once. Consistency implies admissibility: add the inequality along the shortest route from n to t and the terms telescope to h(n) ≤ d(n, t).

If h overestimates, A\* can stop with a longer route, and an inconsistent h can force a node to be expanded again. Our code counts every re-expansion, so the effort measure stays fair.

### 4.3 Informativeness

Among admissible heuristics, the one closer to d(n, t) expands fewer nodes. We report this as h/true, the mean of h(n) ÷ d(n, t) over all nodes: 1.0 is a perfect heuristic, 0 is Dijkstra.

### 4.4 Weighted A\*

If h(n) ≤ c × d(n, t) for a constant c ≥ 1, A\* returns a route at most c times the optimal length. Multiplying the straight-line distance by a constant c is exactly this. It trades a bounded loss in route quality for fewer expanded nodes. Our "Constant" controls are weighted A\*.

### 4.5 Feasible potentials: one rule for every safe heuristic

A potential p gives a number to each node. It is feasible if, for every road (u, v),

> p(v) − p(u) ≤ w(u, v)

Then h(n) = p(t) − p(n) is consistent, because h(u) − h(v) = p(v) − p(u) ≤ w(u, v), and h(t) = 0. The maximum of several consistent heuristics is also consistent. So we can build new heuristics safely by choosing new feasible potentials: no choice can break optimality.

| Heuristic | Potential used | Why it is feasible |
| --- | --- | --- |
| Euclidean | Position along a compass direction | A road is never shorter than the straight line |
| ALT, "from" bound | p(v) = d(L, v), road distance from landmark L | Triangle inequality: d(L, v) ≤ d(L, u) + w(u, v) |
| ALT, "to" bound | p(v) = −d(v, L), road distance to landmark L | d(u, L) ≤ w(u, v) + d(v, L) |
| Border set (ALT-D) | p(v) = d(S, v), distance from the nearest node of a set S | Same argument as for one landmark |

## 5. The road-network model and the data pipeline

### 5.1 A city as a weighted directed graph

- **Nodes** are intersections, numbered 0 to n − 1, each with a latitude and a longitude.
- **Edges** are drivable road segments in their legal direction of travel. A one-way street gives one edge; a two-way street gives two.
- **Weight** w(u, v) is the segment length in metres, as reported by OSMnx.
- When two roads join the same pair of intersections, only the shortest is kept. Self-loops are removed.
- Only the largest strongly connected component is kept, so every start can reach every goal.

The `City` class stores the graph as two adjacency lists: `adj[u]` holds the roads leaving u and `radj[u]` the roads entering u. The reversed list lets one Dijkstra run compute the distance from every node to a goal. Plain Python lists are used because A\* is one tight loop, and list access is much faster than NetworkX objects inside that loop.

Straight-line distance is the great-circle (haversine) distance with Earth radius R = 6,371,009 m, the same radius OSMnx uses for road lengths. This matters: with a different radius the straight line could be slightly longer than a short straight road, and Euclidean would no longer be admissible.

### 5.2 Real cities

For each city, `osmnx.graph_from_point` downloads the drivable network within a fixed radius of a chosen centre point (2 km in Experiment 1, 3 km in Experiment 3). A download is tried up to three times, 20 seconds apart, because the OpenStreetMap server is sometimes busy. A city that still fails is listed as missing.

### 5.3 Synthetic networks

The generator builds networks whose irregularity we control, so that one factor changes at a time. It also lets the code run without internet.

| Layout | How it is built | Trip circuity (3 seeds) |
| --- | --- | --- |
| A: perfect grid | 50 × 50 grid, 80 m blocks | 1.29 |
| B: grid with gaps | 15% of streets removed, small jitter | 1.32–1.33 |
| C: loose grid | 30% removed, larger jitter | 1.45–1.52 |
| D: organic | Random points joined by a Delaunay triangulation, 40% removed | 1.27–1.29 |
| E: organic, sparse | As D, 55% removed | 1.63–1.73 |
| F: organic with a river | As D, 50% removed, a north–south river crossed by 3 bridges | 1.59–1.62 |

In every layout 8% of streets are one-way, and each road is a little longer than the straight line between its ends, by a random amount that averages about 2%, so no road is shorter than the straight line.

### 5.4 Pipeline

1. **Load** each network and keep its largest strongly connected component.
2. **Score** its irregularity (Section 7).
3. **Prepare**: draw 500 queries; build the ALT tables; select the ALT-D landmarks; compute the local features; sample training rows; train the learned models and compute the constants (Section 8). Each preparation step is timed.
4. **Run** all methods on every query and check every guarantee (Section 10).
5. **Report** tables, statistical tests and figures, and save everything to `results.zip`.

## 6. Cities: which ones and why

We chose cities to cover the whole range from grid-like to organic street layouts, on several continents, with different planning histories and natural barriers. The aim was a spread of irregularity, not a sample of one country. The first idea of studying only Indian cities was dropped for this reason; Old Delhi and Chandigarh remain as two very different Indian layouts.

| City | Why it was chosen | Exp. 1 (2 km) | Exp. 3 (3 km) | Trip circuity, Exp. 3 | Orientation order, Exp. 3 |
| --- | --- | --- | --- | --- | --- |
| Chicago | Classic North American street grid | Download failed | 2,023 nodes | 1.35 | 0.87 |
| Chandigarh | Planned city of large sectors (superblocks) | 2,198 nodes | 4,450 nodes | 1.50 | 0.70 |
| Barcelona | Eixample grid with chamfered blocks next to an old core | 1,905 nodes | 4,096 nodes | 1.34 | 0.27 |
| Singapore | Mixed layout around the river and the bay | 1,230 nodes | 2,634 nodes | 1.48 | 0.06 |
| Rome | Organic historic centre with a river | 1,852 nodes | 4,182 nodes | 1.51 | 0.04 |
| Istanbul | Organic old city divided by water | Download failed | 4,596 nodes | 1.51 | 0.04 |
| Old Delhi | Dense organic network with many dead ends | 1,929 nodes | 3,949 nodes | 1.44 | 0.10 |
| Tokyo | Organic residential area with irregular streets | 3,022 nodes | 6,751 nodes | 1.27 | 0.03 |

**Centre points.** Each area is a circle around a fixed latitude and longitude set in the `CITIES` dictionary of the notebook, for example Chicago (41.8819, −87.6278) and Tokyo (35.6614, 139.6680).

**Why the radius changed from 2 km to 3 km.** The first run used 2 km to keep the Colab run short. A 2 km circle cuts off distant barriers such as rivers and highways, which matter for circuity. Version 2 uses 3 km: the networks are about twice as large and the trips more realistic.

**Why Chicago and Istanbul were missing from Experiment 1.** Their downloads failed in the first run, and version 1 had no retry. Version 2 retries each download three times; Experiment 3 has all eight cities.

**What surprised us.** Orientation order did not predict difficulty. Chandigarh's streets are highly ordered (0.70), yet its trips are among the most circuitous, because its superblocks force detours. Tokyo has the least ordered streets but the straightest trips. This is why trip circuity became our main irregularity measure (Section 7).

**Cities for later.** Larger and more varied cities, such as London, Mumbai and New York, are part of the future-work plan (`docs/Future_Work_Proposal.pdf`).

## 7. Irregularity measures

Trip circuity is the main measure because it describes exactly what a straight-line heuristic misses. The other three are standard street-network measures \[Boeing 2019\] and are reported for context.

| Measure | How it is calculated | Grid-like city | Organic city |
| --- | --- | --- | --- |
| Trip circuity (main) | Mean of (optimal route length ÷ straight-line length) over the 500 test queries | Low (about 1.3) | High (1.5 and above) |
| Orientation entropy H | Each street's compass bearing, counted in both directions, sorted into 36 bins of 10°; H = −Σ p × ln p | ln 4 ≈ 1.39 for a perfect grid | Up to ln 36 ≈ 3.58 |
| Orientation order | 1 − ((H − H\_grid) ÷ (H\_max − H\_grid))², with H\_grid = ln 4 and H\_max = ln 36 | Near 1 | Near 0 |
| Dead-end ratio | Share of intersections where only one street ends | Low | Higher |
| Average degree | Mean number of streets meeting at an intersection | About 4 | Lower |

**Dominant street direction.** The code also finds each city's main street direction θ by averaging the street bearings modulo 90° (the angle of the mean of e^(4i × bearing), divided by 4). The learned heuristic uses it in its grid factor (Section 8.4).

**Why circuity and not orientation.** In our data orientation order did not track search difficulty (Section 6). Circuity did: across the eight cities of Experiment 3, the nodes expanded by Euclidean A\* rose with circuity with Spearman ρ = 0.93 (p = 0.001).

## 8. The ten methods and how each heuristic is calculated

All ten methods share one A\* function and differ only in the heuristic array h they receive. So every difference in the results comes from the heuristic.

| Group | Method | h(n) | Preparation | Guarantee |
| --- | --- | --- | --- | --- |
| Baselines | Dijkstra | 0 | None | Optimal |
|  | A\* Euclidean | Straight-line distance | None | Optimal |
|  | A\* ALT | Best of 8 landmark lower bounds | 17 Dijkstra runs | Optimal |
| Learned | A\* Learned | Straight line × predicted mean circuity | Local features + model | None |
|  | A\* Learned-low | Straight line × predicted 5th-percentile circuity | Local features + model | None |
|  | A\* Learned (same city) | As Learned, trained on the test city | Local features + model | None |
| Controls | A\* Constant | Straight line × mean training circuity c | One number | Route ≤ c × optimal |
|  | A\* Constant-low | Straight line × 5th-percentile training circuity | One number | Route ≤ c × optimal |
| Guaranteed | A\* ALT+E | max(ALT, Euclidean) | As ALT | Optimal |
|  | A\* ALT-D | max(Euclidean, 8 landmarks chosen from data) | 65 Dijkstra runs + scoring | Optimal |

### 8.1 Dijkstra

h(n) = 0 for every node. It always finds the optimal route and gives the reference node count: every other method's effort is reported as a percentage of Dijkstra's on the same query.

### 8.2 A\* Euclidean

h(n) = great-circle distance from n to t (haversine formula). No preparation. Admissible and consistent because no road is shorter than the straight line.

### 8.3 A\* ALT (A\*, Landmarks, Triangle inequality)

**Preparation.** Choose k = 8 landmarks by farthest-point selection: start from the node farthest from a random node, then repeatedly add the node farthest (by road) from all landmarks chosen so far. For each landmark L, run Dijkstra twice and store d(L, v) and d(v, L) for every node v: two tables of k × n numbers.

**Calculation.** For each landmark, the triangle inequality gives two lower bounds on d(n, t); h(n) is the largest bound over all landmarks, and never below 0:

> h\_ALT(n) = max(0, max over L of \[d(L, t) − d(L, n)\], max over L of \[d(n, L) − d(t, L)\])

**Worked example.** A landmark lies behind the goal. The road distance from the landmark to the goal is d(L, t) = 5,000 m, and to the current node it is d(L, n) = 3,800 m. Any route from L to t through n is at least 5,000 m, so d(n, t) ≥ 5,000 − 3,800 = 1,200 m. The bound comes from true distances, so it can never be too high.

### 8.4 A\* Learned (circuity correction)

**Idea.** Predict how much longer the road route is than the straight line, and stretch the straight line by that factor:

> h\_learned(n) = straight(n, t) × max(1, ĉ(n, t)), where circuity c(n, t) = d(n, t) ÷ straight(n, t)

The prediction is never allowed below 1, because no route is shorter than the straight line.

**Features.** Eight cheap, local numbers per pair (n, t):

| Feature | Meaning |
| --- | --- |
| `straight_m` | Straight-line distance from n to t, in metres |
| `grid_factor` | \|cos φ\| + \|sin φ\|, where φ is the trip direction relative to the city's main street direction θ: 1.0 along the grid, up to 1.41 on the diagonal |
| `lc_n`, `lc_t` | Local circuity around n and around t: mean of road ÷ straight distance to every node within 400 m by road (pairs closer than 80 m in a straight line are skipped as noisy) |
| `dens_n`, `dens_t` | Number of intersections within 400 m by road of n and of t |
| `deg_n`, `deg_t` | Number of streets meeting at n and at t |

**Training data.** In each training city, 40 goals are drawn (never goals used by test queries). For each goal, one reverse Dijkstra run gives the true distance from every node; 400 nodes more than 100 m away are sampled, and their true circuity is the label. That is 16,000 rows per city.

**Model.** scikit-learn `HistGradientBoostingRegressor` with up to 200 boosting iterations (early stopping may use fewer). "Learned" minimises squared error, so it predicts the mean circuity; about half of its predictions are too high by design.

**Leave-one-city-out.** The model used on city X is trained only on the other cities. X is never seen in training.

### 8.5 A\* Learned-low

The same model with quantile loss at the 5th percentile. It predicts a deliberately low circuity, so it overestimates much less often.

### 8.6 A\* Learned (same city)

The same model trained on other trips inside the test city. It is a reference: if this model is not better than the unseen-city one, the problem is the features, not the transfer between cities.

### 8.7 A\* Constant and A\* Constant-low (controls)

h(n) = c × straight(n, t), where c is one number from the same training rows the model saw: the mean circuity (Constant; c = 1.44–1.48 in Experiment 3) or its 5th percentile (Constant-low; c = 1.13–1.14). No features, no model. If the learned model cannot beat this, it has learned little more than a scale factor. Because h ≤ c × straight ≤ c × d(n, t), the route found is never longer than c × optimal; the code checks this on every query.

### 8.8 A\* ALT+E

h(n) = max(h\_ALT(n), h\_Euclidean(n)). ALT is weak for nodes between landmarks, where Euclidean can be stronger; the maximum keeps the best of both. Both are consistent, so the maximum is consistent. No extra memory.

### 8.9 A\* ALT-D (data-driven landmarks)

ALT-D keeps ALT's memory (8 landmark tables) but lets data choose the landmarks:

1. **Candidate pool.** 24 point landmarks by farthest-point selection, plus 8 border sets. A border set is the 3% of nodes farthest out in one of eight compass directions; its potential is the road distance from that edge of the map.
2. **Scoring.** Draw 2,000 random node pairs (a, b). For each candidate, compute the lower bound it gives on d(a, b).
3. **Greedy choice.** Start from the Euclidean bound. Add the candidate that raises the mean bound over the 2,000 pairs the most. Repeat until 8 are chosen.
4. **Heuristic.** h(n) = max(Euclidean, bounds of the 8 chosen landmarks).

Every candidate is a feasible potential (Section 4.5), so ALT-D is admissible and consistent whatever the data chooses. In Experiment 3 it kept 1–5 border sets in each city.

## 9. Design decisions: what we kept, what we dropped, and why

Every choice below was made to keep the comparison fair, the guarantees checkable, or the project feasible in one term. Items marked *deferred* are in the future-work plan.

### 9.1 Problem and scope

| Decision | Alternatives considered | Why |
| --- | --- | --- |
| Cost = road length in metres | Travel time | OpenStreetMap speed data are incomplete in many cities, so travel times would be guesses. Travel time also makes the straight-line heuristic much weaker, because it must be divided by the top speed to stay admissible. *Deferred.* |
| Cities chosen by measured irregularity, worldwide | Indian cities only | The research question is about irregularity, so we needed a spread from grid to organic. |
| City areas of 2 km, then 3 km radius | Whole cities | Small areas keep each run within minutes in Colab and fit landmark tables easily in memory. Larger networks are *deferred*. |
| Synthetic networks added | Real cities only | They change one factor at a time (gaps, jitter, a river) and run without internet. |
| Road closures | Delete roads after ALT builds its tables | Needs its own experiment design. *Deferred.* |
| LLM-generated heuristics (EoH style) | Proposed as an extension | Time; and feasible potentials gave a cheaper route to new heuristics with guarantees. *Deferred.* |

### 9.2 Heuristics

| Decision | Alternatives considered | Why |
| --- | --- | --- |
| Euclidean (great-circle) as the geometric baseline | Manhattan, Chebyshev | Manhattan distance can be longer than a diagonal street, so it can overestimate and lose optimality on non-grid networks. Chebyshev is admissible but never larger than Euclidean, so it is always less informed. |
| ALT with k = 8 landmarks | More landmarks | A small, standard number. Memory grows as 2kn. ALT-D uses the same 8, so the comparison is fair. |
| Farthest-point landmark selection | Random or planar selection | Simple and effective; landmarks behind the goal give tight bounds. ALT-D tests a data-driven alternative. |
| Learned model predicts circuity, not distance | Predict d(n, t) directly | The straight line stays the backbone; the ratio is at least 1, easy to clamp, and comparable between cities of different sizes. |
| Gradient-boosted trees | Graph neural network, small neural network | Trains in seconds on a CPU, needs no graph-specific architecture, and is easy to inspect. A GNN is *deferred*. |
| Only local features (400 m) | City-level or route-level features | Local features are cheap to compute per node. City-level features were dropped: under leave-one-city-out each model sees only five or seven training cities, so a city-level feature takes too few values to learn from. Route-level features would cost as much as the search itself. |
| 5th percentile for the cautious model | Other percentiles | Low enough to overestimate rarely, still above 1. Only one value was tested. |
| Constant controls added after Experiment 1 | No control | Without them we could not tell whether the model learned anything beyond "stretch the straight line". |
| New heuristics built from feasible potentials | Train a model with an admissibility penalty | Feasible potentials guarantee optimality by construction, with no risk from data. |

### 9.3 Implementation and evaluation

| Decision | Alternatives considered | Why |
| --- | --- | --- |
| Our own A\* function | NetworkX `astar_path` | `astar_path` returns only the path. We need nodes expanded and re-expansions, and a heuristic computed for all nodes at once. NetworkX is still used to build the graph and find the strongly connected component. |
| Heuristic computed for all nodes per query (vectorised NumPy) | Lazy evaluation, node by node | Much faster in Python. It favours the learned model and penalises the extra Euclidean bound of ALT+E and ALT-D; lazy evaluation is *deferred*. |
| Leave-one-city-out | Train and test on the same cities | The research question is transfer to unseen cities. |
| Queries at least 500 m apart | All pairs | Very short trips are trivial for every method and add noise. |
| Training pairs at least 100 m apart; local pairs at least 80 m | All pairs | Very short pairs give unstable circuity ratios. |
| Wilcoxon signed-rank and Friedman tests | t-tests | Results are paired by query and not normally distributed. |
| 1 cm tolerance in the checks | Exact equality | Floating-point sums differ in the last digits. |
| Fixed seed 42 (plus 43 and 44 for synthetic) | Random seeds | The same queries, landmarks and models on every run. |

## 10. Experiments and metrics

### 10.1 The three experiments

|  | Experiment 1 | Experiment 2 | Experiment 3 |
| --- | --- | --- | --- |
| Networks | 6 real cities, 2 km radius | 18 synthetic (6 layouts × seeds 42, 43, 44) | 8 real cities, 3 km radius |
| Size | 1,230–3,022 nodes | 2,243–2,500 nodes | 2,023–6,751 nodes |
| Trip circuity | 1.34–1.67 | 1.27–1.73 | 1.27–1.51 |
| Queries | 500 per network, 3,000 per method | 500 per network, 9,000 per method | 500 per network, 4,000 per method |
| Methods | Dijkstra, Euclidean, ALT, three learned | All ten | All ten |
| Training | Leave-one-city-out over 6 cities | Leave-one-network-out within each seed | Leave-one-city-out over 8 cities |
| Notebook | Version 1 (15 Nov 2026) | Version 2 | Version 2 |
| Where it ran | Google Colab | 2-core cloud Linux machine | Google Colab |
| Result folder | `results/experiment1_real_cities/` | `results/experiment2_synthetic_seed42/` (and 43, 44) | `results/experiment3_real_cities_v2/` |

**Queries.** For each network, 500 (start, goal) pairs are drawn with a fixed seed (42 + network index), with start ≠ goal and at least 500 m apart in a straight line. Every method runs on exactly the same queries, so results are paired.

### 10.2 Metrics

| Metric | Definition |
| --- | --- |
| Nodes expanded | Nodes taken from the queue and processed, re-expansions included; also as % of Dijkstra's count on the same query |
| Optimal routes | Share of queries where the route has the optimal length (within 1 cm) |
| Gap | (found length − optimal length) ÷ optimal length × 100% |
| Admissibility violations | Share of nodes n where h(n) > d(n, t) + 1 cm, using the exact d(n, t) from one reverse Dijkstra per query |
| Consistency violations | Share of roads (u, v) where h(u) > w(u, v) + h(v) + 1 cm |
| h / true | Mean of h(n) ÷ d(n, t): how close the heuristic is to the truth |
| Time per query | Heuristic time + search time, median over queries |
| Preparation | One-off time for ALT tables, ALT-D selection or local features; ALT table size in MB |

### 10.3 Statistics

Results are paired by query, and effort is not normally distributed. We use the Friedman test across methods and the Wilcoxon signed-rank test for pairs of methods, at α = 0.05, and Spearman's rank correlation between city circuity and effort.

### 10.4 Built-in checks

The notebook stops with an error if any of these fail on any query:

- Dijkstra, Euclidean, ALT, ALT+E or ALT-D returns a route longer than optimal, or has a single admissibility or consistency violation.
- A constant-multiplier control returns a route longer than c × optimal.

All three experiments passed every check.

## 11. Results so far

Overall, ALT-D expanded the fewest nodes of any optimal method in both experiments where it ran; ALT was usually the fastest; the learned heuristic was never the best choice. Full figures and tests are in the Final Report, Section 9.

**Nodes expanded as % of Dijkstra (mean over all queries; lower is better)**, with route quality and time from Experiment 3:

| Method | Exp. 1 | Exp. 2 | Exp. 3 | Optimal routes, Exp. 3 | Time per query, Exp. 3 |
| --- | --- | --- | --- | --- | --- |
| Dijkstra | 100% | 100% | 100% | 100% | 2.17 ms |
| A\* Euclidean | 27.9% | 28.9% | 25.1% | 100% | 0.84 ms |
| A\* ALT | 13.6% | 8.7% | 15.7% | 100% | 0.56 ms |
| A\* ALT+E | not run | 8.5% | 11.5% | 100% | 0.75 ms |
| A\* ALT-D | not run | 8.1% | 8.8% | 100% | 0.70 ms |
| A\* Learned | 23.4% | 15.5% | 21.0% | 34.9% | 51.2 ms |
| A\* Learned-low | 19.4% | 19.3% | 16.7% | 77.1% | 54.9 ms |
| A\* Learned (same city) | 23.8% | 14.6% | 21.3% | 38.9% | 24.9 ms |
| A\* Constant | not run | 10.5% | 11.6% | 36.7% | 0.54 ms |
| A\* Constant-low | not run | 22.2% | 19.0% | 80.5% | 0.73 ms |

### 11.1 Findings by research question

| Question | Finding | Verdict |
| --- | --- | --- |
| RQ1: does Euclidean degrade with irregularity? | Its share of Dijkstra's nodes rose with circuity: ρ = 0.77 over 6 cities (p = 0.07) and ρ = 0.93 over 8 cities (p = 0.001) | Supported |
| RQ2: does a learned heuristic help on unseen cities? | Fewer nodes than Euclidean in 12 of 14 city runs, but too high at 29–90% of nodes; worst route 122% too long | Supported for nodes, at a large cost in optimality |
| RQ3: which is fastest overall? | ALT in 13 of 14 real-city runs; ALT-D in Singapore. Learned 45–115 times slower than ALT | ALT |
| RQ4: does the model beat a constant? | The constant used fewer nodes in 18 of 18 synthetic networks and 8 of 8 cities, and ran 33–112 times faster | No |
| RQ5: can a guaranteed heuristic beat ALT? | ALT-D used fewer nodes than ALT in 14 of 18 synthetic networks and 8 of 8 cities (80% fewer in Singapore, where ALT's landmarks failed) | Yes for nodes; not yet for time |

### 11.2 Notable observations

- **ALT can fail.** In Singapore (Experiment 3) ALT's bounds averaged only 0.48 of the true distance, and it expanded more nodes than Euclidean. ALT+E and ALT-D, which never fall below Euclidean, avoided this.
- **The learned model overestimates most where routes are straightest.** Trained on more circuitous cities, it stretched the straight line too far in Tokyo and Barcelona (overestimation fell with circuity, ρ = −0.95).
- **Same-city training did not fix it.** The same-city model was not clearly better, which points to the local features, not to the transfer between cities.
- **Time follows heuristic cost.** Model prediction took about 98% of the learned heuristic's query time; no saving in search can repay that at this network size.

## 12. Code walkthrough and how to reproduce

### 12.1 Repository layout

```
Heuristics_for_InformedSearch/
├── README.md                      overview, findings, how to run
├── requirements.txt               Python packages
├── run_experiment.py              the notebook as a command-line script
├── notebooks/
│   └── astar_heuristics_experiment_v2.ipynb
├── report/
│   ├── Final_Report.pdf
│   └── Project_Proposal.pdf
├── docs/
│   ├── Project_Documentation.pdf  this document
│   ├── Future_Work_Proposal.pdf
│   └── PROJECT_SCOPE.md           running record of decisions
└── results/
    ├── experiment1_real_cities/
    ├── experiment2_synthetic_seed42/  (and seed43, seed44)
    └── experiment3_real_cities_v2/
```

Version 2 of the notebook supersedes version 1: it computes the six original methods the same way and can repeat Experiment 1's setting (Section 12.4).

### 12.2 The notebook, section by section

| Notebook section | What it does | Key functions and variables |
| --- | --- | --- |
| 1. Settings | All parameters in one cell | `DATA_SOURCE`, `RADIUS_M`, `N_QUERIES`, `MIN_TRIP_M`, `K_LANDMARKS`, `SEED`, `CITIES` |
| 2. Computational model | Builds each network as a `City` | `City.adj`, `City.radj` (adjacency lists of `(node, length)`), `City.lat`, `City.lon` (radians), `great_circle()`, `load_osm_city()`, `make_synthetic_city()` |
| 3. Irregularity scores | Entropy, order, dead ends, degree, main direction θ | `irregularity_scores()` |
| 4. Search algorithms | One A\* for all methods; multi-source Dijkstra | `astar(adj, s, t, h)` returns (cost, nodes expanded); `dijkstra_all(adj, sources)` |
| 5. Heuristics | Every heuristic for all nodes at once | `h_euclid`, `h_alt`, `h_learned`, `h_constant`, `h_alt_e`, `h_altd`; `farthest_points()`, `landmark_bound()`, `local_features()`, `pair_features()`, `altd_preprocess()` |
| 6. Preparation | Queries, ALT tables, ALT-D choice, features, models, constants; each step timed | `make_queries()`, `training_rows()`, `fit_model()` |
| 7. Run | Every method on every query, with the guarantee checks | per-query rows collected in a table |
| 8. Results | Summaries, statistical tests, four figures | `results_summary.csv`, `statistical_tests.csv`, `fig1`–`fig4` |
| 9–10. Reading and saving | What to look at; save `results.zip` | — |

**Inside `astar()`.** `g[v]` holds the best known distance from the start to v. `pq` is a binary heap of `(f, g, node)` entries; `heappop` returns the entry with the lowest f = g + h. When a node is popped with a g larger than `g[node]`, the entry is outdated and skipped. Each processed node adds 1 to `expanded`. If a better g is found for a node that was already processed (possible only with an inconsistent h), the node is pushed again and counted again when re-expanded.

### 12.3 Result files

| File | Contents |
| --- | --- |
| `results_per_query.csv` | One row per query and method: route cost, optimal cost, gap, nodes expanded, violations, h/true, times |
| `results_summary.csv` | Means and medians per network and method |
| `results_overall.csv` | The same over all networks (version 2) |
| `city_scores.csv` | Irregularity measures, preparation times, ALT table size, ALT-D picks, constants |
| `statistical_tests.csv` | Friedman and Wilcoxon p-values per network |
| `fig1`–`fig4` (`.png`) | Effort and time; violations and gap; model against constant; guaranteed heuristics |

### 12.4 How to reproduce

**Google Colab (no installation).** Open `notebooks/astar_heuristics_experiment_v2.ipynb` in Colab and choose *Runtime > Run all*. The first cell installs OSMnx. The last cell saves `results.zip`.

**On your own computer (Python 3.10 or newer).**

```
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run_experiment.py --data synthetic --seed 42   # Experiment 2, no internet needed
python run_experiment.py --data osm                   # Experiment 3, downloads 8 cities
```

| To repeat | Setting |
| --- | --- |
| Experiment 1 | `DATA_SOURCE = "osm"`, `RADIUS_M = 2000`, remove Chicago and Istanbul from `CITIES` |
| Experiment 2 | `DATA_SOURCE = "synthetic"` with `SEED = 42`, `43` and `44` |
| Experiment 3 | The defaults: `DATA_SOURCE = "osm"`, `RADIUS_M = 3000` |

OpenStreetMap data change over time, so real-city numbers can differ slightly from ours.

## 13. Glossary

| Term | Meaning |
| --- | --- |
| A\* | Best-first search that expands the node with the lowest g + h |
| Admissible | A heuristic that never overestimates the remaining distance |
| ALT | A\*, Landmarks, Triangle inequality: lower bounds from precomputed distances to and from a few landmark nodes |
| ALT+E | max(ALT, Euclidean) |
| ALT-D | ALT with 8 landmarks chosen from data, including border sets, combined with Euclidean |
| Border set | The 3% of nodes farthest out in one compass direction, used as one landmark |
| Circuity | Road distance ÷ straight-line distance; 1.0 means the road is straight |
| Consistent | A heuristic that drops by no more than the road length along any road; implies admissible |
| Dijkstra's algorithm | Shortest-path search with h = 0 |
| Feasible potential | A node function p with p(v) − p(u) ≤ w(u, v) for every road; p(t) − p(n) is a consistent heuristic |
| Gap | How much longer the route found is than the optimal route, in % |
| h / true | Mean ratio of the heuristic to the true remaining distance |
| Heuristic | An estimate h(n) of the remaining distance from n to the goal |
| Landmark | A node (or set of nodes) whose distances to and from every node are precomputed |
| Leave-one-city-out | Testing on one city with a model trained only on the others |
| Nodes expanded | Nodes taken from the priority queue and processed: the measure of search effort |
| OSMnx | Python library that downloads and models OpenStreetMap street networks |
| Orientation order | 0–1 score of how grid-like a city's street directions are |
| Quantile loss | A training loss that makes a model predict a chosen percentile instead of the mean |
| Strongly connected component | A part of a directed graph where every node can reach every other node |
| Weighted A\* | A\* with an inflated heuristic; the route is at most c times optimal |

**Main references.** Hart, Nilsson and Raphael (1968), the A\* paper; Goldberg and Harrelson (2005), ALT; Boeing (2017, 2019), OSMnx and street-network orientation; Kim and An (2020), Learning Heuristic A\*. The full list is in the Final Report.

## 14. Team contributions and use of AI

| Team member | Area | Contributions |
| --- | --- | --- |
| Srikrishna Vaman | Implementation and review | Coding of the experiment notebooks, running the real-city experiments in Google Colab, and reviewing the code and the results |
| ShriBhakti Vibuthi | Implementation and review | Coding of the experiment notebooks and reviewing the code and the results |
| Jerrin Shaji George | Documentation | Project proposal, report drafts and the other materials required for submission |
| Bhuvin Sai | Documentation | Project proposal, report drafts and the other materials required for submission |

**Use of AI tools.** We used Claude (Anthropic), an AI assistant, during this project, as the course permits. It helped us to refine the problem statement, find and summarise related work, write and debug the Python notebook, run the synthetic experiments (Experiment 2), analyse the result files, and draft and edit the report and this documentation. The team set the research question, chose which extensions to pursue, ran the real-city experiments (Experiments 1 and 3) in Google Colab, and reviewed the code, the results and the text. Every number here comes from the result files in the repository.
