import sys
import time
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import tsp  # noqa: E402
from algorithms import AntColony, WaterDrops  # noqa: E402
from app import app  # noqa: E402

OPTIMAL_BERLIN52 = [1, 49, 32, 45, 19, 41, 8, 9, 10, 43, 33, 51, 11, 52, 14, 13, 47, 26, 27, 28, 12, 25, 4, 6, 15,
                    5, 24, 48, 38, 37, 40, 39, 36, 35, 34, 44, 46, 16, 29, 50, 20, 23, 30, 2, 7, 42, 21, 17, 3, 18,
                    31, 22]


def test_berlin52_dataset_matches_known_optimum():
    cities, D, opt = tsp.load("berlin52")
    assert len(cities) == 52
    assert tsp.tour_length(np.array(OPTIMAL_BERLIN52) - 1, D) == opt == 7542


@pytest.mark.parametrize("cls", [AntColony, WaterDrops])
def test_algorithm_returns_valid_improving_tour(cls):
    _, D, opt = tsp.load("berlin52")
    a = cls(D, {}, seed=3)
    for _ in range(40):
        a.step()
    assert sorted(a.best_tour) == list(range(52))  # visits every city exactly once
    assert tsp.tour_length(a.best_tour, D) == a.best_len >= opt
    best = [h[0] for h in a.history]
    assert best == sorted(best, reverse=True)  # best-so-far never gets worse


def test_same_seed_gives_same_result():
    _, D, _ = tsp.load("circle30")
    runs = [AntColony(D, {}, seed=5) for _ in range(2)]
    for a in runs:
        for _ in range(10):
            a.step()
    assert runs[0].best_tour.tolist() == runs[1].best_tour.tolist()


def test_explanation_probabilities_are_consistent():
    _, D, _ = tsp.load("berlin52")
    for cls in (AntColony, WaterDrops):
        a = cls(D, {}, seed=1)
        a.step()
        e = a.explain()
        assert 0 < e["probability"] <= 1 and 1 <= e["rank"] <= e["options"]
        assert sum(c["chosen"] for c in e["candidates"]) == 1


def test_parameters_are_validated():
    assert AntColony.clean({"alpha": 99})["alpha"] == 5  # clamped
    with pytest.raises(ValueError):
        AntColony.clean({"gamma": 1})


@pytest.fixture
def client():
    return app.test_client()


def test_api_simulation_flow(client):
    cfg = client.get("/api/config").get_json()
    assert {d["id"] for d in cfg["datasets"]} == {"berlin52", "circle30", "random40"}
    r = client.post("/api/simulations", json={"dataset": "berlin52", "seed": 7})
    assert r.status_code == 201
    sid = r.get_json()["id"]
    s = client.post(f"/api/simulations/{sid}/step", json={"n": 12, "explain_every": 5, "max_iterations": 12}).get_json()
    assert s["iteration"] == 12 and s["finished"]
    assert [e["iteration"] for e in s["explanations"]] == [1, 5, 10, 12]
    assert len(s["aco"]["history"]) == 12 and len(s["iwd"]["agents"]) == 6
    s = client.post(f"/api/simulations/{sid}/step", json={"n": 5, "max_iterations": 12}).get_json()
    assert s["iteration"] == 12  # stops at the limit
    assert client.delete(f"/api/simulations/{sid}").status_code == 204


def test_api_rejects_bad_input(client):
    assert client.post("/api/simulations", json={"dataset": "paris"}).status_code == 400
    assert client.post("/api/simulations", json={"params": {"aco": {"alpha": "x"}}}).status_code == 400
    assert client.post("/api/simulations/nope/step", json={}).status_code == 404


def test_api_batch(client):
    bid = client.post("/api/batches", json={"dataset": "circle30", "runs": 2, "iterations": 10}).get_json()["id"]
    for _ in range(100):
        st = client.get(f"/api/batches/{bid}").get_json()
        if st["done"]:
            break
        time.sleep(0.05)
    assert st["error"] is None and len(st["result"]["aco"]["runs"]) == 2
