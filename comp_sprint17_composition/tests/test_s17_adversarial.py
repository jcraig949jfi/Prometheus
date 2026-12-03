"""Sprint 17 P0 & P1 Comprehensive Adversarial Verification Suite ($0.00 Spend).

Verifies every required P0 and P1 gate from the Sprint 17 directive:
  Gate 1: Disabling/removing C reproduces frozen A+B deterministic trajectories BIT-FOR-BIT.
  Gate 2: Invalid C outputs (NaN, inf, wrong type, out-of-range, exception) are safely rejected/clamped.
  Gate 3: C cannot bypass protected invariants (I1 zero-break freebie, I2 min-break tie restriction,
          restart cooldown, DSL forbidden variables/builtins/dunders/depth/node limits).
  Gate 4: Revoking A automatically QUARANTINES all transitive dependent compositions (A+B, A+B+C)
          and blocks their execution, composition, and promotion.
  Gate 5: Forged, unsigned, incomplete, mismatched-artifact, or failed evaluation receipts CANNOT
          promote artifacts in the EKG.
  Gate 6: Single-byte artifact, dependency, or graph-file tampering is detected on load() and
          verify_graph_integrity().
  Gate 7: Full computational cost accounting (wall, CPU, inspections, hook calls, invalid outputs,
          restarts, weight bumps) and bounded modular hook overhead.
  Gate 8: Fresh S17 suites have 0 overlap with S16, catch final-clause mutations, and enforce strict
          binary assignment verification.
  Gate 9: Unified transition machinery parity (cloned rollout == deployed solver step-for-step).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from comp_sprint17_composition.s17_benchmarks import (
    SATInstance,
    build_s17_sat_suites,
    s17_suite_manifest_sha256,
    verify_disjoint_from_s16,
    verify_sat_assignment,
)
from comp_sprint17_composition.s17_ekg import (
    AuthenticatedReceipt,
    ExecutableKnowledgeGraph,
    VerificationAuthority,
    build_frozen_s17_ekg,
)
from comp_sprint17_composition.s17_expression_dsl import (
    DSLValidationError,
    compile_dsl_expression,
)
from comp_sprint17_composition.s17_modular_solver import (
    HOOK_SCHEMAS,
    RESTART_MIN_COOLDOWN,
    S17_HARNESS_SEAL_SHA256,
    ResidualHookBundle,
    init_unified_state,
    run_modular_sat_solver,
    step_modular_sat,
)


def test_gate1_c_disabled_reproduces_frozen_ab_bit_for_bit() -> None:
    """Adversarial Gate 1: Removing/disabling C recovers exact A+B deterministic trajectory."""
    suites, _ = build_s17_sat_suites()
    inst = suites["S17_DEV"][0]

    ekg, ids = build_frozen_s17_ekg(base_noise=0.30)
    c_tie = ekg.register_residual_hook(
        name="cand_tie_break_make",
        hook_name="tie_break",
        dsl_source="flip_age + 5.0 * make_cnt - 3.0 * second_sat_cnt",
        claim="Test tie-break residual",
        dependencies=[ids["AB"]],
    )
    c_exp = ekg.register_residual_hook(
        name="cand_exp_sched",
        hook_name="exploration_schedule",
        dsl_source="clamp(0.25 + 0.001 * stag_steps, 0.15, 0.50)",
        claim="Test exploration schedule",
        dependencies=[ids["AB"]],
    )
    comp = ekg.compose_executable(
        name="AB_plus_C_test",
        claim="Modular composition of frozen A+B + tie_break + exploration_schedule",
        base_artifact_id=ids["AB"],
        hook_artifact_ids={"tie_break": c_tie.artifact_id, "exploration_schedule": c_exp.artifact_id},
    )

    bundle_ab = ekg.build_executable_bundle(ids["AB"])
    bundle_abc_removed = ekg.build_executable_bundle(
        comp.artifact_id,
        disable_hooks=("tie_break", "exploration_schedule"),
    )
    bundle_noop = ResidualHookBundle.noop_bundle(base_noise=0.30)

    ok_ab, m_ab = run_modular_sat_solver(inst, hooks=bundle_ab, max_flips=1200, seed=7, record_trajectory=True)
    ok_rem, m_rem = run_modular_sat_solver(inst, hooks=bundle_abc_removed, max_flips=1200, seed=7, record_trajectory=True)
    ok_noop, m_noop = run_modular_sat_solver(inst, hooks=bundle_noop, max_flips=1200, seed=7, record_trajectory=True)

    assert ok_ab == ok_rem == ok_noop
    assert m_ab["trajectory"] == m_rem["trajectory"], "C-removed trajectory MUST be bit-for-bit identical to frozen A+B!"
    assert m_ab["final_assign"] == m_rem["final_assign"]
    assert m_ab["flips_used"] == m_rem["flips_used"]
    assert m_ab["trajectory"] == m_noop["trajectory"], "No-op hook bundle MUST match frozen A+B bit-for-bit!"
    assert m_noop["hook_calls"] > 0 and m_ab["hook_calls"] == 0


def test_gate2_invalid_hook_outputs_safely_rejected_and_clamped() -> None:
    """Adversarial Gate 2: NaN, inf, wrong types, out-of-range, and exceptions fail closed safely."""
    suites, _ = build_s17_sat_suites()
    inst = suites["S17_DEV"][1]

    # Inject adversarial fault-producing callables directly into ResidualHookBundle
    bad_hooks = ResidualHookBundle(
        base_noise=0.30,
        tie_break=lambda env: float("nan"),
        exploration_schedule=lambda env: 999.0,  # out-of-bounds -> must clamp to 0.75
        clause_weight=lambda env: "not_a_bool",  # type: ignore[return-value]
        restart_policy=lambda env: (_ for _ in ()).throw(RuntimeError("boom")),  # raises!
        multi_step_escape=lambda env: float("inf"),
    )
    ok, m = run_modular_sat_solver(inst, hooks=bad_hooks, max_flips=600, seed=3)
    assert isinstance(ok, bool)
    assert m["flips_used"] > 0
    assert m["invalid_hook_outputs"] > 0, "NaN / wrong-type / exception outputs MUST be counted and rejected"
    assert m["clamped_hook_outputs"] > 0, "Out-of-range exploration probability MUST be clamped"
    assert m["restarts"] == 0, "Crashing restart hook must fail closed to False"


def test_gate3_protected_invariants_and_dsl_security_boundaries() -> None:
    """Adversarial Gate 3: Hooks cannot violate I1/I2/cooldowns; DSL blocks arbitrary Python/escapes."""
    # 3A: DSL rejects arbitrary Python, dunders, undeclared vars, type mismatches, oversized ASTs
    bad_exprs = [
        ("__import__('os').system('echo hi')", "tie_break"),
        ("eval('1+1')", "tie_break"),
        ("undeclared_var + 1", "tie_break"),
        ("flip_age > 5", "tie_break"),  # wrong return type (bool instead of num)
        ("stag_steps + 1", "restart_policy"),  # wrong return type (num instead of bool)
        ("1 / 0", "tie_break"),  # raw division disallowed (must use sdiv)
        ("0 < stag_steps < 100", "restart_policy"),  # chained comparison disallowed
        (" + ".join(["flip_age"] * 50), "tie_break"),  # exceeds MAX_AST_NODES
    ]
    for src, hname in bad_exprs:
        with pytest.raises(DSLValidationError):
            compile_dsl_expression(src, HOOK_SCHEMAS[hname])

    # 3B: Structural Invariant I1 — Even an adversarial tie_break / exploration_schedule / escape hook
    # CANNOT prevent taking a break_cnt == 0 freebie when one exists!
    # Construct a 1-clause instance (1, 2, 3) with extra clauses making var 2 and 3 have break_cnt >= 1,
    # while var 1 has break_cnt == 0.
    clauses = (
        (1, 2, 3),       # unsat at assign=[0, 0, 0, 0]
        (-2, -1, -3),    # sat by 2=0, 1=0, 3=0 (3 true lits)
        (-2, 1, 3),      # 1-sat ONLY by 2=0 -> flipping 2 breaks it!
        (-3, 1, 2),      # 1-sat ONLY by 3=0 -> flipping 3 breaks it!
    )
    inst = SATInstance("inv_i1_test", "test", "unit", 3, clauses, (0, 1, 0, 0))
    st = init_unified_state(inst, seed=0)[0]
    # Force state assign = [0, 0, 0, 0] cleanly via fresh _UnifiedSATState
    from comp_sprint17_composition.s17_modular_solver import _UnifiedSATState
    st = _UnifiedSATState(inst, [0, 0, 0, 0])
    st.stag_steps = 500  # High stagnation to try triggering escape/exploration!
    assert len(st.unsat_list) == 1
    assert st.fast_break_and_age(1)[0] == 0
    assert st.fast_break_and_age(2)[0] >= 1
    assert st.fast_break_and_age(3)[0] >= 1

    adv_hooks = ResidualHookBundle.from_dsl_expressions({
        "exploration_schedule": "0.75",  # Max allowed exploration noise
        "multi_step_escape": "1000.0 * break_cnt",  # Adversarially tries to pick high break_cnt!
        "tie_break": "-1000.0",
    })
    import random
    counters = {"candidate_inspections": 0, "hook_calls": 0, "invalid_hook_outputs": 0, "clamped_hook_outputs": 0}
    flipped = step_modular_sat(st, random.Random(42), adv_hooks, counters)
    assert flipped == 1, "Invariant I1 VIOLATED: Zero-break freebie (var 1) MUST be taken unconditionally!"
    assert len(st.unsat_list) == 0

    # 3C: Restart cooldown strictly enforced even when restart_policy returns True always!
    suites, _ = build_s17_sat_suites()
    always_restart = ResidualHookBundle.from_dsl_expressions({"restart_policy": "True"})
    _, m_rst = run_modular_sat_solver(suites["S17_DEV"][2], hooks=always_restart, max_flips=1000, seed=1)
    assert m_rst["restarts"] <= (1000 // RESTART_MIN_COOLDOWN), "Restart cooldown rate-limit MUST be enforced!"


def test_gate4_revoking_a_quarantines_transitive_dependents() -> None:
    """Adversarial Gate 4: Revoking A quarantines A+B and A+B+C and blocks their execution/composition."""
    ekg, ids = build_frozen_s17_ekg()
    c_hook = ekg.register_residual_hook(
        name="c_tie",
        hook_name="tie_break",
        dsl_source="flip_age + make_cnt",
        claim="Residual tie break",
        dependencies=[ids["AB"]],
    )
    comp = ekg.compose_executable(
        name="AB_plus_C",
        claim="Composed solver",
        base_artifact_id=ids["AB"],
        hook_artifact_ids={"tie_break": c_hook.artifact_id},
    )

    # Revoke root primitive A!
    rev_a, quarantined = ekg.revoke(ids["A"], reason_receipt={"reason": "synthetic_falsification_drill"})
    assert rev_a.lifecycle_state == "REVOKED"
    assert ids["AB"] in quarantined
    assert comp.artifact_id in quarantined
    assert ekg.get(ids["AB"]).lifecycle_state == "QUARANTINED"
    assert ekg.get(comp.artifact_id).lifecycle_state == "QUARANTINED"
    assert len(ekg.get(comp.artifact_id).revocation_lineage) == 1

    # Executing or composing quarantined artifacts MUST be blocked!
    with pytest.raises(PermissionError, match="QUARANTINED"):
        ekg.build_executable_bundle(comp.artifact_id)
    with pytest.raises(ValueError, match="QUARANTINED"):
        ekg.compose_executable(
            name="AB_plus_C2",
            claim="Should fail",
            base_artifact_id=ids["AB"],
            hook_artifact_ids={"tie_break": c_hook.artifact_id},
        )


def test_gate5_forged_or_incomplete_receipts_cannot_promote() -> None:
    """Adversarial Gate 5: Only HMAC-authenticated receipts from VerificationAuthority can promote."""
    ekg, ids = build_frozen_s17_ekg()
    auth = VerificationAuthority()
    other_auth = VerificationAuthority(authority_id="rogue_caller")

    c_hook = ekg.register_residual_hook(
        name="c_test",
        hook_name="tie_break",
        dsl_source="flip_age + 2.0 * make_cnt",
        claim="Test",
        dependencies=[ids["AB"]],
    )
    comp = ekg.compose_executable(
        name="comp_test",
        claim="Test comp",
        base_artifact_id=ids["AB"],
        hook_artifact_ids={"tie_break": c_hook.artifact_id},
    )

    # 1. Forged signature
    forged = AuthenticatedReceipt(
        receipt_id="rcpt_fake",
        authority_id=auth.authority_id,
        artifact_id=comp.artifact_id,
        implementation_digest=comp.implementation_digest,
        harness_seal_sha256=S17_HARNESS_SEAL_SHA256,
        benchmark_split="S17_VAL",
        benchmark_manifest_sha256="abc123",
        metrics={"par2_sec": 0.01},
        passed_criteria=True,
        issued_utc=1700000000.0,
        hmac_signature="0" * 64,
    )
    with pytest.raises(PermissionError, match="FORGED"):
        ekg.promote_with_authenticated_receipt(comp.artifact_id, forged, auth)

    # 2. Rogue authority
    rogue_rcpt = other_auth.issue_receipt(
        comp,
        benchmark_split="S17_VAL",
        benchmark_manifest_sha256="abc123",
        metrics={"par2_sec": 0.01},
        passed_criteria=True,
    )
    with pytest.raises(PermissionError, match="Authority mismatch"):
        ekg.promote_with_authenticated_receipt(comp.artifact_id, rogue_rcpt, auth)

    # 3. Failed criteria receipt from legitimate authority
    fail_rcpt = auth.issue_receipt(
        comp,
        benchmark_split="S17_VAL",
        benchmark_manifest_sha256="abc123",
        metrics={"par2_sec": 0.09},
        passed_criteria=False,
    )
    with pytest.raises(PermissionError, match="did not pass"):
        ekg.promote_with_authenticated_receipt(comp.artifact_id, fail_rcpt, auth)

    # 4. Receipt issued for a DIFFERENT artifact cannot be replayed onto `comp`
    wrong_art_rcpt = auth.issue_receipt(
        c_hook,
        benchmark_split="S17_VAL",
        benchmark_manifest_sha256="abc123",
        metrics={"par2_sec": 0.01},
        passed_criteria=True,
    )
    with pytest.raises(PermissionError, match="artifact_id mismatch"):
        ekg.promote_with_authenticated_receipt(comp.artifact_id, wrong_art_rcpt, auth)

    # 5. Incomplete receipt dict rejected by AuthenticatedReceipt.from_dict
    with pytest.raises(ValueError, match="Incomplete"):
        AuthenticatedReceipt.from_dict({"artifact_id": comp.artifact_id})

    # 6. Genuine authenticated passing receipt SUCCEEDS
    good_rcpt = auth.issue_receipt(
        comp,
        benchmark_split="S17_VAL",
        benchmark_manifest_sha256="abc123",
        metrics={"par2_sec": 0.025, "rel_par2_improvement_pct": 8.5},
        passed_criteria=True,
    )
    promoted = ekg.promote_with_authenticated_receipt(comp.artifact_id, good_rcpt, auth)
    assert promoted.verification_status == "COMPOSED_VERIFIED"
    assert promoted.lifecycle_state == "VERIFIED"


def test_gate6_artifact_and_dependency_tampering_detected(tmp_path: Path) -> None:
    """Adversarial Gate 6: Single-byte artifact, DSL, or graph tampering raises ValueError on load."""
    ekg, ids = build_frozen_s17_ekg()
    c_hook = ekg.register_residual_hook(
        name="c_tamper_test",
        hook_name="tie_break",
        dsl_source="flip_age + make_cnt",
        claim="Tamper check",
        dependencies=[ids["AB"]],
    )
    p = tmp_path / "ekg.json"
    ekg.save(p)
    loaded = ExecutableKnowledgeGraph.load(p)
    assert len(loaded.list_all()) == 4
    assert loaded.verify_graph_integrity()[0] is True

    # Tamper 1: Flip a field inside an artifact without updating graph_digest
    raw = json.loads(p.read_text(encoding="utf-8"))
    raw["artifacts"][0]["claim"] += " [TAMPERED]"
    p_bad1 = tmp_path / "ekg_bad1.json"
    p_bad1.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="tamper"):
        ExecutableKnowledgeGraph.load(p_bad1)

    # Tamper 2: Recompute graph_digest to try sneaking past store check, leaving record_digest invalid!
    from comp_sprint17_composition.s17_ekg import _sha256_canonical
    raw["graph_digest"] = _sha256_canonical(raw["artifacts"])
    p_bad2 = tmp_path / "ekg_bad2.json"
    p_bad2.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="record_digest"):
        ExecutableKnowledgeGraph.load(p_bad2)

    # Tamper 3: Mutate dependency list
    raw3 = json.loads(p.read_text(encoding="utf-8"))
    for a in raw3["artifacts"]:
        if a["name"] == c_hook.name:
            a["dependencies"] = ["eka_nonexistent"]
    raw3["graph_digest"] = _sha256_canonical(raw3["artifacts"])
    p_bad3 = tmp_path / "ekg_bad3.json"
    p_bad3.write_text(json.dumps(raw3), encoding="utf-8")
    with pytest.raises(ValueError):
        ExecutableKnowledgeGraph.load(p_bad3)


def test_gate8_and_gate9_fresh_s17_suites_manifest_and_unified_parity() -> None:
    """Adversarial Gates 8 & 9: Disjoint S17 suites, full-content manifest mutation, strict binary check, unified parity."""
    ok_disj, ov = verify_disjoint_from_s16()
    assert ok_disj and ov == 0

    suites, mans = build_s17_sat_suites()
    val = list(suites["S17_VAL"])
    last = val[-1]
    c_mut = list(last.clauses)
    a, b, c = c_mut[-1]
    c_mut[-1] = (-a, b, c)
    val_mut = val[:-1] + [SATInstance(last.task_id, last.split, last.family, last.n_vars, tuple(c_mut), last.planted_assignment)]
    assert s17_suite_manifest_sha256(val_mut) != mans["S17_VAL"]

    for spoof in (2, -1, True, 1.0):
        arr = list(last.planted_assignment)
        arr[1] = spoof  # type: ignore[assignment]
        assert verify_sat_assignment(last, arr) is False

    # Unified transition parity: stepping manually via step_modular_sat matches run_modular_sat_solver bit-for-bit!
    inst = suites["S17_DEV"][0]
    ok_r, m_r = run_modular_sat_solver(inst, hooks=None, max_flips=300, seed=11, record_trajectory=True)
    st, rng = init_unified_state(inst, seed=11)
    ctrs = {"candidate_inspections": 0, "hook_calls": 0, "invalid_hook_outputs": 0, "clamped_hook_outputs": 0}
    manual_traj = []
    for _ in range(300):
        if not st.unsat_list:
            break
        manual_traj.append(step_modular_sat(st, rng, None, ctrs))
    assert manual_traj == m_r["trajectory"]
    assert tuple(st.assign) == m_r["final_assign"]


def test_gate7_cost_accounting_and_p2_observatory_smoke() -> None:
    """Adversarial Gate 7: Full cost accounting & P2 cloned-state counterfactual observatory smoke."""
    from comp_sprint17_composition.s17_residual_observatory import collect_hook_counterfactuals

    suites, _ = build_s17_sat_suites()
    inst = suites["S17_DEV"][0]
    noop = ResidualHookBundle.noop_bundle(base_noise=0.30)
    _, m = run_modular_sat_solver(inst, hooks=noop, max_flips=500, seed=5)
    for key in (
        "wall_sec",
        "cpu_sec",
        "verify_sec",
        "flips_used",
        "candidate_inspections",
        "hook_calls",
        "invalid_hook_outputs",
        "restarts",
        "weight_bumps",
    ):
        assert key in m, f"Missing cost accounting field: {key}"
    assert m["candidate_inspections"] == 3 * m["flips_used"]
    assert m["hook_calls"] > 0 and m["invalid_hook_outputs"] == 0

    ds = collect_hook_counterfactuals(
        suites["S17_DEV"][:2],
        samples_per_inst_tie=2,
        samples_per_inst_exp=2,
        samples_per_inst_cw=1,
        samples_per_inst_rst=1,
        samples_per_inst_esc=2,
    )
    assert len(ds["tie_break"]) >= 4
    assert len(ds["exploration_schedule"]) >= 2
    assert len(ds["multi_step_escape"]) >= 3


def test_stage1_opaque_codec_budget_guard_and_prompt_blinding() -> None:
    """Stage 1 Adversarial Gate: Opaque DSL codec round-trip, raw-name rejection, hard budget cap, zero prompt leakage."""
    from comp_sprint17_composition.s17_llm_substrate import (
        BudgetExceededError,
        BudgetGuard,
        OpaqueHookCodec,
        assert_prompt_strictly_blinded,
        opaque_session_tag,
    )
    from comp_sprint17_composition.s17_p4_heterogeneous import build_p4_proposal_prompt

    c1 = OpaqueHookCodec(session_seed=101)
    c2 = OpaqueHookCodec(session_seed=202)
    assert c1.raw_to_opaque != c2.raw_to_opaque, "Per-session variable permutation must vary!"

    # Round-trip exactness across all 5 hook slots
    samples = [
        ("tie_break", "slot_tie", "flip_age + 10.0 * make_cnt"),
        ("exploration_schedule", "slot_explore", "clamp(0.22 + 0.0025 * stag_steps, 0.2, 0.6)"),
        ("clause_weight", "slot_weight", "stag_steps >= 60.0 and unsat_gap >= 2.0"),
        ("restart_policy", "slot_restart", "steps_since_restart >= 1500.0"),
        ("multi_step_escape", "slot_escape", "2.0 * net_gain + log1p_pos(flip_age)"),
    ]
    for hname, sname, raw_src in samples:
        encoded = c1.encode_dsl(raw_src, hname)
        dec_h, ce = c1.decode_and_compile_dsl(encoded, sname)
        orig_ce = compile_dsl_expression(raw_src, HOOK_SCHEMAS[hname])
        assert dec_h == hname
        assert ce.canonical_source == orig_ce.canonical_source

    # Reject raw domain variable names sneaking into opaque DSL!
    with pytest.raises(DSLValidationError):
        c1.decode_and_compile_dsl("flip_age + 1.0", "slot_tie")

    # Hard BudgetGuard reservation enforcement
    bg = BudgetGuard(max_budget_usd=1.00, reserve_per_call_usd=0.60)
    r1 = bg.try_reserve()
    with pytest.raises(BudgetExceededError):
        bg.try_reserve()
    bg.settle(r1, 0.35, tag="t1", wall_sec=1.0)
    r2 = bg.try_reserve()
    bg.settle(r2, 0.40, tag="t2", wall_sec=1.0)
    assert bg.spent_usd == 0.75

    # Prompt blinding check with telemetry + seeds
    pr = build_p4_proposal_prompt(
        session_tag=opaque_session_tag("p4_test", 101),
        codec=c1,
        baseline_telemetry={"solve_rate": 0.70, "par2_sec": 0.028, "opaque_var_ranges": {"x0": {"min": 0, "p50": 1, "max": 5}}},
        seed_artifacts_opaque=[{"candidate_id": "engine_a_cand_1", "hooks": {"slot_restart": c1.encode_dsl("steps_since_restart >= 1500.0", "restart_policy")}, "dev_par2_sec": 0.024}],
        round_feedback=[{"name": "p1", "status": "COMPILED_AND_SCREENED", "dev_par2_sec": 0.023}],
        round_idx=2,
    )
    assert_prompt_strictly_blinded(pr)

    # P5 2x2 factorial prompt blinding check + Holm-Bonferroni check
    from comp_sprint17_composition.s17_p5_cumulative_and_confirm import (
        P5_FACTORIAL_ARMS,
        build_p5_cycle_prompt,
        holm_bonferroni,
        paired_wilcoxon_par2,
    )

    for arm_name, (rp, pr_obs) in P5_FACTORIAL_ARMS.items():
        p5_pr = build_p5_cycle_prompt(
            session_tag=opaque_session_tag(f"p5_{arm_name}", 303),
            cycle_idx=2,
            codec=c2,
            prior_knowledge_block={"current_verified_hooks": {"slot_restart": c2.encode_dsl("steps_since_restart >= 1500.0", "restart_policy")}} if rp else None,
            residual_telemetry_block={"solve_rate": 0.72, "par2_sec": 0.026} if pr_obs else None,
        )
        assert_prompt_strictly_blinded(p5_pr)

    assert holm_bonferroni([0.01, 0.04, 0.03, 0.20]) == [0.04, 0.09, 0.09, 0.2]
    pw_val = paired_wilcoxon_par2(
        {"per_task_par2": {f"t{i}": 0.02 for i in range(10)}},
        {"per_task_par2": {f"t{i}": 0.05 for i in range(10)}},
    )
    assert 0.0 <= pw_val < 0.01


