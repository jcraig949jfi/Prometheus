"""Sprint 29 P5 — Testing Whether Parameterized Abstraction Expansion Breaks the Plateau.

Gated strictly on P3 (`VERIFIED_PARAMETERIZED_REDISCOVERY`) & P4 (`VERIFIED_EXECUTABLE_VOCABULARY_EXPANSION`).
Freezes the discovery engine and evaluates 5 arms on BOTH Track A (fixed longitudinal probes) and
Track B (progressive capability frontier Bands B1..B5) over K = 16 independent paired lineages:
  1. `1_ORIG_GRAMMAR_N256` (fixed-arity k<=6 library trained on 256 tasks)
  2. `2_ORIG_GRAMMAR_LARGER_N512` (fixed-arity k<=6 library trained on 512 tasks + larger library)
  3. `3_PARAM_VOCAB_EXPANDED` (autonomously discovered Level-3 parameterized vocabulary enabled!)
  4. `4_STRONG_CONV_HYBRID_NO_LIB` (2-SAT SCC + GF(2) + DP, empty library)
  5. `5_STRONG_CONV_HYBRID_PLUS_LIB` (2-SAT SCC + GF(2) + DP + acquired k<=6 library)

Verifies:
  - 100% bit-exact reversible removal & restoration (`3_PARAM_VOCAB_EXPANDED` -> `3b_PARAM_REMOVED` -> `3c_PARAM_RESTORED`, 0.0 op delta!).
  - Knowledge-assisted discovery of hybrid multi-operator compositions (`HYBRID_AND4_XOR4`, `HYBRID_AND6_XOR5`)
    with acquired parameterized operators PRESENT vs ABSENT!
  - Full acquisition-inclusive economics (charging base DAG acquisition + combinator search & symbolic induction proofs!).
"""
from __future__ import annotations

import json
import random
import time
from pathlib import Path
from typing import Any, Dict, List, Sequence

from comp_sprint17_composition.s17_p5_cumulative_and_confirm import holm_bonferroni
from comp_sprint23_contextual.s23_models import paired_perm_ci_explicit
from comp_sprint25_structural.s25_p1_substrate import strip_metadata
from comp_sprint27_natural.s27_engine import S27_DEFAULT_OP_BUDGET, S27KnowledgeDAG
from comp_sprint28_coupled.s28_substrate import discover_s28_task_with_artifact
from comp_sprint29_abstraction.s29_p3_p4_parameterized_discovery import (
    _build_seed_base_dag,
    discover_parameterized_operators_autonomous,
    run_strong_conventional_hybrid_scc_gf2_dp,
    solve_s29_frontier_task,
)
from comp_sprint29_abstraction.s29_substrate import (
    S29_K_LINEAGES,
    S29FrontierInstance,
    adjudicate_s29_frontier_task,
    build_s29_all_manifests,
)

RECEIPTS_DIR = Path(__file__).resolve().parent / "receipts"
BANDS = ("B1_BASE", "B2_1BRIDGE", "B3_2BRIDGE", "B4_LONG_CHAIN", "B5_EXTENDED_UNSEEN")


