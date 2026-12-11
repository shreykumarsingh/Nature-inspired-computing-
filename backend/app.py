"""Flask REST API + static frontend.

Run:  python app.py   then open http://127.0.0.1:5000
(On macOS, AirPlay Receiver also uses port 5000 and answers http://localhost:5000 with a 403;
use 127.0.0.1, or pick another port with  PORT=5050 python app.py)
"""
import os
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

import tsp
from algorithms import ALGORITHMS
from simulation import MAX_ITERATIONS, Batch, Simulation, Store

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"

app = Flask(__name__, static_folder=str(FRONTEND), static_url_path="")
sessions, batches = Store(), Store(limit=20)


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("request body must be a JSON object")
    return data


def int_in(data, key, default, lo, hi):
    try:
        v = int(data.get(key, default))
    except (TypeError, ValueError):
        raise ValueError(f"{key} must be an integer")
    if not lo <= v <= hi:
        raise ValueError(f"{key} must be between {lo} and {hi}")
    return v


def dataset_of(data):
    name = data.get("dataset", "berlin52")
    if not isinstance(name, str) or name not in tsp.DATASETS:
        raise ValueError(f"dataset must be one of: {', '.join(tsp.DATASETS)}")
    return name


def params_of(data):
    params = data.get("params", {})
    if not isinstance(params, dict) or set(params) - set(ALGORITHMS):
        raise ValueError(f"params must be an object with keys from: {', '.join(ALGORITHMS)}")
    for k, v in params.items():
        if v is not None and not isinstance(v, dict):
            raise ValueError(f"params.{k} must be an object")
    return {k: ALGORITHMS[k].clean(v or {}) for k, v in params.items()}


@app.errorhandler(ValueError)
def bad_request(e):
    return jsonify(error=str(e)), 400


@app.get("/")
def index():
    return send_from_directory(FRONTEND, "index.html")


@app.get("/api/config")
def config():
    """Datasets and parameter definitions, so the frontend builds its controls from one source."""
    return jsonify(
        datasets=[{"id": k, **v} for k, v in tsp.DATASETS.items()],
        algorithms={k: {key: dict(zip(("default", "min", "max", "step", "label"), spec))
                        for key, spec in cls.SPEC.items()} for k, cls in ALGORITHMS.items()},
        max_iterations=MAX_ITERATIONS,
    )


@app.post("/api/simulations")
def create_simulation():
    data = body()
    sim = Simulation(dataset_of(data), int_in(data, "seed", 1, 1, 10**9), params_of(data))
    return jsonify(id=sessions.add(sim), **sim.info()), 201


@app.post("/api/simulations/<sid>/step")
def step_simulation(sid):
    sim = sessions.get(sid)
    if sim is None:
        return jsonify(error="simulation not found"), 404
    data = body()
    return jsonify(sim.step(
        n=int_in(data, "n", 1, 1, 50),
        explain_every=int_in(data, "explain_every", 10, 1, MAX_ITERATIONS),
        max_iterations=int_in(data, "max_iterations", 200, 1, MAX_ITERATIONS),
    ))


@app.delete("/api/simulations/<sid>")
def delete_simulation(sid):
    return ("", 204) if sessions.remove(sid) else (jsonify(error="simulation not found"), 404)


@app.post("/api/batches")
def create_batch():
    data = body()
    b = Batch(dataset_of(data), int_in(data, "runs", 10, 2, 50),
              int_in(data, "iterations", 100, 10, 1000), params_of(data))
    return jsonify(id=batches.add(b)), 202


@app.get("/api/batches/<bid>")
def batch_status(bid):
    b = batches.get(bid)
    return jsonify(b.status()) if b else (jsonify(error="batch not found"), 404)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f" * Open http://127.0.0.1:{port} in a browser")
    app.run(host="127.0.0.1", port=port, threaded=True)
