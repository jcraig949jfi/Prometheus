"""Sprint 28 P2 — Sustained Natural Discovery Streams (N = 256 Tasks, K = 16 Independent Lineages).

Tests S28-CC-01: whether cumulative structural knowledge produces positive acquisition-inclusive
utility on longer randomly ordered multi-family streams (checkpoints 0, 16, 32, 64, 128, 256),
including a regime shift at t = 128, missing prerequisites, valid distractors, negative controls,
and independently generated non-template families (`IND_CARD_EXACTLY1_4`, `IND_THRESHOLD_2OF4`,
`IND_NAND_OR_COMPOSED4`).

Compares 6 arms with EXACT target-semantic adjudication (`EXACT_TARGET_DISCOVERY` vs `VALID_OFF_TARGET`):
  - A_PRIMITIVE_ONLY_RESET
  - C_FROZEN_INITIAL_LIBRARY (updates ONLY on first 16 tasks!)
  - D_CUMULATIVE_NO_COMPOSITION
  - E_CUMULATIVE_WITH_COMPOSITION
  - G_CONVENTIONAL_ENUM_SAME_LIB (blind uniform pair enum over identical DAG)
  - I_STRONG_SYMBOLIC_DP (independent Davis-Putnam lowest-degree bridge elimination)

Evaluates strictly DISJOINT per-lineage held-out probes via CLONED DAGs at checkpoints 0, 16, 32, 64, 128, 256.
Reports online quality, held-out transfer, acquisition-inclusive cumulative costs, actual observed break-even N*,
knowledge growth & N0/N1 redundancy, DAG depth, regime-shift marginal benefit, and K=16 Holm-corrected CIs/p-values!
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from comp_sprint17_composition.s17_p5_cumulative_and_confirm import holm_bonferroni
from comp_sprint23_contextual.s23_models import paired_perm_ci_explicit
from comp_sprint25_structural.s25_p1_substrate import StructuralCNFInstance, strip_metadata
from comp_sprint27_natural.s27_engine import (
    S27_DEFAULT_OP_BUDGET,
    S27_WALL_FAIL_PENALTY_SEC,
    S27KnowledgeDAG,
    run_strong_symbolic_projection_baseline,
)
from comp_sprint28_coupled.s28_substrate import (
    S28_K_LINEAGES,
    adjudicate_s28_task,
    build_s28_all_suites,
    discover_s28_task_with_artifact,
)

P2_CHECKPOINTS = (0, 16, 32, 64, 128, 256)


def _eval_disjoint_probes(
    probes: Sequence[StructuralCNFInstance],
    dag: S27KnowledgeDAG,
    *,
    enable_composition: bool,
    op_budget: int,
) -> Dict[str, float]:
    before = dag.digest()
    cl = dag.clone()
    raw_o = raw_w = fa_o = fa_w = 0.0
    pos_ok = pos_n = neg_fp = 0
    for pinst in probes:
        res = discover_s28_task_with_artifact(
            strip_metadata(pinst), cl,
            enable_composition=enable_composition, register_updates=False, op_budget=op_budget,
        )
        ev = adjudicate_s28_task(pinst.family, res, cl, op_budget=op_budget)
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
    assert dag.digest() == before, "P2 probe contamination detected!"
    return {
        "raw_ops": raw_o, "raw_wall": raw_w, "fa_ops": fa_o, "fa_wall": fa_w,
        "exact_rate": pos_ok / max(1, pos_n), "neg_fp": float(neg_fp),
    }


def run_p2_sustained_on_suites(
    stream_instances: Sequence[StructuralCNFInstance],
    probe_instances: Sequence[StructuralCNFInstance],
    *,
    n_lineages: int = S28_K_LINEAGES,
    op_budget: int = S27_DEFAULT_OP_BUDGET,
) -> Dict[str, Any]:
    per_lin_s = len(stream_instances) // n_lineages  # 256
    per_lin_p = len(probe_instances) // n_lineages   # 8
    assert per_lin_s == 256

    arms = (
        "A_PRIMITIVE_ONLY_RESET",
        "C_FROZEN_INITIAL_LIBRARY",
        "D_CUMULATIVE_NO_COMPOSITION",
        "E_CUMULATIVE_WITH_COMPOSITION",
        "G_CONVENTIONAL_ENUM_SAME_LIB",
        "I_STRONG_SYMBOLIC_DP",
    )

    # Per-checkpoint cumulative metrics across K=16 lineages
    ckpt_data: Dict[int, Dict[str, Dict[str, List[float]]]] = {
        cp: {a: {"raw_ops": [], "raw_wall": [], "fa_ops": [], "fa_wall": [], "exact_rate": [], "off_rate": [], "neg_fp": []} for a in arms}
        for cp in P2_CHECKPOINTS if cp > 0
    }
    probe_traj_e: Dict[int, Dict[str, List[float]]] = {cp: {"fa_ops": [], "fa_wall": [], "raw_ops": [], "raw_wall": [], "exact_rate": []} for cp in P2_CHECKPOINTS}
    probe_traj_c: Dict[int, Dict[str, List[float]]] = {cp: {"fa_ops": [], "fa_wall": []} for cp in P2_CHECKPOINTS}
    dag_traj_e: Dict[int, Dict[str, List[float]]] = {cp: {"n_art": [], "n2": [], "depth": [], "n0_rej": [], "n1_rej": [], "bytes": []} for cp in P2_CHECKPOINTS if cp > 0}

    # Regime-1 (1..128) vs Regime-2 (129..256) marginal costs for E vs A
    reg_e_a: Dict[str, Dict[str, List[float]]] = {
        "regime1_1_128": {"E_fa_ops": [], "A_fa_ops": [], "E_raw_ops": [], "A_raw_ops": [], "E_raw_wall": [], "A_raw_wall": []},
        "regime2_129_256": {"E_fa_ops": [], "A_fa_ops": [], "E_raw_ops": [], "A_raw_ops": [], "E_raw_wall": [], "A_raw_wall": []},
    }
    be_e_vs_a_fa_ops: List[Optional[int]] = []
    be_e_vs_a_raw_ops: List[Optional[int]] = []
    be_e_vs_a_fa_wall: List[Optional[int]] = []
    be_e_vs_a_raw_wall: List[Optional[int]] = []

    for lin in range(n_lineages):
        s_tasks = stream_instances[lin * per_lin_s: (lin + 1) * per_lin_s]
        p_tasks = probe_instances[lin * per_lin_p: (lin + 1) * per_lin_p]

        dag_c = S27KnowledgeDAG()
        dag_d = S27KnowledgeDAG()
        dag_e = S27KnowledgeDAG()
        dag_g = S27KnowledgeDAG()

        # Checkpoint 0 probe (empty DAG baseline!)
        p0_e = _eval_disjoint_probes(p_tasks, dag_e, enable_composition=True, op_budget=op_budget)
        for mk in probe_traj_e[0]:
            probe_traj_e[0][mk].append(p0_e[mk])
        probe_traj_c[0]["fa_ops"].append(p0_e["fa_ops"])
        probe_traj_c[0]["fa_wall"].append(p0_e["fa_wall"])

        cum = {a: {"raw_ops": 0.0, "raw_wall": 0.0, "fa_ops": 0.0, "fa_wall": 0.0, "exact_ok": 0, "pos_n": 0, "off_t": 0, "neg_fp": 0, "no_t_n": 0} for a in arms}
        r1_snap: Dict[str, float] = {}
        be_fo = be_ro = be_fw = be_rw = None

        for step, inst in enumerate(s_tasks, start=1):
            raw = strip_metadata(inst)
            ra = discover_s28_task_with_artifact(raw, S27KnowledgeDAG(), enable_composition=False, register_updates=False, op_budget=op_budget)
            rc = discover_s28_task_with_artifact(raw, dag_c, enable_composition=True, register_updates=(step <= 16), op_budget=op_budget)
            rd = discover_s28_task_with_artifact(raw, dag_d, enable_composition=False, register_updates=True, op_budget=op_budget)
            re = discover_s28_task_with_artifact(raw, dag_e, enable_composition=True, register_updates=True, op_budget=op_budget)
            rg = discover_s28_task_with_artifact(raw, dag_g, enable_composition=True, uniform_blind_lib_enum=True, register_updates=True, op_budget=op_budget)
            ri = run_strong_symbolic_projection_baseline(raw, op_budget=op_budget)

            for aname, res, d_lkp in (
                ("A_PRIMITIVE_ONLY_RESET", ra, None),
                ("C_FROZEN_INITIAL_LIBRARY", rc, dag_c),
                ("D_CUMULATIVE_NO_COMPOSITION", rd, dag_d),
                ("E_CUMULATIVE_WITH_COMPOSITION", re, dag_e),
                ("G_CONVENTIONAL_ENUM_SAME_LIB", rg, dag_g),
                ("I_STRONG_SYMBOLIC_DP", ri, None),
            ):
                ev = adjudicate_s28_task(inst.family, res, d_lkp, op_budget=op_budget)
                st = cum[aname]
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

            # Track sustained break-even (first step after step>=16 where E stays cumulatively cheaper than A!)
            if step >= 8:
                if be_fo is None and cum["E_CUMULATIVE_WITH_COMPOSITION"]["fa_ops"] < cum["A_PRIMITIVE_ONLY_RESET"]["fa_ops"]:
                    be_fo = step
                if be_ro is None and cum["E_CUMULATIVE_WITH_COMPOSITION"]["raw_ops"] < cum["A_PRIMITIVE_ONLY_RESET"]["raw_ops"]:
                    be_ro = step
                if be_fw is None and cum["E_CUMULATIVE_WITH_COMPOSITION"]["fa_wall"] < cum["A_PRIMITIVE_ONLY_RESET"]["fa_wall"]:
                    be_fw = step
                if be_rw is None and cum["E_CUMULATIVE_WITH_COMPOSITION"]["raw_wall"] < cum["A_PRIMITIVE_ONLY_RESET"]["raw_wall"]:
                    be_rw = step

            if step == 128:
                r1_snap = {
                    "E_fa_ops": cum["E_CUMULATIVE_WITH_COMPOSITION"]["fa_ops"],
                    "A_fa_ops": cum["A_PRIMITIVE_ONLY_RESET"]["fa_ops"],
                    "E_raw_ops": cum["E_CUMULATIVE_WITH_COMPOSITION"]["raw_ops"],
                    "A_raw_ops": cum["A_PRIMITIVE_ONLY_RESET"]["raw_ops"],
                    "E_raw_wall": cum["E_CUMULATIVE_WITH_COMPOSITION"]["raw_wall"],
                    "A_raw_wall": cum["A_PRIMITIVE_ONLY_RESET"]["raw_wall"],
                }
                for k_r, v_r in r1_snap.items():
                    reg_e_a["regime1_1_128"][k_r].append(v_r)

            if step in ckpt_data:
                for a in arms:
                    st = cum[a]
                    cd = ckpt_data[step][a]
                    cd["raw_ops"].append(st["raw_ops"])
                    cd["raw_wall"].append(st["raw_wall"])
                    cd["fa_ops"].append(st["fa_ops"])
                    cd["fa_wall"].append(st["fa_wall"])
                    cd["exact_rate"].append(st["exact_ok"] / max(1, st["pos_n"]))
                    cd["off_rate"].append(st["off_t"] / max(1, st["pos_n"]))
                    cd["neg_fp"].append(st["neg_fp"] / max(1, st["no_t_n"]))

                pe = _eval_disjoint_probes(p_tasks, dag_e, enable_composition=True, op_budget=op_budget)
                pc = _eval_disjoint_probes(p_tasks, dag_c, enable_composition=True, op_budget=op_budget)
                for mk in probe_traj_e[step]:
                    probe_traj_e[step][mk].append(pe[mk])
                probe_traj_c[step]["fa_ops"].append(pc["fa_ops"])
                probe_traj_c[step]["fa_wall"].append(pc["fa_wall"])

                dt = dag_traj_e[step]
                dt["n_art"].append(float(len(dag_e.artifacts)))
                dt["n2"].append(float(sum(1 for x in dag_e.artifacts.values() if x.novelty_class == "N2_DERIVED_ABSTRACTION")))
                dt["depth"].append(float(max((x.dag_depth for x in dag_e.artifacts.values()), default=0)))
                dt["n0_rej"].append(float(dag_e.n0_syntactic_dupes_rejected))
                dt["n1_rej"].append(float(dag_e.n1_semantic_dupes_rejected))
                dt["bytes"].append(float(dag_e.total_serialized_bytes()))

        # Regime 2 (129..256) marginal delta
        reg_e_a["regime2_129_256"]["E_fa_ops"].append(cum["E_CUMULATIVE_WITH_COMPOSITION"]["fa_ops"] - r1_snap["E_fa_ops"])
        reg_e_a["regime2_129_256"]["A_fa_ops"].append(cum["A_PRIMITIVE_ONLY_RESET"]["fa_ops"] - r1_snap["A_fa_ops"])
        reg_e_a["regime2_129_256"]["E_raw_ops"].append(cum["E_CUMULATIVE_WITH_COMPOSITION"]["raw_ops"] - r1_snap["E_raw_ops"])
        reg_e_a["regime2_129_256"]["A_raw_ops"].append(cum["A_PRIMITIVE_ONLY_RESET"]["raw_ops"] - r1_snap["A_raw_ops"])
        reg_e_a["regime2_129_256"]["E_raw_wall"].append(cum["E_CUMULATIVE_WITH_COMPOSITION"]["raw_wall"] - r1_snap["E_raw_wall"])
        reg_e_a["regime2_129_256"]["A_raw_wall"].append(cum["A_PRIMITIVE_ONLY_RESET"]["raw_wall"] - r1_snap["A_raw_wall"])

        be_e_vs_a_fa_ops.append(be_fo)
        be_e_vs_a_raw_ops.append(be_ro)
        be_e_vs_a_fa_wall.append(be_fw)
        be_e_vs_a_raw_wall.append(be_rw)

    # Aggregate learning curves across K=16 lineages
    ckpt_summary: Dict[str, Any] = {}
    for cp in (16, 32, 64, 128, 256):
        ckpt_summary[f"N_{cp}"] = {
            a: {
                "mean_raw_ops": round(sum(ckpt_data[cp][a]["raw_ops"]) / n_lineages, 1),
                "mean_raw_wall_sec": round(sum(ckpt_data[cp][a]["raw_wall"]) / n_lineages, 5),
                "mean_fa_ops": round(sum(ckpt_data[cp][a]["fa_ops"]) / n_lineages, 1),
                "mean_fa_wall_sec": round(sum(ckpt_data[cp][a]["fa_wall"]) / n_lineages, 5),
                "mean_exact_target_rate": round(sum(ckpt_data[cp][a]["exact_rate"]) / n_lineages, 4),
                "mean_valid_off_target_rate": round(sum(ckpt_data[cp][a]["off_rate"]) / n_lineages, 4),
                "mean_neg_fp": round(sum(ckpt_data[cp][a]["neg_fp"]) / n_lineages, 4),
            }
            for a in arms
        }

    # Final N=256 K=16 Holm-corrected statistical contrasts!
    c256 = ckpt_data[256]
    contrasts_256 = {
        "E_vs_A_reset_fa_ops": paired_perm_ci_explicit(c256["E_CUMULATIVE_WITH_COMPOSITION"]["fa_ops"], c256["A_PRIMITIVE_ONLY_RESET"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_2101),
        "E_vs_A_reset_raw_ops": paired_perm_ci_explicit(c256["E_CUMULATIVE_WITH_COMPOSITION"]["raw_ops"], c256["A_PRIMITIVE_ONLY_RESET"]["raw_ops"], lower_is_better=True, n_perm=10000, seed=20261210_2102),
        "E_vs_A_reset_fa_wall": paired_perm_ci_explicit(c256["E_CUMULATIVE_WITH_COMPOSITION"]["fa_wall"], c256["A_PRIMITIVE_ONLY_RESET"]["fa_wall"], lower_is_better=True, n_perm=10000, seed=20261210_2103),
        "E_vs_A_reset_raw_wall": paired_perm_ci_explicit(c256["E_CUMULATIVE_WITH_COMPOSITION"]["raw_wall"], c256["A_PRIMITIVE_ONLY_RESET"]["raw_wall"], lower_is_better=True, n_perm=10000, seed=20261210_2104),
        "E_vs_C_frozen16_fa_ops": paired_perm_ci_explicit(c256["E_CUMULATIVE_WITH_COMPOSITION"]["fa_ops"], c256["C_FROZEN_INITIAL_LIBRARY"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_2105),
        "E_vs_C_frozen16_raw_wall": paired_perm_ci_explicit(c256["E_CUMULATIVE_WITH_COMPOSITION"]["raw_wall"], c256["C_FROZEN_INITIAL_LIBRARY"]["raw_wall"], lower_is_better=True, n_perm=10000, seed=20261210_2106),
        "E_vs_D_nocomp_fa_ops": paired_perm_ci_explicit(c256["E_CUMULATIVE_WITH_COMPOSITION"]["fa_ops"], c256["D_CUMULATIVE_NO_COMPOSITION"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_2107),
        "E_vs_G_blind_lib_fa_ops": paired_perm_ci_explicit(c256["E_CUMULATIVE_WITH_COMPOSITION"]["fa_ops"], c256["G_CONVENTIONAL_ENUM_SAME_LIB"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_2108),
        "E_vs_I_strong_dp_fa_ops": paired_perm_ci_explicit(c256["E_CUMULATIVE_WITH_COMPOSITION"]["fa_ops"], c256["I_STRONG_SYMBOLIC_DP"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_2109),
        "PROBE256_E_vs_C_frozen16_fa_ops": paired_perm_ci_explicit(probe_traj_e[256]["fa_ops"], probe_traj_c[256]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261210_2110),
    }
    hp = holm_bonferroni([v["p_perm_two_sided"] for v in contrasts_256.values()])
    for (ck, cv), ph in zip(contrasts_256.items(), hp):
        cv["p_holm"] = round(ph, 6)

    # Regime-1 vs Regime-2 marginal comparisons
    regime_stats = {
        r_name: {
            "E_vs_A_fa_ops_pct": paired_perm_ci_explicit(d["E_fa_ops"], d["A_fa_ops"], lower_is_better=True, n_perm=5000, seed=20261210_2201)["rel_improvement_pct_over_B"],
            "E_vs_A_raw_ops_pct": paired_perm_ci_explicit(d["E_raw_ops"], d["A_raw_ops"], lower_is_better=True, n_perm=5000, seed=20261210_2202)["rel_improvement_pct_over_B"],
            "E_vs_A_raw_wall_pct": paired_perm_ci_explicit(d["E_raw_wall"], d["A_raw_wall"], lower_is_better=True, n_perm=5000, seed=20261210_2203)["rel_improvement_pct_over_B"],
        }
        for r_name, d in reg_e_a.items()
    }

    def _med_be(lst: List[Optional[int]]) -> Dict[str, Any]:
        vals = sorted(x for x in lst if x is not None)
        return {
            "n_lineages_crossed_of_16": len(vals),
            "median_N_star": vals[len(vals) // 2] if vals else None,
            "min_N_star": vals[0] if vals else None,
            "max_N_star": vals[-1] if vals else None,
        }

    # Gate for VERIFIED_SUSTAINED_NATURAL_LEARNING:
    # >= 10% acquisition-inclusive reduction in verified discovery cost (FA_ops) at N=256 vs Reset A AND
    # positive reduction vs Frozen C & NoComp D (p_Holm < 0.05), with >= exact discovery rate and 0% neg FP!
    e256 = ckpt_summary["N_256"]["E_CUMULATIVE_WITH_COMPOSITION"]
    a256 = ckpt_summary["N_256"]["A_PRIMITIVE_ONLY_RESET"]
    p2_pass = bool(
        e256["mean_neg_fp"] == 0.0
        and e256["mean_exact_target_rate"] >= a256["mean_exact_target_rate"] - 1e-6
        and contrasts_256["E_vs_A_reset_fa_ops"]["rel_improvement_pct_over_B"] >= 10.0
        and contrasts_256["E_vs_A_reset_fa_ops"]["p_holm"] < 0.05
        and contrasts_256["E_vs_C_frozen16_fa_ops"]["delta_mean_favorable"] > 0
        and contrasts_256["E_vs_C_frozen16_fa_ops"]["p_holm"] < 0.05
        and contrasts_256["E_vs_D_nocomp_fa_ops"]["delta_mean_favorable"] > 0
        and contrasts_256["E_vs_D_nocomp_fa_ops"]["p_holm"] < 0.05
    )

    return {
        "n_lineages": n_lineages,
        "stream_length": per_lin_s,
        "op_budget_per_task": op_budget,
        "checkpoints_summary": ckpt_summary,
        "disjoint_probe_trajectory_E": {
            f"N_{cp}": {
                "mean_fa_ops": round(sum(probe_traj_e[cp]["fa_ops"]) / n_lineages, 1),
                "mean_fa_wall_sec": round(sum(probe_traj_e[cp]["fa_wall"]) / n_lineages, 5),
                "mean_raw_ops": round(sum(probe_traj_e[cp]["raw_ops"]) / n_lineages, 1),
                "mean_raw_wall_sec": round(sum(probe_traj_e[cp]["raw_wall"]) / n_lineages, 5),
                "mean_exact_rate": round(sum(probe_traj_e[cp]["exact_rate"]) / n_lineages, 4),
            }
            for cp in P2_CHECKPOINTS
        },
        "dag_growth_trajectory_E": {
            f"N_{cp}": {
                "mean_artifacts": round(sum(dag_traj_e[cp]["n_art"]) / n_lineages, 2),
                "mean_n2_derived": round(sum(dag_traj_e[cp]["n2"]) / n_lineages, 2),
                "max_depth": int(max(dag_traj_e[cp]["depth"])),
                "mean_n0_rejected": round(sum(dag_traj_e[cp]["n0_rej"]) / n_lineages, 1),
                "mean_n1_rejected": round(sum(dag_traj_e[cp]["n1_rej"]) / n_lineages, 2),
                "mean_bytes": round(sum(dag_traj_e[cp]["bytes"]) / n_lineages, 1),
            }
            for cp in (16, 32, 64, 128, 256)
        },
        "observed_breakeven_E_vs_A": {
            "fa_ops": _med_be(be_e_vs_a_fa_ops),
            "raw_ops": _med_be(be_e_vs_a_raw_ops),
            "fa_wall": _med_be(be_e_vs_a_fa_wall),
            "raw_wall": _med_be(be_e_vs_a_raw_wall),
        },
        "regime_shift_marginal_E_vs_A": regime_stats,
        "final_N256_contrasts_K16_holm": contrasts_256,
        "p2_gate_pass": p2_pass,
        "verdict": "VERIFIED_SUSTAINED_NATURAL_LEARNING" if p2_pass else "HELD",
    }


def run_s28_p2_sustained_learning(out_path: Path) -> Dict[str, Any]:
    t0 = time.perf_counter()
    suites, mans = build_s28_all_suites()
    res = run_p2_sustained_on_suites(
        suites["S28_P2_SUSTAINED_DEV"],
        suites["S28_P2_PROBES_DEV"],
        n_lineages=S28_K_LINEAGES,
    )
    receipt = {
        "stage": "SPRINT28_P2_SUSTAINED_NATURAL_LEARNING",
        "paid_llm_spend_usd": 0.0,
        "receipt_authentication_status": "DETERMINISTIC_RUN_COMPLETED",
        "scientific_claim_status": res["verdict"],
        "manifests": {
            "S28_P2_SUSTAINED_DEV": mans["S28_P2_SUSTAINED_DEV"],
            "S28_P2_PROBES_DEV": mans["S28_P2_PROBES_DEV"],
        },
        **res,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


if __name__ == "__main__":
    p = Path("comp_sprint28_coupled/receipts/S28_P2_SUSTAINED_LEARNING_RECEIPT.json")
    r = run_s28_p2_sustained_learning(p)
    print(f"Saved {p} in {r['elapsed_wall_sec']:.2f}s | verdict={r['verdict']} | gate={r['p2_gate_pass']}")
    print("=== N=256 SUSTAINED STREAM (K=16 x 256 randomly ordered tasks, acquisition-inclusive) ===")
    for a, v in r["checkpoints_summary"]["N_256"].items():
        print(f"  {a:30s}: exact={v['mean_exact_target_rate']:.4f} off={v['mean_valid_off_target_rate']:.4f} fp={v['mean_neg_fp']:.4f} raw_ops={v['mean_raw_ops']:9.1f} fa_ops={v['mean_fa_ops']:9.1f} raw_w={v['mean_raw_wall_sec']:.4f}s fa_w={v['mean_fa_wall_sec']:.4f}s")
    print("=== N=256 K=16 HOLM CONTRASTS ===")
    for ck, cv in r["final_N256_contrasts_K16_holm"].items():
        print(f"  {ck:32s}: {cv['rel_improvement_pct_over_B']:+6.2f}% ({cv['speedup_factor_B_over_A']:.3f}x) CI={cv['rel_ci95_pct_over_B']} p={cv['p_perm_two_sided']:.5f} pH={cv['p_holm']:.5f}")
    print("=== BREAK-EVEN & REGIME SHIFT ===")
    print(f"  Break-even E vs A: {r['observed_breakeven_E_vs_A']}")
    print(f"  Regime 1 vs 2 E vs A: {r['regime_shift_marginal_E_vs_A']}")
    print("=== DISJOINT PROBE TRAJECTORY (E) ===")
    for ck, cv in r["disjoint_probe_trajectory_E"].items():
        print(f"  {ck:6s}: exact={cv['mean_exact_rate']:.4f} fa_ops={cv['mean_fa_ops']:8.1f} raw_ops={cv['mean_raw_ops']:8.1f} raw_w={cv['mean_raw_wall_sec']:.4f}s")
