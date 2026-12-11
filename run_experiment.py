"""
A* heuristics across irregular road networks: command-line version of
notebooks/astar_heuristics_experiment_v2.ipynb (same code, same results).

Examples
    python run_experiment.py --data synthetic --seed 42
    python run_experiment.py --data osm               # real cities, needs internet
    python run_experiment.py --data synthetic --queries 50 --out quick_test

All result files (CSV tables, PNG figures, results.zip) are written to --out.
"""
import argparse, os, warnings

parser = argparse.ArgumentParser(description="Compare A* heuristics on road networks.")
parser.add_argument("--data", choices=["osm", "synthetic"], default="osm",
                    help="osm = real cities from OpenStreetMap (needs internet); synthetic = generated networks")
parser.add_argument("--seed", type=int, default=42, help="random seed for queries, landmarks and models")
parser.add_argument("--radius", type=int, default=3000, help="radius of each city area in metres (osm only)")
parser.add_argument("--queries", type=int, default=500, help="start-goal pairs per network")
parser.add_argument("--out", default="output", help="folder for the result files")
ARGS = parser.parse_args()

os.makedirs(ARGS.out, exist_ok=True)
os.chdir(ARGS.out)

import matplotlib
matplotlib.use("Agg")                     # save figures to files, no window
warnings.filterwarnings("ignore", message=".*non-interactive.*")

# !pip -q install osmnx

import math, time, heapq, random, zipfile
import numpy as np
import pandas as pd
import networkx as nx
import matplotlib.pyplot as plt
from scipy import stats
from scipy.spatial import Delaunay
from sklearn.ensemble import HistGradientBoostingRegressor

DATA_SOURCE = ARGS.data   # "osm" = real cities, "synthetic" = generated test networks
RADIUS_M    = ARGS.radius   # radius of the area downloaded around each city centre (metres)
N_QUERIES   = ARGS.queries   # start-goal pairs per city
MIN_TRIP_M  = 500          # ignore trips shorter than this (straight-line metres)
K_LANDMARKS = 8            # number of landmarks kept in memory (ALT and ALT-D use the same number)
SEED        = ARGS.seed   # fixed seed -> the same queries every run (reproducible)

# Training data for the learned heuristic
N_TRAIN_GOALS      = 40    # goals sampled per training city
N_TRAIN_PER_GOAL   = 400   # nodes sampled per goal
LOCAL_RADIUS_M     = 400   # neighbourhood size for the local features
LOW_QUANTILE       = 0.05  # the "cautious" versions use the 5th percentile of circuity

# ALT-D: candidates that the data-driven selection can choose from
POOL_POINTS    = 24        # point landmarks in the candidate pool
POOL_BORDERS   = 8         # border-set landmarks in the candidate pool (one per compass direction)
N_SAMPLE_PAIRS = 2000      # random node pairs used to score the candidates

# Candidate cities: name -> (latitude, longitude) of the area centre
CITIES = {
    "Chicago":    (41.8819, -87.6278),   # grid-like
    "Chandigarh": (30.7412,  76.7847),   # planned sectors
    "Barcelona":  (41.3915,   2.1650),   # Eixample grid
    "Singapore":  ( 1.3040, 103.8520),   # mixed
    "Rome":       (41.8986,  12.4769),   # organic historic centre
    "Istanbul":   (41.0107,  28.9680),   # organic old city, water barrier
    "Old Delhi":  (28.6506,  77.2303),   # organic
    "Tokyo":      (35.6614, 139.6680),   # organic residential
}

R_EARTH = 6371009.0        # metres; the same Earth radius OSMnx uses for edge lengths
TOL     = 0.01             # 1 cm tolerance when we compare floating-point distances

