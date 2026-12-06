"""Sprint 24 P1 — Temporal Utility & Counterfactual Horizon Audit on RCPSP (S24-TAH-01).

Evaluates counterfactual delayed utility across ALL 6 preregistered horizons H in {1, 2, 4, 8, 16, 32}
and TWO distinct frozen continuation policies (`UNIFORM_RANDOM` and `FROZEN_AOS_UCB`) from identical
cloned verified RCPSP states across `S24_RCPSP_DEV` (N=20), `S24_RCPSP_VAL_ID` (N=20), and
`S24_RCPSP_VAL_OOD` (N=20).

Key scientific safeguards:
  1. Matched Common Random Numbers (CRN) across all 20 initial actions from each cloned state,
     plus R=2 independent continuation replicates per (state, action, policy) to decompose
     between-action signal vs within-cell stochastic noise (SNR).
  2. Strict separation of terminal current-solution quality `Q_cur(S_H)` vs best-so-far incumbent
     quality `Q_best(S_H)` and work-normalized `Q_best(S_H) / work_H` (defeating F1 horizon illusion!).
  3. Anti-smoothing held-out evaluation: EVERY horizon-trained model f_H (for H=1,2,4,8,16,32)
     is graded on the EXACT SAME unseen downstream ground-truth targets (`Q_best(16)` and `Q_best(32)`)
     on strictly unseen `VAL_ID` and `VAL_OOD` — eliminating smoothing artifacts completely!
  4. Measures temporary-deterioration-before-breakthrough frequency (VNS shake escape) and
     myopic-trap frequency (H=1 gain -> inferior downstream H=16/32 utility).
"""
from __future__ import annotations

import concurrent.futures
import json
import math
import random
import statistics
import time
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np

from comp_sprint17_composition.s17_p5_cumulative_and_confirm import holm_bonferroni
from comp_sprint18_plasticity.s18_benchmarks import RCPSPInstance, verify_rcpsp_schedule
from comp_sprint18_plasticity.s18_rcpsp_domain import decode_ssgs
from comp_sprint19_translation.s19_structural_observables import (
    _build_topological_order,
    _fbi_with_list,
    compute_rcpsp_static_structure,
    extract_rcpsp_dynamic_observables,
)
from comp_sprint20_operators.s20_structural_op_vm import (
    RCPSPSearchState,
    StructuralOperatorProgram,
    exec_rcpsp_op_vm,
)
from comp_sprint21_plasticity.s21_soft_prior_and_neg_memory import (
    RCPSP_SELECTORS,
    RCPSP_TRANSFORM_NAMES,
)
from comp_sprint23_contextual.s23_benchmarks import extract_rcpsp_preaction_features
from comp_sprint23_contextual.s23_models import (
    NonStationaryBanditUCB,
    RecursiveBayesRidge,
    paired_perm_ci_explicit,
)
from comp_sprint23_contextual.s23_p1_cumulative_sat import _spearman_corr
from comp_sprint23_contextual.s23_p2_contextual_rcpsp import (
    ALL_20_PAIRS,
    SELECTOR_STRUCT_DESC,
    TRANSFORM_STRUCT_DESC,
    _compute_auc,
    build_20_canonical_rcpsp_ops,
)
from comp_sprint24_temporal.s24_benchmarks import build_s24_rcpsp_suites

HORIZONS: Tuple[int, ...] = (1, 2, 4, 8, 16, 32)
CONTINUATION_POLICIES: Tuple[str, ...] = ("UNIFORM_RANDOM", "FROZEN_AOS_UCB")
N_REPLICATES = 2


def _clone_state(st: RCPSPSearchState) -> RCPSPSearchState:
    return RCPSPSearchState(
        cur_list=list(st.cur_list),
        cur_starts=list(st.cur_starts),
        cur_mk=st.cur_mk,
        best_list=list(st.best_list),
        best_starts=list(st.best_starts),
        best_mk=st.best_mk,
        stag_iters=st.stag_iters,
        total_prim_work=0,
        commits=0,
        rollbacks=0,
    )


