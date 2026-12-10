"""Sprint 27 P2 — Natural Knowledge Accumulation Under Randomly Ordered Multi-Family Streams.

Evaluates ALL 9 required arms across K = 16 independent lineages (18 randomly ordered tasks/lineage,
ZERO curriculum ordering, including unrelated families, alternative CNF encodings, missing prerequisites,
valid irrelevant distractors, and negative controls) + strictly DISJOINT per-lineage held-out probes
(8 probes/lineage, including unseen 2-hop transfer families):

  1. A_PRIMITIVE_ONLY_RESET
  2. B_EXACT_MEMOIZATION
  3. C_FROZEN_INITIAL_LIBRARY (updates ONLY on first 4 tasks, whatever they happen to be!)
  4. D_CUMULATIVE_NO_COMPOSITION
  5. E_CUMULATIVE_WITH_COMPOSITION (uniform relational join + N1 semantic matching)
  6. F_VALID_IRRELEVANT_LIBRARY (fixed valid distractors)
  7. G_CONVENTIONAL_ENUM_SAME_LIB (blind uniform pair enum over identical accumulated DAG — attribution control!)
  8. H_FIXED_CONV_PREPROC (independent textbook 2-SAT Tarjan SCC + BVE)
  9. I_STRONG_SYMBOLIC_PROJECTION (independent textbook Davis-Putnam lowest-degree bridge elimination)

All arms run under identical fixed primitive-op budget (`B = 60,000` ops/task), reporting:
  - Fixed-budget discovery success rate & negative-control false-positive rate
  - Time to useful verified discovery (prim_ops & wall_sec)
  - Failure-adjusted cost (`FA_ops`, `FA_wall`)
  - Acquisition-inclusive cumulative savings (charging ALL matching, composition, verification & registration!)
  - Semantic novelty counts (`N0`, `N1`, `N2`, `N3`) & DAG depth
  - Held-out transfer on strictly DISJOINT per-lineage probes (zero contamination `F11`!)
  - Exact / 10,000-perm two-sided paired tests + 95% bootstrap CIs + Holm-Bonferroni correction across K=16 lineages.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Sequence

from comp_sprint17_composition.s17_p5_cumulative_and_confirm import holm_bonferroni
from comp_sprint23_contextual.s23_models import paired_perm_ci_explicit
from comp_sprint25_structural.s25_exact_solver import RawCNF
from comp_sprint25_structural.s25_p1_substrate import StructuralCNFInstance, strip_metadata
from comp_sprint27_natural.s27_engine import (
    S27_DEFAULT_OP_BUDGET,
    S27_WALL_FAIL_PENALTY_SEC,
    S27KnowledgeDAG,
    build_s27_artifact_from_local_clauses,
    discover_s27_task,
    evaluate_task_outcome_fair,
    is_task_negative_control,
    run_fixed_conv_preproc_baseline,
    run_strong_symbolic_projection_baseline,
)
from comp_sprint27_natural.s27_p1_challenge_benchmark import S27_K_LINEAGES, build_s27_all_suites


def build_s27_valid_irrelevant_dag() -> S27KnowledgeDAG:
    """Valid, 100%-sound but irrelevant k=4/k=5 schemas not matching target signatures (Arm F control)."""
    dag = S27KnowledgeDAG()
    # 5-var AND4 gate: v5 = v1 & v2 & v3 & v4
    c1 = ((-5, 1), (-5, 2), (-5, 3), (-5, 4), (5, -1, -2, -3, -4))
    a1 = build_s27_artifact_from_local_clauses(5, c1, "TOTAL_FUNCTIONAL", [], 32)
    if a1 is not None:
        dag.classify_and_register(a1)
    # 6-var AND5 gate: v6 = v1 & v2 & v3 & v4 & v5
    c2 = ((-6, 1), (-6, 2), (-6, 3), (-6, 4), (-6, 5), (6, -1, -2, -3, -4, -5))
    a2 = build_s27_artifact_from_local_clauses(6, c2, "TOTAL_FUNCTIONAL", [], 64)
    if a2 is not None:
        dag.classify_and_register(a2)
    return dag


def _raw_key(raw: RawCNF) -> str:
    return hashlib.sha256(json.dumps({"n": raw.n_vars, "c": [list(c) for c in raw.clauses]}, separators=(",", ":")).encode()).hexdigest()


def run_p2_natural_on_suites(
    stream_instances: Sequence[StructuralCNFInstance],
    probe_instances: Sequence[StructuralCNFInstance],
    *,
    n_lineages: int = S27_K_LINEAGES,
    op_budget: int = S27_DEFAULT_OP_BUDGET,
) -> Dict[str, Any]:
    per_lin_stream = len(stream_instances) // n_lineages
    per_lin_probe = len(probe_instances) // n_lineages

    arms = (
        "A_PRIMITIVE_ONLY_RESET",
        "B_EXACT_MEMOIZATION",
        "C_FROZEN_INITIAL_LIBRARY",
        "D_CUMULATIVE_NO_COMPOSITION",
        "E_CUMULATIVE_WITH_COMPOSITION",
        "F_VALID_IRRELEVANT_LIBRARY",
        "G_CONVENTIONAL_ENUM_SAME_LIB",
        "H_FIXED_CONV_PREPROC",
        "I_STRONG_SYMBOLIC_PROJECTION",
    )

    # Lineage-level arrays (K = 16 independent units!)
    lin_stream: Dict[str, Dict[str, List[float]]] = {
        a: {"ops": [], "wall": [], "fa_ops": [], "fa_wall": [], "pos_succ": [], "neg_fp": [], "overall_acc": [], "ttd_ops": []}
        for a in arms
    }
    lin_probe: Dict[str, Dict[str, List[float]]] = {
        a: {"ops": [], "wall": [], "fa_ops": [], "fa_wall": [], "pos_succ": [], "neg_fp": [], "overall_acc": []}
        for a in ("A_PRIMITIVE_ONLY_RESET", "C_FROZEN_INITIAL_LIBRARY", "D_CUMULATIVE_NO_COMPOSITION", "E_CUMULATIVE_WITH_COMPOSITION", "G_CONVENTIONAL_ENUM_SAME_LIB", "I_STRONG_SYMBOLIC_PROJECTION")
    }

    memo_hits_total = 0
    dag_stats_e: List[Dict[str, Any]] = []
    probe_zero_contam_ok = True
    by_family_e: Dict[str, Dict[str, float]] = {}
    by_family_a: Dict[str, Dict[str, float]] = {}

    for lin in range(n_lineages):
        s_tasks = stream_instances[lin * per_lin_stream: (lin + 1) * per_lin_stream]
        p_tasks = probe_instances[lin * per_lin_probe: (lin + 1) * per_lin_probe]

        dag_c = S27KnowledgeDAG()
        dag_d = S27KnowledgeDAG()
        dag_e = S27KnowledgeDAG()
        dag_f = build_s27_valid_irrelevant_dag()
        dag_g = S27KnowledgeDAG()
        memo_b: Dict[str, Dict[str, Any]] = {}

        acc_s = {a: {"ops": 0.0, "wall": 0.0, "fa_ops": 0.0, "fa_wall": 0.0, "pos_ok": 0, "pos_n": 0, "neg_fp": 0, "neg_n": 0, "ok_all": 0, "ttd_ops": 0.0, "ttd_n": 0} for a in arms}

        for idx, inst in enumerate(s_tasks):
            raw = strip_metadata(inst)
            rk = _raw_key(raw)

            ra = discover_s27_task(raw, S27KnowledgeDAG(), enable_composition=False, register_updates=False, op_budget=op_budget)
            if rk in memo_b:
                memo_hits_total += 1
                rb = memo_b[rk]
            else:
                rb = discover_s27_task(raw, S27KnowledgeDAG(), enable_composition=False, register_updates=False, op_budget=op_budget)
                memo_b[rk] = rb
            rc = discover_s27_task(raw, dag_c, enable_composition=True, register_updates=(idx < 4), op_budget=op_budget)
            rd = discover_s27_task(raw, dag_d, enable_composition=False, register_updates=True, op_budget=op_budget)
            re = discover_s27_task(raw, dag_e, enable_composition=True, register_updates=True, op_budget=op_budget)
            rf = discover_s27_task(raw, dag_f, enable_composition=True, register_updates=False, op_budget=op_budget)
            rg = discover_s27_task(raw, dag_g, enable_composition=True, uniform_blind_lib_enum=True, register_updates=True, op_budget=op_budget)
            rh = run_fixed_conv_preproc_baseline(raw, op_budget=op_budget)
            ri = run_strong_symbolic_projection_baseline(raw, op_budget=op_budget)

            for aname, res in (
                ("A_PRIMITIVE_ONLY_RESET", ra),
                ("B_EXACT_MEMOIZATION", rb),
                ("C_FROZEN_INITIAL_LIBRARY", rc),
                ("D_CUMULATIVE_NO_COMPOSITION", rd),
                ("E_CUMULATIVE_WITH_COMPOSITION", re),
                ("F_VALID_IRRELEVANT_LIBRARY", rf),
                ("G_CONVENTIONAL_ENUM_SAME_LIB", rg),
                ("H_FIXED_CONV_PREPROC", rh),
                ("I_STRONG_SYMBOLIC_PROJECTION", ri),
            ):
                ev = evaluate_task_outcome_fair(inst.family, res, op_budget=op_budget, wall_penalty=S27_WALL_FAIL_PENALTY_SEC)
                st = acc_s[aname]
                st["ops"] += res["prim_ops"]
                st["wall"] += res["wall_sec"]
                st["fa_ops"] += ev["fa_ops"]
                st["fa_wall"] += ev["fa_wall"]
                if ev["is_neg_control"]:
                    st["neg_n"] += 1
                    if ev["false_positive"]:
                        st["neg_fp"] += 1
                else:
                    st["pos_n"] += 1
                    if ev["correct"]:
                        st["pos_ok"] += 1
                        st["ttd_ops"] += res["prim_ops"]
                        st["ttd_n"] += 1
                if ev["correct"]:
                    st["ok_all"] += 1

            # Per-family breakdown for Arm E vs Arm A
            for fm_map, res_x in ((by_family_e, re), (by_family_a, ra)):
                evx = evaluate_task_outcome_fair(inst.family, res_x, op_budget=op_budget)
                fb = fm_map.setdefault(inst.family, {"n": 0, "ok": 0, "ops": 0.0, "wall": 0.0, "fa_ops": 0.0})
                fb["n"] += 1
                fb["ok"] += 1 if evx["correct"] else 0
                fb["ops"] += res_x["prim_ops"]
                fb["wall"] += res_x["wall_sec"]
                fb["fa_ops"] += evx["fa_ops"]

        for a in arms:
            st = acc_s[a]
            lin_stream[a]["ops"].append(st["ops"])
            lin_stream[a]["wall"].append(st["wall"])
            lin_stream[a]["fa_ops"].append(st["fa_ops"])
            lin_stream[a]["fa_wall"].append(st["fa_wall"])
            lin_stream[a]["pos_succ"].append(st["pos_ok"] / max(1, st["pos_n"]))
            lin_stream[a]["neg_fp"].append(st["neg_fp"] / max(1, st["neg_n"]))
            lin_stream[a]["overall_acc"].append(st["ok_all"] / max(1, per_lin_stream))
            lin_stream[a]["ttd_ops"].append(st["ttd_ops"] / max(1, st["ttd_n"]))

        # Evaluate strictly DISJOINT held-out probes for THIS lineage using CLONED DAGs (F11 zero contamination!)
        e_digest_before = dag_e.digest()
        e_clone = dag_e.clone()
        c_clone = dag_c.clone()
        d_clone = dag_d.clone()
        g_clone = dag_g.clone()

        acc_p = {a: {"ops": 0.0, "wall": 0.0, "fa_ops": 0.0, "fa_wall": 0.0, "pos_ok": 0, "pos_n": 0, "neg_fp": 0, "neg_n": 0, "ok_all": 0} for a in lin_probe}
        for pinst in p_tasks:
            raw_p = strip_metadata(pinst)
            p_res = {
                "A_PRIMITIVE_ONLY_RESET": discover_s27_task(raw_p, S27KnowledgeDAG(), enable_composition=False, register_updates=False, op_budget=op_budget),
                "C_FROZEN_INITIAL_LIBRARY": discover_s27_task(raw_p, c_clone, enable_composition=True, register_updates=False, op_budget=op_budget),
                "D_CUMULATIVE_NO_COMPOSITION": discover_s27_task(raw_p, d_clone, enable_composition=False, register_updates=False, op_budget=op_budget),
                "E_CUMULATIVE_WITH_COMPOSITION": discover_s27_task(raw_p, e_clone, enable_composition=True, register_updates=False, op_budget=op_budget),
                "G_CONVENTIONAL_ENUM_SAME_LIB": discover_s27_task(raw_p, g_clone, enable_composition=True, uniform_blind_lib_enum=True, register_updates=False, op_budget=op_budget),
                "I_STRONG_SYMBOLIC_PROJECTION": run_strong_symbolic_projection_baseline(raw_p, op_budget=op_budget),
            }
            for aname, res in p_res.items():
                ev = evaluate_task_outcome_fair(pinst.family, res, op_budget=op_budget, wall_penalty=S27_WALL_FAIL_PENALTY_SEC)
                st = acc_p[aname]
                st["ops"] += res["prim_ops"]
                st["wall"] += res["wall_sec"]
                st["fa_ops"] += ev["fa_ops"]
                st["fa_wall"] += ev["fa_wall"]
                if ev["is_neg_control"]:
                    st["neg_n"] += 1
                    if ev["false_positive"]:
                        st["neg_fp"] += 1
                else:
                    st["pos_n"] += 1
                    if ev["correct"]:
                        st["pos_ok"] += 1
                if ev["correct"]:
                    st["ok_all"] += 1

        if dag_e.digest() != e_digest_before:
            probe_zero_contam_ok = False

        for a in lin_probe:
            st = acc_p[a]
            lin_probe[a]["ops"].append(st["ops"])
            lin_probe[a]["wall"].append(st["wall"])
            lin_probe[a]["fa_ops"].append(st["fa_ops"])
            lin_probe[a]["fa_wall"].append(st["fa_wall"])
            lin_probe[a]["pos_succ"].append(st["pos_ok"] / max(1, st["pos_n"]))
            lin_probe[a]["neg_fp"].append(st["neg_fp"] / max(1, st["neg_n"]))
            lin_probe[a]["overall_acc"].append(st["ok_all"] / max(1, per_lin_probe))

        dag_stats_e.append({
            "lineage": lin,
            "n_artifacts": len(dag_e.artifacts),
            "n_n2_derived": sum(1 for a in dag_e.artifacts.values() if a.novelty_class == "N2_DERIVED_ABSTRACTION"),
            "n_n3_base": sum(1 for a in dag_e.artifacts.values() if a.novelty_class == "N3_NEW_BASE_SCHEMA"),
            "max_dag_depth": max((a.dag_depth for a in dag_e.artifacts.values()), default=0),
            "n0_dupes_rejected": dag_e.n0_syntactic_dupes_rejected,
            "n1_sem_dupes_rejected": dag_e.n1_semantic_dupes_rejected,
            "bytes": dag_e.total_serialized_bytes(),
        })

    # Statistical contrasts across K = 16 INDEPENDENT lineages + Holm-Bonferroni correction across primary family!
    stream_contrasts_raw = {
        "E_vs_A_reset_fa_ops": paired_perm_ci_explicit(lin_stream["E_CUMULATIVE_WITH_COMPOSITION"]["fa_ops"], lin_stream["A_PRIMITIVE_ONLY_RESET"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261209_2101),
        "E_vs_A_reset_fa_wall": paired_perm_ci_explicit(lin_stream["E_CUMULATIVE_WITH_COMPOSITION"]["fa_wall"], lin_stream["A_PRIMITIVE_ONLY_RESET"]["fa_wall"], lower_is_better=True, n_perm=10000, seed=20261209_2102),
        "E_vs_C_frozen_fa_ops": paired_perm_ci_explicit(lin_stream["E_CUMULATIVE_WITH_COMPOSITION"]["fa_ops"], lin_stream["C_FROZEN_INITIAL_LIBRARY"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261209_2103),
        "E_vs_D_nocomp_fa_ops": paired_perm_ci_explicit(lin_stream["E_CUMULATIVE_WITH_COMPOSITION"]["fa_ops"], lin_stream["D_CUMULATIVE_NO_COMPOSITION"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261209_2104),
        "E_vs_F_irrel_fa_ops": paired_perm_ci_explicit(lin_stream["E_CUMULATIVE_WITH_COMPOSITION"]["fa_ops"], lin_stream["F_VALID_IRRELEVANT_LIBRARY"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261209_2105),
        "E_vs_G_blind_lib_fa_ops": paired_perm_ci_explicit(lin_stream["E_CUMULATIVE_WITH_COMPOSITION"]["fa_ops"], lin_stream["G_CONVENTIONAL_ENUM_SAME_LIB"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261209_2106),
        "E_vs_H_conv_preproc_fa_ops": paired_perm_ci_explicit(lin_stream["E_CUMULATIVE_WITH_COMPOSITION"]["fa_ops"], lin_stream["H_FIXED_CONV_PREPROC"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261209_2107),
        "E_vs_I_strong_dp_fa_ops": paired_perm_ci_explicit(lin_stream["E_CUMULATIVE_WITH_COMPOSITION"]["fa_ops"], lin_stream["I_STRONG_SYMBOLIC_PROJECTION"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261209_2108),
    }
    holm_s = holm_bonferroni([v["p_perm_two_sided"] for v in stream_contrasts_raw.values()])
    for (ck, cv), ph in zip(stream_contrasts_raw.items(), holm_s):
        cv["p_holm"] = round(ph, 6)

    probe_contrasts_raw = {
        "PROBE_E_vs_A_reset_fa_ops": paired_perm_ci_explicit(lin_probe["E_CUMULATIVE_WITH_COMPOSITION"]["fa_ops"], lin_probe["A_PRIMITIVE_ONLY_RESET"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261209_2201),
        "PROBE_E_vs_A_reset_fa_wall": paired_perm_ci_explicit(lin_probe["E_CUMULATIVE_WITH_COMPOSITION"]["fa_wall"], lin_probe["A_PRIMITIVE_ONLY_RESET"]["fa_wall"], lower_is_better=True, n_perm=10000, seed=20261209_2202),
        "PROBE_E_vs_C_frozen_fa_ops": paired_perm_ci_explicit(lin_probe["E_CUMULATIVE_WITH_COMPOSITION"]["fa_ops"], lin_probe["C_FROZEN_INITIAL_LIBRARY"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261209_2203),
        "PROBE_E_vs_C_frozen_fa_wall": paired_perm_ci_explicit(lin_probe["E_CUMULATIVE_WITH_COMPOSITION"]["fa_wall"], lin_probe["C_FROZEN_INITIAL_LIBRARY"]["fa_wall"], lower_is_better=True, n_perm=10000, seed=20261209_2204),
        "PROBE_E_vs_D_nocomp_fa_ops": paired_perm_ci_explicit(lin_probe["E_CUMULATIVE_WITH_COMPOSITION"]["fa_ops"], lin_probe["D_CUMULATIVE_NO_COMPOSITION"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261209_2205),
        "PROBE_E_vs_I_strong_dp_fa_ops": paired_perm_ci_explicit(lin_probe["E_CUMULATIVE_WITH_COMPOSITION"]["fa_ops"], lin_probe["I_STRONG_SYMBOLIC_PROJECTION"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=20261209_2206),
    }
    holm_p = holm_bonferroni([v["p_perm_two_sided"] for v in probe_contrasts_raw.values()])
    for (ck, cv), ph in zip(probe_contrasts_raw.items(), holm_p):
        cv["p_holm"] = round(ph, 6)

    def _agg_summary(d: Dict[str, Dict[str, List[float]]]) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for a, m in d.items():
            out[a] = {
                "mean_prim_ops": round(sum(m["ops"]) / n_lineages, 1),
                "mean_wall_sec": round(sum(m["wall"]) / n_lineages, 5),
                "mean_fa_ops": round(sum(m["fa_ops"]) / n_lineages, 1),
                "mean_fa_wall_sec": round(sum(m["fa_wall"]) / n_lineages, 5),
                "mean_pos_discovery_rate": round(sum(m["pos_succ"]) / n_lineages, 4),
                "mean_neg_false_positive_rate": round(sum(m["neg_fp"]) / n_lineages, 4),
                "mean_overall_accuracy": round(sum(m["overall_acc"]) / n_lineages, 4),
            }
            if "ttd_ops" in m:
                out[a]["mean_ttd_ops"] = round(sum(m["ttd_ops"]) / n_lineages, 1)
        return out

    stream_sum = _agg_summary(lin_stream)
    probe_sum = _agg_summary(lin_probe)

    # Gate: Arm E must have >= Arm A positive discovery rate (no discovery-rate cheating!), 0% neg FP,
    # and statistically significant (p_Holm < 0.05) FA_ops reduction over BOTH Reset A and Frozen C on probes
    # AND over Reset A on natural streams!
    e_s = stream_sum["E_CUMULATIVE_WITH_COMPOSITION"]
    a_s = stream_sum["A_PRIMITIVE_ONLY_RESET"]
    e_p = probe_sum["E_CUMULATIVE_WITH_COMPOSITION"]
    a_p = probe_sum["A_PRIMITIVE_ONLY_RESET"]

    p2_pass = bool(
        probe_zero_contam_ok
        and e_s["mean_neg_false_positive_rate"] == 0.0
        and e_p["mean_neg_false_positive_rate"] == 0.0
        and e_s["mean_pos_discovery_rate"] >= a_s["mean_pos_discovery_rate"] - 1e-6
        and e_p["mean_pos_discovery_rate"] >= a_p["mean_pos_discovery_rate"] - 1e-6
        and stream_contrasts_raw["E_vs_A_reset_fa_ops"]["delta_mean_favorable"] > 0
        and stream_contrasts_raw["E_vs_A_reset_fa_ops"]["p_holm"] < 0.05
        and probe_contrasts_raw["PROBE_E_vs_A_reset_fa_ops"]["delta_mean_favorable"] > 0
        and probe_contrasts_raw["PROBE_E_vs_A_reset_fa_ops"]["p_holm"] < 0.05
        and probe_contrasts_raw["PROBE_E_vs_C_frozen_fa_ops"]["delta_mean_favorable"] > 0
        and probe_contrasts_raw["PROBE_E_vs_C_frozen_fa_ops"]["p_holm"] < 0.05
    )

    # Check if strong independent symbolic DP baseline beats Arm E on stream FA_ops (honest attribution!)
    i_beats_e_stream = stream_contrasts_raw["E_vs_I_strong_dp_fa_ops"]["delta_mean_favorable"] < 0

    return {
        "n_lineages": n_lineages,
        "op_budget_per_task": op_budget,
        "exact_memoization_hits_total": memo_hits_total,
        "probe_zero_contamination_verified": probe_zero_contam_ok,
        "stream_arm_summary": stream_sum,
        "stream_paired_contrasts_K16_holm": stream_contrasts_raw,
        "disjoint_probe_arm_summary": probe_sum,
        "disjoint_probe_paired_contrasts_K16_holm": probe_contrasts_raw,
        "arm_e_dag_summary_across_16_lineages": {
            "mean_artifacts": round(sum(x["n_artifacts"] for x in dag_stats_e) / n_lineages, 2),
            "mean_n2_derived": round(sum(x["n_n2_derived"] for x in dag_stats_e) / n_lineages, 2),
            "mean_n3_base": round(sum(x["n_n3_base"] for x in dag_stats_e) / n_lineages, 2),
            "max_dag_depth_observed": max(x["max_dag_depth"] for x in dag_stats_e),
            "total_n0_dupes_rejected": sum(x["n0_dupes_rejected"] for x in dag_stats_e),
            "total_n1_sem_dupes_rejected": sum(x["n1_sem_dupes_rejected"] for x in dag_stats_e),
            "mean_bytes": round(sum(x["bytes"] for x in dag_stats_e) / n_lineages, 1),
        },
        "per_family_e_vs_a": {
            fam: {
                "n": int(by_family_e[fam]["n"]),
                "E_acc": round(by_family_e[fam]["ok"] / by_family_e[fam]["n"], 4),
                "A_acc": round(by_family_a[fam]["ok"] / by_family_a[fam]["n"], 4),
                "E_mean_fa_ops": round(by_family_e[fam]["fa_ops"] / by_family_e[fam]["n"], 1),
                "A_mean_fa_ops": round(by_family_a[fam]["fa_ops"] / by_family_a[fam]["n"], 1),
            }
            for fam in sorted(by_family_e.keys())
        },
        "strong_symbolic_dp_beats_e_on_stream": i_beats_e_stream,
        "p2_gate_pass": p2_pass,
        "verdict": "VERIFIED_NATURAL_ACCUMULATION" if p2_pass else "HELD",
    }


def run_s27_p2_natural_accumulation(out_path: Path) -> Dict[str, Any]:
    t0 = time.perf_counter()
    suites, mans = build_s27_all_suites()
    res = run_p2_natural_on_suites(
        suites["S27_NAT_STREAM_DEV"],
        suites["S27_NAT_PROBES_DEV"],
        n_lineages=S27_K_LINEAGES,
    )
    receipt = {
        "stage": "SPRINT27_P2_NATURAL_KNOWLEDGE_ACCUMULATION",
        "paid_llm_spend_usd": 0.0,
        "receipt_authentication_status": "DETERMINISTIC_RUN_COMPLETED",
        "scientific_claim_status": res["verdict"],
        "manifests": {
            "S27_NAT_STREAM_DEV": mans["S27_NAT_STREAM_DEV"],
            "S27_NAT_PROBES_DEV": mans["S27_NAT_PROBES_DEV"],
        },
        **res,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


if __name__ == "__main__":
    p = Path("comp_sprint27_natural/receipts/S27_P2_NATURAL_ACCUMULATION_RECEIPT.json")
    r = run_s27_p2_natural_accumulation(p)
    print(f"Saved {p} in {r['elapsed_wall_sec']:.2f}s | verdict={r['verdict']} | gate={r['p2_gate_pass']} | DP_beats_E={r['strong_symbolic_dp_beats_e_on_stream']}")
    print("=== NATURAL STREAM (K=16 x 18 randomly ordered tasks) ===")
    for a, v in r["stream_arm_summary"].items():
        print(f"  {a:30s}: pos={v['mean_pos_discovery_rate']:.4f} negFP={v['mean_neg_false_positive_rate']:.4f} ops={v['mean_prim_ops']:9.1f} fa_ops={v['mean_fa_ops']:9.1f} wall={v['mean_wall_sec']:.4f}s")
    print("=== STREAM CONTRASTS (Holm-corrected, K=16) ===")
    for ck, cv in r["stream_paired_contrasts_K16_holm"].items():
        print(f"  {ck:28s}: {cv['rel_improvement_pct_over_B']:+6.2f}% ({cv['speedup_factor_B_over_A']:.3f}x) CI={cv['rel_ci95_pct_over_B']} p={cv['p_perm_two_sided']:.5f} pH={cv['p_holm']:.5f}")
    print("=== DISJOINT PROBES (K=16 x 8 held-out probes) ===")
    for a, v in r["disjoint_probe_arm_summary"].items():
        print(f"  {a:30s}: pos={v['mean_pos_discovery_rate']:.4f} negFP={v['mean_neg_false_positive_rate']:.4f} ops={v['mean_prim_ops']:9.1f} fa_ops={v['mean_fa_ops']:9.1f} wall={v['mean_wall_sec']:.4f}s")
    for ck, cv in r["disjoint_probe_paired_contrasts_K16_holm"].items():
        print(f"  {ck:30s}: {cv['rel_improvement_pct_over_B']:+6.2f}% ({cv['speedup_factor_B_over_A']:.3f}x) CI={cv['rel_ci95_pct_over_B']} p={cv['p_perm_two_sided']:.5f} pH={cv['p_holm']:.5f}")
    print(f"  DAG summary (16 lineages): {r['arm_e_dag_summary_across_16_lineages']}")