class City:
    """One road network, stored as arrays and adjacency lists."""

    def __init__(self, name, G):
        # G: NetworkX directed graph. Node attributes x = longitude, y = latitude.
        #    Edge attribute "length" = metres.
        # Keep the largest strongly connected component, so every query has a route.
        keep = max(nx.strongly_connected_components(G), key=len)
        ids = sorted(keep)                         # original node ids
        index = {node: i for i, node in enumerate(ids)}   # original id -> 0..n-1

        self.name = name
        self.n = len(ids)
        self.lat = np.radians([G.nodes[v]["y"] for v in ids])   # radians
        self.lon = np.radians([G.nodes[v]["x"] for v in ids])

        # best[(u, v)] = shortest road from u to v (drops self-loops and parallel roads)
        best = {}
        for u, v, data in G.edges(data=True):
            if u in index and v in index and u != v:
                key = (index[u], index[v])
                w = float(data["length"])
                if w < best.get(key, float("inf")):
                    best[key] = w

        self.adj  = [[] for _ in range(self.n)]
        self.radj = [[] for _ in range(self.n)]
        for (u, v), w in best.items():
            self.adj[u].append((v, w))
            self.radj[v].append((u, w))

        # The same edges as three arrays (used for fast vectorised checks)
        self.eu = np.array([u for (u, v) in best], dtype=int)
        self.ev = np.array([v for (u, v) in best], dtype=int)
        self.ew = np.array(list(best.values()))


def great_circle(lat1, lon1, lat2, lon2):
    """Straight-line distance in metres on the Earth's surface (haversine formula). Works on arrays."""
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * R_EARTH * np.arcsin(np.sqrt(a))


def straight_to(city, t):
    """Straight-line distance from EVERY node to node t."""
    return great_circle(city.lat, city.lon, city.lat[t], city.lon[t])

def load_osm_city(name, lat, lon, tries=3):
    import osmnx as ox
    for attempt in range(1, tries + 1):
        try:
            G = ox.graph_from_point((lat, lon), dist=RADIUS_M, network_type="drive")
            return City(name, G)
        except Exception as err:
            print(f"  {name}: attempt {attempt} of {tries} failed ({type(err).__name__}: {err})")
            time.sleep(20)                              # wait, then try again
    return None


def make_synthetic_city(name, kind, size=50, spacing=80.0, drop=0.0, jitter=0.0,
                        river=False, oneway=0.08, seed=0):
    """Build a test road network.
    kind    "grid"    -> street grid (size x size intersections)
            "organic" -> random intersections joined by a Delaunay triangulation
    drop    fraction of streets removed (creates detours and dead ends)
    jitter  random shift of grid intersections, as a fraction of the spacing
    river   remove streets that cross a north-south line, except at 3 bridges
    oneway  fraction of streets that are one-way
    """
    rng = np.random.default_rng(seed)
    if kind == "grid":
        xs, ys = np.meshgrid(np.arange(size), np.arange(size))
        pts = np.column_stack([xs.ravel(), ys.ravel()]).astype(float) * spacing
        pts += rng.normal(0, jitter * spacing, pts.shape)
        idx = lambda i, j: i * size + j
        pairs = [(idx(i, j), idx(i, j + 1)) for i in range(size) for j in range(size - 1)]
        pairs += [(idx(i, j), idx(i + 1, j)) for i in range(size - 1) for j in range(size)]
    else:
        extent = size * spacing
        pts = rng.uniform(0, extent, (size * size, 2))
        tri = Delaunay(pts)
        pairs = set()
        for a, b, c in tri.simplices:
            pairs |= {tuple(sorted(p)) for p in ((a, b), (b, c), (a, c))}
        pairs = sorted(pairs)
        lens = np.array([np.hypot(*(pts[a] - pts[b])) for a, b in pairs])
        pairs = [p for p, l in zip(pairs, lens) if l < 2.5 * np.median(lens)]   # no very long links

    pairs = [p for p in pairs if rng.random() >= drop]
    if river:
        x_river = pts[:, 0].mean()
        span = pts[:, 1].max() - pts[:, 1].min()
        bridges = pts[:, 1].min() + span * np.array([0.2, 0.5, 0.8])
        def crosses(a, b):
            return (pts[a, 0] - x_river) * (pts[b, 0] - x_river) < 0
        def on_bridge(a, b):
            return np.min(np.abs(bridges - (pts[a, 1] + pts[b, 1]) / 2)) < 0.03 * span
        pairs = [(a, b) for a, b in pairs if not crosses(a, b) or on_bridge(a, b)]

    # metres -> latitude / longitude around a fixed reference point
    lat0, lon0 = 1.30, 103.80
    m_per_deg = R_EARTH * math.pi / 180
    G = nx.DiGraph()
    for i, (x, y) in enumerate(pts):
        G.add_node(i, x=lon0 + x / (m_per_deg * math.cos(math.radians(lat0))), y=lat0 + y / m_per_deg)

    def gc(a, b):   # great-circle length of the street a-b
        return float(great_circle(math.radians(G.nodes[a]["y"]), math.radians(G.nodes[a]["x"]),
                                  math.radians(G.nodes[b]["y"]), math.radians(G.nodes[b]["x"])))

    for a, b in pairs:
        length = gc(a, b) * (1 + abs(rng.normal(0, 0.03)))   # roads bend a little: never shorter than straight
        if rng.random() < oneway:
            if rng.random() < 0.5:
                a, b = b, a
            G.add_edge(a, b, length=length)
        else:
            G.add_edge(a, b, length=length)
            G.add_edge(b, a, length=length)
    return City(name, G)


