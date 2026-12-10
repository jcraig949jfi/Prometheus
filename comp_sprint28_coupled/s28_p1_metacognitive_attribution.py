"""Sprint 28 P1 — Matched Metacognition Attribution & 2x2 Reward x BINARY_FIRST Factorial.

Addresses every external-review critique of Sprint 27 P4:
  1. Gives IDENTICAL 12-task full-information warmup observations to ALL applicable competitors:
       01_FROZEN_DEFAULT
       02_BEST_FIXED_MODE_DEV_SELECTED
       03_SIMPLE_FEATURE_RULE (calibrated 2-threshold observable rule!)
       04_SHALLOW_DECISION_TREE (depth-2 CART tree calibrated on identical warmup!)
       05_RESET_POLICY
       06_FROZEN_PRETRAINED_CONTEXTUAL (ridge calibrated on warmup, then FROZEN -> tests F4!)
       07_MATCHED_WARMUP_UCB1 (UCB1 seeded with identical warmup -> tests F3!)
       08_MATCHED_WARMUP_CONTEXTUAL_RIDGE (online ridge + diagonal uncertainty proxy + warmup!)
       09_ONLINE_COLD_CONTEXTUAL (zero warmup, purely adaptive bandit collection!)
       10_ONLINE_WARM_CONTEXTUAL (bandit-only 1-arm-per-task warmup, NOT 4-arm full info!)
       11_SHUFFLED_EXPERIENCE (identical warmup with permuted features!)
  2. Evaluates on BOTH `S28_P1_META_DEV` (K=16 x 18) AND `S28_P1_FAMILY_HOLDOUT_DEV` (K=16 x 12 UNSEEN families!).
  3. Uses EXACT target-semantic adjudication (`EXACT_TARGET_DISCOVERY` vs `VALID_OFF_TARGET` vs `CORRECT_ABSTENTION` vs `FALSE_POSITIVE`).
  4. Reports raw ops/wall, failure-adjusted ops/wall, warmup vs deployment costs, and penalty sensitivity (`F6`).
  5. Runs a full 2x2 Reward x Execution-Semantics Factorial:
       (Binary Discovery Reward vs Richness Reward) x (Original BVE BINARY_FIRST vs Corrected SCC-only BINARY_FIRST).
  6. Honest promotion gate: Do NOT promote online contextual metacognition if ordinary calibrated algorithm
     selection (`BEST_FIXED_MODE`, `SIMPLE_FEATURE_RULE`, `SHALLOW_DECISION_TREE`, or `FROZEN_PRETRAINED_CONTEXTUAL`)
     explains the improvement!
"""
from __future__ import annotations

import json
import math
import random
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from comp_sprint17_composition.s17_p5_cumulative_and_confirm import holm_bonferroni
from comp_sprint23_contextual.s23_models import paired_perm_ci_explicit
from comp_sprint25_structural.s25_exact_solver import RawCNF
from comp_sprint25_structural.s25_p1_substrate import StructuralCNFInstance, strip_metadata
from comp_sprint27_natural.s27_engine import (
    S27_DEFAULT_OP_BUDGET,
    S27_WALL_FAIL_PENALTY_SEC,
    S27KnowledgeDAG,
    discover_s27_task,
    run_fixed_conv_preproc_baseline,
)
from comp_sprint27_natural.s27_p3_autonomous_curriculum import extract_observable_raw_features
from comp_sprint27_natural.s27_p4_metacognition import (
    META_STRATEGIES,
    ContextFreeUCB1Bandit,
    ContextualRidgeMetaPolicy,
    build_constant_frozen_meta_library,
)
from comp_sprint28_coupled.s28_substrate import (
    S28_K_LINEAGES,
    adjudicate_s28_task,
    build_s28_all_suites,
    discover_s28_task_with_artifact,
    gen_s28_task,
)


def _reward_binary(res: Dict[str, Any], op_budget: int) -> float:
    cost_frac = min(1.0, res["prim_ops"] / float(op_budget))
    return (1.0 if res["found"] else 0.0) - 0.6 * cost_frac


def _reward_richness(res: Dict[str, Any], op_budget: int) -> float:
    cost_frac = min(1.0, res["prim_ops"] / float(op_budget))
    if res["found"]:
        k_val = int(res.get("arity_k", 2))
        unsat_b = 0.6 if res.get("relation_class") == "LOCAL_UNSAT" else 0.0
        return 0.40 * k_val + unsat_b - 0.8 * cost_frac
    return -0.8 * cost_frac


def _discover_with_original_binary_first(
    raw: RawCNF,
    const_dag: S27KnowledgeDAG,
    strategy: str,
    op_budget: int,
) -> Dict[str, Any]:
    """Reproduce S27's ORIGINAL pre-fix BINARY_FIRST (returning BVE k=2/3 sub-blocks) for exact 2x2 ablation."""
    if strategy != "BINARY_FIRST":
        return discover_s28_task_with_artifact(
            raw, const_dag, enable_composition=True, register_updates=False, op_budget=op_budget, strategy_mode=strategy
        )
    w0 = time.perf_counter()
    c0 = time.process_time()
    r_bin = run_fixed_conv_preproc_baseline(raw, op_budget=op_budget)
    if r_bin["found"] and r_bin["artifact"] is not None:
        return {
            "found": True, "outcome": "KNOWN_VERIFIED_MATCH", "method": "orig_binary_bve_first",
            "artifact_id": r_bin["artifact"].artifact_id, "artifact": r_bin["artifact"],
            "arity_k": r_bin["arity_k"], "relation_class": r_bin["relation_class"],
            "parents_used": [], "dag_depth": 0, "candidates_checked": r_bin["candidates_checked"],
            "prim_ops": r_bin["prim_ops"], "cpu_sec": time.process_time() - c0, "wall_sec": time.perf_counter() - w0,
        }
    r_fb = discover_s28_task_with_artifact(
        raw, const_dag, enable_composition=True, register_updates=False, op_budget=op_budget, strategy_mode="DEFAULT"
    )
    r_fb["prim_ops"] += r_bin["prim_ops"]
    r_fb["wall_sec"] += r_bin["wall_sec"]
    return r_fb