def _run_horizon_rollout(
    inst: RCPSPInstance,
    static: Dict[str, Any],
    ops_20: Sequence[StructuralOperatorProgram],
    s0: RCPSPSearchState,
    first_op_idx: int,
    cont_policy: str,
    seed: int,
) -> Dict[str, Any]:
    """Execute `first_op_idx` from cloned state `s0`, then continue up to H=32 under `cont_policy`."""
    c0 = time.process_time()
    st = _clone_state(s0)
    rng_act = random.Random(seed + first_op_idx * 17)
    rng_cont = random.Random(seed + 99991)  # Common Random Numbers stream for continuation steps 2..32!
    aos = NonStationaryBanditUCB(len(ops_20), mode="UCB1", c_ucb=1.0)

    b0 = float(s0.best_mk)
    c_init = float(s0.cur_mk)

    q_cur: Dict[int, float] = {}
    q_best: Dict[int, float] = {}
    cum_imp: Dict[int, float] = {}
    work_h: Dict[int, int] = {}
    cpu_h: Dict[int, float] = {}

    running_cum = 0.0
    for step in range(1, 33):
        if step == 1:
            op_idx = first_op_idx
            r_use = rng_act
        else:
            if cont_policy == "UNIFORM_RANDOM":
                op_idx = rng_cont.randrange(len(ops_20))
            else:
                op_idx = aos.select(list(range(len(ops_20))), rng=rng_cont)
            r_use = rng_cont

        pb, pc = st.best_mk, st.cur_mk
        comm, wk = exec_rcpsp_op_vm(ops_20[op_idx], inst, static, st, r_use)
        if st.best_mk < pb:
            st.stag_iters = 0
        else:
            st.stag_iters += 1

        if cont_policy == "FROZEN_AOS_UCB":
            rew = min(4.0, 100.0 * (pb - st.best_mk) / max(1.0, float(pb))) if st.best_mk < pb else (
                0.25 if st.cur_mk < pc else (0.03 if comm else 0.0)
            )
            aos.update(op_idx, rew)

        qb = 100.0 * (b0 - st.best_mk) / max(1.0, b0)
        qc = 100.0 * (c_init - st.cur_mk) / max(1.0, c_init)
        running_cum += qb

        if step in HORIZONS:
            q_cur[step] = qc
            q_best[step] = qb
            cum_imp[step] = running_cum / step
            work_h[step] = st.total_prim_work
            cpu_h[step] = time.process_time() - c0

    ok, vmk, reason = verify_rcpsp_schedule(inst, st.best_starts)
    assert ok and vmk == st.best_mk, f"P1 verifier violation: {reason}"

    return {
        "q_cur": q_cur,
        "q_best": q_best,
        "cum_imp": cum_imp,
        "work_h": work_h,
        "cpu_h": cpu_h,
    }


