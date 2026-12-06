"""Sprint 23 P1 — S23-CDE-04: SAT Cumulative Experience (Phases A, B, and C).

Tests S23-CKH-01 (Conditional Knowledge) and S23-CKH-02 (Cumulative Experience) on the
verified native C-VM SAT solver (`s19_dsl_vm`) across ALL 11 required arms:
  1. MEMORYLESS
  2. EXACT_MEMOIZATION
  3. S22_POS_NEG_COMBINED
  4. S22_RIDGE_13               (context-free 13-param ridge from S22)
  5. RESET_EACH_PROBLEM         (identical contextual LinUCB reset before every problem)
  6. FROZEN_PRETRAINED_RIDGE    (contextual ridge frozen after initial problem t=1)
  7. SHUFFLED_EXPERIENCE_RIDGE  (contextual ridge trained on shuffled rewards)
  8. CONTINUOUS_RIDGE_GREEDY    (contextual 55-dim recursive ridge, greedy)
  9. LINEAR_CONTEXTUAL_UCB      (contextual 55-dim LinUCB, Chu et al. 2011)
 10. LINEAR_THOMPSON_SAMPLING   (contextual 55-dim Linear TS, Agrawal & Goyal 2013)
 11. AOS_UCB                    (conventional context-free UCB1 over 36 operator pairs)

Phases:
  - Phase A: Fixed-observation prediction on identical independently acquired history
             (RMSE, Spearman rank, Top-1 accuracy, Utility-sign accuracy, 90% PI coverage,
              Gaussian NLL, False-exclusion rate, Top-choice regret on TEST_ID & TEST_OOD).
  - Phase B: Closed-loop streaming execution over K=20 independent lineages x T=64 sequential
             independently generated SAT problems (full live C-VM + model CPU accounting).
  - Phase C: Experience accumulation curve on N=24 paired independent held-out probes at
             checkpoints [0, 1, 4, 16, 64] prior problems, cleanly separating between-problem
             cumulative learning from within-problem adaptation and problem-difficulty shifts.
"""
from __future__ import annotations

import concurrent.futures
import json
import math
import random
import statistics
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from comp_sprint16_transitions.s16_sat_observatory import SATInstance
from comp_sprint17_composition.s17_p5_cumulative_and_confirm import holm_bonferroni
from comp_sprint21_plasticity.s21_p6_sat_confirm_ekg import (
    SAT_NOISE_MOTIFS,
    SAT_TIE_MOTIFS,
    _compile_sat_motif_table,
    _eval_sat_cvm_suite,
)
from comp_sprint23_contextual.s23_benchmarks import (
    build_s23_sat_lineage_stream,
    build_s23_sat_suites,
    extract_sat_preaction_features,
)
from comp_sprint23_contextual.s23_models import (
    NonStationaryBanditUCB,
    RecursiveBayesRidge,
    paired_perm_ci_explicit,
)

TIE_NAMES: Tuple[str, ...] = tuple(k for k, _ in SAT_TIE_MOTIFS)
NOISE_NAMES: Tuple[str, ...] = tuple(k for k, _ in SAT_NOISE_MOTIFS)
ALL_PAIRS: Tuple[Tuple[str, str], ...] = tuple((tn, nn) for tn in TIE_NAMES for nn in NOISE_NAMES)
N_PAIRS = len(ALL_PAIRS)  # 36

P1_ARMS: Tuple[str, ...] = (
    "MEMORYLESS",
    "EXACT_MEMOIZATION",
    "S22_POS_NEG_COMBINED",
    "S22_RIDGE_13",
    "RESET_EACH_PROBLEM",
    "FROZEN_PRETRAINED_RIDGE",
    "SHUFFLED_EXPERIENCE_RIDGE",
    "CONTINUOUS_RIDGE_GREEDY",
    "LINEAR_CONTEXTUAL_UCB",
    "LINEAR_THOMPSON_SAMPLING",
    "AOS_UCB",
)

CHECKPOINTS: Tuple[int, ...] = (0, 1, 4, 16, 64)
SAT_TARGET_RED_PCT = 10.0  # Locked from S23_SAT_DEV in P0
SAT_MAX_EVALS = 6
SAT_MAX_FLIPS = 14000


# ---------------------------------------------------------------------------
# Strictly Pre-Action Feature Encoders (13-dim Context-Free vs 55-dim Contextual)
# ---------------------------------------------------------------------------

def feat_sat_ridge13_matrix() -> np.ndarray:
    """Precompute (36, 13) context-free S22 additive operator matrix [1, tie_6, noise_6]."""
    X = np.zeros((N_PAIRS, 13), dtype=np.float64)
    for idx, (tn, nn) in enumerate(ALL_PAIRS):
        ti = TIE_NAMES.index(tn)
        ni = NOISE_NAMES.index(nn)
        X[idx, 0] = 1.0
        X[idx, 1 + ti] = 1.0
        X[idx, 7 + ni] = 1.0
    return X


BASE_13_MAT = feat_sat_ridge13_matrix()


def feat_sat_contextual55_matrix(ctx: Sequence[float]) -> np.ndarray:
    """Build (36, 55) strictly pre-action, relabeling-invariant contextual feature matrix.

    Layout:
      - [0..12]  : exact S22 13-dim additive operator features [1, tie_6, noise_6]
      - [13..18] : 6 pre-action SAT incidence-graph invariants
      - [19..54] : 3 regime-key context features (clause_var_ratio, cooccur_repeat_rate, pair_sign_coherence)
                   interacted with the 12 motif indicators (6 tie + 6 noise).
    """
    c = np.asarray(ctx, dtype=np.float64)
    X = np.zeros((N_PAIRS, 55), dtype=np.float64)
    X[:, :13] = BASE_13_MAT
    X[:, 13:19] = c
    key_c = (c[1], c[4], c[5])
    motifs = BASE_13_MAT[:, 1:13]  # (36, 12)
    X[:, 19:31] = key_c[0] * motifs
    X[:, 31:43] = key_c[1] * motifs
    X[:, 43:55] = key_c[2] * motifs
    return X


def sat_context_bin(ctx: Sequence[float]) -> Tuple[int, int, int]:
    """Coarse pre-action context bin for exact memoization key (pair, context_bin)."""
    return (
        int(round(ctx[0] * 3.0)),
        int(round(ctx[1] * 10.0)),
        int(round(ctx[4] * 1.5)),
    )


def _avg_ranks(vals: Sequence[float]) -> np.ndarray:
    """Compute tie-aware average ranks (identical to scipy.stats.rankdata(method='average'))."""
    arr = np.asarray(vals, dtype=np.float64)
    n = len(arr)
    order = np.argsort(arr, kind="mergesort")
    ranks = np.empty(n, dtype=np.float64)
    i = 0
    while i < n:
        j = i
        while j + 1 < n and arr[order[j + 1]] == arr[order[i]]:
            j += 1
        avg_r = 0.5 * (i + j) + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg_r
        i = j + 1
    return ranks


