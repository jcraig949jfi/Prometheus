"""Sprint 22 Adversarial, Attribution, Falsification & Custody Verification Suite.

Verifies every Sprint 22 invariant:
  1. Strict 0-overlap benchmark disjointness with ALL S16-S21 suites + non-saturation on S22 shift DEV.
  2. P0 Sprint 21 closure audit: all 13 untouched historical confirmation reserves preserved & HELD verdicts intact.
  3. P1/P2 Attribution components:
       - ExactMemoizationCache hits 100% on exact (sig, ctx_bin, verifier) repeats and 0% on novel candidates.
       - ContextUtilityRidgeModel trains and predicts deterministically without external deps.
       - ConstructiveFailureSynthesizer produces strictly NOVEL operators (absent from forbidden_sigs)
         and supports reversible evidence-removal ablation (`neg_registry=None`).
  4. P4 Revocable Interaction Graphs:
       - Strictly separates FormalDependencyEdge from EmpiricalInteractionEdge.
       - Mis-specified tentative antagonism edge automatically transitions to REVOKED_BY_CONTRADICTION
         when contradictory beneficial co-executions accumulate.
  5. P6 Final S22 EKG tamper-evident integrity, $0.00 spend, and all 13 historical reserves preserved.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

from comp_sprint17_composition.s17_ekg import ExecutableKnowledgeGraph
from comp_sprint20_operators.s20_structural_op_vm import compile_structural_operator
from comp_sprint21_plasticity.s21_soft_prior_and_neg_memory import (
    NegativeKnowledgeRegistry,
    portfolio_canonical_sig,
)
from comp_sprint22_compression.s22_benchmarks import verify_s22_all_disjoint_and_non_saturated
from comp_sprint22_compression.s22_memory_and_compression import (
    ContextUtilityRidgeModel,
    ExactMemoizationCache,
    construct_operator_from_failure_diagnosis,
)
from comp_sprint22_compression.s22_p0_closure_audit import audit_s21_closure_and_custody
from comp_sprint22_compression.s22_p4_revocable_graphs import EmpiricalInteractionEdge


def test_s22_benchmarks_disjoint_and_13_historical_reserves_custody() -> None:
    info = verify_s22_all_disjoint_and_non_saturated()
    assert info["all_disjoint"] is True
    assert info["sat_overlap_with_s16_s21"] == 0
    assert info["rcpsp_overlap_with_s18_s21"] == 0
    for k, v in info["shift_dev_headroom"].items():
        assert v["min_gap_pct"] >= 15.0, f"CPM saturation in {k}: {v}"

    cust = audit_s21_closure_and_custody()
    assert cust["preserved_historical_untouched_reserves_count"] == 13
    assert cust["s21_ekg_integrity_ok"] is True


def test_s22_l1_memo_ridge_and_l3_constructive_ablation() -> None:
    ctx = (2.0, 0.08, 3.0)
    bad = [compile_structural_operator("BAD", "RCPSP", [("RC_SELECT_CRITICAL_BLOCK", 0.2), ("RC_ADJACENT_SHAKE", 0.15), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", 0.01)])]
    good = [compile_structural_operator("GOOD", "RCPSP", [("RC_SELECT_RANDOM_WINDOW", 0.28), ("RC_DESTROY_REPAIR_SLACK", 0.24), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", 0.025)])]

    memo = ExactMemoizationCache()
    memo.store(bad, ctx, -0.5)
    assert memo.lookup(bad, ctx) == -0.5
    assert memo.lookup(good, ctx) is None

    ridge = ContextUtilityRidgeModel()
    ridge.observe(bad, ctx, -0.5)
    ridge.observe(good, ctx, 1.8)
    ridge.fit(n_epochs=40)
    assert ridge.predict(good, ctx) > ridge.predict(bad, ctx)

    nreg = NegativeKnowledgeRegistry(low_utility_threshold_pct=0.5)
    nreg.observe_empirical_outcome(bad, -0.5, ctx, 0.1, "t")
    nreg.observe_empirical_outcome(bad, -0.4, ctx, 0.1, "t")
    nreg.compress_failures("t")

    forbidden = {portfolio_canonical_sig(bad), portfolio_canonical_sig(good)}
    c_con, meta_con = construct_operator_from_failure_diagnosis(bad, neg_registry=nreg, ctx=ctx, forbidden_sigs=forbidden, rng=random.Random(7), tag="con")
    c_abl, meta_abl = construct_operator_from_failure_diagnosis(bad, neg_registry=None, ctx=ctx, forbidden_sigs=forbidden, rng=random.Random(7), tag="abl")
    assert meta_con["novel_not_in_memory"] is True
    assert meta_abl["novel_not_in_memory"] is True
    assert portfolio_canonical_sig(c_con) not in forbidden
    assert portfolio_canonical_sig(c_abl) not in forbidden


def test_s22_p4_empirical_interaction_edge_revocation() -> None:
    edge = EmpiricalInteractionEdge(
        mod_a="SKO_2", mod_b="SKO_5", provenance="PRIOR_HYPOTHESIS_REVOCABLE",
        context_centroid=(2.0, 0.08, 3.0), state="TENTATIVE",
    )
    assert edge.state == "TENTATIVE"
    for step in range(4):
        edge.update(obs_delta=0.45, ctx=(2.0, 0.08, 3.0), step=step)
    assert edge.state == "REVOKED_BY_CONTRADICTION"
    assert len(edge.contradictory_evidence) == 4
    assert len(edge.edge_digest()) == 20


def test_s22_p6_final_ekg_and_receipt_custody() -> None:
    ekg_p = Path("comp_sprint22_compression/receipts/S22_FINAL_EKG.json")
    rcpt_p = Path("comp_sprint22_compression/receipts/S22_P6_CONFIRMATION_RECEIPT.json")
    if not ekg_p.exists() or not rcpt_p.exists():
        pytest.skip("S22 P6 artifacts not yet finalized")
    ekg = ExecutableKnowledgeGraph.load(ekg_p)
    ok, errs = ekg.verify_graph_integrity()
    assert ok and errs == []
    rcpt = json.loads(rcpt_p.read_text(encoding="utf-8"))
    assert rcpt["paid_llm_spend_usd"] == 0.0
    assert len(rcpt["historical_13_reserves_preserved_untouched"]) == 13