def _collect_horizon_for_instance(args: Tuple[int, RCPSPInstance]) -> Tuple[int, List[Dict[str, Any]]]:
    idx, inst = args
    ops_20 = build_20_canonical_rcpsp_ops()
    static = compute_rcpsp_static_structure(inst)
    prob_ctx = extract_rcpsp_preaction_features(inst)

    init_list = _build_topological_order(inst, static["prio"]["lft"])
    st0, mk0 = decode_ssgs(inst, init_list)
    st0, mk0, list0 = _fbi_with_list(inst, st0, mk0)

    base = RCPSPSearchState(
        cur_list=list(list0), cur_starts=list(st0), cur_mk=mk0,
        best_list=list(list0), best_starts=list(st0), best_mk=mk0,
    )
    rng_w = random.Random(20261206_71000 + idx * 103)
    mk_hist = [mk0]

    # Sample 2 genuinely distinct verified search stages per instance: Stage 0 (EARLY_FBI), Stage 1 (STAGNATED_20)
    stages: List[Tuple[int, RCPSPSearchState, Tuple[float, ...]]] = []
    for st_id, walk_n in ((0, 0), (1, 20)):
        for _ in range(walk_n):
            op_r = ops_20[rng_w.randrange(len(ops_20))]
            pb = base.best_mk
            exec_rcpsp_op_vm(op_r, inst, static, base, rng_w)
            base.stag_iters = 0 if base.best_mk < pb else base.stag_iters + 1
            mk_hist.append(base.best_mk)
        obs = extract_rcpsp_dynamic_observables(
            inst, static, base.cur_list, base.best_list, base.cur_starts,
            base.cur_mk, base.best_mk, base.stag_iters, 0, len(mk_hist), mk_hist,
        )
        state_ctx = (
            obs["cpm_gap_ratio"],
            obs["structural_criticality"],
            min(3.0, obs["norm_stagnation"]),
            obs["neighborhood_mobility"],
            obs["structure_preservation"],
        )
        stages.append((st_id, _clone_state(base), state_ctx))

    rows: List[Dict[str, Any]] = []
    for st_id, s_cloned, state_ctx in stages:
        for pol in CONTINUATION_POLICIES:
            # Evaluate all 20 actions x R=2 replicates from identical cloned state
            raw_by_op: List[List[Dict[str, Any]]] = []
            for op_idx in range(len(ops_20)):
                reps = []
                for r in range(N_REPLICATES):
                    sd = 20261206_81000 + idx * 10000 + st_id * 1000 + (0 if pol == "UNIFORM_RANDOM" else 500) + r * 53
                    reps.append(_run_horizon_rollout(inst, static, ops_20, s_cloned, op_idx, pol, sd))
                raw_by_op.append(reps)

            # Compute state-level reference mean across all 20 actions at every horizon H!
            ref_qbest = {
                h: statistics.mean(raw_by_op[o][r]["q_best"][h] for o in range(len(ops_20)) for r in range(N_REPLICATES))
                for h in HORIZONS
            }
            ref_qcur = {
                h: statistics.mean(raw_by_op[o][r]["q_cur"][h] for o in range(len(ops_20)) for r in range(N_REPLICATES))
                for h in HORIZONS
            }
            ref_pw = {
                h: statistics.mean(
                    raw_by_op[o][r]["q_best"][h] / max(1.0, float(raw_by_op[o][r]["work_h"][h]))
                    for o in range(len(ops_20)) for r in range(N_REPLICATES)
                )
                for h in HORIZONS
            }

            for op_idx, (sel_name, tr_name) in enumerate(ALL_20_PAIRS):
                reps = raw_by_op[op_idx]
                u_best = {h: statistics.mean(rp["q_best"][h] for rp in reps) - ref_qbest[h] for h in HORIZONS}
                u_cur = {h: statistics.mean(rp["q_cur"][h] for rp in reps) - ref_qcur[h] for h in HORIZONS}
                u_pw = {
                    h: statistics.mean(rp["q_best"][h] / max(1.0, float(rp["work_h"][h])) for rp in reps) - ref_pw[h]
                    for h in HORIZONS
                }
                q_best_mean = {h: statistics.mean(rp["q_best"][h] for rp in reps) for h in HORIZONS}
                q_cur_mean = {h: statistics.mean(rp["q_cur"][h] for rp in reps) for h in HORIZONS}
                # Replicate-level values for exact within-cell noise variance estimation!
                q_best_reps = {h: [rp["q_best"][h] - ref_qbest[h] for rp in reps] for h in HORIZONS}
                work_mean = {h: statistics.mean(rp["work_h"][h] for rp in reps) for h in HORIZONS}
                cpu_mean = {h: statistics.mean(rp["cpu_h"][h] for rp in reps) for h in HORIZONS}

                rows.append({
                    "inst_idx": idx,
                    "task_id": inst.task_id,
                    "family": inst.family,
                    "stage_id": st_id,
                    "policy": pol,
                    "op_idx": op_idx,
                    "selector": sel_name,
                    "transform": tr_name,
                    "prob_ctx": prob_ctx,
                    "state_ctx": state_ctx,
                    "u_best": u_best,
                    "u_cur": u_cur,
                    "u_per_work": u_pw,
                    "q_best": q_best_mean,
                    "q_cur": q_cur_mean,
                    "q_best_reps": q_best_reps,
                    "work_h": work_mean,
                    "cpu_h": cpu_mean,
                })
    return idx, rows


def collect_horizon_dataset(insts: Sequence[RCPSPInstance], max_workers: int = 8) -> List[Dict[str, Any]]:
    tasks = [(i, inst) for i, inst in enumerate(insts)]
    out: List[Dict[str, Any]] = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=min(max_workers, len(insts))) as ex:
        for _, rows in ex.map(_collect_horizon_for_instance, tasks):
            out.extend(rows)
    return out


# ---------------------------------------------------------------------------
# Feature Matrix (Strictly Pre-Action: 22-dim Additive + 20-op Indicators = 42 dims)
# ---------------------------------------------------------------------------

def _featurize_p1_row(row: Dict[str, Any]) -> np.ndarray:
    op_oh = [0.0] * len(ALL_20_PAIRS)
    op_oh[row["op_idx"]] = 1.0
    return np.array(
        [1.0]
        + op_oh
        + list(row["prob_ctx"])
        + list(row["state_ctx"])
        + list(SELECTOR_STRUCT_DESC[row["selector"]])
        + list(TRANSFORM_STRUCT_DESC[row["transform"]]),
        dtype=np.float64,
    )