SYNTHETIC = [   # name, settings: ordered from regular to irregular
    ("Syn A grid",            dict(kind="grid", drop=0.00, jitter=0.00)),
    ("Syn B grid, gaps",      dict(kind="grid", drop=0.15, jitter=0.05)),
    ("Syn C loose grid",      dict(kind="grid", drop=0.30, jitter=0.20)),
    ("Syn D organic",         dict(kind="organic", drop=0.40)),
    ("Syn E organic, sparse", dict(kind="organic", drop=0.55)),
    ("Syn F organic + river", dict(kind="organic", drop=0.50, river=True)),
]

cities, missing = [], []
t0 = time.perf_counter()
if DATA_SOURCE == "osm":
    for name, (lat, lon) in CITIES.items():
        city = load_osm_city(name, lat, lon)
        if city is None:
            missing.append(name)
        else:
            cities.append(city)
else:
    for i, (name, settings) in enumerate(SYNTHETIC):
        cities.append(make_synthetic_city(name, seed=SEED + i, **settings))
for c in cities:
    print(f"{c.name:24s} {c.n:6d} nodes  {len(c.ew):6d} directed edges")
print(f"loaded {len(cities)} cities in {time.perf_counter() - t0:.1f} s")
if missing:
    print("MISSING CITIES (download failed 3 times):", ", ".join(missing), "-> run this cell again later.")
assert len(cities) >= 2, "Need at least 2 cities: the learned model is trained on the other cities."

