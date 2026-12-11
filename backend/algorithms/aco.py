"""Ant System (Dorigo, Maniezzo & Colorni, 1996).

Each ant moves from city i to unvisited city j with probability
    p_ij ∝ τ_ij^α · (1/d_ij)^β
After all ants finish: τ ← (1-ρ)·τ, then every ant k adds Q/L_k to each edge of its tour.
"""
import numpy as np

from .base import Optimizer, roulette


class AntColony(Optimizer):
    SPEC = {
        "agents": (52, 10, 80, 1, "Ants"),
        "alpha": (1.0, 0, 5, 0.1, "α pheromone weight"),
        "beta": (5.0, 0, 10, 0.5, "β distance weight"),
        "rho": (0.5, 0.05, 0.95, 0.05, "ρ evaporation"),
        "Q": (100.0, 10, 500, 10, "Q deposit"),
    }
    FIXED = {"tau0": 1e-4}

    def __init__(self, D, params=None, seed=1):
        super().__init__(D, params, seed)
        self.eta = 1.0 / (D + np.eye(self.n))  # 1/d; the diagonal is never chosen
        self.tau = np.full(D.shape, self.p["tau0"])

    def weights(self, cur, mask):
        # τ^α · η^β computed in log space and scaled per row, so strong evaporation cannot underflow it to 0
        tau = np.maximum(self.tau[cur], np.finfo(float).tiny)
        logw = np.where(mask, self.p["alpha"] * np.log(tau) + self.p["beta"] * np.log(self.eta[cur]), -np.inf)
        top = logw.max(1, keepdims=True)
        return np.exp(logw - np.where(np.isfinite(top), top, 0))

    def iterate(self):
        tours, mask = self.start_tours()
        rows = np.arange(len(tours))
        for s in range(1, self.n):  # all ants take one step together
            nxt = roulette(self.weights(tours[:, s - 1], mask), self.rng)
            tours[:, s] = nxt
            mask[rows, nxt] = False
        lengths = self.lengths(tours)
        # evaporation, then deposit Q/L on both directions of every edge used
        self.tau *= 1 - self.p["rho"]
        a, b = tours.ravel(), np.roll(tours, -1, axis=1).ravel()
        dep = np.repeat(self.p["Q"] / lengths, self.n)
        np.add.at(self.tau, (a, b), dep)
        np.add.at(self.tau, (b, a), dep)
        return tours, lengths

    def trail(self):
        return self.tau

    def strength(self):
        return self.tau