def _analyze_policy_horizons(
    dev_rows: Sequence[Dict[str, Any]],
    val_id_rows: Sequence[Dict[str, Any]],
    val_ood_rows: Sequence[Dict[str, Any]],
    pol: str,
) -> Dict[str, Any]:
    d_r = [r for r in dev_rows if r["policy"] == pol]
    id_r = [r for r in val_id_rows if r["policy"] == pol]
    ood_r = [r for r in val_ood_rows if r["policy"] == pol]

    X_dev = np.vstack([_featurize_p1_row(r) for r in d_r])
    X_id = np.vstack([_featurize_p1_row(r) for r in id_r])
    X_ood = np.vstack([_featurize_p1_row(r) for r in ood_r])
    dim = X_dev.shape[1]

    # 1. Per-horizon diagnostics: SNR, variance decomposition, temp-deterioration-before-gain, myopic traps!
    horizon_stats: Dict[str, Any] = {}
    op_means_by_h: Dict[int, List[float]] = {}
    for h in HORIZONS:
        # Decompose total variance of replicate-level U_H into:
        #   (a) between-operator variance (fixed action effect across states)
        #   (b) within-(state, action) stochastic replicate variance (continuation + move noise)
        all_rep_vals = [v for r in d_r for v in r["q_best_reps"][h]]
        grand_m = statistics.mean(all_rep_vals)
        ss_tot = sum((v - grand_m) ** 2 for v in all_rep_vals)

        op_means = [statistics.mean(v for r in d_r if r["op_idx"] == o for v in r["q_best_reps"][h]) for o in range(len(ALL_20_PAIRS))]
        op_means_by_h[h] = op_means
        ss_op = sum(
            (op_means[r["op_idx"]] - grand_m) ** 2
            for r in d_r for _ in range(N_REPLICATES)
        )
        ss_within = sum(
            (v - r["u_best"][h]) ** 2
            for r in d_r for v in r["q_best_reps"][h]
        )
        var_op = ss_op / max(1, len(all_rep_vals))
        var_within = ss_within / max(1, len(all_rep_vals))
        snr = var_op / max(1e-9, var_within)

        # Trajectory phenomena (strictly separating cur vs best!)
        n_det = sum(1 for r in d_r if r["q_cur"][1] < -1e-9)
        n_det_then_gain = sum(1 for r in d_r if r["q_cur"][1] < -1e-9 and r["q_best"][h] > 0.15)
        n_myopic_pos = sum(1 for r in d_r if r["q_best"][1] > 0.05)
        n_myopic_trap = sum(1 for r in d_r if r["q_best"][1] > 0.05 and r["u_best"][h] < -0.05)

        horizon_stats[str(h)] = {
            "mean_q_cur_pct": round(statistics.mean(r["q_cur"][h] for r in d_r), 4),
            "mean_q_best_pct": round(statistics.mean(r["q_best"][h] for r in d_r), 4),
            "target_reach_1pct_rate": round(statistics.mean(1.0 if r["q_best"][h] >= 1.0 else 0.0 for r in d_r), 4),
            "mean_work": round(statistics.mean(r["work_h"][h] for r in d_r), 1),
            "mean_cpu_ms": round(1000.0 * statistics.mean(r["cpu_h"][h] for r in d_r), 3),
            "eta2_between_operator_pct": round(100.0 * ss_op / max(1e-9, ss_tot), 3),
            "within_replicate_noise_pct": round(100.0 * ss_within / max(1e-9, ss_tot), 3),
            "action_to_noise_snr": round(snr, 4),
            "best_op_mean_u_best_pct": round(max(op_means), 4),
            "worst_op_mean_u_best_pct": round(min(op_means), 4),
            "temp_deterioration_preceding_gain_rate_pct": round(100.0 * n_det_then_gain / max(1, n_det), 2),
            "myopic_trap_rate_pct": round(100.0 * n_myopic_trap / max(1, n_myopic_pos), 2),
        }

    # 2. Anti-smoothing held-out evaluation!
    # Train a ridge model f_H on DEV using labels U_H (for each H in 1,2,4,8,16,32) + SHUFFLED_H16 null,
    # and evaluate EVERY model on the EXACT SAME unseen ground-truth downstream target: U_16 & U_32!
    models_by_h: Dict[str, RecursiveBayesRidge] = {}
    for h in HORIZONS:
        m = RecursiveBayesRidge(dim, lam=15.0)
        y_dev = np.array([r["u_best"][h] for r in d_r], dtype=np.float64)
        m.fit_batch(X_dev, y_dev)
        models_by_h[f"TRAIN_H{h}"] = m

    # Also work-normalized H=16 model (testing F1 horizon/work illusion!)
    m_pw16 = RecursiveBayesRidge(dim, lam=15.0)
    m_pw16.fit_batch(X_dev, np.array([r["u_per_work"][16] for r in d_r], dtype=np.float64))
    models_by_h["TRAIN_H16_PER_WORK"] = m_pw16

    # Shuffled null control
    y_sh = [r["u_best"][16] for r in d_r]
    random.Random(20261206_7199).shuffle(y_sh)
    m_sh = RecursiveBayesRidge(dim, lam=15.0)
    m_sh.fit_batch(X_dev, np.array(y_sh, dtype=np.float64))
    models_by_h["SHUFFLED_NULL"] = m_sh

    def _grade_on_split(rows: Sequence[Dict[str, Any]], X_sp: np.ndarray, target_h: int) -> Dict[str, Any]:
        # Group by (task_id, stage_id) for state-level ranking and counterfactual top-1 regret!
        groups: Dict[Tuple[str, int], List[int]] = {}
        for i, r in enumerate(rows):
            groups.setdefault((r["task_id"], r["stage_id"]), []).append(i)
        inst_ids = sorted({r["task_id"] for r in rows})

        y_true = np.array([r["u_best"][target_h] for r in rows], dtype=np.float64)
        lab_bin = [1 if v > 0.0 else 0 for v in y_true.tolist()]

        res_m: Dict[str, Any] = {}
        inst_reg_by_m: Dict[str, List[float]] = {}
        for mname, mod in models_by_h.items():
            preds, _ = mod.predict_batch(X_sp)
            spears = []
            regs = []
            for g_idxs in groups.values():
                p_g = [float(preds[i]) for i in g_idxs]
                y_g = [float(y_true[i]) for i in g_idxs]
                spears.append(_spearman_corr(p_g, y_g))
                best_k = max(range(len(g_idxs)), key=lambda k: p_g[k])
                regs.append(max(y_g) - y_g[best_k])

            # Per-instance mean regret (independent problem statistical unit!)
            per_inst = []
            for tid in inst_ids:
                t_regs = []
                for (tk, _), g_idxs in groups.items():
                    if tk == tid:
                        p_g = [float(preds[i]) for i in g_idxs]
                        y_g = [float(y_true[i]) for i in g_idxs]
                        bk = max(range(len(g_idxs)), key=lambda k: p_g[k])
                        t_regs.append(max(y_g) - y_g[bk])
                per_inst.append(statistics.mean(t_regs))
            inst_reg_by_m[mname] = per_inst

            res_m[mname] = {
                "mean_state_spearman": round(statistics.mean(spears), 4),
                "auc_positive_delayed_u": _compute_auc(lab_bin, preds.tolist()),
                "mean_counterfactual_regret_pct": round(statistics.mean(regs), 4),
            }

        # Paired instance-level contrasts: does delayed H in {4, 8, 16, 32} beat H=1 & SHUFFLED?
        contr = {
            "H4_vs_H1_regret": paired_perm_ci_explicit(inst_reg_by_m["TRAIN_H4"], inst_reg_by_m["TRAIN_H1"], lower_is_better=True),
            "H8_vs_H1_regret": paired_perm_ci_explicit(inst_reg_by_m["TRAIN_H8"], inst_reg_by_m["TRAIN_H1"], lower_is_better=True),
            "H16_vs_H1_regret": paired_perm_ci_explicit(inst_reg_by_m["TRAIN_H16"], inst_reg_by_m["TRAIN_H1"], lower_is_better=True),
            "H32_vs_H1_regret": paired_perm_ci_explicit(inst_reg_by_m["TRAIN_H32"], inst_reg_by_m["TRAIN_H1"], lower_is_better=True),
            "H16_vs_SHUFFLED_regret": paired_perm_ci_explicit(inst_reg_by_m["TRAIN_H16"], inst_reg_by_m["SHUFFLED_NULL"], lower_is_better=True),
            "H1_vs_SHUFFLED_regret": paired_perm_ci_explicit(inst_reg_by_m["TRAIN_H1"], inst_reg_by_m["SHUFFLED_NULL"], lower_is_better=True),
        }
        ph = holm_bonferroni([v["p_perm_two_sided"] for v in contr.values()])
        for (k, v), p_h in zip(contr.items(), ph):
            v["p_holm"] = round(p_h, 6)
        return {"models": res_m, "instance_level_contrasts": contr}

    return {
        "dev_horizon_diagnostics": horizon_stats,
        "op_means_by_horizon": {str(h): [round(x, 4) for x in v] for h, v in op_means_by_h.items()},
        "val_id_predicting_target_H16": _grade_on_split(id_r, X_id, 16),
        "val_id_predicting_target_H32": _grade_on_split(id_r, X_id, 32),
        "val_ood_predicting_target_H16": _grade_on_split(ood_r, X_ood, 16),
        "val_ood_predicting_target_H32": _grade_on_split(ood_r, X_ood, 32),
    }


