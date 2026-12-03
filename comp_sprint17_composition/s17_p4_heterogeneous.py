"""Sprint 17 Stage 1A — Track P4: Heterogeneous Cognitive Discovery ($10.00 Hard Cap).

Compares four distinct cognitive substrates over the EXACT SAME immutable `SCORE_AND_AGE_AB` baseline,
exact same 5 verifier-owned restricted typed DSL hook schemas, exact same Executable Knowledge Graph,
and exact same independent evaluator (`S17_DEV` discovery -> `S17_VAL` calibration ONLY; `S17_CONFIRM_*`
remains 100% untouched!):
  1. `DETERMINISTIC_ONLY` ($0): Tier 1 Exhaustive + Tier 2 P2 Symbolic/Statistical CPU search
  2. `EVOLUTIONARY_ONLY`  ($0): Pure Tier 3 bounded evolutionary DSL GP from neutral baseline defaults
  3. `LLM_ONLY`           (blinded): Frontier LLM proposing restricted typed DSL hooks from neutral DEV telemetry
  4. `HETEROGENEOUS`      (blinded): Frontier LLM refining/combining opaque-encoded Deterministic + Evolutionary
                                     discoveries into complementary modular EKG compositions

Strict Zero-Exec Boundary: Every proposal from every substrate compiles strictly via `compile_dsl_expression`.
Strict Cognitive Blinding: Zero SAT/WalkSAT/arm-name leakage (checked by `assert_prompt_strictly_blinded`).
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from comp_sprint17_composition.s17_benchmarks import SATInstance, build_s17_sat_suites
from comp_sprint17_composition.s17_deterministic_discovery import (
    _screen_on_dev,
    generate_tier1_candidates,
    run_tier3_evolutionary_search,
    synthesize_tier2_from_p2_traces,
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


# ---------------------------------------------------------------------------
# Blinded Prompt Builders (Zero Domain or Arm-Name Leakage)
# ---------------------------------------------------------------------------

def build_p4_proposal_prompt(
    *,
    session_tag: str,
    codec: OpaqueHookCodec,
    baseline_telemetry: Dict[str, Any],
    seed_artifacts_opaque: Optional[List[Dict[str, Any]]] = None,
    round_feedback: Optional[List[Dict[str, Any]]] = None,
    round_idx: int = 1,
) -> str:
    seed_blk = ""
    if seed_artifacts_opaque:
        seed_blk = (
            "\nEXISTING VERIFIED MODULAR CANDIDATES FROM PRIOR DISCOVERY ENGINES "
            "(all expressed in the exact same opaque DSL; you may compose, simplify, refine, "
            "or replace any slot while keeping proven gains intact):\n"
            f"```json\n{json.dumps(seed_artifacts_opaque, indent=2)}\n```\n"
        )
    fb_blk = ""
    if round_feedback:
        fb_blk = (
            "\nINDEPENDENT VERIFIER FEEDBACK FROM ROUND 1 (exact DEV wall-clock PAR-2 & compile receipts):\n"
            f"```json\n{json.dumps(round_feedback, indent=2)}\n```\n"
        )
    prompt = (
        f"You are an autonomous algorithm researcher ({session_tag}, Round {round_idx}) improving an immutable "
        "discrete local-search solver strictly by attaching residual expressions to up to 5 verifier-owned hook slots.\n"
        "The baseline solver's core invariants are structurally protected and cannot be overwritten; omitting a slot "
        "(`null`) preserves the fast baseline behavior with zero dispatch overhead.\n\n"
        "AUTHORIZED HOOK SLOTS & TYPED OPAQUE VARIABLE SCHEMAS:\n"
        f"```json\n{json.dumps(codec.neutral_schema_block(), indent=2)}\n```\n"
        f"{DSL_SYNTAX_GUIDE}\n"
        "CURRENT BASELINE NEUTRAL EMPIRICAL TELEMETRY ON DEV BENCHMARK:\n"
        f"```json\n{json.dumps(baseline_telemetry, indent=2)}\n```\n"
        f"{seed_blk}"
        f"{fb_blk}\n"
        "OBJECTIVE:\n"
        "Propose up to 3 competing, parsimonious modular hook configurations (`proposals`) designed to REDUCE wall-clock "
        "PAR-2 (penalized runtime; lower is better) and INCREASE solve rate relative to the baseline above, "
        "OR return an empty list (`\"proposals\": []`) if no genuine improvement is justified.\n"
        "Remember: each active slot must use ONLY its own `allowed_vars` and exact `return_type` (`num` or `bool`), "
        "and parsimony matters because every extra variable evaluated per step adds CPU overhead!\n\n"
        "Return ONLY a single valid JSON object inside ```json ... ```:\n"
        "{\n"
        "  \"analysis\": \"concise empirical reasoning based strictly on the telemetry\",\n"
        "  \"proposals\": [\n"
        "    {\n"
        "      \"name\": \"prop_1\",\n"
        "      \"rationale\": \"why these hooks improve PAR-2 without hurting throughput\",\n"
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
# Substrate 1: DETERMINISTIC_ONLY ($0 — Tier 1 + Tier 2, NO Tier 3)
# ---------------------------------------------------------------------------

def run_deterministic_only_substrate(
    dev_insts: Sequence[SATInstance],
    p2_dev_ds: Mapping[str, List[Dict[str, Any]]],
    dev_base_par2: float,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    c0 = time.process_time()
    t1 = generate_tier1_candidates()
    t2 = synthesize_tier2_from_p2_traces(p2_dev_ds)

    best_by_hook: Dict[str, Dict[str, Any]] = {}
    for hname in ("tie_break", "exploration_schedule", "clause_weight", "restart_policy", "multi_step_escape"):
        cands = [(lbl, src, "tier1") for lbl, src in t1.get(hname, [])] + [
            (lbl, src, "tier2") for lbl, src in t2.get(hname, [])
        ]
        board = []
        seen: set[str] = set()
        for lbl, src, tier in cands:
            try:
                ce = compile_dsl_expression(src, HOOK_SCHEMAS[hname])
            except DSLValidationError:
                continue
            if ce.canonical_source in seen:
                continue
            seen.add(ce.canonical_source)
            p2_s, sr_s, ev = _screen_on_dev(dev_insts, {hname: ce.canonical_source}, wall_limit_sec=0.04, seeds=(0, 1, 2))
            board.append({
                "label": lbl,
                "tier": tier,
                "hook_name": hname,
                "dsl_source": ce.canonical_source,
                "ast_nodes": ce.ast_nodes,
                "dev_par2_sec": round(p2_s, 5),
                "dev_solve_rate": round(sr_s, 4),
                "dev_flips_per_cpu": ev["flips_per_cpu_sec"],
                "dev_rel_gain_pct": round(((dev_base_par2 - p2_s) / max(1e-9, dev_base_par2)) * 100.0, 2),
            })
        board.sort(key=lambda x: (x["dev_par2_sec"], -x["dev_solve_rate"], x["ast_nodes"]))
        if board:
            best_by_hook[hname] = board[0]

    pos_hooks = [
        h for h, b in sorted(best_by_hook.items(), key=lambda kv: kv[1]["dev_par2_sec"])
        if b["dev_rel_gain_pct"] > 0.0
    ]
    comp_cands: List[Tuple[str, Dict[str, str]]] = []
    for h in pos_hooks[:3]:
        comp_cands.append((f"det_{h}", {h: best_by_hook[h]["dsl_source"]}))
    if len(pos_hooks) >= 2:
        comp_cands.append(("det_top2", {pos_hooks[0]: best_by_hook[pos_hooks[0]]["dsl_source"], pos_hooks[1]: best_by_hook[pos_hooks[1]]["dsl_source"]}))
    if len(pos_hooks) >= 3:
        comp_cands.append(("det_top3", {h: best_by_hook[h]["dsl_source"] for h in pos_hooks[:3]}))

    screened = []
    for cname, hmap in comp_cands:
        p2_s, sr_s, ev = _screen_on_dev(dev_insts, hmap, wall_limit_sec=0.04, seeds=(0, 1, 2))
        screened.append({
            "name": cname,
            "hooks": hmap,
            "dev_par2_sec": round(p2_s, 5),
            "dev_solve_rate": round(sr_s, 4),
            "dev_flips_per_cpu": ev["flips_per_cpu_sec"],
            "dev_rel_gain_pct": round(((dev_base_par2 - p2_s) / max(1e-9, dev_base_par2)) * 100.0, 2),
        })
    screened.sort(key=lambda x: (x["dev_par2_sec"], -x["dev_solve_rate"]))
    winner = screened[0] if screened else {"name": "det_baseline", "hooks": {}, "dev_par2_sec": dev_base_par2, "dev_solve_rate": 0.0, "dev_rel_gain_pct": 0.0}
    return {
        "substrate": "DETERMINISTIC_ONLY",
        "paid_cost_usd": 0.0,
        "cpu_sec": round(time.process_time() - c0, 3),
        "wall_sec": round(time.perf_counter() - t0, 3),
        "best_by_hook": best_by_hook,
        "screened_compositions": screened,
        "winner": winner,
    }


# ---------------------------------------------------------------------------
# Substrate 2: EVOLUTIONARY_ONLY ($0 — Pure Tier 3 GP from Baseline Defaults)
# ---------------------------------------------------------------------------

def run_evolutionary_only_substrate(
    dev_insts: Sequence[SATInstance],
    dev_base_par2: float,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    c0 = time.process_time()
    neutral_seeds = {
        "tie_break": ["flip_age"],
        "exploration_schedule": ["0.30"],
        "clause_weight": ["stag_steps >= 200.0"],
        "restart_policy": ["False"],
        "multi_step_escape": ["0.0"],
    }
    best_by_hook: Dict[str, Dict[str, Any]] = {}
    for hname, seeds_h in neutral_seeds.items():
        top_evo = run_tier3_evolutionary_search(
            dev_insts, hname, seeds_h, wall_limit_sec=0.04, n_generations=4, pop_size=8, seed=20261202 + 77
        )
        # Re-screen top 2 on full 3 DEV seeds
        re_list = []
        for item in top_evo[:2]:
            p2_s, sr_s, ev = _screen_on_dev(dev_insts, {hname: item["dsl_source"]}, wall_limit_sec=0.04, seeds=(0, 1, 2))
            re_list.append({
                "label": f"evo_only_{hname}",
                "tier": "evolutionary_only",
                "hook_name": hname,
                "dsl_source": item["dsl_source"],
                "ast_nodes": item["ast_nodes"],
                "dev_par2_sec": round(p2_s, 5),
                "dev_solve_rate": round(sr_s, 4),
                "dev_flips_per_cpu": ev["flips_per_cpu_sec"],
                "dev_rel_gain_pct": round(((dev_base_par2 - p2_s) / max(1e-9, dev_base_par2)) * 100.0, 2),
            })
        re_list.sort(key=lambda x: (x["dev_par2_sec"], -x["dev_solve_rate"], x["ast_nodes"]))
        if re_list:
            best_by_hook[hname] = re_list[0]

    pos_hooks = [
        h for h, b in sorted(best_by_hook.items(), key=lambda kv: kv[1]["dev_par2_sec"])
        if b["dev_rel_gain_pct"] > 0.0
    ]
    comp_cands: List[Tuple[str, Dict[str, str]]] = []
    for h in pos_hooks[:3]:
        comp_cands.append((f"evo_{h}", {h: best_by_hook[h]["dsl_source"]}))
    if len(pos_hooks) >= 2:
        comp_cands.append(("evo_top2", {pos_hooks[0]: best_by_hook[pos_hooks[0]]["dsl_source"], pos_hooks[1]: best_by_hook[pos_hooks[1]]["dsl_source"]}))
    if len(pos_hooks) >= 3:
        comp_cands.append(("evo_top3", {h: best_by_hook[h]["dsl_source"] for h in pos_hooks[:3]}))

    screened = []
    for cname, hmap in comp_cands:
        p2_s, sr_s, ev = _screen_on_dev(dev_insts, hmap, wall_limit_sec=0.04, seeds=(0, 1, 2))
        screened.append({
            "name": cname,
            "hooks": hmap,
            "dev_par2_sec": round(p2_s, 5),
            "dev_solve_rate": round(sr_s, 4),
            "dev_flips_per_cpu": ev["flips_per_cpu_sec"],
            "dev_rel_gain_pct": round(((dev_base_par2 - p2_s) / max(1e-9, dev_base_par2)) * 100.0, 2),
        })
    screened.sort(key=lambda x: (x["dev_par2_sec"], -x["dev_solve_rate"]))
    winner = screened[0] if screened else {"name": "evo_baseline", "hooks": {}, "dev_par2_sec": dev_base_par2, "dev_solve_rate": 0.0, "dev_rel_gain_pct": 0.0}
    return {
        "substrate": "EVOLUTIONARY_ONLY",
        "paid_cost_usd": 0.0,
        "cpu_sec": round(time.process_time() - c0, 3),
        "wall_sec": round(time.perf_counter() - t0, 3),
        "best_by_hook": best_by_hook,
        "screened_compositions": screened,
        "winner": winner,
    }


# ---------------------------------------------------------------------------
# Substrates 3 & 4: Blinded LLM_ONLY & HETEROGENEOUS Episodes (Restricted DSL)
# ---------------------------------------------------------------------------

def _decode_and_screen_proposals(
    raw_proposals: Sequence[Dict[str, Any]],
    codec: OpaqueHookCodec,
    dev_insts: Sequence[SATInstance],
    dev_base_par2: float,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Decode opaque LLM DSL proposals via verifier codec, compile strictly, and screen on S17_DEV."""
    valid_records: List[Dict[str, Any]] = []
    feedback_rows: List[Dict[str, Any]] = []

    for idx, prop in enumerate(list(raw_proposals)[:3]):
        pname = str(prop.get("name", f"prop_{idx + 1}"))[:40]
        hooks_in = prop.get("hooks")
        if not isinstance(hooks_in, dict):
            feedback_rows.append({"name": pname, "status": "COMPILE_ERROR", "error": "hooks must be an object"})
            continue

        raw_hooks: Dict[str, str] = {}
        opaque_hooks: Dict[str, str] = {}
        total_nodes = 0
        err_msg: Optional[str] = None
        for sname, expr_val in hooks_in.items():
            if expr_val is None or str(expr_val).strip() == "" or str(expr_val).strip().lower() == "null":
                continue
            try:
                hname, ce = codec.decode_and_compile_dsl(str(expr_val), sname)
                raw_hooks[hname] = ce.canonical_source
                opaque_hooks[sname] = str(expr_val).strip()
                total_nodes += ce.ast_nodes
            except DSLValidationError as exc:
                err_msg = f"{sname}: {exc}"
                break

        if err_msg is not None:
            feedback_rows.append({"name": pname, "status": "DSL_REJECTED", "error": err_msg})
            continue
        if not raw_hooks:
            feedback_rows.append({"name": pname, "status": "EMPTY_NOOP", "note": "No active hooks provided"})
            continue

        p2_s, sr_s, ev = _screen_on_dev(dev_insts, raw_hooks, wall_limit_sec=0.04, seeds=(0, 1, 2))
        rel_g = round(((dev_base_par2 - p2_s) / max(1e-9, dev_base_par2)) * 100.0, 2)
        rec = {
            "name": pname,
            "rationale": str(prop.get("rationale", ""))[:300],
            "hooks_raw": raw_hooks,
            "hooks_opaque": opaque_hooks,
            "total_ast_nodes": total_nodes,
            "dev_par2_sec": round(p2_s, 5),
            "dev_solve_rate": round(sr_s, 4),
            "dev_flips_per_cpu": ev["flips_per_cpu_sec"],
            "dev_rel_gain_pct": rel_g,
        }
        valid_records.append(rec)
        feedback_rows.append({
            "name": pname,
            "status": "COMPILED_AND_SCREENED",
            "hooks_opaque": opaque_hooks,
            "dev_par2_sec": rec["dev_par2_sec"],
            "dev_solve_rate": rec["dev_solve_rate"],
            "dev_rel_par2_gain_pct": rel_g,
            "steps_per_cpu_sec": rec["dev_flips_per_cpu"],
        })

    return valid_records, feedback_rows


