"""Sprint 18 Adversarial & Integrity Verification Suite ($0.00 Spend).

Verifies all P0–P5 invariants:
  1. Fresh `S18_SAT` suites have 0 overlap with S16 & S17; `S18_RCPSP` verifier rejects precedence
     violations, capacity violations, non-int/negative start times, and catches manifest mutations.
  2. P0 exact independent lineage permutation & Mann-Whitney statistics + S17 EKG & OOD gate integrity.
  3. P1 Adaptive Transition Observatory tracks policy digests, computes drift, and skips refresh on low drift.
  4. P2 Knowledge Plasticity strictly separates factual validity (`epistemic_status`) from operational
     usefulness (`operational_state`): decay/deactivation/supersession NEVER falsifies; verifier-owned
     authenticated falsification revokes and quarantines transitive dependents; revival is reversible.
  5. P4 RCPSP modular solver enforces 100% feasibility under adversarial hooks, shares `s17_expression_dsl`,
     and recovers frozen `ILS_LFT_FBI` bit-for-bit when hooks are disabled.
  6. P5 Cognitive Resource Allocator enforces budget caps and reliably routes toward high-productivity substrates.
"""
from __future__ import annotations

import pytest

from comp_sprint17_composition.s17_ekg import VerificationAuthority, build_frozen_s17_ekg
from comp_sprint17_composition.s17_expression_dsl import DSLValidationError, compile_dsl_expression
from comp_sprint18_plasticity.s18_adaptive_observatory import (
    AdaptiveTransitionObservatory,
    compute_landscape_drift,
    policy_architecture_digest,
)
from comp_sprint18_plasticity.s18_benchmarks import (
    RCPSPInstance,
    build_s18_rcpsp_suites,
    build_s18_sat_suites,
    s18_rcpsp_manifest_sha256,
    verify_rcpsp_schedule,
    verify_s18_sat_disjoint_from_s16_and_s17,
)
from comp_sprint18_plasticity.s18_knowledge_plasticity import PlasticKnowledgeGraph
from comp_sprint18_plasticity.s18_p0_closure import exact_mann_whitney_u, exact_two_sample_permutation_p
from comp_sprint18_plasticity.s18_rcpsp_domain import (
    RCPSP_HOOK_SCHEMAS,
    RCPSPHookBundle,
    run_modular_rcpsp_solver,
    run_rcpsp_baseline_single_pass,
)
from comp_sprint18_plasticity.s18_resource_allocator import CognitiveResourceAllocator


def test_s18_benchmarks_disjoint_and_rcpsp_exact_verifier_spoof_rejection() -> None:
    ok_disj, ov = verify_s18_sat_disjoint_from_s16_and_s17()
    assert ok_disj and ov == 0

    rc_suites, rc_mans = build_s18_rcpsp_suites()
    inst = rc_suites["S18_RCPSP_DEV"][0]
    ok, mk, _ = run_rcpsp_baseline_single_pass(inst, "SSGS_LFT_FBI")
    assert ok and mk >= inst.critical_path_lb

    # Get valid start times to construct targeted adversarial spoofs
    ok_m, mk_m, m_m = run_modular_rcpsp_solver(inst, hooks=None, max_iters=5, seed=0, record_trajectory=True)
    assert ok_m and mk_m >= inst.critical_path_lb
    starts = list(m_m["best_starts"])
    assert verify_rcpsp_schedule(inst, starts)[0] is True

    # Spoof 1: Non-int / negative start time
    bad_neg = list(starts)
    bad_neg[1] = -1
    assert verify_rcpsp_schedule(inst, bad_neg)[0] is False
    bad_flt = list(starts)
    bad_flt[1] = float(starts[1])  # type: ignore[assignment]
    assert verify_rcpsp_schedule(inst, bad_flt)[0] is False

    # Spoof 2: Precedence violation (force all jobs to start at t=0!)
    all_zero = [0] * inst.n_jobs
    assert verify_rcpsp_schedule(inst, all_zero)[0] is False

    # Spoof 3: Resource capacity violation (construct tiny 2-job instance exceeding capacity if parallel)
    tiny = RCPSPInstance(
        task_id="cap_spoof",
        split="test",
        family="unit",
        n_jobs=4,
        n_resources=1,
        capacities=(5,),
        durations=(0, 3, 3, 0),
        demands=((0,), (4,), (4,), (0,)),
        successors=((1, 2), (3,), (3,), ()),
        predecessors=((), (0,), (0,), (1, 2)),
        critical_path_lb=3,
    )
    assert verify_rcpsp_schedule(tiny, [0, 0, 0, 3])[0] is False  # 4 + 4 = 8 > cap 5!
    assert verify_rcpsp_schedule(tiny, [0, 0, 3, 6])[0] is True

    # Manifest mutation check
    dev_l = list(rc_suites["S18_RCPSP_DEV"])
    last = dev_l[-1]
    d_mut = list(last.durations)
    d_mut[1] += 1
    mut_inst = RCPSPInstance(
        last.task_id, last.split, last.family, last.n_jobs, last.n_resources,
        last.capacities, tuple(d_mut), last.demands, last.successors, last.predecessors, last.critical_path_lb,
    )
    assert s18_rcpsp_manifest_sha256(dev_l[:-1] + [mut_inst]) != rc_mans["S18_RCPSP_DEV"]


