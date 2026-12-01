"""Sprint 16 P0A + Stage 0 Adversarial & Integrity Verification Suite ($0.00 Spend)."""
from __future__ import annotations

import json
from pathlib import Path
import pytest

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
from comp_sprint16_transitions.s16_sat_baselines import KNOWN_SAT_BASELINES, evaluate_sat_selector
from comp_sprint16_transitions.s16_sat_observatory import (
    SAT_CONTROL_COVARIATES,
    SAT_MOVE_VARS,
    OpaqueFeatureCodec,
    SATInstance,
    build_s16_sat_suites,
    collect_sat_counterfactual_dataset,
    sat_naive_base_solver,
    sat_suite_manifest_sha256,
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
        ten, regime_id="REGIME_B", select_fn=make_matched_filter_selector(RULE_PREDICATES["REGIME_B"]["DISABLED"], c_dis), counters=c_dis, max_op_budget=800, seed=0
    )
    _, m_ora = run_instrumented_hw_episode(
        ten, regime_id="REGIME_B", select_fn=make_matched_filter_selector(RULE_PREDICATES["REGIME_B"]["DISCOVERED"], c_ora), counters=c_ora, max_op_budget=800, seed=0
    )
    _, m_grd = run_instrumented_hw_episode(
        ten, regime_id="REGIME_B", select_fn=make_matched_greedy_selector(RULE_PREDICATES["REGIME_B"]["DISABLED"], c_grd), counters=c_grd, max_op_budget=800, seed=0
    )

    assert m_dis["bounce_rate"] > 0.10
    assert m_ora["bounce_rate"] == 0.0
    assert m_ora["steps_succeeded"] > m_dis["steps_succeeded"] * 2
    assert m_dis["candidate_inspections"] > 0 and m_dis["speculative_checks"] == 0
    assert m_grd["speculative_checks"] > 0 and m_grd["cpu_sec"] >= 0.0


def test_p0a_sat_full_manifest_mutation_and_strict_binary_verifier() -> None:
    suites, mans = build_s16_sat_suites()
    # Harder Stage 1 suites exist and span diverse families (75..100 ID, 105..125 OOD)
    assert min(x.n_vars for x in suites["SAT_SEALED_ID"]) >= 80
    assert max(x.n_vars for x in suites["SAT_SEALED_OOD"]) >= 125
    assert len({x.family for x in suites["SAT_VAL"]}) == 3

    # P0A Fix A Regression Test: Mutating the FINAL clause MUST change manifest hash!
    val_list = list(suites["SAT_VAL"])
    h_orig = sat_suite_manifest_sha256(val_list)
    assert h_orig == mans["SAT_VAL"]
    last = val_list[-1]
    c_last = list(last.clauses)
    a, b, c = c_last[-1]
    c_last[-1] = (-a, b, c)
    mutated = SATInstance(last.task_id, last.split, last.family, last.n_vars, tuple(c_last), last.planted_assignment)
    val_mut = val_list[:-1] + [mutated]
    assert sat_suite_manifest_sha256(val_mut) != h_orig, "Final-clause mutation MUST break manifest!"

    # P0A Fix B Regression Test: Non-binary assignment values (2, -1, True, 1.0) MUST be rejected!
    inst = val_list[0]
    assert verify_sat_assignment(inst, inst.planted_assignment) is True
    for spoof_val in (2, -1, True, 1.0):
        spoof = list(inst.planted_assignment)
        spoof[1] = spoof_val  # type: ignore[assignment]
        assert verify_sat_assignment(inst, spoof) is False, f"Non-binary spoof {spoof_val!r} MUST be rejected!"


def test_p0a_three_way_bounded_escape_distance_and_disjoint_benchmarks() -> None:
    s15, _ = build_s15_benchmarks()
    s16, _ = build_s16_benchmarks()
    k15 = {(t.tensor.na, t.tensor.nb, t.tensor.nc, t.tensor.tensor_mask) for v in s15.values() for t in v}
    k16 = {(t.tensor.na, t.tensor.nb, t.tensor.nc, t.tensor.tensor_mask) for v in s16.values() for t in v}
    assert len(k15 & k16) == 0

    recs = collect_counterfactual_plus_dataset(s16["S16_DEV"][:3], warmup_sec=0.03, plateaus_per_task=2, branches_per_plateau=4, followup_flips=30)
    shuf = make_within_group_shuffled_dataset(recs, label_key="recovered_to_rank")
    assert sum(r["recovered_to_rank"] for r in shuf) == sum(r["recovered_to_rank"] for r in recs)

    # P0A Fix D: Three-way reachability explicitly detects SEARCH_CENSORED when cap is tiny!
    ten = s16["S16_SMALL_EXACT"][0].tensor
    res_full = compute_bounded_escape_distance(ten.init_terms, max_depth=2, max_nodes_depth2=300)
    assert res_full["status"] in ("ESCAPE_WITNESSED", "NO_ESCAPE_WITHIN_DEPTH", "SEARCH_CENSORED")
    # Force cap=1 on a state with no depth-1 drop (if any) -> must never falsely return NO_ESCAPE_WITHIN_DEPTH when capped!
    if res_full["status"] != "ESCAPE_WITNESSED" or res_full["distance"] != 1:
        res_cap = compute_bounded_escape_distance(ten.init_terms, max_depth=2, max_nodes_depth2=1)
        if res_cap["status"] != "ESCAPE_WITNESSED":
            assert res_cap["status"] == "SEARCH_CENSORED" and res_cap["capped"] is True