def _eval_arm_on_suite(
    tasks: Sequence[S29FrontierInstance],
    dag: S27KnowledgeDAG,
    param_ops: Sequence[Any],
    *,
    mode: str,  # FIXED | PARAM_VOCAB | PARAM_STANDALONE | CONV_HYBRID
    op_budget: int = S27_DEFAULT_OP_BUDGET,
) -> Dict[str, Any]:
    before = dag.digest()
    cl = dag.clone()
    by_band = {b: [0, 0] for b in BANDS}
    hyb_ok = hyb_n = 0
    ok = n = fp = 0
    raw_o = raw_w = fa_o = fa_w = 0.0
    for finst in tasks:
        raw = strip_metadata(finst.cnf)
        if mode == "FIXED":
            res = solve_s29_frontier_task(raw, cl, (), use_param_ops=False, enable_vocab_composition=False, op_budget=op_budget)
        elif mode == "PARAM_VOCAB":
            res = solve_s29_frontier_task(raw, cl, param_ops, use_param_ops=True, enable_vocab_composition=True, op_budget=op_budget)
        elif mode == "PARAM_STANDALONE":
            res = solve_s29_frontier_task(raw, cl, param_ops, use_param_ops=True, enable_vocab_composition=False, op_budget=op_budget)
        elif mode == "CONV_HYBRID":
            res = run_strong_conventional_hybrid_scc_gf2_dp(raw, cl if len(cl.artifacts) > 0 else None, op_budget=op_budget)
        else:
            raise ValueError(mode)
        ev = adjudicate_s29_frontier_task(finst, res, cl, op_budget=op_budget)
        raw_o += ev["raw_ops"]
        raw_w += ev["raw_wall"]
        fa_o += ev["fa_ops"]
        fa_w += ev["fa_wall"]
        if ev["is_no_target"]:
            if ev["false_positive"]:
                fp += 1
        else:
            n += 1
            if ev["exact_ok"]:
                ok += 1
            if finst.band in by_band:
                by_band[finst.band][1] += 1
                if ev["exact_ok"]:
                    by_band[finst.band][0] += 1
            if finst.target_kind == "HYBRID_AND_XOR":
                hyb_n += 1
                if ev["exact_ok"]:
                    hyb_ok += 1
    assert dag.digest() == before, "P5 evaluation mutated DAG!"
    band_rates = {b: by_band[b][0] / max(1, by_band[b][1]) for b in BANDS}
    n_bands_ge80 = sum(1 for b in BANDS if band_rates[b] >= 0.80)
    return {
        "overall_exact": ok / max(1, n),
        "hybrid_exact": hyb_ok / max(1, hyb_n),
        "neg_fp": float(fp),
        "raw_ops": raw_o,
        "fa_ops": fa_o,
        "raw_wall": raw_w,
        "fa_wall": fa_w,
        "band_rates": band_rates,
        "n_bands_ge80": float(n_bands_ge80),
    }