def test_s18_p0_lineage_level_exact_statistics() -> None:
    p_sep = exact_two_sample_permutation_p([10.0, 11.0, 12.0], [1.0, 2.0, 3.0])
    assert p_sep["exact_two_sided_p"] == 0.1  # 2 / C(6,3) = 2/20 = 0.10
    mw = exact_mann_whitney_u([10.0, 11.0, 12.0], [1.0, 2.0, 3.0])
    assert mw["u_stat"] == 9.0 and mw["exact_two_sided_p"] == 0.1


def test_s18_p1_adaptive_observatory_versioning_and_drift_skip() -> None:
    s18_sat, mans = build_s18_sat_suites()
    obs = AdaptiveTransitionObservatory("barthel_3sat", mans["S18_SAT_DEV"], drift_threshold=0.50)
    sub = s18_sat["S18_SAT_DEV"][:4]
    snap0, d0, _ = obs.observe(sub, {}, mode="ADAPTIVE_REFRESH", samples_per_inst=2)
    assert snap0.refresh_mode == "INITIAL_FULL" and d0 == 1.0
    assert snap0.source_policy_digest == policy_architecture_digest("barthel_3sat", {})

    # Re-observing IDENTICAL policy under high drift threshold MUST skip refresh cleanly!
    snap1, d1, _ = obs.observe(sub, {}, mode="ADAPTIVE_REFRESH", samples_per_inst=2)
    assert snap1.refresh_mode == "ADAPTIVE_SKIPPED_LOW_DRIFT"
    assert snap1.refreshed_hooks == []
    assert d1 < 0.50


def test_s18_p2_plasticity_orthogonality_compression_and_authenticated_revocation() -> None:
    ekg, ids = build_frozen_s17_ekg()
    auth = VerificationAuthority()
    pkg = PlasticKnowledgeGraph(ekg, dormancy_threshold=0.25)

    art = pkg.register_plastic_hook(
        name="epistatic_cw",
        hook_name="clause_weight",
        dsl_source="stag_steps >= 40.0",
        claim="Contextually valid weight schedule",
        dependencies=[ids["AB"]],
        epistatic_status_unused=None,  # check clean signature below
    ) if False else pkg.register_plastic_hook(
        name="epistatic_cw",
        hook_name="clause_weight",
        dsl_source="stag_steps >= 40.0",
        claim="Contextually valid weight schedule",
        dependencies=[ids["AB"]],
        epistemic_status="CONTEXTUALLY_VALID",
        activation_preconditions=["has_weight_reader:True"],
        initial_relevance=0.35,
    )
    # Decay to DORMANT: MUST NOT classify as FALSIFIED_REVOKED!
    pkg.update_relevance(art.artifact_id, empirical_gain=-0.02, context_snapshot=["has_weight_reader:False"], decay_factor=0.5)
    m = pkg.get_meta(art.artifact_id)
    assert m.operational_state == "DORMANT"
    assert m.epistemic_status == "CONTEXTUALLY_VALID"

    # Context retrieval surfaces dormant revival ONLY when precondition is met!
    assert len(pkg.retrieve_for_context(["has_weight_reader:False"])) == 0
    ret = pkg.retrieve_for_context(["has_weight_reader:True"])
    assert len(ret) == 1 and ret[0]["revival_candidate"] is True

    # Revive cleanly
    pkg.revive_artifact(art.artifact_id, reason="Context matched")
    assert pkg.get_meta(art.artifact_id).operational_state == "ACTIVE"

    # Compose dependent artifact, then verify unauthenticated revocation is blocked and authenticated revocation quarantines!
    comp = ekg.compose_executable(
        name="AB_plus_epistatic_cw",
        claim="Test dep",
        base_artifact_id=ids["AB"],
        hook_artifact_ids={"clause_weight": art.artifact_id},
    )
    # Register metadata for comp
    pkg._meta[comp.artifact_id] = pkg.get_meta(ids["AB"]).__class__(artifact_id=comp.artifact_id)

    rogue = VerificationAuthority(authority_id="rogue")
    rogue_rcpt = rogue.issue_receipt(art, benchmark_split="VAL", benchmark_manifest_sha256="abc", metrics={"err": 1}, passed_criteria=False)
    with pytest.raises(PermissionError):
        pkg.verifier_revoke_falsified(art.artifact_id, rogue_rcpt, auth)

    bad_pass_rcpt = auth.issue_receipt(art, benchmark_split="VAL", benchmark_manifest_sha256="abc", metrics={"ok": 1}, passed_criteria=True)
    with pytest.raises(ValueError, match="passed_criteria=False"):
        pkg.verifier_revoke_falsified(art.artifact_id, bad_pass_rcpt, auth)

    fals_rcpt = auth.issue_receipt(art, benchmark_split="VAL", benchmark_manifest_sha256="abc", metrics={"counterexample": True}, passed_criteria=False)
    _, q_ids = pkg.verifier_revoke_falsified(art.artifact_id, fals_rcpt, auth)
    assert comp.artifact_id in q_ids
    assert pkg.get_meta(art.artifact_id).epistemic_status == "FALSIFIED_REVOKED"
    with pytest.raises(PermissionError):
        pkg.revive_artifact(art.artifact_id, reason="Should be blocked after falsification")


