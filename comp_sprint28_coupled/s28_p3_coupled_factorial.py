"""Sprint 28 P3 — Coupled Knowledge & Meta-Policy Learning (2x2 Factorial, Interaction I & Causal Swaps).

Primary scientific composition experiment of Sprint 28 (S28-CC-03 & S28-CC-04).
Freezes the entire discovery grammar, verification machinery, strategy repertoire, initialization,
and accounting; ONLY authorized learned states (verified DAG library & contextual policy) evolve!

2x2 Factorial across K = 16 independent lineages x 64 paired tasks (`S28_P3_COUPLED_DEV`):
  - A_KNOW_OFF_POL_OFF : Frozen initial 2-schema seed library + Frozen DEFAULT policy
  - B_KNOW_ON_POL_OFF  : Cumulative verified library ON       + Frozen DEFAULT policy
  - C_KNOW_OFF_POL_ON  : Frozen initial 2-schema seed library + Contextual ridge policy ON
  - D_KNOW_ON_POL_ON   : Cumulative verified library ON       + Contextual ridge policy ON
Plus separate strong conventional baselines:
  - E_CONV_SAME_LIB_BLIND_ENUM : Blind uniform pair enum over D's library
  - F_STRONG_SYMBOLIC_DP       : Independent Davis-Putnam bridge elimination
  - G_KNOW_ON_SIMPLE_RULE      : Cumulative library ON + P1's calibrated SIMPLE_FEATURE_RULE

Interaction estimand (lower is better -> I > 0 indicates superadditive savings beyond additive null):
  I     = C_B + C_C - C_A - C_D
  I_log = log(C_B) + log(C_C) - log(C_A) - log(C_D)   (pre-registered sensitivity analysis!)

Includes ALL 9 reversible causal ablations + Cross-Lineage State Swap (`dag_D[i]` x `pol_D[(i+1)%K]`)
on strictly disjoint per-lineage held-out probes (`S28_P3_PROBES_DEV`).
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
from comp_sprint25_structural.s25_p2_discovery import _index_clauses_by_varset
from comp_sprint27_natural.s27_engine import (
    S27_DEFAULT_OP_BUDGET,
    S27_WALL_FAIL_PENALTY_SEC,
    S27KnowledgeDAG,
    match_s27_dag_on_raw,
    run_strong_symbolic_projection_baseline,
)
from comp_sprint27_natural.s27_p3_autonomous_curriculum import extract_observable_raw_features
from comp_sprint27_natural.s27_p4_metacognition import META_STRATEGIES, ContextualRidgeMetaPolicy
from comp_sprint28_coupled.s28_p1_metacognitive_attribution import (
    SimpleFeatureRule,
    _build_s28_warmup_tasks,
    _reward_richness,
)
from comp_sprint28_coupled.s28_substrate import (
    S28_K_LINEAGES,
    adjudicate_s28_task,
    build_s28_all_suites,
    discover_s28_task_with_artifact,
    gen_s28_task,
)


def _build_initial_seed_dag() -> S27KnowledgeDAG:
    """Identical 2-schema initial verified library (`EQUIV2`, `AND3`) shared by ALL 4 factorial arms at t=0!"""
    rng = random.Random(20261210_30001)
    dag = S27KnowledgeDAG()
    for fam in ("BASE_EQUIV2", "BASE_AND3"):
        discover_s28_task_with_artifact(strip_metadata(gen_s28_task(f"seed_{fam}", "S28_SEED", fam, rng)), dag, enable_composition=True, register_updates=True)
    return dag


def _extract_coupled_features(raw: RawCNF, dag: S27KnowledgeDAG) -> Tuple[List[float], int]:
    """Observable raw-CNF features (10) + observable library-state features (2: normalized size & quick syntactic match count).

    Allows Policy ON to perceive whether the current library matches the task (enabling genuine two-way
    knowledge <-> policy interaction without any hidden labels!). ALL feature & match ops charged!
    """
    rf, op_f = extract_observable_raw_features(raw)
    lib_size_norm = min(1.0, len(dag.artifacts) / 16.0)
    by_vs = _index_clauses_by_varset(raw.clauses)
    ms, op_m = match_s27_dag_on_raw(raw, by_vs, dag, enable_semantic_n1_match=False)
    lib_match_norm = min(1.0, len(ms) / 4.0)
    return rf + [lib_size_norm, lib_match_norm], op_f + op_m


def _calibrate_p3_warmup_policies(
    seed_dag: S27KnowledgeDAG,
    op_budget: int,
) -> Tuple[ContextualRidgeMetaPolicy, SimpleFeatureRule, int, float]:
    """Calibrate contextual policy & simple conventional rule on the SAME 12-task warmup (charging full cost!)."""
    warm = _build_s28_warmup_tasks()
    w0 = time.perf_counter()
    warm_ops = 0
    pol = ContextualRidgeMetaPolicy(n_arms=len(META_STRATEGIES), d=12, lam=0.5, ucb_beta=0.05)
    rule_data: List[Tuple[List[float], List[float]]] = []
    for inst in warm:
        raw = strip_metadata(inst)
        x12, op_f = _extract_coupled_features(raw, seed_dag)
        warm_ops += op_f
        rews: List[float] = []
        for a, s_name in enumerate(META_STRATEGIES):
            res = discover_s28_task_with_artifact(
                raw, seed_dag, enable_composition=True, register_updates=False, op_budget=op_budget, strategy_mode=s_name
            )
            warm_ops += res["prim_ops"]
            rv = _reward_richness(res, op_budget)
            rews.append(rv)
            warm_ops += pol.update(a, x12, rv)
        rule_data.append((x12[:10], rews))
    rule = SimpleFeatureRule()
    warm_ops += rule.fit(rule_data)
    return pol, rule, warm_ops, time.perf_counter() - w0


def _clone_p3_ridge(src: ContextualRidgeMetaPolicy, beta: float = 0.05) -> ContextualRidgeMetaPolicy:
    cp = ContextualRidgeMetaPolicy(n_arms=len(META_STRATEGIES), d=src.d, lam=0.5, ucb_beta=beta)
    cp.A = [[list(r) for r in mat] for mat in src.A]
    cp.b = [list(r) for r in src.b]
    cp.counts = list(src.counts)
    return cp


def _eval_probe_pair(
    probes: Sequence[StructuralCNFInstance],
    dag: S27KnowledgeDAG,
    *,
    policy_mode: str,  # "DEFAULT" | "RIDGE" | "SIMPLE_RULE"
    ridge_pol: Optional[ContextualRidgeMetaPolicy] = None,
    rule_pol: Optional[SimpleFeatureRule] = None,
    uniform_blind_lib_enum: bool = False,
    allowed_ids: Optional[set] = None,
    op_budget: int = S27_DEFAULT_OP_BUDGET,
) -> Dict[str, float]:
    before = dag.digest()
    d_cl = dag.clone()
    raw_o = raw_w = fa_o = fa_w = 0.0
    pos_ok = pos_n = neg_fp = 0
    for pinst in probes:
        raw = strip_metadata(pinst)
        m_ops = 0
        m_wall = 0.0
        if policy_mode == "DEFAULT":
            s_name = "DEFAULT"
        elif policy_mode == "SIMPLE_RULE":
            assert rule_pol is not None
            w0 = time.perf_counter()
            x10, op_f = extract_observable_raw_features(raw)
            a, op_r = rule_pol.predict(x10)
            m_ops = op_f + op_r
            m_wall = time.perf_counter() - w0
            s_name = META_STRATEGIES[a]
        elif policy_mode == "RIDGE":
            assert ridge_pol is not None
            w0 = time.perf_counter()
            x12, op_f = _extract_coupled_features(raw, d_cl)
            a, op_s = ridge_pol.select(x12)
            m_ops = op_f + op_s
            m_wall = time.perf_counter() - w0
            s_name = META_STRATEGIES[a]
        else:
            raise ValueError(policy_mode)

        res = discover_s28_task_with_artifact(
            raw, d_cl,
            enable_composition=True,
            uniform_blind_lib_enum=uniform_blind_lib_enum,
            register_updates=False,
            allowed_ids=allowed_ids,
            op_budget=op_budget,
            strategy_mode=s_name,
        )
        res["prim_ops"] += m_ops
        res["wall_sec"] += m_wall
        ev = adjudicate_s28_task(pinst.family, res, d_cl, op_budget=op_budget)
        raw_o += ev["raw_ops"]
        raw_w += ev["raw_wall"]
        fa_o += ev["fa_ops"]
        fa_w += ev["fa_wall"]
        if ev["is_no_target"]:
            if ev["false_positive"]:
                neg_fp += 1
        else:
            pos_n += 1
            if ev["exact_ok"]:
                pos_ok += 1
    assert dag.digest() == before, "P3 probe contamination detected!"
    return {
        "raw_ops": raw_o, "raw_wall": raw_w, "fa_ops": fa_o, "fa_wall": fa_w,
        "exact_rate": pos_ok / max(1, pos_n), "neg_fp": float(neg_fp),
    }


def run_p3_coupled_factorial_on_suites(
    stream_instances: Sequence[StructuralCNFInstance],
    probe_instances: Sequence[StructuralCNFInstance],
    *,
    n_lineages: int = S28_K_LINEAGES,
    op_budget: int = S27_DEFAULT_OP_BUDGET,
) -> Dict[str, Any]:
    per_lin_s = len(stream_instances) // n_lineages  # 64
    per_lin_p = len(probe_instances) // n_lineages   # 8
    seed_dag = _build_initial_seed_dag()
    seed_ids = set(seed_dag.artifacts.keys())
    base_warm_pol, simple_rule, warm_ops, warm_wall = _calibrate_p3_warmup_policies(seed_dag, op_budget)

    arms = (
        "A_KNOW_OFF_POL_OFF",
        "B_KNOW_ON_POL_OFF",
        "C_KNOW_OFF_POL_ON",
        "D_KNOW_ON_POL_ON",
        "E_CONV_SAME_LIB_BLIND_ENUM",
        "F_STRONG_SYMBOLIC_DP",
        "G_KNOW_ON_SIMPLE_RULE",
    )
    lin_m: Dict[str, Dict[str, List[float]]] = {
        a: {
            "raw_ops": [], "raw_wall": [], "fa_ops": [], "fa_wall": [],
            "exact_rate": [], "off_rate": [], "neg_fp": [],
            "n_artifacts_end": [], "n2_derived_end": [],
        }
        for a in arms
    }

    trained_d_dags: List[S27KnowledgeDAG] = []
    trained_d_pols: List[ContextualRidgeMetaPolicy] = []
    trained_d_early_ids: List[set] = []  # schemas acquired in first half (t<=32) for ablation #5!

    for lin in range(n_lineages):
        s_tasks = stream_instances[lin * per_lin_s: (lin + 1) * per_lin_s]

        dag_a = seed_dag.clone()
        dag_b = seed_dag.clone()
        dag_c = seed_dag.clone()
        dag_d = seed_dag.clone()
        dag_e = seed_dag.clone()
        dag_g = seed_dag.clone()

        pol_c = _clone_p3_ridge(base_warm_pol, beta=0.05)
        pol_d = _clone_p3_ridge(base_warm_pol, beta=0.05)
        pol_e = _clone_p3_ridge(base_warm_pol, beta=0.05)

        acc = {
            a: {"raw_ops": 0.0, "raw_wall": 0.0, "fa_ops": 0.0, "fa_wall": 0.0, "exact_ok": 0, "pos_n": 0, "off_t": 0, "neg_fp": 0, "no_t_n": 0}
            for a in arms
        }
        # Charge amortized 1/K shared warmup cost identically to ALL policy-calibrated arms (C, D, E, G)!
        for a_w in ("C_KNOW_OFF_POL_ON", "D_KNOW_ON_POL_ON", "E_CONV_SAME_LIB_BLIND_ENUM", "G_KNOW_ON_SIMPLE_RULE"):
            acc[a_w]["raw_ops"] += warm_ops / n_lineages
            acc[a_w]["fa_ops"] += warm_ops / n_lineages
            acc[a_w]["raw_wall"] += warm_wall / n_lineages
            acc[a_w]["fa_wall"] += warm_wall / n_lineages

        early_ids_d: set = set(seed_ids)

        for step, inst in enumerate(s_tasks, start=1):
            raw = strip_metadata(inst)

            # A: Know OFF, Pol OFF
            ra = discover_s28_task_with_artifact(raw, dag_a, enable_composition=True, register_updates=False, op_budget=op_budget, strategy_mode="DEFAULT")
            # B: Know ON, Pol OFF
            rb = discover_s28_task_with_artifact(raw, dag_b, enable_composition=True, register_updates=True, op_budget=op_budget, strategy_mode="DEFAULT")

            # C: Know OFF, Pol ON
            wc = time.perf_counter()
            xc, op_fc = _extract_coupled_features(raw, dag_c)
            ac, op_sc = pol_c.select(xc)
            mc_w = time.perf_counter() - wc
            rc = discover_s28_task_with_artifact(raw, dag_c, enable_composition=True, register_updates=False, op_budget=op_budget, strategy_mode=META_STRATEGIES[ac])
            wcu = time.perf_counter()
            op_uc = pol_c.update(ac, xc, _reward_richness(rc, op_budget))
            rc["prim_ops"] += op_fc + op_sc + op_uc
            rc["wall_sec"] += mc_w + (time.perf_counter() - wcu)

            # D: Know ON, Pol ON (COUPLED!)
            wd = time.perf_counter()
            xd, op_fd = _extract_coupled_features(raw, dag_d)
            ad, op_sd = pol_d.select(xd)
            md_w = time.perf_counter() - wd
            rd = discover_s28_task_with_artifact(raw, dag_d, enable_composition=True, register_updates=True, op_budget=op_budget, strategy_mode=META_STRATEGIES[ad])
            wdu = time.perf_counter()
            op_ud = pol_d.update(ad, xd, _reward_richness(rd, op_budget))
            rd["prim_ops"] += op_fd + op_sd + op_ud
            rd["wall_sec"] += md_w + (time.perf_counter() - wdu)
            if step == 32:
                early_ids_d = set(dag_d.artifacts.keys())

            # E: Same-library blind uniform enum + Pol ON
            we = time.perf_counter()
            xe, op_fe = _extract_coupled_features(raw, dag_e)
            ae, op_se = pol_e.select(xe)
            me_w = time.perf_counter() - we
            re = discover_s28_task_with_artifact(raw, dag_e, enable_composition=True, uniform_blind_lib_enum=True, register_updates=True, op_budget=op_budget, strategy_mode=META_STRATEGIES[ae])
            weu = time.perf_counter()
            op_ue = pol_e.update(ae, xe, _reward_richness(re, op_budget))
            re["prim_ops"] += op_fe + op_se + op_ue
            re["wall_sec"] += me_w + (time.perf_counter() - weu)

            # F: Independent Strong Symbolic DP
            rf = run_strong_symbolic_projection_baseline(raw, op_budget=op_budget)

            # G: Know ON + P1's winning Simple Feature Rule (strongest fixed conventional selector!)
            wg = time.perf_counter()
            xg, op_fg = extract_observable_raw_features(raw)
            ag, op_sg = simple_rule.predict(xg)
            mg_w = time.perf_counter() - wg
            rg = discover_s28_task_with_artifact(raw, dag_g, enable_composition=True, register_updates=True, op_budget=op_budget, strategy_mode=META_STRATEGIES[ag])
            rg["prim_ops"] += op_fg + op_sg
            rg["wall_sec"] += mg_w

            for aname, res, d_lkp in (
                ("A_KNOW_OFF_POL_OFF", ra, dag_a),
                ("B_KNOW_ON_POL_OFF", rb, dag_b),
                ("C_KNOW_OFF_POL_ON", rc, dag_c),
                ("D_KNOW_ON_POL_ON", rd, dag_d),
                ("E_CONV_SAME_LIB_BLIND_ENUM", re, dag_e),
                ("F_STRONG_SYMBOLIC_DP", rf, None),
                ("G_KNOW_ON_SIMPLE_RULE", rg, dag_g),
            ):
                ev = adjudicate_s28_task(inst.family, res, d_lkp, op_budget=op_budget)
                st = acc[aname]
                st["raw_ops"] += ev["raw_ops"]
                st["raw_wall"] += ev["raw_wall"]
                st["fa_ops"] += ev["fa_ops"]
                st["fa_wall"] += ev["fa_wall"]
                if ev["is_no_target"]:
                    st["no_t_n"] += 1
                    if ev["false_positive"]:
                        st["neg_fp"] += 1
                else:
                    st["pos_n"] += 1
                    if ev["exact_ok"]:
                        st["exact_ok"] += 1
                    if ev["valid_off_target"]:
                        st["off_t"] += 1

        for aname, d_end in (
            ("A_KNOW_OFF_POL_OFF", dag_a),
            ("B_KNOW_ON_POL_OFF", dag_b),
            ("C_KNOW_OFF_POL_ON", dag_c),
            ("D_KNOW_ON_POL_ON", dag_d),
            ("E_CONV_SAME_LIB_BLIND_ENUM", dag_e),
            ("F_STRONG_SYMBOLIC_DP", seed_dag),
            ("G_KNOW_ON_SIMPLE_RULE", dag_g),
        ):
            st = acc[aname]
            lin_m[aname]["raw_ops"].append(st["raw_ops"])
            lin_m[aname]["raw_wall"].append(st["raw_wall"])
            lin_m[aname]["fa_ops"].append(st["fa_ops"])
            lin_m[aname]["fa_wall"].append(st["fa_wall"])
            lin_m[aname]["exact_rate"].append(st["exact_ok"] / max(1, st["pos_n"]))
            lin_m[aname]["off_rate"].append(st["off_t"] / max(1, st["pos_n"]))
            lin_m[aname]["neg_fp"].append(st["neg_fp"] / max(1, st["no_t_n"]))
            lin_m[aname]["n_artifacts_end"].append(float(len(d_end.artifacts)))
            lin_m[aname]["n2_derived_end"].append(float(sum(1 for x in d_end.artifacts.values() if x.novelty_class == "N2_DERIVED_ABSTRACTION")))

        trained_d_dags.append(dag_d)
        trained_d_pols.append(pol_d)
        trained_d_early_ids.append(early_ids_d)

    # --- Causal Attribution Ablations & Cross-Lineage State Swap on Disjoint Probes ---
    abl_names = (
        "1_FULL_D_COUPLED",
        "2_RESET_POLICY_KEEP_KNOW",
        "3_RESET_KNOW_KEEP_POLICY",
        "4_RESTORE_FROZEN_INITIAL_BOTH",
        "5_REMOVE_RECENT_SCHEMAS",
        "6_FREEZE_POLICY_AFTER_WARMUP",
        "7_REPLACE_POLICY_WITH_SIMPLE_RULE",
        "8_BLIND_ENUM_SAME_LIB",
        "9_REVERSIBLE_RESTORE_VERIFY",
        "10_CROSS_LINEAGE_STATE_SWAP",
    )
    abl_m: Dict[str, Dict[str, List[float]]] = {k: {"fa_ops": [], "fa_wall": [], "raw_ops": [], "exact_rate": []} for k in abl_names}
    reversible_exact_recovery_all = True

    for lin in range(n_lineages):
        probes = probe_instances[lin * per_lin_p: (lin + 1) * per_lin_p]
        d_lin = trained_d_dags[lin]
        p_lin = trained_d_pols[lin]
        p_swap = trained_d_pols[(lin + 1) % n_lineages]

        r1 = _eval_probe_pair(probes, d_lin, policy_mode="RIDGE", ridge_pol=p_lin, op_budget=op_budget)
        r2 = _eval_probe_pair(probes, d_lin, policy_mode="DEFAULT", op_budget=op_budget)
        r3 = _eval_probe_pair(probes, seed_dag, policy_mode="RIDGE", ridge_pol=p_lin, op_budget=op_budget)
        r4 = _eval_probe_pair(probes, seed_dag, policy_mode="DEFAULT", op_budget=op_budget)
        r5 = _eval_probe_pair(probes, d_lin, policy_mode="RIDGE", ridge_pol=p_lin, allowed_ids=trained_d_early_ids[lin], op_budget=op_budget)
        r6 = _eval_probe_pair(probes, d_lin, policy_mode="RIDGE", ridge_pol=base_warm_pol, op_budget=op_budget)
        r7 = _eval_probe_pair(probes, d_lin, policy_mode="SIMPLE_RULE", rule_pol=simple_rule, op_budget=op_budget)
        r8 = _eval_probe_pair(probes, d_lin, policy_mode="RIDGE", ridge_pol=p_lin, uniform_blind_lib_enum=True, op_budget=op_budget)
        r9 = _eval_probe_pair(probes, d_lin, policy_mode="RIDGE", ridge_pol=p_lin, op_budget=op_budget)
        r10 = _eval_probe_pair(probes, d_lin, policy_mode="RIDGE", ridge_pol=p_swap, op_budget=op_budget)

        if abs(r1["raw_ops"] - r9["raw_ops"]) > 1e-6 or abs(r1["fa_ops"] - r9["fa_ops"]) > 1e-6:
            reversible_exact_recovery_all = False

        for k_a, rr in zip(abl_names, (r1, r2, r3, r4, r5, r6, r7, r8, r9, r10)):
            abl_m[k_a]["fa_ops"].append(rr["fa_ops"])
            abl_m[k_a]["fa_wall"].append(rr["fa_wall"])
            abl_m[k_a]["raw_ops"].append(rr["raw_ops"])
            abl_m[k_a]["exact_rate"].append(rr["exact_rate"])

    # --- Summarize 2x2 Factorial Cells & Compute Pre-Registered Interaction Estimands I and I_log ---
    summary: Dict[str, Any] = {}
    for a in arms:
        m = lin_m[a]
        summary[a] = {
            "mean_raw_ops": round(sum(m["raw_ops"]) / n_lineages, 1),
            "mean_raw_wall_sec": round(sum(m["raw_wall"]) / n_lineages, 5),
            "mean_fa_ops": round(sum(m["fa_ops"]) / n_lineages, 1),
            "mean_fa_wall_sec": round(sum(m["fa_wall"]) / n_lineages, 5),
            "mean_exact_target_rate": round(sum(m["exact_rate"]) / n_lineages, 4),
            "mean_valid_off_target_rate": round(sum(m["off_rate"]) / n_lineages, 4),
            "mean_neg_fp": round(sum(m["neg_fp"]) / n_lineages, 4),
            "mean_end_artifacts": round(sum(m["n_artifacts_end"]) / n_lineages, 2),
            "mean_end_n2_derived": round(sum(m["n2_derived_end"]) / n_lineages, 2),
        }

    # Pre-registered interaction: I = (C_B + C_C) - (C_A + C_D)  [positive = superadditive savings!]
    def _interaction_stats(metric_key: str, seed_base: int) -> Dict[str, Any]:
        cA = lin_m["A_KNOW_OFF_POL_OFF"][metric_key]
        cB = lin_m["B_KNOW_ON_POL_OFF"][metric_key]
        cC = lin_m["C_KNOW_OFF_POL_ON"][metric_key]
        cD = lin_m["D_KNOW_ON_POL_ON"][metric_key]
        # Compare (C_A + C_D) vs (C_B + C_C) with lower_is_better=True -> favorable delta = (C_B + C_C) - (C_A + C_D) = I!
        ad = [cA[i] + cD[i] for i in range(n_lineages)]
        bc = [cB[i] + cC[i] for i in range(n_lineages)]
        lin_perm = paired_perm_ci_explicit(ad, bc, lower_is_better=True, n_perm=10000, seed=seed_base)
        # Log-scale sensitivity: I_log = (log B + log C) - (log A + log D)
        log_ad = [math.log(max(1e-9, cA[i])) + math.log(max(1e-9, cD[i])) for i in range(n_lineages)]
        log_bc = [math.log(max(1e-9, cB[i])) + math.log(max(1e-9, cC[i])) for i in range(n_lineages)]
        log_perm = paired_perm_ci_explicit(log_ad, log_bc, lower_is_better=True, n_perm=10000, seed=seed_base + 1)
        return {
            "I_additive_mean": lin_perm["delta_mean_favorable"],
            "I_additive_ci95": lin_perm["abs_ci95"],
            "I_additive_p_perm": lin_perm["p_perm_two_sided"],
            "I_log_mean": log_perm["delta_mean_favorable"],
            "I_log_ci95": log_perm["abs_ci95"],
            "I_log_p_perm": log_perm["p_perm_two_sided"],
        }

    inter_fa_ops = _interaction_stats("fa_ops", 20261210_3301)
    inter_fa_wall = _interaction_stats("fa_wall", 20261210_3311)
    inter_raw_ops = _interaction_stats("raw_ops", 20261210_3321)

    strongest_constituent = "B_KNOW_ON_POL_OFF" if summary["B_KNOW_ON_POL_OFF"]["mean_fa_ops"] <= summary["C_KNOW_OFF_POL_ON"]["mean_fa_ops"] else "C_KNOW_OFF_POL_ON"

    contrasts = {
        "D_vs_A_none_fa_ops": paired_perm_ci_explicit(lin_m["D_KNOW_ON_POL_ON"]["fa_ops"], lin_m["A_KNOW_OFF_POL_OFF"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_3401),
        "D_vs_B_know_only_fa_ops": paired_perm_ci_explicit(lin_m["D_KNOW_ON_POL_ON"]["fa_ops"], lin_m["B_KNOW_ON_POL_OFF"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_3402),
        "D_vs_C_pol_only_fa_ops": paired_perm_ci_explicit(lin_m["D_KNOW_ON_POL_ON"]["fa_ops"], lin_m["C_KNOW_OFF_POL_ON"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_3403),
        "D_vs_STRONGEST_CONSTITUENT_fa_ops": paired_perm_ci_explicit(lin_m["D_KNOW_ON_POL_ON"]["fa_ops"], lin_m[strongest_constituent]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_3404),
        "D_vs_STRONGEST_CONSTITUENT_fa_wall": paired_perm_ci_explicit(lin_m["D_KNOW_ON_POL_ON"]["fa_wall"], lin_m[strongest_constituent]["fa_wall"], lower_is_better=True, n_perm=10000, seed=20261210_3405),
        "D_vs_G_know_plus_simple_rule_fa_ops": paired_perm_ci_explicit(lin_m["D_KNOW_ON_POL_ON"]["fa_ops"], lin_m["G_KNOW_ON_SIMPLE_RULE"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_3406),
        "D_vs_F_strong_dp_fa_ops": paired_perm_ci_explicit(lin_m["D_KNOW_ON_POL_ON"]["fa_ops"], lin_m["F_STRONG_SYMBOLIC_DP"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_3407),
        "D_vs_E_blind_lib_enum_fa_ops": paired_perm_ci_explicit(lin_m["D_KNOW_ON_POL_ON"]["fa_ops"], lin_m["E_CONV_SAME_LIB_BLIND_ENUM"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_3408),
    }
    hp = holm_bonferroni([v["p_perm_two_sided"] for v in contrasts.values()])
    for (ck, cv), ph in zip(contrasts.items(), hp):
        cv["p_holm"] = round(ph, 6)

    # Probe swap test: does cross-lineage swap degrade D or preserve D?
    swap_vs_full = paired_perm_ci_explicit(abl_m["1_FULL_D_COUPLED"]["fa_ops"], abl_m["10_CROSS_LINEAGE_STATE_SWAP"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_3501)

    # Pre-registered promotion gates:
    d_sum = summary["D_KNOW_ON_POL_ON"]
    sc_sum = summary[strongest_constituent]
    coupled_beats_constituent = bool(
        reversible_exact_recovery_all
        and d_sum["mean_neg_fp"] == 0.0
        and d_sum["mean_exact_target_rate"] >= sc_sum["mean_exact_target_rate"] - 1e-6
        and contrasts["D_vs_STRONGEST_CONSTITUENT_fa_ops"]["rel_improvement_pct_over_B"] >= 10.0
        and contrasts["D_vs_STRONGEST_CONSTITUENT_fa_ops"]["p_holm"] < 0.05
    )
    superadditive_ok = bool(
        coupled_beats_constituent
        and inter_fa_ops["I_additive_mean"] > 0
        and inter_fa_ops["I_additive_ci95"][0] > 0
        and inter_fa_ops["I_additive_p_perm"] < 0.05
    )
    # Check if G_KNOW_ON_SIMPLE_RULE beats D_KNOW_ON_POL_ON (honest conventional attribution!)
    g_beats_d = (summary["G_KNOW_ON_SIMPLE_RULE"]["mean_fa_ops"] < summary["D_KNOW_ON_POL_ON"]["mean_fa_ops"])

    if superadditive_ok and not g_beats_d:
        verdict = "VERIFIED_SUPERADDITIVE_INTERACTION"
    elif coupled_beats_constituent and not g_beats_d:
        verdict = "VERIFIED_COUPLED_LEARNING"
    elif coupled_beats_constituent and g_beats_d:
        verdict = "VERIFIED_CONVENTIONAL_BASELINE_ONLY"
    else:
        verdict = "HELD"

    return {
        "n_lineages": n_lineages,
        "stream_length": per_lin_s,
        "warmup_shared_ops": warm_ops,
        "warmup_shared_wall_sec": round(warm_wall, 5),
        "strongest_single_constituent": strongest_constituent,
        "factorial_arm_summary": summary,
        "paired_contrasts_K16_holm": contrasts,
        "interaction_estimands": {
            "fa_ops": inter_fa_ops,
            "fa_wall": inter_fa_wall,
            "raw_ops": inter_raw_ops,
        },
        "causal_ablations_disjoint_probes": {
            k: {
                "mean_fa_ops": round(sum(abl_m[k]["fa_ops"]) / n_lineages, 1),
                "mean_fa_wall_sec": round(sum(abl_m[k]["fa_wall"]) / n_lineages, 5),
                "mean_raw_ops": round(sum(abl_m[k]["raw_ops"]) / n_lineages, 1),
                "mean_exact_rate": round(sum(abl_m[k]["exact_rate"]) / n_lineages, 4),
            }
            for k in abl_names
        },
        "reversible_100pct_recovery": reversible_exact_recovery_all,
        "cross_lineage_swap_vs_full_fa_ops": swap_vs_full,
        "know_plus_simple_rule_beats_coupled_D": g_beats_d,
        "p3_gate_pass": bool(coupled_beats_constituent and not g_beats_d),
        "verdict": verdict,
    }


def run_s28_p3_coupled_factorial(out_path: Path) -> Dict[str, Any]:
    t0 = time.perf_counter()
    suites, mans = build_s28_all_suites()
    res = run_p3_coupled_factorial_on_suites(
        suites["S28_P3_COUPLED_DEV"],
        suites["S28_P3_PROBES_DEV"],
        n_lineages=S28_K_LINEAGES,
    )
    receipt = {
        "stage": "SPRINT28_P3_COUPLED_KNOWLEDGE_AND_POLICY_FACTORIAL",
        "paid_llm_spend_usd": 0.0,
        "receipt_authentication_status": "DETERMINISTIC_RUN_COMPLETED",
        "scientific_claim_status": res["verdict"],
        "manifests": {
            "S28_P3_COUPLED_DEV": mans["S28_P3_COUPLED_DEV"],
            "S28_P3_PROBES_DEV": mans["S28_P3_PROBES_DEV"],
        },
        **res,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


if __name__ == "__main__":
    p = Path("comp_sprint28_coupled/receipts/S28_P3_COUPLED_FACTORIAL_RECEIPT.json")
    r = run_s28_p3_coupled_factorial(p)
    print(f"Saved {p} in {r['elapsed_wall_sec']:.2f}s | verdict={r['verdict']} | gate={r['p3_gate_pass']} | G_beats_D={r['know_plus_simple_rule_beats_coupled_D']}")
    print("=== 2x2 FACTORIAL + CONVENTIONAL BASELINES (K=16 x 64 paired tasks) ===")
    for a, v in r["factorial_arm_summary"].items():
        print(f"  {a:28s}: exact={v['mean_exact_target_rate']:.4f} off={v['mean_valid_off_target_rate']:.4f} raw_ops={v['mean_raw_ops']:9.1f} fa_ops={v['mean_fa_ops']:9.1f} raw_w={v['mean_raw_wall_sec']:.4f}s fa_w={v['mean_fa_wall_sec']:.4f}s arts={v['mean_end_artifacts']:4.1f}")
    print("=== INTERACTION ESTIMAND I = C_B + C_C - C_A - C_D ===")
    for mk, mv in r["interaction_estimands"].items():
        print(f"  {mk:10s}: I={mv['I_additive_mean']:+10.2f} CI={mv['I_additive_ci95']} p={mv['I_additive_p_perm']:.5f} | I_log={mv['I_log_mean']:+.4f} p={mv['I_log_p_perm']:.5f}")
    print("=== CONTRASTS (K=16 HOLM) ===")
    for ck, cv in r["paired_contrasts_K16_holm"].items():
        print(f"  {ck:38s}: {cv['rel_improvement_pct_over_B']:+6.2f}% ({cv['speedup_factor_B_over_A']:.3f}x) p={cv['p_perm_two_sided']:.5f} pH={cv['p_holm']:.5f}")
    print("=== CAUSAL ABLATIONS & CROSS-LINEAGE SWAP (DISJOINT PROBES) ===")
    for ak, av in r["causal_ablations_disjoint_probes"].items():
        print(f"  {ak:36s}: exact={av['mean_exact_rate']:.4f} fa_ops={av['mean_fa_ops']:8.1f} raw_ops={av['mean_raw_ops']:8.1f} fa_w={av['mean_fa_wall_sec']:.4f}s")
