"""Sprint 24 Gated Termination Receipts for P3, P4, and P5.

Strictly enforces the preregistered P1 staged termination gate:
  If `S24_P1_TEMPORAL_UTILITY_RECEIPT.json` reports `passes_p1_staged_gate_for_p3_p5 == False`,
  P3 (Autonomous Executable Strategy Discovery), P4 (Strategy Transfer), and P5 (Hierarchical
  Composition & Selective Revision) MUST NOT execute and MUST record explicit
  `NOT_EXECUTED_GATE_FAILED` receipts while preserving `S24_RCPSP_CONFIRM_ID/OOD` untouched.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict


def emit_gated_termination_receipts(receipts_dir: Path) -> Dict[str, Any]:
    t0 = time.perf_counter()
    p1 = json.loads((receipts_dir / "S24_P1_TEMPORAL_UTILITY_RECEIPT.json").read_text(encoding="utf-8"))
    p1_passed = bool(p1["gates"]["passes_p1_staged_gate_for_p3_p5"])
    assert not p1_passed, "P1 gate passed unexpectedly; run full P3-P5 instead of termination emitter."

    u_diag = p1["by_continuation_policy"]["UNIFORM_RANDOM"]["dev_horizon_diagnostics"]
    u_id16 = p1["by_continuation_policy"]["UNIFORM_RANDOM"]["val_id_predicting_target_H16"]
    a_ood16 = p1["by_continuation_policy"]["FROZEN_AOS_UCB"]["val_ood_predicting_target_H16"]

    evidence = {
        "p1_verdict": p1["verdict"],
        "p1_gate_passed": False,
        "uniform_snr_h1_vs_h16": [u_diag["1"]["action_to_noise_snr"], u_diag["16"]["action_to_noise_snr"]],
        "cross_policy_spearman_h8_h16_h32": {
            "8": p1["cross_policy_operator_rank_spearman"]["8"],
            "16": p1["cross_policy_operator_rank_spearman"]["16"],
            "32": p1["cross_policy_operator_rank_spearman"]["32"],
        },
        "uniform_val_id_h16_vs_h1_regret_pct": u_id16["instance_level_contrasts"]["H16_vs_H1_regret"]["rel_improvement_pct_over_B"],
        "uniform_val_id_h16_vs_h1_p_holm": u_id16["instance_level_contrasts"]["H16_vs_H1_regret"]["p_holm"],
        "aos_val_ood_h1_vs_h16_regrets": [
            a_ood16["models"]["TRAIN_H1"]["mean_counterfactual_regret_pct"],
            a_ood16["models"]["TRAIN_H16"]["mean_counterfactual_regret_pct"],
        ],
        "s24_rcpsp_confirm_reserves_preserved_untouched": True,
    }

    specs = [
        (
            "S24_P3_STRATEGY_DISCOVERY_RECEIPT.json",
            "SPRINT24_P3_AUTONOMOUS_EXECUTABLE_STRATEGY_DISCOVERY",
            "Terminated by preregistered P1 staged gate: counterfactual multi-horizon RCPSP audit (H=1..32 across 2 continuation policies) falsified predictable delayed operator utility (SNR dropped 6x from H=1 to H=16, cross-policy agreement vanished at H=8/32, and delayed models failed to beat H=1 or SHUFFLED on unseen VAL_ID/VAL_OOD).",
        ),
        (
            "S24_P4_STRATEGY_TRANSFER_RECEIPT.json",
            "SPRINT24_P4_STRATEGY_TRANSFER_AND_DELAYED_CREDIT_ATTRIBUTION",
            "Terminated by preregistered P1/P3 staged gate: no verified delayed-utility substrate or discovered strategy library cleared P1/P3; S24_RCPSP_CONFIRM_ID/OOD preserved 100% untouched.",
        ),
        (
            "S24_P5_HIERARCHICAL_COMPOSITION_RECEIPT.json",
            "SPRINT24_P5_HIERARCHICAL_COMPOSITION_AND_SELECTIVE_REVISION",
            "Terminated by preregistered P1/P3/P4 staged gate: hierarchy development strictly prohibited unless flat discovered strategies outperform resource-matched random and conventional baselines.",
        ),
    ]

    written = {}
    for fname, stage, reason in specs:
        payload = {
            "stage": stage,
            "paid_llm_spend_usd": 0.0,
            "executed": False,
            "verdict": "NOT_EXECUTED_GATE_FAILED",
            "termination_reason": reason,
            "gating_evidence_from_p1": evidence,
            "elapsed_wall_sec": round(time.perf_counter() - t0, 4),
        }
        p = receipts_dir / fname
        p.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        written[fname] = payload["verdict"]
    return written


if __name__ == "__main__":
    w = emit_gated_termination_receipts(Path("comp_sprint24_temporal/receipts"))
    print("Emitted gated termination receipts:", w)