def test_s18_p4_rcpsp_bit_for_bit_recovery_and_dsl_isolation() -> None:
    rc_suites, _ = build_s18_rcpsp_suites()
    inst = rc_suites["S18_RCPSP_DEV"][1]

    # Shared DSL blocks arbitrary Python in RCPSP hooks
    with pytest.raises(DSLValidationError):
        compile_dsl_expression("__import__('os').system('x')", RCPSP_HOOK_SCHEMAS["rcpsp_swap_bias"])

    # Bit-for-bit identical trajectory when hooks disabled vs frozen None
    ok1, mk1, m1 = run_modular_rcpsp_solver(inst, hooks=None, max_iters=25, seed=4, record_trajectory=True)
    ok2, mk2, m2 = run_modular_rcpsp_solver(inst, hooks=RCPSPHookBundle(), max_iters=25, seed=4, record_trajectory=True)
    assert ok1 and ok2 and mk1 == mk2
    assert m1["trajectory"] == m2["trajectory"]
    assert m1["best_starts"] == m2["best_starts"]

    # Adversarial extreme hooks STILL guarantee 100% exact RCPSP feasibility!
    adv = RCPSPHookBundle.from_dsl_expressions({
        "rcpsp_priority_score": "1000.0 * duration",
        "rcpsp_perturbation_rate": "999.0",  # clamped to 0.45
        "rcpsp_restart_policy": "True",      # rate-limited cooldown >= 25
        "rcpsp_swap_bias": "-1000.0 * swap_count",
    })
    ok_a, mk_a, m_a = run_modular_rcpsp_solver(inst, hooks=adv, max_iters=30, seed=4)
    assert ok_a and mk_a >= inst.critical_path_lb and m_a["restarts"] <= 1


def test_s18_p5_resource_allocator_budget_and_routing() -> None:
    alloc = CognitiveResourceAllocator(
        ("GOOD", "BAD"),
        expected_costs={"GOOD": 1.0, "BAD": 1.0},
        exploration_c=0.25,
    )
    rem = 10.0
    counts = {"GOOD": 0, "BAD": 0}
    while rem >= 1.0:
        pick = alloc.select_substrate(rem)
        assert pick is not None
        counts[pick] += 1
        rem -= 1.0
        alloc.record_outcome(pick, actual_cost=1.0, verified_gain=(10.0 if pick == "GOOD" else 0.0))
    assert counts["GOOD"] > counts["BAD"] * 2
    assert alloc.select_substrate(0.5) is None  # Respects budget cap!


def test_s18_rcpsp_confirmation_receipt_and_ekg_integrity() -> None:
    import json
    from pathlib import Path
    from comp_sprint17_composition.s17_ekg import ExecutableKnowledgeGraph

    ekg_path = Path("comp_sprint18_plasticity/receipts/S18_RCPSP_FINAL_EKG.json")
    rcpt_path = Path("comp_sprint18_plasticity/receipts/S18_P4_RCPSP_CONFIRMATION_RECEIPT.json")
    assert ekg_path.exists() and rcpt_path.exists()

    ekg = ExecutableKnowledgeGraph.load(ekg_path)
    ok, errs = ekg.verify_graph_integrity()
    assert ok and errs == []

    rcpt = json.loads(rcpt_path.read_text(encoding="utf-8"))
    assert rcpt["paid_llm_spend_usd"] == 0.0
    assert rcpt["exact_c_removal_verified"] == {"S18_RCPSP_CONFIRM_ID": True, "S18_RCPSP_CONFIRM_OOD": True}
    assert rcpt["sat_confirm_splits_still_untouched"] == ["S18_SAT_CONFIRM_ID", "S18_SAT_CONFIRM_OOD"]
    for split_key in ("confirm_id", "confirm_ood"):
        for bd in rcpt[split_key]["by_budget"].values():
            for ev in bd["results"].values():
                assert ev["all_feasible"] is True
    # Verify honest pre-registered gate preservation (neither cleared >= 1.5% makespan / >= 8% CPM gap)
    assert rcpt["promotion_decisions"]["ILS_PLUS_C_WINNER"]["ekg_status"] == "HELD_BELOW_PRE_REGISTERED_THRESHOLD"
    assert rcpt["promotion_decisions"]["SAT_PRINCIPLES_TRANSFER_ONLY"]["ekg_status"] == "HELD_BELOW_PRE_REGISTERED_THRESHOLD"
