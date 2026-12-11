# Ant Colony Optimization vs Intelligent Water Drops

A full-stack simulator comparing two nature-inspired algorithms on the Travelling Salesman Problem (TSP).
Python (Flask + NumPy) backend runs the algorithms; an HTML/CSS/JavaScript frontend animates them and draws the graphs.

Nature-Inspired Computing (24AM5PCNIC) AAT, BMS College of Engineering.

## Run it

Needs Python 3.9 or newer.

```bash
pip install -r requirements.txt
python backend/app.py
```

Then open **http://localhost:5000** in a browser.

Run the tests:

```bash
python -m pytest tests
```

## What the app shows

- **Parameters** for both algorithms (defaults are the values from the original papers).
- **Simulator**: both algorithms side by side on the same map. 🐜 ants and 💧 drops walk their routes, glowing
  edges show pheromone (ACO) or low soil (IWD), the dark line is the best tour so far.
- **Why this path?** Every N iterations, one real decision from each best tour is explained: the city chosen,
  the other options, their pheromone or soil, distance and probability.
- **Graphs**: convergence (best tour so far and best of each iteration) and population average tour length.
- **Live comparison table**: best length, gap above the optimum, iteration of best, time per iteration.
- **Batch comparison**: many runs with different seeds; mean, best, worst, standard deviation, every run.

## Project structure

```
backend/
  app.py              Flask server: REST API + serves the frontend
  simulation.py       Simulation sessions (both algorithms in step) and background batch jobs
  tsp.py              TSPLIB file reader, distance matrix, datasets
  algorithms/
    base.py           Shared optimizer: roulette selection, best tracking, explanations
    aco.py            Ant System (Dorigo et al., 1996)
    iwd.py            Intelligent Water Drops (Shah-Hosseini, 2009)
  data/berlin52.tsp   Berlin52 instance from TSPLIB
frontend/
  index.html          Page layout
  style.css           Styling
  app.js              Calls the API, draws maps, agents, graphs, explanations
tests/
  test_backend.py     Algorithm correctness and API tests
```

## API

| Request | Body | Returns |
|---|---|---|
| `GET /api/config` | | Datasets and parameter ranges |
| `POST /api/simulations` | `{dataset, seed, params: {aco: {...}, iwd: {...}}}` | `id`, city coordinates, optimum |
| `POST /api/simulations/<id>/step` | `{n, explain_every, max_iterations}` | For each algorithm: best tour, strongest edges, agent tours, new history points; plus explanations |
| `DELETE /api/simulations/<id>` | | 204 |
| `POST /api/batches` | `{dataset, runs, iterations, params}` | `id` (runs in a background thread) |
| `GET /api/batches/<id>` | | Progress, and statistics when done |

All inputs are validated: unknown datasets or parameter names give a 400 error, values are clamped to their ranges.

## The algorithms

**Ant Colony Optimization (Ant System).** An ant at city *i* moves to an unvisited city *j* with probability
`p ∝ τ_ij^α · (1/d_ij)^β`. After all ants finish, pheromone evaporates (`τ ← (1−ρ)τ`) and each ant adds
`Q/L` to the edges of its tour, so short tours leave strong trails.

**Intelligent Water Drops.** A drop moves to city *j* with probability `p ∝ 1/(ε + soil_ij)`. Its velocity grows
more on low-soil edges (`vel += a_v/(b_v + c_v·soil²)`), and it removes soil `Δsoil = a_s/(b_s + c_s·time²)`
with `time = d/vel`. The edge becomes `(1−ρn)·soil − ρn·Δsoil`. The iteration-best drop's path then loses
extra soil: `soil ← (1+ρ_IWD)·soil − ρ_IWD·soil_carried/(N−1)`.

Both are **stigmergic**: agents never communicate directly, they change the environment (pheromone or soil)
and other agents react to it. ACO *adds attraction* to good edges; IWD *removes resistance* from them.

## Why this dataset

Both algorithms are *constructive graph* algorithms: they build a solution node by node. The TSP is their
natural test problem (ACO was introduced on it; IWD's original paper tested on it). Continuous benchmark
functions such as Sphere or Rastrigin have no graph, so they would not test what these algorithms do.

**Berlin52** (TSPLIB, Reinelt 1991) has 52 real locations in Berlin and a proven optimal tour of **7542**,
so we can measure exactly how far each algorithm is from perfect. Two extra sets are sanity checks:
a 30-city circle (the optimum is visibly the circle) and 40 random cities (no known optimum).

## Typical result (Berlin52, 150 iterations, paper parameters)

| | Ant Colony | Water Drops |
|---|---|---|
| Best tour | ≈ 7,670 (≈ 1.7% above optimum) | ≈ 9,200 (≈ 22% above optimum) |

ACO uses distance directly in every decision, so it exploits short edges fast. IWD learns about distance only
through travel time and soil removal, so its signal is weaker: it keeps exploring but converges to longer tours.

## References

- M. Dorigo, V. Maniezzo, A. Colorni, "Ant System: optimization by a colony of cooperating agents",
  IEEE Trans. Systems, Man, and Cybernetics B, 26(1), 1996.
- H. Shah-Hosseini, "The intelligent water drops algorithm: a nature-inspired swarm-based optimization
  algorithm", Int. J. Bio-Inspired Computation, 1(1/2), 2009.
- G. Reinelt, "TSPLIB — A Traveling Salesman Problem Library", ORSA J. Computing, 3(4), 1991.
