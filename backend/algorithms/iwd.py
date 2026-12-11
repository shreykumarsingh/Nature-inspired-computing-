"""Intelligent Water Drops (Shah-Hosseini, 2009).

A drop at city i moves to unvisited city j with probability
    p_ij ∝ 1 / (ε + g(soil_ij)),   g shifts soil by its minimum when that is negative.
On the move:
    vel   += a_v / (b_v + c_v · soil_ij²)
    Δsoil  = a_s / (b_s + c_s · time²),   time = d_ij / vel
    soil_ij ← (1-ρn)·soil_ij − ρn·Δsoil,  and the drop carries Δsoil.
After all drops finish, the iteration-best drop's path:
    soil_ij ← (1+ρ_IWD)·soil_ij − ρ_IWD · soil_carried / (N-1)
"""
import numpy as np

from .base import Optimizer, roulette


class WaterDrops(Optimizer):
    SPEC = {
        "agents": (52, 5, 150, 1, "Drops"),
        "init_soil": (10000.0, 100, 20000, 100, "Initial soil"),
        "init_vel": (200.0, 1, 500, 1, "Initial velocity"),
        "rho_n": (0.9, 0.05, 0.95, 0.05, "ρn local soil update"),
        "rho_iwd": (0.9, 0.05, 0.95, 0.05, "ρ_IWD global update"),
    }
    FIXED = {"a_v": 1.0, "b_v": 0.01, "c_v": 1.0, "a_s": 1.0, "b_s": 0.01, "c_s": 1.0, "eps": 0.01}

    def __init__(self, D, params=None, seed=1):
        super().__init__(D, params, seed)
        self.soil = np.full(D.shape, self.p["init_soil"])

    def weights(self, cur, mask):
        S = self.soil[cur]
        mn = np.where(mask, S, np.inf).min(1, keepdims=True)
        g = np.where(mn < 0, S - mn, S)
        return mask / (self.p["eps"] + g)

    def iterate(self):
        p = self.p
        tours, mask = self.start_tours()
        m = len(tours)
        rows = np.arange(m)
        vel = np.full(m, p["init_vel"])
        carried = np.zeros(m)
        for s in range(1, self.n):  # all drops take one step together, as in the paper
            cur = tours[:, s - 1]
            nxt = roulette(self.weights(cur, mask), self.rng)
            vel += p["a_v"] / (p["b_v"] + p["c_v"] * self.soil[cur, nxt] ** 2)
            t = self.D[cur, nxt] / np.maximum(vel, p["eps"])
            ds = p["a_s"] / (p["b_s"] + p["c_s"] * t ** 2)
            for i, j, d in zip(cur, nxt, ds):  # drops on the same edge each remove soil in turn
                self.soil[i, j] = self.soil[j, i] = (1 - p["rho_n"]) * self.soil[i, j] - p["rho_n"] * d
            carried += ds
            tours[:, s] = nxt
            mask[rows, nxt] = False
        lengths = self.lengths(tours)
        ib = int(lengths.argmin())
        a, b = tours[ib], np.roll(tours[ib], -1)
        self.soil[a, b] = (1 + p["rho_iwd"]) * self.soil[a, b] - p["rho_iwd"] * carried[ib] / (self.n - 1)
        self.soil[b, a] = self.soil[a, b]
        return tours, lengths

    def trail(self):
        return self.soil

    def strength(self):
        return -self.soil  # less soil = stronger path
