"""Sprint 27 Adversarial Verification, Custody, EKG Integrity & Epistemic Separation Pytest Suite."""
from __future__ import annotations

import json
from pathlib import Path

from comp_sprint17_composition.s17_ekg import ExecutableKnowledgeGraph
from comp_sprint27_natural.s27_engine import (
    S27KnowledgeDAG,
    build_s27_artifact_from_local_clauses,
    verify_raw_cnf_entailment_independent,
)
from comp_sprint27_natural.s27_p0_audit import audit_s26_custody_and_22_reserves
from comp_sprint27_natural.s27_p1_challenge_benchmark import (
    _alt_and_gate_clauses_4x3,
    _alt_mux4_clauses_redundant,
    _mux4_clauses,
)
from comp_sprint27_natural.s27_p6_translation_pilot import translate_boolean_schema_to_fd4
from comp_sprint27_natural.s27_p7_falsification_and_confirm import _ast_audit_s27_source_tree

RDIR = Path("comp_sprint27_natural/receipts")


def test_s27_custody_27_untouched_reserves_and_zero_frozen_modifications() -> None:
    cust = audit_s26_custody_and_22_reserves()
    assert cust["git_custody"]["parent_aae7afcd7_is_ancestor"] is True
    assert cust["git_custody"]["frozen_bytes_modified_zero"] is True
    assert cust["preserved_22_untouched_reserves_count"] == 22

    final_c = json.loads((RDIR / "S27_CONFIRMATION_AND_CUSTODY_RECEIPT.json").read_text(encoding="utf-8"))
    assert final_c["paid_llm_spend_usd"] == 0.0
    assert final_c["total_untouched_reserves_preserved"] == 27
    assert len(final_c["preserved_5_s27_untouched_reserves"]) == 5
    assert list(final_c["fresh_s27_confirmation_reserves_consumed_once"].keys()) == ["S27_META_CONFIRM"]


def test_s27_semantic_n1_dedup_and_independent_raw_entailment() -> None:
    dag = S27KnowledgeDAG()
    a1 = build_s27_artifact_from_local_clauses(3, ((-3, 1), (-3, 2), (3, -1, -2)), "TOTAL_FUNCTIONAL", [], 8)
    a1_alt = build_s27_artifact_from_local_clauses(3, _alt_and_gate_clauses_4x3(3, 1, 2), "TOTAL_FUNCTIONAL", [], 8)
    a2 = build_s27_artifact_from_local_clauses(4, _mux4_clauses(4, 1, 2, 3), "TOTAL_FUNCTIONAL", [], 16)
    a2_alt = build_s27_artifact_from_local_clauses(4, _alt_mux4_clauses_redundant(4, 1, 2, 3), "TOTAL_FUNCTIONAL", [], 16)
    assert a1 and a1_alt and a2 and a2_alt
    assert dag.classify_and_register(a1)[0] == "N3_NEW_BASE_SCHEMA"
    assert dag.classify_and_register(a1)[0] == "N0_SYNTACTIC_DUPLICATE"
    assert dag.classify_and_register(a1_alt)[0] == "N1_SEMANTIC_DUPLICATE"
    assert dag.classify_and_register(a2)[0] == "N3_NEW_BASE_SCHEMA"
    assert dag.classify_and_register(a2_alt)[0] == "N1_SEMANTIC_DUPLICATE"
    assert len(dag.artifacts) == 2

    # Independent raw-CNF entailment accepts valid law and rejects unsound dropped-clause claim
    raw_cls = ((-3, 1), (-3, 2), (3, -1, -2))
    ok_t, _, _ = verify_raw_cnf_entailment_independent((1, 2, 3), raw_cls, (1, 2, 3), raw_cls, "TOTAL_FUNCTIONAL")
    assert ok_t is True
    ok_f, _, _ = verify_raw_cnf_entailment_independent((1, 2, 3), raw_cls[:2], (1, 2, 3), raw_cls, "TOTAL_FUNCTIONAL")
    assert ok_f is False


def test_s27_f12_invalid_translation_rejected_and_zero_exec_llm() -> None:
    ba = build_s27_artifact_from_local_clauses(2, ((-1, 2), (1, -2)), "TOTAL_FUNCTIONAL", [], 4)
    assert ba is not None
    good, _ = translate_boolean_schema_to_fd4(ba, corrupt_adversarial=False)
    bad, _ = translate_boolean_schema_to_fd4(ba, corrupt_adversarial=True)
    assert good is not None and good.independent_verified is True
    assert bad is None

    ast_res = _ast_audit_s27_source_tree()
    assert ast_res["clean"] is True


def test_s27_all_14_falsification_attacks_and_ekg_integrity() -> None:
    f7 = json.loads((RDIR / "S27_P7_FALSIFICATION_RECEIPT.json").read_text(encoding="utf-8"))
    assert f7["all_14_attacks_passed"] is True
    assert f7["attacks_passed"] == 14

    cf = json.loads((RDIR / "S27_UNTOUCHED_CONFIRM_RESULTS.json").read_text(encoding="utf-8"))
    assert cf["s27_meta_confirm_verdict"] == "VERIFIED_METACOGNITIVE_ACCELERATION"
    assert cf["s27_meta_confirm_eval"]["constant_library_verified_unchanged"] is True

    ekg_path = RDIR / "S27_FINAL_EKG.json"
    ekg = ExecutableKnowledgeGraph.load(ekg_path)
    ok_g, errs_g = ekg.verify_graph_integrity()
    assert ok_g is True and not errs_g
    assert len(ekg._artifacts) == 8
