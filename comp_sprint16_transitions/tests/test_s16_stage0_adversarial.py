"""Sprint 16 Stage 0 Offline Verification & Adversarial Gate Suite (P0, P1, P2, P4, P5 — $0.00 Spend)."""
from __future__ import annotations

from pathlib import Path

from comp_sprint15_causality.s15_benchmarks import build_s15_benchmarks
from comp_sprint16_transitions.s16_benchmarks import build_s16_benchmarks
from comp_sprint16_transitions.s16_knowledge_store import (
    KnowledgeArtifact,
    VerifiedKnowledgeStore,
    build_seed_knowledge_store,
)
from comp_sprint16_transitions.s16_offline_signal_audit import (
    compute_bounded_escape_distance,
    run_offline_discoverability_audit,
)
from comp_sprint16_transitions.s16_p0_closure import (
    RULE_PREDICATES,
    make_matched_filter_selector,
    make_matched_greedy_selector,
    run_instrumented_hw_episode,
)
from comp_sprint16_transitions.s16_sat_observatory import (
    SAT_CONTROL_COVARIATES,
    SAT_MOVE_VARS,
    build_s16_sat_suites,
    collect_sat_counterfactual_dataset,
    sat_naive_base_solver,
    verify_sat_assignment,
)
from comp_sprint16_transitions.s16_transition_observatory import (
    PLUS_CONTROL_COVARIATES,
    PLUS_MOVE_VARS,
    collect_counterfactual_plus_dataset,
    make_within_group_shuffled_dataset,
)


def test_p0_matched_causal_closure_and_dual_resource_accounting() -> None:
    s15, _ = build_s15_benchmarks()
    ten = s15["S15_HW_TEST"][0].tensor

    c_dis = {"candidate_inspections": 0, "speculative_checks": 0}
    c_ora = {"candidate_inspections": 0, "speculative_checks": 0}
    c_grd = {"candidate_inspections": 0, "speculative_checks": 0}

    _, m_dis = run_instrumented_hw_episode(
        ten,
        regime_id="REGIME_B",
        select_fn=make_matched_filter_selector(RULE_PREDICATES["REGIME_B"]["DISABLED"], c_dis),
        counters=c_dis,
        max_op_budget=800,
        seed=0,
    )
    _, m_ora = run_instrumented_hw_episode(
        ten,
        regime_id="REGIME_B",
        select_fn=make_matched_filter_selector(RULE_PREDICATES["REGIME_B"]["DISCOVERED"], c_ora),
        counters=c_ora,
        max_op_budget=800,
        seed=0,
    )
    _, m_grd = run_instrumented_hw_episode(
        ten,
        regime_id="REGIME_B",
        select_fn=make_matched_greedy_selector(RULE_PREDICATES["REGIME_B"]["DISABLED"], c_grd),
        counters=c_grd,
        max_op_budget=800,
        seed=0,
    )

    assert m_dis["bounce_rate"] > 0.10
    assert m_ora["bounce_rate"] == 0.0
    assert m_ora["steps_succeeded"] > m_dis["steps_succeeded"] * 2
    assert m_dis["candidate_inspections"] > 0 and m_dis["speculative_checks"] == 0
    assert m_grd["speculative_checks"] > 0 and m_grd["cpu_sec"] >= 0.0


