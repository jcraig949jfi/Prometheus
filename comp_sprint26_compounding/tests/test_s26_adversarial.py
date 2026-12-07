"""Sprint 26 Adversarial Unit & Integration Tests (N1 Dedup, DAG Poisoning, F1-F17, Custody & EKG)."""
from __future__ import annotations

import json
from pathlib import Path

from comp_sprint17_composition.s17_ekg import ExecutableKnowledgeGraph
from comp_sprint25_structural.s25_p1_substrate import strip_metadata
from comp_sprint26_compounding.s26_final_adjudication_and_ekg import PERMITTED_S26_VERDICTS
from comp_sprint26_compounding.s26_manifests import build_s26_all_suites
from comp_sprint26_compounding.s26_p1_semantic_novelty import (
    GenerationalKnowledgeDAG,
    S26KnowledgeArtifact,
    build_artifact_from_clauses,
    fast_prime_implicates_bitmask,
)
from comp_sprint25_structural.s25_p2_discovery import compute_prime_implicates_for_forbidden
from comp_sprint26_compounding.s26_p2_generational_discovery import discover_on_raw_task

RECEIPTS_DIR = Path("comp_sprint26_compounding/receipts")


def test_s26_f3_exact_n1_semantic_duplicate_detection_and_bitmask_qm_parity() -> None:
    """F3: Distinct CNF encodings of same Boolean relation (3-clause vs 4-clause NOR) caught as N1."""
    dag = GenerationalKnowledgeDAG()
    nor3 = build_artifact_from_clauses(
        artifact_id="T_NOR3", generation=0, k=3,
        local_clauses=((-2, -3), (-1, -3), (1, 2, 3)),
        relation_class="TOTAL_FUNCTIONAL", required_premises=[], acq_ops=8, acq_wall=0.0,
    )
    nor4 = build_artifact_from_clauses(
        artifact_id="T_NOR4", generation=0, k=3,
        local_clauses=((-1, -2, -3), (-1, -2, 3), (-1, 2, -3), (1, 2, 3)),
        relation_class="TOTAL_FUNCTIONAL", required_premises=[], acq_ops=8, acq_wall=0.0,
    )
    assert nor3 is not None and nor4 is not None
    assert dag.classify_and_register(nor3)[0] == "N3_NEW_BASE_SCHEMA"
    assert dag.classify_and_register(nor4)[0] == "N1_SEMANTIC_DUPLICATE"
    assert len(dag.artifacts) == 1

    # Verify bitmask Quine-McCluskey produces exact equivalent clauses to tuple version
    forb = [(0, 0, 1), (0, 1, 0), (1, 0, 0), (1, 1, 1)]
    assert fast_prime_implicates_bitmask(3, forb) == compute_prime_implicates_for_forbidden(3, forb)