def _run_blinded_llm_episode(
    *,
    substrate_name: str,
    ep_idx: int,
    dev_insts: Sequence[SATInstance],
    dev_base_par2: float,
    p2_dev_audits: Mapping[str, Any],
    budget: BudgetGuard,
    seed_candidates_raw: Optional[List[Dict[str, Any]]] = None,
    model: str = DEFAULT_S17_MODEL,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    c0 = time.process_time()
    ep_seed = 17400 + ep_idx * 97 + (0 if substrate_name == "LLM_ONLY" else 500)
    codec = OpaqueHookCodec(session_seed=ep_seed)
    stag = opaque_session_tag(f"p4_{substrate_name}", ep_seed)

    base_telem = collect_neutral_residual_telemetry(
        ResidualHookBundle(base_noise=DEFAULT_BASE_NOISE),
        dev_insts,
        codec,
        p2_dev_audits=p2_dev_audits,
        wall_limit_sec=0.04,
        seeds=(0, 1, 2),
    )

    seed_opaque: Optional[List[Dict[str, Any]]] = None
    if seed_candidates_raw:
        seed_opaque = []
        for sc in seed_candidates_raw:
            h_op = {NEUTRAL_SLOT_MAP[h]: codec.encode_dsl(src, h) for h, src in sc["hooks"].items()}
            seed_opaque.append({
                "candidate_id": sc["cid"],
                "hooks": h_op,
                "dev_par2_sec": sc["dev_par2_sec"],
                "dev_solve_rate": sc["dev_solve_rate"],
                "dev_rel_par2_gain_pct": sc["dev_rel_gain_pct"],
                "steps_per_cpu_sec": sc.get("dev_flips_per_cpu"),
            })

    all_valid: List[Dict[str, Any]] = []
    round_logs: List[Dict[str, Any]] = []
    ep_cost = 0.0
    fb: Optional[List[Dict[str, Any]]] = None

    for rnd in (1, 2):
        pr = build_p4_proposal_prompt(
            session_tag=stag,
            codec=codec,
            baseline_telemetry=base_telem,
            seed_artifacts_opaque=seed_opaque,
            round_feedback=fb if rnd == 2 else None,
            round_idx=rnd,
        )
        try:
            raw_txt, c_meta = call_llm_isolated_metered(
                pr, budget, tag=f"{substrate_name}_EP{ep_idx:02d}_R{rnd}", model=model
            )
            ep_cost += float(c_meta["cost_usd"])
            parsed = extract_json_object(raw_txt)
            raw_props = parsed.get("proposals") or []
            valids, fb_rows = _decode_and_screen_proposals(raw_props, codec, dev_insts, dev_base_par2)
            all_valid.extend(valids)
            fb = fb_rows
            round_logs.append({
                "round": rnd,
                "cost_usd": round(float(c_meta["cost_usd"]), 6),
                "wall_sec": c_meta["wall_sec"],
                "n_proposed": len(raw_props),
                "n_compiled": len(valids),
                "feedback": fb_rows,
            })
        except BudgetExceededError as exc:
            round_logs.append({"round": rnd, "status": "BUDGET_EXCEEDED", "error": str(exc)})
            break
        except Exception as exc:
            round_logs.append({"round": rnd, "status": "ERROR", "error": str(exc)[:250]})
            break

    all_valid.sort(key=lambda x: (x["dev_par2_sec"], -x["dev_solve_rate"], x["total_ast_nodes"]))
    best_cand = all_valid[0] if all_valid else None
    status = "VALID_CANDIDATE" if best_cand is not None else "ABSTAINED_OR_FAILED"
    if best_cand is not None and best_cand["dev_par2_sec"] >= dev_base_par2:
        status = "VALID_NO_DEV_GAIN"

    return {
        "episode_id": f"{substrate_name}_EP{ep_idx:02d}",
        "substrate": substrate_name,
        "session_tag": stag,
        "episode_seed": ep_seed,
        "status": status,
        "cost_usd": round(ep_cost, 6),
        "cpu_sec": round(time.process_time() - c0, 3),
        "wall_sec": round(time.perf_counter() - t0, 3),
        "n_compiled_total": len(all_valid),
        "round_logs": round_logs,
        "best_dev_candidate": best_cand,
    }


# ---------------------------------------------------------------------------
# Full P4 Orchestrator ($10.00 Hard Cap)
# ---------------------------------------------------------------------------

def run_p4_heterogeneous_study(
    out_path: Path,
    p2_audit_path: Path,
    p2_cache_path: Optional[Path] = None,
    *,
    n_llm_episodes: int = 4,
    max_budget_usd: float = 10.0,
    val_seeds: Sequence[int] = (0, 1, 2, 3, 4),
    model: str = DEFAULT_S17_MODEL,
) -> Dict[str, Any]:
    t_all = time.perf_counter()
    c_all = time.process_time()

    suites, mans = build_s17_sat_suites()
    dev_insts = suites["S17_DEV"]
    val_insts = suites["S17_VAL"]

    p2_audit = json.loads(p2_audit_path.read_text(encoding="utf-8")) if p2_audit_path.exists() else {}
    p2_dev_audits = p2_audit.get("hook_audits", {})
    p2_dev_ds: Dict[str, List[Dict[str, Any]]] = {}
    if p2_cache_path is not None and p2_cache_path.exists():
        p2_dev_ds = json.loads(p2_cache_path.read_text(encoding="utf-8")).get("dev", {})

    # DEV baseline reference
    dev_base_par2, dev_base_sr, _ = _screen_on_dev(dev_insts, {}, wall_limit_sec=0.04, seeds=(0, 1, 2))
    print(f"[P4 DEV Baseline] FROZEN_AB (0.04s): sol={dev_base_sr*100:.1f}% PAR2={dev_base_par2:.4f}s", flush=True)

    # 1. DETERMINISTIC_ONLY ($0)
    det_res = run_deterministic_only_substrate(dev_insts, p2_dev_ds, dev_base_par2)
    print(
        f"[P4 DETERMINISTIC_ONLY] $0.00 | {det_res['cpu_sec']:.1f}s CPU | winner={det_res['winner']['name']} "
        f"DEV PAR2={det_res['winner']['dev_par2_sec']:.4f}s ({det_res['winner']['dev_rel_gain_pct']:+.1f}%) | hooks={det_res['winner']['hooks']}",
        flush=True,
    )

    # 2. EVOLUTIONARY_ONLY ($0)
    evo_res = run_evolutionary_only_substrate(dev_insts, dev_base_par2)
    print(
        f"[P4 EVOLUTIONARY_ONLY ] $0.00 | {evo_res['cpu_sec']:.1f}s CPU | winner={evo_res['winner']['name']} "
        f"DEV PAR2={evo_res['winner']['dev_par2_sec']:.4f}s ({evo_res['winner']['dev_rel_gain_pct']:+.1f}%) | hooks={evo_res['winner']['hooks']}",
        flush=True,
    )

    # Assemble neutral seed candidates for HETEROGENEOUS (top 2 deterministic + top 2 evolutionary)
    hetero_seeds_raw: List[Dict[str, Any]] = []
    for i, sc in enumerate(det_res["screened_compositions"][:2]):
        hetero_seeds_raw.append({**sc, "cid": f"engine_a_cand_{i + 1}"})
    for i, sc in enumerate(evo_res["screened_compositions"][:2]):
        hetero_seeds_raw.append({**sc, "cid": f"engine_b_cand_{i + 1}"})

    budget = BudgetGuard(max_budget_usd=max_budget_usd, reserve_per_call_usd=0.65)

    # 3. LLM_ONLY (K blinded episodes)
    llm_only_eps: List[Dict[str, Any]] = []
    for ep in range(1, n_llm_episodes + 1):
        rec = _run_blinded_llm_episode(
            substrate_name="LLM_ONLY",
            ep_idx=ep,
            dev_insts=dev_insts,
            dev_base_par2=dev_base_par2,
            p2_dev_audits=p2_dev_audits,
            budget=budget,
            seed_candidates_raw=None,
            model=model,
        )
        llm_only_eps.append(rec)
        bc = rec["best_dev_candidate"]
        btxt = f"PAR2={bc['dev_par2_sec']:.4f}s ({bc['dev_rel_gain_pct']:+.1f}%)" if bc else "NONE"
        print(f"  [P4 {rec['episode_id']}] {rec['status']:20s} | {btxt} | ${rec['cost_usd']:.3f} (cum=${budget.spent_usd:.2f})", flush=True)

    # 4. HETEROGENEOUS (K blinded episodes refining/combining Deterministic + Evolutionary seeds)
    hetero_eps: List[Dict[str, Any]] = []
    for ep in range(1, n_llm_episodes + 1):
        rec = _run_blinded_llm_episode(
            substrate_name="HETEROGENEOUS",
            ep_idx=ep,
            dev_insts=dev_insts,
            dev_base_par2=dev_base_par2,
            p2_dev_audits=p2_dev_audits,
            budget=budget,
            seed_candidates_raw=hetero_seeds_raw,
            model=model,
        )
        hetero_eps.append(rec)
        bc = rec["best_dev_candidate"]
        btxt = f"PAR2={bc['dev_par2_sec']:.4f}s ({bc['dev_rel_gain_pct']:+.1f}%)" if bc else "NONE"
        print(f"  [P4 {rec['episode_id']}] {rec['status']:20s} | {btxt} | ${rec['cost_usd']:.3f} (cum=${budget.spent_usd:.2f})", flush=True)

    # -----------------------------------------------------------------------
    # Held-Out S17_VAL Calibration (Complete Distributions + DEV-Selected Winners)
    # -----------------------------------------------------------------------
    val_refs: Dict[str, Dict[str, Any]] = {}
    for wb in (0.06, 0.12):
        bk = f"{wb:.2f}s"
        val_refs[bk] = {
            "FROZEN_AB": evaluate_solver_suite(
                val_insts,
                lambda inst, sd, _w=wb: run_modular_sat_solver(inst, hooks=None, wall_limit_sec=_w, seed=sd),
                wall_limit_sec=wb,
                seeds=val_seeds,
            ),
            "PROBSAT_CB23": evaluate_solver_suite(
                val_insts,
                lambda inst, sd, _w=wb: run_matched_baseline_solver(inst, "PROBSAT_CB23", noise=0.30, wall_limit_sec=_w, seed=sd),
                wall_limit_sec=wb,
                seeds=val_seeds,
            ),
        }
    val_refs["fixed_20k"] = {
        "FROZEN_AB": evaluate_solver_suite(
            val_insts,
            lambda inst, sd: run_modular_sat_solver(inst, hooks=None, max_flips=20000, wall_limit_sec=None, seed=sd),
            wall_limit_sec=0.10,
            seeds=val_seeds,
        ),
    }

    def _eval_hooks_on_val(hooks_raw: Mapping[str, str]) -> Dict[str, Any]:
        if not hooks_raw:
            return {
                "0.06s": val_refs["0.06s"]["FROZEN_AB"],
                "0.12s": val_refs["0.12s"]["FROZEN_AB"],
                "fixed_20k": val_refs["fixed_20k"]["FROZEN_AB"],
                "paired_vs_ab_006s": paired_task_comparison(val_refs["0.06s"]["FROZEN_AB"], val_refs["0.06s"]["FROZEN_AB"]),
                "paired_vs_ab_012s": paired_task_comparison(val_refs["0.12s"]["FROZEN_AB"], val_refs["0.12s"]["FROZEN_AB"]),
                "paired_vs_ab_20k": paired_task_comparison(val_refs["fixed_20k"]["FROZEN_AB"], val_refs["fixed_20k"]["FROZEN_AB"]),
            }
        b = ResidualHookBundle.from_dsl_expressions(hooks_raw, base_noise=DEFAULT_BASE_NOISE)
        ev06 = evaluate_solver_suite(val_insts, lambda inst, sd, _b=b: run_modular_sat_solver(inst, hooks=_b, wall_limit_sec=0.06, seed=sd), wall_limit_sec=0.06, seeds=val_seeds)
        ev12 = evaluate_solver_suite(val_insts, lambda inst, sd, _b=b: run_modular_sat_solver(inst, hooks=_b, wall_limit_sec=0.12, seed=sd), wall_limit_sec=0.12, seeds=val_seeds)
        ev20 = evaluate_solver_suite(val_insts, lambda inst, sd, _b=b: run_modular_sat_solver(inst, hooks=_b, max_flips=20000, wall_limit_sec=None, seed=sd), wall_limit_sec=0.10, seeds=val_seeds)
        return {
            "0.06s": ev06,
            "0.12s": ev12,
            "fixed_20k": ev20,
            "paired_vs_ab_006s": paired_task_comparison(ev06, val_refs["0.06s"]["FROZEN_AB"]),
            "paired_vs_ab_012s": paired_task_comparison(ev12, val_refs["0.12s"]["FROZEN_AB"]),
            "paired_vs_ab_20k": paired_task_comparison(ev20, val_refs["fixed_20k"]["FROZEN_AB"]),
        }

    # Evaluate DETERMINISTIC_ONLY and EVOLUTIONARY_ONLY winners
    val_det = _eval_hooks_on_val(det_res["winner"]["hooks"])
    val_evo = _eval_hooks_on_val(evo_res["winner"]["hooks"])

    # Evaluate ALL episodes in LLM_ONLY & HETEROGENEOUS (complete distribution — abstentions/failures scored as FROZEN_AB fallback!)
    llm_val_dist: List[Dict[str, Any]] = []
    for rec in llm_only_eps:
        bc = rec["best_dev_candidate"]
        hooks_use = bc["hooks_raw"] if (bc is not None and bc["dev_par2_sec"] < dev_base_par2) else {}
        vev = _eval_hooks_on_val(hooks_use)
        llm_val_dist.append({
            "episode_id": rec["episode_id"],
            "status": rec["status"],
            "cost_usd": rec["cost_usd"],
            "hooks_raw": hooks_use,
            "val_006s_par2": vev["0.06s"]["par2_sec"],
            "val_006s_sol": vev["0.06s"]["solve_rate"],
            "val_012s_par2": vev["0.12s"]["par2_sec"],
            "val_012s_sol": vev["0.12s"]["solve_rate"],
            "val_20k_sol": vev["fixed_20k"]["solve_rate"],
            "paired_vs_ab_006s": vev["paired_vs_ab_006s"],
            "paired_vs_ab_012s": vev["paired_vs_ab_012s"],
            "paired_vs_ab_20k": vev["paired_vs_ab_20k"],
        })

    hetero_val_dist: List[Dict[str, Any]] = []
    for rec in hetero_eps:
        bc = rec["best_dev_candidate"]
        hooks_use = bc["hooks_raw"] if (bc is not None and bc["dev_par2_sec"] < dev_base_par2) else {}
        vev = _eval_hooks_on_val(hooks_use)
        hetero_val_dist.append({
            "episode_id": rec["episode_id"],
            "status": rec["status"],
            "cost_usd": rec["cost_usd"],
            "hooks_raw": hooks_use,
            "val_006s_par2": vev["0.06s"]["par2_sec"],
            "val_006s_sol": vev["0.06s"]["solve_rate"],
            "val_012s_par2": vev["0.12s"]["par2_sec"],
            "val_012s_sol": vev["0.12s"]["solve_rate"],
            "val_20k_sol": vev["fixed_20k"]["solve_rate"],
            "paired_vs_ab_006s": vev["paired_vs_ab_006s"],
            "paired_vs_ab_012s": vev["paired_vs_ab_012s"],
            "paired_vs_ab_20k": vev["paired_vs_ab_20k"],
        })

    # Select DEV-best episode per LLM substrate (strictly by DEV PAR-2, ZERO selection on VAL!)
    def _pick_dev_winner(eps: List[Dict[str, Any]], val_list: List[Dict[str, Any]]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        paired = list(zip(eps, val_list))
        paired.sort(key=lambda pair: (pair[0]["best_dev_candidate"]["dev_par2_sec"] if pair[0]["best_dev_candidate"] else 999.0))
        return paired[0]

    llm_dev_win_ep, llm_dev_win_val = _pick_dev_winner(llm_only_eps, llm_val_dist)
    het_dev_win_ep, het_dev_win_val = _pick_dev_winner(hetero_eps, hetero_val_dist)

    # Economic stop-gate: compare DEV-selected LLM_ONLY & HETEROGENEOUS vs best $0 CPU substrate on S17_VAL
    best_zero_dollar_012 = min(val_det["0.12s"]["par2_sec"], val_evo["0.12s"]["par2_sec"])
    best_zero_dollar_006 = min(val_det["0.06s"]["par2_sec"], val_evo["0.06s"]["par2_sec"])
    het_gain_vs_cpu_012 = round(((best_zero_dollar_012 - het_dev_win_val["val_012s_par2"]) / max(1e-9, best_zero_dollar_012)) * 100.0, 2)
    het_gain_vs_cpu_006 = round(((best_zero_dollar_006 - het_dev_win_val["val_006s_par2"]) / max(1e-9, best_zero_dollar_006)) * 100.0, 2)
    llm_gain_vs_cpu_012 = round(((best_zero_dollar_012 - llm_dev_win_val["val_012s_par2"]) / max(1e-9, best_zero_dollar_012)) * 100.0, 2)
    llm_gain_vs_cpu_006 = round(((best_zero_dollar_006 - llm_dev_win_val["val_006s_par2"]) / max(1e-9, best_zero_dollar_006)) * 100.0, 2)

    adds_2pct_over_cpu = (het_gain_vs_cpu_012 >= 2.0) or (het_gain_vs_cpu_006 >= 2.0) or (llm_gain_vs_cpu_012 >= 2.0) or (llm_gain_vs_cpu_006 >= 2.0)

    summary = {
        "stage": "SPRINT17_STAGE1A_P4_HETEROGENEOUS_DISCOVERY",
        "model": model,
        "harness_seal_sha256": S17_HARNESS_SEAL_SHA256,
        "s17_dev_manifest": mans["S17_DEV"],
        "s17_val_manifest": mans["S17_VAL"],
        "confirm_splits_untouched": ["S17_CONFIRM_ID", "S17_CONFIRM_OOD"],
        "budget": budget.summary(),
        "budget_call_log": budget.call_log,
        "dev_baseline_004s": {"par2_sec": dev_base_par2, "solve_rate": dev_base_sr},
        "val_references": val_refs,
        "substrates": {
            "DETERMINISTIC_ONLY": {"dev": det_res, "val": val_det},
            "EVOLUTIONARY_ONLY": {"dev": evo_res, "val": val_evo},
            "LLM_ONLY": {
                "episodes_dev": llm_only_eps,
                "episodes_val_distribution": llm_val_dist,
                "dev_selected_winner_episode": llm_dev_win_ep["episode_id"],
                "dev_selected_winner_val": llm_dev_win_val,
                "mean_val_006s_par2": round(sum(x["val_006s_par2"] for x in llm_val_dist) / len(llm_val_dist), 5),
                "mean_val_012s_par2": round(sum(x["val_012s_par2"] for x in llm_val_dist) / len(llm_val_dist), 5),
                "total_cost_usd": round(sum(x["cost_usd"] for x in llm_only_eps), 6),
            },
            "HETEROGENEOUS": {
                "episodes_dev": hetero_eps,
                "episodes_val_distribution": hetero_val_dist,
                "dev_selected_winner_episode": het_dev_win_ep["episode_id"],
                "dev_selected_winner_val": het_dev_win_val,
                "mean_val_006s_par2": round(sum(x["val_006s_par2"] for x in hetero_val_dist) / len(hetero_val_dist), 5),
                "mean_val_012s_par2": round(sum(x["val_012s_par2"] for x in hetero_val_dist) / len(hetero_val_dist), 5),
                "total_cost_usd": round(sum(x["cost_usd"] for x in hetero_eps), 6),
            },
        },
        "economic_stop_gate": {
            "best_zero_dollar_cpu_val_006s_par2": best_zero_dollar_006,
            "best_zero_dollar_cpu_val_012s_par2": best_zero_dollar_012,
            "llm_only_vs_best_cpu_006s_pct": llm_gain_vs_cpu_006,
            "llm_only_vs_best_cpu_012s_pct": llm_gain_vs_cpu_012,
            "hetero_vs_best_cpu_006s_pct": het_gain_vs_cpu_006,
            "hetero_vs_best_cpu_012s_pct": het_gain_vs_cpu_012,
            "llm_or_hetero_adds_2pct_over_cpu": adds_2pct_over_cpu,
        },
        "elapsed_wall_sec": round(time.perf_counter() - t_all, 3),
        "elapsed_cpu_sec": round(time.process_time() - c_all, 3),
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint17_composition/receipts/S17_P4_HETEROGENEOUS_RECEIPT.json"))
    ap.add_argument("--p2-audit", type=Path, default=Path("comp_sprint17_composition/receipts/S17_P2_OBSERVATORY_AUDIT.json"))
    ap.add_argument("--p2-cache", type=Path, default=None)
    ap.add_argument("--episodes", type=int, default=4)
    ap.add_argument("--max-budget-usd", type=float, default=10.0)
    args = ap.parse_args()
    res = run_p4_heterogeneous_study(
        args.out,
        args.p2_audit,
        args.p2_cache,
        n_llm_episodes=args.episodes,
        max_budget_usd=args.max_budget_usd,
    )
    print(f"\nSaved P4 Receipt to {args.out} | Paid Spend: ${res['budget']['spent_usd']:.4f} / ${res['budget']['max_budget_usd']:.2f}")
    print("Economic Gate:", res["economic_stop_gate"])
    s = res["substrates"]
    print(f"  DETERMINISTIC_ONLY: 0.06s={s['DETERMINISTIC_ONLY']['val']['0.06s']['par2_sec']:.4f}s ({s['DETERMINISTIC_ONLY']['val']['0.06s']['solve_rate']*100:.1f}%) | 0.12s={s['DETERMINISTIC_ONLY']['val']['0.12s']['par2_sec']:.4f}s ({s['DETERMINISTIC_ONLY']['val']['0.12s']['solve_rate']*100:.1f}%) | $0.00")
    print(f"  EVOLUTIONARY_ONLY : 0.06s={s['EVOLUTIONARY_ONLY']['val']['0.06s']['par2_sec']:.4f}s ({s['EVOLUTIONARY_ONLY']['val']['0.06s']['solve_rate']*100:.1f}%) | 0.12s={s['EVOLUTIONARY_ONLY']['val']['0.12s']['par2_sec']:.4f}s ({s['EVOLUTIONARY_ONLY']['val']['0.12s']['solve_rate']*100:.1f}%) | $0.00")
    lw = s["LLM_ONLY"]["dev_selected_winner_val"]
    hw = s["HETEROGENEOUS"]["dev_selected_winner_val"]
    print(f"  LLM_ONLY (win={s['LLM_ONLY']['dev_selected_winner_episode']}): 0.06s={lw['val_006s_par2']:.4f}s ({lw['val_006s_sol']*100:.1f}%) [mean={s['LLM_ONLY']['mean_val_006s_par2']:.4f}s] | 0.12s={lw['val_012s_par2']:.4f}s ({lw['val_012s_sol']*100:.1f}%) [mean={s['LLM_ONLY']['mean_val_012s_par2']:.4f}s] | ${s['LLM_ONLY']['total_cost_usd']:.2f}")
    print(f"  HETEROGENEOUS (win={s['HETEROGENEOUS']['dev_selected_winner_episode']}): 0.06s={hw['val_006s_par2']:.4f}s ({hw['val_006s_sol']*100:.1f}%) [mean={s['HETEROGENEOUS']['mean_val_006s_par2']:.4f}s] | 0.12s={hw['val_012s_par2']:.4f}s ({hw['val_012s_sol']*100:.1f}%) [mean={s['HETEROGENEOUS']['mean_val_012s_par2']:.4f}s] | ${s['HETEROGENEOUS']['total_cost_usd']:.2f}")
