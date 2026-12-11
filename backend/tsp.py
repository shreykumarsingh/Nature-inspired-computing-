"""Travelling Salesman Problem datasets and helpers."""
from pathlib import Path

import numpy as np

DATA_DIR = Path(__file__).parent / "data"

DATASETS = {
    "berlin52": {"name": "Berlin52 (TSPLIB)", "optimum": 7542},
    "circle30": {"name": "Circle, 30 cities", "optimum": None},  # computed: the circle itself
    "random40": {"name": "Random, 40 cities", "optimum": None},  # unknown
}


def load_tsplib(path):
    """Read city coordinates from a TSPLIB .tsp file (NODE_COORD_SECTION)."""
    coords, reading = [], False
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if line == "NODE_COORD_SECTION":
            reading = True
        elif line == "EOF":
            break
        elif reading and line:
            _, x, y = line.split()[:3]
            coords.append((float(x), float(y)))
    return np.array(coords)


def distance_matrix(cities):
    """TSPLIB EUC_2D distance: Euclidean distance rounded to the nearest integer."""
    diff = cities[:, None, :] - cities[None, :, :]
    return np.floor(np.sqrt((diff ** 2).sum(-1)) + 0.5)


def tour_length(tour, D):
    tour = np.asarray(tour)
    return float(D[tour, np.roll(tour, -1)].sum())


def load(dataset, seed=1):
    """Return cities, distance matrix and known optimum (None if unknown)."""
    if dataset == "berlin52":
        cities = load_tsplib(DATA_DIR / "berlin52.tsp")
    elif dataset == "circle30":
        a = np.arange(30) / 30 * 2 * np.pi
        cities = np.c_[500 + 400 * np.cos(a), 400 + 400 * np.sin(a)]
    elif dataset == "random40":
        cities = np.random.default_rng(seed * 977 + 13).random((40, 2)) * [1200, 800]
    else:
        raise ValueError(f"unknown dataset '{dataset}'")
    D = distance_matrix(cities)
    optimum = DATASETS[dataset]["optimum"]
    if dataset == "circle30":
        optimum = tour_length(np.arange(30), D)
    return cities, D, optimum