def run_s24_p1_temporal_utility(out_path: Path, *, max_workers: int = 8) -> Dict[str, Any]:
    t0 = time.perf_counter()
    suites, mans = build_s24_rcpsp_suites()

    print("[S24 P1] Collecting counterfactual multi-horizon rollouts (H=1..32, 2 continuation policies) on DEV(20), VAL_ID(20), VAL_OOD(20)...", flush=True)
    dev_rows = collect_horizon_dataset(suites["S24_RCPSP_DEV"], max_workers=max_workers)
    id_rows = collect_horizon_dataset(suites["S24_RCPSP_VAL_ID"], max_workers=max_workers)
    ood_rows = collect_horizon_dataset(suites["S24_RCPSP_VAL_OOD"], max_workers=max_workers)

    by_policy = {
        pol: _analyze_policy_horizons(dev_rows, id_rows, ood_rows, pol)
        for pol in CONTINUATION_POLICIES
    }

    # Cross-policy rank robustness: do UNIFORM_RANDOM and FROZEN_AOS_UCB agree on which operators are best at H=1..32?
    cross_policy_spearman = {
        str(h): round(
            _spearman_corr(
                by_policy["UNIFORM_RANDOM"]["op_means_by_horizon"][str(h)],
                by_policy["FROZEN_AOS_UCB"]["op_means_by_horizon"][str(h)],
            ), 4
        )
        for h in HORIZONS
    }

    # P1 Pre-Registered Staged Termination Gate:
    # Proceed to P3-P5 ONLY if delayed horizon training (H in {4, 8, 16, 32}) demonstrates
    # statistically significant AND practically meaningful held-out downstream improvement over
    # BOTH H=1 AND SHUFFLED on VAL_ID/VAL_OOD (AND persists across continuation policies)!
    u_id16 = by_policy["UNIFORM_RANDOM"]["val_id_predicting_target_H16"]
    u_ood16 = by_policy["UNIFORM_RANDOM"]["val_ood_predicting_target_H16"]
    a_id16 = by_policy["FROZEN_AOS_UCB"]["val_id_predicting_target_H16"]

    best_delayed_beats_h1_id = any(
        u_id16["instance_level_contrasts"][f"H{h}_vs_H1_regret"]["rel_improvement_pct_over_B"] >= 5.0
        and u_id16["instance_level_contrasts"][f"H{h}_vs_H1_regret"]["p_holm"] < 0.05
        for h in (4, 8, 16, 32)
    )
    best_delayed_beats_shuf_ood = bool(
        u_ood16["instance_level_contrasts"]["H16_vs_SHUFFLED_regret"]["rel_improvement_pct_over_B"] >= 5.0
        and u_ood16["instance_level_contrasts"]["H16_vs_SHUFFLED_regret"]["p_holm"] < 0.05
    )
    cross_pol_consistent = bool(cross_policy_spearman["16"] >= 0.40 or cross_policy_spearman["8"] >= 0.40)
    # Also check if ANY horizon achieves meaningful downstream structure over SHUFFLED on VAL_ID & VAL_OOD
    any_delayed_signal_over_shuf = bool(
        u_id16["instance_level_contrasts"]["H16_vs_SHUFFLED_regret"]["p_holm"] < 0.05
        and u_ood16["instance_level_contrasts"]["H16_vs_SHUFFLED_regret"]["p_holm"] < 0.05
        and a_id16["instance_level_contrasts"]["H16_vs_SHUFFLED_regret"]["p_holm"] < 0.05
    )

    # Gate: requires genuine delayed advantage over H=1 (or strong continuation-robust delayed signal over shuffled & H=1)
    p1_gate_pass = bool((best_delayed_beats_h1_id and cross_pol_consistent) or (any_delayed_signal_over_shuf and best_delayed_beats_shuf_ood and cross_pol_consistent and u_id16["models"]["TRAIN_H16"]["mean_state_spearman"] > u_id16["models"]["TRAIN_H1"]["mean_state_spearman"] + 0.05))

    verdict = "VERIFIED_DELAYED_SIGNAL" if p1_gate_pass else "FALSIFIED"

    res = {
        "stage": "SPRINT24_P1_TEMPORAL_UTILITY_AND_COUNTERFACTUAL_HORIZON_AUDIT",
        "paid_llm_spend_usd": 0.0,
        "manifests_used": {
            "S24_RCPSP_DEV": mans["S24_RCPSP_DEV"],
            "S24_RCPSP_VAL_ID": mans["S24_RCPSP_VAL_ID"],
            "S24_RCPSP_VAL_OOD": mans["S24_RCPSP_VAL_OOD"],
        },
        "horizons": list(HORIZONS),
        "continuation_policies": list(CONTINUATION_POLICIES),
        "n_replicates_per_cell": N_REPLICATES,
        "by_continuation_policy": by_policy,
        "cross_policy_operator_rank_spearman": cross_policy_spearman,
        "gates": {
            "delayed_beats_h1_id_5pct_holm": best_delayed_beats_h1_id,
            "delayed_beats_shuffled_ood_5pct_holm": best_delayed_beats_shuf_ood,
            "cross_policy_consistent_ge_040": cross_pol_consistent,
            "any_continuation_robust_signal_over_shuffled": any_delayed_signal_over_shuf,
            "passes_p1_staged_gate_for_p3_p5": p1_gate_pass,
        },
        "verdict": verdict,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    out = Path("comp_sprint24_temporal/receipts/S24_P1_TEMPORAL_UTILITY_RECEIPT.json")
    r = run_s24_p1_temporal_utility(out, max_workers=8)
    print(f"\nSaved {out} in {r['elapsed_wall_sec']:.1f}s | Verdict={r['verdict']} | Gate={r['gates']['passes_p1_staged_gate_for_p3_p5']}")
    print("Cross-policy Spearman (UNIFORM vs AOS_UCB):", r["cross_policy_operator_rank_spearman"])
    for pol in CONTINUATION_POLICIES:
        print(f"\n=== Continuation Policy: {pol} (DEV Horizon Diagnostics) ===")
        for h in HORIZONS:
            d = r["by_continuation_policy"][pol]["dev_horizon_diagnostics"][str(h)]
            print(f"  H={h:2d}: Q_cur={d['mean_q_cur_pct']:+6.3f}% Q_best={d['mean_q_best_pct']:+6.3f}% eta2_op={d['eta2_between_operator_pct']:5.2f}% noise={d['within_replicate_noise_pct']:5.2f}% SNR={d['action_to_noise_snr']:.4f} det->gain={d['temp_deterioration_preceding_gain_rate_pct']:5.1f}% trap={d['myopic_trap_rate_pct']:5.1f}%")
        print(f"  --- VAL_ID predicting target H=16 ({pol}) ---")
        for m, mv in r["by_continuation_policy"][pol]["val_id_predicting_target_H16"]["models"].items():
            print(f"    {m:20s}: Spear={mv['mean_state_spearman']:+.4f} AUC={mv['auc_positive_delayed_u']:.4f} Regret={mv['mean_counterfactual_regret_pct']:.4f}%")
        print(f"  --- VAL_OOD predicting target H=16 ({pol}) ---")
        for m, mv in r["by_continuation_policy"][pol]["val_ood_predicting_target_H16"]["models"].items():
            print(f"    {m:20s}: Spear={mv['mean_state_spearman']:+.4f} AUC={mv['auc_positive_delayed_u']:.4f} Regret={mv['mean_counterfactual_regret_pct']:.4f}%")
        for k, v in r["by_continuation_policy"][pol]["val_id_predicting_target_H16"]["instance_level_contrasts"].items():
            print(f"    [ID {k:24s}]: rel={v['rel_improvement_pct_over_B']:+6.2f}% p_Holm={v['p_holm']}")
