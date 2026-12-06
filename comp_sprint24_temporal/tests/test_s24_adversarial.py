"""Sprint 24 Adversarial & Integrity Unit Tests.

Verifies:
  1. S23 P5 exact factorial arithmetic reconciliation (`reconstructed_G111 == observed_G111`).
  2. Equal-quality EIRA calculation sanity (faster equal-quality curve gives EIRA > 1.0; identical gives 1.0).
  3. Staged termination gate integrity: when P1 fails, P3/P4/P5 receipts MUST record `executed=False`
     and `verdict=NOT_EXECUTED_GATE_FAILED` and `S24_RCPSP_CONFIRM_ID/OOD` remain untouched.
  4. Custody & tamper-evident EKG integrity: 19 historical + 2 S24 RCPSP = 21 untouched reserves,
     $0.00 spend, 0 frozen bytes modified, `S24_FINAL_EKG.json` verified with 0 errors, all verdicts permitted.
"""
from __future__ import annotations

import json
from pathlib import Path

from comp_sprint17_composition.s17_ekg import ExecutableKnowledgeGraph
from comp_sprint24_temporal.s24_final_adjudication_and_ekg import PERMITTED_S24_VERDICTS
from comp_sprint24_temporal.s24_p0_audit import reconcile_s23_arithmetic_and_f10
from comp_sprint24_temporal.s24_p2_cumulative_sat import _compute_eira_equal_quality


def test_p0_s23_p5_factorial_exact_reconciliation() -> None:
    rec = reconcile_s23_arithmetic_and_f10()["item6_p5_factorial_reconciliation"]["exact_decomposition_of_G111"]
    assert abs(rec["reconstructed_G111"] - rec["observed_G111"]) < 1e-3
    assert abs(rec["excess_over_additive_null"] - (rec["observed_G111"] - rec["singleton_additive_null"])) < 1e-3


def test_equal_quality_eira_math() -> None:
    # Identical curves -> EIRA == 1.0
    q = [2.0, 4.0, 6.0, 8.0, 10.0, 12.0] + [12.0] * 12
    c = [0.01 * (i + 1) for i in range(18)]
    r_eq = _compute_eira_equal_quality(q, c, q, c)
    assert abs(r_eq["EIRA_at_reset_quality"] - 1.0) < 1e-6

    # Experienced curve reaches reset's k=6 quality (12.0) at k=2 -> EIRA == 0.06 / 0.02 == 3.0!
    q_fast = [6.0, 12.0, 15.0, 18.0, 20.0, 22.0] + [22.0] * 12
    r_fast = _compute_eira_equal_quality(q_fast, c, q, c)
    assert abs(r_fast["EIRA_at_reset_quality"] - 3.0) < 1e-6


def test_s24_staged_gate_termination_custody_and_ekg() -> None:
    rdir = Path("comp_sprint24_temporal/receipts")
    p1 = json.loads((rdir / "S24_P1_TEMPORAL_UTILITY_RECEIPT.json").read_text(encoding="utf-8"))
    conf = json.loads((rdir / "S24_CONFIRMATION_AND_CUSTODY_RECEIPT.json").read_text(encoding="utf-8"))

    assert conf["paid_llm_spend_usd"] == 0.0
    assert conf["git_custody"]["frozen_bytes_modified_zero"] is True
    assert len(conf["historical_19_untouched_reserves"]) == 19
    assert conf["consumed_historical_reserves"]["S23_SHIFT_CONFIRM_A_B_C"]["original_verdict_preserved"] == "HELD"
    assert conf["consumed_historical_reserves"]["S23_SHIFT_CONFIRM_A_B_C"]["reopened_in_s24"] is False

    if not p1["gates"]["passes_p1_staged_gate_for_p3_p5"]:
        for fn in (
            "S24_P3_STRATEGY_DISCOVERY_RECEIPT.json",
            "S24_P4_STRATEGY_TRANSFER_RECEIPT.json",
            "S24_P5_HIERARCHICAL_COMPOSITION_RECEIPT.json",
        ):
            d = json.loads((rdir / fn).read_text(encoding="utf-8"))
            assert d["executed"] is False
            assert d["verdict"] == "NOT_EXECUTED_GATE_FAILED"
        assert conf["s24_fresh_reserves_status"]["S24_RCPSP_CONFIRM_ID"] == "PRESERVED_UNTOUCHED"
        assert conf["s24_fresh_reserves_status"]["S24_RCPSP_CONFIRM_OOD"] == "PRESERVED_UNTOUCHED"

    for k, v in conf["claim_families"].items():
        assert v["verdict"] in PERMITTED_S24_VERDICTS, f"Invalid verdict for {k}: {v['verdict']}"

    ekg = ExecutableKnowledgeGraph.load(rdir / "S24_FINAL_EKG.json")
    ok, errs = ekg.verify_graph_integrity()
    assert ok and not errs, f"S24 EKG integrity failed: {errs}"