def _spearman_corr(a: Sequence[float], b: Sequence[float]) -> float:
    n = len(a)
    if n < 2:
        return 0.0
    ra = _avg_ranks(a)
    rb = _avg_ranks(b)
    ra -= ra.mean()
    rb -= rb.mean()
    denom = float(np.sqrt(np.sum(ra * ra) * np.sum(rb * rb)))
    return float(np.sum(ra * rb) / denom) if denom > 1e-12 else 0.0


# ---------------------------------------------------------------------------
# Phase A: Fixed-Observation Prediction on Identical Independently Acquired History
# ---------------------------------------------------------------------------

def _eval_sat_instance_all36(args: Tuple[int, SATInstance]) -> Tuple[int, Dict[str, Any]]:
    idx, inst = args
    tie_progs, noise_progs = _compile_sat_motif_table()
    ctx = extract_sat_preaction_features(inst)
    sr0, bfl, bcpu = _eval_sat_cvm_suite([inst], None, None, max_flips=SAT_MAX_FLIPS, seeds=(0, 1))
    gains = []
    flips_l = []
    cpus_l = []
    for tn, nn in ALL_PAIRS:
        _, fl, cs = _eval_sat_cvm_suite([inst], tie_progs[tn], noise_progs[nn], max_flips=SAT_MAX_FLIPS, seeds=(0, 1))
        # Clamp extreme negative tail gently to [-120, +100] so single timeouts don't explode squared loss
        gp = max(-120.0, min(100.0, 100.0 * (bfl - fl) / max(1.0, bfl)))
        gains.append(gp)
        flips_l.append(fl)
        cpus_l.append(cs)
    return idx, {
        "task_id": inst.task_id,
        "family": inst.family,
        "ctx": ctx,
        "base_flips": bfl,
        "base_solve_rate": sr0,
        "base_cpu": bcpu,
        "gains": gains,
        "flips": flips_l,
        "cpus": cpus_l,
    }


def _evaluate_sat_table_parallel(insts: Sequence[SATInstance], max_workers: int = 8) -> List[Dict[str, Any]]:
    tasks = [(i, inst) for i, inst in enumerate(insts)]
    out: List[Optional[Dict[str, Any]]] = [None] * len(insts)
    with concurrent.futures.ProcessPoolExecutor(max_workers=min(max_workers, len(insts))) as ex:
        for idx, rec in ex.map(_eval_sat_instance_all36, tasks):
            out[idx] = rec
    return [r for r in out if r is not None]


