"""Sprint 23 Core Mathematical Models — Recursive Bayesian/Ridge Utility, Contextual Bandits & Compression.

Compact, inspectable, deterministic numpy-backed models with exact runtime CPU & byte accounting:
  1. `RecursiveBayesRidge`: Exact Sherman-Morrison incremental ridge / Bayesian linear regression
     supporting Greedy, LinUCB (Chu et al. 2011), and Linear Thompson Sampling (Agrawal & Goyal 2013),
     plus optional exponential discounting for non-stationary environments.
  2. `NonStationaryBanditUCB`: Context-free UCB1, Sliding-Window UCB (Garivier & Moulines 2011),
     Discounted UCB (Garivier & Moulines 2011), and Page-Hinkley Change-Detection Reset UCB.
  3. `FactoredBilinearModel`: Low-rank bilinear interaction model `w0 + wc^T c + wa^T a + (U^T c)^T (V^T a)`
     fitted via deterministic alternating ridge regression.
  4. `ReplayBufferRidge` & `ReservoirRidge`: Capacity-bounded memory controls for P4 Pareto analysis.
  5. `paired_perm_ci_explicit`: Paired permutation test + bootstrap 95% CI with explicit denominator
     and speedup-factor separation.
"""
from __future__ import annotations

import json
import math
import random
import statistics
import time
from collections import deque
from typing import Any, Deque, Dict, List, Optional, Sequence, Tuple

import numpy as np


# ---------------------------------------------------------------------------
# 1. Exact Incremental Ridge / Bayesian Linear Regression (Sherman-Morrison)
# ---------------------------------------------------------------------------

