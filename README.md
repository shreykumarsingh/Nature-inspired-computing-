# Ant Colony Optimization vs Intelligent Water Drops on the Travelling Salesman Problem

**Course:** Nature-Inspired Computing (24AM5PCNIC), Alternative Assessment Tool (AAT)
**Institution:** BMS College of Engineering

| Name | USN |
|---|---|
| _Your name_ | _Your USN_ |

---

## 1. Objective

To implement two nature-inspired algorithms, **Ant Colony Optimization (ACO)** and **Intelligent Water Drops (IWD)**,
apply both to the same **Travelling Salesman Problem (TSP)** instance, and compare them on solution quality,
convergence speed, consistency over many runs and running time.

The project is a full-stack web application:

- **Backend:** Python (Flask and NumPy). It runs both algorithms.
- **Frontend:** HTML, CSS and JavaScript. It animates the two algorithms side by side and draws the graphs.

## 2. Problem and dataset

**Travelling Salesman Problem:** given a set of cities, find the shortest round trip that visits every city
exactly once and returns to the start.

**Why the TSP:** both ACO and IWD are *constructive graph* algorithms. They build a solution one node at a
time by choosing the next city. The TSP is their natural test problem: ACO was introduced on it, and IWD's
original paper also tested on it. Continuous benchmark functions such as Sphere or Rastrigin have no graph, so
they would not test what these algorithms actually do.

**Main dataset: Berlin52** (TSPLIB, Reinelt 1991). It has 52 real locations in Berlin and a **proven optimal
tour of length 7542**. This lets us measure exactly how far each algorithm is from the best possible answer,
as a gap percentage, and not only which algorithm did better.

**Two extra datasets** for sanity checks:

- **Circle, 30 cities:** the optimal tour is visibly the circle itself.
- **Random, 40 cities:** an unstructured instance with no known optimum.

## 3. The algorithms

### 3.1 Ant Colony Optimization (Ant System; Dorigo et al., 1996)

1. Place *m* ants on random cities.
2. An ant at city *i* moves to an unvisited city *j* with probability `p ∝ τ_ij^α · (1/d_ij)^β`.
   Strong pheromone and short distance both attract it.
3. When all ants have finished their tours, pheromone evaporates on every edge: `τ ← (1−ρ)·τ`.
4. Each ant deposits `Q/L` on the edges of its tour, where *L* is the tour length, so short tours leave
   stronger trails.
5. Repeat, keeping the best tour found.

### 3.2 Intelligent Water Drops (Shah-Hosseini, 2009)

1. Place drops on random cities, each with velocity `InitVel` and carried soil 0.
2. A drop moves to an unvisited city *j* with probability `p ∝ 1/(ε + soil_ij)`. Less soil means an easier path.
3. The drop speeds up more on low-soil edges: `vel += a_v / (b_v + c_v·soil²)`.
4. It removes soil, more when it crosses quickly: `Δsoil = a_s / (b_s + c_s·time²)`, with `time = d/vel`.
   The edge's soil becomes `(1−ρn)·soil − ρn·Δsoil`, and the drop carries Δsoil.
5. The iteration-best drop's path loses extra soil:
   `soil ← (1+ρ_IWD)·soil − ρ_IWD·soil_carried/(N−1)`.
6. Repeat, keeping the best tour found.

### 3.3 Similar idea, opposite mechanism

| Aspect | Ant Colony | Water Drops |
|---|---|---|
| Memory on edges | Pheromone that **builds up** on good edges | Soil that **washes away** from good edges |
| Use of distance | Directly, through the heuristic 1/d in every choice | Indirectly, through travel time and soil removal |
| Forgetting | Global evaporation every iteration | Local soil update each time a drop moves |
| Who reinforces | Every ant, in proportion to tour quality | The iteration's best drop |
| Communication | Stigmergic: agents change the environment, others react to it | Stigmergic, the same way |

## 4. Parameters

The defaults are the values from the original papers. All of them can be changed in the app.

| Algorithm | Parameter | Default | Range |
|---|---|---|---|
| ACO | Ants (m) | 52 (one per city) | 10–80 |
| ACO | α, pheromone weight | 1 | 0–5 |
| ACO | β, distance weight | 5 | 0–10 |
| ACO | ρ, evaporation | 0.5 | 0.05–0.95 |
| ACO | Q, deposit | 100 | 10–500 |
| ACO | τ₀, initial pheromone (fixed) | 0.0001 | |
| IWD | Drops | 52 (one per city) | 10–80 |
| IWD | Initial soil | 10000 | 100–20000 |
| IWD | Initial velocity | 200 | 1–500 |
| IWD | ρn, local soil update | 0.9 | 0.05–0.95 |
| IWD | ρ_IWD, global soil update | 0.9 | 0.05–0.95 |
| IWD | a_v, b_v, c_v / a_s, b_s, c_s (fixed) | 1, 0.01, 1 / 1, 0.01, 1 | |

