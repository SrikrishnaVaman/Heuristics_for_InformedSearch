# Heuristics for Informed Search: A* Across Irregular Road Networks

How well do A* route-planning heuristics work in cities with irregular street layouts, and can a heuristic be made more informative without losing its optimality guarantee?

This repository holds the code, results, report and documentation of a group research project (Track B, Research and Innovation) for **Computational Thinking for AI**, Master of Science in Technology and Design (Artificial Intelligence), Singapore University of Technology and Design, December 2026.

**Team:** Srikrishna Vaman, ShriBhakti Vibuthi, Jerrin Shaji George, Bhuvin Sai

## Documents

| Document | What it is |
|---|---|
| [`report/Final_Report.pdf`](report/Final_Report.pdf) | Final report: problem, model, algorithms, complexity, experiments, results, discussion, future work |
| [`docs/Project_Documentation.pdf`](docs/Project_Documentation.pdf) ([Markdown](docs/Project_Documentation.md)) | Everything done so far: the models, how each heuristic is calculated, why we chose these cities, what we dropped and why, a code walkthrough |
| [`docs/Future_Work_Proposal.pdf`](docs/Future_Work_Proposal.pdf) ([Markdown](docs/Future_Work_Proposal.md)) | Plan for the next phase: what we intend to do and how |
| [`report/Project_Proposal.pdf`](report/Project_Proposal.pdf) | The project proposal |
| [`docs/PROJECT_SCOPE.md`](docs/PROJECT_SCOPE.md) | Running record of decisions, results and changes |

## Main findings

Three experiments: 6 real cities (Experiment 1), 18 synthetic networks (Experiment 2), and 8 real cities with all ten methods (Experiment 3); 16,000 start-goal queries in total.

| Question | Finding |
|---|---|
| Does Euclidean distance degrade in irregular cities? | Yes. Its search effort rose with city circuity: from 20% to 30% of Dijkstra's nodes across 8 cities (Spearman rho = 0.93, p = 0.001). |
| Is ALT (landmarks) better? | Usually. It was the fastest optimal method in 6 of 6 cities (Exp. 1) and 7 of 8 (Exp. 3). In Singapore its landmarks were poor and it expanded more nodes than Euclidean. |
| Does a learned heuristic help on unseen cities? | It expanded fewer nodes than Euclidean in most cities, but it was 45-115 times slower than ALT, overestimated at 29-90% of nodes and found the optimal route in only 35-44% of queries. |
| Is the model better than a single constant? | No. A constant multiplier learned from the same data expanded fewer nodes in 18 of 18 synthetic networks and 8 of 8 real cities, and ran 33-112 times faster. |
| Can a guaranteed heuristic beat ALT? | Yes, on search effort. ALT-D (data-chosen landmarks plus map-edge landmarks) expanded fewer nodes than ALT in 8 of 8 real cities (12-31% fewer; 80% fewer in Singapore) and 14 of 18 synthetic networks, with the same memory and full optimality. It was not yet faster in time, except in Singapore. |

## Repository contents

```
.
├── README.md
├── requirements.txt                       Python packages
├── run_experiment.py                      the notebook as a command-line script
├── notebooks/
│   └── astar_heuristics_experiment_v2.ipynb   the whole experiment, step by step
├── report/
│   ├── Final_Report.pdf
│   └── Project_Proposal.pdf
├── docs/
│   ├── Project_Documentation.pdf / .md
│   ├── Future_Work_Proposal.pdf / .md
│   └── PROJECT_SCOPE.md
└── results/
    ├── experiment1_real_cities/           Exp. 1: 6 real cities (OpenStreetMap), 2 km radius
    ├── experiment2_synthetic_seed42/43/44 Exp. 2: 18 synthetic networks, all ten methods
    └── experiment3_real_cities_v2/        Exp. 3: 8 real cities, 3 km radius, all ten methods
```

Each results folder holds `results_per_query.csv` (one row per query and method), `results_summary.csv` (per network), `city_scores.csv` (irregularity scores and preparation times), `statistical_tests.csv` and the figures.