def irregularity_scores(city):
    # each street once (undirected): (a, b) with a < b
    streets = {(min(u, v), max(u, v)) for u, v in zip(city.eu, city.ev)}
    a = np.array([s[0] for s in streets]); b = np.array([s[1] for s in streets])
    degree = np.bincount(np.concatenate([a, b]), minlength=city.n)   # streets meeting at each node

    # compass bearing of each street (flat-map approximation, fine at city scale)
    dx = (city.lon[b] - city.lon[a]) * np.cos(city.lat[a])
    dy = city.lat[b] - city.lat[a]
    bearing = np.arctan2(dx, dy)                                    # radians from north

    # entropy over 36 bins of 10 degrees; each street counts in both directions
    deg_both = np.degrees(np.concatenate([bearing, bearing + np.pi])) % 360
    counts = np.bincount((((deg_both + 5) % 360) // 10).astype(int), minlength=36)
    p = counts[counts > 0] / counts.sum()
    entropy = float(-(p * np.log(p)).sum())
    h_max, h_grid = math.log(36), math.log(4)
    order = 1 - ((entropy - h_grid) / (h_max - h_grid)) ** 2 if entropy > h_grid else 1.0

    # dominant grid direction (used by the learned heuristic): average of the bearings "mod 90 degrees"
    z = np.exp(4j * bearing).mean()
    city.theta = float(np.angle(z) / 4)
    city.degree = degree
    return dict(city=city.name, nodes=city.n, avg_degree=degree.mean(),
                dead_end_ratio=(degree == 1).mean(), orientation_entropy=entropy,
                orientation_order=order)

scores = pd.DataFrame([irregularity_scores(c) for c in cities]).set_index("city")
scores.round(3)

def astar(adj, s, t, h=None):
    """Return (cost of the route found, number of nodes expanded)."""
    n = len(adj)
    if h is None:
        h = [0.0] * n
    g = [math.inf] * n
    g[s] = 0.0
    pq = [(h[s], 0.0, s)]
    expanded = 0
    while pq:
        f, gu, u = heapq.heappop(pq)
        if gu > g[u]:
            continue                      # outdated entry: a better path to u was found later
        if u == t:
            return gu, expanded           # goal reached
        expanded += 1
        for v, w in adj[u]:
            gv = gu + w
            if gv < g[v]:
                g[v] = gv
                heapq.heappush(pq, (gv + h[v], gv, v))
    return math.inf, expanded


def dijkstra_all(adj, sources):
    """Exact distance from a SET of start nodes to every node: dist[v] = min over the sources.
    With one source it is the normal Dijkstra. Called on `radj` it gives the distance from every node TO the set."""
    dist = [math.inf] * len(adj)
    pq = []
    for s in sources:
        dist[s] = 0.0
        pq.append((0.0, s))
    heapq.heapify(pq)
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for v, w in adj[u]:
            dv = d + w
            if dv < dist[v]:
                dist[v] = dv
                heapq.heappush(pq, (dv, v))
    return dist

def h_euclid(city, t):
    return straight_to(city, t)

def landmark_tables(city, nodes):
    """The two distance tables of one landmark (a set of nodes)."""
    return np.array(dijkstra_all(city.adj, nodes)), np.array(dijkstra_all(city.radj, nodes))


def farthest_points(city, k, seed=SEED):
    """Pick k single-node landmarks that are far apart. Return their tables: two arrays of shape (k, n)."""
    rng = random.Random(seed)
    first = dijkstra_all(city.adj, [rng.randrange(city.n)])
    L = int(np.argmax(first))                          # start with a node on the edge of the map
    d_from, d_to = [], []
    nearest = np.full(city.n, np.inf)                  # distance from each node to its nearest landmark
    for _ in range(k):
        f, b = landmark_tables(city, [L])
        d_from.append(f); d_to.append(b)
        nearest = np.minimum(nearest, f)
        L = int(np.argmax(nearest))                    # next landmark = node farthest from all chosen ones
    return np.array(d_from), np.array(d_to)


def landmark_bound(d_from, d_to, t):
    """Largest triangle-inequality lower bound on d(n, t), for every node n."""
    bound1 = (d_from[:, [t]] - d_from).max(axis=0)
    bound2 = (d_to - d_to[:, [t]]).max(axis=0)
    return np.maximum(0.0, np.maximum(bound1, bound2))


def h_alt(city, t):
    return landmark_bound(city.d_from, city.d_to, t)

FEATURES = ["straight_m", "grid_factor", "lc_n", "lc_t", "dens_n", "dens_t", "deg_n", "deg_t"]


def local_features(city, radius=LOCAL_RADIUS_M):
    """For every node: local circuity and local density inside `radius` metres by road.
    This is the only per-city preparation the learned heuristic needs. It never looks farther than `radius`."""
    lc = np.ones(city.n)
    dens = np.zeros(city.n)
    for u in range(city.n):
        # small Dijkstra that stops at `radius`
        dist = {u: 0.0}
        pq = [(0.0, u)]
        while pq:
            d, x = heapq.heappop(pq)
            if d > dist[x]:
                continue
            for v, w in city.adj[x]:
                dv = d + w
                if dv <= radius and dv < dist.get(v, math.inf):
                    dist[v] = dv
                    heapq.heappush(pq, (dv, v))
        near = np.fromiter(dist.keys(), dtype=int)
        d_road = np.fromiter(dist.values(), dtype=float)
        d_line = straight_to(city, u)[near]
        ok = d_line > 80                               # very short pairs give noisy ratios
        dens[u] = len(near)
        if ok.any():
            lc[u] = (d_road[ok] / d_line[ok]).mean()
    city.lc, city.dens = lc, dens


def pair_features(city, t):
    """Feature table with one row per node n, for the pair (n, t)."""
    line = straight_to(city, t)
    dx = (city.lon[t] - city.lon) * np.cos(city.lat[t])
    dy = city.lat[t] - city.lat
    phi = np.arctan2(dx, dy) - city.theta              # trip direction relative to the main street direction
    grid_factor = np.abs(np.cos(phi)) + np.abs(np.sin(phi))
    n = city.n
    X = np.column_stack([line, grid_factor, city.lc, np.full(n, city.lc[t]),
                         city.dens, np.full(n, city.dens[t]),
                         city.degree, np.full(n, city.degree[t])])
    return X, line


def training_rows(city, exclude, seed):
    """Sample (node, goal) pairs with their true circuity. `exclude` = goals used by the test queries."""
    rng = np.random.default_rng(seed)
    candidates = np.setdiff1d(np.arange(city.n), np.array(sorted(exclude), dtype=int))
    goals = rng.choice(candidates, size=min(N_TRAIN_GOALS, len(candidates)), replace=False)
    Xs, ys = [], []
    for t in goals:
        true_dist = np.array(dijkstra_all(city.radj, [int(t)]))   # exact distance from every node to t
        X, line = pair_features(city, int(t))
        usable = np.flatnonzero(line > 100)
        pick = rng.choice(usable, size=min(N_TRAIN_PER_GOAL, len(usable)), replace=False)
        Xs.append(X[pick]); ys.append(true_dist[pick] / line[pick])
    city.train_X, city.train_y = np.vstack(Xs), np.concatenate(ys)


def fit_model(train_cities, quantile=None):
    X = np.vstack([c.train_X for c in train_cities])
    y = np.concatenate([c.train_y for c in train_cities])
    if quantile is None:
        model = HistGradientBoostingRegressor(max_iter=200, random_state=SEED)
    else:
        model = HistGradientBoostingRegressor(loss="quantile", quantile=quantile, max_iter=200, random_state=SEED)
    return model.fit(X, y)


def h_learned(city, t, model):
    X, line = pair_features(city, t)
    circuity = np.maximum(model.predict(X), 1.0)       # a route is never shorter than the straight line
    return line * circuity

def h_constant(city, t, c):
    return c * straight_to(city, t)

def border_sets(city, count=POOL_BORDERS, share=0.03):
    """`count` sets of nodes: the nodes farthest out in each compass direction."""
    x = city.lon * math.cos(float(city.lat.mean()))
    y = city.lat
    size = max(5, int(share * city.n))
    sets = []
    for i in range(count):
        angle = 2 * math.pi * i / count
        position = x * math.sin(angle) + y * math.cos(angle)      # how far each node is in this direction
        sets.append(np.argsort(position)[-size:].tolist())
    return sets


def altd_preprocess(city, k=K_LANDMARKS, seed=SEED):
    # 1. candidate pool
    d_from, d_to = farthest_points(city, POOL_POINTS, seed)
    kinds = ["point"] * POOL_POINTS
    for nodes in border_sets(city):
        f, b = landmark_tables(city, nodes)
        d_from = np.vstack([d_from, f]); d_to = np.vstack([d_to, b])
        kinds.append("border")
    # 2. score: lower bound that each candidate gives on d(a, b), for random pairs (a, b)
    rng = np.random.default_rng(seed + 1)
    a = rng.integers(0, city.n, N_SAMPLE_PAIRS)
    b = rng.integers(0, city.n, N_SAMPLE_PAIRS)
    bound = np.maximum(d_from[:, b] - d_from[:, a], d_to[:, a] - d_to[:, b])   # shape (pool, pairs)
    best = great_circle(city.lat[a], city.lon[a], city.lat[b], city.lon[b])     # start from Euclidean
    # 3. greedy choice
    chosen = []
    for _ in range(k):
        value = np.maximum(bound, best).mean(axis=1)       # average h if we add each candidate
        value[chosen] = -np.inf
        c = int(np.argmax(value))
        chosen.append(c)
        best = np.maximum(best, bound[c])
    city.dd_from, city.dd_to = d_from[chosen], d_to[chosen]
    city.altd_picks = f"{sum(kinds[c] == 'point' for c in chosen)} point + {sum(kinds[c] == 'border' for c in chosen)} border"


def h_alt_e(city, t):
    return np.maximum(h_alt(city, t), h_euclid(city, t))


def h_altd(city, t):
    return np.maximum(landmark_bound(city.dd_from, city.dd_to, t), h_euclid(city, t))

def make_queries(city, seed):
    rng = random.Random(seed)
    queries = []
    while len(queries) < N_QUERIES:
        s, t = rng.randrange(city.n), rng.randrange(city.n)
        if s != t and straight_to(city, t)[s] >= MIN_TRIP_M:
            queries.append((s, t))
    return queries

prep_rows = []
for i, city in enumerate(cities):
    city.queries = make_queries(city, SEED + i)
    t0 = time.perf_counter(); city.d_from, city.d_to = farthest_points(city, K_LANDMARKS); t_alt = time.perf_counter() - t0
    t0 = time.perf_counter(); altd_preprocess(city);  t_altd = time.perf_counter() - t0
    t0 = time.perf_counter(); local_features(city);   t_loc = time.perf_counter() - t0
    training_rows(city, exclude={t for _, t in city.queries}, seed=SEED + i)
    prep_rows.append(dict(city=city.name, alt_prep_s=t_alt, altd_prep_s=t_altd, learned_prep_s=t_loc,
                          landmark_table_mb=(city.d_from.nbytes + city.d_to.nbytes) / 1e6, altd_picks=city.altd_picks))
    print(f"{city.name:24s} ALT {t_alt:5.1f} s   ALT-D {t_altd:5.1f} s ({city.altd_picks})   local features {t_loc:5.1f} s")
prep = pd.DataFrame(prep_rows).set_index("city")

t0 = time.perf_counter()
for city in cities:
    others = [c for c in cities if c is not city]
    city.model_unseen = fit_model(others)                           # never saw this city
    city.model_low    = fit_model(others, quantile=LOW_QUANTILE)    # cautious, never saw this city
    city.model_same   = fit_model([city])                           # reference: trained on this city
    y_others = np.concatenate([c.train_y for c in others])          # circuity seen in the other cities
    city.const_mean = float(y_others.mean())
    city.const_low  = float(np.quantile(y_others, LOW_QUANTILE))
    prep.loc[city.name, "const_mean"] = city.const_mean
    prep.loc[city.name, "const_low"] = city.const_low
print(f"models trained in {time.perf_counter() - t0:.1f} s")
prep.round(3)

METHODS = {
    "Dijkstra":               lambda c, t: None,
    "A* Euclidean":           h_euclid,
    "A* ALT":                 h_alt,
    "A* Learned":             lambda c, t: h_learned(c, t, c.model_unseen),
    "A* Learned-low":         lambda c, t: h_learned(c, t, c.model_low),
    "A* Learned (same city)": lambda c, t: h_learned(c, t, c.model_same),
    "A* Constant":            lambda c, t: h_constant(c, t, c.const_mean),
    "A* Constant-low":        lambda c, t: h_constant(c, t, c.const_low),
    "A* ALT+E":               h_alt_e,
    "A* ALT-D":               h_altd,
}
GUARANTEED = ["Dijkstra", "A* Euclidean", "A* ALT", "A* ALT+E", "A* ALT-D"]
BOUNDED = {"A* Constant": "const_mean", "A* Constant-low": "const_low"}

rows = []
for city in cities:
    t_city = time.perf_counter()
    for q, (s, t) in enumerate(city.queries):
        true_dist = np.array(dijkstra_all(city.radj, [t]))     # exact d(n, t) for every node n
        optimal = true_dist[s]
        line = straight_to(city, t)[s]
        for method, make_h in METHODS.items():
            t0 = time.perf_counter()
            h = make_h(city, t)
            h_list = None if h is None else h.tolist()
            t1 = time.perf_counter()
            cost, expanded = astar(city.adj, s, t, h_list)
            t2 = time.perf_counter()
            if h is None:
                h = np.zeros(city.n)
            violation = 100 * np.mean(h > true_dist + TOL)
            inconsistent = 100 * np.mean(h[city.eu] > city.ew + h[city.ev] + TOL)
            rows.append(dict(
                city=city.name, method=method, query=q, straight_m=line, optimal_m=optimal,
                cost_m=cost, gap_pct=100 * (cost - optimal) / optimal, expanded=expanded,
                violation_pct=violation, inconsistent_pct=inconsistent,
                h_over_true=float(np.mean(h[true_dist > 0] / true_dist[true_dist > 0])),
                h_ms=1000 * (t1 - t0), search_ms=1000 * (t2 - t1)))
            if method in GUARANTEED:
                assert abs(cost - optimal) <= TOL, f"{method} returned a non-optimal route in {city.name}!"
                assert violation == 0 and inconsistent == 0, f"{method} broke its guarantee in {city.name}!"
            if method in BOUNDED:
                assert cost <= getattr(city, BOUNDED[method]) * optimal + TOL, f"{method} broke its bound in {city.name}!"
    print(f"{city.name:24s} done in {time.perf_counter() - t_city:5.1f} s")
print("All guarantee checks passed.")

results = pd.DataFrame(rows)
results["optimal"] = results["gap_pct"] <= 1e-6
results["total_ms"] = results["h_ms"] + results["search_ms"]
results.to_csv("results_per_query.csv", index=False)

# main irregularity score: average trip circuity, from the optimal routes
dij = results[results.method == "Dijkstra"]
scores["trip_circuity"] = (dij.optimal_m / dij.straight_m).groupby(dij.city).mean()
scores = scores.sort_values("trip_circuity")
scores.round(3)

order_methods = list(METHODS)
base = results[results.method == "Dijkstra"].set_index(["city", "query"]).expanded
results["vs_dijkstra"] = 100 * results.expanded / results.set_index(["city", "query"]).index.map(base).values

measures = dict(median_expanded=("expanded", "median"),
                expanded_vs_dijkstra=("vs_dijkstra", "mean"),
                h_over_true=("h_over_true", "mean"),
                optimal_routes_pct=("optimal", lambda x: 100 * x.mean()),
                mean_gap_pct=("gap_pct", "mean"),
                max_gap_pct=("gap_pct", "max"),
                violation_pct=("violation_pct", "mean"),
                inconsistent_pct=("inconsistent_pct", "mean"),
                median_h_ms=("h_ms", "median"),
                median_total_ms=("total_ms", "median"))
overall = results.groupby("method").agg(**measures).reindex(order_methods)
overall.to_csv("results_overall.csv")
overall.round(2)

summary = (results.groupby(["city", "method"]).agg(**measures)
           .reindex(pd.MultiIndex.from_product([scores.index, order_methods], names=["city", "method"])))
summary.to_csv("results_summary.csv")
pd.concat([scores, prep], axis=1).to_csv("city_scores.csv")
summary.round(2)

def wilcoxon_p(a, b):
    return 1.0 if np.all(a == b) else stats.wilcoxon(a, b).pvalue

test_rows = []
for name in scores.index:
    here = results[results.city == name]
    e = here.pivot(index="query", columns="method", values="expanded")
    g = here.pivot(index="query", columns="method", values="gap_pct")
    main = ["Dijkstra", "A* Euclidean", "A* ALT", "A* Learned"]
    test_rows.append(dict(
        city=name,
        friedman_p=stats.friedmanchisquare(*[e[m] for m in main]).pvalue,
        euclid_vs_alt_p=wilcoxon_p(e["A* Euclidean"], e["A* ALT"]),
        learned_vs_euclid_p=wilcoxon_p(e["A* Learned"], e["A* Euclidean"]),
        learned_vs_alt_p=wilcoxon_p(e["A* Learned"], e["A* ALT"]),
        learned_low_vs_euclid_p=wilcoxon_p(e["A* Learned-low"], e["A* Euclidean"]),
        learned_vs_constant_p=wilcoxon_p(e["A* Learned"], e["A* Constant"]),
        learned_vs_constant_gap_p=wilcoxon_p(g["A* Learned"], g["A* Constant"]),
        low_vs_constant_low_p=wilcoxon_p(e["A* Learned-low"], e["A* Constant-low"]),
        low_vs_constant_low_gap_p=wilcoxon_p(g["A* Learned-low"], g["A* Constant-low"]),
        alt_e_vs_alt_p=wilcoxon_p(e["A* ALT+E"], e["A* ALT"]),
        altd_vs_alt_p=wilcoxon_p(e["A* ALT-D"], e["A* ALT"])))
tests = pd.DataFrame(test_rows).set_index("city")
tests.to_csv("statistical_tests.csv")
tests

INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e4e3df"
STYLE = {   # method -> (colour, line style). A method keeps its colour in every figure.
    "A* Euclidean":    ("#2a78d6", "-"),
    "A* ALT":          ("#eb6834", "-"),
    "A* Learned":      ("#1baf7a", "-"),
    "A* Learned-low":  ("#eda100", "-"),
    "A* Constant":     ("#1baf7a", "--"),
    "A* Constant-low": ("#eda100", "--"),
    "A* ALT+E":        ("#e87ba4", "-"),
    "A* ALT-D":        ("#008300", "-"),
}


def spread(values, min_gap):
    """Move label positions apart so that neighbours are at least `min_gap` apart. Keeps the order."""
    out, last = {}, -math.inf
    for key, v in sorted(values.items(), key=lambda kv: kv[1]):
        last = max(v, last + min_gap)
        out[key] = last
    return out


def line_panel(ax, methods, column, title, ylabel):
    x = scores["trip_circuity"].values
    span = x[-1] - x[0]
    ends = {}
    for m in methods:
        colour, dash = STYLE[m]
        y = summary.xs(m, level="method")[column].reindex(scores.index).values
        ax.plot(x, y, color=colour, ls=dash, lw=2, marker="o", ms=6, mec="white", mew=1.2, label=m)
        ends[m] = y[-1]
    ax.set_ylim(bottom=0)
    lo, hi = ax.get_ylim()
    # name each line at its right end, with a thin leader to the line
    x_label = x[-1] + 0.06 * span
    labels = spread(ends, 0.065 * (hi - lo))
    for m, y_label in labels.items():
        ax.plot([x[-1], x_label], [ends[m], y_label], color=MUTED, lw=0.6)
        ax.text(x_label + 0.01 * span, y_label, m, color=INK, fontsize=9, va="center")
    top = max(hi, max(labels.values()) + 0.065 * (hi - lo))
    ax.set_ylim(0, top)
    # city names above each x position
    for name, x_name in spread(dict(zip(scores.index, x)), 0.05 * span).items():
        ax.text(x_name, top * 1.01, name, rotation=45, ha="left", va="bottom", fontsize=7.5, color=MUTED)
    longest = max(len(name) for name in scores.index)
    ax.set_title(title, loc="left", fontsize=11, color=INK, pad=14 + 4.2 * longest)   # leave room for the city names
    ax.set_ylabel(ylabel, color=MUTED, fontsize=9)
    ax.set_xlabel("Trip circuity of the city  (1.0 = routes as short as straight lines)", color=MUTED, fontsize=9)
    ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=8, length=0)
    ax.set_xlim(x[0] - 0.03 * span, x[-1] + 0.40 * span)


def two_panels(methods, left, right, filename):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.4 + 0.06 * max(len(name) for name in scores.index)))
    line_panel(axes[0], methods, *left)
    line_panel(axes[1], methods, *right)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=len(methods), frameon=False, fontsize=9,
               labelcolor=MUTED, handlelength=3)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(filename, dpi=160)
    plt.show()


