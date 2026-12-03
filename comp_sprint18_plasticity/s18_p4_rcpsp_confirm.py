"""Sprint 18 Option A ($0.00 Spend) — Single-Shot Independent Confirmation of Non-SAT RCPSP Transfer.

Evaluates the frozen `S18_RCPSP_VAL`-selected candidates ONCE on completely untouched:
  - `S18_RCPSP_CONFIRM_ID`  (N = 36, 40..52 jobs, 5 seeds = 180 runs/config; 0.05s & 0.10s + fixed 60 iters)
  - `S18_RCPSP_CONFIRM_OOD` (N = 30, 56..72 jobs, 5 seeds = 150 runs/config; 0.10s & 0.20s + fixed 60 iters)

Candidates & Comparators:
  - `ILS_PLUS_C_WINNER`            : DEV/VAL-selected winner (`rcpsp_perturbation_rate = 0.30`) — infrastructure transfer
  - `SAT_PRINCIPLES_TRANSFER_ONLY` : Zero-RCPSP-feature transfer of SAT principles (stagnation ramp + periodic
                                     restart + `log1p_pos(swap_age) - 0.5 * swap_count`) — algorithmic transfer
  - `ILS_LFT_FBI_BASE`             : Frozen strong established metaheuristic baseline (`p_perturb = 0.15`)
  - `ILS_NOOP_HOOK`                : Modular overhead control
  - `ILS_PLUS_C_REMOVED`           : Exact bit-for-bit deterministic recovery check on CONFIRM_ID[0] & CONFIRM_OOD[0]
  - `ILS_WRONG_C`                  : Negative causal control (over-restricted perturbation `0.03` + inverted swap bias)
  - Single-pass classic RCPSP heuristics: `SSGS_EST`, `SSGS_MTS`, `SSGS_GRPW`, `SSGS_LFT`, `SSGS_LFT_FBI`

Applies pre-registered paired task-clustered bootstrap 95% CIs, exact paired mean-delta sign-flip
permutation tests, secondary rank-only Wilcoxon diagnostics, and global Holm-Bonferroni correction across
all 4 primary confirmation contrasts ({ILS_PLUS_C_WINNER, SAT_PRINCIPLES_TRANSFER_ONLY} x {ID 0.10s, OOD 0.20s}).
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence, Tuple

from comp_sprint3.sprint3_runner import paired_wilcoxon_stats
from comp_sprint17_composition.s17_ekg import (
    ExecutableArtifact,
    ExecutableKnowledgeGraph,
    VerificationAuthority,
)
from comp_sprint17_composition.s17_p5_cumulative_and_confirm import holm_bonferroni
from comp_sprint18_plasticity.s18_benchmarks import (
    RCPSPInstance,
    build_s18_rcpsp_suites,
)
from comp_sprint18_plasticity.s18_rcpsp_domain import (
    RCPSP_HOOK_SCHEMAS,
    S18_RCPSP_HARNESS_SEAL_SHA256,
    RCPSPHookBundle,
    evaluate_rcpsp_suite,
    paired_rcpsp_comparison,
    run_modular_rcpsp_solver,
    run_rcpsp_baseline_single_pass,
)


def _paired_wilcoxon_rcpsp(cand_eval: Dict[str, Any], base_eval: Dict[str, Any]) -> float:
    tkeys = sorted(set(cand_eval["per_task_makespan"].keys()) & set(base_eval["per_task_makespan"].keys()))
    deltas = [cand_eval["per_task_makespan"][k] - base_eval["per_task_makespan"][k] for k in tkeys]
    return float(paired_wilcoxon_stats(deltas).get("p_two", 1.0))


def build_rcpsp_ekg(
    winner_hooks: Mapping[str, str],
    sat_transfer_hooks: Mapping[str, str],
) -> Tuple[ExecutableKnowledgeGraph, Dict[str, str]]:
    """Build tamper-evident EKG for non-SAT RCPSP transfer artifacts reusing shared `s17_ekg`."""
    ekg = ExecutableKnowledgeGraph()
    base_art = ExecutableArtifact(
        name="ILS_LFT_FBI_BASE",
        kind="FROZEN_BASELINE_SOLVER",
        claim="Immutable established RCPSP baseline: Serial SGS (LFT) + Forward-Backward Improvement + Iterated Local Search (p_perturb=0.15).",
        scope="rcpsp_renewable_dag_scheduling",
        typed_interface={"solver": "ILS_LFT_FBI", "base_perturb_rate": 0.15, "harness_seal": S18_RCPSP_HARNESS_SEAL_SHA256},
        formal_preconditions=["acyclic_precedence_dag", "renewable_resource_capacities", "exact_rcpsp_verifier"],
        invariants=["I_RCPSP_100pct_precedence_and_capacity_feasibility"],
        compatibility_constraints=["accepts_verifier_owned_rcpsp_dsl_hooks"],
        known_failure_regimes=["tight_resource_bottleneck_local_minima"],
        resource_profile={"harness_seal": S18_RCPSP_HARNESS_SEAL_SHA256},
        builtin_ref="s18_rcpsp_domain:ILS_LFT_FBI@p=0.15",
        verification_status="FROZEN_REFERENCE",
        lifecycle_state="VERIFIED",
    )
    id_base = ekg.register(base_art)

    def _register_comp(cname: str, claim: str, hmap: Mapping[str, str]) -> str:
        dep_ids = [id_base]
        hook_map: Dict[str, str] = {}
        for hname, dsl_src in sorted(hmap.items()):
            sc = RCPSP_HOOK_SCHEMAS[hname]
            hart = ExecutableArtifact(
                name=f"{cname}_{hname}",
                kind="FROZEN_PRIMITIVE",  # stored as content-addressed RCPSP DSL artifact
                claim=f"Verified restricted-DSL RCPSP residual hook for {hname}: {dsl_src}",
                scope="rcpsp_renewable_dag_scheduling",
                typed_interface=sc.canonical_dict(),
                formal_preconditions=[f"hook_scope:{hname}", "I_RCPSP_feasibility"],
                invariants=[f"output_bounds:{list(sc.output_bounds)}", f"return_type:{sc.return_type}"],
                compatibility_constraints=[f"hook_slot:{hname}"],
                known_failure_regimes=[],
                resource_profile={"dsl_source": dsl_src},
                dependencies=[id_base],
                hook_name=hname,
                dsl_source=dsl_src,
                canonical_dsl=dsl_src,
                verification_status="UNVERIFIED_CANDIDATE",
                lifecycle_state="DISCOVERED",
            )
            hid = ekg.register(hart)
            dep_ids.append(hid)
            hook_map[hname] = hid
        comp = ExecutableArtifact(
            name=cname,
            kind="COMPOSED_EXECUTABLE",
            claim=claim,
            scope="rcpsp_renewable_dag_scheduling",
            typed_interface={"base_solver": base_art.builtin_ref, "active_hooks": sorted(hook_map.keys())},
            formal_preconditions=["acyclic_precedence_dag", "exact_rcpsp_verifier"],
            invariants=["I_RCPSP_100pct_precedence_and_capacity_feasibility"],
            compatibility_constraints=["modular_reference_composition_only"],
            known_failure_regimes=[],
            resource_profile={"n_active_hooks": len(hook_map)},
            dependencies=sorted(set(dep_ids)),
            composed_base_id=id_base,
            composed_hooks=hook_map,
            verification_status="COMPOSED_UNVERIFIED",
            lifecycle_state="DISCOVERED",
        )
        return ekg.register(comp)

    id_win = _register_comp(
        "ILS_PLUS_C_WINNER",
        "RCPSP Stage 0 DEV/VAL-selected modular composition over frozen ILS_LFT_FBI.",
        winner_hooks,
    )
    id_tr = _register_comp(
        "SAT_PRINCIPLES_TRANSFER_ONLY",
        "Zero-RCPSP-feature transfer of abstract Sprint 17 SAT principles onto frozen ILS_LFT_FBI.",
        sat_transfer_hooks,
    )
    return ekg, {"BASE": id_base, "WINNER": id_win, "SAT_TRANSFER": id_tr}


def run_s18_rcpsp_confirmation(
    out_path: Path,
    ekg_path: Path,
    p4_offline_path: Path = Path("comp_sprint18_plasticity/receipts/S18_P4_RCPSP_OFFLINE_RECEIPT.json"),
    *,
    confirm_seeds: Sequence[int] = (0, 1, 2, 3, 4),
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    c0 = time.process_time()

    p4_off = json.loads(p4_offline_path.read_text(encoding="utf-8"))
    winner_hooks: Dict[str, str] = dict(p4_off["selected_winner"]["hooks"])
    sat_transfer_hooks: Dict[str, str] = dict(p4_off["sat_transfer_hooks"])

    suites, mans = build_s18_rcpsp_suites()
    id_insts = suites["S18_RCPSP_CONFIRM_ID"]
    ood_insts = suites["S18_RCPSP_CONFIRM_OOD"]

    b_win = RCPSPHookBundle.from_dsl_expressions(winner_hooks)
    b_tr = RCPSPHookBundle.from_dsl_expressions(sat_transfer_hooks)
    b_noop = RCPSPHookBundle.noop_bundle()
    b_rem = RCPSPHookBundle()
    b_wrong = RCPSPHookBundle.from_dsl_expressions({
        "rcpsp_perturbation_rate": "0.03",
        "rcpsp_swap_bias": "-(v_bottleneck - u_bottleneck) + swap_count",
    })

    # Exact bit-for-bit C-removal verification on BOTH untouched CONFIRM_ID[0] & CONFIRM_OOD[0]
    exact_removal: Dict[str, bool] = {}
    for sname, s_inst in (("S18_RCPSP_CONFIRM_ID", id_insts[0]), ("S18_RCPSP_CONFIRM_OOD", ood_insts[0])):
        _, mk1, m1 = run_modular_rcpsp_solver(s_inst, hooks=None, max_iters=40, wall_limit_sec=None, seed=0, record_trajectory=True)
        _, mk2, m2 = run_modular_rcpsp_solver(s_inst, hooks=b_rem, max_iters=40, wall_limit_sec=None, seed=0, record_trajectory=True)
        ok_eq = (mk1 == mk2) and (m1["trajectory"] == m2["trajectory"]) and (m1["best_starts"] == m2["best_starts"])
        assert ok_eq, f"CRITICAL: RCPSP C-removal failed bit-for-bit check on {sname}!"
        exact_removal[sname] = ok_eq

    def _eval_split(
        insts: Sequence[RCPSPInstance],
        wall_budgets: Sequence[float],
    ) -> Dict[str, Any]:
        single_pass: Dict[str, Any] = {}
        for rname in ("SSGS_EST", "SSGS_MTS", "SSGS_GRPW", "SSGS_LFT", "SSGS_LFT_FBI"):
            single_pass[rname] = evaluate_rcpsp_suite(
                insts, lambda inst, sd, _r=rname: run_rcpsp_baseline_single_pass(inst, _r), seeds=(0,), n_boot=200
            )

        by_budget: Dict[str, Any] = {}
        budget_specs: List[Tuple[str, Any, int]] = [(f"{w:.2f}s", w, 1500) for w in wall_budgets] + [("fixed_60_iters", None, 60)]
        for bkey, wlim, mit in budget_specs:
            ev_base = evaluate_rcpsp_suite(
                insts, lambda inst, sd, _w=wlim, _m=mit: run_modular_rcpsp_solver(inst, hooks=None, max_iters=_m, wall_limit_sec=_w, seed=sd), seeds=confirm_seeds
            )
            ev_noop = evaluate_rcpsp_suite(
                insts, lambda inst, sd, _w=wlim, _m=mit: run_modular_rcpsp_solver(inst, hooks=b_noop, max_iters=_m, wall_limit_sec=_w, seed=sd), seeds=confirm_seeds
            )
            ev_rem = evaluate_rcpsp_suite(
                insts, lambda inst, sd, _w=wlim, _m=mit: run_modular_rcpsp_solver(inst, hooks=b_rem, max_iters=_m, wall_limit_sec=_w, seed=sd), seeds=confirm_seeds
            )
            ev_win = evaluate_rcpsp_suite(
                insts, lambda inst, sd, _w=wlim, _m=mit: run_modular_rcpsp_solver(inst, hooks=b_win, max_iters=_m, wall_limit_sec=_w, seed=sd), seeds=confirm_seeds
            )
            ev_tr = evaluate_rcpsp_suite(
                insts, lambda inst, sd, _w=wlim, _m=mit: run_modular_rcpsp_solver(inst, hooks=b_tr, max_iters=_m, wall_limit_sec=_w, seed=sd), seeds=confirm_seeds
            )
            ev_wr = evaluate_rcpsp_suite(
                insts, lambda inst, sd, _w=wlim, _m=mit: run_modular_rcpsp_solver(inst, hooks=b_wrong, max_iters=_m, wall_limit_sec=_w, seed=sd), seeds=confirm_seeds
            )
            assert all(x["all_feasible"] for x in (ev_base, ev_noop, ev_rem, ev_win, ev_tr, ev_wr))
            c_win = paired_rcpsp_comparison(ev_win, ev_base, n_boot=2000, n_perm=5000)
            c_tr = paired_rcpsp_comparison(ev_tr, ev_base, n_boot=2000, n_perm=5000)
            c_win["wilcoxon_p_two_secondary"] = round(_paired_wilcoxon_rcpsp(ev_win, ev_base), 6)
            c_tr["wilcoxon_p_two_secondary"] = round(_paired_wilcoxon_rcpsp(ev_tr, ev_base), 6)
            by_budget[bkey] = {
                "results": {
                    "ILS_LFT_FBI_BASE": ev_base,
                    "ILS_NOOP_HOOK": ev_noop,
                    "ILS_PLUS_C_REMOVED": ev_rem,
                    "ILS_PLUS_C_WINNER": ev_win,
                    "SAT_PRINCIPLES_TRANSFER_ONLY": ev_tr,
                    "ILS_WRONG_C": ev_wr,
                },
                "contrasts": {
                    "ILS_PLUS_C_WINNER": c_win,
                    "SAT_PRINCIPLES_TRANSFER_ONLY": c_tr,
                    "winner_vs_noop": paired_rcpsp_comparison(ev_win, ev_noop, n_boot=1000, n_perm=2000),
                    "winner_vs_wrong": paired_rcpsp_comparison(ev_win, ev_wr, n_boot=1000, n_perm=2000),
                },
                "noop_throughput_ratio": round(ev_noop["iters_per_cpu_sec"] / max(1e-6, ev_base["iters_per_cpu_sec"]), 4),
            }
        return {"n_tasks": len(insts), "seeds": list(confirm_seeds), "single_pass_baselines": single_pass, "by_budget": by_budget}

    print("Running single-shot confirmation on S18_RCPSP_CONFIRM_ID (N=36, 5 seeds)...", flush=True)
    conf_id = _eval_split(id_insts, (0.05, 0.10))
    print("Running single-shot confirmation on S18_RCPSP_CONFIRM_OOD (N=30, 5 seeds)...", flush=True)
    conf_ood = _eval_split(ood_insts, (0.10, 0.20))

    # Global Holm-Bonferroni across all 4 primary confirmation contrasts ({WINNER, SAT_TRANSFER} x {ID 0.10s, OOD 0.20s})
    primary_specs = [
        ("ILS_PLUS_C_WINNER", "ID_0.10s", conf_id["by_budget"]["0.10s"]["contrasts"]["ILS_PLUS_C_WINNER"]),
        ("ILS_PLUS_C_WINNER", "OOD_0.20s", conf_ood["by_budget"]["0.20s"]["contrasts"]["ILS_PLUS_C_WINNER"]),
        ("SAT_PRINCIPLES_TRANSFER_ONLY", "ID_0.10s", conf_id["by_budget"]["0.10s"]["contrasts"]["SAT_PRINCIPLES_TRANSFER_ONLY"]),
        ("SAT_PRINCIPLES_TRANSFER_ONLY", "OOD_0.20s", conf_ood["by_budget"]["0.20s"]["contrasts"]["SAT_PRINCIPLES_TRANSFER_ONLY"]),
    ]
    p_holm_list = holm_bonferroni([x[2]["p_perm_two_sided"] for x in primary_specs])
    p_holm_map = {(c, s): ph for (c, s, _), ph in zip(primary_specs, p_holm_list)}

    ekg, ids = build_rcpsp_ekg(winner_hooks, sat_transfer_hooks)
    auth = VerificationAuthority(authority_id="prometheus_s18_rcpsp_independent_harness")

    promotion_decisions: Dict[str, Any] = {}
    for cname, ekg_key in (("ILS_PLUS_C_WINNER", "WINNER"), ("SAT_PRINCIPLES_TRANSFER_ONLY", "SAT_TRANSFER")):
        c_id = conf_id["by_budget"]["0.10s"]["contrasts"][cname]
        c_ood = conf_ood["by_budget"]["0.20s"]["contrasts"][cname]
        ph_id = p_holm_map[(cname, "ID_0.10s")]
        ph_ood = p_holm_map[(cname, "OOD_0.20s")]

        # Pre-registered RCPSP threshold: >= 1.5% makespan reduction OR >= 8.0% CPM gap reduction, CI > 0, p_perm_Holm < 0.05, 100% feasible
        id_pass = (
            (c_id["rel_makespan_improvement_pct"] >= 1.5 or c_id["rel_cpm_gap_improvement_pct"] >= 8.0)
            and c_id["ci_excludes_zero_favorable"]
            and ph_id < 0.05
        )
        ood_pass = (
            (c_ood["rel_makespan_improvement_pct"] >= 1.5 or c_ood["rel_cpm_gap_improvement_pct"] >= 8.0)
            and c_ood["ci_excludes_zero_favorable"]
            and ph_ood < 0.05
        )
        both_pass = bool(id_pass and ood_pass)
        art = ekg.get(ids[ekg_key])
        rcpt = auth.issue_receipt(
            art,
            benchmark_split="S18_RCPSP_CONFIRM_ID_AND_OOD",
            benchmark_manifest_sha256=f"{mans['S18_RCPSP_CONFIRM_ID'][:16]}+{mans['S18_RCPSP_CONFIRM_OOD'][:16]}",
            metrics={
                "id_010s_rel_mk_pct": c_id["rel_makespan_improvement_pct"],
                "id_010s_ci95": c_id["rel_makespan_improv_ci95_pct"],
                "id_010s_rel_gap_pct": c_id["rel_cpm_gap_improvement_pct"],
                "id_010s_p_perm_holm": ph_id,
                "ood_020s_rel_mk_pct": c_ood["rel_makespan_improvement_pct"],
                "ood_020s_ci95": c_ood["rel_makespan_improv_ci95_pct"],
                "ood_020s_rel_gap_pct": c_ood["rel_cpm_gap_improvement_pct"],
                "ood_020s_p_perm_holm": ph_ood,
                "all_feasible": True,
            },
            passed_criteria=both_pass,
            harness_seal_sha256=S18_RCPSP_HARNESS_SEAL_SHA256,
        )
        if both_pass:
            # Verify against RCPSP harness seal explicitly before promotion
            ok_v, rsn = auth.verify_receipt(rcpt, art, expected_harness_seal=S18_RCPSP_HARNESS_SEAL_SHA256, require_passed=True)
            assert ok_v, rsn
            d_art = art.to_dict()
            d_art["verification_status"] = "COMPOSED_VERIFIED"
            d_art["lifecycle_state"] = "VERIFIED"
            d_art["verification_certificate"] = rcpt.to_dict()
            d_art["evidence_receipts"] = list(art.evidence_receipts) + [rcpt.to_dict()]
            updated = ExecutableArtifact.from_dict(d_art, verify_integrity=False)
            ekg._artifacts[updated.artifact_id] = updated
            status_str = "COMPOSED_VERIFIED_CONFIRMED_ID_AND_OOD"
        else:
            status_str = "HELD_BELOW_PRE_REGISTERED_THRESHOLD"

        promotion_decisions[cname] = {
            "id_010s_pass": id_pass,
            "ood_020s_pass": ood_pass,
            "both_pass": both_pass,
            "id_010s_p_perm_holm": ph_id,
            "ood_020s_p_perm_holm": ph_ood,
            "ekg_status": status_str,
            "receipt_id": rcpt.receipt_id,
        }

    ekg_digest = ekg.save(ekg_path)
    res = {
        "stage": "SPRINT18_OPTION_A_RCPSP_SINGLE_SHOT_CONFIRMATION",
        "paid_llm_spend_usd": 0.0,
        "rcpsp_harness_seal_sha256": S18_RCPSP_HARNESS_SEAL_SHA256,
        "s18_rcpsp_manifests": mans,
        "sat_confirm_splits_still_untouched": ["S18_SAT_CONFIRM_ID", "S18_SAT_CONFIRM_OOD"],
        "winner_hooks": winner_hooks,
        "sat_transfer_hooks": sat_transfer_hooks,
        "exact_c_removal_verified": exact_removal,
        "confirm_id": conf_id,
        "confirm_ood": conf_ood,
        "promotion_decisions": promotion_decisions,
        "final_rcpsp_ekg_path": str(ekg_path),
        "final_rcpsp_ekg_digest": ekg_digest,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
        "elapsed_cpu_sec": round(time.process_time() - c0, 3),
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint18_plasticity/receipts/S18_P4_RCPSP_CONFIRMATION_RECEIPT.json"))
    ap.add_argument("--ekg", type=Path, default=Path("comp_sprint18_plasticity/receipts/S18_RCPSP_FINAL_EKG.json"))
    args = ap.parse_args()
    r = run_s18_rcpsp_confirmation(args.out, args.ekg)
    print(f"\nSaved RCPSP Confirmation Receipt to {args.out} in {r['elapsed_wall_sec']:.1f}s ($0.00 paid spend)")
    for sname, blk in (("CONFIRM_ID", r["confirm_id"]), ("CONFIRM_OOD", r["confirm_ood"])):
        print(f"\n=== {sname} (N={blk['n_tasks']}) ===")
        for bk, bd in blk["by_budget"].items():
            print(f"  Budget {bk} (NOOP={bd['noop_throughput_ratio']}x):")
            for nm in ("ILS_LFT_FBI_BASE", "ILS_NOOP_HOOK", "ILS_PLUS_C_REMOVED", "ILS_PLUS_C_WINNER", "SAT_PRINCIPLES_TRANSFER_ONLY", "ILS_WRONG_C"):
                ev = bd["results"][nm]
                print(f"    {nm:30s}: mk={ev['mean_makespan']:.3f} gap={ev['mean_gap_above_cpm']:.3f} feas={ev['all_feasible']}")
            cw = bd["contrasts"]["ILS_PLUS_C_WINNER"]
            ct = bd["contrasts"]["SAT_PRINCIPLES_TRANSFER_ONLY"]
            print(f"    Winner vs Base      : mk={cw['rel_makespan_improvement_pct']:+.3f}% CI={cw['rel_makespan_improv_ci95_pct']} gap={cw['rel_cpm_gap_improvement_pct']:+.2f}% W/L/T={cw['task_w_l_t']} p_perm={cw['p_perm_two_sided']} p_wilc={cw['wilcoxon_p_two_secondary']}")
            print(f"    SAT-Transfer vs Base: mk={ct['rel_makespan_improvement_pct']:+.3f}% CI={ct['rel_makespan_improv_ci95_pct']} gap={ct['rel_cpm_gap_improvement_pct']:+.2f}% W/L/T={ct['task_w_l_t']} p_perm={ct['p_perm_two_sided']} p_wilc={ct['wilcoxon_p_two_secondary']}")
    print("\n=== PROMOTION DECISIONS ===")
    for k, v in r["promotion_decisions"].items():
        print(f"  {k:30s}: {v}")