class RecursiveBayesRidge:
    """Exact online Bayesian linear / ridge utility learner via sufficient statistics (A, A_inv, b).

    Posterior under Gaussian likelihood y ~ N(x^T theta, sigma^2) and prior theta ~ N(0, (sigma^2 / lam) I):
      - Precision matrix:  A = lam * I + sum_t x_t x_t^T  (d x d)
      - Sufficient RHS:    b = sum_t y_t x_t              (d,)
      - Posterior mean:    theta_hat = A^{-1} b
      - Epistemic std:     s(x) = sigma_hat * sqrt(x^T A^{-1} x)

    Maintains O(d^2) deployable state independent of observation count N (exact sufficient statistic!).
    """

    def __init__(
        self,
        dim: int,
        *,
        lam: float = 2.0,
        sigma_prior: float = 4.0,
        discount_gamma: float = 1.0,
    ) -> None:
        self.dim = int(dim)
        self.lam = float(lam)
        self.sigma_prior = float(sigma_prior)
        self.discount_gamma = float(discount_gamma)

        self.A = self.lam * np.eye(self.dim, dtype=np.float64)
        self.A_inv = (1.0 / self.lam) * np.eye(self.dim, dtype=np.float64)
        self.b = np.zeros(self.dim, dtype=np.float64)
        self.theta = np.zeros(self.dim, dtype=np.float64)

        self.n_obs: int = 0
        self.eff_n: float = 0.0
        self.sum_sq_err: float = 0.0
        self.mgmt_cpu_sec: float = 0.0
        self.update_cpu_sec: float = 0.0
        self.infer_cpu_sec: float = 0.0

    def clone(self) -> "RecursiveBayesRidge":
        cp = RecursiveBayesRidge(
            self.dim, lam=self.lam, sigma_prior=self.sigma_prior, discount_gamma=self.discount_gamma
        )
        cp.A = self.A.copy()
        cp.A_inv = self.A_inv.copy()
        cp.b = self.b.copy()
        cp.theta = self.theta.copy()
        cp.n_obs = self.n_obs
        cp.eff_n = self.eff_n
        cp.sum_sq_err = self.sum_sq_err
        return cp

    def reset(self) -> None:
        self.A = self.lam * np.eye(self.dim, dtype=np.float64)
        self.A_inv = (1.0 / self.lam) * np.eye(self.dim, dtype=np.float64)
        self.b = np.zeros(self.dim, dtype=np.float64)
        self.theta = np.zeros(self.dim, dtype=np.float64)
        self.n_obs = 0
        self.eff_n = 0.0
        self.sum_sq_err = 0.0

    def observe(self, x: Sequence[float] | np.ndarray, y: float) -> None:
        c0 = time.process_time()
        xv = np.asarray(x, dtype=np.float64)
        # Pre-update one-step prediction residual for unbiased online noise variance estimate
        pred_pre = float(xv @ self.theta)
        resid = float(y) - pred_pre
        if self.n_obs > 0:
            self.sum_sq_err = self.discount_gamma * self.sum_sq_err + resid * resid

        if self.discount_gamma >= 1.0 - 1e-12:
            # Exact O(d^2) Sherman-Morrison rank-1 update
            v = self.A_inv @ xv
            denom = 1.0 + float(xv @ v)
            self.A_inv -= np.outer(v, v) / max(1e-12, denom)
            self.A += np.outer(xv, xv)
            self.b += float(y) * xv
            self.theta = self.A_inv @ self.b
            self.eff_n += 1.0
        else:
            g = self.discount_gamma
            self.A = g * self.A + (1.0 - g) * self.lam * np.eye(self.dim, dtype=np.float64) + np.outer(xv, xv)
            self.b = g * self.b + float(y) * xv
            self.A_inv = np.linalg.inv(self.A)
            self.theta = self.A_inv @ self.b
            self.eff_n = g * self.eff_n + 1.0

        self.n_obs += 1
        dt = time.process_time() - c0
        self.update_cpu_sec += dt
        self.mgmt_cpu_sec += dt

    def fit_batch(self, X: np.ndarray, y: np.ndarray) -> None:
        c0 = time.process_time()
        self.reset()
        X_arr = np.asarray(X, dtype=np.float64)
        y_arr = np.asarray(y, dtype=np.float64)
        if len(y_arr) > 0:
            self.A = self.lam * np.eye(self.dim, dtype=np.float64) + X_arr.T @ X_arr
            self.b = X_arr.T @ y_arr
            self.A_inv = np.linalg.inv(self.A)
            self.theta = self.A_inv @ self.b
            preds = X_arr @ self.theta
            self.sum_sq_err = float(np.sum((y_arr - preds) ** 2))
            self.n_obs = len(y_arr)
            self.eff_n = float(len(y_arr))
        dt = time.process_time() - c0
        self.update_cpu_sec += dt
        self.mgmt_cpu_sec += dt

    def sigma_hat(self) -> float:
        """Empirical Bayes residual std estimate shrunk smoothly toward sigma_prior."""
        prior_w = 4.0
        var_est = (prior_w * (self.sigma_prior ** 2) + self.sum_sq_err) / (prior_w + max(0.0, self.eff_n))
        return math.sqrt(max(1e-6, var_est))

    def predict_mean_and_std(self, x: Sequence[float] | np.ndarray) -> Tuple[float, float]:
        c0 = time.process_time()
        xv = np.asarray(x, dtype=np.float64)
        mu = float(xv @ self.theta)
        quad = float(xv @ (self.A_inv @ xv))
        sd = self.sigma_hat() * math.sqrt(max(1e-12, quad))
        dt = time.process_time() - c0
        self.infer_cpu_sec += dt
        self.mgmt_cpu_sec += dt
        return mu, sd

    def predict_batch(self, X: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        c0 = time.process_time()
        X_arr = np.asarray(X, dtype=np.float64)
        mu = X_arr @ self.theta
        # diag(X A_inv X^T) = sum((X @ A_inv) * X, axis=1)
        quad = np.sum((X_arr @ self.A_inv) * X_arr, axis=1)
        sd = self.sigma_hat() * np.sqrt(np.maximum(1e-12, quad))
        dt = time.process_time() - c0
        self.infer_cpu_sec += dt
        self.mgmt_cpu_sec += dt
        return mu, sd

    def select_action(
        self,
        X_candidates: np.ndarray,
        *,
        mode: str = "UCB",  # GREEDY | UCB | THOMPSON
        alpha: float = 0.85,
        v_scale: float = 0.65,
        rng: Optional[random.Random] = None,
    ) -> Tuple[int, np.ndarray]:
        c0 = time.process_time()
        X_arr = np.asarray(X_candidates, dtype=np.float64)
        n_c = len(X_arr)
        if mode == "GREEDY":
            scores = X_arr @ self.theta
            best = int(np.argmax(scores))
        elif mode == "UCB":
            mu = X_arr @ self.theta
            quad = np.sum((X_arr @ self.A_inv) * X_arr, axis=1)
            sd = self.sigma_hat() * np.sqrt(np.maximum(1e-12, quad))
            scores = mu + alpha * sd
            best = int(np.argmax(scores))
        elif mode == "THOMPSON":
            # Symmetric PSD Cholesky draw using deterministic Python RNG seeded Gaussian vector
            sym_cov = 0.5 * (self.A_inv + self.A_inv.T) + 1e-10 * np.eye(self.dim)
            L = np.linalg.cholesky(sym_cov)
            r = rng if rng is not None else random.Random(0)
            z = np.array([r.gauss(0.0, 1.0) for _ in range(self.dim)], dtype=np.float64)
            theta_tilde = self.theta + (v_scale * self.sigma_hat()) * (L @ z)
            scores = X_arr @ theta_tilde
            best = int(np.argmax(scores))
        else:
            raise ValueError(f"Unknown acquisition mode: {mode}")
        dt = time.process_time() - c0
        self.infer_cpu_sec += dt
        self.mgmt_cpu_sec += dt
        return best, scores

    def parameter_count(self) -> int:
        # Deployable sufficient statistics: upper triangle of A_inv (d*(d+1)/2) + b (d) + theta (d) + 3 scalars
        return self.dim * (self.dim + 1) // 2 + 2 * self.dim + 3

    def serialized_bytes(self) -> int:
        # Exact binary float64 size for deployable runtime state (upper triangle of A_inv + b + theta + metadata)
        return self.parameter_count() * 8 + 32


# ---------------------------------------------------------------------------
# 2. Conventional Non-Stationary Context-Free Bandits (UCB1 / SW-UCB / D-UCB / Reset-UCB)
# ---------------------------------------------------------------------------

class NonStationaryBanditUCB:
    """Established context-free UCB baselines for P1 and P3:
      - UCB1 (Auer et al. 2002 / Fialho AOS)
      - SW_UCB (Sliding-Window UCB, Garivier & Moulines 2011)
      - D_UCB  (Discounted UCB, Garivier & Moulines 2011)
      - PH_RESET_UCB (Page-Hinkley Change-Detection Reset UCB, Page 1954 / Zhao et al. 2020)
    """

    def __init__(
        self,
        n_arms: int,
        *,
        mode: str = "UCB1",  # UCB1 | SW_UCB | D_UCB | PH_RESET_UCB
        c_ucb: float = 1.2,
        window: int = 24,
        gamma: float = 0.90,
        ph_delta: float = 0.08,
        ph_lambda: float = 1.6,
    ) -> None:
        self.n_arms = int(n_arms)
        self.mode = mode
        self.c_ucb = float(c_ucb)
        self.window = int(window)
        self.gamma = float(gamma)
        self.ph_delta = float(ph_delta)
        self.ph_lambda = float(ph_lambda)

        self.counts = [0.0] * self.n_arms
        self.sums = [0.0] * self.n_arms
        self.total_pulls: float = 0.0
        self.history: Deque[Tuple[int, float]] = deque(maxlen=self.window)
        self.ph_mean = [0.0] * self.n_arms
        self.ph_n = [0] * self.n_arms
        self.ph_cum = [0.0] * self.n_arms
        self.ph_min = [0.0] * self.n_arms
        self.resets: int = 0
        self.mgmt_cpu_sec: float = 0.0

    def reset(self) -> None:
        self.counts = [0.0] * self.n_arms
        self.sums = [0.0] * self.n_arms
        self.total_pulls = 0.0
        self.history.clear()
        self.ph_mean = [0.0] * self.n_arms
        self.ph_n = [0] * self.n_arms
        self.ph_cum = [0.0] * self.n_arms
        self.ph_min = [0.0] * self.n_arms

    def select(self, available: Sequence[int], rng: Optional[random.Random] = None) -> int:
        c0 = time.process_time()
        if self.mode == "SW_UCB":
            cnts = [0.0] * self.n_arms
            sm = [0.0] * self.n_arms
            for a, r in self.history:
                cnts[a] += 1.0
                sm[a] += r
            tot = max(1.0, float(len(self.history)))
        else:
            cnts = self.counts
            sm = self.sums
            tot = max(1.0, self.total_pulls)

        untried = [a for a in available if cnts[a] <= 1e-9]
        if untried:
            chosen = rng.choice(untried) if rng is not None else untried[0]
            self.mgmt_cpu_sec += time.process_time() - c0
            return chosen

        log_t = math.log(tot + 1.0)
        best_a = available[0]
        best_sc = -1e18
        for a in available:
            sc = (sm[a] / cnts[a]) + self.c_ucb * math.sqrt(log_t / cnts[a])
            if sc > best_sc:
                best_sc = sc
                best_a = a
        self.mgmt_cpu_sec += time.process_time() - c0
        return best_a

    def update(self, arm: int, reward: float) -> bool:
        """Update bandit state; returns True if change-point reset triggered."""
        c0 = time.process_time()
        triggered = False
        r = float(reward)
        if self.mode == "D_UCB":
            for i in range(self.n_arms):
                self.counts[i] *= self.gamma
                self.sums[i] *= self.gamma
            self.counts[arm] += 1.0
            self.sums[arm] += r
            self.total_pulls = self.gamma * self.total_pulls + 1.0
        elif self.mode == "SW_UCB":
            self.history.append((arm, r))
            self.total_pulls += 1.0
        elif self.mode == "PH_RESET_UCB":
            # Page-Hinkley two-sided/drop detector on arm reward stream
            self.ph_n[arm] += 1
            n_a = self.ph_n[arm]
            self.ph_mean[arm] += (r - self.ph_mean[arm]) / n_a
            # Detect downward shift (performance drop)
            self.ph_cum[arm] += (self.ph_mean[arm] - r - self.ph_delta)
            if self.ph_cum[arm] < self.ph_min[arm]:
                self.ph_min[arm] = self.ph_cum[arm]
            if n_a >= 4 and (self.ph_cum[arm] - self.ph_min[arm]) > self.ph_lambda:
                self.reset()
                self.resets += 1
                triggered = True
            self.counts[arm] += 1.0
            self.sums[arm] += r
            self.total_pulls += 1.0
        else:
            self.counts[arm] += 1.0
            self.sums[arm] += r
            self.total_pulls += 1.0
        self.mgmt_cpu_sec += time.process_time() - c0
        return triggered


# ---------------------------------------------------------------------------
# 3. Factored Low-Rank Bilinear Interaction Model (P2 & P4)
# ---------------------------------------------------------------------------

class FactoredBilinearModel:
    """Low-rank bilinear model: y_hat(c, a) = w0 + w_c^T c + w_a^T a + (U^T c)^T (V^T a).

    Parameters: 1 + d_c + d_a + rank * (d_c + d_a), strictly compact vs d_c * d_a full outer product!
    Fitted deterministically via regularized alternating least squares (ALS).
    """

    def __init__(self, d_ctx: int, d_act: int, *, rank: int = 2, lam: float = 2.0, seed: int = 20261206) -> None:
        self.d_ctx = int(d_ctx)
        self.d_act = int(d_act)
        self.rank = int(rank)
        self.lam = float(lam)
        self.seed = int(seed)

        self.w0: float = 0.0
        self.w_c = np.zeros(self.d_ctx, dtype=np.float64)
        self.w_a = np.zeros(self.d_act, dtype=np.float64)
        self.U = np.zeros((self.d_ctx, self.rank), dtype=np.float64)
        self.V = np.zeros((self.d_act, self.rank), dtype=np.float64)
        self.mgmt_cpu_sec: float = 0.0

    def fit(self, C: np.ndarray, A: np.ndarray, y: np.ndarray, n_iters: int = 12) -> None:
        c0 = time.process_time()
        C_arr = np.asarray(C, dtype=np.float64)
        A_arr = np.asarray(A, dtype=np.float64)
        y_arr = np.asarray(y, dtype=np.float64)
        n = len(y_arr)
        if n == 0:
            self.mgmt_cpu_sec += time.process_time() - c0
            return

        # Step 1: fit additive linear baseline [1, C, A]
        X_add = np.hstack([np.ones((n, 1)), C_arr, A_arr])
        d_add = X_add.shape[1]
        reg = self.lam * np.eye(d_add)
        reg[0, 0] = 1e-6
        w_add = np.linalg.solve(X_add.T @ X_add + reg, X_add.T @ y_arr)
        self.w0 = float(w_add[0])
        self.w_c = w_add[1 : 1 + self.d_ctx]
        self.w_a = w_add[1 + self.d_ctx :]

        # Step 2: fit low-rank bilinear residual y_res = sum_r (c^T u_r)(a^T v_r)
        y_res = y_arr - (X_add @ w_add)
        rng = np.random.default_rng(self.seed)
        U = rng.normal(0.0, 0.15, size=(self.d_ctx, self.rank))
        V = rng.normal(0.0, 0.15, size=(self.d_act, self.rank))

        for _ in range(n_iters):
            # Solve for U (d_ctx * rank) holding V fixed
            AV = A_arr @ V  # (n, rank)
            Z_u = np.hstack([C_arr * AV[:, r : r + 1] for r in range(self.rank)])
            u_flat = np.linalg.solve(Z_u.T @ Z_u + self.lam * np.eye(self.d_ctx * self.rank), Z_u.T @ y_res)
            U = u_flat.reshape(self.rank, self.d_ctx).T

            # Solve for V (d_act * rank) holding U fixed
            CU = C_arr @ U  # (n, rank)
            Z_v = np.hstack([A_arr * CU[:, r : r + 1] for r in range(self.rank)])
            v_flat = np.linalg.solve(Z_v.T @ Z_v + self.lam * np.eye(self.d_act * self.rank), Z_v.T @ y_res)
            V = v_flat.reshape(self.rank, self.d_act).T

        self.U = U
        self.V = V
        self.mgmt_cpu_sec += time.process_time() - c0

    def predict(self, C: np.ndarray, A: np.ndarray) -> np.ndarray:
        c0 = time.process_time()
        C_arr = np.atleast_2d(np.asarray(C, dtype=np.float64))
        A_arr = np.atleast_2d(np.asarray(A, dtype=np.float64))
        add = self.w0 + C_arr @ self.w_c + A_arr @ self.w_a
        bilin = np.sum((C_arr @ self.U) * (A_arr @ self.V), axis=1)
        self.mgmt_cpu_sec += time.process_time() - c0
        return add + bilin

    def parameter_count(self) -> int:
        return 1 + self.d_ctx + self.d_act + self.rank * (self.d_ctx + self.d_act)

    def serialized_bytes(self) -> int:
        return self.parameter_count() * 8 + 32


# ---------------------------------------------------------------------------
# 4. Capacity-Bounded Replay Buffer & Reservoir Ridge (P4 Compression Controls)
# ---------------------------------------------------------------------------

class ReplayBufferRidge:
    """Fixed-capacity FIFO replay buffer refitting ridge on retained observations."""

    def __init__(self, dim: int, capacity: int, *, lam: float = 2.0) -> None:
        self.dim = int(dim)
        self.capacity = int(capacity)
        self.lam = float(lam)
        self.buf: Deque[Tuple[np.ndarray, float]] = deque(maxlen=self.capacity)
        self.model = RecursiveBayesRidge(dim, lam=lam)

    def observe(self, x: Sequence[float] | np.ndarray, y: float) -> None:
        self.buf.append((np.asarray(x, dtype=np.float64).copy(), float(y)))

    def refit(self) -> None:
        if not self.buf:
            return
        X = np.vstack([p[0] for p in self.buf])
        y = np.array([p[1] for p in self.buf], dtype=np.float64)
        self.model.fit_batch(X, y)

    def serialized_bytes(self) -> int:
        return len(self.buf) * (self.dim + 1) * 8 + self.model.serialized_bytes()


class ReservoirRidge:
    """Fixed-capacity uniform reservoir sampling (Vitter 1985 Algorithm R) + ridge."""

    def __init__(self, dim: int, capacity: int, *, lam: float = 2.0, seed: int = 20261206) -> None:
        self.dim = int(dim)
        self.capacity = int(capacity)
        self.lam = float(lam)
        self.rng = random.Random(seed)
        self.buf: List[Tuple[np.ndarray, float]] = []
        self.n_seen: int = 0
        self.model = RecursiveBayesRidge(dim, lam=lam)

    def observe(self, x: Sequence[float] | np.ndarray, y: float) -> None:
        self.n_seen += 1
        item = (np.asarray(x, dtype=np.float64).copy(), float(y))
        if len(self.buf) < self.capacity:
            self.buf.append(item)
        else:
            j = self.rng.randrange(self.n_seen)
            if j < self.capacity:
                self.buf[j] = item

    def refit(self) -> None:
        if not self.buf:
            return
        X = np.vstack([p[0] for p in self.buf])
        y = np.array([p[1] for p in self.buf], dtype=np.float64)
        self.model.fit_batch(X, y)

    def serialized_bytes(self) -> int:
        return len(self.buf) * (self.dim + 1) * 8 + self.model.serialized_bytes()


# ---------------------------------------------------------------------------
# 5. Paired Permutation Test + Bootstrap CI (Explicit Denominator & Speedup)
# ---------------------------------------------------------------------------

def paired_perm_ci_explicit(
    a_vals: Sequence[float],
    b_vals: Sequence[float],
    *,
    lower_is_better: bool = True,
    seed: int = 20261206,
    n_perm: int = 5000,
    n_boot: int = 2000,
) -> Dict[str, Any]:
    """Two-sided paired sign-flip permutation test + bootstrap 95% CI comparing candidate A vs baseline B.

    Strictly separates:
      - `rel_improvement_pct_over_B`: 100 * (mean_B - mean_A) / |mean_B| (if lower_is_better)
                                   or 100 * (mean_A - mean_B) / |mean_B| (if higher_is_better)
      - `speedup_factor_B_over_A`:    mean_B / mean_A (only meaningful for positive lower-is-better costs)
    """
    n = len(a_vals)
    assert n == len(b_vals) and n >= 2
    la = [float(x) for x in a_vals]
    lb = [float(x) for x in b_vals]
    deltas = [(b - a) if lower_is_better else (a - b) for a, b in zip(la, lb)]
    obs = sum(deltas) / n
    sd = statistics.stdev(deltas)

    rng = random.Random(seed)
    ext = 0
    for _ in range(n_perm):
        s = sum((d if rng.random() < 0.5 else -d) for d in deltas) / n
        if abs(s) >= abs(obs) - 1e-12:
            ext += 1
    p_val = (ext + 1.0) / (n_perm + 1.0)

    bs_abs: List[float] = []
    bs_rel: List[float] = []
    for _ in range(n_boot):
        idxs = [rng.randrange(n) for _ in range(n)]
        sa = sum(la[i] for i in idxs) / n
        sb = sum(lb[i] for i in idxs) / n
        ds = (sb - sa) if lower_is_better else (sa - sb)
        bs_abs.append(ds)
        bs_rel.append(100.0 * ds / max(1e-9, abs(sb)))
    bs_abs.sort()
    bs_rel.sort()

    mean_a = sum(la) / n
    mean_b = sum(lb) / n
    rel_pct = 100.0 * obs / max(1e-9, abs(mean_b))
    out: Dict[str, Any] = {
        "n_units": n,
        "mean_A": round(mean_a, 5),
        "mean_B_baseline": round(mean_b, 5),
        "delta_mean_favorable": round(obs, 5),
        "delta_sd": round(sd, 5),
        "rel_improvement_pct_over_B": round(rel_pct, 2),
        "abs_ci95": [round(bs_abs[int(0.025 * n_boot)], 5), round(bs_abs[int(0.975 * n_boot)], 5)],
        "rel_ci95_pct_over_B": [round(bs_rel[int(0.025 * n_boot)], 2), round(bs_rel[int(0.975 * n_boot)], 2)],
        "p_perm_two_sided": round(p_val, 6),
    }
    if lower_is_better and mean_a > 1e-9 and mean_b > 0:
        out["speedup_factor_B_over_A"] = round(mean_b / mean_a, 4)
    return out
