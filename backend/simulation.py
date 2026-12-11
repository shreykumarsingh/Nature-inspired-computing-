"""Simulation sessions (both algorithms side by side) and background batch experiments."""
import threading
import uuid
from collections import OrderedDict

import numpy as np

import tsp
from algorithms import ALGORITHMS

MAX_SESSIONS = 50
MAX_ITERATIONS = 2000


class Simulation:
    def __init__(self, dataset="berlin52", seed=1, params=None):
        params = params or {}
        seed = int(seed)
        self.dataset, self.seed = dataset, seed
        self.cities, self.D, self.optimum = tsp.load(dataset, seed)
        self.algos = {key: cls(self.D, params.get(key), seed + i * 101)
                      for i, (key, cls) in enumerate(ALGORITHMS.items())}
        self.lock = threading.Lock()

    @property
    def iteration(self):
        return self.algos["aco"].iter

    def step(self, n=1, explain_every=10, max_iterations=MAX_ITERATIONS):
        """Run n iterations of both algorithms. Explain whenever an iteration is a multiple of explain_every."""
        with self.lock:
            since = self.iteration
            explanations = []
            for _ in range(n):
                if self.iteration >= max_iterations:
                    break
                for a in self.algos.values():
                    a.step()
                it = self.iteration
                if it == 1 or it % explain_every == 0 or it == max_iterations:
                    explanations.append({"iteration": it, **{k: a.explain() for k, a in self.algos.items()}})
            return {
                "iteration": self.iteration,
                "finished": self.iteration >= max_iterations,
                "explanations": explanations,
                **{k: a.state(since) for k, a in self.algos.items()},
            }

    def info(self):
        return {"dataset": self.dataset, "cities": self.cities.round(2).tolist(), "optimum": self.optimum}


class Store:
    """In-memory store; the oldest entries are dropped beyond the limit."""

    def __init__(self, limit=MAX_SESSIONS):
        self.items, self.limit, self.lock = OrderedDict(), limit, threading.Lock()

    def add(self, obj):
        key = uuid.uuid4().hex[:12]
        with self.lock:
            self.items[key] = obj
            while len(self.items) > self.limit:
                self.items.popitem(last=False)
        return key

    def get(self, key):
        return self.items.get(key)

    def remove(self, key):
        with self.lock:
            return self.items.pop(key, None) is not None


def summarize(lengths, found, ms, optimum):
    v = np.array(lengths)
    return {
        "best": float(v.min()), "mean": float(v.mean()), "worst": float(v.max()), "std": float(v.std()),
        "mean_gap_percent": None if not optimum else float((v.mean() - optimum) / optimum * 100),
        "mean_found_at": float(np.mean(found)), "mean_ms_per_iteration": float(np.mean(ms)),
        "runs": v.tolist(),
    }


class Batch:
    """Runs both algorithms `runs` times with different seeds, in a background thread."""

    def __init__(self, dataset="berlin52", runs=10, iterations=100, params=None):
        self.dataset, self.runs, self.iterations = dataset, int(runs), int(iterations)
        self.params = params or {}
        self.cities, self.D, self.optimum = tsp.load(dataset, 1)
        self.done_steps, self.result, self.error = 0, None, None
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        try:
            out = {k: ([], [], []) for k in ALGORITHMS}
            for r in range(self.runs):
                for i, (key, cls) in enumerate(ALGORITHMS.items()):
                    a = cls(self.D, self.params.get(key), 1000 + r + i * 4000)
                    for _ in range(self.iterations):
                        a.step()
                        self.done_steps += 1
                    for lst, v in zip(out[key], (a.best_len, a.found_at, a.ms / a.iter)):
                        lst.append(v)
            self.result = {k: summarize(*v, self.optimum) for k, v in out.items()}
        except Exception as e:  # report to the client instead of dying silently
            self.error = str(e)

    def status(self):
        total = self.runs * self.iterations * len(ALGORITHMS)
        return {
            "progress": self.done_steps / total, "done": self.result is not None or self.error is not None,
            "error": self.error, "runs": self.runs, "iterations": self.iterations,
            "optimum": self.optimum, "result": self.result,
        }
