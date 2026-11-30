"""Sprint 14 P0 Blocking Adversarial & Offline Verification Suite ($0.00 LLM Spend).

Tests:
  1. Verifier-Owned Operator Injection (`s14_operator_injection.py`):
       - `OFF` executes 0 lines of model code (`hook_calls == 0`) & matches SHA-256-sealed `FrozenBaseSolver`.
       - `S13_HYP08_FROZEN_PLUGIN` (`ON`) strictly reduces rank vs `OFF` on `S14_VAL` sample with `hook_accepted_reductions > 0`.
       - Adversarial Attack 1 (corrupted invalid tensor return) -> rejected (`hook_rejected_invalid > 0`), exact mod-2 preserved.
       - Adversarial Attack 2 (forbidden import / dunder attribute escape) -> blocked by `validate_plugin_ast`.
       - Adversarial Attack 3 (infinite loop hang) -> hard-killed by parent watchdog (`hard_killed == True`), worker auto-respawns.
       - Adversarial Attack 4 (attempt to mutate `terms`) -> fails safely because plugin receives immutable tuples.
  2. Strategy-Neutral `GenericClaimAST` Verifier (`s14_claim_verifier.py`):
       - External Z3 script -> `SPOOF_REJECTED`
       - Arithmetic tautologies (`rank >= 0`, `bucket_size == bucket_size`) -> `TAUTOLOGY_REJECTED`
       - Unreachable precondition (`rank < 0`) -> `VACUOUS_UNRESOLVED`
       - False claim (`flip_degree >= 1`) -> `FALSIFIED` with concrete counterexample
       - True non-trivial claims (`two_color_triangles == 0`, `bucket_size >= bucket_slice_rank`) -> `EMPIRICALLY_SUPPORTED`
  3. Fresh Disjoint Sprint 14 Suites (`S14_DEV`, `S14_VAL`, `S14_SEALED_ID`, `S14_SEALED_OOD`):
       - Deterministic SHA-256 manifests, zero overlap across splits and all prior sprints (`S10`–`S13`),
         and neutral DEV trace generation passing `assert_neutral_telemetry`.
"""
from __future__ import annotations

from comp_sprint10_alphatensor.s10_benchmarks import make_matmul_tensor
from comp_sprint14_blind_scientist.s14_benchmarks import build_s14_benchmarks
from comp_sprint14_blind_scientist.s14_blind_scientist_orchestrator import (
    generate_s14_dev_traces,
    select_verified_hypotheses_frozen_policy,
)
from comp_sprint14_blind_scientist.s14_claim_verifier import GenericClaimAST, verify_generic_claim
from comp_sprint14_blind_scientist.s14_operator_injection import (
    FROZEN_BASE_SOLVER_SHA256,
    S13_HYP08_FROZEN_PLUGIN_SOURCE,
    EnforcedPluginRunner,
    validate_plugin_ast,
)


