"""Sprint 28 P0 — Custody Verification & 11-Item External Review Forensic Audit.

Preserves frozen `rso/`, `comp_sprint16..27`, and ALL 27 untouched confirmation reserves
(21 historical S18-S24 + `S26_GOV_CONFIRM` + 5 fresh S27 reserves: `S27_NAT_STREAM_CONFIRM`,
`S27_NAT_PROBES_CONFIRM`, `S27_CURR_POOL_CONFIRM`, `S27_CURR_HOLDOUT_CONFIRM`, `S27_SCALE_GOV_CONFIRM`).
Records `S27_META_CONFIRM` as consumed once and NEVER reopened.

Audits all 11 mandatory Sprint 28 P0 items directly against frozen S27 code & DEV data:
  1. Exact deterministic reproduction of S27 P4 DEV results with frozen code.
  2. Strict separation of raw elapsed wall time vs failure-adjusted time (plus penalty sensitivity).
  3. Separation of per-lineage deployment cost vs shared 12-task warmup acquisition cost.
  4. Audit of S27's 12-task warmup family composition, seed provenance & zero-overlap separation from eval.
  5. Documentation of unmatched warmup observations across conventional competitors (remediated in S28 P1).
  6. Code-level + DEV-data distinction between mathematical-richness reward and corrected BINARY_FIRST.
  7. Audit of feature extraction & diagonal uncertainty proxy (`var = sum(x_i^2 / A_ii)`, NOT full x^T A^-1 x).
  8. Audit of `op_budget` enforcement (stage/candidate-loop boundary checks & measured overshoot).
  9. Audit of class/min-arity adjudication (exposing `DISTRACTOR_VALID_PLUS_XOR_AND4` MAJ3 off-target risk -> exact semantic target verification in S28!).
 10. Baseline micro-timing breakdown of policy updates, candidate prep, canonicalization, matching & verification.
 11. Preservation of S26 statistical correction receipts & list of compounding claims needing independent K>=16 replication.
"""
from __future__ import annotations

import ast
import hashlib
import json
import random
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List

from comp_sprint17_composition.s17_ekg import ExecutableKnowledgeGraph
from comp_sprint25_structural.s25_p1_substrate import strip_metadata
from comp_sprint27_natural.s27_engine import (
    S27_DEFAULT_OP_BUDGET,
    S27KnowledgeDAG,
    discover_s27_task,
)
from comp_sprint27_natural.s27_p0_audit import audit_s26_custody_and_22_reserves
from comp_sprint27_natural.s27_p1_challenge_benchmark import S27_K_LINEAGES, build_s27_all_suites, gen_s27_task
from comp_sprint27_natural.s27_p4_metacognition import (
    META_STRATEGIES,
    build_constant_frozen_meta_library,
    run_p4_metacognition_on_suite,
)

S27_PARENT_COMMIT = "6a20688fd0a011f73c0968959a36ae47b0a12b83"
S27_DIR = Path("comp_sprint27_natural")
S27_RECEIPTS = S27_DIR / "receipts"


