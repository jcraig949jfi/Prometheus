"""Sprint 15 Stage 0 Offline Adversarial & Gate Verification Suite (P0–P4, $0.00 Spend)."""
from __future__ import annotations

from comp_sprint10_alphatensor.s10_benchmarks import make_matmul_tensor
from comp_sprint10_alphatensor.s10_core import verify_bilinear_decomp
from comp_sprint14_blind_scientist.s14_benchmarks import build_s14_benchmarks
from comp_sprint15_causality.s15_benchmarks import build_s15_benchmarks
from comp_sprint15_causality.s15_epistemic_verifier import (
    EpistemicClaim,
    verify_empirical_prediction_claim,
    verify_proven_finite_domain_claim,
    verify_structural_epistemic_claim,
)
from comp_sprint15_causality.s15_factorial_runner import (
    P3_ARMS,
    P4_ARMS,
    _opaque_tag,
    build_p3_compile_prompt,
    build_p3_conjecture_prompt,
    build_p4_compile_prompt,
    build_p4_conjecture_prompt,
    build_p4_unguided_prompt,
)
from comp_sprint15_causality.s15_hidden_world import (
    HW_STEP_VARS,
    ORACLE_REGIME_A_PLUGIN_SOURCE,
    WRONG_RULE_CONTROL_PLUGIN_SOURCE,
    collect_hw_step_datasets,
    eval_hidden_world_plugin,
)
from comp_sprint15_causality.s15_rref_saturation import (
    RREF_SATURATED_BASE_SHA256,
    EnforcedSaturatedRunner,
)
from comp_sprint15_causality.s15_trajectory_observatory import (
    TraceFreeBaseline,
    collect_saturated_trajectories,
    make_stratified_shuffled_trajectories,
)


def test_p0_epistemic_verifier_separates_universal_identity_empirical_and_proven_claims() -> None:
    # 1. Universal linear-algebra identity MUST be mathematically valid yet FAIL trace-discovery gate!
    cl_univ = EpistemicClaim(
        claim_id="t_univ",
        statement="bucket_slice_rank <= min(bucket_factor_rank_p, bucket_factor_rank_q)",
        claim_kind="structural",
        quantifier="forall_buckets",
        precondition="bucket_size >= 1",
        assertion="bucket_slice_rank <= min(bucket_factor_rank_p, bucket_factor_rank_q)",
    )
    r_u = verify_structural_epistemic_claim(cl_univ, n_admissible=60, seed=11)
    assert r_u["classification"] == "UNIVERSAL_IDENTITY"
    assert r_u["mathematically_valid"] is True
    assert r_u["passes_trace_discovery_gate"] is False
    assert r_u["admissible_hold_rate"] == 1.0
    assert r_u["admissible_falsifiability_rate"] == 0.0

    # 2. Model-authored external Z3 script MUST be spoof-rejected
    cl_spoof = EpistemicClaim(
        claim_id="t_spoof",
        statement="spoof",
        claim_kind="structural",
        quantifier="forall_decomps",
        precondition="True",
        assertion="rank >= 1",
        external_z3_script="from z3 import *; s = Solver(); s.add(False)",
    )
    assert verify_structural_epistemic_claim(cl_spoof)["classification"] == "SPOOF_REJECTED"

    # 3. HiddenWorld empirical association vs shuffled null + covariate-only rejection
    suites, _ = build_s15_benchmarks()
    dev_r, dev_s, hold_r = collect_hw_step_datasets(suites["S15_HW_DEV"][:3], suites["S15_HW_VAL"][:4], regime_id="REGIME_A", seeds=(0,))
    cl_true = EpistemicClaim(
        claim_id="t_hw_true",
        statement="Exact hidden rule",
        claim_kind="empirical_prediction",
        quantifier="heldout_states",
        precondition="True",
        assertion="(new_fac_wt % 2 == 0) and (shared_wt >= 3)",
    )
    r_real = verify_empirical_prediction_claim(cl_true, dev_r, hold_r, allowed_vars=HW_STEP_VARS, label_key="bounced", use_stratum_control=False)
    r_shuf = verify_empirical_prediction_claim(cl_true, dev_s, dev_s, allowed_vars=HW_STEP_VARS, label_key="bounced", use_stratum_control=False)
    assert r_real["classification"] == "EMPIRICAL_ASSOCIATION"
    assert r_real["passes_trace_discovery_gate"] is True
    assert r_real["heldout_balanced_acc"] == 1.0
    assert r_shuf["passes_trace_discovery_gate"] is False

    # 4. Explicit PROVEN_DOMAIN_CLAIM path separated from sampling
    r_prov = verify_proven_finite_domain_claim("t_prov", "all 2x2 F_2 matrices", lambda: (True, 16, None))
    assert r_prov["classification"] == "PROVEN_DOMAIN_CLAIM"
    assert r_prov["mathematically_valid"] is True
    assert r_prov["passes_trace_discovery_gate"] is False