def _build_s28_warmup_tasks() -> List[StructuralCNFInstance]:
    """12-task self-supervised warmup (disjoint seed from ALL S28 DEV & CONFIRM splits!)."""
    rng_w = random.Random(20261210_44444)
    warmup_fams = [
        "COMP_HORN_CYCLE4_UNSAT", "BASE_2SAT_UNSAT3", "BASE_EQUIV2", "COMP_HORN_CYCLE4_UNSAT",
        "COMP_MUX_AND5", "COMP_MAJ_AND5", "COMP_XOR_AND4", "COMP_GATE_CONFLICT4_UNSAT",
        "NEG_CONTROL_RAND3SAT", "NEG_CONTROL_BROKEN_GATE", "NEG_CONTROL_RAND3SAT", "NEG_CONTROL_BROKEN_GATE",
    ]
    return [gen_s28_task(f"s28_warm_{i:02d}", "S28_WARMUP", fam, rng_w) for i, fam in enumerate(warmup_fams)]


class ShallowDepth2DecisionTree:
    """Conventional calibrated depth-2 greedy CART decision tree selecting best strategy from observable features."""

    def __init__(self, n_arms: int) -> None:
        self.n_arms = n_arms
        self.root_feat = 1
        self.root_thr = 0.2
        self.left_feat = 4
        self.left_thr = 0.1
        self.right_feat = 4
        self.right_thr = 0.1
        self.leaves = [0, 0, 0, 0]  # LL, LR, RL, RR

    @staticmethod
    def _best_arm_score(rows: List[Tuple[List[float], List[float]]], n_arms: int) -> Tuple[int, float]:
        if not rows:
            return 0, 0.0
        best_a = 0
        best_s = -1e18
        for a in range(n_arms):
            s = sum(r[1][a] for r in rows)
            if s > best_s:
                best_s = s
                best_a = a
        return best_a, best_s

    def fit(self, data: List[Tuple[List[float], List[float]]]) -> int:
        ops = 0
        d = len(data[0][0])
        best_gain = -1e18
        best_split = (1, 0.2, [], [])
        for f in range(1, d):
            vals = sorted({row[0][f] for row in data})
            cands = [(vals[i] + vals[i + 1]) * 0.5 for i in range(len(vals) - 1)]
            for thr in cands:
                L = [r for r in data if r[0][f] <= thr]
                R = [r for r in data if r[0][f] > thr]
                ops += len(data)
                if not L or not R:
                    continue
                _, sL = self._best_arm_score(L, self.n_arms)
                _, sR = self._best_arm_score(R, self.n_arms)
                if sL + sR > best_gain:
                    best_gain = sL + sR
                    best_split = (f, thr, L, R)
        self.root_feat, self.root_thr, L0, R0 = best_split

        def _fit_child(sub: List[Tuple[List[float], List[float]]]) -> Tuple[int, float, int, int]:
            nonlocal ops
            if len(sub) < 2:
                a0, _ = self._best_arm_score(sub, self.n_arms)
                return 1, 0.0, a0, a0
            bg = -1e18
            bs = (1, 0.0, 0, 0)
            for f in range(1, d):
                vals = sorted({row[0][f] for row in sub})
                for i in range(len(vals) - 1):
                    thr = (vals[i] + vals[i + 1]) * 0.5
                    sL = [r for r in sub if r[0][f] <= thr]
                    sR = [r for r in sub if r[0][f] > thr]
                    ops += len(sub)
                    if not sL or not sR:
                        continue
                    aL, scL = self._best_arm_score(sL, self.n_arms)
                    aR, scR = self._best_arm_score(sR, self.n_arms)
                    if scL + scR > bg:
                        bg = scL + scR
                        bs = (f, thr, aL, aR)
            return bs

        self.left_feat, self.left_thr, ll, lr = _fit_child(L0)
        self.right_feat, self.right_thr, rl, rr = _fit_child(R0)
        self.leaves = [ll, lr, rl, rr]
        return ops

    def predict(self, x: Sequence[float]) -> Tuple[int, int]:
        if x[self.root_feat] <= self.root_thr:
            return (self.leaves[0] if x[self.left_feat] <= self.left_thr else self.leaves[1]), 4
        return (self.leaves[2] if x[self.right_feat] <= self.right_thr else self.leaves[3]), 4