EFFORT = ("expanded_vs_dijkstra", "Search effort: nodes expanded, % of Dijkstra (lower is better)", "% of Dijkstra's expansions")
TIME   = ("median_total_ms", "Time per query: heuristic + search (median)", "milliseconds")
VIOL   = ("violation_pct", "Admissibility violations: share of nodes where h is too high", "% of nodes")
GAP    = ("mean_gap_pct", "Route quality: mean gap above the optimal route", "% longer than optimal")

proposal = ["A* Euclidean", "A* ALT", "A* Learned", "A* Learned-low"]
two_panels(proposal, EFFORT, TIME, "fig1_effort_and_time.png")
two_panels(proposal, VIOL, GAP, "fig2_violations_and_gap.png")
two_panels(["A* Learned", "A* Constant", "A* Learned-low", "A* Constant-low"], EFFORT, GAP, "fig3_model_vs_constant.png")
two_panels(["A* Euclidean", "A* ALT", "A* ALT+E", "A* ALT-D"], EFFORT, TIME, "fig4_guaranteed_heuristics.png")

files_out = ["results_per_query.csv", "results_summary.csv", "results_overall.csv", "city_scores.csv",
             "statistical_tests.csv", "fig1_effort_and_time.png", "fig2_violations_and_gap.png",
             "fig3_model_vs_constant.png", "fig4_guaranteed_heuristics.png"]
with zipfile.ZipFile("results.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in files_out:
        z.write(f)
try:
    from google.colab import files
    files.download("results.zip")
except ImportError:
    print("saved results.zip")

print()
print("Overall results (all networks together):")
print(overall.round(2).to_string())
print()
print(f"All result files are in: {os.getcwd()}")
