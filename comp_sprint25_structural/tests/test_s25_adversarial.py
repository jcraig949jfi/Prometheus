"""Sprint 25 Adversarial Unit & Integration Tests (Custody, F1-F14, Invariance, Soundness & EKG)."""
from __future__ import annotations

import json
import random
from pathlib import Path

from comp_sprint17_composition.s17_ekg import ExecutableKnowledgeGraph
from comp_sprint25_structural.s25_exact_solver import RawCNF, verify_cnf_assignment
from comp_sprint25_structural.s25_p1_substrate import (
    build_s25_all_suites,
    scramble_cnf_isomorphic,
    strip_metadata,
)
from comp_sprint25_structural.s25_p2_discovery import (
    DiscoveredSchema,
    discover_schemas_on_raw_cnf,
    schema_canonical_sha256,
    verify_schema_independently,
)
from comp_sprint25_structural.s25_p3_executable_abstraction import (
    compile_schema_library,
    execute_compiled_abstraction_solver,
    load_compiled_library_from_registry,
)
from comp_sprint25_structural.s25_final_adjudication_and_ekg import PERMITTED_S25_VERDICTS

RECEIPTS_DIR = Path("comp_sprint25_structural/receipts")


def test_s25_f7_exact_representation_invariance() -> None:
    """F7: Canonical schema discovery & solving must be 100% invariant to var perm, polarity flip & clause shuffle."""
    suites, _ = build_s25_all_suites()
    compiled_lib, _ = load_compiled_library_from_registry(RECEIPTS_DIR / "S25_DISCOVERED_ARTIFACTS_REGISTRY.json")
    rng = random.Random(20261206_99001)

    for inst in suites["S25_STRUCT_DEV"][:6]:
        raw0 = strip_metadata(inst)
        base_shas = set(discover_schemas_on_raw_cnf(raw0, max_k=3)["library"].keys())
        base_res, _ = execute_compiled_abstraction_solver(raw0, compiled_lib, enabled=True)
        for _ in range(3):
            sc_cls, _ = scramble_cnf_isomorphic(raw0.n_vars, raw0.clauses, None, rng)
            raw_sc = RawCNF(raw0.n_vars, sc_cls)
            assert set(discover_schemas_on_raw_cnf(raw_sc, max_k=3)["library"].keys()) == base_shas
            sc_res, _ = execute_compiled_abstraction_solver(raw_sc, compiled_lib, enabled=True)
            assert sc_res.status == base_res.status
            if sc_res.status == "SAT":
                assert sc_res.assignment is not None
                assert verify_cnf_assignment(raw_sc.n_vars, raw_sc.clauses, sc_res.assignment)


def test_s25_f5_f8_invalid_and_poisoned_schemas_rejected() -> None:
    """F5 & F8: Broken parity, tampered truth tables, and poisoned registries must be 100% rejected."""
    _, verified = load_compiled_library_from_registry(RECEIPTS_DIR / "S25_DISCOVERED_ARTIFACTS_REGISTRY.json")
    xor_ref = next(s for s in verified if s.arity_k == 3 and len(s.eliminable_specs) == 3)

    bad_broken = DiscoveredSchema(
        "TEST_BAD_BROKEN", schema_canonical_sha256(3, xor_ref.canonical_clauses[:3], "TOTAL_FUNCTIONAL"),
        3, (3, 3, 3), "TOTAL_FUNCTIONAL", xor_ref.canonical_clauses[:3], xor_ref.eliminable_specs,
        "PROPOSED", {}, 1, 0, {}, 100,
    )
    bad_tt = DiscoveredSchema(
        "TEST_BAD_TT", xor_ref.canonical_sha256, 3, (3, 3, 3, 3), "TOTAL_FUNCTIONAL",
        xor_ref.canonical_clauses, [{**xor_ref.eliminable_specs[0], "truth_table_bits": [1, 1, 1, 0]}],
        "PROPOSED", {}, 1, 0, {}, 100,
    )
    assert verify_schema_independently(bad_broken)[0] is False
    assert verify_schema_independently(bad_tt)[0] is False

    poisoned_lib = compile_schema_library(list(verified) + [bad_broken, bad_tt])
    assert poisoned_lib.rejected_at_compile == 2
    assert len(poisoned_lib.schemas_by_sha) == len(verified)


def test_s25_receipts_f1_to_f14_and_strict_verdicts() -> None:
    """Verify all P2-P6 receipts, 14/14 falsification pass, F12/F13 KADA checks, and strictly permitted verdicts."""
    p2 = json.loads((RECEIPTS_DIR / "S25_P2_AUTONOMOUS_DISCOVERY_RECEIPT.json").read_text(encoding="utf-8"))
    p3 = json.loads((RECEIPTS_DIR / "S25_P3_EXECUTABLE_ABSTRACTION_RECEIPT.json").read_text(encoding="utf-8"))
    p4 = json.loads((RECEIPTS_DIR / "S25_P4_STRUCTURAL_TRANSFER_RECEIPT.json").read_text(encoding="utf-8"))
    p5 = json.loads((RECEIPTS_DIR / "S25_P5_KNOWLEDGE_ASSISTED_DISCOVERY_RECEIPT.json").read_text(encoding="utf-8"))
    p6 = json.loads((RECEIPTS_DIR / "S25_P6_FALSIFICATION_RECEIPT.json").read_text(encoding="utf-8"))
    cust = json.loads((RECEIPTS_DIR / "S25_CONFIRMATION_AND_CUSTODY_RECEIPT.json").read_text(encoding="utf-8"))

    assert p2["paid_llm_spend_usd"] == 0.0 and p2["p2_gate_pass"] is True
    assert p3["zero_exec_or_eval"] is True and p3["p3_gate_pass"] is True
    assert p4["total_soundness_errors"] == 0 and p4["exact_solution_memoization_total_hits"] == 0 and p4["p4_gate_pass"] is True
    assert p5["p5_primary_gate_pass"] is True
    assert p5["primary_evaluation"]["f12_matched_expressivity_exact_schema_agreement"] is True
    assert p5["primary_evaluation"]["f13_all_stage2_shas_absent_from_stage1"] is True
    assert p6["all_14_attacks_passed"] is True and p6["attacks_passed"] == 14

    for cf_name, cf_val in cust["claim_families"].items():
        assert cf_val["verdict"] in PERMITTED_S25_VERDICTS, f"Disallowed verdict in {cf_name}: {cf_val['verdict']}"


def test_s25_custody_21_historical_reserves_and_ekg_integrity() -> None:
    """Verify all 21 historical confirmation reserves untouched, 0 frozen bytes modified, and S25 EKG integrity."""
    cust = json.loads((RECEIPTS_DIR / "S25_CONFIRMATION_AND_CUSTODY_RECEIPT.json").read_text(encoding="utf-8"))
    assert cust["git_custody"]["frozen_bytes_modified_zero"] is True
    assert cust["preserved_21_historical_reserves_count"] == 21
    assert cust["final_ekg"]["integrity_ok"] is True
    assert cust["final_ekg"]["n_artifacts"] == 7

    ekg = ExecutableKnowledgeGraph.load(RECEIPTS_DIR / "S25_FINAL_EKG.json")
    ok, errs = ekg.verify_graph_integrity()
    assert ok is True and errs == []
