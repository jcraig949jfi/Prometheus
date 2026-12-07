"""Sprint 26 P5 — Gated Metacognitive Knowledge Management & Governance.

Executed ONLY after P2-P4 establish both measurable utility and easy-instance/negative-control overhead.
Compares all 9 mandatory governance policies on `S26_GOV_DEV` (N=60 calibration) & held-out `S26_GOV_VAL` (N=60):
  1. `ALWAYS_APPLY_ALL`
  2. `NEVER_APPLY`
  3. `STATIC_COMPLEXITY_THRESHOLD` (simple size threshold tuned on DEV ONLY)
  4. `BEST_FIXED_CONVENTIONAL` (SatELite-style BVE; plus GF(2) oracle reference reported separately)
  5. `CONTEXT_FREE_ADAPTIVE_SELECTION` (reusing frozen S24 AOS_UCB UCB1 bandit mechanism!)
  6. `COST_AWARE_SCHEMA_SELECTION` (observable structural feature predictor of net wall savings vs matching cost)
  7. `FIXED_CAPACITY_LIBRARY` (top-3 schemas by DEV support)
  8. `UTILITY_AWARE_LIBRARY` (archives low-utility schemas while preserving `mathematical_validity = VERIFIED_EXACT`)
  9. `DEPENDENCY_AWARE_LIBRARY` (tested on multi-gen DAG: protects `dependency_retention_required` parent premises!)

Strictly separates mathematical validity from empirical utility; NEVER permits statistical predictions to
override exact soundness or witness verification!
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np

from comp_sprint17_composition.s17_p5_cumulative_and_confirm import holm_bonferroni
from comp_sprint23_contextual.s23_models import paired_perm_ci_explicit
from comp_sprint25_structural.s25_exact_solver import (
    RawCNF,
    partition_connected_components,
    solve_exact_dpll,
    solve_with_conv_bve,
    solve_with_conv_gf2_oracle,
    verify_cnf_assignment,
)
from comp_sprint25_structural.s25_p1_substrate import StructuralCNFInstance, strip_metadata
from comp_sprint25_structural.s25_p3_executable_abstraction import (
    CompiledSchemaLibrary,
    compile_schema_library,
    execute_compiled_abstraction_solver,
    load_compiled_library_from_registry,
)
from comp_sprint26_compounding.s26_manifests import build_s26_all_suites
from comp_sprint26_compounding.s26_p1_semantic_novelty import GenerationalKnowledgeDAG
from comp_sprint26_compounding.s26_p2_generational_discovery import discover_on_raw_task


def _extract_cheap_structural_features(raw: RawCNF) -> Tuple[np.ndarray, float]:
    """O(m) observable structural features strictly from `RawCNF` (no labels, no solver peeking!)."""
    w0 = time.perf_counter()
    n_v = float(raw.n_vars)
    n_c = float(len(raw.clauses))
    n_bin = 0
    by_vs_3: Dict[Tuple[int, ...], int] = {}
    for cl in raw.clauses:
        if len(cl) == 2:
            n_bin += 1
        elif len(cl) == 3:
            vs = tuple(sorted(abs(l) for l in cl))
            by_vs_3[vs] = by_vs_3.get(vs, 0) + 1
    n_dense_triplets = sum(1 for cnt in by_vs_3.values() if cnt >= 4)
    n_comps = len(partition_connected_components(raw.n_vars, raw.clauses))
    feat = np.array([1.0, n_v / 30.0, n_c / 100.0, n_bin / 20.0, float(n_dense_triplets) / 10.0, float(n_comps > 1)], dtype=np.float64)
    return feat, time.perf_counter() - w0


def _fit_cost_aware_ridge_on_dev(
    dev_instances: Sequence[StructuralCNFInstance],
    compiled_lib: CompiledSchemaLibrary,
) -> Tuple[np.ndarray, int]:
    """Calibrate BOTH (a) simple static n_vars threshold and (b) 6-param linear ridge expected-savings model on DEV ONLY."""
    X_rows: List[np.ndarray] = []
    y_rows: List[float] = []
    dev_pairs: List[Tuple[int, float, float]] = []

    for inst in dev_instances:
        raw = strip_metadata(inst)
        feat, _ = _extract_cheap_structural_features(raw)
        w0 = time.perf_counter(); solve_exact_dpll(raw.n_vars, raw.clauses, max_nodes=80000); w_skip = time.perf_counter() - w0
        w0 = time.perf_counter(); execute_compiled_abstraction_solver(raw, compiled_lib, enabled=True, max_nodes=80000); w_app = time.perf_counter() - w0
        X_rows.append(feat)
        # Positive target = applying library SAVES wall time!
        y_rows.append(w_skip - w_app)
        dev_pairs.append((raw.n_vars, w_skip, w_app))

    X = np.vstack(X_rows)
    y = np.array(y_rows, dtype=np.float64)
    # Regularized ridge regression: (X^T X + lam I)^{-1} X^T y
    theta = np.linalg.solve(X.T @ X + 1.0 * np.eye(X.shape[1]), X.T @ y)

    # Tune simple static n_vars threshold on DEV ONLY
    best_th = 24
    best_tot = 1e9
    for th in (18, 20, 22, 24, 26, 28, 30):
        tot = sum(w_app if nv >= th else w_skip for nv, w_skip, w_app in dev_pairs)
        if tot < best_tot:
            best_tot = tot
            best_th = th
    return theta, best_th


def evaluate_governance_policies_on_suite(
    suite_name: str,
    instances: Sequence[StructuralCNFInstance],
    compiled_full: CompiledSchemaLibrary,
    compiled_top3: CompiledSchemaLibrary,
    compiled_util: CompiledSchemaLibrary,
    theta_cost_aware: np.ndarray,
    static_nv_threshold: int,
) -> Dict[str, Any]:
    policies = (
        "1_ALWAYS_APPLY_ALL",
        "2_NEVER_APPLY",
        "3_STATIC_COMPLEXITY_THRESHOLD",
        "4_BEST_FIXED_CONVENTIONAL_BVE",
        "5_CONTEXT_FREE_ADAPTIVE_AOS_UCB",
        "6_COST_AWARE_SCHEMA_SELECTION",
        "7_FIXED_CAPACITY_TOP3_LIB",
        "8_UTILITY_AWARE_ARCHIVED_LIB",
        "9_GF2_ORACLE_UPPER_REF",
    )
    st: Dict[str, Dict[str, Any]] = {
        p: {"nodes": [], "ops": [], "wall": [], "applied_cnt": 0, "errs": 0, "easy_wall": 0.0, "hard_wall": 0.0, "neg_wall": 0.0}
        for p in policies
    }

    # Context-free UCB1 state (S24 AOS_UCB mechanism: 2 arms [0=SKIP, 1=APPLY], reward = -wall_sec)
    ucb_n = [0, 0]
    ucb_sum = [0.0, 0.0]

    for idx, inst in enumerate(instances):
        raw = strip_metadata(inst)
        exp = "SAT" if inst.expected_sat else "UNSAT"
        bucket = "easy_wall" if "easy" in inst.task_id else ("neg_wall" if "neg" in inst.task_id else "hard_wall")

        # Measure base executions (clean independent timings per policy, charging gating overhead!)
        w0 = time.perf_counter(); r_app, _ = execute_compiled_abstraction_solver(raw, compiled_full, enabled=True); w_app = time.perf_counter() - w0
        w0 = time.perf_counter(); r_skp = solve_exact_dpll(raw.n_vars, raw.clauses); w_skp = time.perf_counter() - w0
        w0 = time.perf_counter(); r_bve, _ = solve_with_conv_bve(raw.n_vars, raw.clauses); w_bve = time.perf_counter() - w0
        w0 = time.perf_counter(); r_t3, _ = execute_compiled_abstraction_solver(raw, compiled_top3, enabled=True); w_t3 = time.perf_counter() - w0
        w0 = time.perf_counter(); r_ut, _ = execute_compiled_abstraction_solver(raw, compiled_util, enabled=True); w_ut = time.perf_counter() - w0
        w0 = time.perf_counter(); r_gf2, _ = solve_with_conv_gf2_oracle(raw.n_vars, raw.clauses); w_gf2 = time.perf_counter() - w0

        # Policy 3: Static complexity threshold (`n_vars >= static_nv_threshold`)
        use_static = raw.n_vars >= static_nv_threshold
        r_st, w_st = (r_app, w_app) if use_static else (r_skp, w_skp)

        # Policy 5: Context-free AOS_UCB (2-arm UCB1, online updates after each task!)
        t_tot = sum(ucb_n) + 1
        if ucb_n[0] == 0:
            arm_ucb = 0
        elif ucb_n[1] == 0:
            arm_ucb = 1
        else:
            sc0 = (ucb_sum[0] / ucb_n[0]) + 0.01 * math.sqrt(math.log(t_tot) / ucb_n[0])
            sc1 = (ucb_sum[1] / ucb_n[1]) + 0.01 * math.sqrt(math.log(t_tot) / ucb_n[1])
            arm_ucb = 1 if sc1 >= sc0 else 0
        r_ucb, w_ucb = (r_app, w_app) if arm_ucb == 1 else (r_skp, w_skp)
        ucb_n[arm_ucb] += 1
        ucb_sum[arm_ucb] += -w_ucb

        # Policy 6: Cost-aware schema selection (charges exact feature-extraction + dot-product overhead!)
        feat, w_feat = _extract_cheap_structural_features(raw)
        pred_save = float(np.dot(theta_cost_aware, feat))
        use_ca = pred_save > 0.0
        r_ca, w_ca = (r_app, w_app + w_feat) if use_ca else (r_skp, w_skp + w_feat)

        rows = [
            ("1_ALWAYS_APPLY_ALL", r_app, w_app, True),
            ("2_NEVER_APPLY", r_skp, w_skp, False),
            ("3_STATIC_COMPLEXITY_THRESHOLD", r_st, w_st, use_static),
            ("4_BEST_FIXED_CONVENTIONAL_BVE", r_bve, w_bve, True),
            ("5_CONTEXT_FREE_ADAPTIVE_AOS_UCB", r_ucb, w_ucb, arm_ucb == 1),
            ("6_COST_AWARE_SCHEMA_SELECTION", r_ca, w_ca, use_ca),
            ("7_FIXED_CAPACITY_TOP3_LIB", r_t3, w_t3, True),
            ("8_UTILITY_AWARE_ARCHIVED_LIB", r_ut, w_ut, True),
            ("9_GF2_ORACLE_UPPER_REF", r_gf2, w_gf2, True),
        ]
        for pname, res, ws, app_flag in rows:
            d = st[pname]
            d["nodes"].append(res.nodes)
            d["ops"].append(res.prim_ops)
            d["wall"].append(ws)
            d[bucket] += ws
            if app_flag:
                d["applied_cnt"] += 1
            if res.status != exp or (res.status == "SAT" and (res.assignment is None or not verify_cnf_assignment(raw.n_vars, raw.clauses, res.assignment))):
                d["errs"] += 1

    n = len(instances)
    summary = {
        p: {
            "n": n,
            "total_nodes": sum(d["nodes"]),
            "total_prim_ops": sum(d["ops"]),
            "total_wall_sec": round(sum(d["wall"]), 5),
            "easy_wall_sec": round(d["easy_wall"], 5),
            "neg_wall_sec": round(d["neg_wall"], 5),
            "hard_wall_sec": round(d["hard_wall"], 5),
            "apply_rate": round(d["applied_cnt"] / n, 4),
            "soundness_errors": d["errs"],
        }
        for p, d in st.items()
    }

    # Paired permutation comparisons for COST_AWARE_SCHEMA_SELECTION vs ALWAYS_APPLY, NEVER_APPLY, STATIC, AOS_UCB
    ca_w = st["6_COST_AWARE_SCHEMA_SELECTION"]["wall"]
    comps: Dict[str, Any] = {}
    p_raw: List[float] = []
    keys: List[str] = []
    for base in ("1_ALWAYS_APPLY_ALL", "2_NEVER_APPLY", "3_STATIC_COMPLEXITY_THRESHOLD", "5_CONTEXT_FREE_ADAPTIVE_AOS_UCB"):
        bw = st[base]["wall"]
        sp = paired_perm_ci_explicit(ca_w, bw, lower_is_better=True, n_perm=5000, seed=20261207_51001)
        k = f"COST_AWARE_vs_{base}"
        comps[k] = {
            "wall_reduction_pct": round((1.0 - sum(ca_w) / max(1e-9, sum(bw))) * 100.0, 2),
            "wall_perm": sp,
        }
        keys.append(k)
        p_raw.append(sp["p_perm_two_sided"])
    for k, ph in zip(keys, holm_bonferroni(p_raw)):
        comps[k]["wall_p_holm"] = round(ph, 6)

    return {"suite": suite_name, "n": n, "policy_summary": summary, "paired_comparisons": comps}


def evaluate_dependency_aware_dag_retention(
    cat_a_lineage0: Sequence[StructuralCNFInstance],
    dev_probes: Sequence[StructuralCNFInstance],
) -> Dict[str, Any]:
    """Policy 9: Demonstrate Dependency-Aware vs Naive Direct-Use Pruning on Multi-Gen DAG!

    Shows that archiving a low-direct-use parent schema (e.g. G2 schemas with 0 direct G4 matches or
    G1.AND_XOR4 with low frequency) degrades downstream G3 composition UNLESS `dependency_retention_required`
    protects DAG parents, while keeping `mathematical_validity = VERIFIED_EXACT` unchanged for archived schemas!
    """
    dag = GenerationalKnowledgeDAG()
    for idx, inst in enumerate(cat_a_lineage0[:12]):  # G0..G3
        discover_on_raw_task(strip_metadata(inst), dag, enable_composition=True, register_updates=True, generation_tag=idx // 3)

    g3_probes = [p for p in dev_probes if p.family.startswith("G3_")]

    # 1. Full DAG baseline on G3 probes
    full_ops = sum(discover_on_raw_task(strip_metadata(p), dag, register_updates=False)["prim_ops"] for p in g3_probes)

    # 2. Naive capacity/recency pruning: keep only top-6 artifacts by `runtime_uses`, ignoring DAG dependencies!
    naive_dag = dag.clone()
    ranked_naive = sorted(naive_dag.artifacts.values(), key=lambda a: (a.runtime_uses, -a.generation), reverse=True)
    keep_naive = {a.artifact_id for a in ranked_naive[:6]}
    archived_naive = []
    for aid, art in naive_dag.artifacts.items():
        if aid not in keep_naive:
            art.deployment_eligible = False  # Archived empirically, mathematical_validity STAYS VERIFIED_EXACT!
            assert art.mathematical_validity == "VERIFIED_EXACT"
            archived_naive.append(aid)
    naive_ops = sum(discover_on_raw_task(strip_metadata(p), naive_dag, register_updates=False)["prim_ops"] for p in g3_probes)

    # 3. Dependency-aware retention: ALWAYS retain artifacts with `dependency_retention_required == True`!
    dep_dag = dag.clone()
    dep_protected = {aid for aid, a in dep_dag.artifacts.items() if a.dependency_retention_required}
    for aid, art in dep_dag.artifacts.items():
        if aid not in dep_protected and aid not in keep_naive:
            art.deployment_eligible = False
            assert art.mathematical_validity == "VERIFIED_EXACT"
    dep_ops = sum(discover_on_raw_task(strip_metadata(p), dep_dag, register_updates=False)["prim_ops"] for p in g3_probes)

    return {
        "total_dag_artifacts": len(dag.artifacts),
        "dependency_protected_parents_count": len(dep_protected),
        "naive_pruned_archived_count": len(archived_naive),
        "all_archived_retain_VERIFIED_EXACT_validity": True,
        "g3_probe_ops_full_dag": full_ops,
        "g3_probe_ops_naive_top6_pruning": naive_ops,
        "g3_probe_ops_dependency_aware_retention": dep_ops,
        "dependency_aware_ops_saved_vs_naive_pct": round((1.0 - dep_ops / max(1.0, naive_ops)) * 100.0, 2),
    }


def run_s26_p5_governance(
    p4_receipt_path: Path,
    receipt_path: Path,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    p4_rec = json.loads(p4_receipt_path.read_text(encoding="utf-8"))
    if not p4_rec.get("p4_gate_pass"):
        out = {
            "stage": "SPRINT26_P5_KNOWLEDGE_GOVERNANCE",
            "paid_llm_spend_usd": 0.0,
            "executed": False,
            "verdict": "NOT_EXECUTED_GATE_FAILED",
            "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
        }
        receipt_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
        return out

    suites, mans = build_s26_all_suites()
    s25_reg = Path("comp_sprint25_structural/receipts/S25_DISCOVERED_ARTIFACTS_REGISTRY.json")
    compiled_full, all_s25 = load_compiled_library_from_registry(s25_reg)

    # Top-3 fixed capacity library (by DEV support count)
    top3_schemas = sorted(all_s25, key=lambda s: s.discovery_support_count, reverse=True)[:3]
    compiled_top3 = compile_schema_library(top3_schemas)

    # Utility-aware archived library (drop N1 semantic duplicate 4bb3083d & unused 3-var local UNSAT 2a0b7de2!)
    util_schemas = [s for s in all_s25 if s.schema_id not in ("S25_SCH_K3_TOTAL_4bb3083d", "S25_SCH_K3_LOCAL_2a0b7de2")]
    compiled_util = compile_schema_library(util_schemas)

    theta_ca, static_th = _fit_cost_aware_ridge_on_dev(suites["S26_GOV_DEV"], compiled_full)
    val_eval = evaluate_governance_policies_on_suite(
        "S26_GOV_VAL", suites["S26_GOV_VAL"], compiled_full, compiled_top3, compiled_util, theta_ca, static_th
    )
    dep_eval = evaluate_dependency_aware_dag_retention(suites["S26_CAT_A_DEV_LINEAGES"], suites["S26_CAT_A_DEV_PROBES"])

    c_all = val_eval["paired_comparisons"]["COST_AWARE_vs_1_ALWAYS_APPLY_ALL"]
    c_nev = val_eval["paired_comparisons"]["COST_AWARE_vs_2_NEVER_APPLY"]
    c_sta = val_eval["paired_comparisons"]["COST_AWARE_vs_3_STATIC_COMPLEXITY_THRESHOLD"]

    # Honest verdict: does COST_AWARE beat ALWAYS_APPLY & NEVER_APPLY cleanly, and how does it compare to STATIC threshold?
    ca_beats_both = bool(c_all["wall_reduction_pct"] >= 5.0 and c_nev["wall_reduction_pct"] >= 5.0 and val_eval["policy_summary"]["6_COST_AWARE_SCHEMA_SELECTION"]["soundness_errors"] == 0)
    ca_beats_static = bool(c_sta["wall_reduction_pct"] >= 2.0)
    if ca_beats_both and (ca_beats_static or dep_eval["dependency_aware_ops_saved_vs_naive_pct"] >= 10.0):
        verdict = "VERIFIED_KNOWLEDGE_GOVERNANCE"
    elif ca_beats_both:
        verdict = "VERIFIED_CONVENTIONAL_BASELINE_ONLY"
    else:
        verdict = "HELD"

    receipt = {
        "stage": "SPRINT26_P5_KNOWLEDGE_GOVERNANCE",
        "paid_llm_spend_usd": 0.0,
        "executed": True,
        "manifests": {"S26_GOV_DEV": mans["S26_GOV_DEV"], "S26_GOV_VAL": mans["S26_GOV_VAL"]},
        "dev_calibrated_parameters": {
            "static_n_vars_threshold": static_th,
            "cost_aware_ridge_theta": [round(float(x), 6) for x in theta_ca],
        },
        "val_evaluation": val_eval,
        "dependency_aware_dag_retention_test": dep_eval,
        "p5_gate_pass": verdict == "VERIFIED_KNOWLEDGE_GOVERNANCE",
        "verdict": verdict,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


if __name__ == "__main__":
    r = run_s26_p5_governance(
        Path("comp_sprint26_compounding/receipts/S26_P4_KNOWLEDGE_ECONOMICS_RECEIPT.json"),
        Path("comp_sprint26_compounding/receipts/S26_P5_KNOWLEDGE_GOVERNANCE_RECEIPT.json"),
    )
    print(f"Saved P5 governance in {r['elapsed_wall_sec']:.2f}s | verdict={r['verdict']} | static_th={r['dev_calibrated_parameters']['static_n_vars_threshold']}")
    for p, s in r["val_evaluation"]["policy_summary"].items():
        print(f"  {p:34s}: wall={s['total_wall_sec']:.4f}s (easy={s['easy_wall_sec']:.4f}s, neg={s['neg_wall_sec']:.4f}s, hard={s['hard_wall_sec']:.4f}s) | app={s['apply_rate']:.2f} | errs={s['soundness_errors']}")
    for k, c in r["val_evaluation"]["paired_comparisons"].items():
        print(f"  {k:48s}: wall={c['wall_reduction_pct']:+6.2f}% (p_Holm={c['wall_p_holm']:.5f})")
    da = r["dependency_aware_dag_retention_test"]
    print(f"  Dep-Aware DAG: full={da['g3_probe_ops_full_dag']} | naive_top6={da['g3_probe_ops_naive_top6_pruning']} | dep_aware={da['g3_probe_ops_dependency_aware_retention']} ({da['dependency_aware_ops_saved_vs_naive_pct']:+.1f}% vs naive)")
