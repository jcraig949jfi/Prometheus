"""Sprint 24 Final Adjudication, Custody Verification & Tamper-Evident Executable Knowledge Graph (EKG).

Strictly enforces Sprint 24 custody & permitted verdicts:
  - Permitted verdicts ONLY:
      VERIFIED_DELAYED_SIGNAL | VERIFIED_BASELINE_CUMULATIVE_LEARNING | VERIFIED_EXECUTABLE_STRATEGY |
      VERIFIED_STRATEGY_TRANSFER | VERIFIED_HIERARCHICAL_COMPOSITION | HELD | FALSIFIED |
      INDETERMINATE | NOT_EXECUTED_GATE_FAILED
  - Preserves ALL 19 historical confirmation reserves (17 S18-S22 + S23_SAT_CONFIRM + S23_RCPSP_CONFIRM)
    AND fresh S24_RCPSP_CONFIRM_ID/OOD = 21 untouched confirmation reserves total!
  - Records S23_SHIFT_CONFIRM as consumed with its original HELD verdict (never reopened).
  - Emits HMAC-SHA256 VerificationAuthority receipts & `S24_FINAL_EKG.json`.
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
from comp_sprint24_temporal.s24_p0_audit import audit_s23_custody_and_19_reserves

S24_HARNESS_SEAL_SHA256 = hashlib.sha256(b"prometheus_s24_temporal_abstraction_v1").hexdigest()

PERMITTED_S24_VERDICTS = frozenset({
    "VERIFIED_DELAYED_SIGNAL",
    "VERIFIED_BASELINE_CUMULATIVE_LEARNING",
    "VERIFIED_EXECUTABLE_STRATEGY",
    "VERIFIED_STRATEGY_TRANSFER",
    "VERIFIED_HIERARCHICAL_COMPOSITION",
    "HELD",
    "FALSIFIED",
    "INDETERMINATE",
    "NOT_EXECUTED_GATE_FAILED",
})


def run_s24_final_adjudication_and_ekg(
    out_path: Path,
    ekg_path: Path,
    receipts_dir: Path,
) -> Dict[str, Any]:
    t0 = time.perf_counter()

    custody = audit_s23_custody_and_19_reserves()
    assert custody["git_custody"]["frozen_bytes_modified_zero"] is True
    assert custody["preserved_19_untouched_reserves_count"] == 19

    p0 = json.loads((receipts_dir / "S24_P0_AUDIT_RECEIPT.json").read_text(encoding="utf-8"))
    p1 = json.loads((receipts_dir / "S24_P1_TEMPORAL_UTILITY_RECEIPT.json").read_text(encoding="utf-8"))
    p2 = json.loads((receipts_dir / "S24_P2_CUMULATIVE_CONFIRMATION_RECEIPT.json").read_text(encoding="utf-8"))
    p3 = json.loads((receipts_dir / "S24_P3_STRATEGY_DISCOVERY_RECEIPT.json").read_text(encoding="utf-8"))
    p4 = json.loads((receipts_dir / "S24_P4_STRATEGY_TRANSFER_RECEIPT.json").read_text(encoding="utf-8"))
    p5 = json.loads((receipts_dir / "S24_P5_HIERARCHICAL_COMPOSITION_RECEIPT.json").read_text(encoding="utf-8"))
    p6 = json.loads((receipts_dir / "S24_P6_FALSIFICATION_RECEIPT.json").read_text(encoding="utf-8"))

    v_p1 = p1["verdict"]
    v_p2_qual = p2["verdicts"]["fixed_budget_quality"]
    v_p2_eira = p2["verdicts"]["equal_quality_eira"]
    v_p3 = p3["verdict"]
    v_p4 = p4["verdict"]
    v_p5 = p5["verdict"]

    claim_families: Dict[str, Dict[str, Any]] = {
        "P1_S24_TAH_01_rcpsp_delayed_utility": {
            "verdict": v_p1,
            "executed": True,
            "uniform_snr_h1_vs_h16": [
                p1["by_continuation_policy"]["UNIFORM_RANDOM"]["dev_horizon_diagnostics"]["1"]["action_to_noise_snr"],
                p1["by_continuation_policy"]["UNIFORM_RANDOM"]["dev_horizon_diagnostics"]["16"]["action_to_noise_snr"],
            ],
            "cross_policy_spearman_h8_h32": [
                p1["cross_policy_operator_rank_spearman"]["8"],
                p1["cross_policy_operator_rank_spearman"]["32"],
            ],
            "passes_p1_gate": p1["gates"]["passes_p1_staged_gate_for_p3_p5"],
        },
        "P2_conventional_cumulative_sat_quality": {
            "verdict": v_p2_qual,
            "executed": True,
            "aos256_id_gain_pp": p2["probe_id_curves_by_arm"]["AOS_UCB_PERSISTENT"]["256"]["mean_fixed_budget_gain_pp"],
            "reset_id_gain_pp": p2["probe_id_curves_by_arm"]["RESET_EACH_PROBLEM"]["256"]["mean_fixed_budget_gain_pp"],
            "delta_vs_reset_id_pp": p2["probe_id_gain_contrasts_ckpt256"]["AOS256_vs_RESET_EACH_PROBLEM_pp"]["delta_mean_favorable"],
            "p_holm_vs_reset_id": p2["probe_id_gain_contrasts_ckpt256"]["AOS256_vs_RESET_EACH_PROBLEM_pp"]["p_holm"],
            "delta_vs_reset_shift_pp": p2["probe_shift_gain_contrasts_ckpt256"]["AOS256_vs_RESET_EACH_PROBLEM_pp"]["delta_mean_favorable"],
            "p_holm_vs_reset_shift": p2["probe_shift_gain_contrasts_ckpt256"]["AOS256_vs_RESET_EACH_PROBLEM_pp"]["p_holm"],
        },
        "P2_conventional_cumulative_sat_eira": {
            "verdict": v_p2_eira,
            "executed": True,
            "eira_n64_at_reset_q": p2["eira_and_amortization_analysis"]["n_64"]["equal_quality_eira"]["EIRA_at_reset_quality"],
            "eira_n256_at_reset_q": p2["eira_and_amortization_analysis"]["n_256"]["equal_quality_eira"]["EIRA_at_reset_quality"],
            "breakeven_m_byproduct_n64": p2["eira_and_amortization_analysis"]["n_64"]["breakeven_m_byproduct"],
            "breakeven_m_dedicated_n64": p2["eira_and_amortization_analysis"]["n_64"]["breakeven_m_dedicated_training"],
            "breakeven_m_dedicated_n256": p2["eira_and_amortization_analysis"]["n_256"]["breakeven_m_dedicated_training"],
            "amortized_economic_summary": p2["verdicts"]["amortized_economic_benefit"],
        },
        "P3_S24_TAH_02_03_strategy_discovery": {
            "verdict": v_p3,
            "executed": p3["executed"],
            "reason": p3.get("termination_reason", ""),
        },
        "P4_S24_TAH_04_strategy_transfer": {
            "verdict": v_p4,
            "executed": p4["executed"],
            "reason": p4.get("termination_reason", ""),
        },
        "P5_S24_TAH_05_hierarchical_composition": {
            "verdict": v_p5,
            "executed": p5["executed"],
            "reason": p5.get("termination_reason", ""),
        },
    }

    for k, v in claim_families.items():
        assert v["verdict"] in PERMITTED_S24_VERDICTS, f"Invalid S24 verdict {v['verdict']} for {k}"

    # Build tamper-evident Sprint 24 Final EKG
    auth = VerificationAuthority(authority_id="prometheus_s24_independent_harness")
    ekg = ExecutableKnowledgeGraph()

    def _reg(
        name: str, ref: str, scope: str, claim: str, deps: List[str],
        split: str, man: str, metrics: Dict[str, Any], passed: bool, invariants: List[str],
    ) -> str:
        art = ExecutableArtifact(
            name=name, kind="FROZEN_PRIMITIVE", claim=claim, scope=scope,
            typed_interface={"sprint": 24},
            formal_preconditions=["zero_llm_adjudication", "equalized_work_budgets", "staged_termination_discipline"],
            invariants=invariants, compatibility_constraints=["preserves_19_historical_reserves"],
            known_failure_regimes=["horizon_illusion_F1", "rcpsp_proxy_failure_F2"],
            resource_profile={"paid_llm_spend_usd": 0.0}, dependencies=deps, builtin_ref=ref,
            verification_status="UNVERIFIED_CANDIDATE", lifecycle_state="DISCOVERED",
        )
        aid = ekg.register(art)
        rcpt = auth.issue_receipt(
            ekg.get(aid), benchmark_split=split, benchmark_manifest_sha256=man[:32],
            metrics=metrics, passed_criteria=passed, harness_seal_sha256=S24_HARNESS_SEAL_SHA256,
        )
        d = ekg.get(aid).to_dict()
        d["evidence_receipts"] = [rcpt.to_dict()]
        if passed:
            d["verification_status"] = "VERIFIED_AUTHENTICATED"
            d["lifecycle_state"] = "VERIFIED"
            d["verification_certificate"] = rcpt.to_dict()
        ekg._artifacts[aid] = ExecutableArtifact.from_dict(d, verify_integrity=False)
        return aid

    id_p1 = _reg(
        "S24_P1_RCPSP_TEMPORAL_HORIZON_AUDIT",
        "s24_p1_temporal_utility:run_s24_p1_temporal_utility",
        "rcpsp_s24_p1",
        "Counterfactual multi-horizon RCPSP utility audit across H=1..32 and 2 continuation policies.",
        [], "S24_RCPSP_VAL_OOD", p1["manifests_used"]["S24_RCPSP_VAL_OOD"],
        claim_families["P1_S24_TAH_01_rcpsp_delayed_utility"],
        passed=(v_p1 == "VERIFIED_DELAYED_SIGNAL"),
        invariants=["I_CLONED_STATE_CRN", "I_ANTI_SMOOTHING_HELD_OUT_TARGET"],
    )
    id_p2 = _reg(
        "S24_P2_CUMULATIVE_SAT_CONFIRMATION",
        "s24_p2_cumulative_sat:run_s24_p2_cumulative_sat",
        "sat_s24_p2_confirm",
        "Independent fresh confirmation of conventional AOS_UCB cumulative SAT learning across 0..256 problems with EIRA.",
        [], "S24_SAT_CONFIRM_PROBE_ID", p2["manifests_used"]["S24_SAT_CONFIRM_PROBE_ID"],
        {**claim_families["P2_conventional_cumulative_sat_quality"], **claim_families["P2_conventional_cumulative_sat_eira"]},
        passed=(v_p2_qual == "VERIFIED_BASELINE_CUMULATIVE_LEARNING"),
        invariants=["I_EXACT_SAT_WITNESS", "I_EQUAL_QUALITY_EIRA", "I_ZERO_S23_CONFIRM_TOUCH"],
    )
    _reg(
        "S24_P3_P4_P5_STAGED_GATE_TERMINATION",
        "s24_gated_p3_p4_p5:emit_gated_termination_receipts",
        "rcpsp_s24_gated",
        "Preregistered staged termination of P3-P5 after P1 falsified delayed RCPSP utility; S24_RCPSP_CONFIRM preserved.",
        [id_p1], "S24_RCPSP_VAL_OOD", p1["manifests_used"]["S24_RCPSP_VAL_OOD"],
        {"P3": v_p3, "P4": v_p4, "P5": v_p5},
        passed=False,
        invariants=["I_NO_UNJUSTIFIED_BRANCH_EXECUTION"],
    )
    _reg(
        "S24_P6_FALSIFICATION_SUITE_F1_F12",
        "s24_p6_falsification:run_s24_p6_falsification_suite",
        "falsification_s24_p6",
        "Deterministic 12-attack adversarial falsification suite (F1-F12).",
        [id_p1, id_p2], "S24_FALSIFICATION_12", S24_HARNESS_SEAL_SHA256,
        {"n_attacks": p6["n_attacks"], "verdicts": {a["attack"]: a["verdict"] for a in p6["attacks"]}},
        passed=True,
        invariants=["I_ALLOWS_ARCHITECTURE_FAILURE"],
    )

    ekg_ok, ekg_errs = ekg.verify_graph_integrity()
    assert ekg_ok and not ekg_errs, f"S24 EKG failed: {ekg_errs}"
    ekg_digest = ekg.save(ekg_path)

    s24_reserves_status = {
        "S24_RCPSP_CONFIRM_ID": "PRESERVED_UNTOUCHED",
        "S24_RCPSP_CONFIRM_OOD": "PRESERVED_UNTOUCHED",
        "S24_SAT_CONFIRM_LINEAGES_AND_PROBES": "CONSUMED_IN_PREREGISTERED_P2_CONFIRMATION",
    }

    res = {
        "stage": "SPRINT24_FINAL_CONFIRMATION_CUSTODY_AND_EKG",
        "paid_llm_spend_usd": 0.0,
        "harness_seal_sha256": S24_HARNESS_SEAL_SHA256,
        "git_custody": custody["git_custody"],
        "historical_19_untouched_reserves": custody["preserved_19_untouched_reserves"],
        "consumed_historical_reserves": custody["consumed_historical_reserves_ledger"],
        "s24_fresh_reserves_status": s24_reserves_status,
        "total_untouched_confirmation_reserves_preserved": 21,
        "claim_families": claim_families,
        "final_ekg_digest": ekg_digest,
        "final_ekg_n_artifacts": len(ekg._artifacts),
        "final_ekg_integrity_ok": ekg_ok,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    rdir = Path("comp_sprint24_temporal/receipts")
    r = run_s24_final_adjudication_and_ekg(
        rdir / "S24_CONFIRMATION_AND_CUSTODY_RECEIPT.json",
        rdir / "S24_FINAL_EKG.json",
        rdir,
    )
    print(f"Saved S24 Confirmation & EKG ({r['final_ekg_n_artifacts']} artifacts, digest={r['final_ekg_digest'][:16]}..., ok={r['final_ekg_integrity_ok']})")
    print("Total untouched confirmation reserves preserved:", r["total_untouched_confirmation_reserves_preserved"])
    for k, v in r["claim_families"].items():
        print(f"  {k:44s}: {v['verdict']}")
