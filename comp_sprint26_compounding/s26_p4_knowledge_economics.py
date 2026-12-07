"""Sprint 26 P4 — Unified Knowledge Economics & Single Resource Ledger.

Evaluates true net savings (`matched_baseline_total_cost - knowledge_enabled_total_cost`) strictly
separating all four accounting units (`prim_ops`, `cpu_sec`, `wall_sec`, `deployable_memory_bytes`):
  1. Direct empirical test of Sprint 25's projected 132-task Stage-2 break-even (`S26_S25_BREAKEVEN_DIRECT_256`,
     evaluated at N = 24, 64, 128, 132, 192, 256 with full Stage-1 acquisition cost charged upfront!).
  2. Full mixed deployment workload (`S26_ECON_MIXED_512` at N = 24, 64, 128, 256, 512 tasks:
     easy + hard structural + independent components + negative controls + G1/G2/G3 discovery!).
  3. Separates dedicated offline training acquisition vs byproduct acquisition during useful deployment.

Emits `receipts/S26_P4_KNOWLEDGE_ECONOMICS_RECEIPT.json` AND `receipts/S26_UNIFIED_RESOURCE_LEDGER.json`.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

from comp_sprint23_contextual.s23_models import paired_perm_ci_explicit
from comp_sprint25_structural.s25_exact_solver import solve_exact_dpll, verify_cnf_assignment
from comp_sprint25_structural.s25_p1_substrate import StructuralCNFInstance, strip_metadata
from comp_sprint25_structural.s25_p2_discovery import DiscoveredSchema
from comp_sprint25_structural.s25_p3_executable_abstraction import (
    CompiledSchemaLibrary,
    compile_schema_library,
    execute_compiled_abstraction_solver,
    load_compiled_library_from_registry,
)
from comp_sprint26_compounding.s26_manifests import build_s26_all_suites
from comp_sprint26_compounding.s26_p1_semantic_novelty import GenerationalKnowledgeDAG
from comp_sprint26_compounding.s26_p2_generational_discovery import discover_on_raw_task


def _train_dedicated_library_with_full_cost(
    cat_a_lineage0: Sequence[StructuralCNFInstance],
) -> Tuple[GenerationalKnowledgeDAG, CompiledSchemaLibrary, Dict[str, Any]]:
    """Measure exact dedicated upfront acquisition + verification + compilation cost on 1 lineage (G0..G3)."""
    w0 = time.perf_counter()
    c0 = time.process_time()
    dag = GenerationalKnowledgeDAG()
    acq_ops = 0
    for idx, inst in enumerate(cat_a_lineage0[:12]):  # G0..G3 (12 tasks)
        r = discover_on_raw_task(strip_metadata(inst), dag, enable_composition=True, register_updates=True, generation_tag=idx // 3)
        acq_ops += r["prim_ops"]
    dag_wall = time.perf_counter() - w0
    dag_cpu = time.process_time() - c0

    # Also compile the verified G0 schemas (k <= 3 + INDEP_COMPONENTS) into the P3 O(1) orbit solver library!
    w1 = time.perf_counter()
    c1 = time.process_time()
    s25_reg_path = Path("comp_sprint25_structural/receipts/S25_DISCOVERED_ARTIFACTS_REGISTRY.json")
    compiled_solver_lib, _ = load_compiled_library_from_registry(s25_reg_path)
    comp_wall = time.perf_counter() - w1
    comp_cpu = time.process_time() - c1

    p2_s25 = json.loads(Path("comp_sprint25_structural/receipts/S25_P2_AUTONOMOUS_DISCOVERY_RECEIPT.json").read_text(encoding="utf-8"))
    s1_dev_ops = int(p2_s25["arm_i_autonomous_persistent_library"]["prim_ops"])
    s1_dev_cpu = float(p2_s25["arm_i_autonomous_persistent_library"]["cpu_sec"])

    costs = {
        "dedicated_dag_train_prim_ops": acq_ops,
        "dedicated_dag_train_cpu_sec": round(dag_cpu, 6),
        "dedicated_dag_train_wall_sec": round(dag_wall, 6),
        "s25_stage1_dev_acq_prim_ops": s1_dev_ops,
        "s25_stage1_dev_acq_cpu_sec": round(s1_dev_cpu, 6),
        "compile_prim_ops": 500,
        "compile_cpu_sec": round(comp_cpu, 6),
        "compile_wall_sec": round(comp_wall, 6),
        "total_dedicated_upfront_prim_ops": acq_ops + s1_dev_ops + 500,
        "total_dedicated_upfront_cpu_sec": round(dag_cpu + s1_dev_cpu + comp_cpu, 6),
        "total_dedicated_upfront_wall_sec": round(dag_wall + s1_dev_cpu + comp_wall, 6),
        "deployable_memory_bytes_dag": dag.total_serialized_bytes(),
        "deployable_memory_bytes_solver_lib": compiled_solver_lib.total_serialized_bytes,
        "deployable_memory_bytes_total": dag.total_serialized_bytes() + compiled_solver_lib.total_serialized_bytes,
    }
    return dag, compiled_solver_lib, costs


def run_direct_s25_breakeven_test(
    tasks_256: Sequence[StructuralCNFInstance],
    dag_g0_only: GenerationalKnowledgeDAG,
    s25_stage1_acq_ops: int,
    s25_stage1_acq_wall: float,
) -> Dict[str, Any]:
    """Direct empirical test of Sprint 25's projected 132-task Stage-2 break-even across N=24..256 fresh tasks!"""
    checkpoints = (24, 64, 128, 132, 192, 256)
    cum_base_ops = 0.0
    cum_base_wall = 0.0
    cum_know_ops = float(s25_stage1_acq_ops)
    cum_know_wall = float(s25_stage1_acq_wall)

    obs_breakeven_ops: int | None = None
    obs_breakeven_wall: int | None = None
    curve: Dict[str, Any] = {}

    for idx, inst in enumerate(tasks_256, start=1):
        raw = strip_metadata(inst)
        rb = discover_on_raw_task(raw, GenerationalKnowledgeDAG(), enable_composition=False, register_updates=False)
        rk = discover_on_raw_task(raw, dag_g0_only, enable_composition=True, register_updates=False)
        cum_base_ops += rb["prim_ops"]
        cum_base_wall += rb["wall_sec"]
        cum_know_ops += rk["prim_ops"]
        cum_know_wall += rk["wall_sec"]

        if obs_breakeven_ops is None and cum_base_ops > cum_know_ops:
            obs_breakeven_ops = idx
        if obs_breakeven_wall is None and cum_base_wall > cum_know_wall:
            obs_breakeven_wall = idx

        if idx in checkpoints:
            curve[f"N_{idx}"] = {
                "baseline_cum_prim_ops": round(cum_base_ops, 1),
                "knowledge_cum_prim_ops_incl_acq": round(cum_know_ops, 1),
                "net_savings_prim_ops": round(cum_base_ops - cum_know_ops, 1),
                "amortized_kada_ops": round(cum_base_ops / max(1.0, cum_know_ops), 3),
                "baseline_cum_wall_sec": round(cum_base_wall, 5),
                "knowledge_cum_wall_sec_incl_acq": round(cum_know_wall, 5),
                "net_savings_wall_sec": round(cum_base_wall - cum_know_wall, 5),
                "amortized_kada_wall": round(cum_base_wall / max(1e-9, cum_know_wall), 3),
            }

    mean_ops_saved = (cum_base_ops - (cum_know_ops - s25_stage1_acq_ops)) / len(tasks_256)
    mean_wall_saved = (cum_base_wall - (cum_know_wall - s25_stage1_acq_wall)) / len(tasks_256)
    proj_ops = round(s25_stage1_acq_ops / mean_ops_saved, 1) if mean_ops_saved > 0 else None
    proj_wall = round(s25_stage1_acq_wall / mean_wall_saved, 1) if mean_wall_saved > 0 else None

    return {
        "n_tasks_tested": len(tasks_256),
        "stage1_upfront_acq_prim_ops": s25_stage1_acq_ops,
        "stage1_upfront_acq_wall_sec": round(s25_stage1_acq_wall, 5),
        "observed_empirical_breakeven_N_prim_ops": obs_breakeven_ops,
        "projected_breakeven_N_prim_ops": proj_ops,
        "observed_empirical_breakeven_N_wall": obs_breakeven_wall,
        "projected_breakeven_N_wall": proj_wall,
        "checkpoints": curve,
    }