**Fair comparison:** both algorithms get the same number of agents, the same number of iterations, the same
dataset and the parameter values from their original papers.

## 5. Results

Berlin52, default parameters, 5 independent runs of 150 iterations each (the batch comparison in the app):

| Measure | Ant Colony | Water Drops |
|---|---|---|
| Best tour of all runs | 7,662 | 8,727 |
| Mean best tour | 7,676 | 8,968 |
| Mean gap above the optimum (7542) | 1.8% | 18.9% |
| Time per iteration | ≈ 3.7 ms | ≈ 3.7 ms |

Exact numbers change slightly with the random seeds; use the **Batch comparison** section of the app to
repeat the experiment with any number of runs.

## 6. Observations and conclusion

- **ACO finds much shorter tours,** within about 2% of the optimum on Berlin52. It uses distance directly in
  every decision through `(1/d)^β`, so ants quickly focus on short edges. Its population average tour stays
  close to its best tour: strong exploitation.
- **IWD stays further from the optimum,** about 19% above it. It learns about distance only indirectly,
  through how fast a drop crosses an edge and how much soil it removes. This signal is weak, so drops keep
  choosing almost at random and the population average stays far above the best tour: lots of exploration,
  little exploitation.
- **Running time per iteration is about the same** for both in this implementation.
- **Conclusion:** on the TSP, ACO is the better choice. IWD's idea of removing resistance from good edges is
  sound, but without a direct distance heuristic it converges much more slowly.

## 7. What the app shows

- **Parameters** for both algorithms, as sliders.
- **Simulator:** both algorithms side by side on the same map. 🐜 ants and 💧 drops walk their routes, glowing
  edges show pheromone (ACO) or low soil (IWD), and the dark line is the best tour so far.
- **Why this path?** Every N iterations, one real decision from each best tour is explained: the city chosen,
  the other options, their pheromone or soil, distance and probability.
- **Graphs:** convergence (best tour so far and best of each iteration) and population average tour length.
- **Live comparison table:** best length, gap above the optimum, iteration of best, time per iteration.
- **Batch comparison:** many runs with different seeds; mean, best, worst, standard deviation and every run.

## 8. How to run

Needs Python 3.9 or newer.

```bash
pip install -r requirements.txt
python backend/app.py
```

Then open **http://127.0.0.1:5000** in a browser.

On macOS, AirPlay Receiver also uses port 5000 and may answer `http://localhost:5000` with an error, so use
`127.0.0.1`, or choose another port: `PORT=5050 python backend/app.py`.

Run the tests:

```bash
python -m pytest tests
```

## 9. Project structure

```
backend/
  app.py              Flask server: REST API, serves the frontend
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

## 10. API

| Request | Body | Returns |
|---|---|---|
| `GET /api/config` | | Datasets and parameter ranges |
| `POST /api/simulations` | `{dataset, seed, params: {aco: {...}, iwd: {...}}}` | `id`, city coordinates, optimum |
| `POST /api/simulations/<id>/step` | `{n, explain_every, max_iterations}` | For each algorithm: best tour, strongest edges, agent tours, new history points; plus explanations |
| `DELETE /api/simulations/<id>` | | 204 |
| `POST /api/batches` | `{dataset, runs, iterations, params}` | `id` (runs in a background thread) |
| `GET /api/batches/<id>` | | Progress, and statistics when done |

All inputs are validated: unknown datasets or parameter names give a 400 error, and values are clamped to
their ranges.

## 11. References

1. M. Dorigo, V. Maniezzo, A. Colorni, "Ant System: optimization by a colony of cooperating agents",
   IEEE Transactions on Systems, Man, and Cybernetics, Part B, 26(1), 1996.
2. H. Shah-Hosseini, "The intelligent water drops algorithm: a nature-inspired swarm-based optimization
   algorithm", International Journal of Bio-Inspired Computation, 1(1/2), 2009.
3. G. Reinelt, "TSPLIB: A Traveling Salesman Problem Library", ORSA Journal on Computing, 3(4), 1991.