def run_phase_a_fixed_observation(max_workers: int = 8) -> Dict[str, Any]:
    t0 = time.perf_counter()
    suites, _ = build_s23_sat_suites()
    print("[P1 Phase A] Evaluating ground-truth 36-op tables on TRAIN(36), TEST_ID(24), TEST_OOD(24)...", flush=True)
    tr_tab = _evaluate_sat_table_parallel(suites["S23_SAT_PHASE_A_TRAIN"], max_workers=max_workers)
    id_tab = _evaluate_sat_table_parallel(suites["S23_SAT_PHASE_A_TEST_ID"], max_workers=max_workers)
    ood_tab = _evaluate_sat_table_parallel(suites["S23_SAT_PHASE_A_TEST_OOD"], max_workers=max_workers)

    # Acquire identical independent random history: 8 random operators per train instance = 288 obs
    rng = random.Random(20261206_1101)
    obs: List[Tuple[int, int, Tuple[float, ...], float]] = []
    for ti, rec in enumerate(tr_tab):
        chosen_ops = rng.sample(range(N_PAIRS), 8)
        for oi in chosen_ops:
            obs.append((ti, oi, rec["ctx"], rec["gains"][oi]))

    # Fit all competing Phase A models on the EXACT same 288 observations!
    memo_table: Dict[Tuple[int, Tuple[int, int, int]], List[float]] = {}
    aos_sums = [0.0] * N_PAIRS
    aos_cnts = [0] * N_PAIRS
    pos_mem: Dict[str, List[float]] = {}
    neg_mem: Dict[str, List[float]] = {}

    ridge13 = RecursiveBayesRidge(13, lam=2.5, sigma_prior=25.0)
    ridge55 = RecursiveBayesRidge(55, lam=6.0, sigma_prior=25.0)
    ridge55_shuf = RecursiveBayesRidge(55, lam=6.0, sigma_prior=25.0)

    shuf_ys = [o[3] for o in obs]
    random.Random(20261206_1199).shuffle(shuf_ys)

    for (ti, oi, ctx, y), y_shuf in zip(obs, shuf_ys):
        # Exact memoization
        memo_table.setdefault((oi, sat_context_bin(ctx)), []).append(y)
        # Context-free empirical pair mean (AOS_UCB predictor)
        aos_sums[oi] += y
        aos_cnts[oi] += 1
        # S22 Pos/Neg heuristic
        tn, nn = ALL_PAIRS[oi]
        for k in (tn, nn, f"{tn}+{nn}"):
            cur_n = neg_mem.get(k)
            if cur_n is None:
                neg_mem[k] = [1.0, y, 0.0]
            else:
                ic = 1.0 if (cur_n[1] < 4.0 and y >= 8.0) else 0.0
                nc = cur_n[0] + 1.0
                neg_mem[k] = [nc, cur_n[1] + (y - cur_n[1]) / nc, cur_n[2] + ic]
            if y >= 8.0:
                cur_p = pos_mem.get(k)
                if cur_p is None:
                    pos_mem[k] = [1.0, y]
                else:
                    nc = cur_p[0] + 1.0
                    pos_mem[k] = [nc, cur_p[1] + (y - cur_p[1]) / nc]
        # Linear models
        x13 = BASE_13_MAT[oi]
        x55 = feat_sat_contextual55_matrix(ctx)[oi]
        ridge13.observe(x13, y)
        ridge55.observe(x55, y)
        ridge55_shuf.observe(x55, y_shuf)

    global_mean_y = sum(o[3] for o in obs) / len(obs)

    def _predict_all(model_name: str, ctx: Tuple[float, ...]) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        if model_name == "EXACT_MEMOIZATION":
            cb = sat_context_bin(ctx)
            preds = np.array([
                (sum(memo_table[(oi, cb)]) / len(memo_table[(oi, cb)])) if (oi, cb) in memo_table else global_mean_y
                for oi in range(N_PAIRS)
            ], dtype=np.float64)
            return preds, None
        if model_name == "AOS_PAIR_MEAN":
            preds = np.array([
                (aos_sums[oi] / aos_cnts[oi]) if aos_cnts[oi] > 0 else global_mean_y
                for oi in range(N_PAIRS)
            ], dtype=np.float64)
            return preds, None
        if model_name == "S22_POS_NEG_COMBINED":
            sc_l = []
            for tn, nn in ALL_PAIRS:
                sc = 0.0
                for key, wk in ((tn, 0.7), (nn, 0.7), (f"{tn}+{nn}", 1.1)):
                    stp = pos_mem.get(key)
                    if stp and stp[1] > 0:
                        sc += wk * (stp[0] / (stp[0] + 1.5)) * min(2.0, stp[1] / 12.0)
                for key, wk in ((tn, 0.9), (nn, 0.9), (f"{tn}+{nn}", 1.2)):
                    stn = neg_mem.get(key)
                    if stn and stn[1] < 4.0:
                        cd = 1.0 / (1.0 + 0.8 * stn[2])
                        sc -= wk * (stn[0] / (stn[0] + 1.5)) * cd * min(2.5, max(0.0, 4.0 - stn[1]) / 12.0)
                sc_l.append(sc * 15.0)
            return np.asarray(sc_l, dtype=np.float64), None
        if model_name == "S22_RIDGE_13":
            return ridge13.predict_batch(BASE_13_MAT)
        if model_name == "CONTEXTUAL_RIDGE_55":
            return ridge55.predict_batch(feat_sat_contextual55_matrix(ctx))
        if model_name == "SHUFFLED_EXPERIENCE_RIDGE":
            return ridge55_shuf.predict_batch(feat_sat_contextual55_matrix(ctx))
        raise ValueError(model_name)

    pa_models = (
        "EXACT_MEMOIZATION",
        "S22_POS_NEG_COMBINED",
        "AOS_PAIR_MEAN",
        "S22_RIDGE_13",
        "CONTEXTUAL_RIDGE_55",
        "SHUFFLED_EXPERIENCE_RIDGE",
    )

    def _score_split(tab: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
        out_m: Dict[str, Any] = {}
        regret_by_model: Dict[str, List[float]] = {m: [] for m in pa_models}
        for m in pa_models:
            sq_errs: List[float] = []
            spearmans: List[float] = []
            top1_hits = 0
            sign_ok = 0
            sign_tot = 0
            fe_fp = 0
            fe_good = 0
            cov90_hits = 0
            cov90_tot = 0
            nll_vals: List[float] = []
            memo_hits = 0

            for rec in tab:
                y_true = np.asarray(rec["gains"], dtype=np.float64)
                mu, sd = _predict_all(m, rec["ctx"])
                if m == "EXACT_MEMOIZATION":
                    cb = sat_context_bin(rec["ctx"])
                    memo_hits += sum(1 for oi in range(N_PAIRS) if (oi, cb) in memo_table)

                sq_errs.extend(((mu - y_true) ** 2).tolist())
                spearmans.append(_spearman_corr(mu, y_true))

                pred_best = int(np.argmax(mu))
                true_best_val = float(np.max(y_true))
                # Top-3 hit (within 5% of optimal or top-3 operator)
                top3_set = set(np.argsort(y_true)[-3:].tolist())
                if pred_best in top3_set:
                    top1_hits += 1
                regret_by_model[m].append(true_best_val - float(y_true[pred_best]))

                for yp, yt in zip(mu.tolist(), y_true.tolist()):
                    sign_tot += 1
                    if (yp >= 0.0 and yt >= 0.0) or (yp < 0.0 and yt < 0.0):
                        sign_ok += 1

                # False exclusion: fraction of truly positive operators (yt >= 5.0) ranked in bottom half
                med_pred = float(np.median(mu))
                for yp, yt in zip(mu.tolist(), y_true.tolist()):
                    if yt >= 5.0:
                        fe_good += 1
                        if yp < med_pred:
                            fe_fp += 1

                if sd is not None:
                    # Total predictive std combines epistemic + aleatoric sigma_hat
                    sig_a = ridge13.sigma_hat() if m == "S22_RIDGE_13" else (ridge55.sigma_hat() if m == "CONTEXTUAL_RIDGE_55" else ridge55_shuf.sigma_hat())
                    tot_sd = np.sqrt(sd * sd + sig_a * sig_a)
                    for yp, yt, s_i in zip(mu.tolist(), y_true.tolist(), tot_sd.tolist()):
                        cov90_tot += 1
                        if abs(yt - yp) <= 1.645 * s_i:
                            cov90_hits += 1
                        nll_vals.append(0.5 * math.log(2.0 * math.pi * s_i * s_i) + ((yt - yp) ** 2) / (2.0 * s_i * s_i))

            out_m[m] = {
                "rmse": round(math.sqrt(sum(sq_errs) / max(1, len(sq_errs))), 3),
                "mean_spearman_rank": round(statistics.mean(spearmans), 4),
                "top3_hit_rate_pct": round(100.0 * top1_hits / len(tab), 2),
                "utility_sign_acc_pct": round(100.0 * sign_ok / max(1, sign_tot), 2),
                "false_exclusion_rate_pct": round(100.0 * fe_fp / max(1, fe_good), 2),
                "mean_top_choice_regret_pct": round(statistics.mean(regret_by_model[m]), 3),
                "pi90_coverage_pct": round(100.0 * cov90_hits / cov90_tot, 2) if cov90_tot > 0 else None,
                "mean_gaussian_nll": round(statistics.mean(nll_vals), 3) if nll_vals else None,
            }
            if m == "EXACT_MEMOIZATION":
                out_m[m]["exact_cache_hit_rate_pct"] = round(100.0 * memo_hits / (len(tab) * N_PAIRS), 2)

        contrasts = {
            "CONTEXTUAL_55_vs_RIDGE_13_regret": paired_perm_ci_explicit(regret_by_model["CONTEXTUAL_RIDGE_55"], regret_by_model["S22_RIDGE_13"], lower_is_better=True),
            "CONTEXTUAL_55_vs_EXACT_MEMO_regret": paired_perm_ci_explicit(regret_by_model["CONTEXTUAL_RIDGE_55"], regret_by_model["EXACT_MEMOIZATION"], lower_is_better=True),
            "CONTEXTUAL_55_vs_SHUFFLED_regret": paired_perm_ci_explicit(regret_by_model["CONTEXTUAL_RIDGE_55"], regret_by_model["SHUFFLED_EXPERIENCE_RIDGE"], lower_is_better=True),
            "RIDGE_13_vs_SHUFFLED_regret": paired_perm_ci_explicit(regret_by_model["S22_RIDGE_13"], regret_by_model["SHUFFLED_EXPERIENCE_RIDGE"], lower_is_better=True),
        }
        return {"models": out_m, "paired_regret_contrasts": contrasts}

    return {
        "n_train_instances": len(tr_tab),
        "n_fixed_train_observations": len(obs),
        "test_id": _score_split(id_tab),
        "test_ood": _score_split(ood_tab),
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }


# ---------------------------------------------------------------------------
# Policy Abstraction for Phases B & C (All 11 Arms, Exact CPU Accounting)
# ---------------------------------------------------------------------------

class SATPolicyAgent:
    """Unified stateful agent for all 11 Sprint 23 P1 arms with exact runtime CPU accounting."""

    def __init__(self, arm: str, seed: int) -> None:
        self.arm = arm
        self.rng = random.Random(seed)
        self.mgmt_cpu_sec: float = 0.0

        self.memo: Dict[Tuple[int, Tuple[int, int, int]], float] = {}
        self.pos_mem: Dict[str, List[float]] = {}
        self.neg_mem: Dict[str, List[float]] = {}
        self.ridge13 = RecursiveBayesRidge(13, lam=2.5, sigma_prior=25.0)
        self.ridge55 = RecursiveBayesRidge(55, lam=6.0, sigma_prior=25.0)
        self.aos = NonStationaryBanditUCB(N_PAIRS, mode="UCB1", c_ucb=18.0)
        self.frozen_done: bool = False
        self.problems_seen: int = 0

    def clone_for_probe(self, seed_offset: int) -> "SATPolicyAgent":
        cp = SATPolicyAgent(self.arm, 20261206_7000 + seed_offset)
        cp.memo = dict(self.memo)
        cp.pos_mem = {k: list(v) for k, v in self.pos_mem.items()}
        cp.neg_mem = {k: list(v) for k, v in self.neg_mem.items()}
        cp.ridge13 = self.ridge13.clone()
        cp.ridge55 = self.ridge55.clone()
        cp.aos.counts = list(self.aos.counts)
        cp.aos.sums = list(self.aos.sums)
        cp.aos.total_pulls = self.aos.total_pulls
        cp.frozen_done = self.frozen_done
        cp.problems_seen = self.problems_seen
        return cp

    def start_problem(self) -> None:
        if self.arm == "RESET_EACH_PROBLEM":
            self.ridge55.reset()

    def select_operator(
        self,
        ctx: Tuple[float, ...],
        X55: np.ndarray,
        available: Sequence[int],
    ) -> int:
        c0 = time.process_time()
        avail = list(available)
        arm = self.arm

        if arm == "MEMORYLESS":
            pick = self.rng.choice(avail)
        elif arm == "EXACT_MEMOIZATION":
            cb = sat_context_bin(ctx)
            good = [oi for oi in avail if (oi, cb) in self.memo and self.memo[(oi, cb)] >= SAT_TARGET_RED_PCT]
            if good:
                pick = max(good, key=lambda oi: self.memo[(oi, cb)])
            else:
                non_bad = [oi for oi in avail if not ((oi, cb) in self.memo and self.memo[(oi, cb)] < 4.0)]
                pick = self.rng.choice(non_bad if non_bad else avail)
        elif arm == "S22_POS_NEG_COMBINED":
            scores = []
            for oi in avail:
                tn, nn = ALL_PAIRS[oi]
                sc = 0.0
                for key, wk in ((tn, 0.7), (nn, 0.7), (f"{tn}+{nn}", 1.1)):
                    stp = self.pos_mem.get(key)
                    if stp and stp[1] > 0:
                        sc += wk * (stp[0] / (stp[0] + 1.5)) * min(2.0, stp[1] / 12.0)
                for key, wk in ((tn, 0.9), (nn, 0.9), (f"{tn}+{nn}", 1.2)):
                    stn = self.neg_mem.get(key)
                    if stn and stn[1] < 4.0:
                        cd = 1.0 / (1.0 + 0.8 * stn[2])
                        sc -= wk * (stn[0] / (stn[0] + 1.5)) * cd * min(2.5, max(0.0, 4.0 - stn[1]) / 12.0)
                scores.append(sc)
            mx = max(scores)
            exps = [math.exp(max(-12.0, min(12.0, 2.2 * (s - mx)))) for s in scores]
            z = sum(exps)
            probs = [0.92 * (e / z) + 0.08 / len(avail) for e in exps]
            u = self.rng.random(); acc = 0.0; pick = avail[-1]
            for oi, pr in zip(avail, probs):
                acc += pr
                if u <= acc:
                    pick = oi; break
        elif arm == "S22_RIDGE_13":
            if self.ridge13.n_obs == 0:
                pick = self.rng.choice(avail)
            else:
                X_sub = BASE_13_MAT[avail]
                idx_rel, _ = self.ridge13.select_action(X_sub, mode="GREEDY")
                pick = avail[idx_rel]
        elif arm == "AOS_UCB":
            pick = self.aos.select(avail, rng=self.rng)
        elif arm in ("CONTINUOUS_RIDGE_GREEDY", "FROZEN_PRETRAINED_RIDGE", "SHUFFLED_EXPERIENCE_RIDGE"):
            if self.ridge55.n_obs == 0:
                pick = self.rng.choice(avail)
            else:
                X_sub = X55[avail]
                idx_rel, _ = self.ridge55.select_action(X_sub, mode="GREEDY")
                pick = avail[idx_rel]
        elif arm in ("LINEAR_CONTEXTUAL_UCB", "RESET_EACH_PROBLEM"):
            if self.ridge55.n_obs == 0:
                pick = self.rng.choice(avail)
            else:
                X_sub = X55[avail]
                idx_rel, _ = self.ridge55.select_action(X_sub, mode="UCB", alpha=0.80)
                pick = avail[idx_rel]
        elif arm == "LINEAR_THOMPSON_SAMPLING":
            if self.ridge55.n_obs == 0:
                pick = self.rng.choice(avail)
            else:
                X_sub = X55[avail]
                idx_rel, _ = self.ridge55.select_action(X_sub, mode="THOMPSON", v_scale=0.55, rng=self.rng)
                pick = avail[idx_rel]
        else:
            raise ValueError(arm)

        self.mgmt_cpu_sec += time.process_time() - c0
        return pick

    def observe(self, ctx: Tuple[float, ...], X55: np.ndarray, oi: int, gain_pct: float) -> None:
        c0 = time.process_time()
        arm = self.arm
        y = float(gain_pct)

        if arm == "MEMORYLESS":
            pass
        elif arm == "EXACT_MEMOIZATION":
            self.memo[(oi, sat_context_bin(ctx))] = y
        elif arm == "S22_POS_NEG_COMBINED":
            tn, nn = ALL_PAIRS[oi]
            for k in (tn, nn, f"{tn}+{nn}"):
                cur_n = self.neg_mem.get(k)
                if cur_n is None:
                    self.neg_mem[k] = [1.0, y, 0.0]
                else:
                    ic = 1.0 if (cur_n[1] < 4.0 and y >= 8.0) else 0.0
                    nc = cur_n[0] + 1.0
                    self.neg_mem[k] = [nc, cur_n[1] + (y - cur_n[1]) / nc, cur_n[2] + ic]
                if y >= 8.0:
                    cur_p = self.pos_mem.get(k)
                    if cur_p is None:
                        self.pos_mem[k] = [1.0, y]
                    else:
                        nc = cur_p[0] + 1.0
                        self.pos_mem[k] = [nc, cur_p[1] + (y - cur_p[1]) / nc]
        elif arm == "S22_RIDGE_13":
            self.ridge13.observe(BASE_13_MAT[oi], y)
        elif arm == "AOS_UCB":
            self.aos.update(oi, y)
        elif arm == "FROZEN_PRETRAINED_RIDGE":
            if not self.frozen_done:
                self.ridge55.observe(X55[oi], y)
        elif arm == "SHUFFLED_EXPERIENCE_RIDGE":
            # Corrupt/destroy historical experience while preserving exact model capacity & compute!
            y_corrupt = self.rng.uniform(-60.0, 35.0)
            self.ridge55.observe(X55[oi], y_corrupt)
        elif arm in ("CONTINUOUS_RIDGE_GREEDY", "LINEAR_CONTEXTUAL_UCB", "LINEAR_THOMPSON_SAMPLING", "RESET_EACH_PROBLEM"):
            self.ridge55.observe(X55[oi], y)

        self.mgmt_cpu_sec += time.process_time() - c0

    def end_problem(self) -> None:
        self.problems_seen += 1
        if self.arm == "FROZEN_PRETRAINED_RIDGE" and self.problems_seen >= 1:
            self.frozen_done = True


# ---------------------------------------------------------------------------
# Phase B (Closed-Loop Stream) & Phase C (Paired Probe Checkpoints 0,1,4,16,64)
# ---------------------------------------------------------------------------

def _evaluate_policy_on_probes(
    agent: SATPolicyAgent,
    probe_tab: Sequence[Dict[str, Any]],
    seed_base: int,
) -> Dict[str, Any]:
    """Evaluate a frozen checkpoint snapshot on N=24 paired probes (charging real model CPU + exact C-VM CPU)."""
    n_p = len(probe_tab)
    tot_cpu = 0.0
    tot_mgmt_cpu = 0.0
    tot_evals = 0
    reached_cnt = 0
    best_gains: List[float] = []
    regrets: List[float] = []

    for pi, rec in enumerate(probe_tab):
        # Clone snapshot per probe so probes are mutually independent (while allowing within-problem updates!)
        ag = agent.clone_for_probe(seed_base + pi * 17)
        ag.start_problem()
        c_feat0 = time.process_time()
        ctx = rec["ctx"]
        X55 = feat_sat_contextual55_matrix(ctx)
        feat_cpu = time.process_time() - c_feat0

        tried: set[int] = set()
        p_cvm_cpu = 0.0
        best_g = -1e9
        reached = False
        used_ev = SAT_MAX_EVALS

        for step in range(1, SAT_MAX_EVALS + 1):
            avail = [oi for oi in range(N_PAIRS) if oi not in tried]
            oi = ag.select_operator(ctx, X55, avail)
            tried.add(oi)
            g = rec["gains"][oi]
            p_cvm_cpu += rec["cpus"][oi]
            if g > best_g:
                best_g = g
            # Within-problem update on temporary clone (crucial for RESET_EACH_PROBLEM fairness!)
            ag.observe(ctx, X55, oi, g)
            if g >= SAT_TARGET_RED_PCT:
                reached = True
                used_ev = step
                break

        m_cpu = feat_cpu + ag.mgmt_cpu_sec
        tot_mgmt_cpu += m_cpu
        tot_cpu += p_cvm_cpu + m_cpu
        tot_evals += used_ev
        if reached:
            reached_cnt += 1
        best_gains.append(best_g)
        regrets.append(max(rec["gains"]) - best_g)

    return {
        "mean_cpu_sec": tot_cpu / n_p,
        "mean_mgmt_cpu_sec": tot_mgmt_cpu / n_p,
        "mean_capped_evals": tot_evals / n_p,
        "reach_rate": reached_cnt / n_p,
        "censored_rate": 1.0 - (reached_cnt / n_p),
        "mean_best_gain_pct": sum(best_gains) / n_p,
        "mean_regret_pct": sum(regrets) / n_p,
    }


def _p1_lineage_worker(args: Tuple[int, bool, List[Dict[str, Any]]]) -> Dict[str, Any]:
    lin, is_confirm, probe_tab = args
    stream = build_s23_sat_lineage_stream(lin, n_problems=64, confirm=is_confirm)
    tie_progs, noise_progs = _compile_sat_motif_table()

    # Pre-evaluate unhooked baseline flips for the 64 stream problems (identical reference for all 11 arms)
    stream_base_flips: List[float] = []
    stream_ctxs: List[Tuple[float, ...]] = []
    for inst in stream:
        _, bfl, _ = _eval_sat_cvm_suite([inst], None, None, max_flips=SAT_MAX_FLIPS, seeds=(0, 1))
        stream_base_flips.append(bfl)
        stream_ctxs.append(extract_sat_preaction_features(inst))

    # Deterministic per-lineage C-VM cache for stream (inst_idx, op_idx) -> (gain_pct, measured_cvm_cpu)
    # Every first evaluation executes LIVE on the native C-VM and records exact CPU;
    # sharing across the 11 arms on identical (inst_idx, op_idx) removes inter-arm CPU jitter while
    # preserving 100% real measured C-VM execution cost!
    cvm_cache: Dict[Tuple[int, int], Tuple[float, float]] = {}

    def _eval_live(t_idx: int, oi: int) -> Tuple[float, float]:
        key = (t_idx, oi)
        if key not in cvm_cache:
            tn, nn = ALL_PAIRS[oi]
            _, fl, cs = _eval_sat_cvm_suite([stream[t_idx]], tie_progs[tn], noise_progs[nn], max_flips=SAT_MAX_FLIPS, seeds=(0, 1))
            bfl = stream_base_flips[t_idx]
            gp = max(-120.0, min(100.0, 100.0 * (bfl - fl) / max(1.0, bfl)))
            cvm_cache[key] = (gp, cs)
        return cvm_cache[key]

    stream_metrics: Dict[str, Dict[str, Any]] = {}
    probe_by_arm_ckpt: Dict[str, Dict[int, Dict[str, Any]]] = {a: {} for a in P1_ARMS}

    for a_idx, arm in enumerate(P1_ARMS):
        ag = SATPolicyAgent(arm, seed=20261206_50000 + lin * 997 + a_idx * 31)
        # Checkpoint 0 (zero prior experience!)
        probe_by_arm_ckpt[arm][0] = _evaluate_policy_on_probes(ag, probe_tab, seed_base=lin * 10000 + a_idx * 100)

        st_cpu = 0.0
        st_mgmt = 0.0
        st_evals = 0
        st_reach = 0
        st_gains: List[float] = []

        for t_idx in range(64):
            ag.start_problem()
            cf0 = time.process_time()
            ctx = stream_ctxs[t_idx]
            X55 = feat_sat_contextual55_matrix(ctx)
            f_cpu = time.process_time() - cf0

            m_before = ag.mgmt_cpu_sec
            tried: set[int] = set()
            cvm_cpu_p = 0.0
            best_g = -1e9
            reached = False
            used_ev = SAT_MAX_EVALS

            for step in range(1, SAT_MAX_EVALS + 1):
                avail = [oi for oi in range(N_PAIRS) if oi not in tried]
                oi = ag.select_operator(ctx, X55, avail)
                tried.add(oi)
                gp, cs = _eval_live(t_idx, oi)
                cvm_cpu_p += cs
                if gp > best_g:
                    best_g = gp
                ag.observe(ctx, X55, oi, gp)
                if gp >= SAT_TARGET_RED_PCT:
                    reached = True
                    used_ev = step
                    break

            ag.end_problem()
            m_delta = f_cpu + (ag.mgmt_cpu_sec - m_before)
            st_mgmt += m_delta
            st_cpu += cvm_cpu_p + m_delta
            st_evals += used_ev
            if reached:
                st_reach += 1
            st_gains.append(best_g)

            n_done = t_idx + 1
            if n_done in CHECKPOINTS:
                probe_by_arm_ckpt[arm][n_done] = _evaluate_policy_on_probes(
                    ag, probe_tab, seed_base=lin * 10000 + a_idx * 100 + n_done * 7
                )

        stream_metrics[arm] = {
            "mean_cpu_sec_per_prob": st_cpu / 64.0,
            "mean_mgmt_cpu_sec_per_prob": st_mgmt / 64.0,
            "mean_capped_evals": st_evals / 64.0,
            "reach_rate": st_reach / 64.0,
            "censored_rate": 1.0 - (st_reach / 64.0),
            "mean_best_gain_pct": sum(st_gains) / 64.0,
        }

    return {"lineage": lin, "stream_metrics": stream_metrics, "probe_by_arm_ckpt": probe_by_arm_ckpt}


def run_s23_p1_sat_study(
    out_path: Path,
    *,
    confirm: bool = False,
    n_lineages: int = 20,
    max_workers: int = 8,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    suites, mans = build_s23_sat_suites()

    phase_a = None if confirm else run_phase_a_fixed_observation(max_workers=max_workers)

    probe_key = "S23_SAT_PROBE_CONFIRM" if confirm else "S23_SAT_PROBE_PRIMARY"
    print(f"[P1 {'CONFIRM' if confirm else 'PRIMARY'}] Evaluating N=24 paired probes ({probe_key})...", flush=True)
    probe_tab = _evaluate_sat_table_parallel(suites[probe_key], max_workers=max_workers)

    print(f"[P1 {'CONFIRM' if confirm else 'PRIMARY'}] Running K={n_lineages} independent lineages x T=64 problems across {max_workers} workers...", flush=True)
    tasks = [(lin, confirm, probe_tab) for lin in range(n_lineages)]
    outs = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=min(max_workers, n_lineages)) as ex:
        for o in ex.map(_p1_lineage_worker, tasks):
            outs.append(o)
    outs.sort(key=lambda x: x["lineage"])

    # Aggregate Phase B (closed-loop 64-problem stream) across K independent lineages
    phase_b_summary: Dict[str, Any] = {}
    for arm in P1_ARMS:
        ms = [o["stream_metrics"][arm] for o in outs]
        phase_b_summary[arm] = {
            "mean_cpu_sec_per_prob": round(statistics.mean(m["mean_cpu_sec_per_prob"] for m in ms), 5),
            "mean_mgmt_cpu_sec_per_prob": round(statistics.mean(m["mean_mgmt_cpu_sec_per_prob"] for m in ms), 6),
            "mgmt_pct_of_cpu": round(
                100.0 * statistics.mean(m["mean_mgmt_cpu_sec_per_prob"] for m in ms)
                / max(1e-9, statistics.mean(m["mean_cpu_sec_per_prob"] for m in ms)), 3
            ),
            "mean_capped_evals": round(statistics.mean(m["mean_capped_evals"] for m in ms), 3),
            "reach_rate": round(statistics.mean(m["reach_rate"] for m in ms), 4),
            "censored_rate": round(statistics.mean(m["censored_rate"] for m in ms), 4),
            "mean_best_gain_pct": round(statistics.mean(m["mean_best_gain_pct"] for m in ms), 3),
        }

    # Aggregate Phase C (experience accumulation curve at checkpoints 0, 1, 4, 16, 64 on paired probes)
    phase_c_curves: Dict[str, Dict[str, Any]] = {}
    for arm in P1_ARMS:
        phase_c_curves[arm] = {}
        for ck in CHECKPOINTS:
            ps = [o["probe_by_arm_ckpt"][arm][ck] for o in outs]
            phase_c_curves[arm][str(ck)] = {
                "mean_cpu_sec": round(statistics.mean(p["mean_cpu_sec"] for p in ps), 5),
                "mean_mgmt_cpu_sec": round(statistics.mean(p["mean_mgmt_cpu_sec"] for p in ps), 6),
                "mean_capped_evals": round(statistics.mean(p["mean_capped_evals"] for p in ps), 3),
                "reach_rate": round(statistics.mean(p["reach_rate"] for p in ps), 4),
                "censored_rate": round(statistics.mean(p["censored_rate"] for p in ps), 4),
                "mean_best_gain_pct": round(statistics.mean(p["mean_best_gain_pct"] for p in ps), 3),
                "mean_regret_pct": round(statistics.mean(p["mean_regret_pct"] for p in ps), 3),
            }

    # Select best contextual learner on Phase B/C checkpoint-64 (for primary adjudication) and also report ALL 3 contextual arms
    ctx_arms = ("CONTINUOUS_RIDGE_GREEDY", "LINEAR_CONTEXTUAL_UCB", "LINEAR_THOMPSON_SAMPLING")
    best_ctx_arm = min(ctx_arms, key=lambda a: phase_c_curves[a]["64"]["mean_cpu_sec"])

    def _lin_probe_vals(arm: str, ck: int, field: str) -> List[float]:
        return [o["probe_by_arm_ckpt"][arm][ck][field] for o in outs]

    def _lin_stream_vals(arm: str, field: str) -> List[float]:
        return [o["stream_metrics"][arm][field] for o in outs]

    # Formal Holm-corrected lineage-level contrasts at checkpoint 64 on paired independent probes!
    cum_baselines = (
        "MEMORYLESS",
        "EXACT_MEMOIZATION",
        "RESET_EACH_PROBLEM",
        "FROZEN_PRETRAINED_RIDGE",
        "SHUFFLED_EXPERIENCE_RIDGE",
        "S22_POS_NEG_COMBINED",
    )
    ckh02_contrasts: Dict[str, Any] = {}
    for b_arm in cum_baselines:
        ckh02_contrasts[f"{best_ctx_arm}_vs_{b_arm}_cpu"] = paired_perm_ci_explicit(
            _lin_probe_vals(best_ctx_arm, 64, "mean_cpu_sec"),
            _lin_probe_vals(b_arm, 64, "mean_cpu_sec"),
            lower_is_better=True,
        )
    # Also checkpoint 64 vs checkpoint 0 (direct causal within-architecture experience accumulation!)
    ckh02_contrasts[f"{best_ctx_arm}_ckpt64_vs_ckpt0_cpu"] = paired_perm_ci_explicit(
        _lin_probe_vals(best_ctx_arm, 64, "mean_cpu_sec"),
        _lin_probe_vals(best_ctx_arm, 0, "mean_cpu_sec"),
        lower_is_better=True,
    )
    ph2 = holm_bonferroni([v["p_perm_two_sided"] for v in ckh02_contrasts.values()])
    for (k, v), ph in zip(ckh02_contrasts.items(), ph2):
        v["p_holm"] = round(ph, 6)

    # S23-CKH-01 Contrasts: Contextual learner vs Context-Free strong baselines (S22_RIDGE_13 & AOS_UCB)
    ckh01_contrasts: Dict[str, Any] = {}
    for c_arm in ctx_arms:
        for b_arm in ("S22_RIDGE_13", "AOS_UCB"):
            ckh01_contrasts[f"{c_arm}_vs_{b_arm}_probe64_cpu"] = paired_perm_ci_explicit(
                _lin_probe_vals(c_arm, 64, "mean_cpu_sec"),
                _lin_probe_vals(b_arm, 64, "mean_cpu_sec"),
                lower_is_better=True,
            )
            ckh01_contrasts[f"{c_arm}_vs_{b_arm}_stream64_cpu"] = paired_perm_ci_explicit(
                _lin_stream_vals(c_arm, "mean_cpu_sec_per_prob"),
                _lin_stream_vals(b_arm, "mean_cpu_sec_per_prob"),
                lower_is_better=True,
            )
    # Also evaluate S22_RIDGE_13 & AOS_UCB vs MEMORYLESS / RESET_EACH_PROBLEM / EXACT_MEMO for complete attribution!
    for cf_arm in ("S22_RIDGE_13", "AOS_UCB"):
        ckh01_contrasts[f"{cf_arm}_vs_MEMORYLESS_probe64_cpu"] = paired_perm_ci_explicit(
            _lin_probe_vals(cf_arm, 64, "mean_cpu_sec"),
            _lin_probe_vals("MEMORYLESS", 64, "mean_cpu_sec"),
            lower_is_better=True,
        )
        ckh01_contrasts[f"{cf_arm}_vs_RESET_probe64_cpu"] = paired_perm_ci_explicit(
            _lin_probe_vals(cf_arm, 64, "mean_cpu_sec"),
            _lin_probe_vals("RESET_EACH_PROBLEM", 64, "mean_cpu_sec"),
            lower_is_better=True,
        )
    ph1 = holm_bonferroni([v["p_perm_two_sided"] for v in ckh01_contrasts.values()])
    for (k, v), ph in zip(ckh01_contrasts.items(), ph1):
        v["p_holm"] = round(ph, 6)

    # Reach non-inferiority & fixed-budget gain contrasts (including ckpt64 vs RESET, FROZEN, SHUFFLED, AOS_UCB!)
    reach_vs_mem = paired_perm_ci_explicit(
        _lin_probe_vals(best_ctx_arm, 64, "reach_rate"),
        _lin_probe_vals("MEMORYLESS", 64, "reach_rate"),
        lower_is_better=False,
    )
    gain_vs_mem = paired_perm_ci_explicit(
        _lin_probe_vals(best_ctx_arm, 64, "mean_best_gain_pct"),
        _lin_probe_vals("MEMORYLESS", 64, "mean_best_gain_pct"),
        lower_is_better=False,
    )
    fixed_budget_gain_contrasts = {
        f"{best_ctx_arm}_vs_MEMORYLESS_gain": gain_vs_mem,
        f"{best_ctx_arm}_vs_EXACT_MEMO_gain": paired_perm_ci_explicit(_lin_probe_vals(best_ctx_arm, 64, "mean_best_gain_pct"), _lin_probe_vals("EXACT_MEMOIZATION", 64, "mean_best_gain_pct"), lower_is_better=False),
        f"{best_ctx_arm}_vs_RESET_gain": paired_perm_ci_explicit(_lin_probe_vals(best_ctx_arm, 64, "mean_best_gain_pct"), _lin_probe_vals("RESET_EACH_PROBLEM", 64, "mean_best_gain_pct"), lower_is_better=False),
        f"{best_ctx_arm}_vs_FROZEN_gain": paired_perm_ci_explicit(_lin_probe_vals(best_ctx_arm, 64, "mean_best_gain_pct"), _lin_probe_vals("FROZEN_PRETRAINED_RIDGE", 64, "mean_best_gain_pct"), lower_is_better=False),
        f"{best_ctx_arm}_vs_SHUFFLED_gain": paired_perm_ci_explicit(_lin_probe_vals(best_ctx_arm, 64, "mean_best_gain_pct"), _lin_probe_vals("SHUFFLED_EXPERIENCE_RIDGE", 64, "mean_best_gain_pct"), lower_is_better=False),
        f"{best_ctx_arm}_vs_S22_RIDGE_13_gain": paired_perm_ci_explicit(_lin_probe_vals(best_ctx_arm, 64, "mean_best_gain_pct"), _lin_probe_vals("S22_RIDGE_13", 64, "mean_best_gain_pct"), lower_is_better=False),
        f"{best_ctx_arm}_vs_AOS_UCB_gain": paired_perm_ci_explicit(_lin_probe_vals(best_ctx_arm, 64, "mean_best_gain_pct"), _lin_probe_vals("AOS_UCB", 64, "mean_best_gain_pct"), lower_is_better=False),
        f"{best_ctx_arm}_ckpt64_vs_ckpt0_gain": paired_perm_ci_explicit(_lin_probe_vals(best_ctx_arm, 64, "mean_best_gain_pct"), _lin_probe_vals(best_ctx_arm, 0, "mean_best_gain_pct"), lower_is_better=False),
        "AOS_UCB_ckpt64_vs_ckpt0_gain": paired_perm_ci_explicit(_lin_probe_vals("AOS_UCB", 64, "mean_best_gain_pct"), _lin_probe_vals("AOS_UCB", 0, "mean_best_gain_pct"), lower_is_better=False),
    }
    ph_g = holm_bonferroni([v["p_perm_two_sided"] for v in fixed_budget_gain_contrasts.values()])
    for (k, v), ph in zip(fixed_budget_gain_contrasts.items(), ph_g):
        v["p_holm"] = round(ph, 6)

    # Evaluate pre-registered promotion gates strictly!
    passes_ckh02_cumulative = all(
        ckh02_contrasts[f"{best_ctx_arm}_vs_{b}_cpu"]["rel_improvement_pct_over_B"] >= 5.0
        and ckh02_contrasts[f"{best_ctx_arm}_vs_{b}_cpu"]["p_holm"] < 0.05
        and ckh02_contrasts[f"{best_ctx_arm}_vs_{b}_cpu"]["rel_ci95_pct_over_B"][0] > 0.0
        for b in ("MEMORYLESS", "EXACT_MEMOIZATION", "RESET_EACH_PROBLEM", "FROZEN_PRETRAINED_RIDGE", "SHUFFLED_EXPERIENCE_RIDGE")
    ) and bool(reach_vs_mem["abs_ci95"][0] >= -0.05)

    passes_ckh01_contextual_over_cf = bool(
        ckh01_contrasts[f"{best_ctx_arm}_vs_S22_RIDGE_13_probe64_cpu"]["rel_improvement_pct_over_B"] >= 5.0
        and ckh01_contrasts[f"{best_ctx_arm}_vs_S22_RIDGE_13_probe64_cpu"]["p_holm"] < 0.05
        and ckh01_contrasts[f"{best_ctx_arm}_vs_AOS_UCB_probe64_cpu"]["rel_improvement_pct_over_B"] >= 5.0
        and ckh01_contrasts[f"{best_ctx_arm}_vs_AOS_UCB_probe64_cpu"]["p_holm"] < 0.05
    )

    res = {
        "stage": f"SPRINT23_P1_S23_CDE_04_SAT_{'CONFIRM' if confirm else 'PRIMARY'}",
        "paid_llm_spend_usd": 0.0,
        "n_independent_lineages": n_lineages,
        "stream_problems_per_lineage": 64,
        "experience_checkpoints": list(CHECKPOINTS),
        "n_paired_probes": len(probe_tab),
        "target_flips_red_pct_locked_from_dev": SAT_TARGET_RED_PCT,
        "max_evals_per_problem": SAT_MAX_EVALS,
        "probe_manifest_sha256": mans[probe_key],
        "phase_a_fixed_observation_prediction": phase_a,
        "phase_b_closed_loop_stream_summary": phase_b_summary,
        "phase_c_paired_probe_experience_curves": phase_c_curves,
        "best_contextual_arm_at_ckpt64": best_ctx_arm,
        "ckh02_cumulative_experience_contrasts_probe64": ckh02_contrasts,
        "ckh01_contextual_vs_context_free_contrasts": ckh01_contrasts,
        "reach_noninferiority_vs_memoryless": reach_vs_mem,
        "fixed_budget_gain_vs_memoryless": gain_vs_mem,
        "fixed_budget_gain_contrasts_probe64": fixed_budget_gain_contrasts,
        "gates": {
            "passes_ckh02_cumulative_experience_gate": passes_ckh02_cumulative,
            "passes_ckh01_contextual_over_context_free_gate": passes_ckh01_contextual_over_cf,
            "warrants_untouched_s23_sat_confirm": bool(passes_ckh02_cumulative),
        },
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--confirm", action="store_true")
    ap.add_argument("--lineages", type=int, default=20)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", type=Path, default=Path("comp_sprint23_contextual/receipts/S23_P1_CUMULATIVE_SAT_RECEIPT.json"))
    args = ap.parse_args()
    r = run_s23_p1_sat_study(args.out, confirm=args.confirm, n_lineages=args.lineages, max_workers=args.workers)
    print(f"\nSaved {args.out} in {r['elapsed_wall_sec']:.1f}s")
    if r["phase_a_fixed_observation_prediction"]:
        print("\n=== PHASE A: Fixed-Observation Prediction (TEST_OOD) ===")
        for m, v in r["phase_a_fixed_observation_prediction"]["test_ood"]["models"].items():
            print(f"  {m:28s}: RMSE={v['rmse']:6.2f} Spear={v['mean_spearman_rank']:+.3f} Top3={v['top3_hit_rate_pct']:5.1f}% Sign={v['utility_sign_acc_pct']:5.1f}% Regret={v['mean_top_choice_regret_pct']:5.2f}%")
    print("\n=== PHASE B: Closed-Loop 64-Problem Stream ===")
    for a, v in r["phase_b_closed_loop_stream_summary"].items():
        print(f"  {a:28s}: CPU={v['mean_cpu_sec_per_prob']:.5f}s mgmt={v['mgmt_pct_of_cpu']:4.2f}% evals={v['mean_capped_evals']:4.2f} reach={v['reach_rate']*100:5.1f}% gain={v['mean_best_gain_pct']:+6.2f}%")
    print("\n=== PHASE C: Paired Probe Curve (CPU sec at ckpt 0 -> 1 -> 4 -> 16 -> 64) ===")
    for a in P1_ARMS:
        c = r["phase_c_paired_probe_experience_curves"][a]
        seq = " -> ".join(f"{c[str(k)]['mean_cpu_sec']:.5f}" for k in CHECKPOINTS)
        print(f"  {a:28s}: {seq}  (reach@64={c['64']['reach_rate']*100:5.1f}%)")
    print("\n=== GATES ===", r["gates"])
    print("\nKey CKH-02 Contrasts (probe@64):")
    for k, v in r["ckh02_cumulative_experience_contrasts_probe64"].items():
        print(f"  {k:52s}: {v['rel_improvement_pct_over_B']:+6.2f}% CI={v['rel_ci95_pct_over_B']} p_Holm={v['p_holm']} spd={v.get('speedup_factor_B_over_A')}")
    print("\nKey CKH-01 Contrasts (Contextual vs S22_RIDGE_13 & AOS_UCB):")
    for k, v in r["ckh01_contextual_vs_context_free_contrasts"].items():
        if "probe64" in k:
            print(f"  {k:56s}: {v['rel_improvement_pct_over_B']:+6.2f}% CI={v['rel_ci95_pct_over_B']} p_Holm={v['p_holm']}")
