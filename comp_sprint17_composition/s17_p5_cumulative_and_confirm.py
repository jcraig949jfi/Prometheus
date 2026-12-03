"""Sprint 17 Stage 1B — Track P5: 2x2 Cumulative Intelligence Factorial & Single-Shot Fresh Confirmation ($15 Cap).

Part P5A — Strict 2x2 Factorial Multi-Cycle Cumulative Discovery (S0 -> S1 -> S2 -> S3):
  Separates Prior Knowledge Retention x Residual Empirical Observations over the EXACT SAME immutable
  `SCORE_AND_AGE_AB` executable baseline, restricted typed DSL hooks, and blinded `OpaqueHookCodec`:
    - Arm A (`NEITHER`)       : Prior Knowledge = No,  Residual Observations = No
    - Arm B (`PRIOR_ONLY`)    : Prior Knowledge = Yes, Residual Observations = No
    - Arm C (`RESIDUAL_ONLY`) : Prior Knowledge = No,  Residual Observations = Yes
    - Arm D (`BOTH`)          : Prior Knowledge = Yes, Residual Observations = Yes

  Runs K = 3 independent lineages per arm x 3 successive discovery cycles (36 cycle episodes) on `S17_DEV`,
  then evaluates COMPLETE lineage distributions (including abstentions, regressions, rejections, verified
  discoveries per dollar/CPU-hour, knowledge reuse, and cycle progression) on `S17_VAL`.

Part P5B — Single-Shot Independent Confirmation on Untouched `S17_CONFIRM_ID` (N=36) & `S17_CONFIRM_OOD` (N=30):
  Freezes the VAL-selected candidates from P3, P4, and P5 alongside `FROZEN_AB`, `AB_NOOP_HOOK`,
  `AB_PLUS_C_REMOVED`, `AB_WRONG_C`, `PROBSAT_CB23`, `WALKSAT_SKC_030`, and `PAWS_WEIGHTED_AB`.
  Applies paired task-clustered bootstrap 95% CIs, paired Wilcoxon two-sided p-values, and Holm-Bonferroni
  multiplicity correction, issuing authenticated `VerificationAuthority` certificates in `S17_FINAL_EKG.json`
  ONLY for candidates clearing the pre-registered >= 5.0% paired PAR-2 threshold on BOTH ID and OOD.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from comp_sprint3.sprint3_runner import paired_wilcoxon_stats
from comp_sprint17_composition.s17_benchmarks import SATInstance, build_s17_sat_suites
from comp_sprint17_composition.s17_deterministic_discovery import (
    _screen_on_dev,
    make_corrupted_hook_expr,
)
from comp_sprint17_composition.s17_ekg import (
    ExecutableKnowledgeGraph,
    VerificationAuthority,
    build_frozen_s17_ekg,
)
from comp_sprint17_composition.s17_expression_dsl import (
    DSLValidationError,
    compile_dsl_expression,
)
from comp_sprint17_composition.s17_llm_substrate import (
    DEFAULT_S17_MODEL,
    DSL_SYNTAX_GUIDE,
    NEUTRAL_SLOT_MAP,
    BudgetExceededError,
    BudgetGuard,
    OpaqueHookCodec,
    assert_prompt_strictly_blinded,
    call_llm_isolated_metered,
    collect_neutral_residual_telemetry,
    extract_json_object,
    opaque_session_tag,
)
from comp_sprint17_composition.s17_modular_solver import (
    DEFAULT_BASE_NOISE,
    HOOK_SCHEMAS,
    S17_HARNESS_SEAL_SHA256,
    ResidualHookBundle,
    evaluate_solver_suite,
    paired_task_comparison,
    run_matched_baseline_solver,
    run_modular_sat_solver,
)
from comp_sprint17_composition.s17_p4_heterogeneous import _decode_and_screen_proposals

P5_FACTORIAL_ARMS: Dict[str, Tuple[bool, bool]] = {
    "ARM_A_NEITHER": (False, False),
    "ARM_B_PRIOR_ONLY": (True, False),
    "ARM_C_RESIDUAL_ONLY": (False, True),
    "ARM_D_BOTH": (True, True),
}


# ---------------------------------------------------------------------------
# Blinded P5 Cycle Prompt Builder (Zero Domain or Arm-Label Leakage)
# ---------------------------------------------------------------------------

def build_p5_cycle_prompt(
    *,
    session_tag: str,
    cycle_idx: int,
    codec: OpaqueHookCodec,
    prior_knowledge_block: Optional[Dict[str, Any]] = None,
    residual_telemetry_block: Optional[Dict[str, Any]] = None,
) -> str:
    pk_sec = ""
    if prior_knowledge_block is not None:
        pk_sec = (
            "\nRETAINED EXECUTABLE KNOWLEDGE GRAPH STATE FROM PREVIOUS CYCLES "
            "(all expressions are in the exact same opaque DSL; you may preserve verified slots "
            "and add or refine complementary slots without breaking existing performance):\n"
            f"```json\n{json.dumps(prior_knowledge_block, indent=2)}\n```\n"
        )
    obs_sec = ""
    if residual_telemetry_block is not None:
        obs_sec = (
            "\nEMPIRICAL FAILURE & VARIABLE TELEMETRY COLLECTED FROM EXECUTING THE CURRENT SOLVER ON DEV:\n"
            f"```json\n{json.dumps(residual_telemetry_block, indent=2)}\n```\n"
        )
    if not pk_sec and not obs_sec:
        context_note = (
            "\nNo empirical trace logs or prior cycle artifacts are provided for this session. "
            "Propose up to 3 parsimonious hook configurations from first principles of discrete local search "
            "(or return an empty list if abstaining).\n"
        )
    else:
        context_note = ""

    prompt = (
        f"You are an autonomous algorithm researcher ({session_tag}, Iteration {cycle_idx}) working on "
        "modular residual composition for an immutable discrete local-search solver.\n"
        "Core baseline invariants are verifier-protected and cannot be overwritten; leaving a slot as `null` "
        "preserves the fast baseline behavior with zero dispatch overhead.\n\n"
        "AUTHORIZED HOOK SLOTS & TYPED OPAQUE VARIABLE SCHEMAS:\n"
        f"```json\n{json.dumps(codec.neutral_schema_block(), indent=2)}\n```\n"
        f"{DSL_SYNTAX_GUIDE}"
        f"{context_note}"
        f"{pk_sec}"
        f"{obs_sec}\n"
        "TASK:\n"
        "Propose up to 3 competing, parsimonious modular hook configurations (`proposals`) aimed at lowering "
        "wall-clock PAR-2 (lower is better) and increasing solve rate, OR return `\"proposals\": []` to abstain.\n"
        "Every active slot must use ONLY its declared `allowed_vars` and exact `return_type` (`num` or `bool`).\n\n"
        "Return ONLY a single valid JSON object inside ```json ... ```:\n"
        "{\n"
        "  \"analysis\": \"concise reasoning\",\n"
        "  \"proposals\": [\n"
        "    {\n"
        "      \"name\": \"cand_1\",\n"
        "      \"rationale\": \"why this improves PAR-2 under strict wall-clock accounting\",\n"
        "      \"hooks\": {\n"
        "        \"slot_tie\": null,\n"
        "        \"slot_explore\": \"... or null\",\n"
        "        \"slot_weight\": null,\n"
        "        \"slot_restart\": \"... or null\",\n"
        "        \"slot_escape\": \"... or null\"\n"
        "      }\n"
        "    }\n"
        "  ]\n"
        "}\n"
    )
    assert_prompt_strictly_blinded(prompt)
    return prompt


# ---------------------------------------------------------------------------
# P5A — 2x2 Factorial Multi-Cycle Lineage Runner
# ---------------------------------------------------------------------------

def _run_p5_lineage(
    *,
    arm_name: str,
    retain_prior: bool,
    provide_residual: bool,
    lineage_idx: int,
    dev_insts: Sequence[SATInstance],
    dev_base_par2: float,
    dev_base_sr: float,
    p2_dev_audits: Mapping[str, Any],
    budget: BudgetGuard,
    n_cycles: int = 3,
    model: str = DEFAULT_S17_MODEL,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    c0 = time.process_time()
    arm_offset = {"ARM_A_NEITHER": 100, "ARM_B_PRIOR_ONLY": 200, "ARM_C_RESIDUAL_ONLY": 300, "ARM_D_BOTH": 400}[arm_name]
    lin_seed = 17500 + arm_offset + lineage_idx * 37
    codec = OpaqueHookCodec(session_seed=lin_seed)

    # Current frontier executable state S_t (starts at S_0 = FROZEN_AB)
    cur_hooks_raw: Dict[str, str] = {}
    cur_dev_par2: float = dev_base_par2
    cur_dev_sr: float = dev_base_sr

    verified_history_opaque: List[Dict[str, Any]] = []
    rejected_history_opaque: List[Dict[str, Any]] = []

    cycle_records: List[Dict[str, Any]] = []
    lineage_cost = 0.0
    n_verified_improvements = 0
    n_compiled_total = 0
    n_proposed_total = 0
    n_regressions_rejected = 0
    n_reused_slots = 0
    n_possible_reuse_slots = 0

    for cyc in range(1, n_cycles + 1):
        stag = opaque_session_tag(f"p5_{arm_name}_L{lineage_idx}_C{cyc}", lin_seed + cyc * 13)

        # Build prior knowledge block strictly if `retain_prior` is True (and cycle > 1 or baseline state)
        pk_block: Optional[Dict[str, Any]] = None
        if retain_prior:
            cur_op = {NEUTRAL_SLOT_MAP[h]: codec.encode_dsl(src, h) for h, src in sorted(cur_hooks_raw.items())}
            pk_block = {
                "current_verified_frontier_cycle": cyc - 1,
                "current_verified_hooks": cur_op,
                "current_dev_par2_sec": round(cur_dev_par2, 5),
                "current_dev_solve_rate": round(cur_dev_sr, 4),
                "prior_verified_history": verified_history_opaque[-4:],
                "prior_rejected_or_regressed": rejected_history_opaque[-4:],
            }

        # Build residual telemetry strictly if `provide_residual` is True
        obs_block: Optional[Dict[str, Any]] = None
        if provide_residual:
            # For ARM_D_BOTH: observe fresh residual failures of S_{t-1}!
            # For ARM_C_RESIDUAL_ONLY: observe fresh residual failures of S_0 (since no prior knowledge retained)!
            probe_hooks = cur_hooks_raw if retain_prior else {}
            probe_bundle = (
                ResidualHookBundle.from_dsl_expressions(probe_hooks, base_noise=DEFAULT_BASE_NOISE)
                if probe_hooks
                else ResidualHookBundle(base_noise=DEFAULT_BASE_NOISE)
            )
            obs_block = collect_neutral_residual_telemetry(
                probe_bundle,
                dev_insts,
                codec,
                p2_dev_audits=p2_dev_audits if not probe_hooks else None,
                wall_limit_sec=0.04,
                seeds=(0, 1, 2),
            )

        pr = build_p5_cycle_prompt(
            session_tag=stag,
            cycle_idx=cyc,
            codec=codec,
            prior_knowledge_block=pk_block,
            residual_telemetry_block=obs_block,
        )

        cyc_cost = 0.0
        cyc_status = "ABSTAINED"
        accepted_cand: Optional[Dict[str, Any]] = None
        delta_vs_prev = 0.0

        try:
            raw_txt, c_meta = call_llm_isolated_metered(
                pr, budget, tag=f"{arm_name}_L{lineage_idx}_C{cyc}", model=model
            )
            cyc_cost = float(c_meta["cost_usd"])
            lineage_cost += cyc_cost
            parsed = extract_json_object(raw_txt)
            raw_props = parsed.get("proposals") or []
            n_proposed_total += len(raw_props)

            # Screen strictly on S17_DEV against baseline (and against current frontier S_{t-1} for cumulative!)
            ref_par2 = cur_dev_par2 if retain_prior else dev_base_par2
            valids, fb_rows = _decode_and_screen_proposals(raw_props, codec, dev_insts, dev_base_par2)
            n_compiled_total += len(valids)

            if not valids:
                cyc_status = "ABSTAINED_OR_COMPILE_FAILED"
            else:
                valids.sort(key=lambda x: (x["dev_par2_sec"], -x["dev_solve_rate"], x["total_ast_nodes"]))
                best_v = valids[0]
                # Measure knowledge reuse vs previous frontier S_{t-1}
                if retain_prior and cur_hooks_raw:
                    n_possible_reuse_slots += len(cur_hooks_raw)
                    for hk, prev_src in cur_hooks_raw.items():
                        if best_v["hooks_raw"].get(hk) == prev_src:
                            n_reused_slots += 1

                # Strict monotonic EKG acceptance criterion on DEV: must strictly beat ref_par2!
                if best_v["dev_par2_sec"] < ref_par2 - 1e-5:
                    delta_vs_prev = round(ref_par2 - best_v["dev_par2_sec"], 5)
                    accepted_cand = best_v
                    n_verified_improvements += 1
                    cyc_status = "VERIFIED_IMPROVEMENT"
                    if retain_prior:
                        cur_hooks_raw = dict(best_v["hooks_raw"])
                        cur_dev_par2 = float(best_v["dev_par2_sec"])
                        cur_dev_sr = float(best_v["dev_solve_rate"])
                        verified_history_opaque.append({
                            "cycle": cyc,
                            "hooks": best_v["hooks_opaque"],
                            "dev_par2_sec": best_v["dev_par2_sec"],
                            "dev_solve_rate": best_v["dev_solve_rate"],
                        })
                    else:
                        # Non-retaining arms still track best-so-far for final lineage evaluation,
                        # without exposing it to subsequent cycles!
                        if best_v["dev_par2_sec"] < cur_dev_par2 - 1e-5:
                            cur_hooks_raw = dict(best_v["hooks_raw"])
                            cur_dev_par2 = float(best_v["dev_par2_sec"])
                            cur_dev_sr = float(best_v["dev_solve_rate"])
                else:
                    n_regressions_rejected += 1
                    cyc_status = "REJECTED_NO_GAIN_OR_REGRESSION"
                    if retain_prior:
                        rejected_history_opaque.append({
                            "cycle": cyc,
                            "hooks": best_v["hooks_opaque"],
                            "dev_par2_sec": best_v["dev_par2_sec"],
                            "reason": f"Did not beat frontier PAR2 {ref_par2:.5f}s",
                        })
        except BudgetExceededError as exc:
            cyc_status = "BUDGET_EXCEEDED"
            fb_rows = [{"error": str(exc)}]
        except Exception as exc:
            cyc_status = "ERROR"
            fb_rows = [{"error": str(exc)[:250]}]

        cycle_records.append({
            "cycle": cyc,
            "session_tag": stag,
            "status": cyc_status,
            "cost_usd": round(cyc_cost, 6),
            "delta_par2_vs_prev_frontier": delta_vs_prev,
            "frontier_dev_par2_after": round(cur_dev_par2, 5),
            "frontier_dev_sr_after": round(cur_dev_sr, 4),
            "frontier_hooks_raw_after": dict(cur_hooks_raw),
            "accepted_candidate": accepted_cand,
            "feedback_summary": fb_rows[:3] if isinstance(fb_rows, list) else [],
        })
        if cyc_status == "BUDGET_EXCEEDED":
            break

    cpu_s = round(time.process_time() - c0, 3)
    wall_s = round(time.perf_counter() - t0, 3)
    return {
        "lineage_id": f"{arm_name}_L{lineage_idx:02d}",
        "arm": arm_name,
        "retain_prior": retain_prior,
        "provide_residual": provide_residual,
        "lineage_seed": lin_seed,
        "total_cost_usd": round(lineage_cost, 6),
        "cpu_sec": cpu_s,
        "wall_sec": wall_s,
        "n_cycles_run": len(cycle_records),
        "n_proposed_total": n_proposed_total,
        "n_compiled_total": n_compiled_total,
        "n_verified_improvements": n_verified_improvements,
        "n_regressions_rejected": n_regressions_rejected,
        "knowledge_reuse_ratio": round(n_reused_slots / max(1, n_possible_reuse_slots), 3) if n_possible_reuse_slots > 0 else None,
        "discoveries_per_dollar": round(n_verified_improvements / max(0.01, lineage_cost), 3),
        "discoveries_per_cpu_hour": round(n_verified_improvements / max(1e-4, cpu_s / 3600.0), 2),
        "final_dev_par2_sec": round(cur_dev_par2, 5),
        "final_dev_solve_rate": round(cur_dev_sr, 4),
        "final_hooks_raw": dict(cur_hooks_raw),
        "cycles": cycle_records,
    }


# ---------------------------------------------------------------------------
# Holm-Bonferroni Helper
# ---------------------------------------------------------------------------

def holm_bonferroni(p_values: Sequence[float]) -> List[float]:
    m = len(p_values)
    indexed = sorted(enumerate(p_values), key=lambda kv: kv[1])
    adjusted = [1.0] * m
    running_max = 0.0
    for rank, (orig_idx, p) in enumerate(indexed):
        adj = min(1.0, p * (m - rank))
        if adj > running_max:
            running_max = adj
        adjusted[orig_idx] = round(running_max, 6)
    return adjusted


def paired_wilcoxon_par2(cand_eval: Dict[str, Any], base_eval: Dict[str, Any]) -> float:
    tkeys = sorted(set(cand_eval["per_task_par2"].keys()) & set(base_eval["per_task_par2"].keys()))
    deltas = [cand_eval["per_task_par2"][k] - base_eval["per_task_par2"][k] for k in tkeys]
    w_stats = paired_wilcoxon_stats(deltas)
    return float(w_stats.get("p_two", 1.0))


# ---------------------------------------------------------------------------
# Full P5A (2x2 Factorial) + P5B (Single-Shot Fresh Confirmation) Orchestrator
# ---------------------------------------------------------------------------

def run_p5_and_confirmation(
    out_path: Path,
    final_ekg_path: Path,
    p2_audit_path: Path,
    p3_receipt_path: Path,
    p4_receipt_path: Path,
    *,
    lineages_per_arm: int = 3,
    n_cycles: int = 3,
    max_budget_usd: float = 15.0,
    val_seeds: Sequence[int] = (0, 1, 2, 3, 4),
    confirm_seeds: Sequence[int] = (0, 1, 2, 3, 4),
    model: str = DEFAULT_S17_MODEL,
) -> Dict[str, Any]:
    t_all = time.perf_counter()
    c_all = time.process_time()

    suites, mans = build_s17_sat_suites()
    dev_insts = suites["S17_DEV"]
    val_insts = suites["S17_VAL"]
    id_insts = suites["S17_CONFIRM_ID"]
    ood_insts = suites["S17_CONFIRM_OOD"]

    p2_audit = json.loads(p2_audit_path.read_text(encoding="utf-8")) if p2_audit_path.exists() else {}
    p2_dev_audits = p2_audit.get("hook_audits", {})
    p3_data = json.loads(p3_receipt_path.read_text(encoding="utf-8"))
    p4_data = json.loads(p4_receipt_path.read_text(encoding="utf-8"))

    # DEV baseline
    dev_base_par2, dev_base_sr, _ = _screen_on_dev(dev_insts, {}, wall_limit_sec=0.04, seeds=(0, 1, 2))
    print(f"[P5A DEV Baseline] FROZEN_AB (0.04s): sol={dev_base_sr*100:.1f}% PAR2={dev_base_par2:.4f}s", flush=True)

    # -----------------------------------------------------------------------
    # P5A: 2x2 Factorial Multi-Cycle Lineages (Resumable Per-Lineage Checkpointing!)
    # -----------------------------------------------------------------------
    ckpt_path = out_path.with_suffix(".p5a_checkpoint.json")
    budget = BudgetGuard(max_budget_usd=max_budget_usd, reserve_per_call_usd=0.65)
    all_lineages: List[Dict[str, Any]] = []
    done_ids: Dict[str, Dict[str, Any]] = {}
    if ckpt_path.exists():
        ck = json.loads(ckpt_path.read_text(encoding="utf-8"))
        for x in ck.get("lineages", []):
            done_ids[x["lineage_id"]] = x
        budget.spent_usd = float(ck.get("spent_usd", 0.0))
        budget.n_calls = int(ck.get("n_calls", 0))
        budget.input_tokens = int(ck.get("input_tokens", 0))
        budget.output_tokens = int(ck.get("output_tokens", 0))
        budget.cache_read_tokens = int(ck.get("cache_read_tokens", 0))
        budget.call_log = list(ck.get("call_log", []))

    for arm_name, (ret_p, prov_r) in P5_FACTORIAL_ARMS.items():
        for l_idx in range(1, lineages_per_arm + 1):
            lid = f"{arm_name}_L{l_idx:02d}"
            if lid in done_ids:
                lin = done_ids[lid]
                all_lineages.append(lin)
                print(f"  [P5A {lid:24s}] (resumed from checkpoint) final_DEV={lin['final_dev_par2_sec']:.4f}s", flush=True)
                continue
            lin = _run_p5_lineage(
                arm_name=arm_name,
                retain_prior=ret_p,
                provide_residual=prov_r,
                lineage_idx=l_idx,
                dev_insts=dev_insts,
                dev_base_par2=dev_base_par2,
                dev_base_sr=dev_base_sr,
                p2_dev_audits=p2_dev_audits,
                budget=budget,
                n_cycles=n_cycles,
                model=model,
            )
            all_lineages.append(lin)
            ckpt_path.parent.mkdir(parents=True, exist_ok=True)
            ckpt_path.write_text(
                json.dumps(
                    {
                        "spent_usd": budget.spent_usd,
                        "n_calls": budget.n_calls,
                        "input_tokens": budget.input_tokens,
                        "output_tokens": budget.output_tokens,
                        "cache_read_tokens": budget.cache_read_tokens,
                        "call_log": budget.call_log,
                        "lineages": all_lineages,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            print(
                f"  [P5A {lin['lineage_id']:24s}] improv={lin['n_verified_improvements']}/{lin['n_cycles_run']} "
                f"rej={lin['n_regressions_rejected']} | final_DEV={lin['final_dev_par2_sec']:.4f}s "
                f"({lin['final_dev_solve_rate']*100:.1f}%) | ${lin['total_cost_usd']:.3f} (cum=${budget.spent_usd:.2f})",
                flush=True,
            )

    # Evaluate COMPLETE lineage distributions on S17_VAL (0.06s & 0.12s, 5 seeds)
    val_ab_06 = evaluate_solver_suite(val_insts, lambda inst, sd: run_modular_sat_solver(inst, hooks=None, wall_limit_sec=0.06, seed=sd), wall_limit_sec=0.06, seeds=val_seeds)
    val_ab_12 = evaluate_solver_suite(val_insts, lambda inst, sd: run_modular_sat_solver(inst, hooks=None, wall_limit_sec=0.12, seed=sd), wall_limit_sec=0.12, seeds=val_seeds)

    arm_summaries: Dict[str, Any] = {}
    for arm_name in P5_FACTORIAL_ARMS:
        lins = [x for x in all_lineages if x["arm"] == arm_name]
        val_rows = []
        for lin in lins:
            hk = lin["final_hooks_raw"]
            if not hk:
                ev06, ev12 = val_ab_06, val_ab_12
            else:
                b = ResidualHookBundle.from_dsl_expressions(hk, base_noise=DEFAULT_BASE_NOISE)
                ev06 = evaluate_solver_suite(val_insts, lambda inst, sd, _b=b: run_modular_sat_solver(inst, hooks=_b, wall_limit_sec=0.06, seed=sd), wall_limit_sec=0.06, seeds=val_seeds)
                ev12 = evaluate_solver_suite(val_insts, lambda inst, sd, _b=b: run_modular_sat_solver(inst, hooks=_b, wall_limit_sec=0.12, seed=sd), wall_limit_sec=0.12, seeds=val_seeds)
            lin["val_006s_par2"] = ev06["par2_sec"]
            lin["val_006s_sol"] = ev06["solve_rate"]
            lin["val_012s_par2"] = ev12["par2_sec"]
            lin["val_012s_sol"] = ev12["solve_rate"]
            lin["val_paired_vs_ab_012s"] = paired_task_comparison(ev12, val_ab_12)
            val_rows.append(lin)

        tot_cost = sum(x["total_cost_usd"] for x in lins)
        tot_cpu = sum(x["cpu_sec"] for x in lins)
        tot_imp = sum(x["n_verified_improvements"] for x in lins)
        tot_rej = sum(x["n_regressions_rejected"] for x in lins)
        tot_comp = sum(x["n_compiled_total"] for x in lins)
        tot_prop = sum(x["n_proposed_total"] for x in lins)
        # Cycle-by-cycle mean DEV PAR-2 trajectory (S0 -> S1 -> S2 -> S3)
        cycle_mean_dev: List[float] = [round(dev_base_par2, 5)]
        for c_i in range(n_cycles):
            vals_c = [
                x["cycles"][c_i]["frontier_dev_par2_after"] if c_i < len(x["cycles"]) else x["final_dev_par2_sec"]
                for x in lins
            ]
            cycle_mean_dev.append(round(sum(vals_c) / len(vals_c), 5))
        arm_summaries[arm_name] = {
            "n_lineages": len(lins),
            "total_cost_usd": round(tot_cost, 6),
            "total_cpu_sec": round(tot_cpu, 3),
            "total_verified_improvements": tot_imp,
            "total_regressions_rejected": tot_rej,
            "dsl_compile_rate": round(tot_comp / max(1, tot_prop), 4),
            "discoveries_per_dollar": round(tot_imp / max(0.01, tot_cost), 3),
            "discoveries_per_cpu_hour": round(tot_imp / max(1e-4, tot_cpu / 3600.0), 2),
            "cycle_mean_dev_par2_s0_to_s3": cycle_mean_dev,
            "mean_val_006s_par2": round(sum(x["val_006s_par2"] for x in lins) / len(lins), 5),
            "mean_val_006s_sol": round(sum(x["val_006s_sol"] for x in lins) / len(lins), 4),
            "mean_val_012s_par2": round(sum(x["val_012s_par2"] for x in lins) / len(lins), 5),
            "mean_val_012s_sol": round(sum(x["val_012s_sol"] for x in lins) / len(lins), 4),
            "best_lineage_id": min(lins, key=lambda x: x["final_dev_par2_sec"])["lineage_id"],
        }

    # -----------------------------------------------------------------------
    # P5B: Freeze VAL-Selected Candidates & Run SINGLE-SHOT Fresh Confirmation
    # -----------------------------------------------------------------------
    p3_hooks: Dict[str, str] = dict(p3_data["selected_winner"]["hooks"])
    p4_llm_best_val = min(
        p4_data["substrates"]["LLM_ONLY"]["episodes_val_distribution"],
        key=lambda x: (x["val_012s_par2"], x["val_006s_par2"]),
    )
    p4_llm_hooks: Dict[str, str] = dict(p4_llm_best_val["hooks_raw"])
    p4_het_best_val = min(
        p4_data["substrates"]["HETEROGENEOUS"]["episodes_val_distribution"],
        key=lambda x: (x["val_012s_par2"], x["val_006s_par2"]),
    )
    p4_het_hooks: Dict[str, str] = dict(p4_het_best_val["hooks_raw"])
    p5_best_lin = min(all_lineages, key=lambda x: (x["val_012s_par2"], x["val_006s_par2"]))
    p5_hooks: Dict[str, str] = dict(p5_best_lin["final_hooks_raw"])

    # Deduplicate confirmation candidates cleanly by canonical hooks tuple
    raw_cands: List[Tuple[str, Dict[str, str], str]] = [
        ("P3_DET_BEST", p3_hooks, "Stage 0 P3 Deterministic 3-Tier winner"),
        ("P4_LLM_BEST", p4_llm_hooks, f"Stage 1A P4 Blinded LLM_ONLY VAL-selected winner ({p4_llm_best_val['episode_id']})"),
        ("P4_HETERO_BEST", p4_het_hooks, f"Stage 1A P4 Heterogeneous VAL-selected winner ({p4_het_best_val['episode_id']})"),
        ("P5_CUMULATIVE_BEST", p5_hooks, f"Stage 1B P5 best lineage ({p5_best_lin['lineage_id']})"),
    ]
    confirm_cands: List[Tuple[str, Dict[str, str], str]] = []
    seen_hk: Dict[Tuple[Tuple[str, str], ...], str] = {}
    for cname, hmap, desc in raw_cands:
        if not hmap:
            continue
        key = tuple(sorted(hmap.items()))
        if key in seen_hk:
            print(f"[P5B Dedup] {cname} identical to {seen_hk[key]}; sharing confirmation slot.", flush=True)
            continue
        seen_hk[key] = cname
        confirm_cands.append((cname, hmap, desc))

    print(f"\n=== P5B SINGLE-SHOT INDEPENDENT CONFIRMATION ({len(confirm_cands)} unique candidates) ===", flush=True)
    ekg, ids = build_frozen_s17_ekg(base_noise=DEFAULT_BASE_NOISE)
    auth = VerificationAuthority()

    cand_comps: Dict[str, Any] = {}
    cand_bundles: Dict[str, ResidualHookBundle] = {}
    for cname, hmap, desc in confirm_cands:
        h_ids: Dict[str, str] = {}
        for hname, dsl_src in sorted(hmap.items()):
            hart = ekg.register_residual_hook(
                name=f"{cname}_{hname}",
                hook_name=hname,
                dsl_source=dsl_src,
                claim=f"{desc} ({hname})",
                dependencies=[ids["AB"]],
            )
            h_ids[hname] = hart.artifact_id
        comp = ekg.compose_executable(
            name=cname,
            claim=desc,
            base_artifact_id=ids["AB"],
            hook_artifact_ids=h_ids,
        )
        cand_comps[cname] = comp
        cand_bundles[cname] = ekg.build_executable_bundle(comp.artifact_id)

    # Negative controls based on primary candidate (P3_DET_BEST)
    primary_name = confirm_cands[0][0]
    primary_comp = cand_comps[primary_name]
    bundle_removed = ekg.build_executable_bundle(
        primary_comp.artifact_id,
        disable_hooks=list(primary_comp.composed_hooks.keys()),
    )
    wrong_ids: Dict[str, str] = {}
    for hname, hid in primary_comp.composed_hooks.items():
        orig_dsl = ekg.get(hid).canonical_dsl
        assert orig_dsl is not None
        wa = ekg.register_residual_hook(
            name=f"CONFIRM_WRONG_{hname}",
            hook_name=hname,
            dsl_source=make_corrupted_hook_expr(hname, orig_dsl),
            claim=f"Negative control (inverted {hname}) for confirmation.",
            dependencies=[ids["AB"]],
        )
        wrong_ids[hname] = wa.artifact_id
    wrong_comp = ekg.compose_executable(
        name="CONFIRM_AB_WRONG_C",
        claim="Negative causal control on confirmation suites.",
        base_artifact_id=ids["AB"],
        hook_artifact_ids=wrong_ids,
    )
    bundle_wrong = ekg.build_executable_bundle(wrong_comp.artifact_id)
    bundle_noop = ResidualHookBundle.noop_bundle(base_noise=DEFAULT_BASE_NOISE)

    # Exact bit-for-bit C-removal recovery check on BOTH untouched CONFIRM_ID[0] & CONFIRM_OOD[0]
    exact_removal_checks = {}
    for sname, s_inst in (("S17_CONFIRM_ID", id_insts[0]), ("S17_CONFIRM_OOD", ood_insts[0])):
        _, m1 = run_modular_sat_solver(s_inst, hooks=None, max_flips=2000, seed=0, record_trajectory=True)
        _, m2 = run_modular_sat_solver(s_inst, hooks=bundle_removed, max_flips=2000, seed=0, record_trajectory=True)
        exact_removal_checks[sname] = (m1["trajectory"] == m2["trajectory"]) and (m1["final_assign"] == m2["final_assign"])
        assert exact_removal_checks[sname], f"CRITICAL: C-removal failed bit-for-bit check on {sname}!"

    def _run_confirm_split(
        split_name: str,
        insts: Sequence[SATInstance],
        wall_budgets: Sequence[float],
    ) -> Dict[str, Any]:
        out_sp: Dict[str, Any] = {"n_tasks": len(insts), "seeds": list(confirm_seeds), "by_budget": {}}
        for wb in wall_budgets:
            bkey = f"{wb:.2f}s"
            blk: Dict[str, Any] = {}
            blk["FROZEN_AB"] = evaluate_solver_suite(
                insts, lambda inst, sd, _w=wb: run_modular_sat_solver(inst, hooks=None, wall_limit_sec=_w, seed=sd), wall_limit_sec=wb, seeds=confirm_seeds
            )
            blk["AB_NOOP_HOOK"] = evaluate_solver_suite(
                insts, lambda inst, sd, _w=wb: run_modular_sat_solver(inst, hooks=bundle_noop, wall_limit_sec=_w, seed=sd), wall_limit_sec=wb, seeds=confirm_seeds
            )
            blk["AB_PLUS_C_REMOVED"] = evaluate_solver_suite(
                insts, lambda inst, sd, _w=wb: run_modular_sat_solver(inst, hooks=bundle_removed, wall_limit_sec=_w, seed=sd), wall_limit_sec=wb, seeds=confirm_seeds
            )
            blk["AB_WRONG_C"] = evaluate_solver_suite(
                insts, lambda inst, sd, _w=wb: run_modular_sat_solver(inst, hooks=bundle_wrong, wall_limit_sec=_w, seed=sd), wall_limit_sec=wb, seeds=confirm_seeds
            )
            for bname in ("WALKSAT_SKC", "PROBSAT_CB23", "PAWS_WEIGHTED_AB"):
                blk[bname] = evaluate_solver_suite(
                    insts, lambda inst, sd, _bn=bname, _w=wb: run_matched_baseline_solver(inst, _bn, noise=0.30, wall_limit_sec=_w, seed=sd), wall_limit_sec=wb, seeds=confirm_seeds
                )
            strongest_name = "FROZEN_AB" if blk["FROZEN_AB"]["par2_sec"] <= blk["PROBSAT_CB23"]["par2_sec"] else "PROBSAT_CB23"
            strongest_ev = blk[strongest_name]

            cand_contrasts: Dict[str, Any] = {}
            raw_ps: List[float] = []
            c_order: List[str] = []
            for cname, _, _ in confirm_cands:
                b = cand_bundles[cname]
                ev_c = evaluate_solver_suite(
                    insts, lambda inst, sd, _b=b, _w=wb: run_modular_sat_solver(inst, hooks=_b, wall_limit_sec=_w, seed=sd), wall_limit_sec=wb, seeds=confirm_seeds
                )
                blk[cname] = ev_c
                cmp_str = paired_task_comparison(ev_c, strongest_ev)
                cmp_ab = paired_task_comparison(ev_c, blk["FROZEN_AB"])
                cmp_noop = paired_task_comparison(ev_c, blk["AB_NOOP_HOOK"])
                cmp_prob = paired_task_comparison(ev_c, blk["PROBSAT_CB23"])
                p_w = paired_wilcoxon_par2(ev_c, strongest_ev)
                raw_ps.append(p_w)
                c_order.append(cname)
                cand_contrasts[cname] = {
                    "vs_strongest_name": strongest_name,
                    "vs_strongest": cmp_str,
                    "vs_strongest_wilcoxon_p": round(p_w, 6),
                    "vs_frozen_ab": cmp_ab,
                    "vs_noop": cmp_noop,
                    "vs_probsat": cmp_prob,
                }
            # Apply Holm-Bonferroni correction across candidates tested at this budget
            adj_ps = holm_bonferroni(raw_ps)
            for cname, ph in zip(c_order, adj_ps):
                cand_contrasts[cname]["vs_strongest_p_holm"] = ph

            out_sp["by_budget"][bkey] = {
                "strongest_frozen_baseline": strongest_name,
                "results": blk,
                "contrasts": cand_contrasts,
            }

        # Fixed 20,000-flip confirmation as well
        f20: Dict[str, Any] = {}
        f20["FROZEN_AB"] = evaluate_solver_suite(
            insts, lambda inst, sd: run_modular_sat_solver(inst, hooks=None, max_flips=20000, wall_limit_sec=None, seed=sd), wall_limit_sec=0.12, seeds=confirm_seeds
        )
        f20["PROBSAT_CB23"] = evaluate_solver_suite(
            insts, lambda inst, sd: run_matched_baseline_solver(inst, "PROBSAT_CB23", noise=0.30, max_flips=20000, wall_limit_sec=None, seed=sd), wall_limit_sec=0.12, seeds=confirm_seeds
        )
        for cname, _, _ in confirm_cands:
            b = cand_bundles[cname]
            f20[cname] = evaluate_solver_suite(
                insts, lambda inst, sd, _b=b: run_modular_sat_solver(inst, hooks=_b, max_flips=20000, wall_limit_sec=None, seed=sd), wall_limit_sec=0.12, seeds=confirm_seeds
            )
            f20[f"paired_{cname}_vs_FROZEN_AB"] = paired_task_comparison(f20[cname], f20["FROZEN_AB"])
        out_sp["fixed_20k_flips"] = f20
        return out_sp

    conf_id = _run_confirm_split("S17_CONFIRM_ID", id_insts, (0.06, 0.12))
    conf_ood = _run_confirm_split("S17_CONFIRM_OOD", ood_insts, (0.12, 0.20))

    # -----------------------------------------------------------------------
    # Global Holm-Bonferroni Across Primary Confirmation Contrasts (ID 0.12s + OOD 0.20s)
    # & Authenticated EKG Promotion Gate
    # -----------------------------------------------------------------------
    primary_p_list: List[Tuple[str, str, float]] = []
    for cname, _, _ in confirm_cands:
        primary_p_list.append((cname, "ID_0.12s", conf_id["by_budget"]["0.12s"]["contrasts"][cname]["vs_strongest_wilcoxon_p"]))
        primary_p_list.append((cname, "OOD_0.20s", conf_ood["by_budget"]["0.20s"]["contrasts"][cname]["vs_strongest_wilcoxon_p"]))
    global_holm = holm_bonferroni([x[2] for x in primary_p_list])
    global_holm_map = {(c, s): ph for (c, s, _), ph in zip(primary_p_list, global_holm)}

    promotion_decisions: Dict[str, Any] = {}
    for cname, hmap, _ in confirm_cands:
        c_id12 = conf_id["by_budget"]["0.12s"]["contrasts"][cname]["vs_strongest"]
        c_ood20 = conf_ood["by_budget"]["0.20s"]["contrasts"][cname]["vs_strongest"]
        ph_id = global_holm_map[(cname, "ID_0.12s")]
        ph_ood = global_holm_map[(cname, "OOD_0.20s")]

        id_pass = (
            c_id12["rel_par2_improvement_pct"] >= 5.0
            and c_id12["ci_excludes_zero_favorable"]
            and ph_id < 0.05
            and c_id12["solve_rate_delta"] >= -0.01
        )
        ood_pass = (
            c_ood20["rel_par2_improvement_pct"] >= 5.0
            and c_ood20["ci_excludes_zero_favorable"]
            and ph_ood < 0.05
            and c_ood20["solve_rate_delta"] >= -0.01
        )
        both_pass = bool(id_pass and ood_pass)

        comp = cand_comps[cname]
        rcpt = auth.issue_receipt(
            comp,
            benchmark_split="S17_CONFIRM_ID_AND_OOD",
            benchmark_manifest_sha256=f"{mans['S17_CONFIRM_ID'][:16]}+{mans['S17_CONFIRM_OOD'][:16]}",
            metrics={
                "id_012s_rel_par2_pct": c_id12["rel_par2_improvement_pct"],
                "id_012s_ci95": c_id12["rel_par2_improv_ci95_pct"],
                "id_012s_p_holm_global": ph_id,
                "id_012s_sol_delta": c_id12["solve_rate_delta"],
                "ood_020s_rel_par2_pct": c_ood20["rel_par2_improvement_pct"],
                "ood_020s_ci95": c_ood20["rel_par2_improv_ci95_pct"],
                "ood_020s_p_holm_global": ph_ood,
                "ood_020s_sol_delta": c_ood20["solve_rate_delta"],
            },
            passed_criteria=both_pass,
        )
        if both_pass:
            ekg.promote_with_authenticated_receipt(comp.artifact_id, rcpt, auth)
            status_str = "COMPOSED_VERIFIED_CONFIRMED_ID_AND_OOD"
        else:
            status_str = "HELD_UNVERIFIED_ON_CONFIRMATION"

        promotion_decisions[cname] = {
            "hooks": hmap,
            "id_012s_pass": id_pass,
            "ood_020s_pass": ood_pass,
            "both_id_and_ood_pass": both_pass,
            "id_012s_p_holm_global": ph_id,
            "ood_020s_p_holm_global": ph_ood,
            "ekg_status": status_str,
            "receipt_id": rcpt.receipt_id,
        }

    ekg_digest = ekg.save(final_ekg_path)

    result = {
        "stage": "SPRINT17_STAGE1B_P5_CUMULATIVE_AND_CONFIRMATION",
        "model": model,
        "harness_seal_sha256": S17_HARNESS_SEAL_SHA256,
        "s17_manifests": mans,
        "budget": budget.summary(),
        "budget_call_log": budget.call_log,
        "p5a_factorial_arm_summaries": arm_summaries,
        "p5a_all_lineages": all_lineages,
        "p5b_exact_c_removal_verified": exact_removal_checks,
        "p5b_confirm_candidates": [{"name": n, "hooks": h, "desc": d} for n, h, d in confirm_cands],
        "p5b_confirm_id": conf_id,
        "p5b_confirm_ood": conf_ood,
        "p5b_promotion_decisions": promotion_decisions,
        "final_ekg_path": str(final_ekg_path),
        "final_ekg_digest": ekg_digest,
        "elapsed_wall_sec": round(time.perf_counter() - t_all, 3),
        "elapsed_cpu_sec": round(time.process_time() - c_all, 3),
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint17_composition/receipts/S17_P5_AND_CONFIRMATION_RECEIPT.json"))
    ap.add_argument("--ekg", type=Path, default=Path("comp_sprint17_composition/receipts/S17_FINAL_EKG.json"))
    ap.add_argument("--p2-audit", type=Path, default=Path("comp_sprint17_composition/receipts/S17_P2_OBSERVATORY_AUDIT.json"))
    ap.add_argument("--p3-receipt", type=Path, default=Path("comp_sprint17_composition/receipts/S17_P3_SLOT_DISCOVERY_RECEIPT.json"))
    ap.add_argument("--p4-receipt", type=Path, default=Path("comp_sprint17_composition/receipts/S17_P4_HETEROGENEOUS_RECEIPT.json"))
    ap.add_argument("--lineages-per-arm", type=int, default=3)
    ap.add_argument("--cycles", type=int, default=3)
    ap.add_argument("--max-budget-usd", type=float, default=15.0)
    args = ap.parse_args()
    res = run_p5_and_confirmation(
        args.out,
        args.ekg,
        args.p2_audit,
        args.p3_receipt,
        args.p4_receipt,
        lineages_per_arm=args.lineages_per_arm,
        n_cycles=args.cycles,
        max_budget_usd=args.max_budget_usd,
    )
    print(f"\nSaved P5 & Confirmation Receipt to {args.out} | Paid Spend: ${res['budget']['spent_usd']:.4f} / ${res['budget']['max_budget_usd']:.2f}")
    print("\n=== P5A 2x2 FACTORIAL ARM SUMMARIES ===")
    for aname, s in res["p5a_factorial_arm_summaries"].items():
        print(
            f"  {aname:20s}: imp={s['total_verified_improvements']} rej={s['total_regressions_rejected']} "
            f"compile={s['dsl_compile_rate']*100:.0f}% | cycles={s['cycle_mean_dev_par2_s0_to_s3']} | "
            f"VAL 0.12s={s['mean_val_012s_par2']:.4f}s ({s['mean_val_012s_sol']*100:.1f}%) | ${s['total_cost_usd']:.2f}"
        )
    print("\n=== P5B PROMOTION DECISIONS (CONFIRM_ID + CONFIRM_OOD) ===")
    for cname, dec in res["p5b_promotion_decisions"].items():
        print(f"  {cname:20s}: {dec['ekg_status']} | ID_pass={dec['id_012s_pass']} (pH={dec['id_012s_p_holm_global']}) | OOD_pass={dec['ood_020s_pass']} (pH={dec['ood_020s_p_holm_global']})")