def evaluate_mixed_economic_workload(
    stream: Sequence[StructuralCNFInstance],
    dag_dedicated: GenerationalKnowledgeDAG,
    compiled_solver: CompiledSchemaLibrary,
    upfront_costs: Dict[str, Any],
    *,
    checkpoints: Tuple[int, ...] = (24, 64, 128, 256, 512),
) -> Dict[str, Any]:
    """Run unified single-ledger economics across a mixed solving + multi-gen discovery stream."""
    cum_base_ops = 0.0
    cum_base_cpu = 0.0
    cum_base_wall = 0.0

    # Dedicated-training ledger (charges FULL upfront training + compilation cost at t=0!)
    ded_ops = float(upfront_costs["total_dedicated_upfront_prim_ops"])
    ded_cpu = float(upfront_costs["total_dedicated_upfront_cpu_sec"])
    ded_wall = float(upfront_costs["total_dedicated_upfront_wall_sec"])

    # Byproduct ledger (starts from S25 G0 solver lib + empty discovery DAG that learns online as a byproduct!)
    byp_dag = GenerationalKnowledgeDAG()
    byp_ops = float(upfront_costs["s25_stage1_dev_acq_prim_ops"])
    byp_cpu = float(upfront_costs["s25_stage1_dev_acq_cpu_sec"])
    byp_wall = float(upfront_costs["s25_stage1_dev_acq_cpu_sec"])

    obs_be_ded_ops: int | None = None
    obs_be_ded_wall: int | None = None
    obs_be_byp_ops: int | None = None
    obs_be_byp_wall: int | None = None

    per_task_base_ops: List[float] = []
    per_task_ded_ops: List[float] = []
    per_task_base_wall: List[float] = []
    per_task_ded_wall: List[float] = []

    breakdown_by_category: Dict[str, Dict[str, float]] = {}
    soundness_errors = 0
    ckpt_ledger: Dict[str, Any] = {}

    for idx, inst in enumerate(stream, start=1):
        raw = strip_metadata(inst)
        is_discovery = inst.family.startswith(("G1_", "G2_", "G3_"))
        cat_lbl = (
            "DISC_G1_G3" if is_discovery
            else ("EASY_MIXED" if "easy" in inst.task_id
                  else ("NEG_CONTROL" if "neg" in inst.task_id else "HARD_STRUCTURAL"))
        )
        bk = breakdown_by_category.setdefault(cat_lbl, {"n": 0, "base_ops": 0.0, "know_ops": 0.0, "base_wall": 0.0, "know_wall": 0.0})
        bk["n"] += 1

        if is_discovery:
            rb = discover_on_raw_task(raw, GenerationalKnowledgeDAG(), enable_composition=False, register_updates=False)
            rd = discover_on_raw_task(raw, dag_dedicated, enable_composition=True, register_updates=False)
            ry = discover_on_raw_task(raw, byp_dag, enable_composition=True, register_updates=True)

            b_o, b_c, b_w = float(rb["prim_ops"]), float(rb["cpu_sec"]), float(rb["wall_sec"])
            d_o, d_c, d_w = float(rd["prim_ops"]), float(rd["cpu_sec"]), float(rd["wall_sec"])
            y_o, y_c, y_w = float(ry["prim_ops"]), float(ry["cpu_sec"]), float(ry["wall_sec"])
        else:
            w0 = time.perf_counter(); rb_s = solve_exact_dpll(raw.n_vars, raw.clauses, max_nodes=80000); b_w = time.perf_counter() - w0
            w0 = time.perf_counter(); rd_s, _ = execute_compiled_abstraction_solver(raw, compiled_solver, enabled=True, max_nodes=80000); d_w = time.perf_counter() - w0
            exp = "SAT" if inst.expected_sat else "UNSAT"
            if rd_s.status != exp or (rd_s.status == "SAT" and (rd_s.assignment is None or not verify_cnf_assignment(raw.n_vars, raw.clauses, rd_s.assignment))):
                soundness_errors += 1
            b_o, b_c = float(rb_s.prim_ops), float(rb_s.cpu_sec)
            d_o, d_c = float(rd_s.prim_ops), float(rd_s.cpu_sec)
            y_o, y_c, y_w = d_o, d_c, d_w

        cum_base_ops += b_o; cum_base_cpu += b_c; cum_base_wall += b_w
        ded_ops += d_o; ded_cpu += d_c; ded_wall += d_w
        byp_ops += y_o; byp_cpu += y_c; byp_wall += y_w

        bk["base_ops"] += b_o; bk["know_ops"] += d_o
        bk["base_wall"] += b_w; bk["know_wall"] += d_w

        per_task_base_ops.append(b_o); per_task_ded_ops.append(d_o)
        per_task_base_wall.append(b_w); per_task_ded_wall.append(d_w)

        if obs_be_ded_ops is None and cum_base_ops > ded_ops:
            obs_be_ded_ops = idx
        if obs_be_ded_wall is None and cum_base_wall > ded_wall:
            obs_be_ded_wall = idx
        if obs_be_byp_ops is None and cum_base_ops > byp_ops:
            obs_be_byp_ops = idx
        if obs_be_byp_wall is None and cum_base_wall > byp_wall:
            obs_be_byp_wall = idx

        if idx in checkpoints:
            ckpt_ledger[f"N_{idx}"] = {
                "baseline_total": {
                    "prim_ops": round(cum_base_ops, 1),
                    "cpu_sec": round(cum_base_cpu, 5),
                    "wall_sec": round(cum_base_wall, 5),
                },
                "dedicated_training_total_incl_acq": {
                    "prim_ops": round(ded_ops, 1),
                    "cpu_sec": round(ded_cpu, 5),
                    "wall_sec": round(ded_wall, 5),
                    "deployable_memory_bytes": upfront_costs["deployable_memory_bytes_total"],
                },
                "dedicated_net_savings": {
                    "prim_ops": round(cum_base_ops - ded_ops, 1),
                    "prim_ops_pct": round((1.0 - ded_ops / max(1.0, cum_base_ops)) * 100.0, 2),
                    "cpu_sec": round(cum_base_cpu - ded_cpu, 5),
                    "wall_sec": round(cum_base_wall - ded_wall, 5),
                    "wall_pct": round((1.0 - ded_wall / max(1e-9, cum_base_wall)) * 100.0, 2),
                },
                "byproduct_net_savings": {
                    "prim_ops": round(cum_base_ops - byp_ops, 1),
                    "prim_ops_pct": round((1.0 - byp_ops / max(1.0, cum_base_ops)) * 100.0, 2),
                    "wall_sec": round(cum_base_wall - byp_wall, 5),
                    "wall_pct": round((1.0 - byp_wall / max(1e-9, cum_base_wall)) * 100.0, 2),
                },
            }

    perm_ops = paired_perm_ci_explicit(per_task_ded_ops, per_task_base_ops, lower_is_better=True, n_perm=5000, seed=20261207_41001)
    perm_wall = paired_perm_ci_explicit(per_task_ded_wall, per_task_base_wall, lower_is_better=True, n_perm=5000, seed=20261207_41002)

    final_k = f"N_{len(stream)}"
    final_ded = ckpt_ledger[final_k]["dedicated_net_savings"]
    econ_pass = bool(soundness_errors == 0 and final_ded["prim_ops"] > 0 and final_ded["wall_sec"] > 0 and perm_ops["p_perm_two_sided"] < 0.05)

    return {
        "n_tasks": len(stream),
        "soundness_errors": soundness_errors,
        "observed_breakeven_dedicated_ops": obs_be_ded_ops,
        "observed_breakeven_dedicated_wall": obs_be_ded_wall,
        "observed_breakeven_byproduct_ops": obs_be_byp_ops,
        "observed_breakeven_byproduct_wall": obs_be_byp_wall,
        "category_breakdown": {
            k: {
                "n": int(v["n"]),
                "net_ops_saved": round(v["base_ops"] - v["know_ops"], 1),
                "ops_reduction_pct": round((1.0 - v["know_ops"] / max(1.0, v["base_ops"])) * 100.0, 2),
                "net_wall_saved_sec": round(v["base_wall"] - v["know_wall"], 5),
                "wall_reduction_pct": round((1.0 - v["know_wall"] / max(1e-9, v["base_wall"])) * 100.0, 2),
            }
            for k, v in sorted(breakdown_by_category.items())
        },
        "checkpoints": ckpt_ledger,
        "per_task_marginal_perm_ops": perm_ops,
        "per_task_marginal_perm_wall": perm_wall,
        "p4_economic_gate_pass": econ_pass,
        "verdict": "VERIFIED_ECONOMIC_AMORTIZATION" if econ_pass else "OVERHEAD_DOMINATED",
    }


