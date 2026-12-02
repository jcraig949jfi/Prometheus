"""Sprint 17 P2 — Residual Intervention Observatory & Task-Clustered Predictive Audit ($0.00 Spend).

Collects exact cloned-state counterfactual intervention datasets using the unified `SCORE_AND_AGE_AB`
transition machinery (`s17_modular_solver.py`) at all 5 authorized residual hooks:
  1. `tie_break`            — compare all tied min-break candidates from identical cloned state
  2. `exploration_schedule` — compare p in {0.15, 0.30, 0.50} from identical cloned non-zero-break state
  3. `clause_weight`        — compare immediate unsat weight bump vs wait (both pure A+B and epistatic weight-aware)
  4. `restart_policy`       — compare clean restart vs continue over H=600 flips (accounting for restart cost)
  5. `multi_step_escape`    — compare all 3 clause literals on stagnating (stag >= 15) non-zero-break exploration steps

Measures INCREMENTAL value over frozen `SCORE_AND_AGE_AB`, delayed outcomes, cycling (unique visited states),
stagnation recovery, solve probability, and runs independent task-clustered bootstrap predictive audits
(`S17_DEV` -> held-out `S17_VAL`) vs. within-group shuffled controls before any discovery or spend.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from comp_sprint16_transitions.s16_offline_signal_audit import (
    fit_l2_linear_scorer,
    fit_symbolic_depth2_tree,
    task_clustered_bootstrap_eval,
)
from comp_sprint16_transitions.s16_transition_observatory import make_within_group_shuffled_dataset
from comp_sprint17_composition.s17_benchmarks import SATInstance, build_s17_sat_suites
from comp_sprint17_composition.s17_modular_solver import (
    DEFAULT_BASE_NOISE,
    ESCAPE_MIN_STAG_STEPS,
    HOOK_SCHEMAS,
    RESTART_MIN_COOLDOWN,
    S17_HARNESS_SEAL_SHA256,
    ResidualHookBundle,
    _UnifiedSATState,
    init_unified_state,
    step_modular_sat,
)


def _rollout_ab(
    st: _UnifiedSATState,
    *,
    horizon: int,
    seed: int,
    hooks: Optional[ResidualHookBundle] = None,
) -> Dict[str, Any]:
    """Roll out a cloned state under the exact unified transition machinery, tracking delayed outcomes & cycling."""
    rng = random.Random(seed)
    ctrs = {"candidate_inspections": 0, "hook_calls": 0, "invalid_hook_outputs": 0, "clamped_hook_outputs": 0}
    start_unsat = len(st.unsat_list)
    min_unsat = start_unsat
    seen_hashes: set[int] = set()
    # Track cycling via sampled assignment hash every 4 steps
    for k in range(horizon):
        if not st.unsat_list:
            min_unsat = 0
            break
        step_modular_sat(st, rng, hooks, ctrs)
        u = len(st.unsat_list)
        if u < min_unsat:
            min_unsat = u
        if (k & 3) == 0:
            seen_hashes.add(hash(tuple(st.assign)))
    final_unsat = len(st.unsat_list)
    solved = 1 if final_unsat == 0 else 0
    return {
        "solved": solved,
        "min_unsat": min_unsat,
        "final_unsat": final_unsat,
        "start_unsat": start_unsat,
        "unique_sampled_states": len(seen_hashes),
        "flips_taken": st.step,
    }


CANDIDATE_VARYING_FEATURES = (
    "break_cnt",
    "make_cnt",
    "net_gain",
    "w_break",
    "w_make",
    "clause_weight_gain",
    "flip_age",
    "flip_count",
    "pos_occ",
    "neg_occ",
    "cur_sat_occ",
    "cur_unsat_occ",
    "second_sat_cnt",
)


def _rollout_ab_multi(
    st: _UnifiedSATState,
    *,
    horizon: int,
    seed: int,
    n_rollouts: int = 3,
    hooks: Optional[ResidualHookBundle] = None,
) -> Dict[str, Any]:
    """Variance-reduced matched-seed rollout averaging `n_rollouts` independent continuations from cloned state."""
    tot_sol = 0
    tot_min = 0
    tot_fin = 0
    tot_uniq = 0
    for k in range(n_rollouts):
        ch = st.clone()
        o = _rollout_ab(ch, horizon=horizon, seed=seed + k * 104729, hooks=hooks)
        tot_sol += o["solved"]
        tot_min += o["min_unsat"]
        tot_fin += o["final_unsat"]
        tot_uniq += o["unique_sampled_states"]
    return {
        "solved": tot_sol / n_rollouts,
        "min_unsat": tot_min / n_rollouts,
        "final_unsat": tot_fin / n_rollouts,
        "unique_sampled_states": tot_uniq / n_rollouts,
    }


def collect_hook_counterfactuals(
    instances: Sequence[SATInstance],
    *,
    seed_base: int = 20261202,
    samples_per_inst_tie: int = 14,
    samples_per_inst_exp: int = 10,
    samples_per_inst_cw: int = 8,
    samples_per_inst_rst: int = 10,
    samples_per_inst_esc: int = 14,
    n_rollouts: int = 3,
) -> Dict[str, List[Dict[str, Any]]]:
    """Collect exact cloned-state counterfactual intervention datasets across all 5 hooks."""
    datasets: Dict[str, List[Dict[str, Any]]] = {
        "tie_break": [],
        "exploration_schedule": [],
        "clause_weight_pure_ab": [],
        "clause_weight_epistatic": [],
        "restart_policy": [],
        "multi_step_escape": [],
    }
    epistatic_tie_bundle = ResidualHookBundle.from_dsl_expressions(
        {"tie_break": "clause_weight_gain * 4.0 + flip_age"},
        base_noise=DEFAULT_BASE_NOISE,
    )

    for idx_i, inst in enumerate(instances):
        st, rng = init_unified_state(inst, seed=idx_i + (seed_base % 997))
        ctrs = {"candidate_inspections": 0, "hook_calls": 0, "invalid_hook_outputs": 0, "clamped_hook_outputs": 0}

        n_tie = 0
        n_exp = 0
        n_cw = 0
        n_rst = 0
        n_esc = 0

        # Warm up 120 steps under exact frozen A+B so we sample genuine residual plateaus!
        for _ in range(120):
            if not st.unsat_list:
                break
            step_modular_sat(st, rng, None, ctrs)

        max_probe_steps = 4500
        for pstep in range(max_probe_steps):
            if not st.unsat_list:
                break
            if (
                n_tie >= samples_per_inst_tie
                and n_exp >= samples_per_inst_exp
                and n_cw >= samples_per_inst_cw
                and n_rst >= samples_per_inst_rst
                and n_esc >= samples_per_inst_esc
            ):
                break

            # Peek current unsatisfied clause cleanly on a cloned RNG probe or step directly
            ci = st.unsat_list[rng.randrange(len(st.unsat_list))]
            a, b, c = inst.clauses[ci]
            c_vars = (abs(a), abs(b), abs(c))
            b0, a0 = st.fast_break_and_age(c_vars[0])
            b1, a1 = st.fast_break_and_age(c_vars[1])
            b2, a2 = st.fast_break_and_age(c_vars[2])
            breaks = (b0, b1, b2)
            ages = (a0, a1, a2)
            zeros = [i for i in (0, 1, 2) if breaks[i] == 0]
            mb = min(breaks)
            mins = [i for i in (0, 1, 2) if breaks[i] == mb]

            # ---------------------------------------------------------------
            # Hook 1: tie_break (when >= 2 candidates tie on min break_cnt)
            # ---------------------------------------------------------------
            if n_tie < samples_per_inst_tie and (pstep % 23 == 0) and (len(zeros) >= 2 or (not zeros and len(mins) >= 2)):
                tied = zeros if len(zeros) >= 2 else mins
                gid = f"{inst.task_id}_tie_{n_tie}"
                f_seed = seed_base ^ (idx_i * 7919 + n_tie * 131 + 11)
                # Baseline choice: max flip_age among tied
                base_age = max(ages[i] for i in tied)
                base_idx = [i for i in tied if ages[i] == base_age][0]

                outcomes = {}
                feats_map = {}
                for i in tied:
                    feats_map[i] = st.full_candidate_features(c_vars[i], ci, include_second=True)
                    ch = st.clone()
                    ch.flip(c_vars[i])
                    if ch.unsat_list and ch.stag_steps >= 200:
                        ch.bump_unsat_weights()
                    outcomes[i] = _rollout_ab_multi(ch, horizon=80, seed=f_seed, n_rollouts=n_rollouts, hooks=None)

                base_out = outcomes[base_idx]
                best_score = max(
                    (10.0 * o["solved"] - o["min_unsat"] - 0.25 * o["final_unsat"]) for o in outcomes.values()
                )
                worst_score = min(
                    (10.0 * o["solved"] - o["min_unsat"] - 0.25 * o["final_unsat"]) for o in outcomes.values()
                )
                for i in tied:
                    o = outcomes[i]
                    sc_i = 10.0 * o["solved"] - o["min_unsat"] - 0.25 * o["final_unsat"]
                    inc_gain = (base_out["min_unsat"] - o["min_unsat"]) + 0.25 * (base_out["final_unsat"] - o["final_unsat"]) + 10.0 * (o["solved"] - base_out["solved"])
                    lbl = 1 if (best_score - worst_score > 0.25 and abs(sc_i - best_score) < 1e-6) else 0
                    datasets["tie_break"].append({
                        "task_id": inst.task_id,
                        "family": inst.family,
                        "branch_group_id": gid,
                        "is_baseline_pick": int(i == base_idx),
                        "incremental_gain_vs_ab": round(inc_gain, 4),
                        "delta_min_unsat_vs_ab": round(base_out["min_unsat"] - o["min_unsat"], 4),
                        "delta_solved_vs_ab": round(o["solved"] - base_out["solved"], 4),
                        "target_label": lbl,
                        "unique_sampled_states": round(o["unique_sampled_states"], 2),
                        "features": feats_map[i],
                    })
                n_tie += 1

            # ---------------------------------------------------------------
            # Hook 2: exploration_schedule (non-zero-break state -> p=0.15 vs 0.30 vs 0.50)
            # ---------------------------------------------------------------
            if n_exp < samples_per_inst_exp and (pstep % 41 == 5) and not zeros:
                gid = f"{inst.task_id}_exp_{n_exp}"
                f_seed = seed_base ^ (idx_i * 6133 + n_exp * 173 + 22)
                st_feats = st.state_features(ci, c_vars, breaks, ages)
                outs_p = {}
                for p_alt in (0.15, 0.30, 0.50):
                    outs_p[p_alt] = _rollout_ab_multi(
                        st, horizon=120, seed=f_seed, n_rollouts=n_rollouts, hooks=ResidualHookBundle(base_noise=p_alt)
                    )
                o30 = outs_p[0.30]
                o15 = outs_p[0.15]
                o50 = outs_p[0.50]
                gain_high = (o30["min_unsat"] - o50["min_unsat"]) + 0.25 * (o30["final_unsat"] - o50["final_unsat"]) + 10.0 * (o50["solved"] - o30["solved"])
                gain_low = (o30["min_unsat"] - o15["min_unsat"]) + 0.25 * (o30["final_unsat"] - o15["final_unsat"]) + 10.0 * (o15["solved"] - o30["solved"])
                sc50 = 10.0 * o50["solved"] - o50["min_unsat"] - 0.25 * o50["final_unsat"]
                sc15 = 10.0 * o15["solved"] - o15["min_unsat"] - 0.25 * o15["final_unsat"]
                prefer_high = 1 if sc50 > sc15 else 0
                datasets["exploration_schedule"].append({
                    "task_id": inst.task_id,
                    "family": inst.family,
                    "branch_group_id": gid,
                    "gain_high_vs_base": round(gain_high, 4),
                    "gain_low_vs_base": round(gain_low, 4),
                    "target_label": prefer_high,
                    "features": st_feats,
                })
                n_exp += 1

            # ---------------------------------------------------------------
            # Hook 3: clause_weight (bump now vs wait — pure A+B AND epistatic weight-aware!)
            # ---------------------------------------------------------------
            if n_cw < samples_per_inst_cw and (pstep % 47 == 11) and st.stag_steps >= 20 and st.steps_since_bump >= 10:
                gid = f"{inst.task_id}_cw_{n_cw}"
                f_seed = seed_base ^ (idx_i * 5119 + n_cw * 197 + 33)
                cw_feats = {
                    k: v
                    for k, v in st.state_features(ci, c_vars, breaks, ages).items()
                    if k in HOOK_SCHEMAS["clause_weight"].input_types
                }
                o_wait = _rollout_ab_multi(st, horizon=120, seed=f_seed, n_rollouts=2, hooks=None)
                ch_bump = st.clone()
                ch_bump.bump_unsat_weights()
                o_bump = _rollout_ab_multi(ch_bump, horizon=120, seed=f_seed, n_rollouts=2, hooks=None)
                gain_pure = (o_wait["min_unsat"] - o_bump["min_unsat"]) + 10.0 * (o_bump["solved"] - o_wait["solved"])
                datasets["clause_weight_pure_ab"].append({
                    "task_id": inst.task_id,
                    "family": inst.family,
                    "branch_group_id": gid,
                    "incremental_gain_vs_ab": round(gain_pure, 4),
                    "target_label": 1 if gain_pure > 0.05 else 0,
                    "features": cw_feats,
                })
                o_ewait = _rollout_ab_multi(st, horizon=120, seed=f_seed, n_rollouts=2, hooks=epistatic_tie_bundle)
                ch_ebump = st.clone()
                ch_ebump.bump_unsat_weights()
                o_ebump = _rollout_ab_multi(ch_ebump, horizon=120, seed=f_seed, n_rollouts=2, hooks=epistatic_tie_bundle)
                gain_epi = (o_ewait["min_unsat"] - o_ebump["min_unsat"]) + 0.25 * (o_ewait["final_unsat"] - o_ebump["final_unsat"]) + 10.0 * (o_ebump["solved"] - o_ewait["solved"])
                datasets["clause_weight_epistatic"].append({
                    "task_id": inst.task_id,
                    "family": inst.family,
                    "branch_group_id": gid,
                    "incremental_gain_vs_ab": round(gain_epi, 4),
                    "target_label": 1 if gain_epi > 0.05 else 0,
                    "features": cw_feats,
                })
                n_cw += 1

            # ---------------------------------------------------------------
            # Hook 4: restart_policy (restart now vs continue for H=900 flips)
            # ---------------------------------------------------------------
            if n_rst < samples_per_inst_rst and st.step > 0 and (st.step % 256 == 0) and st.steps_since_restart >= RESTART_MIN_COOLDOWN:
                gid = f"{inst.task_id}_rst_{n_rst}"
                f_seed = seed_base ^ (idx_i * 4409 + n_rst * 229 + 44)
                rst_feats = {
                    k: v
                    for k, v in st.state_features(ci, c_vars, breaks, ages).items()
                    if k in HOOK_SCHEMAS["restart_policy"].input_types
                }
                o_cont = _rollout_ab_multi(st, horizon=900, seed=f_seed, n_rollouts=2, hooks=None)
                ch_rst = st.clone()
                ch_rst.restart(random.Random(f_seed ^ 0x5A5A))
                o_rst = _rollout_ab_multi(ch_rst, horizon=875, seed=f_seed, n_rollouts=2, hooks=None)
                gain_rst = (o_cont["min_unsat"] - o_rst["min_unsat"]) + 10.0 * (o_rst["solved"] - o_cont["solved"])
                rst_wins = 1 if gain_rst > 0.1 else 0
                datasets["restart_policy"].append({
                    "task_id": inst.task_id,
                    "family": inst.family,
                    "branch_group_id": gid,
                    "incremental_gain_vs_ab": round(gain_rst, 4),
                    "delta_solved_vs_ab": round(o_rst["solved"] - o_cont["solved"], 4),
                    "target_label": rst_wins,
                    "features": rst_feats,
                })
                n_rst += 1

            # ---------------------------------------------------------------
            # Hook 5: multi_step_escape (stagnating non-zero-break -> compare all 3 literals)
            # ---------------------------------------------------------------
            if n_esc < samples_per_inst_esc and (pstep % 23 == 7) and (not zeros) and st.stag_steps >= ESCAPE_MIN_STAG_STEPS:
                gid = f"{inst.task_id}_esc_{n_esc}"
                f_seed = seed_base ^ (idx_i * 3571 + n_esc * 251 + 55)
                outcomes = {}
                feats_map = {}
                for i in (0, 1, 2):
                    feats_map[i] = st.full_candidate_features(c_vars[i], ci, include_second=True)
                    ch = st.clone()
                    ch.flip(c_vars[i])
                    if ch.unsat_list and ch.stag_steps >= 200:
                        ch.bump_unsat_weights()
                    outcomes[i] = _rollout_ab_multi(ch, horizon=100, seed=f_seed, n_rollouts=n_rollouts, hooks=None)

                mean_min = sum(o["min_unsat"] for o in outcomes.values()) / 3.0
                mean_sol = sum(o["solved"] for o in outcomes.values()) / 3.0
                scores_e = {
                    i: 10.0 * o["solved"] - o["min_unsat"] - 0.25 * o["final_unsat"]
                    for i, o in outcomes.items()
                }
                best_sc = max(scores_e.values())
                worst_sc = min(scores_e.values())
                for i in (0, 1, 2):
                    o = outcomes[i]
                    inc_gain = (mean_min - o["min_unsat"]) + 10.0 * (o["solved"] - mean_sol)
                    lbl = 1 if (best_sc - worst_sc > 0.25 and abs(scores_e[i] - best_sc) < 1e-6) else 0
                    datasets["multi_step_escape"].append({
                        "task_id": inst.task_id,
                        "family": inst.family,
                        "branch_group_id": gid,
                        "incremental_gain_vs_ab": round(inc_gain, 4),
                        "delta_solved_vs_mean": round(o["solved"] - mean_sol, 4),
                        "target_label": lbl,
                        "unique_sampled_states": round(o["unique_sampled_states"], 2),
                        "features": feats_map[i],
                    })
                n_esc += 1

            # Advance the live trajectory cleanly using exact frozen A+B
            step_modular_sat(st, rng, None, ctrs)

    return datasets


def _dataset_sha256(records: Sequence[Dict[str, Any]]) -> str:
    return hashlib.sha256(json.dumps(records, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def audit_hook_discoverability(
    hook_key: str,
    dev_recs: Sequence[Dict[str, Any]],
    val_recs: Sequence[Dict[str, Any]],
    feature_names: Sequence[str],
    *,
    is_grouped_choice: bool,
) -> Dict[str, Any]:
    """Run independent task-clustered predictive audit (DEV fit -> held-out VAL eval vs shuffled control)."""
    if len(dev_recs) < 12 or len(val_recs) < 12:
        return {
            "hook": hook_key,
            "n_dev": len(dev_recs),
            "n_val": len(val_recs),
            "verdict": "HOLD_INSUFFICIENT_SAMPLES",
        }

    # For state-level binary hooks (not grouped choices), group by task_id for AUC / task-clustered CI
    top_w, l2_fn = fit_l2_linear_scorer(dev_recs, feature_names, "target_label", l2=12.0, steps=80)
    tree_rule, tree_fn = fit_symbolic_depth2_tree(dev_recs, feature_names, "target_label")

    ev_l2 = task_clustered_bootstrap_eval(val_recs, l2_fn, label_key="target_label", n_boot=300, seed=20261202)
    ev_tree = task_clustered_bootstrap_eval(val_recs, tree_fn, label_key="target_label", n_boot=300, seed=20261202)

    if is_grouped_choice:
        val_shuf = make_within_group_shuffled_dataset(val_recs, label_key="target_label", seed=20261202)
        ev_shuf = task_clustered_bootstrap_eval(val_shuf, l2_fn, label_key="target_label", n_boot=300, seed=20261202)
        primary_metric = max(ev_l2["within_group_pairwise_acc"], ev_tree["within_group_pairwise_acc"])
        primary_ci = ev_l2["within_group_pw_ci95"] if ev_l2["within_group_pairwise_acc"] >= ev_tree["within_group_pairwise_acc"] else ev_tree["within_group_pw_ci95"]
        shuf_metric = ev_shuf["within_group_pairwise_acc"]
    else:
        # Shuffle labels across val_recs within same task for null control
        rng = random.Random(20261202)
        val_shuf = [dict(r) for r in val_recs]
        lbls = [r["target_label"] for r in val_shuf]
        rng.shuffle(lbls)
        for r, lb in zip(val_shuf, lbls):
            r["target_label"] = lb
        ev_shuf = task_clustered_bootstrap_eval(val_shuf, l2_fn, label_key="target_label", n_boot=300, seed=20261202)
        primary_metric = max(ev_l2["auc"], ev_tree["auc"])
        primary_ci = ev_l2["auc_ci95"] if ev_l2["auc"] >= ev_tree["auc"] else ev_tree["auc_ci95"]
        shuf_metric = ev_shuf["auc"]

    pos_rate_val = sum(r["target_label"] for r in val_recs) / len(val_recs)
    mean_inc = sum(float(r.get("incremental_gain_vs_ab", r.get("gain_high_vs_base", 0.0))) for r in val_recs) / len(val_recs)

    if primary_ci[0] > 0.53 and primary_metric >= 0.58:
        verdict = "GREEN_LIGHT"
    elif primary_ci[0] > 0.50:
        verdict = "WEAK_SIGNAL"
    else:
        verdict = "HOLD_NO_SIGNAL"

    return {
        "hook": hook_key,
        "is_grouped_choice": is_grouped_choice,
        "n_dev": len(dev_recs),
        "n_val": len(val_recs),
        "dev_dataset_sha256": _dataset_sha256(dev_recs)[:24],
        "val_dataset_sha256": _dataset_sha256(val_recs)[:24],
        "val_positive_rate": round(pos_rate_val, 4),
        "val_mean_incremental_gain": round(mean_inc, 4),
        "l2_top_weights": top_w,
        "symbolic_tree_rule": tree_rule,
        "l2_val_eval": ev_l2,
        "tree_val_eval": ev_tree,
        "shuffled_control_val_eval": ev_shuf,
        "primary_metric_name": "within_group_pairwise_acc" if is_grouped_choice else "auc",
        "primary_metric": round(primary_metric, 4),
        "primary_ci95": primary_ci,
        "shuffled_metric": round(shuf_metric, 4),
        "economic_gate_verdict": verdict,
    }


def run_p2_observatory_audit(out_path: Path, dataset_cache_path: Optional[Path] = None) -> Dict[str, Any]:
    t0 = time.perf_counter()
    c0 = time.process_time()
    suites, mans = build_s17_sat_suites()

    dev_ds = collect_hook_counterfactuals(suites["S17_DEV"], seed_base=20261202_1)
    val_ds = collect_hook_counterfactuals(suites["S17_VAL"], seed_base=20261202_2)

    if dataset_cache_path is not None:
        dataset_cache_path.parent.mkdir(parents=True, exist_ok=True)
        dataset_cache_path.write_text(
            json.dumps({"dev": dev_ds, "val": val_ds}, separators=(",", ":")),
            encoding="utf-8",
        )

    specs = [
        ("tie_break", list(CANDIDATE_VARYING_FEATURES), True),
        ("exploration_schedule", sorted(HOOK_SCHEMAS["exploration_schedule"].input_types.keys()), False),
        ("clause_weight_pure_ab", sorted(HOOK_SCHEMAS["clause_weight"].input_types.keys()), False),
        ("clause_weight_epistatic", sorted(HOOK_SCHEMAS["clause_weight"].input_types.keys()), False),
        ("restart_policy", sorted(HOOK_SCHEMAS["restart_policy"].input_types.keys()), False),
        ("multi_step_escape", list(CANDIDATE_VARYING_FEATURES), True),
    ]

    audits: Dict[str, Any] = {}
    for hkey, fnames, grouped in specs:
        audits[hkey] = audit_hook_discoverability(
            hkey, dev_ds[hkey], val_ds[hkey], fnames, is_grouped_choice=grouped
        )

    result = {
        "stage": "SPRINT17_P2_RESIDUAL_INTERVENTION_OBSERVATORY",
        "paid_llm_spend_usd": 0.0,
        "harness_seal_sha256": S17_HARNESS_SEAL_SHA256,
        "s17_dev_manifest": mans["S17_DEV"],
        "s17_val_manifest": mans["S17_VAL"],
        "confirm_splits_untouched": ["S17_CONFIRM_ID", "S17_CONFIRM_OOD"],
        "hook_audits": audits,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
        "elapsed_cpu_sec": round(time.process_time() - c0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint17_composition/receipts/S17_P2_OBSERVATORY_AUDIT.json"))
    ap.add_argument("--cache", type=Path, default=Path("comp_sprint17_composition/receipts/S17_P2_DATASETS_CACHE.json"))
    args = ap.parse_args()
    p = args.out
    cache_p = args.cache
    res = run_p2_observatory_audit(p, dataset_cache_path=cache_p)
    print(f"Saved P2 Observatory Audit to {p} in {res['elapsed_wall_sec']:.1f}s wall / {res['elapsed_cpu_sec']:.1f}s CPU")
    for hk, a in res["hook_audits"].items():
        print(
            f"  [{hk:24s}] n_dev={a['n_dev']:4d} n_val={a['n_val']:4d} | "
            f"{a['primary_metric_name']}={a.get('primary_metric', 0):.4f} CI={a.get('primary_ci95')} "
            f"vs shuf={a.get('shuffled_metric', 0):.4f} | pos={a.get('val_positive_rate', 0):.3f} | "
            f"VERDICT={a['economic_gate_verdict']}"
        )
        if "l2_top_weights" in a:
            print(f"      top_l2={a['l2_top_weights'][:5]}")