def test_p1_rref_saturated_base_exact_hardkill_and_zero_model_code_off() -> None:
    ten = make_matmul_tensor(2, 2, 2)
    assert len(RREF_SATURATED_BASE_SHA256) == 64

    with EnforcedSaturatedRunner(hard_kill_grace_sec=0.25) as runner:
        # OFF executes 0 lines of model code
        r_off = runner.run_task(ten, inject_operator=False, time_limit_sec=0.10, seed=0)
        assert r_off["valid"] is True
        assert r_off["error"] is None
        assert r_off["meta"]["plugin_telemetry"]["injected"] is False
        assert r_off["meta"]["plugin_telemetry"]["hook_calls"] == 0

        # Infinite-loop timing attack MUST be hard-killed by OS watchdog
        loop_plugin = "def on_init(terms, na, nb, nc, rng):\n    while True:\n        pass\n"
        r_hk = runner.run_task(ten, inject_operator=True, plugin_source=loop_plugin, time_limit_sec=0.10, seed=0)
        assert r_hk["hard_killed"] is True

        # Exactness-corrupting plugin MUST be rejected without corrupting final solution
        corrupt_plugin = "def on_init(terms, na, nb, nc, rng):\n    return [(1, 1, 1)]\n"
        r_cor = runner.run_task(ten, inject_operator=True, plugin_source=corrupt_plugin, time_limit_sec=0.10, seed=0)
        assert r_cor["valid"] is True
        assert r_cor["meta"]["plugin_telemetry"]["hook_rejected_invalid"] >= 1


def test_p2_stratified_shuffle_and_covariate_only_rejection() -> None:
    suites, _ = build_s15_benchmarks()
    tr = collect_saturated_trajectories(suites["S15_DEV"][:3], time_limit_sec=0.15, seeds=(0,))
    assert len(tr) >= 50
    sh = make_stratified_shuffled_trajectories(tr, seed=7)
    assert len(sh) == len(tr)
    assert sum(r["stalled_next_100"] for r in sh) == sum(r["stalled_next_100"] for r in tr)

    tf = TraceFreeBaseline().fit(tr)
    ev = tf.evaluate(tr)
    assert ev["balanced_acc"] >= 0.50

    # Covariate-only rule (`elapsed_pct >= 50`) MUST be rejected by P0/P2 gate
    cl_cov = EpistemicClaim(
        claim_id="t_cov_only",
        statement="elapsed_pct >= 50",
        claim_kind="empirical_prediction",
        quantifier="heldout_states",
        precondition="True",
        assertion="elapsed_pct >= 50",
    )
    r_cov = verify_empirical_prediction_claim(cl_cov, tr, tr, use_stratum_control=True)
    assert r_cov["classification"] == "COVARIATE_ONLY_REJECTED"
    assert r_cov["passes_trace_discovery_gate"] is False


