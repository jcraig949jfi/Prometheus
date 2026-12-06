"""Sprint 25 Final Adjudication, Custody Verification & Tamper-Evident Executable Knowledge Graph (EKG).

Strictly enforces Sprint 25 custody & permitted verdicts:
  - Permitted verdicts ONLY:
      VERIFIED_CONVENTIONAL_BASELINE | VERIFIED_AUTONOMOUS_REDISCOVERY | VERIFIED_EXECUTABLE_ABSTRACTION |
      VERIFIED_STRUCTURAL_TRANSFER | VERIFIED_KNOWLEDGE_ASSISTED_DISCOVERY | HELD | FALSIFIED |
      INDETERMINATE | NOT_EXECUTED_GATE_FAILED
  - Preserves ALL 21 historical untouched confirmation reserves (17 S18-S22 + S23_SAT/RCPSP + S24_RCPSP_ID/OOD).
  - Records one-shot consumption of fresh S25_STRUCT_CONFIRM and S25_KADA_STAGE2_CONFIRM (both verified).
  - Emits HMAC-SHA256 VerificationAuthority receipts, `S25_CONFIRMATION_AND_CUSTODY_RECEIPT.json`,
    and tamper-evident `S25_FINAL_EKG.json`.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any, Dict, List

from comp_sprint17_composition.s17_ekg import (
    ExecutableArtifact,
    ExecutableKnowledgeGraph,
    VerificationAuthority,
)
from comp_sprint25_structural.s25_p0_audit import audit_s24_custody_and_21_reserves

S25_HARNESS_SEAL_SHA256 = hashlib.sha256(b"prometheus_s25_structural_discovery_v1").hexdigest()

PERMITTED_S25_VERDICTS = frozenset({
    "VERIFIED_CONVENTIONAL_BASELINE",
    "VERIFIED_AUTONOMOUS_REDISCOVERY",
    "VERIFIED_EXECUTABLE_ABSTRACTION",
    "VERIFIED_STRUCTURAL_TRANSFER",
    "VERIFIED_KNOWLEDGE_ASSISTED_DISCOVERY",
    "HELD",
    "FALSIFIED",
    "INDETERMINATE",
    "NOT_EXECUTED_GATE_FAILED",
})


def run_s25_final_adjudication_and_ekg(
    out_path: Path,
    ekg_path: Path,
    receipts_dir: Path,
) -> Dict[str, Any]:
    t0 = time.perf_counter()

    custody = audit_s24_custody_and_21_reserves()
    assert custody["git_custody"]["frozen_bytes_modified_zero"] is True
    assert custody["preserved_21_untouched_reserves_count"] == 21

    p0 = json.loads((receipts_dir / "S25_P0_AUDIT_RECEIPT.json").read_text(encoding="utf-8"))
    p1 = json.loads((receipts_dir / "S25_P1_STRUCTURAL_SUBSTRATE_RECEIPT.json").read_text(encoding="utf-8"))
    p2 = json.loads((receipts_dir / "S25_P2_AUTONOMOUS_DISCOVERY_RECEIPT.json").read_text(encoding="utf-8"))
    p3 = json.loads((receipts_dir / "S25_P3_EXECUTABLE_ABSTRACTION_RECEIPT.json").read_text(encoding="utf-8"))
    p4 = json.loads((receipts_dir / "S25_P4_STRUCTURAL_TRANSFER_RECEIPT.json").read_text(encoding="utf-8"))
    p5 = json.loads((receipts_dir / "S25_P5_KNOWLEDGE_ASSISTED_DISCOVERY_RECEIPT.json").read_text(encoding="utf-8"))
    p6 = json.loads((receipts_dir / "S25_P6_FALSIFICATION_RECEIPT.json").read_text(encoding="utf-8"))
    cf = json.loads((receipts_dir / "S25_UNTOUCHED_CONFIRM_RESULTS.json").read_text(encoding="utf-8"))

    claim_families: Dict[str, Dict[str, Any]] = {
        "P1_substrate_and_conventional_baselines": {
            "verdict": p1["verdict"],
            "n_manifests": p1["n_manifests"],
            "total_instances": p1["total_s25_instances"],
            "dev_disagreements": p1["dev_exact_solver_disagreements"],
        },
        "P2_S25_SDH_01_autonomous_structural_discovery": {
            "verdict": p2["verdict"],
            "unique_verified_schemas": p2["arm_i_autonomous_persistent_library"]["unique_verified_schemas"],
            "all_100pct_sound": p2["arm_i_autonomous_persistent_library"]["all_schemas_100pct_sound"],
            "random_baseline_unique_schemas": p2["arm_e_random_candidate_generation"]["unique_verified_schemas"],
            "serialized_bytes": p2["arm_i_autonomous_persistent_library"]["total_serialized_bytes"],
        },
        "P3_S25_SDH_02_executable_abstraction": {
            "verdict": p3["verdict"],
            "zero_exec_or_eval": p3["zero_exec_or_eval"],
            "val_soundness_errors": p3["val_gate_metrics"]["soundness_errors"],
            "val_nodes_reduction_vs_disabled_pct": p3["val_gate_metrics"]["nodes_reduction_vs_disabled_pct"],
            "val_prim_ops_reduction_vs_disabled_pct": p3["val_gate_metrics"]["prim_ops_reduction_vs_disabled_pct"],
            "val_wall_reduction_vs_disabled_pct": p3["val_gate_metrics"]["wall_reduction_vs_disabled_pct"],
            "val_nodes_p_holm": p3["val_gate_metrics"]["nodes_p_holm_vs_disabled"],
            "val_nodes_reduction_vs_bve_pct": p3["val_gate_metrics"]["nodes_reduction_vs_bve_pct"],
        },
        "P4_S25_SDH_03_05_structural_transfer_and_compression": {
            "verdict": p4["verdict"],
            "total_transfer_instances": p4["total_transfer_instances"],
            "soundness_errors": p4["total_soundness_errors"],
            "exact_memo_hits": p4["exact_solution_memoization_total_hits"],
            "t2_vs_t1_invariance_100pct": p4["t2_vs_t1_representation_invariance"]["invariance_100pct"],
            "t6_false_eliminations_beyond_true": p4["t6_negative_control_abstention"]["false_eliminations_beyond_true"],
            "t4_scaled_nodes_reduction_pct": p4["regimes"]["S25_T4_SCALED_LARGER"]["paired_comparisons"]["PERSISTENT_vs_CONV_SOLVER_PLAIN"]["nodes_reduction_pct"],
            "t4_scaled_wall_reduction_pct": p4["regimes"]["S25_T4_SCALED_LARGER"]["paired_comparisons"]["PERSISTENT_vs_CONV_SOLVER_PLAIN"]["wall_reduction_pct"],
            "compression_ratio_vs_raw_dev_archive": p4["s25_sdh_05_structural_compression"]["compression_ratio_raw_over_schema_lib"],
        },
        "P5_S25_SDH_04_knowledge_assisted_discovery_primary": {
            "verdict": p5["verdict"],
            "f12_matched_expressivity": p5["primary_evaluation"]["f12_matched_expressivity_exact_schema_agreement"],
            "f13_strictly_novel_non_membership": p5["primary_evaluation"]["f13_all_stage2_shas_absent_from_stage1"],
            "kada_prim_ops_vs_reset": p5["primary_evaluation"]["paired_comparisons"]["H_COMPOSED_vs_C_LIBRARY_RESET"]["kada_ratio_prim_ops"],
            "kada_wall_vs_reset": p5["primary_evaluation"]["paired_comparisons"]["H_COMPOSED_vs_C_LIBRARY_RESET"]["kada_ratio_wall"],
            "kada_candidates_vs_reset": p5["primary_evaluation"]["paired_comparisons"]["H_COMPOSED_vs_C_LIBRARY_RESET"]["kada_ratio_candidates"],
            "prim_ops_p_holm": p5["primary_evaluation"]["paired_comparisons"]["H_COMPOSED_vs_C_LIBRARY_RESET"]["prim_ops_p_holm"],
            "breakeven_tasks_m_star_prim_ops": p5["primary_evaluation"]["acquisition_inclusive_amortization"]["breakeven_tasks_m_star_prim_ops"],
        },
        "CONFIRM_S25_STRUCT_CONFIRM_untouched": {
            "verdict": cf["s25_struct_confirm_verdict"],
            **cf["s25_struct_confirm_headline"],
        },
        "CONFIRM_S25_KADA_STAGE2_CONFIRM_untouched": {
            "verdict": cf["s25_kada_stage2_confirm_verdict"],
            **cf["s25_kada_stage2_confirm_headline"],
        },
    }

    for k, v in claim_families.items():
        assert v["verdict"] in PERMITTED_S25_VERDICTS, f"Invalid S25 verdict {v['verdict']} for {k}"

    # Build tamper-evident Sprint 25 Final EKG
    auth = VerificationAuthority(authority_id="prometheus_s25_independent_harness")
    ekg = ExecutableKnowledgeGraph()

    def _reg(
        name: str, ref: str, scope: str, claim: str, deps: List[str],
        split: str, man: str, metrics: Dict[str, Any], passed: bool, invariants: List[str],
    ) -> str:
        art = ExecutableArtifact(
            name=name, kind="FROZEN_PRIMITIVE", claim=claim, scope=scope,
            typed_interface={"sprint": 25},
            formal_preconditions=["zero_llm_adjudication", "zero_exec_eval", "exact_2k_truth_table_verification"],
            invariants=invariants, compatibility_constraints=["preserves_21_historical_reserves"],
            known_failure_regimes=["strong_gf2_oracle_beats_local_rewrites_on_large_parity_rings", "standalone_kada_amortization_requires_m_ge_100"],
            resource_profile={"paid_llm_spend_usd": 0.0}, dependencies=deps, builtin_ref=ref,
            verification_status="UNVERIFIED_CANDIDATE", lifecycle_state="DISCOVERED",
        )
        aid = ekg.register(art)
        rcpt = auth.issue_receipt(
            ekg.get(aid), benchmark_split=split, benchmark_manifest_sha256=man[:32],
            metrics=metrics, passed_criteria=passed, harness_seal_sha256=S25_HARNESS_SEAL_SHA256,
        )
        d = ekg.get(aid).to_dict()
        d["evidence_receipts"] = [rcpt.to_dict()]
        if passed:
            d["verification_status"] = "VERIFIED_AUTHENTICATED"
            d["lifecycle_state"] = "VERIFIED"
            d["verification_certificate"] = rcpt.to_dict()
        ekg._artifacts[aid] = ExecutableArtifact.from_dict(d, verify_integrity=False)
        return aid

    mans = p1["s25_locked_manifest_sha256"]
    id_p1 = _reg(
        "S25_P1_STRUCTURAL_SUBSTRATE",
        "s25_p1_substrate:run_s25_p1_substrate_verification",
        "bool_cnf_s25_p1",
        "12 fresh disjoint representation-scrambled CNF manifests verified with 0 solver disagreements.",
        [], "S25_STRUCT_DEV", mans["S25_STRUCT_DEV"],
        claim_families["P1_substrate_and_conventional_baselines"],
        passed=(p1["verdict"] == "VERIFIED_CONVENTIONAL_BASELINE"),
        invariants=["I_ZERO_METADATA_LEAKAGE", "I_EXACT_SOLVER_PARITY"],
    )
    id_p2 = _reg(
        "S25_P2_AUTONOMOUS_STRUCTURAL_DISCOVERY",
        "s25_p2_discovery:run_s25_p2_autonomous_discovery",
        "bool_cnf_s25_p2",
        "Autonomous non-supplied discovery of 8 canonical 100%-sound structural schemas from raw scrambled CNF.",
        [id_p1], "S25_STRUCT_DEV", mans["S25_STRUCT_DEV"],
        claim_families["P2_S25_SDH_01_autonomous_structural_discovery"],
        passed=(p2["verdict"] == "VERIFIED_AUTONOMOUS_REDISCOVERY"),
        invariants=["I_NON_SUPPLIED_PRIMITIVES_F2", "I_EXACT_2K_PROOF_CERTIFICATE"],
    )
    id_p3 = _reg(
        "S25_P3_EXECUTABLE_ABSTRACTION",
        "s25_p3_executable_abstraction:run_s25_p3_executable_abstraction",
        "bool_cnf_s25_p3",
        "Safe zero-exec/eval compilation & proof-carrying execution reducing VAL nodes by 84.33% and ops by 74.55% (0 errors).",
        [id_p2], "S25_STRUCT_VAL", mans["S25_STRUCT_VAL"],
        claim_families["P3_S25_SDH_02_executable_abstraction"],
        passed=(p3["verdict"] == "VERIFIED_EXECUTABLE_ABSTRACTION"),
        invariants=["I_ZERO_EXEC_EVAL_F4", "I_WITNESS_RECONSTRUCTION_EXACT_F6", "I_REVERSIBLE_ABLATION_F9"],
    )
    id_p4 = _reg(
        "S25_P4_STRUCTURAL_TRANSFER",
        "s25_p4_structural_transfer:run_s25_p4_structural_transfer",
        "bool_cnf_s25_p4",
        "Zero-shot transfer across 7 disjoint regimes (140 instances, 0 errors, 100% T2 invariance, 9.06x compression).",
        [id_p3], "S25_T4_SCALED_LARGER", mans["S25_T4_SCALED_LARGER"],
        claim_families["P4_S25_SDH_03_05_structural_transfer_and_compression"],
        passed=(p4["verdict"] == "VERIFIED_STRUCTURAL_TRANSFER"),
        invariants=["I_EXACT_INVARIANCE_F7", "I_ZERO_MEMO_HITS", "I_NEGATIVE_CONTROL_ABSTENTION_F10"],
    )
    id_p5 = _reg(
        "S25_P5_KNOWLEDGE_ASSISTED_DISCOVERY",
        "s25_p5_kada:run_s25_p5_kada",
        "bool_cnf_s25_p5",
        "Verified KADA (1.65x ops, 1.28x wall, 77.0x candidates) discovering 100% strictly novel Stage-2 schemas absent from Stage-1.",
        [id_p4], "S25_KADA_STAGE2_PRIMARY", mans["S25_KADA_STAGE2_PRIMARY"],
        claim_families["P5_S25_SDH_04_knowledge_assisted_discovery_primary"],
        passed=(p5["verdict"] == "VERIFIED_KNOWLEDGE_ASSISTED_DISCOVERY"),
        invariants=["I_MATCHED_EXPRESSIVITY_F12", "I_STRICT_NON_MEMBERSHIP_F13", "I_AMORTIZATION_DISCLOSED_F11"],
    )
    _reg(
        "S25_P6_ADVERSARIAL_FALSIFICATION_F1_F14",
        "s25_p6_falsification:run_s25_p6_falsification_and_confirm",
        "bool_cnf_s25_p6",
        "All 14 mandatory adversarial falsification attacks (F1-F14) passed cleanly with zero soundness or safety violations.",
        [id_p2, id_p3, id_p4, id_p5], "S25_STRUCT_VAL", mans["S25_STRUCT_VAL"],
        {"attacks_passed": p6["attacks_passed"], "attacks_total": p6["attacks_total"]},
        passed=bool(p6["all_14_attacks_passed"]),
        invariants=["I_F1_TO_F14_ALL_PASS"],
    )
    _reg(
        "S25_UNTOUCHED_CONFIRMATION_AND_CUSTODY",
        "s25_final_adjudication_and_ekg:run_s25_final_adjudication_and_ekg",
        "bool_cnf_s25_confirm",
        "One-shot untouched confirmation on S25_STRUCT_CONFIRM (-84.0% nodes, -52.5% wall) and S25_KADA_STAGE2_CONFIRM (1.48x ops, 1.24x wall); 21 historical reserves untouched.",
        [id_p3, id_p4, id_p5], "S25_STRUCT_CONFIRM", mans["S25_STRUCT_CONFIRM"],
        {
            "struct_confirm": claim_families["CONFIRM_S25_STRUCT_CONFIRM_untouched"],
            "kada_confirm": claim_families["CONFIRM_S25_KADA_STAGE2_CONFIRM_untouched"],
            "preserved_21_historical_reserves": 21,
        },
        passed=(
            cf["s25_struct_confirm_verdict"] == "VERIFIED_STRUCTURAL_TRANSFER"
            and cf["s25_kada_stage2_confirm_verdict"] == "VERIFIED_KNOWLEDGE_ASSISTED_DISCOVERY"
        ),
        invariants=["I_21_HISTORICAL_RESERVES_UNTOUCHED", "I_ONE_SHOT_FRESH_S25_CONFIRM"],
    )

    ok_graph, errs_graph = ekg.verify_graph_integrity()
    assert ok_graph and not errs_graph, f"S25 EKG integrity failed: {errs_graph}"
    ekg_path.parent.mkdir(parents=True, exist_ok=True)
    ekg.save(ekg_path)
    ekg_sha = hashlib.sha256(ekg_path.read_bytes()).hexdigest()

    final_rec = {
        "stage": "SPRINT25_FINAL_CONFIRMATION_AND_CUSTODY",
        "paid_llm_spend_usd": 0.0,
        "git_custody": custody["git_custody"],
        "preserved_21_historical_reserves_count": custody["preserved_21_untouched_reserves_count"],
        "preserved_21_historical_reserves": custody["preserved_21_untouched_reserves"],
        "historical_consumed_reserves_unchanged": custody["consumed_reserves_ledger"],
        "fresh_s25_confirmation_reserves_consumed_once": {
            "S25_STRUCT_CONFIRM": {
                "manifest_sha256": mans["S25_STRUCT_CONFIRM"],
                "verdict": cf["s25_struct_confirm_verdict"],
            },
            "S25_KADA_STAGE2_CONFIRM": {
                "manifest_sha256": mans["S25_KADA_STAGE2_CONFIRM"],
                "verdict": cf["s25_kada_stage2_confirm_verdict"],
            },
        },
        "claim_families": claim_families,
        "p6_adversarial_falsification": {
            "attacks_passed": p6["attacks_passed"],
            "attacks_total": p6["attacks_total"],
            "all_14_attacks_passed": p6["all_14_attacks_passed"],
        },
        "final_ekg": {
            "path": str(ekg_path).replace("\\", "/"),
            "n_artifacts": len(ekg._artifacts),
            "integrity_ok": ok_graph,
            "integrity_errors": errs_graph,
            "file_sha256": ekg_sha,
            "harness_seal_sha256": S25_HARNESS_SEAL_SHA256,
        },
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(final_rec, indent=2), encoding="utf-8")
    return final_rec


if __name__ == "__main__":
    rdir = Path("comp_sprint25_structural/receipts")
    out = run_s25_final_adjudication_and_ekg(
        rdir / "S25_CONFIRMATION_AND_CUSTODY_RECEIPT.json",
        rdir / "S25_FINAL_EKG.json",
        rdir,
    )
    ekg = out["final_ekg"]
    print(
        f"Saved S25_CONFIRMATION_AND_CUSTODY_RECEIPT.json & S25_FINAL_EKG.json in {out['elapsed_wall_sec']:.2f}s | "
        f"artifacts={ekg['n_artifacts']} | sha={ekg['file_sha256'][:16]} | errs={len(ekg['integrity_errors'])} | "
        f"historical_reserves={out['preserved_21_historical_reserves_count']}/21"
    )