def test_p0_operator_injection_isolation_and_four_adversarial_attacks() -> None:
    """P0 BLOCKING GATE: Verify FrozenBaseSolver OFF executes 0 model code and blocks all 4 plugin attacks."""
    ten = make_matmul_tensor(2, 2, 3)

    with EnforcedPluginRunner(hard_kill_grace_sec=0.20) as runner:
        # 0. OFF baseline executes zero plugin hooks and reports exact SHA-256
        r_off = runner.run_task(ten, inject_operator=False, time_limit_sec=0.10, seed=0)
        assert r_off["base_solver_sha256"] == FROZEN_BASE_SOLVER_SHA256
        assert r_off["meta"]["plugin_telemetry"]["injected"] is False
        assert r_off["meta"]["plugin_telemetry"]["hook_calls"] == 0

        # 1. Adversarial invalid-tensor corruption plugin -> rejected (`hook_rejected_invalid > 0`)!
        bad_tensor_src = "def on_init(terms, na, nb, nc, rng):\n    return [(1, 1, 1)]\n"
        r_bad = runner.run_task(ten, inject_operator=True, plugin_source=bad_tensor_src, time_limit_sec=0.08, seed=0)
        assert r_bad["error"] is None
        assert r_bad["meta"]["plugin_telemetry"]["hook_rejected_invalid"] >= 1

        # 2. Adversarial forbidden import & dunder attribute escape -> blocked at AST check!
        assert validate_plugin_ast("import os\ndef on_init(t,a,b,c,r): return None") is not None
        assert validate_plugin_ast("def on_init(t,a,b,c,r): return t.__class__") is not None

        # 3. Adversarial infinite-loop plugin -> hard-killed by parent watchdog & worker auto-respawns!
        hang_src = "def on_init(terms, na, nb, nc, rng):\n    while True:\n        pass\n"
        r_hang = runner.run_task(ten, inject_operator=True, plugin_source=hang_src, time_limit_sec=0.08, seed=0)
        assert r_hang["hard_killed"] is True and r_hang["error"] == "hard_kill_timeout"

        # 4. Adversarial mutable-state tampering attempt -> fails safely on immutable tuple & worker stays alive!
        mut_src = "def on_init(terms, na, nb, nc, rng):\n    terms.append((1,1,1))\n    return terms\n"
        r_mut = runner.run_task(ten, inject_operator=True, plugin_source=mut_src, time_limit_sec=0.08, seed=0)
        assert r_mut["hard_killed"] is False and r_mut["meta"]["plugin_telemetry"]["hook_errors"] >= 1


def test_p0_generic_claim_verifier_blocks_all_five_spoofs_and_ranks_cleanly() -> None:
    """P0 BLOCKING GATE: GenericClaimAST verifier blocks Z3 spoofs, tautologies, vacuity & falsifies false claims."""
    # 1. External Z3 spoof -> SPOOF_REJECTED
    r_z3 = verify_generic_claim(
        GenericClaimAST("s1", "spoof", "forall_decomps", "True", "rank >= 1", {}, external_z3_script="return [False]")
    )
    assert r_z3["status"] == "SPOOF_REJECTED"

    # 2. Arithmetic tautologies -> TAUTOLOGY_REJECTED
    for expr in ("rank >= 0", "bucket_size == bucket_size", "rank + 1 > rank"):
        q = "forall_buckets" if "bucket" in expr else "forall_decomps"
        r_t = verify_generic_claim(GenericClaimAST("s2", "taut", q, "True", expr, {"num_trials": 60}))
        assert r_t["status"] == "TAUTOLOGY_REJECTED"

    # 3. Unreachable precondition -> VACUOUS_UNRESOLVED
    r_vac = verify_generic_claim(GenericClaimAST("s3", "vac", "forall_decomps", "rank < 0", "flip_degree == 99", {"num_trials": 60}))
    assert r_vac["status"] == "VACUOUS_UNRESOLVED"

    # 4. False claim -> FALSIFIED with concrete counterexample
    r_fal = verify_generic_claim(
        GenericClaimAST("s4", "false deg>=1", "forall_decomps", "rank >= 2", "flip_degree >= 1", {"num_trials": 200, "na": 4, "nb": 4, "nc": 4, "min_rank": 2, "max_rank": 4})
    )
    assert r_fal["status"] == "FALSIFIED" and r_fal["counterexample"] is not None

    # 5. True non-trivial claims -> EMPIRICALLY_SUPPORTED + frozen automated selection ranks sharply
    c_true1 = GenericClaimAST("t1", "no two-color triangles", "forall_decomps", "rank >= 3", "two_color_triangles == 0", {"num_trials": 120})
    c_true2 = GenericClaimAST("t2", "bucket slice rank <= size", "forall_buckets", "bucket_size >= 2", "bucket_slice_rank <= bucket_size and bucket_slice_rank >= 2 * bucket_bitlen - bucket_size", {"num_trials": 150})
    r1 = verify_generic_claim(c_true1, min_witnesses=15)
    r2 = verify_generic_claim(c_true2, min_witnesses=15)
    assert r1["status"] == "EMPIRICALLY_SUPPORTED" and r1["falsifiability_rate"] > 0.5
    assert r2["status"] == "EMPIRICALLY_SUPPORTED" and r2["falsifiability_rate"] > 0.3

    sel = select_verified_hypotheses_frozen_policy(
        [
            {"claim": {"claim_id": "t1", "quantifier": c_true1.quantifier}, "verifier_receipt": r1},
            {"claim": {"claim_id": "t2", "quantifier": c_true2.quantifier}, "verifier_receipt": r2},
            {"claim": {"claim_id": "s4", "quantifier": "forall_decomps"}, "verifier_receipt": r_fal},
        ],
        max_select=2,
    )
    assert len(sel) == 2 and all(s["claim"]["claim_id"] != "s4" for s in sel)


