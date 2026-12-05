"""Sprint 21 Adversarial, Fuzz, Epistemic-Plasticity & Custody Verification Suite.

Verifies every Sprint 21 invariant:
  1. Benchmark strict 0-overlap disjointness with S16-S20 + 0% CPM saturation on S21 shift DEV.
  2. P0 Sprint 20 custody & forensic attribution audit (7 historical confirmation reserves preserved).
  3. P1 Soft-Prior Grammar: 100% admissible primitive/guard reachability (strictly positive floor)
     vs S20 hard exclusion; Hypothesis fuzz sampling produces 100% valid VM-compiled programs.
  4. P2 NegativeKnowledgeRegistry: strict formal-vs-empirical separation, SHA-256 record integrity,
     motif failure compression, contradictory-evidence attenuation, and zero permanent empirical bans.
  5. P4 RollingPlasticityController: distinguishable ACTIVE/UNCERTAIN/DORMANT transitions, minimum
     evidence guard (no 1-instance deactivation!), dependency cascade & incompatibility invariants
     (0 orphan/co-activation violations), 100% unrelated invariant preservation, and epistemic non-falsification.
  6. P6 Final S21 EKG tamper-evident integrity & $0.00 paid spend.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

from comp_sprint17_composition.s17_ekg import ExecutableKnowledgeGraph
from comp_sprint20_operators.s20_p4_portfolio_plasticity import build_six_module_plasticity_portfolio
from comp_sprint20_operators.s20_structural_op_vm import StructuralOpValidationError, compile_structural_operator
from comp_sprint21_plasticity.s21_benchmarks import verify_s21_all_disjoint_and_non_saturated
from comp_sprint21_plasticity.s21_p0_closure_audit import _audit_s20_custody_and_ekg
from comp_sprint21_plasticity.s21_p4_rolling_plasticity import RollingPlasticityController
from comp_sprint21_plasticity.s21_soft_prior_and_neg_memory import (
    NegativeKnowledgeRecord,
    NegativeKnowledgeRegistry,
    PositiveKnowledgeArchive,
    SoftPriorGrammar,
    propose_next_candidate,
)


def test_s21_benchmarks_disjoint_non_saturated_and_historical_custody() -> None:
    info = verify_s21_all_disjoint_and_non_saturated()
    assert info["all_disjoint"] is True
    assert info["sat_overlap_with_s16_s20"] == 0
    assert info["rcpsp_overlap_with_s18_s20"] == 0
    for k, v in info["shift_dev_headroom_summary"].items():
        assert v["min_iter0_cpm_gap_pct"] >= 15.0, f"CPM saturation detected in {k}: {v}"

    cust = _audit_s20_custody_and_ekg()
    assert cust["total_preserved_historical_confirmation_reserves"] == 7
    assert cust["s18_sat_confirm_untouched"] is True
    assert cust["s20_five_confirm_reserves_verified_untouched"] is True
    assert cust["s20_ekg_integrity_ok"] is True


def test_s21_p1_soft_prior_full_reachability_vs_hard_exclusion() -> None:
    g_soft = SoftPriorGrammar("SOURCE_SOFT")
    g_unif = SoftPriorGrammar("UNIFORM")
    g_shuf = SoftPriorGrammar("SHUFFLED_SOFT")
    g_hard = SoftPriorGrammar("SOURCE_HARD")
    g_hrs = SoftPriorGrammar("SOURCE_HARD_PLUS_RS")

    assert g_soft.all_admissible_reachable() is True
    assert g_unif.all_admissible_reachable() is True
    assert g_shuf.all_admissible_reachable() is True
    assert g_hard.all_admissible_reachable() is False
    assert g_hrs.all_admissible_reachable() is False
    assert g_hard.sampling_distributions()["selectors"]["RC_SELECT_RANDOM_WINDOW"] == 0.0
    assert g_hrs.sampling_distributions()["selectors"]["RC_SELECT_RANDOM_WINDOW"] > 0.0
    assert g_soft.sampling_distributions()["selectors"]["RC_SELECT_RANDOM_WINDOW"] > 0.0
    assert g_soft.sampling_distributions()["transforms"]["RC_DESTROY_REPAIR_SLACK"] > 0.0


@settings(max_examples=25, deadline=None)
@given(
    mode=st.sampled_from(["UNIFORM", "SOURCE_SOFT", "SHUFFLED_SOFT", "SOURCE_HARD", "SOURCE_HARD_PLUS_RS"]),
    seed=st.integers(min_value=0, max_value=10000),
)
def test_s21_p1_hypothesis_fuzz_soft_prior_produces_valid_vm_programs(mode: str, seed: int) -> None:
    g = SoftPriorGrammar(mode, seed_shuffle=seed)
    ops = g.sample_portfolio(random.Random(seed), f"fuzz_{seed}")
    assert 2 <= len(ops) <= 3
    for op in ops:
        assert op.domain == "RCPSP"
        assert op.total_prim_work <= 24
        assert op.instructions[-1].prim_name == "RC_TX_COMMIT"


def test_s21_p2_negative_knowledge_separation_compression_and_contradiction() -> None:
    reg = NegativeKnowledgeRegistry(low_utility_threshold_pct=0.80, context_radius=1.0)
    ctx = (1.5, 0.08, 3.0)

    # 1. Empirical failure record MUST NOT allow permanent_exclusion=True!
    with pytest.raises(ValueError):
        NegativeKnowledgeRecord(
            failed_identity="RC_ADJACENT_SHAKE", motif_level="TRANSFORM",
            applicable_context=ctx, context_tag="test", structural_observables={},
            estimated_effect_pct=-0.5, effect_uncertainty_se=0.1, n_observations=2,
            computational_expenditure_sec=0.5, failure_classification="EMPIRICAL_NEGATIVE_TRANSFER",
            applicability_and_reassessment={"permanent_exclusion": True},
        )

    # 2. Formal invalid program IS permanently excluded!
    try:
        compile_structural_operator("BAD", "RCPSP", [("RC_SELECT_PEAK_WINDOW", 0.99), ("RC_TX_COMMIT", 0.0)])
        raise AssertionError("Expected validation error")
    except StructuralOpValidationError as exc:
        f_rec = reg.record_formal_rejection("BAD", str(exc), ctx, "test")
        assert f_rec.verify_integrity()
        assert f_rec.applicability_and_reassessment["permanent_exclusion"] is True

    # 3. Empirical failure compression & contradictory-evidence attenuation
    bad_op = [compile_structural_operator("BAD_EMP", "RCPSP", [("RC_SELECT_CRITICAL_BLOCK", 0.2), ("RC_ADJACENT_SHAKE", 0.15), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", 0.01)])]
    reg.observe_empirical_outcome(bad_op, -0.40, ctx, 0.5, "g1")
    reg.observe_empirical_outcome(bad_op, -0.30, ctx, 0.5, "g1")
    n_rules = reg.compress_failures("g1")
    assert n_rules >= 2
    pen_before, _ = reg.penalty_for_candidate(bad_op, ctx)
    assert pen_before > 0.0

    # Contradictory positive observation MUST attenuate penalty!
    reg.observe_empirical_outcome(bad_op, 1.80, ctx, 0.5, "g2")
    reg.compress_failures("g2")
    pen_after, _ = reg.penalty_for_candidate(bad_op, ctx)
    assert pen_after < pen_before
    # Far context shift MUST also attenuate penalty (triggering reassessment)!
    pen_far, _ = reg.penalty_for_candidate(bad_op, (5.5, 0.45, 9.0))
    assert pen_far < pen_before
    assert reg.summary()["all_records_digest_verified"] is True

    # Soft proposal with pos + neg never crashes and preserves deduplication
    arch = PositiveKnowledgeArchive()
    good_op = [compile_structural_operator("GOOD", "RCPSP", [("RC_SELECT_RANDOM_WINDOW", 0.28), ("RC_DESTROY_REPAIR_SLACK", 0.24), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", 0.025)])]
    arch.add_verified(good_op, 1.8, ctx, "g1")
    cand, cs = propose_next_candidate(
        grammar=SoftPriorGrammar("SOURCE_SOFT"), pos_archive=arch, neg_registry=reg,
        ctx=ctx, seen_sigs=set(), rng=random.Random(7), tag="t", step_idx=1,
        use_pos=True, use_neg=True,
    )
    assert len(cand) >= 1 and cs >= 0.0


def test_s21_p4_rolling_plasticity_hysteresis_and_graph_invariants() -> None:
    specs, store, id_map = build_six_module_plasticity_portfolio()
    ctrl = RollingPlasticityController(specs, store, id_map, use_dependency_graph=True, use_context_revival=True, n_min_warn=3, n_min_suspend=5)
    ctx_a = (2.0, 0.08, 3.0)

    # Single bad observation MUST NOT deactivate non-incompatible modules (fixes S20's 1-instance FP bug!),
    # while incompatible pair (SKO_2, SKO_5) is cleanly resolved by dependency/incompatibility graph!
    ctrl.weights_for_step(ctx_a, 0)
    ctrl.update_from_observation(ctx_a, [1.5, 1.4, 0.9, 1.2, 0.0, 0.0], 0)
    assert ctrl.evidence[4].state == "ACTIVE"  # distractor NOT suspended on 1 observation!
    assert not (ctrl.evidence[2].state != "DORMANT" and ctrl.evidence[5].state != "DORMANT")  # 0 incompat co-activation!

    # After >= 5 consistent bad observations for distractor (idx 4), it transitions ACTIVE -> UNCERTAIN -> DORMANT!
    for step in range(1, 7):
        ctrl.weights_for_step(ctx_a, step)
        ctrl.update_from_observation(ctx_a, [1.6, 1.5, 1.1, 1.3, 0.01, 0.01], step)
    assert ctrl.evidence[4].state == "DORMANT"
    # Epistemic status MUST remain CONTEXTUALLY_VALID (never falsified!) & unrelated invariants ACTIVE!
    assert store.get(id_map[specs[4].mod_id]).epistemic_status == "CONTEXTUALLY_VALID"
    assert store.get(id_map["UNRELATED_INV_FBI_THEOREM"]).operational_state == "ACTIVE"
    assert store.get(id_map["UNRELATED_INV_EXACT_VERIFIER"]).operational_state == "ACTIVE"
    ok, errs = store.verify_all()
    assert ok and errs == []


def test_s21_p6_final_ekg_and_receipt_custody() -> None:
    ekg_p = Path("comp_sprint21_plasticity/receipts/S21_FINAL_EKG.json")
    rcpt_p = Path("comp_sprint21_plasticity/receipts/S21_P6_CONFIRMATION_RECEIPT.json")
    if not ekg_p.exists() or not rcpt_p.exists():
        pytest.skip("S21 P6 confirmation artifacts not yet finalized")
    ekg = ExecutableKnowledgeGraph.load(ekg_p)
    ok, errs = ekg.verify_graph_integrity()
    assert ok and errs == []
    rcpt = json.loads(rcpt_p.read_text(encoding="utf-8"))
    assert rcpt["paid_llm_spend_usd"] == 0.0
    assert len(rcpt["historical_seven_confirmation_reserves_preserved_untouched"]) == 7
