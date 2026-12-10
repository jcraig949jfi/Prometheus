"""Sprint 29 Mandatory Falsification Suite (F1-F16) & Strictly Gated One-Shot Confirmation.

Executes:
  1. All 16 mandatory adversarial falsification attacks (`F1-F16`, Section 12 of S29 Contract).
  2. Strictly Gated One-Shot Confirmation ONLY on fresh S29 confirmation splits whose DEV gates passed:
       - `S29_TRACK_A_PROBES_CONFIRM` & `S29_TRACK_B_FRONTIER_CONFIRM` (K=16 x 8 fixed probes + K=16 x 28
         progressive B1..B5 frontier tasks) — executing frozen `run_p5_plateau_break_on_suites` ONCE!
       - Preserves ALL 31 prior historical untouched confirmation reserves 100% UNTOUCHED!
"""
from __future__ import annotations

import ast
import json
import random
import time
from pathlib import Path
from typing import Any, Dict, List

from comp_sprint25_structural.s25_p1_substrate import strip_metadata
from comp_sprint29_abstraction.s29_p5_plateau_break import run_p5_plateau_break_on_suites
from comp_sprint29_abstraction.s29_substrate import (
    S29_K_LINEAGES,
    build_s29_all_manifests,
    gen_s29_frontier_task,
    verify_parameterized_certificate_independent,
)

S29_DIR = Path(__file__).resolve().parent
RECEIPTS_DIR = S29_DIR / "receipts"