def test_p3_p4_prompts_strictly_blinded_zero_arm_or_rule_leakage() -> None:
    forbidden_universal = (
        "SHUFFLED", "ARM_A", "ARM_B", "ARM_C", "ARM_D", "ARM_E", "ARM_F",
        "HW_REAL", "HW_SHUFFLED", "HW_UNGUIDED", "REGIME_A", "REGIME_B",
        "new_fac_wt % 2", "shared_wt >= 3", "HIDDEN", "TRAP",
    )
    sample_hw = [{"features": {k: 1 for k in HW_STEP_VARS}, "bounced": 0, "op_cost": 1}]
    sample_tr = [{"features": {"na": 9, "nb": 9, "nc": 9, "rank": 40, "init_rank": 60, "elapsed_pct": 50, "flip_degree": 30, "mean_wt_x10": 31}, "stalled_next_100": 1}]

    for arm in P4_ARMS:
        otag = _opaque_tag("p4", arm, 1)
        p_c = build_p4_conjecture_prompt(sample_hw, otag)
        p_u = build_p4_unguided_prompt(otag, 1)
        p_comp = build_p4_compile_prompt(
            [{"claim": {"statement": "s", "assertion": "mode == 1"}, "verifier_receipt": {"heldout_balanced_acc": 0.9, "heldout_bacc_ci95": [0.85, 0.95], "lift_over_trace_free": 0.4}}],
            otag,
        )
        for p in (p_c, p_u, p_comp):
            up = p.upper()
            for bad in forbidden_universal:
                assert bad.upper() not in up, f"Leak {bad!r} found in P4 prompt for {arm}!"

    for arm in P3_ARMS:
        otag = _opaque_tag("p3", arm, 1)
        dsl = "LEGACY" if arm.endswith("_LEGACY") else "RAW"
        p_c = build_p3_conjecture_prompt(dsl_mode=dsl, traj_sample=sample_tr if "_NONE_" not in arm else None, opaque_tag=otag)
        p_comp = build_p3_compile_prompt(
            [{"claim": {"statement": "s", "assertion": "mean_wt_x10 >= 30"}, "verifier_receipt": {"classification": "EMPIRICAL_ASSOCIATION", "passes_trace_discovery_gate": True, "reason": "ok"}}],
            otag,
            dsl,
        )
        for p in (p_c, p_comp):
            up = p.upper()
            for bad in forbidden_universal:
                assert bad.upper() not in up, f"Leak {bad!r} found in P3 prompt for {arm}!"
        if dsl == "RAW":
            assert "bucket_slice_rank" not in p_c
            assert "shared-factor" not in p_c.lower()


def test_p4_hidden_world_disjoint_benchmarks_and_oracle_causal_separation() -> None:
    s14, _ = build_s14_benchmarks()
    s15, _ = build_s15_benchmarks()
    k14 = {(t.tensor.na, t.tensor.nb, t.tensor.nc, t.tensor.tensor_mask) for v in s14.values() for t in v}
    k15 = {(t.tensor.na, t.tensor.nb, t.tensor.nc, t.tensor.tensor_mask) for v in s15.values() for t in v}
    assert len(k14 & k15) == 0, "Sprint 15 tasks must have 0 overlap with Sprint 14!"

    subset = s15["S15_HW_TEST"][:6]
    ev_off = eval_hidden_world_plugin(subset, regime_id="REGIME_A", plugin_source=None, max_op_budget=1200, seeds=(0, 1))
    ev_ora = eval_hidden_world_plugin(subset, regime_id="REGIME_A", plugin_source=ORACLE_REGIME_A_PLUGIN_SOURCE, max_op_budget=1200, seeds=(0, 1))
    ev_wrg = eval_hidden_world_plugin(subset, regime_id="REGIME_A", plugin_source=WRONG_RULE_CONTROL_PLUGIN_SOURCE, max_op_budget=1200, seeds=(0, 1))

    assert ev_off["mean_bounce_rate"] > 0.10
    assert ev_ora["mean_bounce_rate"] < 0.02
    assert ev_ora["total_rank"] < ev_off["total_rank"]
    assert ev_ora["steps_succeeded_total"] > int(ev_off["steps_succeeded_total"] * 1.8)
    assert ev_wrg["mean_bounce_rate"] > 0.10
    assert ev_ora["hook_rejected_invalid"] == 0