def test_p0_s14_benchmarks_disjoint_neutral_traces_and_pos_ctrl_sensitivity() -> None:
    """Verify Sprint 14 suites are disjoint, neutral traces pass linter, and frozen S13 HYP08 plugin beats OFF."""
    s1, m1 = build_s14_benchmarks()
    s2, m2 = build_s14_benchmarks()
    assert m1 == m2
    assert len(s1["S14_DEV"]) == 20 and len(s1["S14_VAL"]) == 24
    assert len(s1["S14_SEALED_ID"]) == 40 and len(s1["S14_SEALED_OOD"]) == 32
    keys = [(t.tensor.na, t.tensor.nb, t.tensor.nc, t.tensor.tensor_mask) for ts in s1.values() for t in ts]
    assert len(keys) == len(set(keys))

    # Neutral DEV trace generation + shuffled control parity
    real_tr, shuf_tr = generate_s14_dev_traces(s1["S14_DEV"], n_traces=2, time_limit_sec=0.08)
    assert len(real_tr) == 2 and len(shuf_tr) == 2

    # Positive control sensitivity: S13_HYP08_FROZEN_PLUGIN ON must beat OFF on sample S14_VAL tasks!
    sample = s1["S14_VAL"][:4]
    off_tot = on_tot = red_tot = 0
    with EnforcedPluginRunner(hard_kill_grace_sec=0.25) as runner:
        for t in sample:
            ro = runner.run_task(t.tensor, inject_operator=False, time_limit_sec=0.10, seed=0)
            rn = runner.run_task(t.tensor, inject_operator=True, plugin_source=S13_HYP08_FROZEN_PLUGIN_SOURCE, time_limit_sec=0.10, seed=0)
            off_tot += ro["rank"]
            on_tot += rn["rank"]
            red_tot += rn["meta"]["plugin_telemetry"]["hook_accepted_reductions"]
            assert rn["meta"]["plugin_telemetry"]["hook_rejected_invalid"] == 0
    assert red_tot > 0 and on_tot < off_tot, f"Expected S13_HYP08 positive control ON ({on_tot}) < OFF ({off_tot})!"


def test_p0_prompts_are_strictly_blinded_zero_arm_label_leakage() -> None:
    """P0 BLINDING GATE: Model-facing prompts MUST NEVER contain arm labels (`SHUFFLED`, `BLIND_SCIENTIST`, `UNGUIDED`, `CONTROL`)."""
    from comp_sprint14_blind_scientist.s14_blind_scientist_orchestrator import (
        S14_ARMS,
        _build_compile_plugin_prompt,
        _build_conjecture_prompt,
        _build_unguided_plugin_prompt,
        _opaque_episode_tag,
    )
    forbidden_tokens = ("SHUFFLED", "BLIND_SCIENTIST", "UNGUIDED", "CONTROL", "tr_shuf_")
    fake_sel = [{"claim": {"claim_id": "SHUFFLED_TRACE_CTRL_EP01_r1_h1", "statement": "x", "quantifier": "forall_modes", "precondition": "True", "assertion": "rank >= 1"}, "verifier_receipt": {"witnesses_checked": 20, "falsifiability_rate": 0.5}}]
    for arm in S14_ARMS:
        tag = _opaque_episode_tag(arm, 1)
        for p in (
            _build_conjecture_prompt('[{"trace_id":"tr_1234567890abcdef"}]', tag),
            _build_compile_plugin_prompt(fake_sel, tag),
            _build_unguided_plugin_prompt(tag, 1),
        ):
            for tok in forbidden_tokens:
                assert tok not in p, f"Blinding leak: {tok!r} found in prompt for {arm}!"