def test_p1_p2_disjoint_benchmarks_counterfactual_branching_and_exact_d_escape() -> None:
    s15, _ = build_s15_benchmarks()
    s16, _ = build_s16_benchmarks()
    k15 = {(t.tensor.na, t.tensor.nb, t.tensor.nc, t.tensor.tensor_mask) for v in s15.values() for t in v}
    k16 = {(t.tensor.na, t.tensor.nb, t.tensor.nc, t.tensor.tensor_mask) for v in s16.values() for t in v}
    assert len(k15 & k16) == 0, "Sprint 16 tasks must have 0 overlap with Sprint 15!"

    recs = collect_counterfactual_plus_dataset(s16["S16_DEV"][:4], warmup_sec=0.03, plateaus_per_task=2, branches_per_plateau=4, followup_flips=40)
    assert len(recs) >= 16
    shuf = make_within_group_shuffled_dataset(recs, label_key="recovered_to_rank")
    assert sum(r["recovered_to_rank"] for r in shuf) == sum(r["recovered_to_rank"] for r in recs)

    aud = run_offline_discoverability_audit(recs, recs, move_vars=PLUS_MOVE_VARS, control_vars=PLUS_CONTROL_COVARIATES, label_key="recovered_to_rank")
    assert "symbolic_depth2_tree" in aud and "auc_ci95" in aud["l2_linear_all_move_vars"]["hold"]

    # Exact bounded escape distance `d_escape(s)` returns in {1, 2, 3}
    d_esc = compute_bounded_escape_distance(s16["S16_SMALL_EXACT"][0].tensor.init_terms, max_depth=2, max_nodes_depth2=30)
    assert d_esc in (1, 2, 3)


def test_p4_verified_knowledge_store_addressing_composition_and_persistence(tmp_path: Path) -> None:
    store = build_seed_knowledge_store()
    arts = store.list_all()
    assert len(arts) == 4
    by_name = {a.name: a for a in arts}

    # Content-addressed deterministic SHA-256 IDs
    ra = by_name["hw_regime_a_discovered_approx"]
    rb = by_name["hw_regime_b_discovered_exact"]
    gr = by_name["greedy_1step_merge_lookahead"]
    assert ra.artifact_id.startswith("ka_") and len(ra.artifact_id) == 27

    # Scope-incompatible composition (Regime A + Regime B) MUST be blocked
    ok_ab, _ = store.check_compatibility(ra.artifact_id, rb.artifact_id)
    assert ok_ab is False

    # Compatible composition (Regime A + universal greedy lookahead) succeeds
    comp = store.compose(
        ra.artifact_id,
        gr.artifact_id,
        composed_name="regime_a_plus_greedy",
        composed_claim="Combined bounce filter + 1-step merge lookahead",
        composed_operator_source="make_matched_greedy_selector",
        evidence_receipts=[{"sprint": "S15_TRANSFER", "bounce_drop": "4.1x"}],
        measured_costs={"speculative_checks": "O(R+C)"},
    )
    assert comp.verification_status == "COMPOSED_VERIFIED"
    assert set(comp.parent_artifact_ids) == {ra.artifact_id, gr.artifact_id}

    out = tmp_path / "vks.json"
    sha1 = store.save(out)
    loaded = VerifiedKnowledgeStore.load(out)
    assert len(loaded.list_all()) == 5
    assert loaded.get(comp.artifact_id).name == "regime_a_plus_greedy"
    assert loaded.save(tmp_path / "vks2.json") == sha1


def test_p5_sat_exact_verifier_counterfactual_signal_and_solver_sanity() -> None:
    suites, mans = build_s16_sat_suites()
    assert len(suites["SAT_DEV"]) == 15 and len(suites["SAT_VAL"]) == 18
    assert all(len(h) == 64 for h in mans.values())

    inst = suites["SAT_DEV"][0]
    assert verify_sat_assignment(inst, inst.planted_assignment) is True
    # Flipping a variable in an unsatisfied check catches invalid assignments
    bad_assign = [0] + [0] * inst.n_vars
    if verify_sat_assignment(inst, bad_assign):
        bad_assign = [0] + [1] * inst.n_vars
    assert verify_sat_assignment(inst, bad_assign) is False

    ok, meta = sat_naive_base_solver(inst, max_flips=500, seed=0)
    assert isinstance(ok, bool) and meta["flips_used"] <= 500

    cf = collect_sat_counterfactual_dataset(suites["SAT_DEV"][:4], states_per_inst=4, followup_flips=20)
    assert len(cf) >= 30
    aud = run_offline_discoverability_audit(cf, cf, move_vars=SAT_MOVE_VARS, control_vars=SAT_CONTROL_COVARIATES, label_key="improved_unsat")
    assert aud["l2_linear_all_move_vars"]["hold"]["auc"] >= 0.50