def test_s26_f13_f16_poison_rejection_and_zero_probe_contamination() -> None:
    """F13 & F16: Poisoned/cyclic DAG nodes rejected 100%; probe evaluation never mutates learner DAG."""
    dag = GenerationalKnowledgeDAG()
    suites, _ = build_s26_all_suites()
    for idx, inst in enumerate(suites["S26_CAT_A_DEV_LINEAGES"][:6]):
        discover_on_raw_task(strip_metadata(inst), dag, enable_composition=True, register_updates=True, generation_tag=idx // 3)

    # F13: Inject unsound artifact & child referencing it
    bad = S26KnowledgeArtifact(
        artifact_id="BAD_P", canonical_sha256="a" * 64, generation=1,
        novelty_class="N2_DERIVED_ABSTRACTION", arity_k=3, relation_class="LOCAL_UNSAT",
        clause_lengths_signature=(3,), var_color_profile=(), canonical_clauses=((1, 2, 3),),
        eliminable_specs=[], sat_row_count=0, required_premises=[], dag_depth=0,
        primitive_expansion_clauses_count=1, verification_certificate={},
        acquisition_prim_ops=1, acquisition_wall_sec=0.0,
    )
    assert dag.classify_and_register(bad)[0] == "REJECTED_UNSOUND"
    child = S26KnowledgeArtifact(
        artifact_id="CHILD_P", canonical_sha256="b" * 64, generation=2,
        novelty_class="N2_DERIVED_ABSTRACTION", arity_k=2, relation_class="TOTAL_FUNCTIONAL",
        clause_lengths_signature=(2, 2), var_color_profile=(), canonical_clauses=((1, -2), (-1, 2)),
        eliminable_specs=[], sat_row_count=2, required_premises=["BAD_P"], dag_depth=1,
        primitive_expansion_clauses_count=2, verification_certificate={},
        acquisition_prim_ops=1, acquisition_wall_sec=0.0,
    )
    assert dag.classify_and_register(child)[0] == "REJECTED_INVALID_PREMISE"

    # F16: Clone & evaluate probes -> original DAG bitwise identical
    before = json.dumps(dag.to_dag_json(), sort_keys=True)
    cp = dag.clone()
    for p in suites["S26_CAT_A_DEV_PROBES"][:6]:
        discover_on_raw_task(strip_metadata(p), cp, enable_composition=True, register_updates=False)
    assert json.dumps(dag.to_dag_json(), sort_keys=True) == before


def test_s26_all_18_deliverables_f1_to_f17_and_permitted_verdicts() -> None:
    """Verify all 18 required deliverables exist, F1-F17 all pass, and only permitted S26 verdicts are used."""
    required = [
        Path("comp_sprint26_compounding/SPRINT26_EXPERIMENTAL_CONTRACT.md"),
        Path("comp_sprint26_compounding/SPRINT26_PRIOR_ART_AND_MECHANISM_LEDGER.md"),
        RECEIPTS_DIR / "S26_AI_RESEARCH_PROVENANCE_LEDGER.md",
        RECEIPTS_DIR / "S26_VERIFIED_CAPABILITY_LEDGER.md",
        RECEIPTS_DIR / "S26_P0_AUDIT_RECEIPT.json",
        RECEIPTS_DIR / "S26_P1_SEMANTIC_NOVELTY_RECEIPT.json",
        RECEIPTS_DIR / "S26_P2_GENERATIONAL_DISCOVERY_RECEIPT.json",
        RECEIPTS_DIR / "S26_P3_COMPOUNDING_ABLATION_RECEIPT.json",
        RECEIPTS_DIR / "S26_P4_KNOWLEDGE_ECONOMICS_RECEIPT.json",
        RECEIPTS_DIR / "S26_P5_KNOWLEDGE_GOVERNANCE_RECEIPT.json",
        RECEIPTS_DIR / "S26_P6_GENERALITY_RECEIPT.json",
        RECEIPTS_DIR / "S26_P7_FALSIFICATION_RECEIPT.json",
        RECEIPTS_DIR / "S26_GENERATIONAL_KNOWLEDGE_DAG.json",
        RECEIPTS_DIR / "S26_DISCOVERED_ARTIFACTS_REGISTRY.json",
        RECEIPTS_DIR / "S26_UNIFIED_RESOURCE_LEDGER.json",
        RECEIPTS_DIR / "S26_CONFIRMATION_AND_CUSTODY_RECEIPT.json",
        RECEIPTS_DIR / "S26_FINAL_EKG.json",
        RECEIPTS_DIR / "SPRINT26_RESULTS_AND_EXTERNAL_REVIEW_PACKET.md",
    ]
    for p in required:
        assert p.exists(), f"Missing required S26 deliverable: {p}"

    p7 = json.loads((RECEIPTS_DIR / "S26_P7_FALSIFICATION_RECEIPT.json").read_text(encoding="utf-8"))
    assert p7["all_17_attacks_passed"] is True and p7["attacks_passed"] == 17

    cust = json.loads((RECEIPTS_DIR / "S26_CONFIRMATION_AND_CUSTODY_RECEIPT.json").read_text(encoding="utf-8"))
    for k, v in cust["claim_families"].items():
        assert v["verdict"] in PERMITTED_S26_VERDICTS, f"Invalid S26 verdict {v['verdict']} in {k}"


def test_s26_custody_22_untouched_reserves_and_ekg_integrity() -> None:
    """Verify 0 frozen bytes modified, 22 untouched reserves (21 historical + S26_GOV_CONFIRM), and EKG integrity."""
    cust = json.loads((RECEIPTS_DIR / "S26_CONFIRMATION_AND_CUSTODY_RECEIPT.json").read_text(encoding="utf-8"))
    assert cust["git_custody"]["frozen_bytes_modified_zero"] is True
    assert cust["preserved_21_historical_reserves_count"] == 21
    assert cust["total_untouched_reserves_preserved"] == 22
    assert cust["final_ekg"]["integrity_ok"] is True
    assert cust["final_ekg"]["n_artifacts"] == 8

    ekg = ExecutableKnowledgeGraph.load(RECEIPTS_DIR / "S26_FINAL_EKG.json")
    ok, errs = ekg.verify_graph_integrity()
    assert ok is True and errs == []
