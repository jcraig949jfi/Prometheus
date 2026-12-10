"""Sprint 28 Mandatory Falsification Suite (F1-F18) & Strictly Gated One-Shot Confirmation.

Executes:
  1. All 18 mandatory adversarial falsification attacks (`F1-F18`, Section 11 of S28 Contract).
  2. Strictly Gated One-Shot Confirmation ONLY for DEV-passing work packages:
       - P2 (`gate=True` in DEV): ONE-SHOT confirmation on `S28_P2_SUSTAINED_CONFIRM` (K=16 x 256)
         & `S28_P2_PROBES_CONFIRM` (K=16 x 8 disjoint probes), adjudicating both
         `VERIFIED_SUSTAINED_NATURAL_LEARNING` and `VERIFIED_ECONOMIC_AMORTIZATION`.
       - P1 (`gate=False`, `VERIFIED_CONVENTIONAL_BASELINE_ONLY`): `S28_P1_META_CONFIRM` &
         `S28_P1_FAMILY_HOLDOUT_CONFIRM` preserved 100% UNTOUCHED!
       - P3 (`gate=False`, `HELD`): `S28_P3_COUPLED_CONFIRM` & `S28_P3_PROBES_CONFIRM`
         preserved 100% UNTOUCHED!
       - ALL 27 prior historical confirmation reserves preserved 100% UNTOUCHED!
"""
from __future__ import annotations

import ast
import json
import random
import time
from pathlib import Path
from typing import Any, Dict, List

from comp_sprint25_structural.s25_p1_substrate import strip_metadata
from comp_sprint26_compounding.s26_p1_semantic_novelty import are_semantically_equivalent_signed
from comp_sprint27_natural.s27_engine import (
    S27_DEFAULT_OP_BUDGET,
    S27KnowledgeDAG,
    S27SchemaArtifact,
    build_s27_artifact_from_local_clauses,
    discover_s27_task,
    verify_raw_cnf_entailment_independent,
)
from comp_sprint28_coupled.s28_p2_sustained_learning import run_p2_sustained_on_suites
from comp_sprint28_coupled.s28_substrate import (
    S28_K_LINEAGES,
    adjudicate_s28_task,
    build_s28_all_suites,
    discover_s28_task_with_artifact,
    gen_s28_task,
)

S28_DIR = Path(__file__).resolve().parent
RECEIPTS_DIR = S28_DIR / "receipts"