## Methods compared

| Group | Method | Heuristic h(n) | Optimal? |
|---|---|---|---|
| Baselines | Dijkstra | 0 | Yes |
| | A* Euclidean | straight-line distance | Yes |
| | A* ALT | 8 landmark lower bounds (triangle inequality) | Yes |
| Learned | A* Learned | straight-line x predicted mean circuity | No guarantee |
| | A* Learned-low | straight-line x predicted 5th-percentile circuity | No guarantee |
| | A* Learned (same city) | as Learned, trained on the test city | No guarantee |
| Controls | A* Constant | straight-line x mean training circuity (weighted A*) | Within c x optimal |
| | A* Constant-low | straight-line x 5th-percentile training circuity | Within c x optimal |
| Guaranteed | A* ALT+E | max(ALT, Euclidean) | Yes |
| | A* ALT-D | max(Euclidean, 8 landmarks chosen from data, incl. map-edge sets) | Yes |

The learned models are tested leave-one-city-out: each city is tested with a model trained only on the other cities. The code stops with an error if any guaranteed method returns a non-optimal route or breaks admissibility or consistency.

## How to run

### Option 1: Google Colab (no installation)

1. Open `notebooks/astar_heuristics_experiment_v2.ipynb` in [Google Colab](https://colab.research.google.com/) (File > Upload notebook).
2. Choose *Runtime > Run all*.
3. The last cell downloads `results.zip` with all tables and figures.

### Option 2: on your own computer

Requires Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# controlled synthetic networks, no internet needed (about 2-3 minutes)
python run_experiment.py --data synthetic --seed 42

# real cities from OpenStreetMap (needs internet; downloads 8 cities)
python run_experiment.py --data osm
```

Or open the notebook locally with `pip install notebook` and `jupyter notebook`.

| Option | Default | Meaning |
|---|---|---|
| `--data` | `osm` | `osm` = real cities, `synthetic` = generated networks |
| `--seed` | `42` | fixed seed: same queries, landmarks and models on every run |
| `--radius` | `3000` | area radius in metres around each city centre (osm only) |
| `--queries` | `500` | start-goal pairs per network |
| `--out` | `output` | folder for the result files |

The list of cities is the `CITIES` dictionary near the top of the code. Add or remove cities there.

## Reproducing the report

| Experiment | How it was produced |
|---|---|
| Experiment 1 (6 real cities) | Version 1 of the notebook, run in Colab on 15 Nov 2026 with a 2 km radius. Version 2 computes those six methods the same way: set `RADIUS_M = 2000` and remove Chicago and Istanbul from `CITIES`. |
| Experiment 2 (synthetic) | `--data synthetic` with `--seed 42`, `43` and `44`. |
| Experiment 3 (8 real cities) | Version 2 with its default settings (`--data osm`, 3 km radius), run in Colab on 11 Dec 2026. |

OpenStreetMap data change over time, so real-city numbers can differ slightly from ours.

## Next steps

See [`docs/Future_Work_Proposal.pdf`](docs/Future_Work_Proposal.pdf): fair (lazy) timing, a 30-city case study including London, Mumbai and New York, the ALT-D+ method, learned corrections with a proven bound, travel-time costs and road closures.

## Team contributions

| Team member | Contributions |
|---|---|
| Srikrishna Vaman | Implementation and review: coding of the experiment notebooks, running the real-city experiments, reviewing the code and results |
| ShriBhakti Vibuthi | Implementation and review: coding of the experiment notebooks, reviewing the code and results |
| Jerrin Shaji George | Documentation: project proposal, report drafts and submission materials |
| Bhuvin Sai | Documentation: project proposal, report drafts and submission materials |

## Use of AI tools

We used Claude (Anthropic), an AI assistant, during this project, as the course permits. It helped us to refine the problem statement, find and summarise related work, write and debug the code, run the synthetic experiments, analyse the result files, and draft and edit the report and documentation. The team set the research question, chose which extensions to pursue, ran the real-city experiments in Google Colab, and reviewed the code, the results and the text.
