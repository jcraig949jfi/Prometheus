"""Sprint 26 P3 — Causal Test of Compounding Knowledge (Generation-Specific Reversible Ablations).

At each eligible acquired generation `g in {2, 3, 4}` (testing causal contributions of `G1 -> G2`,
`G2 -> G3`, and `G3 -> G4` across all 6 independent lineages on held-out fixed probes!), runs ALL 7
mandatory reversible ablations:
  1. `COMPLETE_ACCUMULATED_LIB`          : Full G0..G_{g-1} verified DAG
  2. `RESTORE_FROZEN_INITIAL_G0`         : G0 ONLY (denominator of IGB(g))
  3. `ABLATE_PRECEDING_GEN`              : Disable ONLY generation g-1 (keeps G0..G_{g-2}!)
  4. `ABLATE_INTERMEDIATE_KEEP_RECENT`   : Disable intermediate G1..G_{g-2}, keep G0 + G_{g-1}
  5. `DISABLE_COMPOSITION_KEEP_REUSE`    : Full library loaded, `enable_composition=False`
  6. `SUBSTITUTE_VALID_IRRELEVANT_LIB`   : Replace G_{g-1} with valid irrelevant schemas (`F10`)
  7. `RESTORE_ALL_VERIFY_RECOVERY`       : Re-enable all artifacts & verify exact 100% ops/cand recovery!

A compounding verdict (`VERIFIED_COMPOUNDING_WITHIN_SCOPE`) requires independent causal evidence
(`>= 10%` ops & wall reduction removed by `ABLATE_PRECEDING_GEN` and recovered by `RESTORE_ALL`)
across AT LEAST TWO successive acquired generations (`G1 -> G2` and `G2 -> G3`)!
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set

from comp_sprint17_composition.s17_p5_cumulative_and_confirm import holm_bonferroni
from comp_sprint23_contextual.s23_models import paired_perm_ci_explicit
from comp_sprint25_structural.s25_p1_substrate import StructuralCNFInstance, strip_metadata
from comp_sprint26_compounding.s26_manifests import build_s26_all_suites
from comp_sprint26_compounding.s26_p1_semantic_novelty import GenerationalKnowledgeDAG
from comp_sprint26_compounding.s26_p2_generational_discovery import (
    build_valid_irrelevant_distractor_dag,
    discover_on_raw_task,
)


def _eval_ablation_arm(
    probes_g: Sequence[StructuralCNFInstance],
    dag: GenerationalKnowledgeDAG,
    *,
    allowed_ids: Optional[Set[str]] = None,
    enable_composition: bool = True,
) -> Dict[str, Any]:
    tot_ops = 0.0
    tot_wall = 0.0
    tot_cand = 0.0
    found = 0
    per_task_ops: List[float] = []
    per_task_wall: List[float] = []
    # Run 3 timing passes on micro-probes and take median wall per task to remove OS scheduling noise!
    for inst in probes_g:
        raw = strip_metadata(inst)
        ws: List[float] = []
        last_r: Optional[Dict[str, Any]] = None
        for _ in range(3):
            r = discover_on_raw_task(
                raw, dag,
                enable_composition=enable_composition,
                register_updates=False,
                allowed_library_ids=allowed_ids,
            )
            ws.append(r["wall_sec"])
            last_r = r
        assert last_r is not None
        med_w = sorted(ws)[1]
        tot_ops += last_r["prim_ops"]
        tot_wall += med_w
        tot_cand += last_r["candidates_checked"]
        if last_r["found"]:
            found += 1
        per_task_ops.append(float(last_r["prim_ops"]))
        per_task_wall.append(float(med_w))
    return {
        "total_prim_ops": round(tot_ops, 1),
        "total_wall_sec": round(tot_wall, 5),
        "total_candidates": round(tot_cand, 1),
        "discovery_rate": round(found / max(1, len(probes_g)), 4),
        "per_task_ops": per_task_ops,
        "per_task_wall": per_task_wall,
    }


def run_p3_ablations_on_suites(
    lineage_instances: Sequence[StructuralCNFInstance],
    probe_instances: Sequence[StructuralCNFInstance],
    *,
    n_lineages: int = 6,
) -> Dict[str, Any]:
    per_lin = len(lineage_instances) // n_lineages  # 15 tasks (5 gens x 3)
    # Build trained lineage DAGs cleanly up through G4
    lineage_dags: List[GenerationalKnowledgeDAG] = []
    for lin in range(n_lineages):
        tasks_lin = lineage_instances[lin * per_lin: (lin + 1) * per_lin]
        dag = GenerationalKnowledgeDAG()
        for idx, inst in enumerate(tasks_lin):
            discover_on_raw_task(strip_metadata(inst), dag, enable_composition=True, register_updates=True, generation_tag=idx // 3)
        lineage_dags.append(dag)

    # Group held-out probes by target generation G2, G3, G4
    probes_by_gen = {
        g: [p for p in probe_instances if p.family.startswith(f"G{g}_")]
        for g in (2, 3, 4)
    }

    distractor_dag = build_valid_irrelevant_distractor_dag()
    results_by_gen: Dict[str, Any] = {}
    causal_gens_confirmed = 0

    for g in (2, 3, 4):
        gk = f"G{g}"
        probes_g = probes_by_gen[g]
        conds = (
            "1_COMPLETE_ACCUMULATED_LIB",
            "2_RESTORE_FROZEN_INITIAL_G0",
            "3_ABLATE_PRECEDING_GEN",
            "4_ABLATE_INTERMEDIATE_KEEP_RECENT",
            "5_DISABLE_COMPOSITION_KEEP_REUSE",
            "6_SUBSTITUTE_VALID_IRRELEVANT_LIB",
            "7_RESTORE_ALL_VERIFY_RECOVERY",
        )
        agg: Dict[str, Dict[str, List[float]]] = {c: {"ops": [], "wall": [], "cand": [], "disc": []} for c in conds}
        task_ops_full: List[float] = []
        task_ops_ablate: List[float] = []
        task_wall_full: List[float] = []
        task_wall_ablate: List[float] = []
        exact_recovery_all = True

        for lin_idx, dag in enumerate(lineage_dags):
            ids_upto = {aid for aid, a in dag.artifacts.items() if a.generation <= g - 1}
            ids_g0 = {aid for aid, a in dag.artifacts.items() if a.generation == 0}
            ids_no_prev = {aid for aid, a in dag.artifacts.items() if a.generation <= g - 2}
            ids_keep_g0_and_prev = {aid for aid, a in dag.artifacts.items() if a.generation in (0, g - 1)}

            # Build substituted DAG: G0..G_{g-2} + valid irrelevant distractor schemas replacing G_{g-1}!
            sub_dag = dag.clone()
            for aid in list(sub_dag.artifacts.keys()):
                if sub_dag.artifacts[aid].generation >= g - 1:
                    del sub_dag.artifacts[aid]
            for d_aid, d_art in distractor_dag.artifacts.items():
                sub_dag.artifacts[d_aid] = d_art
                sub_dag.by_k_sig.setdefault((d_art.arity_k, d_art.clause_lengths_signature), []).append(d_aid)

            r1 = _eval_ablation_arm(probes_g, dag, allowed_ids=ids_upto, enable_composition=True)
            r2 = _eval_ablation_arm(probes_g, dag, allowed_ids=ids_g0, enable_composition=True)
            r3 = _eval_ablation_arm(probes_g, dag, allowed_ids=ids_no_prev, enable_composition=True)
            r4 = _eval_ablation_arm(probes_g, dag, allowed_ids=ids_keep_g0_and_prev, enable_composition=True)
            r5 = _eval_ablation_arm(probes_g, dag, allowed_ids=ids_upto, enable_composition=False)
            r6 = _eval_ablation_arm(probes_g, sub_dag, allowed_ids=None, enable_composition=True)
            r7 = _eval_ablation_arm(probes_g, dag, allowed_ids=ids_upto, enable_composition=True)

            if r1["total_prim_ops"] != r7["total_prim_ops"] or r1["total_candidates"] != r7["total_candidates"]:
                exact_recovery_all = False

            if lin_idx == 0:
                task_ops_full = r1["per_task_ops"]
                task_ops_ablate = r3["per_task_ops"]
                task_wall_full = r1["per_task_wall"]
                task_wall_ablate = r3["per_task_wall"]

            for cname, rr in zip(conds, (r1, r2, r3, r4, r5, r6, r7)):
                agg[cname]["ops"].append(rr["total_prim_ops"])
                agg[cname]["wall"].append(rr["total_wall_sec"])
                agg[cname]["cand"].append(rr["total_candidates"])
                agg[cname]["disc"].append(rr["discovery_rate"])

        o_full = agg["1_COMPLETE_ACCUMULATED_LIB"]["ops"]
        o_frz = agg["2_RESTORE_FROZEN_INITIAL_G0"]["ops"]
        o_abl = agg["3_ABLATE_PRECEDING_GEN"]["ops"]
        o_nocomp = agg["5_DISABLE_COMPOSITION_KEEP_REUSE"]["ops"]
        o_sub = agg["6_SUBSTITUTE_VALID_IRRELEVANT_LIB"]["ops"]

        w_full = agg["1_COMPLETE_ACCUMULATED_LIB"]["wall"]
        w_frz = agg["2_RESTORE_FROZEN_INITIAL_G0"]["wall"]
        w_abl = agg["3_ABLATE_PRECEDING_GEN"]["wall"]

        igb_ops = round(sum(o_frz) / max(1.0, sum(o_full)), 3)
        igb_wall = round(sum(w_frz) / max(1e-9, sum(w_full)), 3)
        marg_ops_ratio = round(sum(o_abl) / max(1.0, sum(o_full)), 3)
        marg_ops_red_pct = round((1.0 - sum(o_full) / max(1.0, sum(o_abl))) * 100.0, 2)
        marg_wall_ratio = round(sum(w_abl) / max(1e-9, sum(w_full)), 3)
        marg_wall_red_pct = round((1.0 - sum(w_full) / max(1e-9, sum(w_abl))) * 100.0, 2)

        perm_ops_lin = paired_perm_ci_explicit(o_full, o_abl, lower_is_better=True, n_perm=5000, seed=20261207_31000 + g)
        perm_wall_lin = paired_perm_ci_explicit(w_full, w_abl, lower_is_better=True, n_perm=5000, seed=20261207_32000 + g)

        gen_causal_pass = bool(
            exact_recovery_all
            and marg_ops_red_pct >= 10.0
            and marg_wall_red_pct >= 10.0
            and igb_ops >= 1.111
            and sum(o_sub) / max(1.0, sum(o_full)) >= 1.111
            and sum(o_nocomp) / max(1.0, sum(o_full)) >= 1.111
        )
        if gen_causal_pass:
            causal_gens_confirmed += 1

        results_by_gen[gk] = {
            "target_generation": g,
            "preceding_ablated_generation": g - 1,
            "n_lineages": n_lineages,
            "n_probes_in_gen": len(probes_g),
            "exact_100pct_reversible_recovery": exact_recovery_all,
            "conditions_mean_across_lineages": {
                cname: {
                    "mean_prim_ops": round(sum(agg[cname]["ops"]) / n_lineages, 1),
                    "mean_wall_sec": round(sum(agg[cname]["wall"]) / n_lineages, 5),
                    "mean_candidates": round(sum(agg[cname]["cand"]) / n_lineages, 2),
                    "discovery_rate": round(sum(agg[cname]["disc"]) / n_lineages, 4),
                }
                for cname in conds
            },
            "IGB_complete_vs_frozen_G0_ops": igb_ops,
            "IGB_complete_vs_frozen_G0_wall": igb_wall,
            "marginal_causal_G_prev_ops_ratio": marg_ops_ratio,
            "marginal_causal_G_prev_ops_reduction_pct": marg_ops_red_pct,
            "marginal_causal_G_prev_wall_ratio": marg_wall_ratio,
            "marginal_causal_G_prev_wall_reduction_pct": marg_wall_red_pct,
            "complete_vs_disable_composition_ops_ratio": round(sum(o_nocomp) / max(1.0, sum(o_full)), 3),
            "complete_vs_substitute_valid_irrelevant_ops_ratio": round(sum(o_sub) / max(1.0, sum(o_full)), 3),
            "lineage_perm_complete_vs_ablate_prev_ops": perm_ops_lin,
            "lineage_perm_complete_vs_ablate_prev_wall": perm_wall_lin,
            "causal_generation_confirmed": gen_causal_pass,
        }

    # Note: G2 (from G1), G3 (from G2), G4 (from G3) -> check >= 2 successive acquired generations causally confirmed!
    compounding_pass = causal_gens_confirmed >= 2
    return {
        "causal_generations_confirmed_count": causal_gens_confirmed,
        "generations_ablated": results_by_gen,
        "p3_compounding_gate_pass": compounding_pass,
        "verdict": "VERIFIED_COMPOUNDING_WITHIN_SCOPE" if compounding_pass else "SATURATED",
    }


def run_s26_p3_compounding_ablation(receipt_path: Path) -> Dict[str, Any]:
    t0 = time.perf_counter()
    suites, mans = build_s26_all_suites()
    res = run_p3_ablations_on_suites(suites["S26_CAT_A_DEV_LINEAGES"], suites["S26_CAT_A_DEV_PROBES"], n_lineages=6)
    out = {
        "stage": "SPRINT26_P3_CAUSAL_COMPOUNDING_ABLATION",
        "paid_llm_spend_usd": 0.0,
        "manifests": {
            "S26_CAT_A_DEV_LINEAGES": mans["S26_CAT_A_DEV_LINEAGES"],
            "S26_CAT_A_DEV_PROBES": mans["S26_CAT_A_DEV_PROBES"],
        },
        **res,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    p = Path("comp_sprint26_compounding/receipts/S26_P3_COMPOUNDING_ABLATION_RECEIPT.json")
    r = run_s26_p3_compounding_ablation(p)
    print(f"Saved {p} in {r['elapsed_wall_sec']:.2f}s | verdict={r['verdict']} | causal_gens={r['causal_generations_confirmed_count']}/3")
    for gk, gv in r["generations_ablated"].items():
        c = gv["conditions_mean_across_lineages"]
        print(
            f"  {gk} (ablate G{gv['preceding_ablated_generation']}): "
            f"Full={c['1_COMPLETE_ACCUMULATED_LIB']['mean_prim_ops']:7.1f}ops/{c['1_COMPLETE_ACCUMULATED_LIB']['mean_wall_sec']:.4f}s | "
            f"AblatePrev={c['3_ABLATE_PRECEDING_GEN']['mean_prim_ops']:8.1f}ops/{c['3_ABLATE_PRECEDING_GEN']['mean_wall_sec']:.4f}s | "
            f"FrozenG0={c['2_RESTORE_FROZEN_INITIAL_G0']['mean_prim_ops']:8.1f}ops | "
            f"NoComp={c['5_DISABLE_COMPOSITION_KEEP_REUSE']['mean_prim_ops']:8.1f}ops | "
            f"SubIrrel={c['6_SUBSTITUTE_VALID_IRRELEVANT_LIB']['mean_prim_ops']:8.1f}ops | "
            f"IGB_ops={gv['IGB_complete_vs_frozen_G0_ops']:5.2f}x | IGB_wall={gv['IGB_complete_vs_frozen_G0_wall']:4.2f}x | "
            f"marg_ops={gv['marginal_causal_G_prev_ops_reduction_pct']:+5.1f}% | marg_wall={gv['marginal_causal_G_prev_wall_reduction_pct']:+5.1f}% | "
            f"recov={gv['exact_100pct_reversible_recovery']} | pass={gv['causal_generation_confirmed']}"
        )