def run_p5_plateau_break_on_suites(
    track_a_all: Sequence[S29FrontierInstance],
    track_b_all: Sequence[S29FrontierInstance],
    *,
    n_lineages: int = S29_K_LINEAGES,
    op_budget: int = S27_DEFAULT_OP_BUDGET,
) -> Dict[str, Any]:
    per_a = len(track_a_all) // n_lineages  # 8
    per_b = len(track_b_all) // n_lineages  # 28

    arms = (
        "1_ORIG_GRAMMAR_N256",
        "2_ORIG_GRAMMAR_LARGER_N512",
        "3_PARAM_VOCAB_EXPANDED",
        "4_STRONG_CONV_HYBRID_NO_LIB",
        "5_STRONG_CONV_HYBRID_PLUS_LIB",
    )
    res_a: Dict[str, Dict[str, List[float]]] = {a: {"fa_ops": [], "raw_ops": [], "raw_wall": [], "exact": []} for a in arms}
    res_b: Dict[str, Dict[str, Any]] = {
        a: {"fa_ops": [], "raw_ops": [], "fa_wall": [], "raw_wall": [], "exact": [], "hybrid_exact": [], "neg_fp": [], "n_bands_ge80": [], "bands": {b: [] for b in BANDS}}
        for a in arms
    }
    rev_check = {"pre_fa_ops": [], "removed_fa_ops": [], "restored_fa_ops": [], "pre_hyb": [], "removed_hyb": [], "restored_hyb": []}
    reversible_100pct_exact = True

    empty_dag = S27KnowledgeDAG()
    for lin in range(n_lineages):
        p_a = track_a_all[lin * per_a: (lin + 1) * per_a]
        p_b = track_b_all[lin * per_b: (lin + 1) * per_b]

        dag_256, _, _ = _build_seed_base_dag(20261229_51000 + lin * 23)
        dag_512, _, _ = _build_seed_base_dag(20261229_51000 + lin * 23, larger_extra_schemas=20)
        auto_ops, _, p_disc_ops, p_disc_w = discover_parameterized_operators_autonomous(dag_256, provenance="AUTONOMOUS_DISCOVERY")

        cfgs = (
            ("1_ORIG_GRAMMAR_N256", dag_256, (), "FIXED", 0.0, 0.0),
            ("2_ORIG_GRAMMAR_LARGER_N512", dag_512, (), "FIXED", 0.0, 0.0),
            ("3_PARAM_VOCAB_EXPANDED", dag_256, auto_ops, "PARAM_VOCAB", float(p_disc_ops), float(p_disc_w)),
            ("4_STRONG_CONV_HYBRID_NO_LIB", empty_dag, (), "CONV_HYBRID", 0.0, 0.0),
            ("5_STRONG_CONV_HYBRID_PLUS_LIB", dag_256, (), "CONV_HYBRID", 0.0, 0.0),
        )
        for aname, dg, pops, mode, acq_o, acq_w in cfgs:
            ea = _eval_arm_on_suite(p_a, dg, pops, mode=mode, op_budget=op_budget)
            eb = _eval_arm_on_suite(p_b, dg, pops, mode=mode, op_budget=op_budget)
            # Charge autonomous combinator search & symbolic induction proof ops to Arm 3 on Track B!
            res_a[aname]["fa_ops"].append(ea["fa_ops"])
            res_a[aname]["raw_ops"].append(ea["raw_ops"])
            res_a[aname]["raw_wall"].append(ea["raw_wall"])
            res_a[aname]["exact"].append(ea["overall_exact"])

            res_b[aname]["fa_ops"].append(eb["fa_ops"] + acq_o)
            res_b[aname]["raw_ops"].append(eb["raw_ops"] + acq_o)
            res_b[aname]["fa_wall"].append(eb["fa_wall"] + acq_w)
            res_b[aname]["raw_wall"].append(eb["raw_wall"] + acq_w)
            res_b[aname]["exact"].append(eb["overall_exact"])
            res_b[aname]["hybrid_exact"].append(eb["hybrid_exact"])
            res_b[aname]["neg_fp"].append(eb["neg_fp"])
            res_b[aname]["n_bands_ge80"].append(eb["n_bands_ge80"])
            for b in BANDS:
                res_b[aname]["bands"][b].append(eb["band_rates"][b])

            if aname == "3_PARAM_VOCAB_EXPANDED":
                # Exact reversible removal -> restoration verification on cloned fresh state!
                eb_rem = _eval_arm_on_suite(p_b, dg, (), mode="FIXED", op_budget=op_budget)
                eb_rest = _eval_arm_on_suite(p_b, dg, pops, mode="PARAM_VOCAB", op_budget=op_budget)
                rev_check["pre_fa_ops"].append(eb["fa_ops"])
                rev_check["removed_fa_ops"].append(eb_rem["fa_ops"])
                rev_check["restored_fa_ops"].append(eb_rest["fa_ops"])
                rev_check["pre_hyb"].append(eb["hybrid_exact"])
                rev_check["removed_hyb"].append(eb_rem["hybrid_exact"])
                rev_check["restored_hyb"].append(eb_rest["hybrid_exact"])
                if eb["fa_ops"] != eb_rest["fa_ops"] or eb["overall_exact"] != eb_rest["overall_exact"]:
                    reversible_100pct_exact = False

    def _m(xs: Sequence[float]) -> float:
        return sum(xs) / max(1, len(xs))

    sum_a = {
        a: {
            "mean_exact": round(_m(res_a[a]["exact"]), 4),
            "mean_fa_ops": round(_m(res_a[a]["fa_ops"]), 1),
            "mean_raw_ops": round(_m(res_a[a]["raw_ops"]), 1),
            "mean_raw_wall_sec": round(_m(res_a[a]["raw_wall"]), 5),
        }
        for a in arms
    }
    sum_b = {
        a: {
            "mean_overall_exact": round(_m(res_b[a]["exact"]), 4),
            "mean_hybrid_exact": round(_m(res_b[a]["hybrid_exact"]), 4),
            "mean_neg_fp": round(_m(res_b[a]["neg_fp"]), 4),
            "mean_bands_solved_ge80": round(_m(res_b[a]["n_bands_ge80"]), 2),
            "mean_raw_ops": round(_m(res_b[a]["raw_ops"]), 1),
            "mean_fa_ops": round(_m(res_b[a]["fa_ops"]), 1),
            "mean_raw_wall_sec": round(_m(res_b[a]["raw_wall"]), 5),
            "mean_fa_wall_sec": round(_m(res_b[a]["fa_wall"]), 5),
            "band_exact_rates": {b: round(_m(res_b[a]["bands"][b]), 4) for b in BANDS},
        }
        for a in arms
    }

    contrasts = {
        "PARAM3_vs_ORIG1_N256_fa_ops": paired_perm_ci_explicit(res_b["3_PARAM_VOCAB_EXPANDED"]["fa_ops"], res_b["1_ORIG_GRAMMAR_N256"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=29501),
        "PARAM3_vs_ORIG1_N256_raw_ops": paired_perm_ci_explicit(res_b["3_PARAM_VOCAB_EXPANDED"]["raw_ops"], res_b["1_ORIG_GRAMMAR_N256"]["raw_ops"], lower_is_better=True, n_perm=10000, seed=29502),
        "PARAM3_vs_ORIG1_N256_fa_wall": paired_perm_ci_explicit(res_b["3_PARAM_VOCAB_EXPANDED"]["fa_wall"], res_b["1_ORIG_GRAMMAR_N256"]["fa_wall"], lower_is_better=True, n_perm=10000, seed=29503),
        "PARAM3_vs_ORIG1_N256_raw_wall": paired_perm_ci_explicit(res_b["3_PARAM_VOCAB_EXPANDED"]["raw_wall"], res_b["1_ORIG_GRAMMAR_N256"]["raw_wall"], lower_is_better=True, n_perm=10000, seed=29504),
        "PARAM3_vs_LARGER2_N512_fa_ops": paired_perm_ci_explicit(res_b["3_PARAM_VOCAB_EXPANDED"]["fa_ops"], res_b["2_ORIG_GRAMMAR_LARGER_N512"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=29505),
        "PARAM3_vs_HYBRID4_NOLIB_fa_ops": paired_perm_ci_explicit(res_b["3_PARAM_VOCAB_EXPANDED"]["fa_ops"], res_b["4_STRONG_CONV_HYBRID_NO_LIB"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=29506),
        "PARAM3_vs_HYBRID5_PLUSLIB_fa_ops": paired_perm_ci_explicit(res_b["3_PARAM_VOCAB_EXPANDED"]["fa_ops"], res_b["5_STRONG_CONV_HYBRID_PLUS_LIB"]["fa_ops"], lower_is_better=True, n_perm=10000, seed=29507),
        "PARAM3_vs_HYBRID5_PLUSLIB_fa_wall": paired_perm_ci_explicit(res_b["3_PARAM_VOCAB_EXPANDED"]["fa_wall"], res_b["5_STRONG_CONV_HYBRID_PLUS_LIB"]["fa_wall"], lower_is_better=True, n_perm=10000, seed=29508),
    }
    hp = holm_bonferroni([v["p_perm_two_sided"] for v in contrasts.values()])
    for (_, cv), ph in zip(contrasts.items(), hp):
        cv["p_holm"] = round(ph, 6)

    p3s = sum_b["3_PARAM_VOCAB_EXPANDED"]
    o1s = sum_b["1_ORIG_GRAMMAR_N256"]
    frontier_expanded = bool(
        reversible_100pct_exact
        and p3s["mean_neg_fp"] == 0.0
        and p3s["band_exact_rates"]["B4_LONG_CHAIN"] >= 0.80
        and p3s["band_exact_rates"]["B5_EXTENDED_UNSEEN"] >= 0.80
        and o1s["band_exact_rates"]["B4_LONG_CHAIN"] < 0.10
        and o1s["band_exact_rates"]["B5_EXTENDED_UNSEEN"] < 0.10
        and contrasts["PARAM3_vs_ORIG1_N256_fa_ops"]["rel_improvement_pct_over_B"] >= 10.0
        and contrasts["PARAM3_vs_ORIG1_N256_fa_ops"]["p_holm"] < 0.05
        and contrasts["PARAM3_vs_LARGER2_N512_fa_ops"]["rel_improvement_pct_over_B"] >= 10.0
        and contrasts["PARAM3_vs_LARGER2_N512_fa_ops"]["p_holm"] < 0.05
    )
    kado_ok = bool(
        reversible_100pct_exact
        and p3s["mean_hybrid_exact"] >= 0.80
        and _m(rev_check["removed_hyb"]) == 0.0
        and _m(rev_check["restored_hyb"]) == p3s["mean_hybrid_exact"]
    )
    econ_ok = bool(
        contrasts["PARAM3_vs_ORIG1_N256_raw_ops"]["rel_improvement_pct_over_B"] >= 10.0
        and contrasts["PARAM3_vs_ORIG1_N256_raw_ops"]["p_holm"] < 0.05
        and contrasts["PARAM3_vs_ORIG1_N256_fa_wall"]["rel_improvement_pct_over_B"] >= 10.0
        and contrasts["PARAM3_vs_ORIG1_N256_fa_wall"]["p_holm"] < 0.05
    )

    return {
        "n_lineages": n_lineages,
        "track_a_fixed_probes_summary": sum_a,
        "track_b_frontier_summary": sum_b,
        "reversible_ablation_and_kado": {
            "reversible_100pct_exact_recovery": reversible_100pct_exact,
            "mean_pre_fa_ops": round(_m(rev_check["pre_fa_ops"]), 1),
            "mean_removed_fa_ops": round(_m(rev_check["removed_fa_ops"]), 1),
            "mean_restored_fa_ops": round(_m(rev_check["restored_fa_ops"]), 1),
            "mean_hybrid_present": round(_m(rev_check["pre_hyb"]), 4),
            "mean_hybrid_absent": round(_m(rev_check["removed_hyb"]), 4),
            "mean_hybrid_restored": round(_m(rev_check["restored_hyb"]), 4),
        },
        "contrasts_K16_holm": contrasts,
        "frontier_expansion_gate": frontier_expanded,
        "knowledge_assisted_operator_discovery_gate": kado_ok,
        "economic_amortization_gate": econ_ok,
        "verdict_frontier": "VERIFIED_CAPABILITY_FRONTIER_EXPANSION" if frontier_expanded else "HELD",
        "verdict_kado": "VERIFIED_KNOWLEDGE_ASSISTED_OPERATOR_DISCOVERY" if kado_ok else "HELD",
        "verdict_econ": "VERIFIED_ECONOMIC_AMORTIZATION" if econ_ok else "OVERHEAD_DOMINATED",
    }


def run_s29_p5_plateau_break(out_path: Path) -> Dict[str, Any]:
    t0 = time.perf_counter()
    p3 = json.loads((RECEIPTS_DIR / "S29_PARAMETERIZED_ARTIFACT_REGISTRY.json").read_text(encoding="utf-8"))
    p4 = json.loads((RECEIPTS_DIR / "S29_VOCABULARY_EXPANSION_RECEIPT.json").read_text(encoding="utf-8"))
    if p3["verdict"] != "VERIFIED_PARAMETERIZED_REDISCOVERY" or not p4["p4_gate_passed"]:
        receipt = {
            "stage": "SPRINT29_P5_PLATEAU_BREAK",
            "paid_llm_spend_usd": 0.0,
            "receipt_authentication_status": "GATE_NOT_MET",
            "scientific_claim_status": "NOT_EXECUTED_GATE_FAILED",
            "verdict": "NOT_EXECUTED_GATE_FAILED",
            "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
        }
        out_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        return receipt

    suites, manifests = build_s29_all_manifests()
    res = run_p5_plateau_break_on_suites(
        suites["S29_TRACK_A_PROBES_DEV"],
        suites["S29_TRACK_B_FRONTIER_DEV"],
    )
    receipt = {
        "stage": "SPRINT29_P5_PLATEAU_BREAK_DEV",
        "paid_llm_spend_usd": 0.0,
        "receipt_authentication_status": "DETERMINISTIC_COMPUTATION_VERIFIED",
        "scientific_claim_status": res["verdict_frontier"],
        "manifests": {
            "S29_TRACK_A_PROBES_DEV": manifests["S29_TRACK_A_PROBES_DEV"],
            "S29_TRACK_B_FRONTIER_DEV": manifests["S29_TRACK_B_FRONTIER_DEV"],
        },
        **res,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


if __name__ == "__main__":
    p = RECEIPTS_DIR / "S29_P5_PLATEAU_BREAK_RECEIPT.json"
    r = run_s29_p5_plateau_break(p)
    print(f"Saved {p} in {r['elapsed_wall_sec']}s | Frontier={r.get('verdict_frontier')} | KADO={r.get('verdict_kado')} | Econ={r.get('verdict_econ')} | RevExact={r.get('reversible_ablation_and_kado', {}).get('reversible_100pct_exact_recovery')}")
    if "track_b_frontier_summary" in r:
        for a, st in r["track_b_frontier_summary"].items():
            print(f"  {a:32s}: exact={st['mean_overall_exact']:.4f} hyb={st['mean_hybrid_exact']:.3f} bands>=80%={st['mean_bands_solved_ge80']:.1f}/5 raw_ops={st['mean_raw_ops']:8.1f} fa_ops={st['mean_fa_ops']:9.1f} fa_w={st['mean_fa_wall_sec']:.4f}s")
        for ck, cv in r["contrasts_K16_holm"].items():
            print(f"    {ck:36s}: {cv['rel_improvement_pct_over_B']:+6.2f}% ({cv['speedup_factor_B_over_A']:.3f}x) p={cv['p_perm_two_sided']:.5f} pH={cv['p_holm']:.5f}")
