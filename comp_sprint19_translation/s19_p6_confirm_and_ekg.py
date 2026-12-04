"""Sprint 19 P6 — Single-Shot Untouched Confirmation & Tamper-Evident Final EKG.

Evaluates ONCE on completely sequestered, untouched Sprint 19 confirmation suites:
  1. Transfer Confirmation (`S19_RCPSP_CONFIRM_ID` N=36 at 0.10s; `S19_RCPSP_CONFIRM_OOD` N=32 at 0.20s;
     5 seeds each = 180 ID + 160 OOD runs per arm across Arms A, B, C, D, E, F, G16):
       - Evaluates Claim Family 1 (Sprint 18 practical optimization promotion gate: >=1.5% makespan
         OR >=8.0% CPM gap, 95% CI > 0, p_perm_Holm < 0.05, 100% exact feasibility on BOTH splits).
       - Evaluates Claim Family 2 (Structural Knowledge Transfer gate — strictly separated from
         Claim Family 1: Arm E beats literal Arm D and shuffled Arm F with CI > 0 and p_perm_Holm < 0.05
         on BOTH splits, strictly lower OOD negative-transfer rate than Arm D, and transparent
         comparison against Arm B, Arm C, and target-only Arm G16).
  2. Adaptive Plasticity Confirmation (`S19_SHIFT_CONFIRM_B` N=24 -> `S19_SHIFT_CONFIRM_A` N=24 ->
     `S19_SHIFT_CONFIRM_B` N=24; 0.08s equalized budget, zero LLM adjudication):
       - Evaluates Claim Family 3 (>=30% Regime-B regret reduction vs Frozen-A, detection <=8 instances,
         FP <=10%, 100% unrelated invariant preservation, epistemic non-falsification, Regime-A2 recovery).
  3. Custody & Tamper-Evident Final EKG (`S19_FINAL_EKG.json`):
       - Preserves `S18_SAT_CONFIRM_ID` and `S18_SAT_CONFIRM_OOD` 100% untouched.
       - Issues authenticated HMAC-SHA256 `VerificationAuthority` receipts without weakening ANY gate.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Sequence, Tuple

from comp_sprint3.sprint3_runner import paired_wilcoxon_stats
from comp_sprint17_composition.s17_ekg import (
    ExecutableArtifact,
    ExecutableKnowledgeGraph,
    VerificationAuthority,
)
from comp_sprint17_composition.s17_p5_cumulative_and_confirm import holm_bonferroni
from comp_sprint18_plasticity.s18_benchmarks import RCPSPInstance
from comp_sprint18_plasticity.s18_rcpsp_domain import paired_rcpsp_comparison
from comp_sprint19_translation.s19_benchmarks import (
    build_s19_rcpsp_suites,
    build_s19_shift_suites,
)
from comp_sprint19_translation.s19_p4_transfer_experiment import _evaluate_arm_val_with_anytime
from comp_sprint19_translation.s19_p5_adaptive_unlearning import run_aba_shift_experiment
from comp_sprint19_translation.s19_structural_observables import (
    S19_RCPSP_HOOK_SCHEMAS,
    S19RCPSPHookBundle,
    run_established_alns_rcpsp,
    run_established_aos_ucb_rcpsp,
    run_structural_rcpsp_solver,
)

S19_HARNESS_SEAL_SHA256 = hashlib.sha256(b"prometheus_s19_structural_translation_confirm_v1").hexdigest()


def _wilcoxon_p(cand: Dict[str, Any], base: Dict[str, Any]) -> float:
    keys = sorted(set(cand["per_task_makespan"].keys()) & set(base["per_task_makespan"].keys()))
    deltas = [cand["per_task_makespan"][k] - base["per_task_makespan"][k] for k in keys]
    return float(paired_wilcoxon_stats(deltas).get("p_two", 1.0))


def _build_s19_final_ekg(
    p4_cfg: Mapping[str, Any],
    claim_decisions: Mapping[str, Any],
    manifests: Mapping[str, str],
) -> Tuple[ExecutableKnowledgeGraph, str]:
    ekg = ExecutableKnowledgeGraph()
    auth = VerificationAuthority(authority_id="prometheus_s19_independent_confirm_harness")

    base_art = ExecutableArtifact(
        name="S19_ARM_A_NATIVE_ILS_LFT_FBI",
        kind="FROZEN_BASELINE_SOLVER",
        claim="Immutable S19 native RCPSP baseline (ILS + LFT + FBI, p=0.15, structural observables).",
        scope="rcpsp_s19_multi_topology",
        typed_interface={"solver": "S19_STRUCTURAL_ILS", "base_perturb_rate": 0.15, "harness_seal": S19_HARNESS_SEAL_SHA256},
        formal_preconditions=["acyclic_precedence_dag", "exact_rcpsp_verifier"],
        invariants=["I_RCPSP_100pct_feasibility"],
        compatibility_constraints=["accepts_vm_validated_s19_hooks"],
        known_failure_regimes=["deep_bottleneck_local_minima"],
        resource_profile={"harness_seal": S19_HARNESS_SEAL_SHA256},
        builtin_ref="s19_structural_observables:run_structural_rcpsp_solver@p=0.15",
        verification_status="FROZEN_REFERENCE",
        lifecycle_state="VERIFIED",
    )
    id_base = ekg.register(base_art)

    # Register Arm E translated hooks + composed artifact
    e_hooks = p4_cfg["ARM_E_CONTEXT_TRANSLATION"]["hooks"]
    dep_ids = [id_base]
    hook_map: Dict[str, str] = {}
    for hname, dsl in sorted(e_hooks.items()):
        sc = S19_RCPSP_HOOK_SCHEMAS[hname]
        ha = ExecutableArtifact(
            name=f"S19_ARM_E_{hname}",
            kind="FROZEN_PRIMITIVE",
            claim=f"P3 polarity-calibrated SAT->RCPSP translated hook ({hname}): {dsl}",
            scope="rcpsp_s19_multi_topology",
            typed_interface=sc.canonical_dict(),
            formal_preconditions=[f"hook:{hname}", "p1_vm_validated"],
            invariants=[f"bounds:{list(sc.output_bounds)}"],
            compatibility_constraints=[f"slot:{hname}"],
            known_failure_regimes=[],
            resource_profile={"dsl_source": dsl},
            dependencies=[id_base],
            hook_name=hname,
            dsl_source=dsl,
            canonical_dsl=dsl,
            verification_status="UNVERIFIED_CANDIDATE",
            lifecycle_state="DISCOVERED",
        )
        hid = ekg.register(ha)
        dep_ids.append(hid)
        hook_map[hname] = hid

    comp_e = ExecutableArtifact(
        name="S19_ARM_E_CONTEXT_TRANSLATION",
        kind="COMPOSED_EXECUTABLE",
        claim="Context-sensitive local-correspondence translated RCPSP composition (P3/P4 Arm E).",
        scope="rcpsp_s19_multi_topology",
        typed_interface={"base_solver": base_art.builtin_ref, "active_hooks": sorted(hook_map.keys())},
        formal_preconditions=["acyclic_precedence_dag", "exact_rcpsp_verifier", "p2_polarity_calibrated"],
        invariants=["I_RCPSP_100pct_feasibility", "bit_for_bit_reversible_removal"],
        compatibility_constraints=["modular_reference_composition_only"],
        known_failure_regimes=["weaker_than_block_alns_move_operator"],
        resource_profile={"n_active_hooks": len(hook_map)},
        dependencies=sorted(set(dep_ids)),
        composed_base_id=id_base,
        composed_hooks=hook_map,
        verification_status="COMPOSED_UNVERIFIED",
        lifecycle_state="DISCOVERED",
    )
    id_e = ekg.register(comp_e)

    # Issue authenticated receipt for Claim Family 1 (Optimization Gate) on Arm E — promote ONLY if CF1 passed!
    cf1_pass = bool(claim_decisions["claim_family_1_optimization_gate"]["ARM_E_vs_ARM_A_passed"])
    rcpt_cf1 = auth.issue_receipt(
        ekg.get(id_e),
        benchmark_split="S19_RCPSP_CONFIRM_ID_AND_OOD",
        benchmark_manifest_sha256=f"{manifests['S19_RCPSP_CONFIRM_ID'][:16]}+{manifests['S19_RCPSP_CONFIRM_OOD'][:16]}",
        metrics={
            "claim_family_1_opt_passed": cf1_pass,
            "claim_family_2_transfer_passed": bool(claim_decisions["claim_family_2_transfer_gate"]["passed"]),
            "id_vs_base_pct": claim_decisions["claim_family_1_optimization_gate"]["arm_e_id_010s_vs_a_pct"],
            "ood_vs_base_pct": claim_decisions["claim_family_1_optimization_gate"]["arm_e_ood_020s_vs_a_pct"],
        },
        passed_criteria=cf1_pass,
        harness_seal_sha256=S19_HARNESS_SEAL_SHA256,
    )
    if cf1_pass:
        ok_v, rsn = auth.verify_receipt(rcpt_cf1, ekg.get(id_e), expected_harness_seal=S19_HARNESS_SEAL_SHA256, require_passed=True)
        assert ok_v, rsn
        d = ekg.get(id_e).to_dict()
        d["verification_status"] = "COMPOSED_VERIFIED"
        d["lifecycle_state"] = "VERIFIED"
        d["verification_certificate"] = rcpt_cf1.to_dict()
        d["evidence_receipts"] = [rcpt_cf1.to_dict()]
        ekg._artifacts[id_e] = ExecutableArtifact.from_dict(d, verify_integrity=False)
    else:
        # Attach authenticated HELD receipt without promoting status!
        d = ekg.get(id_e).to_dict()
        d["evidence_receipts"] = [rcpt_cf1.to_dict()]
        ekg._artifacts[id_e] = ExecutableArtifact.from_dict(d, verify_integrity=False)

    # Register Adaptive Plasticity Controller artifact with Claim Family 3 authenticated receipt
    cf3_pass = bool(claim_decisions["claim_family_3_adaptive_plasticity_gate"]["passed"])
    plast_art = ExecutableArtifact(
        name="S19_P5_ADAPTIVE_PLASTICITY_CONTROLLER",
        kind="FROZEN_PRIMITIVE",
        claim="Deterministic zero-LLM context-signature + Page-Hinkley CUSUM graceful unlearning & revival controller.",
        scope="rcpsp_s19_aba_regime_shift",
        typed_interface={"detector": "context_signature_plus_cusum", "llm_adjudication": False},
        formal_preconditions=["exact_rcpsp_verifier", "equalized_budget_shadow_probe"],
        invariants=["I_100pct_unrelated_invariant_preservation", "I_no_epistemic_falsification_on_dormancy"],
        compatibility_constraints=["operates_over_StructuralKnowledgeStore"],
        known_failure_regimes=["gradual_unmonitored_drift_below_ctx_threshold"],
        resource_profile={"paid_llm_spend_usd": 0.0},
        dependencies=[id_base],
        builtin_ref="s19_p5_adaptive_unlearning:run_aba_shift_experiment",
        verification_status="UNVERIFIED_CANDIDATE",
        lifecycle_state="DISCOVERED",
    )
    id_pl = ekg.register(plast_art)
    rcpt_cf3 = auth.issue_receipt(
        ekg.get(id_pl),
        benchmark_split="S19_SHIFT_CONFIRM_ABA",
        benchmark_manifest_sha256=f"{manifests['S19_SHIFT_CONFIRM_B'][:16]}+{manifests['S19_SHIFT_CONFIRM_A'][:16]}",
        metrics=claim_decisions["claim_family_3_adaptive_plasticity_gate"]["summary_metrics"],
        passed_criteria=cf3_pass,
        harness_seal_sha256=S19_HARNESS_SEAL_SHA256,
    )
    if cf3_pass:
        ok_v, rsn = auth.verify_receipt(rcpt_cf3, ekg.get(id_pl), expected_harness_seal=S19_HARNESS_SEAL_SHA256, require_passed=True)
        assert ok_v, rsn
        dp = ekg.get(id_pl).to_dict()
        dp["verification_status"] = "VERIFIED_AUTHENTICATED"
        dp["lifecycle_state"] = "VERIFIED"
        dp["verification_certificate"] = rcpt_cf3.to_dict()
        dp["evidence_receipts"] = [rcpt_cf3.to_dict()]
        ekg._artifacts[id_pl] = ExecutableArtifact.from_dict(dp, verify_integrity=False)
    else:
        dp = ekg.get(id_pl).to_dict()
        dp["evidence_receipts"] = [rcpt_cf3.to_dict()]
        ekg._artifacts[id_pl] = ExecutableArtifact.from_dict(dp, verify_integrity=False)

    ok_g, errs_g = ekg.verify_graph_integrity()
    assert ok_g and not errs_g, f"S19 Final EKG integrity failed: {errs_g}"
    return ekg, rcpt_cf1.receipt_id


def run_s19_p6_confirmation(
    out_path: Path,
    ekg_path: Path,
    p4_val_path: Path,
    *,
    confirm_seeds: Sequence[int] = (0, 1, 2, 3, 4),
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    c0 = time.process_time()

    p4 = json.loads(p4_val_path.read_text(encoding="utf-8"))
    cfg = p4["selected_arm_configs_frozen_for_p6"]

    rc_suites, rc_mans = build_s19_rcpsp_suites()
    sh_suites, sh_mans = build_s19_shift_suites()
    all_mans = {**rc_mans, **sh_mans}

    id_insts = rc_suites["S19_RCPSP_CONFIRM_ID"]
    ood_insts = rc_suites["S19_RCPSP_CONFIRM_OOD"]

    arm_b_p = float(cfg["ARM_B_CONST_TUNED"]["base_perturb_rate"])
    c_algo = cfg["ARM_C_ESTABLISHED_ADAPTIVE"]["algorithm"]
    c_fn = run_established_alns_rcpsp if c_algo == "ESTABLISHED_ALNS_RCPSP" else run_established_aos_ucb_rcpsp
    b_d = S19RCPSPHookBundle.from_dsl_expressions(cfg["ARM_D_LITERAL_TRANSFER"]["hooks"])
    b_e = S19RCPSPHookBundle.from_dsl_expressions(cfg["ARM_E_CONTEXT_TRANSLATION"]["hooks"])
    b_f = S19RCPSPHookBundle.from_dsl_expressions(cfg["ARM_F_SHUFFLED_IRRELEVANT"]["hooks"])
    b_g = S19RCPSPHookBundle.from_dsl_expressions(cfg["ARM_G_TARGET_ONLY_16"]["hooks"])

    # Bit-for-bit C-removal verification on untouched CONFIRM_ID[0] & CONFIRM_OOD[0]
    exact_removal: Dict[str, bool] = {}
    for sname, s_inst in (("S19_RCPSP_CONFIRM_ID", id_insts[0]), ("S19_RCPSP_CONFIRM_OOD", ood_insts[0])):
        _, mk1, m1 = run_structural_rcpsp_solver(s_inst, hooks=None, max_iters=45, wall_limit_sec=None, seed=0)
        _, mk2, m2 = run_structural_rcpsp_solver(s_inst, hooks=S19RCPSPHookBundle(), max_iters=45, wall_limit_sec=None, seed=0)
        exact_removal[sname] = bool(mk1 == mk2 and m1["best_starts"] == m2["best_starts"])
        assert exact_removal[sname], f"Bit-for-bit C-removal failed on {sname}!"

    def _eval_split(insts: Sequence[RCPSPInstance], wall_sec: float, cps: Sequence[float]) -> Dict[str, Any]:
        runners: Dict[str, Callable[[RCPSPInstance, int], Tuple[bool, int, Dict[str, Any]]]] = {
            "ARM_A_NATIVE_BASE": lambda inst, sd: run_structural_rcpsp_solver(inst, hooks=None, base_perturb_rate=0.15, wall_limit_sec=wall_sec, seed=sd, record_anytime=True),
            "ARM_B_CONST_TUNED": lambda inst, sd: run_structural_rcpsp_solver(inst, hooks=None, base_perturb_rate=arm_b_p, wall_limit_sec=wall_sec, seed=sd, record_anytime=True),
            "ARM_C_ESTABLISHED_ADAPTIVE": lambda inst, sd: c_fn(inst, wall_limit_sec=wall_sec, seed=sd, record_anytime=True),
            "ARM_D_LITERAL_TRANSFER": lambda inst, sd: run_structural_rcpsp_solver(inst, hooks=b_d, base_perturb_rate=0.15, wall_limit_sec=wall_sec, seed=sd, record_anytime=True),
            "ARM_E_CONTEXT_TRANSLATION": lambda inst, sd: run_structural_rcpsp_solver(inst, hooks=b_e, base_perturb_rate=0.15, wall_limit_sec=wall_sec, seed=sd, record_anytime=True),
            "ARM_F_SHUFFLED_IRRELEVANT": lambda inst, sd: run_structural_rcpsp_solver(inst, hooks=b_f, base_perturb_rate=0.15, wall_limit_sec=wall_sec, seed=sd, record_anytime=True),
            "ARM_G_TARGET_ONLY_16": lambda inst, sd: run_structural_rcpsp_solver(inst, hooks=b_g, base_perturb_rate=0.15, wall_limit_sec=wall_sec, seed=sd, record_anytime=True),
        }
        arm_res: Dict[str, Any] = {}
        for nm, fn in runners.items():
            arm_res[nm] = _evaluate_arm_val_with_anytime(insts, fn, seeds=confirm_seeds, checkpoints=cps)
            assert arm_res[nm]["all_feasible"], f"Feasibility failure on {nm}!"

        ev_a = arm_res["ARM_A_NATIVE_BASE"]
        ev_e = arm_res["ARM_E_CONTEXT_TRANSLATION"]

        vs_a: Dict[str, Any] = {}
        for nm, ev in arm_res.items():
            if nm == "ARM_A_NATIVE_BASE":
                continue
            c = paired_rcpsp_comparison(ev, ev_a, n_boot=2000, n_perm=5000)
            c["wilcoxon_p_two_secondary"] = round(_wilcoxon_p(ev, ev_a), 6)
            c["negative_transfer_rate"] = round(c["task_w_l_t"][1] / float(len(insts)), 4)
            vs_a[nm] = c

        e_h2h: Dict[str, Any] = {}
        for comp in ("ARM_B_CONST_TUNED", "ARM_C_ESTABLISHED_ADAPTIVE", "ARM_D_LITERAL_TRANSFER", "ARM_F_SHUFFLED_IRRELEVANT", "ARM_G_TARGET_ONLY_16"):
            c = paired_rcpsp_comparison(ev_e, arm_res[comp], n_boot=2000, n_perm=5000)
            c["wilcoxon_p_two_secondary"] = round(_wilcoxon_p(ev_e, arm_res[comp]), 6)
            e_h2h[f"ARM_E_vs_{comp}"] = c

        return {"n_tasks": len(insts), "wall_sec": wall_sec, "results": arm_res, "vs_arm_a": vs_a, "arm_e_head_to_head": e_h2h}

    print("P6 Single-Shot Confirmation: S19_RCPSP_CONFIRM_ID (N=36, 5 seeds, 0.10s)...", flush=True)
    conf_id = _eval_split(id_insts, 0.10, (0.02, 0.05, 0.10))
    print("P6 Single-Shot Confirmation: S19_RCPSP_CONFIRM_OOD (N=32, 5 seeds, 0.20s)...", flush=True)
    conf_ood = _eval_split(ood_insts, 0.20, (0.04, 0.10, 0.20))

    print("P6 Single-Shot Confirmation: S19_SHIFT_CONFIRM_ABA (N=24->24->24, 0.08s)...", flush=True)
    conf_aba = run_aba_shift_experiment(
        sh_suites["S19_SHIFT_CONFIRM_B"],  # Sparse Regime A1
        sh_suites["S19_SHIFT_CONFIRM_A"],  # Tight Bottleneck Regime B
        budget_per_inst_sec=0.08,
        seeds_a1=(0, 1, 2),
        seeds_b=(0, 1, 2),
        seeds_a2=(10, 11, 12),
    )

    # --- Pre-Registered Gate Evaluation (ZERO RETROSPECTIVE WEAKENING!) ---
    # Claim Family 1: Practical Optimization Gate (preserving S18 >=1.5% mk OR >=8.0% CPM gap)
    cf1_specs = [
        ("ARM_E_ID", conf_id["vs_arm_a"]["ARM_E_CONTEXT_TRANSLATION"]),
        ("ARM_E_OOD", conf_ood["vs_arm_a"]["ARM_E_CONTEXT_TRANSLATION"]),
        ("ARM_C_ID", conf_id["vs_arm_a"]["ARM_C_ESTABLISHED_ADAPTIVE"]),
        ("ARM_C_OOD", conf_ood["vs_arm_a"]["ARM_C_ESTABLISHED_ADAPTIVE"]),
    ]
    cf1_holm = holm_bonferroni([x[1]["p_perm_two_sided"] for x in cf1_specs])
    cf1_p_map = {k: ph for (k, _), ph in zip(cf1_specs, cf1_holm)}

    def _pass_s18_opt(c: Dict[str, Any], ph: float) -> bool:
        return bool(
            (c["rel_makespan_improvement_pct"] >= 1.5 or c["rel_cpm_gap_improvement_pct"] >= 8.0)
            and c["ci_excludes_zero_favorable"]
            and ph < 0.05
        )

    cf1_e_id = _pass_s18_opt(conf_id["vs_arm_a"]["ARM_E_CONTEXT_TRANSLATION"], cf1_p_map["ARM_E_ID"])
    cf1_e_ood = _pass_s18_opt(conf_ood["vs_arm_a"]["ARM_E_CONTEXT_TRANSLATION"], cf1_p_map["ARM_E_OOD"])
    cf1_c_id = _pass_s18_opt(conf_id["vs_arm_a"]["ARM_C_ESTABLISHED_ADAPTIVE"], cf1_p_map["ARM_C_ID"])
    cf1_c_ood = _pass_s18_opt(conf_ood["vs_arm_a"]["ARM_C_ESTABLISHED_ADAPTIVE"], cf1_p_map["ARM_C_OOD"])

    # Claim Family 2: Structural Knowledge Transfer Gate (Arm E vs D, Arm E vs F on BOTH ID & OOD, neg-transfer < D)
    cf2_specs = [
        ("E_vs_D_ID", conf_id["arm_e_head_to_head"]["ARM_E_vs_ARM_D_LITERAL_TRANSFER"]),
        ("E_vs_D_OOD", conf_ood["arm_e_head_to_head"]["ARM_E_vs_ARM_D_LITERAL_TRANSFER"]),
        ("E_vs_F_ID", conf_id["arm_e_head_to_head"]["ARM_E_vs_ARM_F_SHUFFLED_IRRELEVANT"]),
        ("E_vs_F_OOD", conf_ood["arm_e_head_to_head"]["ARM_E_vs_ARM_F_SHUFFLED_IRRELEVANT"]),
    ]
    cf2_holm = holm_bonferroni([x[1]["p_perm_two_sided"] for x in cf2_specs])
    cf2_p_map = {k: ph for (k, _), ph in zip(cf2_specs, cf2_holm)}
    cf2_beats_d_both = (
        conf_id["arm_e_head_to_head"]["ARM_E_vs_ARM_D_LITERAL_TRANSFER"]["ci_excludes_zero_favorable"]
        and cf2_p_map["E_vs_D_ID"] < 0.05
        and conf_ood["arm_e_head_to_head"]["ARM_E_vs_ARM_D_LITERAL_TRANSFER"]["ci_excludes_zero_favorable"]
        and cf2_p_map["E_vs_D_OOD"] < 0.05
    )
    cf2_beats_f_both = (
        conf_id["arm_e_head_to_head"]["ARM_E_vs_ARM_F_SHUFFLED_IRRELEVANT"]["ci_excludes_zero_favorable"]
        and cf2_p_map["E_vs_F_ID"] < 0.05
        and conf_ood["arm_e_head_to_head"]["ARM_E_vs_ARM_F_SHUFFLED_IRRELEVANT"]["ci_excludes_zero_favorable"]
        and cf2_p_map["E_vs_F_OOD"] < 0.05
    )
    cf2_neg_transfer_better = (
        conf_ood["vs_arm_a"]["ARM_E_CONTEXT_TRANSLATION"]["negative_transfer_rate"]
        < conf_ood["vs_arm_a"]["ARM_D_LITERAL_TRANSFER"]["negative_transfer_rate"]
    )
    cf2_beats_g_either = (
        conf_id["arm_e_head_to_head"]["ARM_E_vs_ARM_G_TARGET_ONLY_16"]["rel_makespan_improvement_pct"] >= 0.0
        and conf_ood["arm_e_head_to_head"]["ARM_E_vs_ARM_G_TARGET_ONLY_16"]["rel_makespan_improvement_pct"] >= 0.0
    )
    cf2_pass_core = bool(cf2_beats_d_both and cf2_beats_f_both and cf2_neg_transfer_better)

    # Claim Family 3: Adaptive Plasticity & Graceful Unlearning Gate
    um = conf_aba["unlearning_and_recovery_metrics"]
    ph_b = conf_aba["phase_summary"]["PHASE_2_B_TIGHT"]
    ph_a2 = conf_aba["phase_summary"]["PHASE_3_A2_SPARSE"]
    cf3_holm = holm_bonferroni([
        ph_b["paired_contrasts_adaptive"]["vs_FROZEN_KNOWLEDGE_A"]["p_perm"],
        ph_a2["paired_contrasts_adaptive"]["vs_NO_KNOWLEDGE_BASELINE"]["p_perm"],
    ])
    cf3_reg_b_red = ph_b["cumulative_regret_vs_oracle"]["adaptive_regret_reduction_vs_frozen_a_pct"]
    cf3_det_ok = um["instances_to_detect_shift_b"] is not None and um["instances_to_detect_shift_b"] <= 8
    cf3_b_pass = bool(cf3_reg_b_red >= 30.0 and cf3_det_ok and cf3_holm[0] < 0.05)
    cf3_a2_rec_ok = bool(
        um["instances_to_recover_a2"] is not None
        and ph_a2["paired_contrasts_adaptive"]["vs_NO_KNOWLEDGE_BASELINE"]["rel_mk_pct"] > 0.0
        and cf3_holm[1] < 0.05
        and um["total_adaptive_overhead_cpu_sec"] < um["memoryless_rediscovery_cpu_sec"]
    )
    cf3_safety_ok = bool(
        um["false_positive_rate_pct"] <= 10.0
        and um["unrelated_invariant_knowledge_preserved_pct"] == 100.0
        and um["ka_epistemic_validity_preserved_not_falsified"]
    )
    cf3_pass = bool(cf3_b_pass and cf3_a2_rec_ok and cf3_safety_ok)

    claim_decisions = {
        "claim_family_1_optimization_gate": {
            "threshold": ">=1.5% makespan OR >=8.0% CPM gap, 95% CI > 0, p_Holm < 0.05 on BOTH ID & OOD",
            "arm_e_id_010s_vs_a_pct": conf_id["vs_arm_a"]["ARM_E_CONTEXT_TRANSLATION"]["rel_makespan_improvement_pct"],
            "arm_e_ood_020s_vs_a_pct": conf_ood["vs_arm_a"]["ARM_E_CONTEXT_TRANSLATION"]["rel_makespan_improvement_pct"],
            "arm_e_id_p_holm": cf1_p_map["ARM_E_ID"],
            "arm_e_ood_p_holm": cf1_p_map["ARM_E_OOD"],
            "ARM_E_vs_ARM_A_passed": bool(cf1_e_id and cf1_e_ood),
            "ARM_C_ESTABLISHED_ALNS_vs_ARM_A_id_pct": conf_id["vs_arm_a"]["ARM_C_ESTABLISHED_ADAPTIVE"]["rel_makespan_improvement_pct"],
            "ARM_C_ESTABLISHED_ALNS_vs_ARM_A_ood_pct": conf_ood["vs_arm_a"]["ARM_C_ESTABLISHED_ADAPTIVE"]["rel_makespan_improvement_pct"],
            "ARM_C_ESTABLISHED_ALNS_passed_s18_bar": bool(cf1_c_id and cf1_c_ood),
            "ekg_promotion_verdict_arm_e": "COMPOSED_VERIFIED" if (cf1_e_id and cf1_e_ood) else "HELD_BELOW_PRE_REGISTERED_THRESHOLD",
        },
        "claim_family_2_transfer_gate": {
            "beats_literal_arm_d_both_splits": cf2_beats_d_both,
            "beats_shuffled_arm_f_both_splits": cf2_beats_f_both,
            "lower_ood_negative_transfer_than_d": cf2_neg_transfer_better,
            "beats_or_matches_target_only_arm_g16_both": cf2_beats_g_either,
            "p_holm_map": cf2_p_map,
            "passed": cf2_pass_core,
            "honest_verdict": (
                "PARTIAL_TRANSFER_VERIFIED_BEATS_D_AND_F_BUT_DOES_NOT_BEAT_TARGET_ONLY_OR_ALNS"
                if (cf2_pass_core and not cf2_beats_g_either) else
                ("TRANSFER_VERIFIED" if cf2_pass_core else "TRANSFER_HELD")
            ),
        },
        "claim_family_3_adaptive_plasticity_gate": {
            "regime_b_regret_reduction_pct": cf3_reg_b_red,
            "detection_within_8_instances": cf3_det_ok,
            "regime_b_p_holm": cf3_holm[0],
            "regime_a2_recovery_passed": cf3_a2_rec_ok,
            "regime_a2_vs_baseline_p_holm": cf3_holm[1],
            "safety_fp_and_invariant_preservation_passed": cf3_safety_ok,
            "passed": cf3_pass,
            "summary_metrics": {
                "reg_b_red_pct": cf3_reg_b_red,
                "det_insts": um["instances_to_detect_shift_b"],
                "rec_a2_insts": um["instances_to_recover_a2"],
                "fp_rate_pct": um["false_positive_rate_pct"],
                "unrelated_preserved_pct": um["unrelated_invariant_knowledge_preserved_pct"],
                "cpu_savings_pct": um["retention_vs_rediscovery_cpu_savings_pct"],
            },
            "ekg_verdict": "VERIFIED_AUTHENTICATED" if cf3_pass else "HELD",
        },
    }

    ekg, rcpt_id = _build_s19_final_ekg(cfg, claim_decisions, all_mans)
    ekg_digest = ekg.save(ekg_path)

    res = {
        "stage": "SPRINT19_P6_SINGLE_SHOT_UNTOUCHED_CONFIRMATION",
        "paid_llm_spend_usd": 0.0,
        "harness_seal_sha256": S19_HARNESS_SEAL_SHA256,
        "manifests_confirmed": {
            "S19_RCPSP_CONFIRM_ID": rc_mans["S19_RCPSP_CONFIRM_ID"],
            "S19_RCPSP_CONFIRM_OOD": rc_mans["S19_RCPSP_CONFIRM_OOD"],
            "S19_SHIFT_CONFIRM_B_SPARSE": sh_mans["S19_SHIFT_CONFIRM_B"],
            "S19_SHIFT_CONFIRM_A_TIGHT": sh_mans["S19_SHIFT_CONFIRM_A"],
        },
        "s18_sat_confirm_splits_preserved_untouched": ["S18_SAT_CONFIRM_ID", "S18_SAT_CONFIRM_OOD"],
        "exact_c_removal_verified": exact_removal,
        "confirm_rcpsp_id_0.10s": conf_id,
        "confirm_rcpsp_ood_0.20s": conf_ood,
        "confirm_shift_aba": conf_aba,
        "claim_decisions": claim_decisions,
        "final_ekg_path": str(ekg_path),
        "final_ekg_digest": ekg_digest,
        "primary_receipt_id": rcpt_id,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
        "elapsed_cpu_sec": round(time.process_time() - c0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint19_translation/receipts/S19_P6_CONFIRMATION_RECEIPT.json"))
    ap.add_argument("--ekg", type=Path, default=Path("comp_sprint19_translation/receipts/S19_FINAL_EKG.json"))
    ap.add_argument("--p4", type=Path, default=Path(r"C:\Users\jcrai\.gemini\antigravity-cli\brain\0504bf4a-bea6-4a5e-a975-bebf56220986\scratch\S19_P4_TRANSFER_VAL_RECEIPT.json"))
    args = ap.parse_args()
    r = run_s19_p6_confirmation(args.out, args.ekg, args.p4)
    print(f"\nSaved P6 Untouched Confirmation to {args.out} in {r['elapsed_wall_sec']:.1f}s ($0.00 spend)")
    for sname, blk in (("CONFIRM_ID (0.10s)", r["confirm_rcpsp_id_0.10s"]), ("CONFIRM_OOD (0.20s)", r["confirm_rcpsp_ood_0.20s"])):
        print(f"\n=== {sname} (N={blk['n_tasks']}) ===")
        for nm, ev in blk["results"].items():
            c = blk["vs_arm_a"].get(nm)
            cstr = "BASE" if c is None else f"{c['rel_makespan_improvement_pct']:+.3f}% CI={c['rel_makespan_improv_ci95_pct']} gap={c['rel_cpm_gap_improvement_pct']:+.2f}% W/L/T={c['task_w_l_t']} neg={c['negative_transfer_rate']:.2f} p={c['p_perm_two_sided']}"
            print(f"  {nm:28s}: mk={ev['mean_makespan']:.3f} auc={ev['anytime_mean_mk']:.3f} | {cstr}")
        print("  -- ARM E Head-to-Head --")
        for k, v in blk["arm_e_head_to_head"].items():
            print(f"    {k:38s}: {v['rel_makespan_improvement_pct']:+.3f}% CI={v['rel_makespan_improv_ci95_pct']} W/L/T={v['task_w_l_t']} p={v['p_perm_two_sided']}")
    print("\n=== CLAIM DECISIONS ===")
    print(json.dumps(r["claim_decisions"], indent=2))
