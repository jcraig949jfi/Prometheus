"""Sprint 23 P2 — RCPSP Context-Dependent Transformation Utility & Counterfactual State Study.

Investigates S22's RCPSP utility-sign inversions (`AUC=0.305` on unseen selectors/families) via:
  1. Counterfactual Cloned-State Evaluation:
     From identical cloned verified RCPSP solver states, executes all 20 (selector x transform)
     operators with matched RNG seeds to separate true selector-dependent transformation utility
     from state-visitation confounds!
  2. Five Strictly Distinct Evaluation Regimes:
       R1: Unseen instances from familiar families (`S23_RCPSP_VAL_ID`)
       R2: Unseen problem families (`S23_RCPSP_VAL_OOD`)
       R3: Unseen selector families (train `{PEAK, BOTTLENECK}` -> test `{CRITICAL, RANDOM}`)
       R4: Unseen transformations (train `{DR_LFT, DR_WORK, ADJ_SHAKE}` -> test `{DR_SLACK, CRIT_REINSERT}`)
       R5: Joint unseen selector + unseen problem-family shift (the exact S22 P2 L2 shift!)
  3. All Mandatory Baselines & Models:
     Predictive: `S22_POS_ONLY`, `S22_NEG_ONLY`, `STD_ADDITIVE_RIDGE`, `SELECTOR_SPECIFIC_RIDGE`,
                 `ADDITIVE_CONTEXTUAL_RIDGE`, `INTERACTION_RIDGE`, `LOW_RANK_BILINEAR`, `SHUFFLED_NULL`.
     Closed-loop (work-equalized `max_prim_work=900`, full CPU charged):
                 `MEMORYLESS`, `S22_NEG_ONLY_GUIDED`, `AOS_UCB`, `ESTABLISHED_ALNS`,
                 `ADDITIVE_CONTEXTUAL_UCB`, `INTERACTION_CONTEXTUAL_UCB`.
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

from comp_sprint17_composition.s17_p5_cumulative_and_confirm import holm_bonferroni
from comp_sprint18_plasticity.s18_benchmarks import RCPSPInstance, verify_rcpsp_schedule
from comp_sprint18_plasticity.s18_rcpsp_domain import decode_ssgs
from comp_sprint19_translation.s19_structural_observables import (
    _build_topological_order,
    _fbi_with_list,
    compute_rcpsp_static_structure,
    extract_rcpsp_dynamic_observables,
    run_established_alns_rcpsp,
    run_structural_rcpsp_solver,
)
from comp_sprint20_operators.s20_structural_op_vm import (
    RCPSPSearchState,
    StructuralOperatorProgram,
    compile_structural_operator,
    exec_rcpsp_op_vm,
)
from comp_sprint21_plasticity.s21_soft_prior_and_neg_memory import (
    NegativeKnowledgeRegistry,
    PositiveKnowledgeArchive,
    RCPSP_SELECTORS,
    RCPSP_TRANSFORM_NAMES,
)
from comp_sprint23_contextual.s23_benchmarks import (
    build_s23_rcpsp_suites,
    extract_rcpsp_preaction_features,
)
from comp_sprint23_contextual.s23_models import (
    FactoredBilinearModel,
    NonStationaryBanditUCB,
    RecursiveBayesRidge,
    paired_perm_ci_explicit,
)

# Strictly pre-action structural descriptors from VM primitive semantics (`s20_structural_op_vm.py`)
# [is_window_contig, targets_res_peak, targets_crit_path, is_stochastic, norm_prim_work]
SELECTOR_STRUCT_DESC: Dict[str, Tuple[float, ...]] = {
    "RC_SELECT_PEAK_WINDOW":    (1.0, 1.0, 0.0, 0.0, 2.0 / 6.0),
    "RC_SELECT_CRITICAL_BLOCK": (1.0, 0.0, 1.0, 0.0, 2.0 / 6.0),
    "RC_SELECT_BOTTLENECK_SUB": (0.0, 1.0, 0.0, 0.0, 2.0 / 6.0),
    "RC_SELECT_RANDOM_WINDOW":  (1.0, 0.0, 0.0, 1.0, 1.0 / 6.0),
}

# [is_destroy_repair, uses_lft_prio, uses_slack_or_crit, is_local_perturb, norm_prim_work]
TRANSFORM_STRUCT_DESC: Dict[str, Tuple[float, ...]] = {
    "RC_DESTROY_REPAIR_LFT":   (1.0, 1.0, 0.0, 0.0, 6.0 / 6.0),
    "RC_DESTROY_REPAIR_WORK":  (1.0, 0.0, 0.0, 0.0, 6.0 / 6.0),
    "RC_DESTROY_REPAIR_SLACK": (1.0, 0.0, 1.0, 0.0, 6.0 / 6.0),
    "RC_CRITICAL_REINSERT":    (0.0, 0.0, 1.0, 1.0, 4.0 / 6.0),
    "RC_ADJACENT_SHAKE":       (0.0, 0.0, 0.0, 1.0, 3.0 / 6.0),
}

DEFAULT_TRANS_VAL: Dict[str, float] = {
    "RC_DESTROY_REPAIR_LFT": 0.28,
    "RC_DESTROY_REPAIR_WORK": 0.28,
    "RC_DESTROY_REPAIR_SLACK": 0.28,
    "RC_CRITICAL_REINSERT": 4.0,
    "RC_ADJACENT_SHAKE": 0.22,
}

ALL_20_PAIRS: Tuple[Tuple[str, str], ...] = tuple(
    (s, t) for s in RCPSP_SELECTORS for t in RCPSP_TRANSFORM_NAMES
)


def build_20_canonical_rcpsp_ops() -> List[StructuralOperatorProgram]:
    ops = []
    for idx, (s, t) in enumerate(ALL_20_PAIRS):
        ops.append(
            compile_structural_operator(
                f"s23_op_{idx:02d}_{s[10:14]}_{t[3:10]}",
                "RCPSP",
                [(s, 0.26), (t, DEFAULT_TRANS_VAL[t]), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", 0.025)],
            )
        )
    return ops


# ---------------------------------------------------------------------------
# Counterfactual Cloned-State Dataset Generation (Zero State-Visitation Confound!)
# ---------------------------------------------------------------------------

def _collect_counterfactual_for_instance(args: Tuple[int, RCPSPInstance]) -> Tuple[int, List[Dict[str, Any]]]:
    """Generate 3 diverse verified cloned states per RCPSP instance and test ALL 20 operators counterfactually."""
    idx, inst = args
    ops_20 = build_20_canonical_rcpsp_ops()
    static = compute_rcpsp_static_structure(inst)
    prob_ctx = extract_rcpsp_preaction_features(inst)

    init_list = _build_topological_order(inst, static["prio"]["lft"])
    st0, mk0 = decode_ssgs(inst, init_list)
    st0, mk0, list0 = _fbi_with_list(inst, st0, mk0)

    # Create 3 cloned verified states: (0) initial FBI state, (1) early improved state, (2) stagnated state
    base_state = RCPSPSearchState(
        cur_list=list(list0), cur_starts=list(st0), cur_mk=mk0,
        best_list=list(list0), best_starts=list(st0), best_mk=mk0,
    )
    rng_walk = random.Random(20261206_3300 + idx * 97)
    cloned_states: List[Tuple[int, RCPSPSearchState, Tuple[float, ...]]] = []

    mk_hist = [mk0]
    for snap_id, walk_steps in ((0, 0), (1, 8), (2, 20)):
        for _ in range(walk_steps):
            op_r = ops_20[rng_walk.randrange(len(ops_20))]
            prev_b = base_state.best_mk
            exec_rcpsp_op_vm(op_r, inst, static, base_state, rng_walk)
            if base_state.best_mk < prev_b:
                base_state.stag_iters = 0
            else:
                base_state.stag_iters += 1
            mk_hist.append(base_state.best_mk)

        obs = extract_rcpsp_dynamic_observables(
            inst, static, base_state.cur_list, base_state.best_list, base_state.cur_starts,
            base_state.cur_mk, base_state.best_mk, base_state.stag_iters,
            0, len(mk_hist), mk_hist,
        )
        state_ctx = (
            obs["cpm_gap_ratio"],
            obs["structural_criticality"],
            min(3.0, obs["norm_stagnation"]),
            obs["neighborhood_mobility"],
            obs["structure_preservation"],
        )
        cloned = RCPSPSearchState(
            cur_list=list(base_state.cur_list),
            cur_starts=list(base_state.cur_starts),
            cur_mk=base_state.cur_mk,
            best_list=list(base_state.best_list),
            best_starts=list(base_state.best_starts),
            best_mk=base_state.best_mk,
            stag_iters=base_state.stag_iters,
        )
        cloned_states.append((snap_id, cloned, state_ctx))

    rows: List[Dict[str, Any]] = []
    # Counterfactually evaluate ALL 20 operators from EACH exact cloned verified state (mean of 3 seeds!)
    for snap_id, cloned, state_ctx in cloned_states:
        for op_idx, (sel_name, tr_name) in enumerate(ALL_20_PAIRS):
            op = ops_20[op_idx]
            deltas = []
            work_tot = 0
            for sd in (0, 1, 2):
                st_copy = RCPSPSearchState(
                    cur_list=list(cloned.cur_list),
                    cur_starts=list(cloned.cur_starts),
                    cur_mk=cloned.cur_mk,
                    best_list=list(cloned.best_list),
                    best_starts=list(cloned.best_starts),
                    best_mk=cloned.best_mk,
                    stag_iters=cloned.stag_iters,
                )
                r_op = random.Random(20261206_4400 + idx * 1000 + snap_id * 100 + sd)
                pb, pc = st_copy.best_mk, st_copy.cur_mk
                comm, wk = exec_rcpsp_op_vm(op, inst, static, st_copy, r_op)
                ok, vmk, _ = verify_rcpsp_schedule(inst, st_copy.best_starts)
                assert ok and vmk == st_copy.best_mk
                # Immediate makespan utility normalized per 10 units of primitive work (strictly comparable!)
                best_drop = 100.0 * (pb - st_copy.best_mk) / max(1.0, float(pb))
                cur_drop = 100.0 * (pc - st_copy.cur_mk) / max(1.0, float(pc))
                u = (best_drop * 2.5 + max(0.0, cur_drop) * 0.5 + (0.08 if comm else -0.05)) * (10.0 / max(1, wk))
                deltas.append(u)
                work_tot += wk
            rows.append({
                "inst_idx": idx,
                "task_id": inst.task_id,
                "family": inst.family,
                "snap_id": snap_id,
                "op_idx": op_idx,
                "selector": sel_name,
                "transform": tr_name,
                "prob_ctx": prob_ctx,
                "state_ctx": state_ctx,
                "utility": sum(deltas) / len(deltas),
                "mean_work": work_tot / 3.0,
            })
    return idx, rows


def collect_counterfactual_dataset(insts: Sequence[RCPSPInstance], max_workers: int = 8) -> List[Dict[str, Any]]:
    tasks = [(i, inst) for i, inst in enumerate(insts)]
    all_rows: List[Dict[str, Any]] = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=min(max_workers, len(insts))) as ex:
        for _, rows in ex.map(_collect_counterfactual_for_instance, tasks):
            all_rows.extend(rows)
    return all_rows


# ---------------------------------------------------------------------------
# Feature Builders for Competing Predictive Models (Strictly Pre-Action!)
# ---------------------------------------------------------------------------

def _onehot(val: str, vocab: Sequence[str]) -> List[float]:
    return [1.0 if val == v else 0.0 for v in vocab]


def _feat_std_additive(row: Dict[str, Any]) -> np.ndarray:
    return np.array([1.0] + _onehot(row["selector"], RCPSP_SELECTORS) + _onehot(row["transform"], RCPSP_TRANSFORM_NAMES), dtype=np.float64)


def _feat_additive_contextual(row: Dict[str, Any]) -> np.ndarray:
    return np.array(
        [1.0]
        + list(row["prob_ctx"])
        + list(row["state_ctx"])
        + list(SELECTOR_STRUCT_DESC[row["selector"]])
        + list(TRANSFORM_STRUCT_DESC[row["transform"]]),
        dtype=np.float64,
    )


def _feat_interaction_structural(row: Dict[str, Any]) -> np.ndarray:
    """Strictly structural interaction features (NO selector categorical IDs -> valid for unseen selectors!).
    Includes:
      - additive [1, prob_ctx(6), state_ctx(5), sel_desc(5), tr_desc(5)] = 22 dims
      - sel_desc(5) x tr_desc(5) = 25 dims
      - key_ctx(4: max_res_load, prec_density, cpm_gap_ratio, norm_stagnation) x tr_desc(5) = 20 dims
      - key_ctx(4) x sel_desc(5) = 20 dims
    Total: 87 dims, L2 regularized!
    """
    pc = row["prob_ctx"]
    sc = row["state_ctx"]
    sd = SELECTOR_STRUCT_DESC[row["selector"]]
    td = TRANSFORM_STRUCT_DESC[row["transform"]]
    kc = (pc[1], pc[3], sc[0], sc[2])
    out = [1.0] + list(pc) + list(sc) + list(sd) + list(td)
    for a in sd:
        for b in td:
            out.append(a * b)
    for c in kc:
        for b in td:
            out.append(c * b)
    for c in kc:
        for a in sd:
            out.append(c * a)
    return np.array(out, dtype=np.float64)


def _compute_auc(labels: Sequence[int], scores: Sequence[float]) -> float:
    pos = [s for y, s in zip(labels, scores) if y == 1]
    neg = [s for y, s in zip(labels, scores) if y == 0]
    if not pos or not neg:
        return 0.5
    wins = 0.0
    for sp in pos:
        for sn in neg:
            if sp > sn:
                wins += 1.0
            elif sp == sn:
                wins += 0.5
    return round(wins / (len(pos) * len(neg)), 4)


def _eval_predictive_regime(
    train_rows: Sequence[Dict[str, Any]],
    test_rows: Sequence[Dict[str, Any]],
    ops_20: Sequence[StructuralOperatorProgram],
) -> Dict[str, Any]:
    """Fit all 8 competing predictive models on train_rows and evaluate on test_rows."""
    y_tr = np.array([r["utility"] for r in train_rows], dtype=np.float64)
    y_te = np.array([r["utility"] for r in test_rows], dtype=np.float64)
    med_tr = float(np.median(y_tr))
    lab_te = [1 if y >= med_tr else 0 for y in y_te.tolist()]  # 1 = high-utility operator

    # 1. S22_POS_ONLY & 2. S22_NEG_ONLY (exact S21/S22 motif registries)
    pos_arc = PositiveKnowledgeArchive(context_radius=2.0)
    neg_reg = NegativeKnowledgeRegistry(low_utility_threshold_pct=med_tr, context_radius=2.0)
    for r in train_rows:
        op = [ops_20[r["op_idx"]]]
        c3 = (r["prob_ctx"][1] + 2.0, r["prob_ctx"][3] / 10.0 + 0.08, r["prob_ctx"][4] + 2.0)
        if r["utility"] >= med_tr:
            pos_arc.add_verified(op, max(0.1, r["utility"]), c3, "p2_tr")
        neg_reg.observe_empirical_outcome(op, r["utility"], c3, 0.05, "p2_tr", threshold_pct=med_tr)
    neg_reg.compress_failures("p2_tr")

    # 3. STD_ADDITIVE_RIDGE (10-dim one-hot sel + trans)
    X_tr_std = np.vstack([_feat_std_additive(r) for r in train_rows])
    X_te_std = np.vstack([_feat_std_additive(r) for r in test_rows])
    m_std = RecursiveBayesRidge(X_tr_std.shape[1], lam=2.0)
    m_std.fit_batch(X_tr_std, y_tr)

    # 4. SELECTOR_SPECIFIC_RIDGE (fits per-selector ridge on [1, prob_ctx, state_ctx, trans_desc]; fallback to global)
    def _feat_no_sel(r: Dict[str, Any]) -> np.ndarray:
        return np.array([1.0] + list(r["prob_ctx"]) + list(r["state_ctx"]) + list(TRANSFORM_STRUCT_DESC[r["transform"]]), dtype=np.float64)

    X_tr_ns = np.vstack([_feat_no_sel(r) for r in train_rows])
    X_te_ns = np.vstack([_feat_no_sel(r) for r in test_rows])
    m_glob_ns = RecursiveBayesRidge(X_tr_ns.shape[1], lam=3.0)
    m_glob_ns.fit_batch(X_tr_ns, y_tr)
    sel_models: Dict[str, RecursiveBayesRidge] = {}
    for s in RCPSP_SELECTORS:
        idxs = [i for i, r in enumerate(train_rows) if r["selector"] == s]
        if len(idxs) >= 10:
            ms = RecursiveBayesRidge(X_tr_ns.shape[1], lam=3.0)
            ms.fit_batch(X_tr_ns[idxs], y_tr[idxs])
            sel_models[s] = ms

    # 5. ADDITIVE_CONTEXTUAL_RIDGE (22 dims)
    X_tr_add = np.vstack([_feat_additive_contextual(r) for r in train_rows])
    X_te_add = np.vstack([_feat_additive_contextual(r) for r in test_rows])
    m_add = RecursiveBayesRidge(X_tr_add.shape[1], lam=4.0)
    m_add.fit_batch(X_tr_add, y_tr)

    # 6. INTERACTION_RIDGE (87 dims structural interactions)
    X_tr_int = np.vstack([_feat_interaction_structural(r) for r in train_rows])
    X_te_int = np.vstack([_feat_interaction_structural(r) for r in test_rows])
    m_int = RecursiveBayesRidge(X_tr_int.shape[1], lam=12.0)
    m_int.fit_batch(X_tr_int, y_tr)

    # 7. LOW_RANK_BILINEAR (FactoredBilinearModel rank=2)
    C_tr = np.vstack([np.array(list(r["prob_ctx"]) + list(r["state_ctx"]) + list(SELECTOR_STRUCT_DESC[r["selector"]])) for r in train_rows])
    A_tr = np.vstack([np.array(list(TRANSFORM_STRUCT_DESC[r["transform"]])) for r in train_rows])
    C_te = np.vstack([np.array(list(r["prob_ctx"]) + list(r["state_ctx"]) + list(SELECTOR_STRUCT_DESC[r["selector"]])) for r in test_rows])
    A_te = np.vstack([np.array(list(TRANSFORM_STRUCT_DESC[r["transform"]])) for r in test_rows])
    m_bil = FactoredBilinearModel(C_tr.shape[1], A_tr.shape[1], rank=2, lam=6.0)
    m_bil.fit(C_tr, A_tr, y_tr, n_iters=14)

    # 8. SHUFFLED_NULL
    y_shuf = y_tr.copy()
    rng_s = random.Random(20261206_2299)
    sh_l = y_shuf.tolist()
    rng_s.shuffle(sh_l)
    m_shuf = RecursiveBayesRidge(X_tr_int.shape[1], lam=12.0)
    m_shuf.fit_batch(X_tr_int, np.array(sh_l, dtype=np.float64))

    # Generate predictions on test_rows
    preds_map: Dict[str, np.ndarray] = {}
    preds_map["S22_POS_ONLY"] = np.array([
        pos_arc.bonus_for_candidate([ops_20[r["op_idx"]]], (r["prob_ctx"][1] + 2.0, r["prob_ctx"][3] / 10.0 + 0.08, r["prob_ctx"][4] + 2.0))
        for r in test_rows
    ], dtype=np.float64)
    preds_map["S22_NEG_ONLY"] = np.array([
        -neg_reg.penalty_for_candidate([ops_20[r["op_idx"]]], (r["prob_ctx"][1] + 2.0, r["prob_ctx"][3] / 10.0 + 0.08, r["prob_ctx"][4] + 2.0))[0]
        for r in test_rows
    ], dtype=np.float64)
    preds_map["STD_ADDITIVE_RIDGE"] = m_std.predict_batch(X_te_std)[0]
    preds_map["SELECTOR_SPECIFIC_RIDGE"] = np.array([
        (sel_models[r["selector"]].predict_mean_and_std(X_te_ns[i])[0] if r["selector"] in sel_models else m_glob_ns.predict_mean_and_std(X_te_ns[i])[0])
        for i, r in enumerate(test_rows)
    ], dtype=np.float64)
    preds_map["ADDITIVE_CONTEXTUAL_RIDGE"] = m_add.predict_batch(X_te_add)[0]
    preds_map["INTERACTION_RIDGE"] = m_int.predict_batch(X_te_int)[0]
    preds_map["LOW_RANK_BILINEAR"] = m_bil.predict(C_te, A_te)
    preds_map["SHUFFLED_NULL"] = m_shuf.predict_batch(X_te_int)[0]

    # Group test_rows by (task_id, snap_id) to measure per-state top-1 choice regret!
    groups: Dict[Tuple[str, int], List[int]] = {}
    for i, r in enumerate(test_rows):
        groups.setdefault((r["task_id"], r["snap_id"]), []).append(i)

    metrics: Dict[str, Any] = {}
    regrets_by_m: Dict[str, List[float]] = {}
    for m_name, pr in preds_map.items():
        auc = _compute_auc(lab_te, pr.tolist())
        rmse = float(np.sqrt(np.mean((pr - y_te) ** 2)))
        regs = []
        for g_idxs in groups.values():
            best_i = max(g_idxs, key=lambda i: float(pr[i]))
            opt_y = max(float(y_te[i]) for i in g_idxs)
            regs.append(opt_y - float(y_te[best_i]))
        regrets_by_m[m_name] = regs
        metrics[m_name] = {
            "auc_high_utility": auc,
            "rmse": round(rmse, 4),
            "mean_top_choice_regret": round(statistics.mean(regs), 4),
        }

    # Aggregate regret per test instance (independent problem unit!)
    inst_ids = sorted({r["task_id"] for r in test_rows})
    def _per_inst_reg(m_name: str) -> List[float]:
        vals = []
        for tid in inst_ids:
            g_regs = []
            for (t_k, _), g_idxs in groups.items():
                if t_k == tid:
                    best_i = max(g_idxs, key=lambda i: float(preds_map[m_name][i]))
                    opt_y = max(float(y_te[i]) for i in g_idxs)
                    g_regs.append(opt_y - float(y_te[best_i]))
            vals.append(statistics.mean(g_regs))
        return vals

    contrasts = {
        "INTERACTION_vs_ADDITIVE_CTX_regret": paired_perm_ci_explicit(_per_inst_reg("INTERACTION_RIDGE"), _per_inst_reg("ADDITIVE_CONTEXTUAL_RIDGE"), lower_is_better=True),
        "INTERACTION_vs_SHUFFLED_regret": paired_perm_ci_explicit(_per_inst_reg("INTERACTION_RIDGE"), _per_inst_reg("SHUFFLED_NULL"), lower_is_better=True),
        "BILINEAR_vs_ADDITIVE_CTX_regret": paired_perm_ci_explicit(_per_inst_reg("LOW_RANK_BILINEAR"), _per_inst_reg("ADDITIVE_CONTEXTUAL_RIDGE"), lower_is_better=True),
        "ADDITIVE_CTX_vs_SHUFFLED_regret": paired_perm_ci_explicit(_per_inst_reg("ADDITIVE_CONTEXTUAL_RIDGE"), _per_inst_reg("SHUFFLED_NULL"), lower_is_better=True),
    }
    ph = holm_bonferroni([v["p_perm_two_sided"] for v in contrasts.values()])
    for (k, v), p_h in zip(contrasts.items(), ph):
        v["p_holm"] = round(p_h, 6)

    return {"n_train": len(train_rows), "n_test": len(test_rows), "models": metrics, "instance_level_contrasts": contrasts}


# ---------------------------------------------------------------------------
# Closed-Loop Work-Equalized RCPSP Evaluation (max_prim_work = 900)
# ---------------------------------------------------------------------------

def _run_closed_loop_rcpsp_instance(
    inst: RCPSPInstance,
    ops_20: Sequence[StructuralOperatorProgram],
    policy: str,
    *,
    init_add: Optional[RecursiveBayesRidge] = None,
    init_int: Optional[RecursiveBayesRidge] = None,
    neg_reg: Optional[NegativeKnowledgeRegistry] = None,
    max_work: int = 900,
    seed: int = 0,
) -> Tuple[int, float, float]:
    """Run work-equalized closed-loop RCPSP solver returning (verified_mk, total_cpu, mgmt_cpu)."""
    c0 = time.process_time()
    if policy == "ESTABLISHED_ALNS":
        # Match work budget approximately via calibrated iterations (~50 iters ~ 900 prim work)
        ok, mk, _ = run_established_alns_rcpsp(inst, max_iters=60, wall_limit_sec=None, seed=seed)
        assert ok
        return mk, time.process_time() - c0, 0.0

    rng = random.Random(seed)
    static = compute_rcpsp_static_structure(inst)
    prob_ctx = extract_rcpsp_preaction_features(inst)
    init_list = _build_topological_order(inst, static["prio"]["lft"])
    st0, mk0 = decode_ssgs(inst, init_list)
    st0, mk0, list0 = _fbi_with_list(inst, st0, mk0)
    state = RCPSPSearchState(
        cur_list=list(list0), cur_starts=list(st0), cur_mk=mk0,
        best_list=list(list0), best_starts=list(st0), best_mk=mk0,
    )

    aos = NonStationaryBanditUCB(len(ops_20), mode="UCB1", c_ucb=1.0)
    m_add = init_add.clone() if init_add is not None else RecursiveBayesRidge(22, lam=4.0)
    m_int = init_int.clone() if init_int is not None else RecursiveBayesRidge(87, lam=12.0)

    c3 = (prob_ctx[1] + 2.0, prob_ctx[3] / 10.0 + 0.08, prob_ctx[4] + 2.0)
    neg_weights: Optional[List[float]] = None
    mgmt_cpu = 0.0
    if policy == "S22_NEG_ONLY_GUIDED" and neg_reg is not None:
        cm0 = time.process_time()
        sc = [-1.5 * neg_reg.penalty_for_candidate([op], c3)[0] for op in ops_20]
        mx = max(sc)
        exps = [math.exp(max(-12.0, min(12.0, s - mx))) for s in sc]
        z = sum(exps)
        neg_weights = [0.92 * (e / z) + 0.08 / len(ops_20) for e in exps]
        mgmt_cpu += time.process_time() - cm0

    mk_hist = [mk0]
    it = 0
    while state.total_prim_work < max_work and it < 600:
        it += 1
        cm0 = time.process_time()
        if policy == "MEMORYLESS":
            op_idx = rng.randrange(len(ops_20))
        elif policy == "AOS_UCB":
            op_idx = aos.select(list(range(len(ops_20))), rng=rng)
        elif policy == "S22_NEG_ONLY_GUIDED" and neg_weights is not None:
            u = rng.random(); acc = 0.0; op_idx = len(ops_20) - 1
            for j, pr in enumerate(neg_weights):
                acc += pr
                if u <= acc:
                    op_idx = j; break
        else:
            obs = extract_rcpsp_dynamic_observables(
                inst, static, state.cur_list, state.best_list, state.cur_starts,
                state.cur_mk, state.best_mk, state.stag_iters, 0, it, mk_hist,
            )
            st_ctx = (
                obs["cpm_gap_ratio"], obs["structural_criticality"],
                min(3.0, obs["norm_stagnation"]), obs["neighborhood_mobility"],
                obs["structure_preservation"],
            )
            rows_step = [
                {"prob_ctx": prob_ctx, "state_ctx": st_ctx, "selector": s, "transform": t}
                for s, t in ALL_20_PAIRS
            ]
            if policy == "ADDITIVE_CONTEXTUAL_UCB":
                X = np.vstack([_feat_additive_contextual(r) for r in rows_step])
                op_idx, _ = m_add.select_action(X, mode="UCB", alpha=0.65)
            else:
                X = np.vstack([_feat_interaction_structural(r) for r in rows_step])
                op_idx, _ = m_int.select_action(X, mode="UCB", alpha=0.65)
        mgmt_cpu += time.process_time() - cm0

        pb, pc = state.best_mk, state.cur_mk
        comm, wk = exec_rcpsp_op_vm(ops_20[op_idx], inst, static, state, rng)
        if state.best_mk < pb:
            state.stag_iters = 0
        else:
            state.stag_iters += 1
        mk_hist.append(state.best_mk)

        best_drop = 100.0 * (pb - state.best_mk) / max(1.0, float(pb))
        cur_drop = 100.0 * (pc - state.cur_mk) / max(1.0, float(pc))
        rew = (best_drop * 2.5 + max(0.0, cur_drop) * 0.5 + (0.08 if comm else -0.05)) * (10.0 / max(1, wk))

        cm1 = time.process_time()
        if policy == "AOS_UCB":
            aos.update(op_idx, rew)
        elif policy == "ADDITIVE_CONTEXTUAL_UCB":
            m_add.observe(X[op_idx], rew)
        elif policy == "INTERACTION_CONTEXTUAL_UCB":
            m_int.observe(X[op_idx], rew)
        mgmt_cpu += time.process_time() - cm1

    ok, vmk, reason = verify_rcpsp_schedule(inst, state.best_starts)
    assert ok and vmk == state.best_mk, f"P2 verifier error: {reason}"
    return vmk, time.process_time() - c0, mgmt_cpu


def _closed_loop_worker(args: Tuple[int, RCPSPInstance, np.ndarray, np.ndarray, np.ndarray, np.ndarray, List[Tuple[str, float, Tuple[float, float, float]]]]) -> Dict[str, Any]:
    idx, inst, add_X, add_y, int_X, int_y, neg_data = args
    ops_20 = build_20_canonical_rcpsp_ops()

    m_add = RecursiveBayesRidge(add_X.shape[1], lam=4.0)
    m_add.fit_batch(add_X, add_y)
    m_int = RecursiveBayesRidge(int_X.shape[1], lam=12.0)
    m_int.fit_batch(int_X, int_y)

    med_y = float(np.median(add_y))
    nreg = NegativeKnowledgeRegistry(low_utility_threshold_pct=med_y, context_radius=2.0)
    for op_i_str, u, c3 in neg_data:
        nreg.observe_empirical_outcome([ops_20[int(op_i_str)]], u, c3, 0.05, "p2_cl", threshold_pct=med_y)
    nreg.compress_failures("p2_cl")

    # Baseline ILS makespan for relative % gain reporting
    _, base_mk, _ = run_structural_rcpsp_solver(inst, hooks=None, base_perturb_rate=0.15, max_iters=50, wall_limit_sec=None, seed=0)

    policies = (
        "MEMORYLESS",
        "S22_NEG_ONLY_GUIDED",
        "AOS_UCB",
        "ESTABLISHED_ALNS",
        "ADDITIVE_CONTEXTUAL_UCB",
        "INTERACTION_CONTEXTUAL_UCB",
    )
    out_p: Dict[str, Any] = {}
    for pol in policies:
        mks, cpus, mgmts = [], [], []
        for sd in (0, 1):
            mk, cs, mc = _run_closed_loop_rcpsp_instance(
                inst, ops_20, pol, init_add=m_add, init_int=m_int, neg_reg=nreg, max_work=900, seed=sd
            )
            mks.append(mk); cpus.append(cs); mgmts.append(mc)
        mean_mk = sum(mks) / len(mks)
        out_p[pol] = {
            "mean_mk": mean_mk,
            "gain_vs_ils_pct": 100.0 * (base_mk - mean_mk) / base_mk,
            "mean_cpu_sec": sum(cpus) / len(cpus),
            "mean_mgmt_cpu_sec": sum(mgmts) / len(mgmts),
        }
    return {"idx": idx, "task_id": inst.task_id, "base_mk": base_mk, "policies": out_p}


def run_s23_p2_rcpsp_study(out_path: Path, *, max_workers: int = 8) -> Dict[str, Any]:
    t0 = time.perf_counter()
    suites, mans = build_s23_rcpsp_suites()
    ops_20 = build_20_canonical_rcpsp_ops()

    print("[P2] Collecting counterfactual cloned-state datasets on DEV(20), VAL_ID(16), VAL_OOD(16)...", flush=True)
    dev_rows = collect_counterfactual_dataset(suites["S23_RCPSP_DEV"], max_workers=max_workers)
    id_rows = collect_counterfactual_dataset(suites["S23_RCPSP_VAL_ID"], max_workers=max_workers)
    ood_rows = collect_counterfactual_dataset(suites["S23_RCPSP_VAL_OOD"], max_workers=max_workers)

    # Counterfactual sign-inversion audit: check mean utility matrix (selector x transform) from IDENTICAL cloned states!
    cf_matrix: Dict[str, Dict[str, float]] = {}
    for s in RCPSP_SELECTORS:
        cf_matrix[s] = {}
        for t in RCPSP_TRANSFORM_NAMES:
            vals = [r["utility"] for r in dev_rows + id_rows if r["selector"] == s and r["transform"] == t]
            cf_matrix[s][t] = round(statistics.mean(vals), 4)

    # Check if best transform changes across selectors from IDENTICAL cloned states!
    best_tr_by_sel = {s: max(RCPSP_TRANSFORM_NAMES, key=lambda t: cf_matrix[s][t]) for s in RCPSP_SELECTORS}
    worst_tr_by_sel = {s: min(RCPSP_TRANSFORM_NAMES, key=lambda t: cf_matrix[s][t]) for s in RCPSP_SELECTORS}
    # Measure ANOVA-style variance explained by main effects vs selector x transform interaction!
    all_cf = dev_rows + id_rows
    y_all = [r["utility"] for r in all_cf]
    grand_m = statistics.mean(y_all)
    sel_m = {s: statistics.mean(r["utility"] for r in all_cf if r["selector"] == s) for s in RCPSP_SELECTORS}
    tr_m = {t: statistics.mean(r["utility"] for r in all_cf if r["transform"] == t) for t in RCPSP_TRANSFORM_NAMES}
    ss_tot = sum((y - grand_m) ** 2 for y in y_all)
    ss_add = sum((sel_m[r["selector"]] + tr_m[r["transform"]] - 2.0 * grand_m) ** 2 for r in all_cf)
    ss_int = sum((cf_matrix[r["selector"]][r["transform"]] - sel_m[r["selector"]] - tr_m[r["transform"]] + grand_m) ** 2 for r in all_cf)

    counterfactual_audit = {
        "n_cloned_state_evaluations": len(all_cf),
        "selector_by_transform_mean_utility": cf_matrix,
        "best_transform_per_selector": best_tr_by_sel,
        "worst_transform_per_selector": worst_tr_by_sel,
        "distinct_best_transforms_across_selectors": len(set(best_tr_by_sel.values())),
        "variance_explained_additive_pct": round(100.0 * ss_add / max(1e-9, ss_tot), 3),
        "variance_explained_sel_x_trans_interaction_pct": round(100.0 * ss_int / max(1e-9, ss_tot), 3),
        "interaction_to_additive_variance_ratio": round(ss_int / max(1e-9, ss_add), 3),
    }

    # Evaluate ALL 5 distinct predictive regimes!
    train_sels = {"RC_SELECT_PEAK_WINDOW", "RC_SELECT_BOTTLENECK_SUB"}
    unseen_sels = {"RC_SELECT_CRITICAL_BLOCK", "RC_SELECT_RANDOM_WINDOW"}
    train_trs = {"RC_DESTROY_REPAIR_LFT", "RC_DESTROY_REPAIR_WORK", "RC_ADJACENT_SHAKE"}
    unseen_trs = {"RC_DESTROY_REPAIR_SLACK", "RC_CRITICAL_REINSERT"}

    print("[P2] Evaluating 5 distinct generalization regimes...", flush=True)
    regimes = {
        "R1_UNSEEN_INSTANCES_FAMILIAR_FAMILIES": _eval_predictive_regime(dev_rows, id_rows, ops_20),
        "R2_UNSEEN_PROBLEM_FAMILIES": _eval_predictive_regime(dev_rows, ood_rows, ops_20),
        "R3_UNSEEN_SELECTOR_FAMILIES": _eval_predictive_regime(
            [r for r in dev_rows if r["selector"] in train_sels],
            [r for r in id_rows if r["selector"] in unseen_sels],
            ops_20,
        ),
        "R4_UNSEEN_TRANSFORMATIONS": _eval_predictive_regime(
            [r for r in dev_rows if r["transform"] in train_trs],
            [r for r in id_rows if r["transform"] in unseen_trs],
            ops_20,
        ),
        "R5_JOINT_UNSEEN_SELECTOR_AND_PROBLEM_FAMILY": _eval_predictive_regime(
            [r for r in dev_rows if r["selector"] in train_sels],
            [r for r in ood_rows if r["selector"] in unseen_sels],
            ops_20,
        ),
    }

    # Closed-loop work-equalized RCPSP evaluation on VAL_ID & VAL_OOD!
    print("[P2] Running closed-loop work-equalized RCPSP solver on VAL_ID(16) and VAL_OOD(16)...", flush=True)
    add_X_dev = np.vstack([_feat_additive_contextual(r) for r in dev_rows])
    int_X_dev = np.vstack([_feat_interaction_structural(r) for r in dev_rows])
    y_dev = np.array([r["utility"] for r in dev_rows], dtype=np.float64)
    neg_data = [
        (str(r["op_idx"]), r["utility"], (r["prob_ctx"][1] + 2.0, r["prob_ctx"][3] / 10.0 + 0.08, r["prob_ctx"][4] + 2.0))
        for r in dev_rows
    ]

    closed_loop: Dict[str, Any] = {}
    for split_name in ("S23_RCPSP_VAL_ID", "S23_RCPSP_VAL_OOD"):
        insts = suites[split_name]
        tasks = [(i, inst, add_X_dev, y_dev, int_X_dev, y_dev, neg_data) for i, inst in enumerate(insts)]
        outs = []
        with concurrent.futures.ProcessPoolExecutor(max_workers=min(max_workers, len(insts))) as ex:
            for o in ex.map(_closed_loop_worker, tasks):
                outs.append(o)
        outs.sort(key=lambda x: x["idx"])
        pols = list(outs[0]["policies"].keys())
        summ = {}
        for p in pols:
            summ[p] = {
                "mean_mk": round(statistics.mean(o["policies"][p]["mean_mk"] for o in outs), 3),
                "mean_gain_vs_ils_pct": round(statistics.mean(o["policies"][p]["gain_vs_ils_pct"] for o in outs), 3),
                "mean_cpu_sec": round(statistics.mean(o["policies"][p]["mean_cpu_sec"] for o in outs), 4),
                "mean_mgmt_cpu_sec": round(statistics.mean(o["policies"][p]["mean_mgmt_cpu_sec"] for o in outs), 4),
                "mgmt_pct_of_cpu": round(
                    100.0 * statistics.mean(o["policies"][p]["mean_mgmt_cpu_sec"] for o in outs)
                    / max(1e-9, statistics.mean(o["policies"][p]["mean_cpu_sec"] for o in outs)), 2
                ),
            }
        contr = {
            "INT_UCB_vs_MEMORYLESS_mk": paired_perm_ci_explicit(
                [o["policies"]["INTERACTION_CONTEXTUAL_UCB"]["mean_mk"] for o in outs],
                [o["policies"]["MEMORYLESS"]["mean_mk"] for o in outs],
                lower_is_better=True,
            ),
            "INT_UCB_vs_ADD_UCB_mk": paired_perm_ci_explicit(
                [o["policies"]["INTERACTION_CONTEXTUAL_UCB"]["mean_mk"] for o in outs],
                [o["policies"]["ADDITIVE_CONTEXTUAL_UCB"]["mean_mk"] for o in outs],
                lower_is_better=True,
            ),
            "INT_UCB_vs_AOS_UCB_mk": paired_perm_ci_explicit(
                [o["policies"]["INTERACTION_CONTEXTUAL_UCB"]["mean_mk"] for o in outs],
                [o["policies"]["AOS_UCB"]["mean_mk"] for o in outs],
                lower_is_better=True,
            ),
            "INT_UCB_vs_ALNS_mk": paired_perm_ci_explicit(
                [o["policies"]["INTERACTION_CONTEXTUAL_UCB"]["mean_mk"] for o in outs],
                [o["policies"]["ESTABLISHED_ALNS"]["mean_mk"] for o in outs],
                lower_is_better=True,
            ),
        }
        ph_cl = holm_bonferroni([v["p_perm_two_sided"] for v in contr.values()])
        for (k, v), ph_v in zip(contr.items(), ph_cl):
            v["p_holm"] = round(ph_v, 6)
        closed_loop[split_name] = {"summary_by_policy": summ, "paired_contrasts": contr}

    # Adjudicate P2 gate strictly!
    r2_int = regimes["R2_UNSEEN_PROBLEM_FAMILIES"]["models"]["INTERACTION_RIDGE"]
    r2_c = regimes["R2_UNSEEN_PROBLEM_FAMILIES"]["instance_level_contrasts"]["INTERACTION_vs_ADDITIVE_CTX_regret"]
    r5_int = regimes["R5_JOINT_UNSEEN_SELECTOR_AND_PROBLEM_FAMILY"]["models"]["INTERACTION_RIDGE"]
    r5_sh = regimes["R5_JOINT_UNSEEN_SELECTOR_AND_PROBLEM_FAMILY"]["models"]["SHUFFLED_NULL"]
    cl_ood_vs_aos = closed_loop["S23_RCPSP_VAL_OOD"]["paired_contrasts"]["INT_UCB_vs_AOS_UCB_mk"]

    passes_predictive_gate = bool(
        r2_int["auc_high_utility"] >= 0.65
        and r5_int["auc_high_utility"] >= 0.65
        and r5_int["auc_high_utility"] > r5_sh["auc_high_utility"] + 0.05
        and r2_c["delta_mean_favorable"] > 0.0
    )
    passes_closed_loop_gate = bool(
        cl_ood_vs_aos["delta_mean_favorable"] > 0.0 and cl_ood_vs_aos["p_perm_two_sided"] < 0.05
    )

    res = {
        "stage": "SPRINT23_P2_RCPSP_CONTEXTUAL_UTILITY_AND_COUNTERFACTUAL",
        "paid_llm_spend_usd": 0.0,
        "manifests_used": {
            "S23_RCPSP_DEV": mans["S23_RCPSP_DEV"],
            "S23_RCPSP_VAL_ID": mans["S23_RCPSP_VAL_ID"],
            "S23_RCPSP_VAL_OOD": mans["S23_RCPSP_VAL_OOD"],
        },
        "counterfactual_cloned_state_audit": counterfactual_audit,
        "five_evaluation_regimes": regimes,
        "closed_loop_work_equalized_900": closed_loop,
        "gates": {
            "passes_predictive_interaction_gate": passes_predictive_gate,
            "passes_closed_loop_vs_aos_gate": passes_closed_loop_gate,
            "warrants_untouched_s23_rcpsp_confirm": bool(passes_predictive_gate and passes_closed_loop_gate),
        },
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    out = Path("comp_sprint23_contextual/receipts/S23_P2_CONTEXTUAL_RCPSP_RECEIPT.json")
    r = run_s23_p2_rcpsp_study(out, max_workers=8)
    print(f"\nSaved {out} in {r['elapsed_wall_sec']:.1f}s")
    cf = r["counterfactual_cloned_state_audit"]
    print("Counterfactual Cloned-State Best Transform by Selector:", cf["best_transform_per_selector"])
    print("Variance explained: additive=", cf["variance_explained_additive_pct"], "% vs sel*trans interaction=", cf["variance_explained_sel_x_trans_interaction_pct"], "%")
    for rk, rv in r["five_evaluation_regimes"].items():
        print(f"\n=== {rk} ===")
        for m, mv in rv["models"].items():
            print(f"  {m:28s}: AUC={mv['auc_high_utility']:.4f} RMSE={mv['rmse']:.4f} Regret={mv['mean_top_choice_regret']:.4f}")
    for sk, sv in r["closed_loop_work_equalized_900"].items():
        print(f"\n=== Closed-Loop {sk} ===")
        for p, pv in sv["summary_by_policy"].items():
            print(f"  {p:28s}: mk={pv['mean_mk']:6.2f} gain_ILS={pv['mean_gain_vs_ils_pct']:+5.2f}% cpu={pv['mean_cpu_sec']:.3f}s mgmt={pv['mgmt_pct_of_cpu']:4.1f}%")
    print("\nGates:", r["gates"])