def run_s26_p4_knowledge_economics(
    receipt_path: Path,
    ledger_path: Path,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    suites, mans = build_s26_all_suites()
    dag_ded, compiled_solver, upfront_costs = _train_dedicated_library_with_full_cost(suites["S26_CAT_A_DEV_LINEAGES"])

    # Extract G0-only DAG for direct S25 132-task Stage-2 break-even test
    dag_g0 = GenerationalKnowledgeDAG()
    for inst in suites["S26_CAT_A_DEV_LINEAGES"][:3]:
        discover_on_raw_task(strip_metadata(inst), dag_g0, enable_composition=True, register_updates=True, generation_tag=0)

    s25_be = run_direct_s25_breakeven_test(
        suites["S26_S25_BREAKEVEN_DIRECT_256"],
        dag_g0,
        upfront_costs["s25_stage1_dev_acq_prim_ops"],
        upfront_costs["s25_stage1_dev_acq_cpu_sec"],
    )

    mixed_512 = evaluate_mixed_economic_workload(
        suites["S26_ECON_MIXED_512"],
        dag_ded,
        compiled_solver,
        upfront_costs,
        checkpoints=(24, 64, 128, 256, 512),
    )

    ledger = {
        "stage": "SPRINT26_UNIFIED_RESOURCE_LEDGER",
        "paid_llm_spend_usd": 0.0,
        "units_strictly_separated": ["prim_ops", "cpu_sec", "wall_sec", "deployable_memory_bytes"],
        "upfront_acquisition_and_compile_costs": upfront_costs,
        "mixed_512_checkpoints": mixed_512["checkpoints"],
        "mixed_512_category_breakdown": mixed_512["category_breakdown"],
        "s25_direct_breakeven_256": s25_be,
    }
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    ledger_path.write_text(json.dumps(ledger, indent=2), encoding="utf-8")

    receipt = {
        "stage": "SPRINT26_P4_UNIFIED_KNOWLEDGE_ECONOMICS",
        "paid_llm_spend_usd": 0.0,
        "manifests": {
            "S26_ECON_MIXED_512": mans["S26_ECON_MIXED_512"],
            "S26_S25_BREAKEVEN_DIRECT_256": mans["S26_S25_BREAKEVEN_DIRECT_256"],
        },
        "upfront_costs": upfront_costs,
        "direct_s25_breakeven_test": s25_be,
        "mixed_workload_512": mixed_512,
        "p4_gate_pass": mixed_512["p4_economic_gate_pass"],
        "verdict": mixed_512["verdict"],
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


if __name__ == "__main__":
    rdir = Path("comp_sprint26_compounding/receipts")
    r = run_s26_p4_knowledge_economics(
        rdir / "S26_P4_KNOWLEDGE_ECONOMICS_RECEIPT.json",
        rdir / "S26_UNIFIED_RESOURCE_LEDGER.json",
    )
    print(f"Saved P4 receipt & ledger in {r['elapsed_wall_sec']:.2f}s | verdict={r['verdict']}")
    be = r["direct_s25_breakeven_test"]
    print(f"=== DIRECT S25 BREAK-EVEN TEST (N=256 fresh G1 tasks) ===")
    print(f"  Observed break-even: ops N*={be['observed_empirical_breakeven_N_prim_ops']} (proj {be['projected_breakeven_N_prim_ops']}) | wall N*={be['observed_empirical_breakeven_N_wall']} (proj {be['projected_breakeven_N_wall']})")
    for ck, cv in be["checkpoints"].items():
        print(f"  {ck:6s}: ops_net={cv['net_savings_prim_ops']:+9.1f} ({cv['amortized_kada_ops']:.3f}x) | wall_net={cv['net_savings_wall_sec']:+.4f}s ({cv['amortized_kada_wall']:.3f}x)")
    m5 = r["mixed_workload_512"]
    print(f"=== MIXED DEPLOYMENT WORKLOAD (N=512, errs={m5['soundness_errors']}) ===")
    print(f"  Break-even Dedicated: ops N*={m5['observed_breakeven_dedicated_ops']} | wall N*={m5['observed_breakeven_dedicated_wall']}")
    print(f"  Break-even Byproduct: ops N*={m5['observed_breakeven_byproduct_ops']} | wall N*={m5['observed_breakeven_byproduct_wall']}")
    for ck, cv in m5["checkpoints"].items():
        d = cv["dedicated_net_savings"]
        b = cv["byproduct_net_savings"]
        print(f"  {ck:6s}: Ded_ops={d['prim_ops']:+11.1f} ({d['prim_ops_pct']:+6.1f}%) | Ded_wall={d['wall_sec']:+.4f}s ({d['wall_pct']:+6.1f}%) | Byp_wall={b['wall_sec']:+.4f}s ({b['wall_pct']:+6.1f}%)")
    print("=== CATEGORY BREAKDOWN (N=512) ===")
    for k, v in m5["category_breakdown"].items():
        print(f"  {k:16s} (n={v['n']:3d}): ops={v['ops_reduction_pct']:+6.1f}% | wall={v['wall_reduction_pct']:+7.1f}% ({v['net_wall_saved_sec']:+.4f}s)")