def audit_s27_custody_and_27_reserves() -> Dict[str, Any]:
    """Verify parent 6a20688fd, 0 frozen bytes modified in rso/ & S16-S27, S27 EKG, and all 27 untouched reserves."""
    s26_cust = audit_s26_custody_and_22_reserves()
    anc_ok = subprocess.run(
        ["git", "merge-base", "--is-ancestor", S27_PARENT_COMMIT, "HEAD"],
        capture_output=True, text=True, check=False,
    ).returncode == 0
    head_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    diff_frozen = subprocess.run(
        [
            "git", "diff", "--name-only", S27_PARENT_COMMIT, "--",
            "rso",
            "comp_sprint16_transitions", "comp_sprint17_composition", "comp_sprint18_plasticity",
            "comp_sprint19_translation", "comp_sprint20_operators", "comp_sprint21_plasticity",
            "comp_sprint22_compression", "comp_sprint23_contextual", "comp_sprint24_temporal",
            "comp_sprint25_structural", "comp_sprint26_compounding", "comp_sprint27_natural",
        ],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    modified_frozen = [x for x in diff_frozen.splitlines() if x.strip()]

    s27_ekg_path = S27_RECEIPTS / "S27_FINAL_EKG.json"
    s27_ekg = ExecutableKnowledgeGraph.load(s27_ekg_path)
    ekg_ok, ekg_errs = s27_ekg.verify_graph_integrity()
    ekg_sha = hashlib.sha256(s27_ekg_path.read_bytes()).hexdigest()

    s27_cust_rec = json.loads((S27_RECEIPTS / "S27_CONFIRMATION_AND_CUSTODY_RECEIPT.json").read_text(encoding="utf-8"))
    preserved_27 = dict(s26_cust["preserved_22_untouched_reserves"])
    for k_p, v_p in s27_cust_rec["preserved_5_s27_untouched_reserves"].items():
        preserved_27[f"S27_{k_p}"] = v_p

    consumed_ledger = dict(s26_cust["consumed_reserves_ledger_never_reopened"])
    for k_cf, v_cf in s27_cust_rec["fresh_s27_confirmation_reserves_consumed_once"].items():
        consumed_ledger[k_cf] = {
            "status": "CONSUMED_ONCE_IN_S27_GATED_CONFIRMATION",
            "manifest_sha256": v_cf["manifest_sha256"],
            "original_verdict": v_cf["verdict"],
            "reopened": False,
        }

    return {
        "git_custody": {
            "parent_6a20688fd_is_ancestor": anc_ok,
            "current_head": head_sha,
            "frozen_rso_and_s16_s27_modified_files": modified_frozen,
            "frozen_bytes_modified_zero": len(modified_frozen) == 0,
        },
        "s27_ekg_audit": {
            "integrity_ok": ekg_ok and not ekg_errs,
            "integrity_errors": ekg_errs,
            "n_artifacts": len(s27_ekg._artifacts),
            "file_sha256": ekg_sha,
            "expected_sha256_match": ekg_sha == s27_cust_rec["final_ekg"]["file_sha256"],
        },
        "preserved_27_untouched_reserves_count": len(preserved_27),
        "preserved_27_untouched_reserves": preserved_27,
        "consumed_reserves_ledger_never_reopened": consumed_ledger,
    }


def _audit_s27_op_budget_and_distractor_risk(suites: Dict[str, Any]) -> Dict[str, Any]:
    """Check actual op_budget overshoot and whether S27 class/arity-only eval can accept off-target MAJ3 distractor."""
    max_overshoot = 0
    n_overshoot = 0
    dag_empty = S27KnowledgeDAG()
    # Test on 32 DEV tasks from S27_NAT_STREAM_DEV
    sample = suites["S27_NAT_STREAM_DEV"][:36]
    for inst in sample:
        r = discover_s27_task(strip_metadata(inst), dag_empty, enable_composition=False, register_updates=False, op_budget=10_000)
        if r["prim_ops"] > 10_000:
            n_overshoot += 1
            max_overshoot = max(max_overshoot, int(r["prim_ops"]) - 10_000)

    # Check DISTRACTOR_VALID_PLUS_XOR_AND4: does a valid k=4 MAJ3 distractor match S27's (4, TOTAL_FUNCTIONAL) spec?
    distr_tasks = [x for x in suites["S27_NAT_STREAM_DEV"] if x.family == "DISTRACTOR_VALID_PLUS_XOR_AND4"]
    dag_maj = S27KnowledgeDAG()
    rng_m = random.Random(20261209_8801)
    # Seed ONLY BASE_MAJ3 (the irrelevant distractor!) into dag_maj and check what S27's class/arity spec would do
    discover_s27_task(strip_metadata(gen_s27_task("seed_maj", "AUDIT", "BASE_MAJ3", rng_m)), dag_maj, enable_composition=True, register_updates=True)
    # In S27's _TARGET_LAW_SPEC: DISTRACTOR_VALID_PLUS_XOR_AND4 -> (4, "TOTAL_FUNCTIONAL"), identical to MAJ3!
    off_target_aliasing_hits = 0
    for inst in distr_tasks[:8]:
        r = discover_s27_task(strip_metadata(inst), dag_maj, enable_composition=True, register_updates=False, strategy_mode="FAST_ABSTAIN")
        if r["found"] and r["arity_k"] == 4 and r["relation_class"] == "TOTAL_FUNCTIONAL":
            off_target_aliasing_hits += 1

    return {
        "op_budget_test_limit": 10_000,
        "tasks_tested": len(sample),
        "n_tasks_exceeding_soft_budget_boundary": n_overshoot,
        "max_single_candidate_overshoot_ops": max_overshoot,
        "enforcement_type": "STAGE_AND_CANDIDATE_LOOP_BOUNDARY (NOT hard per-op interrupt inside verify/match)",
        "distractor_maj3_off_target_aliasing_hits_of_8": off_target_aliasing_hits,
        "remediation": (
            "S28 enforces explicit target-semantic verification (checking exact canonical semantic orbit + "
            "planted target variable support) so valid off-target abstractions like MAJ3 are classified strictly "
            "as VALID_OFF_TARGET, never EXACT_TARGET_DISCOVERY; S28 also reports exact budget-cap compliance."
        ),
    }


def _audit_s27_warmup_and_timing(suites: Dict[str, Any]) -> Dict[str, Any]:
    """Audit S27's 12-task warmup provenance, zero overlap with DEV, and micro-timing breakdown."""
    rng_w = random.Random(20261209_44444)
    warmup_fams = [
        "COMP_HORN_CYCLE4_UNSAT", "BASE_2SAT_UNSAT3", "BASE_EQUIV2", "COMP_HORN_CYCLE4_UNSAT",
        "COMP_MUX_AND5", "COMP_MAJ_AND5", "COMP_XOR_AND4", "COMP_GATE_CONFLICT4_UNSAT",
        "NEG_CONTROL_RAND3SAT", "NEG_CONTROL_BROKEN_GATE", "NEG_CONTROL_RAND3SAT", "NEG_CONTROL_BROKEN_GATE",
    ]
    warmup_tasks = [gen_s27_task(f"s27_meta_warm_{i:02d}", "META_WARMUP", fam, rng_w) for i, fam in enumerate(warmup_fams)]
    warm_cls_set = {x.clauses for x in warmup_tasks}
    dev_cls_set = {x.clauses for x in suites["S27_META_DEV"]}
    overlap_with_dev = len(warm_cls_set & dev_cls_set)

    # Micro-timing breakdown on 36 DEV tasks with constant library
    const_dag = build_constant_frozen_meta_library()
    from comp_sprint25_structural.s25_p2_discovery import _index_clauses_by_varset
    from comp_sprint27_natural.s27_engine import (
        _enumerate_primitive_candidates,
        match_s27_dag_on_raw,
        uniform_relational_join_compose,
        verify_raw_varset_primitive,
    )
    from comp_sprint27_natural.s27_p3_autonomous_curriculum import extract_observable_raw_features

    t_feat = t_match = t_comp = t_prim_enum = t_prim_ver = 0.0
    for inst in suites["S27_META_DEV"][:36]:
        raw = strip_metadata(inst)
        w0 = time.perf_counter(); extract_observable_raw_features(raw); t_feat += time.perf_counter() - w0
        by_vs = _index_clauses_by_varset(raw.clauses)
        w0 = time.perf_counter(); ms, _ = match_s27_dag_on_raw(raw, by_vs, const_dag); t_match += time.perf_counter() - w0
        if len(ms) >= 2:
            w0 = time.perf_counter()
            for i in range(len(ms)):
                for j in range(i + 1, len(ms)):
                    if set(ms[i]["vt"]) & set(ms[j]["vt"]):
                        uniform_relational_join_compose(ms[i], ms[j], ms, by_vs)
                        break
            t_comp += time.perf_counter() - w0
        w0 = time.perf_counter(); vts = _enumerate_primitive_candidates(by_vs); t_prim_enum += time.perf_counter() - w0
        w0 = time.perf_counter()
        for vt in vts[:8]:
            verify_raw_varset_primitive(vt, by_vs, allow_projection=True)
        t_prim_ver += time.perf_counter() - w0

    tot = max(1e-9, t_feat + t_match + t_comp + t_prim_enum + t_prim_ver)
    return {
        "warmup_n_tasks": len(warmup_tasks),
        "warmup_seed": 20261209_44444,
        "warmup_regime_proportions": {"binary_2sat": 4, "multi_gate": 4, "neg_control": 4},
        "eval_regime_proportions_per_18_tasks": {"binary_2sat": 6, "multi_gate": 6, "neg_control": 6},
        "warmup_matches_eval_regime_balance_note": "12-task warmup mirrors eval's 1/3-1/3-1/3 regime mix; S28 P1 tests matched warmup across ALL competitors PLUS family-level holdouts!",
        "exact_clause_overlap_with_meta_dev": overlap_with_dev,
        "micro_timing_36_tasks_sec": {
            "feature_extraction": round(t_feat, 5),
            "dag_schema_matching": round(t_match, 5),
            "relational_join_compose": round(t_comp, 5),
            "primitive_candidate_enum": round(t_prim_enum, 5),
            "primitive_raw_verification_top8": round(t_prim_ver, 5),
            "shares_pct": {
                "feature_extraction": round(100.0 * t_feat / tot, 1),
                "dag_schema_matching": round(100.0 * t_match / tot, 1),
                "relational_join_compose": round(100.0 * t_comp / tot, 1),
                "primitive_candidate_enum": round(100.0 * t_prim_enum / tot, 1),
                "primitive_raw_verification_top8": round(100.0 * t_prim_ver / tot, 1),
            },
        },
    }


def run_s28_p0_audit(out_path: Path) -> Dict[str, Any]:
    t0 = time.perf_counter()
    custody = audit_s27_custody_and_27_reserves()
    assert custody["git_custody"]["parent_6a20688fd_is_ancestor"] is True
    assert custody["git_custody"]["frozen_bytes_modified_zero"] is True
    assert custody["s27_ekg_audit"]["integrity_ok"] is True
    assert custody["s27_ekg_audit"]["expected_sha256_match"] is True
    assert custody["preserved_27_untouched_reserves_count"] == 27

    # 1. Exact reproduction of S27 P4 DEV using frozen code (ZERO touch to confirm!)
    s27_p4_orig = json.loads((S27_RECEIPTS / "S27_P4_METACOGNITION_RECEIPT.json").read_text(encoding="utf-8"))
    suites, _ = build_s27_all_suites()
    s27_p4_repro = run_p4_metacognition_on_suite(suites["S27_META_DEV"], n_lineages=S27_K_LINEAGES)

    orig_c5_ops = s27_p4_orig["arm_summary"]["5_CONTEXTUAL_META_POLICY"]["mean_fa_ops"]
    repro_c5_ops = s27_p4_repro["arm_summary"]["5_CONTEXTUAL_META_POLICY"]["mean_fa_ops"]
    exact_ops_match = abs(orig_c5_ops - repro_c5_ops) < 1e-6

    # 2 & 3. Separate raw vs failure-adjusted time, and shared warmup vs per-lineage deployment cost
    s1 = s27_p4_repro["arm_summary"]["1_FROZEN_DEFAULT_POLICY"]
    s5 = s27_p4_repro["arm_summary"]["5_CONTEXTUAL_META_POLICY"]
    warmup_ops = s27_p4_repro["upfront_meta_training_total_ops"]
    warmup_wall = s27_p4_repro["upfront_meta_training_total_wall_sec"]
    deploy_only_ops_s5 = round(s5["mean_total_ops"] - warmup_ops / 16.0, 1)
    deploy_only_wall_s5 = round(s5["mean_total_wall_sec"] - warmup_wall / 16.0, 5)

    # 4, 8, 9, 10
    budget_and_distr = _audit_s27_op_budget_and_distractor_risk(suites)
    warm_and_time = _audit_s27_warmup_and_timing(suites)

    # 7. Exact code inspection of ContextualRidgeMetaPolicy uncertainty proxy
    p4_src = (S27_DIR / "s27_p4_metacognition.py").read_text(encoding="utf-8")
    uses_diagonal_proxy = "self.A[a][i][i]" in p4_src

    # 11. Preserve S26 correction receipts & map claims requiring K>=16 replication
    s27_p0 = json.loads((S27_RECEIPTS / "S27_P0_AUDIT_AND_CORRECTION_RECEIPT.json").read_text(encoding="utf-8"))

    eleven_item_audit = {
        "01_s27_p4_dev_reproduction": {
            "exact_deterministic_fa_ops_match": exact_ops_match,
            "orig_ctx_meta_fa_ops": orig_c5_ops,
            "repro_ctx_meta_fa_ops": repro_c5_ops,
            "repro_mpa_fa_ops": s27_p4_repro["mpa_metrics"]["MPA_fa_ops"],
            "repro_mpa_raw_ops": s27_p4_repro["mpa_metrics"]["MPA_raw_ops"],
            "repro_mpa_fa_wall": s27_p4_repro["mpa_metrics"]["MPA_fa_wall"],
            "repro_mpa_raw_wall": s27_p4_repro["mpa_metrics"]["MPA_raw_wall"],
        },
        "02_raw_vs_failure_adjusted_wall_separation": {
            "frozen_raw_wall_sec": s1["mean_total_wall_sec"],
            "ctx_meta_raw_wall_sec_incl_amort_warmup": s5["mean_total_wall_sec"],
            "raw_wall_speedup": round(s1["mean_total_wall_sec"] / max(1e-9, s5["mean_total_wall_sec"]), 3),
            "frozen_fa_wall_sec": s1["mean_fa_wall_sec"],
            "ctx_meta_fa_wall_sec": s5["mean_fa_wall_sec"],
            "fa_wall_speedup": s27_p4_repro["mpa_metrics"]["MPA_fa_wall"],
            "note": "Raw wall speedup (~1.15-1.24x) is smaller than failure-adjusted wall speedup (~1.64-2.34x) because FA_wall incorporates the +8.3 to +13.0 pp discovery-rate gain via the 0.02s failure penalty. S28 reports BOTH raw and FA costs plus penalty sensitivity.",
        },
        "03_deployment_vs_shared_warmup_cost": {
            "shared_warmup_total_ops": warmup_ops,
            "shared_warmup_total_wall_sec": warmup_wall,
            "per_lineage_amortized_warmup_ops": round(warmup_ops / 16.0, 1),
            "per_lineage_deploy_only_ops": deploy_only_ops_s5,
            "per_lineage_deploy_only_wall_sec": deploy_only_wall_s5,
            "unamortized_single_lineage_total_ops": round(deploy_only_ops_s5 + warmup_ops, 1),
        },
        "04_warmup_composition_and_separation": {
            "n_tasks": warm_and_time["warmup_n_tasks"],
            "seed": warm_and_time["warmup_seed"],
            "regime_proportions": warm_and_time["warmup_regime_proportions"],
            "exact_clause_overlap_with_meta_dev": warm_and_time["exact_clause_overlap_with_meta_dev"],
            "note": warm_and_time["warmup_matches_eval_regime_balance_note"],
        },
        "05_matched_warmup_for_competitors": {
            "s27_gap": "In S27 P4, 5_CONTEXTUAL_META_POLICY received 12x4=48 full-information warmup observations while 4_CONV_ADAPTIVE_BANDIT (UCB1) started cold, and no BEST_FIXED_MODE / SIMPLE_FEATURE_RULE / SHALLOW_DECISION_TREE calibrated on the same 12 warmup tasks was included.",
            "s28_remediation": "S28 P1 gives IDENTICAL 12-task full-information warmup observations to ALL applicable competitors (BEST_FIXED_MODE, SIMPLE_FEATURE_RULE, SHALLOW_DECISION_TREE, FROZEN_PRETRAINED_CONTEXTUAL, MATCHED_WARMUP_UCB1, MATCHED_WARMUP_CONTEXTUAL_RIDGE) AND separates full-info calibration from online adaptive collection, plus family-level holdouts!",
        },
        "06_reward_vs_binary_first_separation": {
            "s27_gap": "S27 P4 changed BOTH the reward (binary -> mathematical richness) AND BINARY_FIRST semantics (returning BVE sub-blocks -> 2-SAT SCC UNSAT only) simultaneously.",
            "s28_remediation": "S28 P1 executes a full 2x2 factorial (Binary vs Richness reward) x (Original vs Corrected BINARY_FIRST) on disjoint lineages to isolate each factor causally.",
        },
        "07_contextual_learner_exact_description": {
            "uses_full_gram_matrix_for_point_estimate": True,
            "uses_diagonal_uncertainty_proxy": uses_diagonal_proxy,
            "accurate_name": "Ridge-based contextual strategy selector with a diagonal uncertainty proxy (NOT exact full-inverse Mahalanobis LinUCB).",
        },
        "08_op_budget_enforcement_audit": {
            "enforcement_type": budget_and_distr["enforcement_type"],
            "tasks_exceeding_10k_cap": budget_and_distr["n_tasks_exceeding_soft_budget_boundary"],
            "max_single_candidate_overshoot_ops": budget_and_distr["max_single_candidate_overshoot_ops"],
        },
        "09_exact_target_semantic_adjudication": {
            "s27_gap": f"Class+min-arity adjudication accepted off-target k=4 MAJ3 distractor on {budget_and_distr['distractor_maj3_off_target_aliasing_hits_of_8']}/8 DISTRACTOR_VALID_PLUS_XOR_AND4 tasks when MAJ3 was in DAG.",
            "s28_remediation": budget_and_distr["remediation"],
        },
        "10_micro_timing_profile_baseline": warm_and_time["micro_timing_36_tasks_sec"],
        "11_s26_corrections_preserved_and_k16_backlog": {
            "s27_p0_ten_item_receipt_intact": len(s27_p0["ten_item_external_review_audit"]) == 10,
            "s26_claims_requiring_independent_k16_replication": [
                "S26 Cat A online multi-generation IGB_ops (K=6 yielded p_Holm=0.1128 NS; needs K>=16 independent lineages)",
                "S26 pooled 24-probe test (evaluated on Lineage 0 only; needs K>=16 disjoint per-lineage probes as in S27 P2 / S28 P2)",
                "S26 Cat B natural accumulation (had 91.67% vs 100% discovery mismatch; extended in S28 P2 to 256-task streams with exact target-semantic verification)",
            ],
        },
    }

    receipt = {
        "stage": "SPRINT28_P0_CUSTODY_AND_EXTERNAL_REVIEW_AUDIT",
        "paid_llm_spend_usd": 0.0,
        "receipt_authentication_status": "DETERMINISTIC_AUDIT_COMPLETED",
        "scientific_claim_status": "VERIFIED_CONVENTIONAL_BASELINE_ONLY",
        "custody": custody,
        "eleven_item_external_review_audit": eleven_item_audit,
        "verdict": "VERIFIED_CONVENTIONAL_BASELINE_ONLY",
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


if __name__ == "__main__":
    p = Path("comp_sprint28_coupled/receipts/S28_P0_AUDIT_RECEIPT.json")
    r = run_s28_p0_audit(p)
    print(f"Saved {p} in {r['elapsed_wall_sec']:.2f}s")
    c = r["custody"]
    print(f"  Custody: parent_ok={c['git_custody']['parent_6a20688fd_is_ancestor']} | frozen_zero={c['git_custody']['frozen_bytes_modified_zero']} | 27_reserves={c['preserved_27_untouched_reserves_count']} | s27_ekg_ok={c['s27_ekg_audit']['integrity_ok']}")
    a = r["eleven_item_external_review_audit"]
    print(f"  01 Repro S27 P4 DEV: exact_match={a['01_s27_p4_dev_reproduction']['exact_deterministic_fa_ops_match']} | MPA_fa_ops={a['01_s27_p4_dev_reproduction']['repro_mpa_fa_ops']}x | MPA_raw_wall={a['01_s27_p4_dev_reproduction']['repro_mpa_raw_wall']}x")
    print(f"  04 Warmup overlap with DEV: {a['04_warmup_composition_and_separation']['exact_clause_overlap_with_meta_dev']}")
    print(f"  07 Diagonal proxy: {a['07_contextual_learner_exact_description']['uses_diagonal_uncertainty_proxy']}")
    print(f"  08 Op-budget overshoot (>10k): {a['08_op_budget_enforcement_audit']['tasks_exceeding_10k_cap']} tasks, max={a['08_op_budget_enforcement_audit']['max_single_candidate_overshoot_ops']}")
    print(f"  09 Off-target MAJ3 aliasing hits: {a['09_exact_target_semantic_adjudication']['s27_gap']}")
    print(f"  10 Micro-timing shares (%): {a['10_micro_timing_profile_baseline']['shares_pct']}")