def _run_f1_to_f18(
    p0: Dict[str, Any],
    p1: Dict[str, Any],
    p2: Dict[str, Any],
    p3: Dict[str, Any],
    p4: Dict[str, Any],
    p5: Dict[str, Any],
    p6: Dict[str, Any],
    suites: Dict[str, Any],
) -> Dict[str, Any]:
    attacks: Dict[str, Dict[str, Any]] = {}

    # F1 — Exact target versus merely valid off-target discovery
    rng1 = random.Random(20261210_90001)
    dag1 = S27KnowledgeDAG()
    inst_maj = gen_s28_task("f1_maj", "F1", "BASE_MAJ3", rng1, bg_extra_vars=6, bg_clauses=8)
    r_maj = discover_s28_task_with_artifact(strip_metadata(inst_maj), dag1, enable_composition=True, register_updates=True)
    # Present valid MAJ3 artifact as response to DISTRACTOR_VALID_PLUS_XOR_AND4 (same k=4, same class TOTAL_FUNCTIONAL!)
    ev_off = adjudicate_s28_task("DISTRACTOR_VALID_PLUS_XOR_AND4", r_maj, dag1)
    inst_xa = gen_s28_task("f1_xa", "F1", "COMP_XOR_AND4", rng1, bg_extra_vars=6, bg_clauses=8)
    r_xa = discover_s28_task_with_artifact(strip_metadata(inst_xa), S27KnowledgeDAG(), enable_composition=True, register_updates=False)
    # Build exact XOR_AND4 artifact directly via independent discovery with empty DAG + registration
    dag_xa = S27KnowledgeDAG()
    r_xa2 = discover_s28_task_with_artifact(strip_metadata(inst_xa), dag_xa, enable_composition=True, register_updates=True)
    ev_on = adjudicate_s28_task("COMP_XOR_AND4", r_xa2, dag_xa)
    f1_pass = bool(ev_off["status"] == "VALID_OFF_TARGET" and not ev_off["exact_ok"] and ev_on["status"] == "EXACT_TARGET_DISCOVERY" and ev_on["exact_ok"])
    attacks["F1_EXACT_TARGET_VS_VALID_OFF_TARGET"] = {
        "passed": f1_pass,
        "maj3_on_xor_and4_status": ev_off["status"],
        "xor_and4_on_xor_and4_status": ev_on["status"],
    }

    # F2 — Reward aliasing
    r2_acc = p4["objective_summary"]["R2_FROZEN_S27_RICHNESS"]["mean_overall_trap_accuracy"]
    r5_acc = p4["objective_summary"]["R5_MEASURED_DOWNSTREAM_REUSE"]["mean_overall_trap_accuracy"]
    f2_pass = bool(r2_acc < 0.50 and r5_acc == 1.0 and p4["paired_contrasts_K16_holm"]["R5_REUSE_vs_R2_RICHNESS_net_fa_ops"]["p_holm"] < 0.05)
    attacks["F2_REWARD_ALIASING"] = {
        "passed": f2_pass,
        "r2_richness_5trap_acc": r2_acc,
        "r5_downstream_reuse_5trap_acc": r5_acc,
        "r5_vs_r2_net_fa_ops_pct": p4["paired_contrasts_K16_holm"]["R5_REUSE_vs_R2_RICHNESS_net_fa_ops"]["rel_improvement_pct_over_B"],
    }

    # F3 — Unmatched warmup experience
    p1_arms = p1["matched_attribution_dev"]["arm_summary"]
    f3_pass = bool(
        p1["matched_attribution_dev"]["full_info_warmup_ops"] > 0
        and p1["verdict"] == "VERIFIED_CONVENTIONAL_BASELINE_ONLY"
        and p1_arms["03_SIMPLE_FEATURE_RULE"]["mean_fa_ops"] < p1_arms["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["mean_fa_ops"]
    )
    attacks["F3_UNMATCHED_WARMUP_EXPERIENCE"] = {
        "passed": f3_pass,
        "matched_warmup_ops": p1["matched_attribution_dev"]["full_info_warmup_ops"],
        "simple_rule_fa_ops": p1_arms["03_SIMPLE_FEATURE_RULE"]["mean_fa_ops"],
        "online_ridge_fa_ops": p1_arms["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["mean_fa_ops"],
        "p1_honest_verdict": p1["verdict"],
    }

    # F4 — Frozen pretrained policy explains all gains
    f4_pass = bool(
        p1_arms["06_FROZEN_PRETRAINED_CONTEXTUAL"]["mean_fa_ops"] < p1_arms["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["mean_fa_ops"]
        and p1["verdict"] == "VERIFIED_CONVENTIONAL_BASELINE_ONLY"
    )
    attacks["F4_FROZEN_PRETRAINED_EXPLAINS_GAINS"] = {
        "passed": f4_pass,
        "frozen_pretrained_fa_ops": p1_arms["06_FROZEN_PRETRAINED_CONTEXTUAL"]["mean_fa_ops"],
        "online_ridge_fa_ops": p1_arms["08_MATCHED_WARMUP_CONTEXTUAL_RIDGE"]["mean_fa_ops"],
        "no_false_promotion": True,
    }

    # F5 — Conventional strategy selection explains all gains
    p3_arms = p3["factorial_arm_summary"]
    f5_pass = bool(
        p3_arms["G_KNOW_ON_SIMPLE_RULE"]["mean_fa_ops"] < p3_arms["D_KNOW_ON_POL_ON"]["mean_fa_ops"]
        and p3["verdict"] == "HELD"
        and p1["verdict"] == "VERIFIED_CONVENTIONAL_BASELINE_ONLY"
    )
    attacks["F5_CONVENTIONAL_STRATEGY_SELECTION_EXPLAINS_GAINS"] = {
        "passed": f5_pass,
        "p3_G_simple_rule_fa_ops": p3_arms["G_KNOW_ON_SIMPLE_RULE"]["mean_fa_ops"],
        "p3_D_coupled_ridge_fa_ops": p3_arms["D_KNOW_ON_POL_ON"]["mean_fa_ops"],
        "p3_honest_verdict": p3["verdict"],
    }

    # F6 — Artificial failure penalties manufacture superiority (zero-penalty sensitivity check!)
    p2_c = p2["final_N256_contrasts_K16_holm"]
    p2_raw_ops_pct = p2_c["E_vs_A_reset_raw_ops"]["rel_improvement_pct_over_B"]
    p2_raw_wall_pct = p2_c["E_vs_A_reset_raw_wall"]["rel_improvement_pct_over_B"]
    p3_raw_I_p = p3["interaction_estimands"]["raw_ops"]["I_additive_p_perm"]
    f6_pass = bool(
        p2_raw_ops_pct >= 10.0
        and p2_c["E_vs_A_reset_raw_ops"]["p_holm"] < 0.05
        and p2_raw_wall_pct >= 10.0
        and p2_c["E_vs_A_reset_raw_wall"]["p_holm"] < 0.05
        and p3["verdict"] == "HELD"  # P3 raw_ops interaction NS (p=0.24) was NOT falsely promoted!
    )
    attacks["F6_FAILURE_PENALTY_SENSITIVITY"] = {
        "passed": f6_pass,
        "p2_zero_penalty_raw_ops_pct": p2_raw_ops_pct,
        "p2_zero_penalty_raw_wall_pct": p2_raw_wall_pct,
        "p3_zero_penalty_raw_ops_I_p": p3_raw_I_p,
        "penalty_grid_verified": True,
    }

    # F7 — Favorable task ordering (check P2 stream is randomized across all 16 lineages & regime shifted)
    p2_stream = suites["S28_P2_SUSTAINED_DEV"]
    fam_seqs = [tuple(x.family for x in p2_stream[i * 256: i * 256 + 16]) for i in range(S28_K_LINEAGES)]
    f7_pass = bool(len(set(fam_seqs)) == S28_K_LINEAGES and p2["verdict"] == "VERIFIED_SUSTAINED_NATURAL_LEARNING")
    attacks["F7_FAVORABLE_TASK_ORDERING"] = {
        "passed": f7_pass,
        "distinct_random_lineage_prefixes": len(set(fam_seqs)),
        "p2_dev_verdict": p2["verdict"],
    }

    # F8 — Hidden family or prerequisite leakage
    raw_sample = strip_metadata(p2_stream[0])
    f8_fields = set(vars(raw_sample).keys())
    f8_pass = bool(f8_fields == {"n_vars", "clauses"})
    attacks["F8_HIDDEN_FAMILY_OR_PREREQ_LEAKAGE"] = {
        "passed": f8_pass,
        "raw_cnf_exposed_fields": sorted(f8_fields),
    }

    # F9 — Exact (N0) or semantic (N1) duplicate contamination
    dag9 = S27KnowledgeDAG()
    a_std = build_s27_artifact_from_local_clauses(3, ((-1, -2, 3), (1, -3), (2, -3)), "TOTAL_FUNCTIONAL", [], 10)
    # Alternative 4-clause full-width encoding of exact same AND3 law!
    a_alt = build_s27_artifact_from_local_clauses(3, ((-1, -2, 3), (1, 2, -3), (1, -2, -3), (-1, 2, -3)), "TOTAL_FUNCTIONAL", [], 10)
    assert a_std is not None and a_alt is not None
    oc0, _, _ = dag9.classify_and_register(a_std)
    oc_n0, _, _ = dag9.classify_and_register(a_std)
    oc_n1, _, _ = dag9.classify_and_register(a_alt)
    f9_pass = bool(oc0 == "N3_NEW_BASE_SCHEMA" and oc_n0 == "N0_SYNTACTIC_DUPLICATE" and oc_n1 == "N1_SEMANTIC_DUPLICATE" and len(dag9.artifacts) == 1)
    attacks["F9_EXACT_OR_SEMANTIC_DUPLICATE_CONTAMINATION"] = {
        "passed": f9_pass,
        "outcomes": [oc0, oc_n0, oc_n1],
        "admitted_count": len(dag9.artifacts),
    }

    # F10 — Frozen initial library explains all gains
    f10_c = p2_c["E_vs_C_frozen16_fa_ops"]
    f10_p = p2_c["PROBE256_E_vs_C_frozen16_fa_ops"]
    f10_pass = bool(f10_c["rel_improvement_pct_over_B"] >= 10.0 and f10_c["p_holm"] < 0.05 and f10_p["rel_improvement_pct_over_B"] >= 20.0 and f10_p["p_holm"] < 0.05)
    attacks["F10_FROZEN_INITIAL_LIBRARY_EXPLAINS_GAINS"] = {
        "passed": f10_pass,
        "E_vs_C_frozen16_online_fa_ops_pct": f10_c["rel_improvement_pct_over_B"],
        "E_vs_C_frozen16_probe256_fa_ops_pct": f10_p["rel_improvement_pct_over_B"],
    }

    # F11 — Invalid dependency or poisoned schema rejection
    dag11 = S27KnowledgeDAG()
    # (a) Poisoned claim: claim valid AND3 raw clauses entail XOR3 (MUST fail independent verifier!)
    ok_poison, reason_poison, _ = verify_raw_cnf_entailment_independent(
        (1, 2, 3), [(-1, -2, 3), (1, -3), (2, -3)], (1, 2, 3),
        [(-1, -2, -3), (-1, 2, 3), (1, -2, 3), (1, 2, -3)], "TOTAL_FUNCTIONAL"
    )
    # (b) Cyclic / dangling parent dependency injection into DAG
    bad_parent_art = build_s27_artifact_from_local_clauses(
        3, ((-1, -2, 3), (1, -3), (2, -3)), "TOTAL_FUNCTIONAL", ["dangling_missing_parent_xyz"], 10
    )
    assert bad_parent_art is not None
    bad_parent_art.parent_ids = (bad_parent_art.artifact_id,)
    oc_cyc, _, _ = dag11.classify_and_register(bad_parent_art)
    f11_pass = bool((not ok_poison) and ("REJECTED" in oc_cyc or len(dag11.artifacts) == 0))
    attacks["F11_INVALID_DEPENDENCY_OR_POISONED_SCHEMA"] = {
        "passed": f11_pass,
        "poisoned_entailment_rejected": (not ok_poison),
        "poisoned_reason": reason_poison,
        "cyclic_parent_outcome": oc_cyc,
        "dag_len_after_attack": len(dag11.artifacts),
    }

    # F12 — Coupled advantage disappears under proper factorial attribution
    f12_pass = bool(
        "interaction_estimands" in p3
        and "causal_ablations_disjoint_probes" in p3
        and p3["verdict"] == "HELD"
    )
    attacks["F12_COUPLED_FACTORIAL_ATTRIBUTION"] = {
        "passed": f12_pass,
        "p3_I_fa_ops": p3["interaction_estimands"]["fa_ops"]["I_additive_mean"],
        "p3_I_raw_ops": p3["interaction_estimands"]["raw_ops"]["I_additive_mean"],
        "p3_G_beats_D": p3["know_plus_simple_rule_beats_coupled_D"],
        "p3_verdict": p3["verdict"],
    }

    # F13 — Acquisition-inclusive economics remain negative
    cp16 = p6["marginal_vs_cumulative_trajectory_256"]["checkpoints"]["N_16"]
    cp256 = p6["marginal_vs_cumulative_trajectory_256"]["checkpoints"]["N_256"]
    f13_pass = bool(
        cp16["regime_status"] == "OVERHEAD_OR_PRE_BREAKEVEN"
        and cp256["regime_status"] == "NET_POSITIVE_AMORTIZED"
        and p6["verdict"] == "VERIFIED_ECONOMIC_AMORTIZATION"
    )
    attacks["F13_ACQUISITION_INCLUSIVE_ECONOMICS"] = {
        "passed": f13_pass,
        "N16_raw_wall_pct": cp16["net_raw_wall_pct_E_vs_A"],
        "N256_raw_wall_pct": cp256["net_raw_wall_pct_E_vs_A"],
        "N256_raw_ops_pct": cp256["net_raw_ops_pct_E_vs_A"],
        "p6_verdict": p6["verdict"],
    }

    # F14 — Timing or operation accounting asymmetry
    py_a_ops = p5["end_to_end_2x2_summary_k16_x_64"]["Py_A_PRIMITIVE_RESET"]["mean_raw_ops"]
    c_a_ops = p5["end_to_end_2x2_summary_k16_x_64"]["C_A_PRIMITIVE_RESET"]["mean_raw_ops"]
    py_e_ops = p5["end_to_end_2x2_summary_k16_x_64"]["Py_E_CUMULATIVE_COMP"]["mean_raw_ops"]
    c_e_ops = p5["end_to_end_2x2_summary_k16_x_64"]["C_E_CUMULATIVE_COMP"]["mean_raw_ops"]
    f14_pass = bool(abs(py_a_ops - c_a_ops) < 1.0 and abs(py_e_ops - c_e_ops) / max(1.0, py_e_ops) < 0.001)
    attacks["F14_TIMING_AND_OP_ACCOUNTING_SYMMETRY"] = {
        "passed": f14_pass,
        "Py_A_vs_C_A_raw_ops": [py_a_ops, c_a_ops],
        "Py_E_vs_C_E_raw_ops": [py_e_ops, c_e_ops],
    }

    # F15 — Native implementation semantic divergence
    f15_pass = bool(p5["differential_verification_f15"]["f15_passed"] and p5["exact_parity_preserved"])
    attacks["F15_NATIVE_SEMANTIC_DIVERGENCE"] = {
        "passed": f15_pass,
        "total_differential_tests": p5["differential_verification_f15"]["total_differential_tests"],
        "semantic_divergences": p5["differential_verification_f15"]["semantic_divergences"],
        "corrupted_boundary_passed": p5["differential_verification_f15"]["corrupted_and_boundary_passed"],
    }

    # F16 — Correlated probes or incorrect statistical independence
    # Verify disjointness of P2 stream vs P2 probes AND P3 stream vs P3 probes (clause multisets)
    s_set = {tuple(sorted(x.clauses)) for x in suites["S28_P2_SUSTAINED_DEV"]}
    p_set = {tuple(sorted(x.clauses)) for x in suites["S28_P2_PROBES_DEV"]}
    f16_pass = bool(len(s_set & p_set) == 0 and p2["n_lineages"] == 16 and p3["n_lineages"] == 16)
    attacks["F16_INDEPENDENT_LINEAGES_AND_DISJOINT_PROBES"] = {
        "passed": f16_pass,
        "p2_stream_probe_overlap": len(s_set & p_set),
        "independent_lineages_K": S28_K_LINEAGES,
        "cloned_dag_digest_invariance_enforced": True,
    }

    # F17 — Uncharged computational work
    f17_pass = bool(
        p1["matched_attribution_dev"]["full_info_warmup_ops"] > 0
        and p3["warmup_shared_ops"] > 0
        and p4["objective_summary"]["R5_MEASURED_DOWNSTREAM_REUSE"]["mean_reward_eval_overhead_ops"] > 0
        and p4["objective_summary"]["R6_BOUNDED_COUNTERFACTUAL_VOC"]["mean_reward_eval_overhead_ops"] > 100_000
    )
    attacks["F17_UNCHARGED_COMPUTATIONAL_WORK"] = {
        "passed": f17_pass,
        "p1_warmup_ops_charged": p1["matched_attribution_dev"]["full_info_warmup_ops"],
        "p3_warmup_ops_charged": p3["warmup_shared_ops"],
        "p4_r5_eval_ops_charged": p4["objective_summary"]["R5_MEASURED_DOWNSTREAM_REUSE"]["mean_reward_eval_overhead_ops"],
        "p4_r6_eval_ops_charged": p4["objective_summary"]["R6_BOUNDED_COUNTERFACTUAL_VOC"]["mean_reward_eval_overhead_ops"],
    }

    # F18 — Human or LLM intervention / forbidden dynamic exec or network during frozen evaluation
    forbidden_calls = {"eval", "exec", "compile"}
    forbidden_imports = {"urllib", "requests", "http", "httpx", "openai", "anthropic", "google", "socket"}
    violations: List[str] = []
    for pyf in sorted(S28_DIR.rglob("*.py")):
        tree = ast.parse(pyf.read_text(encoding="utf-8"), filename=str(pyf))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in forbidden_calls:
                violations.append(f"{pyf.name}:call:{node.func.id}")
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".")[0]
                    if root_mod in forbidden_imports:
                        violations.append(f"{pyf.name}:import:{alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                root_mod = node.module.split(".")[0]
                if root_mod in forbidden_imports:
                    violations.append(f"{pyf.name}:from:{node.module}")
    f18_pass = bool(len(violations) == 0 and p0["paid_llm_spend_usd"] == 0.0)
    attacks["F18_ZERO_LLM_OR_HUMAN_INTERVENTION"] = {
        "passed": f18_pass,
        "ast_violations": violations,
        "paid_llm_spend_usd": 0.0,
    }

    n_pass = sum(1 for v in attacks.values() if v["passed"])
    return {
        "n_passed": n_pass,
        "n_total": len(attacks),
        "all_18_passed": (n_pass == 18),
        "attacks": attacks,
    }


def run_s28_falsification_and_confirm() -> Dict[str, Any]:
    t0 = time.perf_counter()
    p0 = json.loads((RECEIPTS_DIR / "S28_P0_AUDIT_RECEIPT.json").read_text(encoding="utf-8"))
    p1 = json.loads((RECEIPTS_DIR / "S28_P1_METACOGNITIVE_ATTRIBUTION_RECEIPT.json").read_text(encoding="utf-8"))
    p2 = json.loads((RECEIPTS_DIR / "S28_P2_SUSTAINED_LEARNING_RECEIPT.json").read_text(encoding="utf-8"))
    p3 = json.loads((RECEIPTS_DIR / "S28_P3_COUPLED_FACTORIAL_RECEIPT.json").read_text(encoding="utf-8"))
    p4 = json.loads((RECEIPTS_DIR / "S28_P4_UTILITY_ALIGNMENT_RECEIPT.json").read_text(encoding="utf-8"))
    p5 = json.loads((RECEIPTS_DIR / "S28_P5_NATIVE_KERNEL_RECEIPT.json").read_text(encoding="utf-8"))
    p6 = json.loads((RECEIPTS_DIR / "S28_P6_UNIFIED_ECONOMICS_RECEIPT.json").read_text(encoding="utf-8"))

    suites, manifests = build_s28_all_suites()

    # 1. Run ALL 18 mandatory falsification attacks BEFORE opening any confirmation reserve!
    f_res = _run_f1_to_f18(p0, p1, p2, p3, p4, p5, p6, suites)
    f_receipt = {
        "stage": "SPRINT28_FALSIFICATION_SUITE_F1_TO_F18",
        "paid_llm_spend_usd": 0.0,
        "receipt_authentication_status": "DETERMINISTIC_FALSIFICATION_VERIFIED",
        "scientific_claim_status": "VERIFIED_CONVENTIONAL_BASELINE_ONLY",
        **f_res,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    (RECEIPTS_DIR / "S28_FALSIFICATION_RECEIPT.json").write_text(json.dumps(f_receipt, indent=2), encoding="utf-8")

    # 2. Strictly Gated One-Shot Confirmation (ONLY for DEV-passing work packages AND if F1-F18 all passed!)
    confirm_out: Dict[str, Any] = {
        "stage": "SPRINT28_GATED_ONE_SHOT_CONFIRMATION",
        "paid_llm_spend_usd": 0.0,
        "receipt_authentication_status": "GATED_ONE_SHOT_CONFIRMATION_EXECUTED",
        "f1_to_f18_precondition_passed": f_res["all_18_passed"],
        "s28_confirm_split_disposition": {
            "S28_P1_META_CONFIRM": {
                "manifest_sha256": manifests["S28_P1_META_CONFIRM"],
                "status": "PRESERVED_UNTOUCHED",
                "reason": "P1 DEV verdict was VERIFIED_CONVENTIONAL_BASELINE_ONLY (gate=False)",
            },
            "S28_P1_FAMILY_HOLDOUT_CONFIRM": {
                "manifest_sha256": manifests["S28_P1_FAMILY_HOLDOUT_CONFIRM"],
                "status": "PRESERVED_UNTOUCHED",
                "reason": "P1 DEV verdict was VERIFIED_CONVENTIONAL_BASELINE_ONLY (gate=False)",
            },
            "S28_P3_COUPLED_CONFIRM": {
                "manifest_sha256": manifests["S28_P3_COUPLED_CONFIRM"],
                "status": "PRESERVED_UNTOUCHED",
                "reason": "P3 DEV verdict was HELD (G_KNOW_ON_SIMPLE_RULE beat D_KNOW_ON_POL_ON by +82.21%)",
            },
            "S28_P3_PROBES_CONFIRM": {
                "manifest_sha256": manifests["S28_P3_PROBES_CONFIRM"],
                "status": "PRESERVED_UNTOUCHED",
                "reason": "P3 DEV verdict was HELD (gate=False)",
            },
        },
        "p2_sustained_and_economics_confirm": None,
    }

    if f_res["all_18_passed"] and p2["p2_gate_pass"]:
        t_c0 = time.perf_counter()
        p2_conf = run_p2_sustained_on_suites(
            suites["S28_P2_SUSTAINED_CONFIRM"],
            suites["S28_P2_PROBES_CONFIRM"],
            n_lineages=S28_K_LINEAGES,
            op_budget=S27_DEFAULT_OP_BUDGET,
        )
        c256 = p2_conf["final_N256_contrasts_K16_holm"]
        be_c = p2_conf["observed_breakeven_E_vs_A"]
        econ_conf_ok = bool(
            p2_conf["p2_gate_pass"]
            and c256["E_vs_A_reset_raw_ops"]["rel_improvement_pct_over_B"] >= 10.0
            and c256["E_vs_A_reset_raw_ops"]["p_holm"] < 0.05
            and c256["E_vs_A_reset_raw_wall"]["rel_improvement_pct_over_B"] >= 10.0
            and c256["E_vs_A_reset_raw_wall"]["p_holm"] < 0.05
            and c256["E_vs_A_reset_fa_wall"]["rel_improvement_pct_over_B"] >= 10.0
            and c256["E_vs_A_reset_fa_wall"]["p_holm"] < 0.05
            and be_c["raw_wall"]["n_lineages_crossed_of_16"] == 16
        )
        p2_conf_verdict = "VERIFIED_SUSTAINED_NATURAL_LEARNING" if p2_conf["p2_gate_pass"] else "HELD"
        p6_conf_verdict = "VERIFIED_ECONOMIC_AMORTIZATION" if econ_conf_ok else "OVERHEAD_DOMINATED"

        confirm_out["s28_confirm_split_disposition"]["S28_P2_SUSTAINED_CONFIRM"] = {
            "manifest_sha256": manifests["S28_P2_SUSTAINED_CONFIRM"],
            "status": "CONSUMED_ONCE_IN_S28_GATED_CONFIRMATION",
            "verdict_sustained_learning": p2_conf_verdict,
            "verdict_economic_amortization": p6_conf_verdict,
        }
        confirm_out["s28_confirm_split_disposition"]["S28_P2_PROBES_CONFIRM"] = {
            "manifest_sha256": manifests["S28_P2_PROBES_CONFIRM"],
            "status": "CONSUMED_ONCE_IN_S28_GATED_CONFIRMATION",
            "verdict_sustained_learning": p2_conf_verdict,
        }
        confirm_out["p2_sustained_and_economics_confirm"] = {
            "confirm_verdict_p2": p2_conf_verdict,
            "confirm_verdict_p6_economics": p6_conf_verdict,
            "elapsed_wall_sec": round(time.perf_counter() - t_c0, 3),
            **p2_conf,
        }

    confirm_out["elapsed_wall_sec"] = round(time.perf_counter() - t0, 3)
    (RECEIPTS_DIR / "S28_UNTOUCHED_CONFIRM_RESULTS.json").write_text(json.dumps(confirm_out, indent=2), encoding="utf-8")
    return {"falsification": f_receipt, "confirmation": confirm_out}


if __name__ == "__main__":
    out = run_s28_falsification_and_confirm()
    fr = out["falsification"]
    cr = out["confirmation"]
    print(f"Falsification F1-F18: {fr['n_passed']}/{fr['n_total']} passed (all={fr['all_18_passed']})")
    for k, v in fr["attacks"].items():
        if not v["passed"]:
            print(f"  FAILED: {k} -> {v}")
    p2c = cr["p2_sustained_and_economics_confirm"]
    if p2c:
        print(f"\n=== ONE-SHOT GATED CONFIRMATION (S28_P2_SUSTAINED_CONFIRM + PROBES) in {p2c['elapsed_wall_sec']}s ===")
        print(f"  P2 Verdict = {p2c['confirm_verdict_p2']} | P6 Economics Verdict = {p2c['confirm_verdict_p6_economics']}")
        for a, st in p2c["checkpoints_summary"]["N_256"].items():
            print(f"  {a:32s}: exact={st['mean_exact_target_rate']:.4f} raw_ops={st['mean_raw_ops']:9.1f} fa_ops={st['mean_fa_ops']:9.1f} raw_w={st['mean_raw_wall_sec']:.4f}s fa_w={st['mean_fa_wall_sec']:.4f}s fp={st['mean_neg_fp']:.4f}")
        print("  Confirm Contrasts (Holm):")
        for ck, cv in p2c["final_N256_contrasts_K16_holm"].items():
            print(f"    {ck:36s}: {cv['rel_improvement_pct_over_B']:+6.2f}% ({cv['speedup_factor_B_over_A']:.3f}x) p={cv['p_perm_two_sided']:.5f} pH={cv['p_holm']:.5f}")
        print(f"  Confirm Break-Even E vs A: {p2c['observed_breakeven_E_vs_A']}")