class SimpleFeatureRule:
    """Calibrated 2-threshold observable rule (if frac_bin >= t_b -> BINARY_FIRST; elif dense <= t_d -> FAST_ABSTAIN; else best_dense)."""

    def __init__(self) -> None:
        self.t_bin = 0.25
        self.t_dense = 0.05
        self.dense_arm = 2

    def fit(self, data: List[Tuple[List[float], List[float]]]) -> int:
        ops = 0
        best_sc = -1e18
        for tb in (0.15, 0.25, 0.35):
            for td in (0.02, 0.06, 0.12):
                for da in (0, 2):
                    sc = 0.0
                    for x, rews in data:
                        ops += 2
                        a = 1 if x[1] >= tb else (3 if (x[4] + x[5]) <= td else da)
                        sc += rews[a]
                    if sc > best_sc:
                        best_sc = sc
                        self.t_bin, self.t_dense, self.dense_arm = tb, td, da
        return ops

    def predict(self, x: Sequence[float]) -> Tuple[int, int]:
        if x[1] >= self.t_bin:
            return 1, 3
        if (x[4] + x[5]) <= self.t_dense:
            return 3, 3
        return self.dense_arm, 3


def run_p1_matched_attribution_on_suite(
    eval_instances: Sequence[StructuralCNFInstance],
    *,
    n_lineages: int = S28_K_LINEAGES,
    op_budget: int = S27_DEFAULT_OP_BUDGET,
    warmup_tasks: Optional[Sequence[StructuralCNFInstance]] = None,
) -> Dict[str, Any]:
    const_dag = build_constant_frozen_meta_library()
    const_digest = const_dag.digest()
    warm = list(warmup_tasks) if warmup_tasks is not None else _build_s28_warmup_tasks()
    per_lin = len(eval_instances) // n_lineages

    # --- 1. Full-information warmup observations (EXACT SAME 12x4=48 executions shared across all calibrated arms!) ---
    w0 = time.perf_counter()
    full_warm_data: List[Tuple[List[float], List[float]]] = []
    full_warm_ops = 0
    for inst in warm:
        raw = strip_metadata(inst)
        x, op_f = extract_observable_raw_features(raw)
        full_warm_ops += op_f
        rews: List[float] = []
        for s_name in META_STRATEGIES:
            res = discover_s28_task_with_artifact(raw, const_dag, enable_composition=True, register_updates=False, op_budget=op_budget, strategy_mode=s_name)
            full_warm_ops += res["prim_ops"]
            rews.append(_reward_richness(res, op_budget))
        full_warm_data.append((x, rews))
    full_warm_wall = time.perf_counter() - w0

    # Fit EVERY full-info competitor on the EXACT SAME `full_warm_data`!
    best_fixed_arm = max(range(len(META_STRATEGIES)), key=lambda a: sum(r[1][a] for r in full_warm_data))

    rule_model = SimpleFeatureRule()
    rule_fit_ops = rule_model.fit(full_warm_data)

    tree_model = ShallowDepth2DecisionTree(n_arms=len(META_STRATEGIES))
    tree_fit_ops = tree_model.fit(full_warm_data)

    base_ucb_warm = ContextFreeUCB1Bandit(n_arms=len(META_STRATEGIES), c_ucb=0.6)
    for _, rews in full_warm_data:
        for a, rv in enumerate(rews):
            base_ucb_warm.update(a, rv)

    base_ridge_warm = ContextualRidgeMetaPolicy(n_arms=len(META_STRATEGIES), d=10, lam=0.5, ucb_beta=0.05)
    for x, rews in full_warm_data:
        for a, rv in enumerate(rews):
            base_ridge_warm.update(a, x, rv)

    rng_sh = random.Random(20261210_45555)
    shuf_xs = [x for x, _ in full_warm_data]
    rng_sh.shuffle(shuf_xs)
    base_ridge_shuf = ContextualRidgeMetaPolicy(n_arms=len(META_STRATEGIES), d=10, lam=0.5, ucb_beta=0.05)
    for x_s, (_, rews) in zip(shuf_xs, full_warm_data):
        for a, rv in enumerate(rews):
            base_ridge_shuf.update(a, x_s, rv)

    # Bandit-only online warmup (ONLY 1 arm executed per warmup task — separates adaptive collection from 4x full-info!)
    w_bw = time.perf_counter()
    base_ridge_bandit_warm = ContextualRidgeMetaPolicy(n_arms=len(META_STRATEGIES), d=10, lam=0.5, ucb_beta=0.20)
    bandit_warm_ops = 0
    for inst in warm:
        raw = strip_metadata(inst)
        x, op_f = extract_observable_raw_features(raw)
        a_sel, op_s = base_ridge_bandit_warm.select(x)
        res = discover_s28_task_with_artifact(raw, const_dag, enable_composition=True, register_updates=False, op_budget=op_budget, strategy_mode=META_STRATEGIES[a_sel])
        op_u = base_ridge_bandit_warm.update(a_sel, x, _reward_richness(res, op_budget))
        bandit_warm_ops += op_f + op_s + res["prim_ops"] + op_u
    bandit_warm_wall = time.perf_counter() - w_bw

    arms = (
        "01_FROZEN_DEFAULT",
        "02_BEST_FIXED_MODE_DEV_SELECTED",
        "03_SIMPLE_FEATURE_RULE",
        "04_SHALLOW_DECISION_TREE",
        "05_RESET_POLICY",
        "06_FROZEN_PRETRAINED_CONTEXTUAL",
        "07_MATCHED_WARMUP_UCB1",
        "08_MATCHED_WARMUP_CONTEXTUAL_RIDGE",
        "09_ONLINE_COLD_CONTEXTUAL",
        "10_ONLINE_WARM_CONTEXTUAL",
        "11_SHUFFLED_EXPERIENCE",
    )
    full_info_arms = {
        "02_BEST_FIXED_MODE_DEV_SELECTED", "03_SIMPLE_FEATURE_RULE", "04_SHALLOW_DECISION_TREE",
        "06_FROZEN_PRETRAINED_CONTEXTUAL", "07_MATCHED_WARMUP_UCB1",
        "08_MATCHED_WARMUP_CONTEXTUAL_RIDGE", "11_SHUFFLED_EXPERIENCE",
    }

    lin_m: Dict[str, Dict[str, List[float]]] = {
        a: {
            "raw_ops": [], "raw_wall": [], "deploy_ops": [], "deploy_wall": [],
            "fa_ops": [], "fa_wall": [], "exact_target_rate": [], "off_target_rate": [],
            "abstention_rate": [], "neg_fp_rate": [], "overall_exact_acc": [],
            "fa_ops_p0": [], "fa_ops_p30k": [], "fa_ops_p120k": [],
            "fa_wall_p0": [], "fa_wall_p005": [], "fa_wall_p05": [],
        }
        for a in arms
    }

    def _clone_ridge(src: ContextualRidgeMetaPolicy, beta: float) -> ContextualRidgeMetaPolicy:
        cp = ContextualRidgeMetaPolicy(n_arms=len(META_STRATEGIES), d=10, lam=0.5, ucb_beta=beta)
        cp.A = [[list(r) for r in mat] for mat in src.A]
        cp.b = [list(r) for r in src.b]
        cp.counts = list(src.counts)
        return cp

    for lin in range(n_lineages):
        tasks = eval_instances[lin * per_lin: (lin + 1) * per_lin]

        ucb_m = ContextFreeUCB1Bandit(n_arms=len(META_STRATEGIES), c_ucb=0.6)
        ucb_m.counts = list(base_ucb_warm.counts)
        ucb_m.sums = list(base_ucb_warm.sums)
        ucb_m.total = base_ucb_warm.total

        ridge_frozen = _clone_ridge(base_ridge_warm, beta=0.0)
        ridge_online = _clone_ridge(base_ridge_warm, beta=0.05)
        ridge_shuf = _clone_ridge(base_ridge_shuf, beta=0.05)
        ridge_cold = ContextualRidgeMetaPolicy(n_arms=len(META_STRATEGIES), d=10, lam=0.5, ucb_beta=0.20)
        ridge_bwarm = _clone_ridge(base_ridge_bandit_warm, beta=0.10)

        acc = {
            a: {
                "dep_ops": 0.0, "dep_wall": 0.0, "warm_ops": 0.0, "warm_wall": 0.0,
                "exact_ok": 0, "pos_n": 0, "off_t": 0, "abst_ok": 0, "no_t_n": 0, "neg_fp": 0, "all_ok": 0, "n_fail": 0,
            }
            for a in arms
        }
        # Charge amortized 1/K shared warmup cost strictly identically across ALL full-info competitors!
        for a in full_info_arms:
            extra_fit = rule_fit_ops if a == "03_SIMPLE_FEATURE_RULE" else (tree_fit_ops if a == "04_SHALLOW_DECISION_TREE" else 0)
            acc[a]["warm_ops"] = (full_warm_ops + extra_fit) / n_lineages
            acc[a]["warm_wall"] = full_warm_wall / n_lineages
        acc["10_ONLINE_WARM_CONTEXTUAL"]["warm_ops"] = bandit_warm_ops / n_lineages
        acc["10_ONLINE_WARM_CONTEXTUAL"]["warm_wall"] = bandit_warm_wall / n_lineages

        for inst in tasks:
            raw = strip_metadata(inst)
            w_f = time.perf_counter()
            x_feat, op_feat = extract_observable_raw_features(raw)
            wall_feat = time.perf_counter() - w_f

            # Execute each of the 4 strategies ONCE on `raw` with constant library (100% deterministic ops & identical cache!)
            # Wait: to keep wall-clock timings strictly independent per arm (no artificial sharing bias), run directly per arm!
            def _run_arm(a_name: str, strat_idx: int, meta_ops: int, meta_wall: float, update_fn=None) -> None:
                res = discover_s28_task_with_artifact(
                    raw, const_dag, enable_composition=True, register_updates=False,
                    op_budget=op_budget, strategy_mode=META_STRATEGIES[strat_idx],
                )
                u_ops = 0
                u_wall = 0.0
                if update_fn is not None:
                    wu = time.perf_counter()
                    u_ops = update_fn(strat_idx, res)
                    u_wall = time.perf_counter() - wu
                res["prim_ops"] += meta_ops + u_ops
                res["wall_sec"] += meta_wall + u_wall
                ev = adjudicate_s28_task(inst.family, res, const_dag, op_budget=op_budget)
                st = acc[a_name]
                st["dep_ops"] += ev["raw_ops"]
                st["dep_wall"] += ev["raw_wall"]
                if ev["is_no_target"]:
                    st["no_t_n"] += 1
                    if ev["exact_ok"]:
                        st["abst_ok"] += 1
                    if ev["false_positive"]:
                        st["neg_fp"] += 1
                else:
                    st["pos_n"] += 1
                    if ev["exact_ok"]:
                        st["exact_ok"] += 1
                    if ev["valid_off_target"]:
                        st["off_t"] += 1
                if ev["exact_ok"]:
                    st["all_ok"] += 1
                else:
                    st["n_fail"] += 1

            _run_arm("01_FROZEN_DEFAULT", 0, 0, 0.0)
            _run_arm("02_BEST_FIXED_MODE_DEV_SELECTED", best_fixed_arm, 0, 0.0)
            a_r, op_r = rule_model.predict(x_feat)
            _run_arm("03_SIMPLE_FEATURE_RULE", a_r, op_feat + op_r, wall_feat)
            a_t, op_t = tree_model.predict(x_feat)
            _run_arm("04_SHALLOW_DECISION_TREE", a_t, op_feat + op_t, wall_feat)
            tmp_rst = ContextualRidgeMetaPolicy(n_arms=len(META_STRATEGIES), d=10)
            a_rst, op_rst = tmp_rst.select(x_feat)
            _run_arm("05_RESET_POLICY", a_rst, op_feat + op_rst, wall_feat)
            w_s = time.perf_counter(); a_frz, op_frz = ridge_frozen.select(x_feat); ws_f = time.perf_counter() - w_s
            _run_arm("06_FROZEN_PRETRAINED_CONTEXTUAL", a_frz, op_feat + op_frz, wall_feat + ws_f)
            w_s = time.perf_counter(); a_u, op_u = ucb_m.select(); ws_u = time.perf_counter() - w_s
            _run_arm("07_MATCHED_WARMUP_UCB1", a_u, op_u, ws_u, lambda si, r: ucb_m.update(si, _reward_richness(r, op_budget)))
            w_s = time.perf_counter(); a_on, op_on = ridge_online.select(x_feat); ws_on = time.perf_counter() - w_s
            _run_arm("08_MATCHED_WARMUP_CONTEXTUAL_RIDGE", a_on, op_feat + op_on, wall_feat + ws_on, lambda si, r: ridge_online.update(si, x_feat, _reward_richness(r, op_budget)))
            w_s = time.perf_counter(); a_cd, op_cd = ridge_cold.select(x_feat); ws_cd = time.perf_counter() - w_s
            _run_arm("09_ONLINE_COLD_CONTEXTUAL", a_cd, op_feat + op_cd, wall_feat + ws_cd, lambda si, r: ridge_cold.update(si, x_feat, _reward_richness(r, op_budget)))
            w_s = time.perf_counter(); a_bw, op_bw = ridge_bwarm.select(x_feat); ws_bw = time.perf_counter() - w_s
            _run_arm("10_ONLINE_WARM_CONTEXTUAL", a_bw, op_feat + op_bw, wall_feat + ws_bw, lambda si, r: ridge_bwarm.update(si, x_feat, _reward_richness(r, op_budget)))
            w_s = time.perf_counter(); a_sh, op_sh = ridge_shuf.select(x_feat); ws_sh = time.perf_counter() - w_s
            _run_arm("11_SHUFFLED_EXPERIENCE", a_sh, op_feat + op_sh, wall_feat + ws_sh)

        for a in arms:
            st = acc[a]
            tot_o = st["dep_ops"] + st["warm_ops"]
            tot_w = st["dep_wall"] + st["warm_wall"]
            nf = st["n_fail"]
            lin_m[a]["raw_ops"].append(tot_o)
            lin_m[a]["raw_wall"].append(tot_w)
            lin_m[a]["deploy_ops"].append(st["dep_ops"])
            lin_m[a]["deploy_wall"].append(st["dep_wall"])
            lin_m[a]["fa_ops"].append(tot_o + nf * op_budget)
            lin_m[a]["fa_wall"].append(tot_w + nf * S27_WALL_FAIL_PENALTY_SEC)
            lin_m[a]["fa_ops_p0"].append(tot_o)
            lin_m[a]["fa_ops_p30k"].append(tot_o + nf * 30_000.0)
            lin_m[a]["fa_ops_p120k"].append(tot_o + nf * 120_000.0)
            lin_m[a]["fa_wall_p0"].append(tot_w)
            lin_m[a]["fa_wall_p005"].append(tot_w + nf * 0.005)
            lin_m[a]["fa_wall_p05"].append(tot_w + nf * 0.05)
            lin_m[a]["exact_target_rate"].append(st["exact_ok"] / max(1, st["pos_n"]))
            lin_m[a]["off_target_rate"].append(st["off_t"] / max(1, st["pos_n"]))
            lin_m[a]["abstention_rate"].append(st["abst_ok"] / max(1, st["no_t_n"]))
            lin_m[a]["neg_fp_rate"].append(st["neg_fp"] / max(1, st["no_t_n"]))
            lin_m[a]["overall_exact_acc"].append(st["all_ok"] / max(1, per_lin))

    assert const_dag.digest() == const_digest, "P1 constant library invariant violated!"

    summary: Dict[str, Any] = {}
    for a in arms:
        m = lin_m[a]
        summary[a] = {
            "mean_deploy_ops": round(sum(m["deploy_ops"]) / n_lineages, 1),
            "mean_total_raw_ops": round(sum(m["raw_ops"]) / n_lineages, 1),
            "mean_deploy_wall_sec": round(sum(m["deploy_wall"]) / n_lineages, 5),
            "mean_total_raw_wall_sec": round(sum(m["raw_wall"]) / n_lineages, 5),
            "mean_fa_ops": round(sum(m["fa_ops"]) / n_lineages, 1),
            "mean_fa_wall_sec": round(sum(m["fa_wall"]) / n_lineages, 5),
            "mean_exact_target_rate": round(sum(m["exact_target_rate"]) / n_lineages, 4),
            "mean_valid_off_target_rate": round(sum(m["off_target_rate"]) / n_lineages, 4),
            "mean_correct_abstention_rate": round(sum(m["abstention_rate"]) / n_lineages, 4),
            "mean_neg_fp_rate": round(sum(m["neg_fp_rate"]) / n_lineages, 4),
            "mean_overall_exact_acc": round(sum(m["overall_exact_acc"]) / n_lineages, 4),
        }

    # Identify strongest conventional calibrated baseline among (02, 03, 04, 06, 07)
    conv_pool = (
        "02_BEST_FIXED_MODE_DEV_SELECTED",
        "03_SIMPLE_FEATURE_RULE",
        "04_SHALLOW_DECISION_TREE",
        "06_FROZEN_PRETRAINED_CONTEXTUAL",
        "07_MATCHED_WARMUP_UCB1",
    )
    strongest_conv = min(conv_pool, key=lambda a: summary[a]["mean_fa_ops"])

    contrasts = {
        "RIDGE_ON_vs_FROZEN_DEFAULT_fa_ops": paired_perm_ci_explicit(lin_m["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["fa_ops"], lin_m["01_FROZEN_DEFAULT"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_1101),
        "RIDGE_ON_vs_FROZEN_DEFAULT_raw_wall": paired_perm_ci_explicit(lin_m["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["raw_wall"], lin_m["01_FROZEN_DEFAULT"]["raw_wall"], lower_is_better=True, n_perm=10000, seed=20261210_1102),
        "RIDGE_ON_vs_BEST_FIXED_fa_ops": paired_perm_ci_explicit(lin_m["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["fa_ops"], lin_m["02_BEST_FIXED_MODE_DEV_SELECTED"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_1103),
        "RIDGE_ON_vs_SIMPLE_RULE_fa_ops": paired_perm_ci_explicit(lin_m["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["fa_ops"], lin_m["03_SIMPLE_FEATURE_RULE"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_1104),
        "RIDGE_ON_vs_SHALLOW_TREE_fa_ops": paired_perm_ci_explicit(lin_m["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["fa_ops"], lin_m["04_SHALLOW_DECISION_TREE"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_1105),
        "RIDGE_ON_vs_FROZEN_PRETRAINED_fa_ops": paired_perm_ci_explicit(lin_m["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["fa_ops"], lin_m["06_FROZEN_PRETRAINED_CONTEXTUAL"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_1106),
        "RIDGE_ON_vs_MATCHED_UCB1_fa_ops": paired_perm_ci_explicit(lin_m["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["fa_ops"], lin_m["07_MATCHED_WARMUP_UCB1"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_1107),
        "RIDGE_ON_vs_SHUFFLED_fa_ops": paired_perm_ci_explicit(lin_m["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["fa_ops"], lin_m["11_SHUFFLED_EXPERIENCE"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_1108),
        "RIDGE_ON_vs_STRONGEST_CONV_fa_ops": paired_perm_ci_explicit(lin_m["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["fa_ops"], lin_m[strongest_conv]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_1109),
        "COLD_CTX_vs_FROZEN_DEFAULT_fa_ops": paired_perm_ci_explicit(lin_m["09_ONLINE_COLD_CONTEXTUAL"]["fa_ops"], lin_m["01_FROZEN_DEFAULT"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_1110),
    }
    hp = holm_bonferroni([v["p_perm_two_sided"] for v in contrasts.values()])
    for (ck, cv), ph in zip(contrasts.items(), hp):
        cv["p_holm"] = round(ph, 6)

    # Penalty sensitivity grid for F6 (08 vs 01 and 08 vs strongest_conv)
    penalty_sensitivity = {
        "op_pen_0_raw": paired_perm_ci_explicit(lin_m["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["fa_ops_p0"], lin_m["01_FROZEN_DEFAULT"]["fa_ops_p0"], lower_is_better=True, n_perm=5000, seed=20261210_1201)["rel_improvement_pct_over_B"],
        "op_pen_30k": paired_perm_ci_explicit(lin_m["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["fa_ops_p30k"], lin_m["01_FROZEN_DEFAULT"]["fa_ops_p30k"], lower_is_better=True, n_perm=5000, seed=20261210_1202)["rel_improvement_pct_over_B"],
        "op_pen_60k": paired_perm_ci_explicit(lin_m["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["fa_ops"], lin_m["01_FROZEN_DEFAULT"]["fa_ops"], lower_is_better=True, n_perm=5000, seed=20261210_1203)["rel_improvement_pct_over_B"],
        "op_pen_120k": paired_perm_ci_explicit(lin_m["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["fa_ops_p120k"], lin_m["01_FROZEN_DEFAULT"]["fa_ops_p120k"], lower_is_better=True, n_perm=5000, seed=20261210_1204)["rel_improvement_pct_over_B"],
        "wall_pen_0_raw": paired_perm_ci_explicit(lin_m["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["fa_wall_p0"], lin_m["01_FROZEN_DEFAULT"]["fa_wall_p0"], lower_is_better=True, n_perm=5000, seed=20261210_1205)["rel_improvement_pct_over_B"],
        "wall_pen_005s": paired_perm_ci_explicit(lin_m["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["fa_wall_p005"], lin_m["01_FROZEN_DEFAULT"]["fa_wall_p005"], lower_is_better=True, n_perm=5000, seed=20261210_1206)["rel_improvement_pct_over_B"],
        "wall_pen_020s": paired_perm_ci_explicit(lin_m["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["fa_wall"], lin_m["01_FROZEN_DEFAULT"]["fa_wall"], lower_is_better=True, n_perm=5000, seed=20261210_1207)["rel_improvement_pct_over_B"],
        "wall_pen_050s": paired_perm_ci_explicit(lin_m["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["fa_wall_p05"], lin_m["01_FROZEN_DEFAULT"]["fa_wall_p05"], lower_is_better=True, n_perm=5000, seed=20261210_1208)["rel_improvement_pct_over_B"],
    }

    beats_strongest_conv = bool(
        contrasts["RIDGE_ON_vs_STRONGEST_CONV_fa_ops"]["delta_mean_favorable"] > 0
        and contrasts["RIDGE_ON_vs_STRONGEST_CONV_fa_ops"]["p_holm"] < 0.05
    )
    beats_frozen_default = bool(
        contrasts["RIDGE_ON_vs_FROZEN_DEFAULT_fa_ops"]["delta_mean_favorable"] > 0
        and contrasts["RIDGE_ON_vs_FROZEN_DEFAULT_fa_ops"]["p_holm"] < 0.05
    )

    return {
        "n_lineages": n_lineages,
        "constant_library_digest": const_digest[:16],
        "full_info_warmup_ops": full_warm_ops,
        "full_info_warmup_wall_sec": round(full_warm_wall, 5),
        "bandit_only_warmup_ops": bandit_warm_ops,
        "best_fixed_mode_selected": META_STRATEGIES[best_fixed_arm],
        "strongest_conventional_competitor": strongest_conv,
        "arm_summary": summary,
        "paired_contrasts_K16_holm": contrasts,
        "penalty_sensitivity_08_vs_01_pct": penalty_sensitivity,
        "online_ridge_beats_strongest_conv_calibrated": beats_strongest_conv,
        "online_ridge_beats_frozen_default": beats_frozen_default,
        "verdict": (
            "VERIFIED_METACOGNITIVE_ACCELERATION"
            if (beats_frozen_default and beats_strongest_conv)
            else ("VERIFIED_CONVENTIONAL_BASELINE_ONLY" if beats_frozen_default else "HELD")
        ),
    }


def run_2x2_reward_x_binary_ablation(
    eval_instances: Sequence[StructuralCNFInstance],
    *,
    n_lineages: int = S28_K_LINEAGES,
    op_budget: int = S27_DEFAULT_OP_BUDGET,
) -> Dict[str, Any]:
    """2x2 factorial separating (Binary vs Richness Reward) x (Original BVE vs Corrected SCC BINARY_FIRST)."""
    const_dag = build_constant_frozen_meta_library()
    warm = _build_s28_warmup_tasks()
    per_lin = len(eval_instances) // n_lineages

    cells = (
        ("BIN_ORIG_BVE", False, True),
        ("BIN_CORR_SCC", False, False),
        ("RICH_ORIG_BVE", True, True),
        ("RICH_CORR_SCC", True, False),
    )
    out_cells: Dict[str, Any] = {}
    lin_fa_ops: Dict[str, List[float]] = {}

    for cname, use_rich, use_orig_bin in cells:
        rew_fn = _reward_richness if use_rich else _reward_binary
        exec_fn = (
            (lambda raw, st: _discover_with_original_binary_first(raw, const_dag, st, op_budget))
            if use_orig_bin
            else (lambda raw, st: discover_s28_task_with_artifact(raw, const_dag, enable_composition=True, register_updates=False, op_budget=op_budget, strategy_mode=st))
        )
        base_pol = ContextualRidgeMetaPolicy(n_arms=len(META_STRATEGIES), d=10, lam=0.5, ucb_beta=0.05)
        w_ops = 0
        for inst in warm:
            raw = strip_metadata(inst)
            x, op_f = extract_observable_raw_features(raw)
            w_ops += op_f
            for a, st_name in enumerate(META_STRATEGIES):
                r = exec_fn(raw, st_name)
                w_ops += r["prim_ops"]
                base_pol.update(a, x, rew_fn(r, op_budget))

        fa_o_l, raw_o_l, exact_l, off_l = [], [], [], []
        for lin in range(n_lineages):
            pol = ContextualRidgeMetaPolicy(n_arms=len(META_STRATEGIES), d=10, lam=0.5, ucb_beta=0.05)
            pol.A = [[list(r) for r in mat] for mat in base_pol.A]
            pol.b = [list(r) for r in base_pol.b]
            pol.counts = list(base_pol.counts)
            tot_o = w_ops / n_lineages
            n_fail = 0; pos_ok = 0; pos_n = 0; off_n = 0
            for inst in eval_instances[lin * per_lin: (lin + 1) * per_lin]:
                raw = strip_metadata(inst)
                x, op_f = extract_observable_raw_features(raw)
                a, op_s = pol.select(x)
                r = exec_fn(raw, META_STRATEGIES[a])
                op_u = pol.update(a, x, rew_fn(r, op_budget))
                r["prim_ops"] += op_f + op_s + op_u
                ev = adjudicate_s28_task(inst.family, r, const_dag, op_budget=op_budget)
                tot_o += ev["raw_ops"]
                if not ev["is_no_target"]:
                    pos_n += 1
                    if ev["exact_ok"]:
                        pos_ok += 1
                    if ev["valid_off_target"]:
                        off_n += 1
                if not ev["exact_ok"]:
                    n_fail += 1
            raw_o_l.append(tot_o)
            fa_o_l.append(tot_o + n_fail * op_budget)
            exact_l.append(pos_ok / max(1, pos_n))
            off_l.append(off_n / max(1, pos_n))

        lin_fa_ops[cname] = fa_o_l
        out_cells[cname] = {
            "mean_raw_ops": round(sum(raw_o_l) / n_lineages, 1),
            "mean_fa_ops": round(sum(fa_o_l) / n_lineages, 1),
            "mean_exact_target_rate": round(sum(exact_l) / n_lineages, 4),
            "mean_valid_off_target_rate": round(sum(off_l) / n_lineages, 4),
        }

    # Marginal effects of Reward (RICH vs BIN) & Semantics (CORR_SCC vs ORIG_BVE)
    eff_corr_under_bin = paired_perm_ci_explicit(lin_fa_ops["BIN_CORR_SCC"], lin_fa_ops["BIN_ORIG_BVE"], lower_is_better=True, n_perm=10000, seed=20261210_1301)
    eff_rich_under_corr = paired_perm_ci_explicit(lin_fa_ops["RICH_CORR_SCC"], lin_fa_ops["BIN_CORR_SCC"], lower_is_better=True, n_perm=10000, seed=20261210_1302)
    eff_rich_under_orig = paired_perm_ci_explicit(lin_fa_ops["RICH_ORIG_BVE"], lin_fa_ops["BIN_ORIG_BVE"], lower_is_better=True, n_perm=10000, seed=20261210_1303)
    return {
        "cells": out_cells,
        "effect_corrected_binary_first_under_binary_reward": eff_corr_under_bin,
        "effect_richness_reward_under_corrected_binary_first": eff_rich_under_corr,
        "effect_richness_reward_under_original_binary_first": eff_rich_under_orig,
    }


def run_s28_p1_metacognitive_attribution(out_path: Path) -> Dict[str, Any]:
    t0 = time.perf_counter()
    suites, mans = build_s28_all_suites()
    main_dev = run_p1_matched_attribution_on_suite(suites["S28_P1_META_DEV"], n_lineages=S28_K_LINEAGES)
    fam_hold = run_p1_matched_attribution_on_suite(suites["S28_P1_FAMILY_HOLDOUT_DEV"], n_lineages=S28_K_LINEAGES)
    ablation_2x2 = run_2x2_reward_x_binary_ablation(suites["S28_P1_META_DEV"], n_lineages=S28_K_LINEAGES)

    p1_gate_pass = bool(main_dev["online_ridge_beats_strongest_conv_calibrated"])
    verdict = main_dev["verdict"]
    receipt = {
        "stage": "SPRINT28_P1_MATCHED_METACOGNITION_ATTRIBUTION",
        "paid_llm_spend_usd": 0.0,
        "receipt_authentication_status": "DETERMINISTIC_RUN_COMPLETED",
        "scientific_claim_status": verdict,
        "manifests": {
            "S28_P1_META_DEV": mans["S28_P1_META_DEV"],
            "S28_P1_FAMILY_HOLDOUT_DEV": mans["S28_P1_FAMILY_HOLDOUT_DEV"],
        },
        "matched_attribution_dev": main_dev,
        "family_level_holdout_dev": fam_hold,
        "reward_x_binary_first_2x2_ablation": ablation_2x2,
        "p1_gate_pass": p1_gate_pass,
        "verdict": verdict,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


if __name__ == "__main__":
    p = Path("comp_sprint28_coupled/receipts/S28_P1_METACOGNITIVE_ATTRIBUTION_RECEIPT.json")
    r = run_s28_p1_metacognitive_attribution(p)
    print(f"Saved {p} in {r['elapsed_wall_sec']:.2f}s | verdict={r['verdict']} | p1_gate={r['p1_gate_pass']}")
    for tag, sec in (("MAIN META DEV (K=16 x 18)", r["matched_attribution_dev"]), ("FAMILY HOLDOUT DEV (K=16 x 12 UNSEEN)", r["family_level_holdout_dev"])):
        print(f"=== {tag} | strongest_conv={sec['strongest_conventional_competitor']} ===")
        for a, v in sec["arm_summary"].items():
            print(f"  {a:36s}: exact={v['mean_exact_target_rate']:.3f} off={v['mean_valid_off_target_rate']:.3f} fp={v['mean_neg_fp_rate']:.3f} raw_ops={v['mean_total_raw_ops']:8.1f} fa_ops={v['mean_fa_ops']:8.1f} raw_w={v['mean_total_raw_wall_sec']:.4f}s fa_w={v['mean_fa_wall_sec']:.4f}s")
        for ck, cv in sec["paired_contrasts_K16_holm"].items():
            print(f"  {ck:38s}: {cv['rel_improvement_pct_over_B']:+6.2f}% ({cv['speedup_factor_B_over_A']:.3f}x) p={cv['p_perm_two_sided']:.5f} pH={cv['p_holm']:.5f}")
    print("=== 2x2 REWARD x BINARY_FIRST ABLATION ===")
    for ck, cv in r["reward_x_binary_first_2x2_ablation"]["cells"].items():
        print(f"  {ck:16s}: {cv}")
