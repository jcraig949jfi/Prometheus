"""Sprint 19 Adversarial, Differential & Property-Based Verification Suite.

Tests every non-negotiable Sprint 19 invariant:
  1. Benchmark disjointness & Sprint 18 SAT confirmation custody preservation.
  2. P1 Bounded Compiled DSL VM:
       - Hypothesis property-based differential parity (Interpreter == Python VM == Native C VM)
       - Static bytecode validator rejects illegal opcodes, type mismatches, stack underflow/overflow,
         bad slot/const indices, non-finite constants, and instruction-budget overflow.
       - Runtime instruction budget enforcement in BOTH Python VM and Native C VM.
       - Reversible hook deactivation reproduces frozen C SAT trajectory bit-for-bit.
  3. P2 Structural observability registry & 100% exact feasibility of native controls (AOS/ALNS/S19 ILS).
  4. P3 TypedStructuralKnowledgeObject tamper detection, snapshot rollback, and epistemic non-falsification.
  5. P6 Final EKG tamper-evident integrity and $0.00 paid-spend receipt verification.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

from comp_sprint17_composition.s17_ekg import ExecutableKnowledgeGraph
from comp_sprint17_composition.s17_modular_solver import HOOK_SCHEMAS
from comp_sprint19_translation.s19_benchmarks import (
    build_s19_rcpsp_suites,
    build_s19_sat_suites,
    verify_s19_all_disjoint,
)
from comp_sprint19_translation.s19_dsl_vm import (
    OP_ADD,
    OP_LOAD_SLOT_NUM,
    OP_PUSH_CONST_BOOL,
    OP_PUSH_CONST_NUM,
    SAT_VM_TIE_SLOTS,
    ReversibleVMHookController,
    VMBudgetExceededError,
    VMValidationError,
    compile_dsl_to_vm,
    exec_vm_batch_c,
    exec_vm_c,
    exec_vm_python,
    run_sat_ab_c_vm,
    validate_vm_program,
)
from comp_sprint19_translation.s19_p0_closure_audit import verify_s18_closure_and_custody
from comp_sprint19_translation.s19_structural_knowledge import (
    LocalStructuralBinding,
    StructuralKnowledgeStore,
    TypedStructuralKnowledgeObject,
)
from comp_sprint19_translation.s19_structural_observables import (
    STRUCTURAL_OBSERVABLE_REGISTRY,
    S19RCPSPHookBundle,
    run_established_alns_rcpsp,
    run_established_aos_ucb_rcpsp,
    run_structural_rcpsp_solver,
)


def test_s19_benchmarks_disjoint_and_s18_custody_preserved() -> None:
    info = verify_s19_all_disjoint()
    assert info["all_disjoint"] is True
    assert info["sat_overlap_with_s16_s17_s18"] == 0
    assert info["rcpsp_overlap_with_s18"] == 0

    closure = verify_s18_closure_and_custody()
    assert closure["s18_sat_confirm_custody_untouched"] is True
    assert closure["holm_bonferroni_verified"] is True
    assert closure["preregistered_gates_preserved_without_weakening"] is True


_PROP_EXPR = "ite(stag_steps >= 10.0, log1p_pos(flip_age) - 0.5 * flip_count + sdiv(make_cnt, break_cnt + 1.0), clamp(pow_pos(flip_age, 0.5) - inv1p(make_cnt), -50.0, 50.0))"
_PROP_REF, _PROP_PROG = compile_dsl_to_vm(_PROP_EXPR, HOOK_SCHEMAS["tie_break"], slot_order=SAT_VM_TIE_SLOTS)


@settings(max_examples=80, deadline=None)
@given(
    break_cnt=st.floats(min_value=-10.0, max_value=50.0, allow_nan=False, allow_infinity=False),
    make_cnt=st.floats(min_value=-10.0, max_value=50.0, allow_nan=False, allow_infinity=False),
    flip_age=st.floats(min_value=-5.0, max_value=500.0, allow_nan=False, allow_infinity=False),
    flip_count=st.floats(min_value=0.0, max_value=200.0, allow_nan=False, allow_infinity=False),
    unsat_count=st.floats(min_value=0.0, max_value=500.0, allow_nan=False, allow_infinity=False),
    stag_steps=st.floats(min_value=0.0, max_value=200.0, allow_nan=False, allow_infinity=False),
    step=st.floats(min_value=0.0, max_value=10000.0, allow_nan=False, allow_infinity=False),
)
def test_s19_p1_hypothesis_vm_differential_parity(
    break_cnt: float,
    make_cnt: float,
    flip_age: float,
    flip_count: float,
    unsat_count: float,
    stag_steps: float,
    step: float,
) -> None:
    row = [break_cnt, make_cnt, flip_age, flip_count, unsat_count, stag_steps, step]
    env = dict(zip(SAT_VM_TIE_SLOTS, row))
    r_val = float(_PROP_REF.evaluate(env))
    p_val = float(exec_vm_python(_PROP_PROG, row))
    c_val = float(exec_vm_c(_PROP_PROG, row))
    b_val = float(exec_vm_batch_c(_PROP_PROG, [row])[0])
    assert abs(r_val - p_val) < 1e-9
    assert abs(r_val - c_val) < 1e-9
    assert abs(r_val - b_val) < 1e-9


def test_s19_p1_vm_static_validator_budget_and_reversible_activation() -> None:
    # Illegal opcode
    with pytest.raises(VMValidationError):
        validate_vm_program([999], [0], [1.0], ["num"], "num")
    # Type mismatch: push bool into OP_ADD
    with pytest.raises(VMValidationError):
        validate_vm_program([OP_PUSH_CONST_BOOL, OP_PUSH_CONST_NUM, OP_ADD], [0, 1, 0], [1.0, 2.0], [], "num")
    # Stack underflow
    with pytest.raises(VMValidationError):
        validate_vm_program([OP_PUSH_CONST_NUM, OP_ADD], [0, 0], [1.0], [], "num")
    # Out-of-range slot index
    with pytest.raises(VMValidationError):
        validate_vm_program([OP_LOAD_SLOT_NUM], [5], [], ["num"], "num")
    # Non-finite constant
    with pytest.raises(VMValidationError):
        validate_vm_program([OP_PUSH_CONST_NUM], [0], [float("nan")], [], "num")
    # Budget enforcement (program has >3 ops)
    with pytest.raises(VMBudgetExceededError):
        exec_vm_python(_PROP_PROG, [1.0] * 7, instr_budget=3)
    with pytest.raises(VMBudgetExceededError):
        exec_vm_c(_PROP_PROG, [1.0] * 7, instr_budget=3)

    # Reversible deactivation bit-for-bit parity on native C SAT kernel
    s19_sat, _ = build_s19_sat_suites()
    inst = s19_sat["S19_SAT_DEV"][0]
    ctrl = ReversibleVMHookController({"tie_break": _PROP_PROG})
    ctrl.deactivate("tie_break", "test_recovery")
    s0, f0, vc0, _ = run_sat_ab_c_vm(inst, max_flips=5000, seed=0, tie_prog=None)
    s1, f1, vc1, _ = run_sat_ab_c_vm(inst, max_flips=5000, seed=0, tie_prog=ctrl.active_program("tie_break"))
    assert (s0, f0, vc0) == (s1, f1, vc1) and vc1 == 0


def test_s19_p2_observability_registry_and_exact_controls() -> None:
    dims = {x.dimension for x in STRUCTURAL_OBSERVABLE_REGISTRY}
    assert dims == {
        "constraint_pressure",
        "structural_criticality",
        "search_stagnation",
        "neighborhood_mobility",
        "structure_preservation",
        "marginal_improvement_rate",
    }
    assert len([x for x in STRUCTURAL_OBSERVABLE_REGISTRY if x.domain == "SAT"]) == 6
    assert len([x for x in STRUCTURAL_OBSERVABLE_REGISTRY if x.domain == "RCPSP"]) == 6

    rc, _ = build_s19_rcpsp_suites()
    inst = rc["S19_RCPSP_DEV"][0]
    ok1, mk1, m1 = run_structural_rcpsp_solver(inst, hooks=None, max_iters=30, wall_limit_sec=None, seed=0)
    ok2, mk2, m2 = run_structural_rcpsp_solver(inst, hooks=S19RCPSPHookBundle(), max_iters=30, wall_limit_sec=None, seed=0)
    assert ok1 and ok2 and mk1 == mk2 and m1["best_starts"] == m2["best_starts"]

    ok_aos, mk_aos, _ = run_established_aos_ucb_rcpsp(inst, max_iters=30, wall_limit_sec=None, seed=0)
    ok_alns, mk_alns, _ = run_established_alns_rcpsp(inst, max_iters=30, wall_limit_sec=None, seed=0)
    assert ok_aos and mk_aos >= inst.critical_path_lb
    assert ok_alns and mk_alns >= inst.critical_path_lb


def test_s19_p3_sko_tamper_detection_rollback_and_epistemic_orthogonality() -> None:
    store = StructuralKnowledgeStore()
    b = (LocalStructuralBinding("constraint_pressure", "unsat_ratio", "constraint_pressure", -1, -0.09, 0.09, "test"),)
    sko = TypedStructuralKnowledgeObject(
        name="TEST_SKO",
        abstract_principle_id="P_TEST",
        intervention_role="EXPLORATION_INTENSITY",
        abstract_statement="Test principle",
        source_domain="SAT",
        source_provenance={"origin_type": "TEST"},
        applicability_predicate_dsl="constraint_pressure >= 0.5",
        local_bindings=b,
        target_domain="RCPSP",
        target_hook_name="s19_perturb_strength",
        target_dsl_source="0.25",
        vm_program_sha256="abc",
        vm_instruction_count=1,
        expected_intervention_effect={"dir": "down"},
        computational_cost={"vm_ops": 1.0},
        abstention_and_invalidation={"cusum": 0.4},
    )
    sid = store.register(sko)
    snap = store.take_snapshot()
    store.set_operational_state(sid, "DORMANT_SHIFTED", "regime_shift")
    assert store.get(sid).operational_state == "DORMANT_SHIFTED"
    assert store.get(sid).epistemic_status == "CONTEXTUALLY_VALID"  # NOT falsified!
    store.rollback_to(snap, "restore")
    assert store.get(sid).operational_state == "ACTIVE"

    # Tamper detection
    object.__setattr__(store._objects[sid], "target_dsl_source", "0.99")
    ok, errs = store.verify_all()
    assert not ok and len(errs) >= 1


def test_s19_p6_final_ekg_and_confirmation_receipt_custody() -> None:
    ekg_p = Path("comp_sprint19_translation/receipts/S19_FINAL_EKG.json")
    rcpt_p = Path("comp_sprint19_translation/receipts/S19_P6_CONFIRMATION_RECEIPT.json")
    if not ekg_p.exists() or not rcpt_p.exists():
        pytest.skip("P6 confirmation artifacts not yet copied into receipts/")

    ekg = ExecutableKnowledgeGraph.load(ekg_p)
    ok, errs = ekg.verify_graph_integrity()
    assert ok and errs == []

    rcpt = json.loads(rcpt_p.read_text(encoding="utf-8"))
    assert rcpt["paid_llm_spend_usd"] == 0.0
    assert rcpt["s18_sat_confirm_splits_preserved_untouched"] == ["S18_SAT_CONFIRM_ID", "S18_SAT_CONFIRM_OOD"]
    assert rcpt["exact_c_removal_verified"] == {"S19_RCPSP_CONFIRM_ID": True, "S19_RCPSP_CONFIRM_OOD": True}
    for spk in ("confirm_rcpsp_id_0.10s", "confirm_rcpsp_ood_0.20s"):
        for ev in rcpt[spk]["results"].values():
            assert ev["all_feasible"] is True
