"""Shared machinery: every agent builds a full tour city by city, then the trail is updated."""
import time

import numpy as np


def roulette(W, rng):
    """Pick one column per row with probability proportional to the row's weights.

    Columns with weight 0 (visited cities) are never picked, even when the other weights are tiny.
    """
    top = W.max(1, keepdims=True)
    W = np.where(top > 0, W / np.where(top > 0, top, 1), W > 0)  # scale so the largest weight is 1
    cum = W.cumsum(1)
    total = cum[:, -1]
    r = np.minimum(rng.random(len(W)) * total, np.nextafter(total, 0))
    # first column whose cumulative weight exceeds r; that column always has a positive weight
    return (cum <= r[:, None]).sum(1)


class Optimizer:
    """Base class. Subclasses define SPEC, weights() and iterate()."""

    SPEC = {}  # name: (default, min, max, step, label)
    FIXED = {}  # constants from the original paper, not exposed as sliders

    def __init__(self, D, params=None, seed=1):
        self.D = D
        self.n = len(D)
        self.p = {**self.FIXED, **self.clean(params or {})}
        self.rng = np.random.default_rng(seed)
        self.iter = 0
        self.best_tour, self.best_len, self.found_at = None, float("inf"), 0
        self.history = []  # (best so far, best of iteration, mean of iteration)
        self.ms = 0.0
        self.sample = []

    @classmethod
    def clean(cls, params):
        """Validate user parameters: unknown keys rejected, values clamped to their range."""
        out = {}
        for key, (default, lo, hi, step, _) in cls.SPEC.items():
            raw = params.get(key, default)
            if isinstance(raw, bool):
                raise ValueError(f"{key} must be a number")
            try:
                v = float(raw)
            except (TypeError, ValueError):
                raise ValueError(f"{key} must be a number")
            if not np.isfinite(v):
                raise ValueError(f"{key} must be a number")
            v = min(max(v, lo), hi)
            out[key] = int(round(v)) if isinstance(default, int) else v
        bad = set(params) - set(cls.SPEC)
        if bad:
            raise ValueError(f"unknown parameter(s): {', '.join(sorted(bad))}")
        return out

    def start_tours(self):
        m, n = self.p["agents"], self.n
        tours = np.empty((m, n), dtype=int)
        tours[:, 0] = self.rng.integers(n, size=m)
        mask = np.ones((m, n), dtype=bool)
        mask[np.arange(m), tours[:, 0]] = False
        return tours, mask

    def lengths(self, tours):
        return self.D[tours, np.roll(tours, -1, axis=1)].sum(1)

    def step(self):
        t0 = time.perf_counter()
        tours, lengths = self.iterate()
        self.ms += (time.perf_counter() - t0) * 1000
        self.iter += 1
        ib = int(lengths.argmin())
        if lengths[ib] < self.best_len:
            self.best_len, self.best_tour, self.found_at = float(lengths[ib]), tours[ib].copy(), self.iter
        self.history.append((self.best_len, float(lengths[ib]), float(lengths.mean())))
        self.sample = tours[:6]

    # ---- views for the frontend ----
    def strongest_edges(self, k):
        """The k strongest edges of the trail, each with a 0..1 strength by rank."""
        iu, ju = np.triu_indices(self.n, 1)
        s = self.strength()[iu, ju]
        top = np.argsort(-s)[:k]
        return [[int(iu[e]), int(ju[e]), round(1 - r / k, 3)] for r, e in enumerate(top)]

    def explain(self):
        """Re-score one step of the best tour: which city came next, and the other options."""
        t, n = self.best_tour, self.n
        k = self.iter % (n - 2)
        frm, to = int(t[k]), int(t[k + 1])
        mask = np.ones(n, dtype=bool)
        mask[t[: k + 1]] = False
        w = self.weights(np.array([frm]), mask[None])[0]
        prob = w / w.sum()
        order = [int(j) for j in np.argsort(-prob) if mask[j]]
        shown = order[:3] + ([to] if to not in order[:3] else [])
        return {
            "from": frm, "to": to, "rank": order.index(to) + 1, "options": len(order),
            "probability": float(prob[to]), "distance": float(self.D[frm, to]),
            "candidates": [{"city": j, "trail": float(self.trail()[frm, j]), "distance": float(self.D[frm, j]),
                            "probability": float(prob[j]), "chosen": j == to} for j in shown],
        }

    def state(self, since=0, explain=False):
        return {
            "iteration": self.iter, "best_length": self.best_len, "best_tour": self.best_tour.tolist(),
            "found_at": self.found_at, "ms_per_iteration": self.ms / self.iter,
            "history": self.history[since:], "agents": self.sample.tolist(),
            "edges": self.strongest_edges(4 * self.n),
            **({"explanation": self.explain()} if explain else {}),
        }