def test_p0a_vks_tamper_detection_unverified_compose_and_unlearning_lifecycle(tmp_path: Path) -> None:
    store = build_seed_knowledge_store()
    by_name = {a.name: a for a in store.list_all()}
    ra = by_name["hw_regime_a_discovered_approx"]
    rb = by_name["hw_regime_b_discovered_exact"]
    gr = by_name["greedy_1step_merge_lookahead"]

    assert ra.artifact_id.startswith("ka_") and ra.evidence_id.startswith("ev_") and ra.record_digest.startswith("rd_")
    assert store.check_compatibility(ra.artifact_id, rb.artifact_id)[0] is False

    # P0A Fix C: compose() MUST start COMPOSED_UNVERIFIED!
    comp = store.compose(
        ra.artifact_id, gr.artifact_id, composed_name="regime_a_plus_greedy", composed_claim="Combined filter + greedy", composed_operator_source="make_matched_greedy_selector"
    )
    assert comp.verification_status == "COMPOSED_UNVERIFIED"
    assert comp.lifecycle_state == "DISCOVERED"
    assert comp.verification_certificate is None

    # Promotion requires verifier receipt -> attaches certificate!
    promoted = store.promote_with_certificate(comp.artifact_id, verifier_receipt={"bounce_drop": "4.1x", "p": 1.3e-5})
    assert promoted.verification_status == "COMPOSED_VERIFIED"
    assert promoted.lifecycle_state == "VERIFIED"
    assert promoted.verification_certificate and promoted.verification_certificate.startswith("cert_")

    # Graceful unlearning lifecycle: DORMANT -> REVOKED blocks further composition
    revoked = store.transition_lifecycle(gr.artifact_id, new_lifecycle="REVOKED", reason_receipt={"reason": "wall_clock_regression"})
    assert revoked.lifecycle_state == "REVOKED" and revoked.verification_status == "REVOKED_FALSIFIED"
    assert store.check_compatibility(ra.artifact_id, revoked.artifact_id)[0] is False

    # Tamper detection on disk: modifying confidence/evidence MUST raise ValueError on load()!
    p_vks = tmp_path / "vks.json"
    store.save(p_vks)
    loaded = VerifiedKnowledgeStore.load(p_vks)
    assert len(loaded.list_all()) == 5

    raw = json.loads(p_vks.read_text(encoding="utf-8"))
    raw["artifacts"][0]["confidence"]["tampered"] = True
    p_bad = tmp_path / "vks_tampered.json"
    p_bad.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="tamper"):
        VerifiedKnowledgeStore.load(p_bad)


def test_p0a_opaque_codec_permutation_and_p2a_known_sat_baselines() -> None:
    c1 = OpaqueFeatureCodec(episode_seed=1)
    c2 = OpaqueFeatureCodec(episode_seed=2)
    assert len(c1.opaque_vars) == 10  # 8 real + 2 distractors
    assert c1.opaque_to_raw != c2.opaque_to_raw, "Per-episode feature permutation must vary across episodes!"

    suites, _ = build_s16_sat_suites()
    ev = evaluate_sat_selector(suites["SAT_VAL"][:4], KNOWN_SAT_BASELINES["PROBSAT_CB23"], wall_limit_sec=0.03, seeds=(0,))
    assert 0.0 <= ev["solve_rate"] <= 1.0 and ev["par2_sec"] >= 0.0


def test_p3a_p4_sat_prompts_zero_semantic_or_arm_leakage() -> None:
    from comp_sprint16_transitions.s16_sat_discovery_runner import (
        P3A_LLM_ARMS,
        _opaque_session_tag,
        build_p3a_compile_prompt,
        build_p3a_none_prompt,
        build_p3a_predict_prompt,
    )

    forbidden = (
        "SAT", "WALKSAT", "PROBSAT", "CLAUSE", "BREAK_CNT", "MAKE_CNT", "FLIP_AGE",
        "NET_GAIN", "SHUFFLED", "MEMORYLESS", "CUMULATIVE", "BARTHEL",
    )
    rows = [{"group": 0, **{f"f{i}": i for i in range(10)}, "outcome_improved": 1}]
    for arm in P3A_LLM_ARMS:
        otag = _opaque_session_tag("p3a", arm, 1)
        p1 = build_p3a_predict_prompt(rows, otag)
        p2 = build_p3a_compile_prompt(
            [{"claim": {"statement": "s", "score_expr": "f0 - f1"}, "verifier_receipt": {"within_group_pairwise_acc": 0.75, "within_group_pw_ci95": [0.6, 0.9], "auc": 0.78}}],
            otag,
        )
        p3 = build_p3a_none_prompt(otag, 1)
        for p in (p1, p2, p3):
            up = p.upper()
            for bad in forbidden:
                assert bad not in up, f"Semantic/arm leak {bad!r} found in P3A prompt!"