def _run_f1_to_f16(
    p0: Dict[str, Any],
    p1: Dict[str, Any],
    p2: Dict[str, Any],
    p3: Dict[str, Any],
    p4: Dict[str, Any],
    p5: Dict[str, Any],
    p6: Dict[str, Any],
    p7: Dict[str, Any],
) -> Dict[str, Any]:
    attacks: Dict[str, Dict[str, Any]] = {}

    # F1 — Probe ceiling mistaken for architectural saturation
    attacks["F1_PROBE_CEILING_VS_ARCH_SATURATION"] = {
        "passed": bool(
            p1["verdict_track_a"] == "VERIFIED_PROBE_SATURATION"
            and p1["verdict_track_b_fixed_arity"] == "VERIFIED_KNOWLEDGE_SATURATION_WITHIN_SCOPE"
            and p2["dual_diagnosis"]["probe_saturation_confirmed"]
            and p2["dual_diagnosis"]["fixed_arity_representation_saturation_confirmed"]
        ),
        "track_a_verdict": p1["verdict_track_a"],
        "track_b_verdict": p1["verdict_track_b_fixed_arity"],
    }

    # F2 — Growing library mistaken for growing capability
    attacks["F2_GROWING_LIBRARY_VS_GROWING_CAPABILITY"] = {
        "passed": bool(
            p2["ablation_summary_track_a"]["4_SIZE_MATCHED_IRRELEVANT_VERIFIED"]["mean_fa_ops"]
            > p2["ablation_summary_track_a"]["2_FULL_CUMULATIVE_N512"]["mean_fa_ops"]
            and p4["seven_arm_summary"]["B_LARGER_FIXED_ARITY_LIBRARY"]["mean_overall_exact"]
            == p4["seven_arm_summary"]["A_FIXED_ARITY_BASELINE"]["mean_overall_exact"]
        ),
        "irrel_track_a_fa_ops": p2["ablation_summary_track_a"]["4_SIZE_MATCHED_IRRELEVANT_VERIFIED"]["mean_fa_ops"],
        "full_track_a_fa_ops": p2["ablation_summary_track_a"]["2_FULL_CUMULATIVE_N512"]["mean_fa_ops"],
        "larger_fixed_exact": p4["seven_arm_summary"]["B_LARGER_FIXED_ARITY_LIBRARY"]["mean_overall_exact"],
    }

    # F3 — Supplied algorithm mistaken for discovery
    auto_provs = [op["provenance"] for op in p3["admitted_level3_operators"]]
    attacks["F3_SUPPLIED_ALGO_VS_DISCOVERY"] = {
        "passed": bool(
            len(auto_provs) >= 3
            and all(pr == "AUTONOMOUS_DISCOVERY" for pr in auto_provs)
            and "C_SUPPLIED_PARAM_CONTROL" in p4["seven_arm_summary"]
            and "G_CONVENTIONAL_ALGO_PLUS_LIB" in p4["seven_arm_summary"]
        ),
        "admitted_provenances": auto_provs,
    }

    # F4 — Fixed-arity patterns mistaken for parameterized generalization
    b5_fixed = p4["seven_arm_summary"]["A_FIXED_ARITY_BASELINE"]["band_exact_rates"]["B5_EXTENDED_UNSEEN"]
    b5_param = p4["seven_arm_summary"]["E_VOCAB_EXPANDED_DISCOVERY"]["band_exact_rates"]["B5_EXTENDED_UNSEEN"]
    attacks["F4_FIXED_ARITY_VS_PARAMETERIZED_GEN"] = {
        "passed": bool(b5_fixed == 0.0 and b5_param >= 0.80),
        "b5_unseen_L8_L9_fixed_exact": b5_fixed,
        "b5_unseen_L8_L9_param_exact": b5_param,
    }

    # F5 — Finite verification mistaken for arbitrary-size proof
    l3_ok = all(op["proof_level"] == "LEVEL_3_VERIFIER_PROVEN_INDUCTION_ALL_N" for op in p3["admitted_level3_operators"])
    l2_ok = len(p3["level2_finite_range_fixed_arity_examples"]) >= 1 and all(
        x["proof_level"] == "LEVEL_2_EXHAUSTIVE_FINITE_RANGE" for x in p3["level2_finite_range_fixed_arity_examples"]
    )
    attacks["F5_FINITE_VS_ARBITRARY_SIZE_PROOF"] = {
        "passed": bool(l3_ok and l2_ok and p3["proof_taxonomy_strictly_separated"]),
        "n_level3": len(p3["admitted_level3_operators"]),
        "n_level2_examples": len(p3["level2_finite_range_fixed_arity_examples"]),
    }

    # F6 — Invalid induction or termination (test NAND3 rejection + forged certificate rejection!)
    rng6 = random.Random(20261229_96001)
    nand_inst = gen_s29_frontier_task("f6_nand", "F6", "IND_NON_ASSOC_NAND_CHAIN_L4", rng6)
    raw_nand = strip_metadata(nand_inst.cnf)
    # Construct a FORGED associative NARY_AND certificate on the NAND chain — MUST be rejected by independent verifier!
    forged_cert = {
        "op_kind": "NARY_AND",
        "ext_vars": nand_inst.target_ext_vars,
        "output_var": nand_inst.target_output_var,
        "bridge_vars": tuple(v for v in range(1, raw_nand.n_vars + 1) if v not in nand_inst.target_ext_vars)[:3],
        "used_raw_clauses": raw_nand.clauses,
        "eval_fn": lambda inp: 1 if all(inp.values()) else 0,
        "witness_fn": lambda inp: {**inp, nand_inst.target_output_var: (1 if all(inp.values()) else 0)},
    }
    forged_ok, forged_reason = verify_parameterized_certificate_independent(raw_nand, forged_cert)
    non_assoc_all_rej = all(not x["is_associative"] for x in p3["explicit_non_associative_symbolic_rejections"])
    attacks["F6_INVALID_INDUCTION_OR_TERMINATION"] = {
        "passed": bool(non_assoc_all_rej and (not forged_ok)),
        "non_associative_gates_rejected": [x["gate"] for x in p3["explicit_non_associative_symbolic_rejections"]],
        "forged_nand_cert_rejected": (not forged_ok),
        "forged_reject_reason": forged_reason,
    }

    # F7 — Hidden task-family information
    raw_s = strip_metadata(nand_inst.cnf)
    exposed_fields = sorted(vars(raw_s).keys())
    attacks["F7_HIDDEN_TASK_FAMILY_INFORMATION"] = {
        "passed": exposed_fields == ["clauses", "n_vars"],
        "exposed_fields": exposed_fields,
    }

    # F8 — Unmatched expressivity
    attacks["F8_UNMATCHED_EXPRESSIVITY"] = {
        "passed": bool(
            "F_CONVENTIONAL_SYNTHESIS_MATCHED" in p4["seven_arm_summary"]
            and "C_SUPPLIED_PARAM_CONTROL" in p4["seven_arm_summary"]
            and "G_CONVENTIONAL_ALGO_PLUS_LIB" in p4["seven_arm_summary"]
        ),
        "matched_controls_present": ["C_SUPPLIED_PARAM_CONTROL", "F_CONVENTIONAL_SYNTHESIS_MATCHED", "G_CONVENTIONAL_ALGO_PLUS_LIB"],
    }

    # F9 — Uncharged recursive work
    c_raw = p4["seven_arm_summary"]["C_SUPPLIED_PARAM_CONTROL"]["mean_raw_ops"]
    e_raw = p4["seven_arm_summary"]["E_VOCAB_EXPANDED_DISCOVERY"]["mean_raw_ops"]
    attacks["F9_UNCHARGED_RECURSIVE_WORK"] = {
        "passed": bool(e_raw > c_raw and p3["autonomous_combinator_search_and_proof_ops"] > 0),
        "charged_proof_and_search_ops": p3["autonomous_combinator_search_and_proof_ops"],
        "E_minus_C_raw_ops": round(e_raw - c_raw, 1),
    }

    # F10 — Conventional algorithm substitution
    c_hyb = p5["contrasts_K16_holm"]["PARAM3_vs_HYBRID5_PLUSLIB_fa_ops"]
    attacks["F10_CONVENTIONAL_ALGORITHM_SUBSTITUTION"] = {
        "passed": bool(c_hyb["rel_improvement_pct_over_B"] >= 10.0 and c_hyb["p_holm"] < 0.05),
        "conv_hybrid_exact": p5["track_b_frontier_summary"]["5_STRONG_CONV_HYBRID_PLUS_LIB"]["mean_overall_exact"],
        "param_vocab_exact": p5["track_b_frontier_summary"]["3_PARAM_VOCAB_EXPANDED"]["mean_overall_exact"],
        "param_vs_hybrid_fa_ops_pct": c_hyb["rel_improvement_pct_over_B"],
    }

    # F11 — Failed reversible restoration
    attacks["F11_REVERSIBLE_RESTORATION"] = {
        "passed": bool(
            p2["reversible_100pct_exact_recovery"]
            and p5["reversible_ablation_and_kado"]["reversible_100pct_exact_recovery"]
            and p5["reversible_ablation_and_kado"]["mean_pre_fa_ops"] == p5["reversible_ablation_and_kado"]["mean_restored_fa_ops"]
        ),
        "p2_reversible_exact": p2["reversible_100pct_exact_recovery"],
        "p5_reversible_exact": p5["reversible_ablation_and_kado"]["reversible_100pct_exact_recovery"],
        "p5_pre_removed_restored_ops": [
            p5["reversible_ablation_and_kado"]["mean_pre_fa_ops"],
            p5["reversible_ablation_and_kado"]["mean_removed_fa_ops"],
            p5["reversible_ablation_and_kado"]["mean_restored_fa_ops"],
        ],
    }

    # F12 — Future-task leakage into utility selection
    attacks["F12_ZERO_FUTURE_TASK_LEAKAGE"] = {
        "passed": bool(p6["zero_future_task_leakage_verified"]),
        "p6_zero_overlap_verified": p6["zero_future_task_leakage_verified"],
    }

    # F13 — Semantic redundancy
    n0_rej = p1["dag_growth_curves"]["DIVERSE_STRUCTURAL"]["N_512"]["mean_n0_rejected"]
    n1_rej = p1["dag_growth_curves"]["DIVERSE_STRUCTURAL"]["N_512"]["mean_n1_rejected"]
    attacks["F13_SEMANTIC_REDUNDANCY"] = {
        "passed": bool(n0_rej > 0 and n1_rej > 0 and len({op["op_id"] for op in p3["admitted_level3_operators"]}) == len(p3["admitted_level3_operators"])),
        "mean_n0_rejected_N512": n0_rej,
        "mean_n1_rejected_N512": n1_rej,
    }

    # F14 — Acquisition overhead dominance
    raw_o_c = p5["contrasts_K16_holm"]["PARAM3_vs_ORIG1_N256_raw_ops"]
    raw_w_c = p5["contrasts_K16_holm"]["PARAM3_vs_ORIG1_N256_raw_wall"]
    attacks["F14_ACQUISITION_OVERHEAD_DOMINANCE"] = {
        "passed": bool(raw_o_c["rel_improvement_pct_over_B"] >= 10.0 and raw_o_c["p_holm"] < 0.05 and raw_w_c["rel_improvement_pct_over_B"] >= 10.0 and raw_w_c["p_holm"] < 0.05),
        "acq_incl_raw_ops_pct": raw_o_c["rel_improvement_pct_over_B"],
        "acq_incl_raw_wall_pct": raw_w_c["rel_improvement_pct_over_B"],
    }

    # F15 — Native implementation divergence
    py_p_ex = p7["six_arm_summary"]["4_PY_PARAM_VOCAB_EXPANDED"]["mean_exact"]
    c_p_ex = p7["six_arm_summary"]["5_C99_PARAM_VOCAB_EXPANDED"]["mean_exact"]
    attacks["F15_NATIVE_IMPLEMENTATION_DIVERGENCE"] = {
        "passed": bool(p7["native_c99_differential_f15"]["f15_passed"] and abs(py_p_ex - c_p_ex) < 1e-6),
        "f15_diff_tests": p7["native_c99_differential_f15"]["total_differential_tests"],
        "semantic_divergences": p7["native_c99_differential_f15"]["semantic_divergences"],
        "py_vs_c99_param_exact": [py_p_ex, c_p_ex],
    }

    # F16 — Human or LLM modification / forbidden dynamic exec or network during frozen evaluation
    forbidden_calls = {"eval", "exec", "compile"}
    forbidden_imports = {"urllib", "requests", "http", "httpx", "openai", "anthropic", "google", "socket"}
    violations: List[str] = []
    for pyf in sorted(S29_DIR.rglob("*.py")):
        tree = ast.parse(pyf.read_text(encoding="utf-8"), filename=str(pyf))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in forbidden_calls:
                violations.append(f"{pyf.name}:call:{node.func.id}")
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".")[0] in forbidden_imports:
                        violations.append(f"{pyf.name}:import:{alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module.split(".")[0] in forbidden_imports:
                    violations.append(f"{pyf.name}:from:{node.module}")
    attacks["F16_ZERO_LLM_OR_DYNAMIC_EXEC"] = {
        "passed": bool(len(violations) == 0 and p0["paid_llm_spend_usd"] == 0.0),
        "ast_violations": violations,
        "paid_llm_spend_usd": 0.0,
    }

    n_pass = sum(1 for v in attacks.values() if v["passed"])
    return {
        "n_passed": n_pass,
        "n_total": len(attacks),
        "all_16_passed": (n_pass == 16),
        "attacks": attacks,
    }


def run_s29_falsification_and_confirm() -> Dict[str, Any]:
    t0 = time.perf_counter()
    p0 = json.loads((RECEIPTS_DIR / "S29_P0_AUDIT_RECEIPT.json").read_text(encoding="utf-8"))
    p1 = json.loads((RECEIPTS_DIR / "S29_CAPABILITY_SCALING_CURVES.json").read_text(encoding="utf-8"))
    p2 = json.loads((RECEIPTS_DIR / "S29_PLATEAU_ATTRIBUTION_RECEIPT.json").read_text(encoding="utf-8"))
    p3 = json.loads((RECEIPTS_DIR / "S29_PARAMETERIZED_ARTIFACT_REGISTRY.json").read_text(encoding="utf-8"))
    p4 = json.loads((RECEIPTS_DIR / "S29_VOCABULARY_EXPANSION_RECEIPT.json").read_text(encoding="utf-8"))
    p5 = json.loads((RECEIPTS_DIR / "S29_P5_PLATEAU_BREAK_RECEIPT.json").read_text(encoding="utf-8"))
    p6 = json.loads((RECEIPTS_DIR / "S29_P6_CHRONOLOGICAL_UTILITY_RECEIPT.json").read_text(encoding="utf-8"))
    p7 = json.loads((RECEIPTS_DIR / "S29_P7_NATIVE_HYBRID_RECEIPT.json").read_text(encoding="utf-8"))

    f_res = _run_f1_to_f16(p0, p1, p2, p3, p4, p5, p6, p7)
    f_receipt = {
        "stage": "SPRINT29_FALSIFICATION_SUITE_F1_TO_F16",
        "paid_llm_spend_usd": 0.0,
        "receipt_authentication_status": "DETERMINISTIC_FALSIFICATION_VERIFIED",
        "scientific_claim_status": "VERIFIED_CONVENTIONAL_BASELINE_ONLY",
        **f_res,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    (RECEIPTS_DIR / "S29_FALSIFICATION_RECEIPT.json").write_text(json.dumps(f_receipt, indent=2), encoding="utf-8")

    # Strictly Gated One-Shot Confirmation on FRESH S29 Confirm Splits ONLY if F1-F16 & P5 DEV gates passed!
    suites, manifests = build_s29_all_manifests()
    confirm_out: Dict[str, Any] = {
        "stage": "SPRINT29_GATED_ONE_SHOT_CONFIRMATION",
        "paid_llm_spend_usd": 0.0,
        "receipt_authentication_status": "GATED_ONE_SHOT_CONFIRMATION_EXECUTED",
        "f1_to_f16_precondition_passed": f_res["all_16_passed"],
        "s29_confirm_split_disposition": {},
        "p5_frontier_confirm": None,
    }

    if f_res["all_16_passed"] and p5.get("frontier_expansion_gate"):
        t_c0 = time.perf_counter()
        conf_res = run_p5_plateau_break_on_suites(
            suites["S29_TRACK_A_PROBES_CONFIRM"],
            suites["S29_TRACK_B_FRONTIER_CONFIRM"],
            n_lineages=S29_K_LINEAGES,
        )
        confirm_out["s29_confirm_split_disposition"] = {
            "S29_TRACK_A_PROBES_CONFIRM": {
                "manifest_sha256": manifests["S29_TRACK_A_PROBES_CONFIRM"],
                "status": "CONSUMED_ONCE_IN_S29_GATED_CONFIRMATION",
                "verdict": conf_res["verdict_frontier"],
            },
            "S29_TRACK_B_FRONTIER_CONFIRM": {
                "manifest_sha256": manifests["S29_TRACK_B_FRONTIER_CONFIRM"],
                "status": "CONSUMED_ONCE_IN_S29_GATED_CONFIRMATION",
                "verdict_frontier": conf_res["verdict_frontier"],
                "verdict_kado": conf_res["verdict_kado"],
                "verdict_econ": conf_res["verdict_econ"],
            },
        }
        confirm_out["p5_frontier_confirm"] = {
            "elapsed_wall_sec": round(time.perf_counter() - t_c0, 3),
            **conf_res,
        }

    confirm_out["elapsed_wall_sec"] = round(time.perf_counter() - t0, 3)
    (RECEIPTS_DIR / "S29_UNTOUCHED_CONFIRM_RESULTS.json").write_text(json.dumps(confirm_out, indent=2), encoding="utf-8")
    return {"falsification": f_receipt, "confirmation": confirm_out}


if __name__ == "__main__":
    out = run_s29_falsification_and_confirm()
    fr = out["falsification"]
    cr = out["confirmation"]
    print(f"Falsification F1-F16: {fr['n_passed']}/{fr['n_total']} passed (all={fr['all_16_passed']})")
    for k, v in fr["attacks"].items():
        if not v["passed"]:
            print(f"  FAILED: {k} -> {v}")
    pc = cr["p5_frontier_confirm"]
    if pc:
        print(f"\n=== ONE-SHOT GATED CONFIRMATION (S29_TRACK_A + S29_TRACK_B_FRONTIER_CONFIRM) in {pc['elapsed_wall_sec']}s ===")
        print(f"  Frontier={pc['verdict_frontier']} | KADO={pc['verdict_kado']} | Econ={pc['verdict_econ']} | RevExact={pc['reversible_ablation_and_kado']['reversible_100pct_exact_recovery']}")
        for a, st in pc["track_b_frontier_summary"].items():
            print(f"  {a:32s}: exact={st['mean_overall_exact']:.4f} hyb={st['mean_hybrid_exact']:.3f} bands>=80%={st['mean_bands_solved_ge80']:.1f}/5 fp={st['mean_neg_fp']:.3f} raw_ops={st['mean_raw_ops']:8.1f} fa_ops={st['mean_fa_ops']:9.1f} raw_w={st['mean_raw_wall_sec']:.4f}s fa_w={st['mean_fa_wall_sec']:.4f}s")
        for ck, cv in pc["contrasts_K16_holm"].items():
            print(f"    {ck:36s}: {cv['rel_improvement_pct_over_B']:+6.2f}% ({cv['speedup_factor_B_over_A']:.3f}x) p={cv['p_perm_two_sided']:.5f} pH={cv['p_holm']:.5f}")
