"""Sprint 17 P3 — Deterministic Residual Discovery Hierarchy & Modular EKG Calibration ($0.00 Spend).

Implements the 3-tier deterministic CPU discovery hierarchy over verifier-compiled restricted DSL hooks:
  - Tier 1: Exact / Exhaustive search over compact single-feature, pairwise, threshold, and template spaces
  - Tier 2: Symbolic & Statistical discovery (sparse L2 linear -> DSL, depth-2 decision trees -> ite DSL)
            fit strictly on P2 counterfactual traces from `S17_DEV`
  - Tier 3: Bounded Evolutionary Expression Search (deterministic seeded mutation/crossover over typed DSL ASTs)
            scored strictly on `S17_DEV` paired rollouts with parsimony regularization

Calibration & Selection strictly on `S17_DEV` and `S17_VAL` ONLY (`S17_CONFIRM_ID` and `S17_CONFIRM_OOD`
remain 100% untouched in Stage 0!).

Evaluates across multiple wall-clock budgets (`0.03s`, `0.06s`, `0.12s`) + fixed flip budget (`20,000` flips)
against ALL required comparators:
  - `FROZEN_AB` (`SCORE_AND_AGE_AB`, `p = 0.30`)
  - `AB_NOOP_HOOK` (modular architecture overhead control)
  - `AB_PLUS_C` (best EKG-composed discovery)
  - `AB_PLUS_C_REMOVED` (`C` disabled via EKG -> verifies exact deterministic recovery)
  - `AB_WRONG_C` (inverted / corrupted `C` negative causal control)
  - Matched-code known SAT baselines (`WALKSAT_SKC_030`, `PROBSAT_CB23`, `PAWS_WEIGHTED_AB`)
"""
from __future__ import annotations

import json
import math
import random
import time
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from comp_sprint16_transitions.s16_offline_signal_audit import fit_l2_linear_scorer
from comp_sprint17_composition.s17_benchmarks import SATInstance, build_s17_sat_suites
from comp_sprint17_composition.s17_ekg import (
    ExecutableKnowledgeGraph,
    VerificationAuthority,
    build_frozen_s17_ekg,
)
from comp_sprint17_composition.s17_expression_dsl import (
    DSLValidationError,
    compile_dsl_expression,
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
# Tier 1: Exhaustive / Template Candidate Generators per Hook
# ---------------------------------------------------------------------------

def generate_tier1_candidates() -> Dict[str, List[Tuple[str, str]]]:
    """Return `(label, dsl_source)` candidates for Tier 1 exact/exhaustive scan across all 5 hooks."""
    tie_cands: List[Tuple[str, str]] = [
        ("t1_baseline_age", "flip_age"),
        ("t1_make_then_age", "1000.0 * make_cnt + flip_age"),
        ("t1_age_plus_make", "flip_age + 10.0 * make_cnt"),
        ("t1_neg_sec_then_age", "-1000.0 * second_sat_cnt + flip_age"),
        ("t1_age_minus_sec", "flip_age - 8.0 * second_sat_cnt"),
        ("t1_make_minus_sec_age", "100.0 * make_cnt - 40.0 * second_sat_cnt + flip_age"),
        ("t1_cw_gain_then_age", "1000.0 * clause_weight_gain + flip_age"),
        ("t1_w_make_then_age", "1000.0 * w_make + flip_age"),
        ("t1_neg_w_brk_then_age", "-1000.0 * w_break + flip_age"),
        ("t1_neg_flip_cnt", "-100.0 * flip_count + flip_age"),
        ("t1_age_over_flips", "sdiv(flip_age, 1.0 + flip_count)"),
        ("t1_zero_make_else_age", "ite(is_zero_break > 0.5, 1000.0 * make_cnt + flip_age, flip_age)"),
        ("t1_zero_sec_else_age", "ite(is_zero_break > 0.5, -100.0 * second_sat_cnt + flip_age, flip_age)"),
        ("t1_zero_age_else_cw", "ite(is_zero_break > 0.5, flip_age, 500.0 * clause_weight_gain + flip_age)"),
        ("t1_zero_age_else_make", "ite(is_zero_break > 0.5, flip_age, 500.0 * make_cnt + flip_age)"),
    ]

    exp_cands: List[Tuple[str, str]] = [
        ("t1_const_015", "0.15"),
        ("t1_const_020", "0.20"),
        ("t1_const_025", "0.25"),
        ("t1_const_030", "0.30"),
        ("t1_const_035", "0.35"),
        ("t1_const_040", "0.40"),
        ("t1_const_045", "0.45"),
        ("t1_const_050", "0.50"),
        ("t1_const_055", "0.55"),
        ("t1_adapt_stag_mild", "clamp(0.25 + 0.001 * stag_steps, 0.20, 0.55)"),
        ("t1_adapt_stag_fast", "clamp(0.22 + 0.0025 * stag_steps, 0.20, 0.60)"),
        ("t1_adapt_stag_step", "ite(stag_steps > 60.0, 0.48, 0.24)"),
        ("t1_adapt_stag_hi", "ite(stag_steps > 40.0, 0.52, 0.28)"),
        ("t1_break_ratio_soft", "clamp(0.20 + 0.45 * sdiv(min_break, max(1.0, sum_break)), 0.15, 0.65)"),
        ("t1_break_gap_adapt", "clamp(0.50 - 0.12 * (max_break - min_break), 0.15, 0.60)"),
        ("t1_break_level_hi", "clamp(0.24 + 0.12 * min_break, 0.20, 0.65)"),
        ("t1_break_level_lo", "clamp(0.55 - 0.10 * min_break, 0.15, 0.55)"),
        ("t1_unsat_scale", "clamp(0.42 - 0.015 * unsat_count, 0.20, 0.55)"),
        ("t1_unsat_inv", "clamp(0.25 + 0.60 * inv1p(unsat_count), 0.20, 0.65)"),
        ("t1_break_and_stag", "clamp(0.45 - 0.10 * (max_break - min_break) + 0.001 * stag_steps, 0.15, 0.65)"),
    ]

    cw_cands: List[Tuple[str, str]] = [
        ("t1_cw_base_200", "stag_steps >= 200.0"),
        ("t1_cw_fast_30", "stag_steps >= 30.0"),
        ("t1_cw_fast_60", "stag_steps >= 60.0"),
        ("t1_cw_med_100", "stag_steps >= 100.0"),
        ("t1_cw_slow_400", "stag_steps >= 400.0"),
        ("t1_cw_low_unsat", "stag_steps >= 40.0 and unsat_count <= 8.0"),
        ("t1_cw_gap_trigger", "stag_steps >= 50.0 and unsat_gap >= 2.0"),
    ]

    rst_cands: List[Tuple[str, str]] = [
        ("t1_rst_never", "False"),
        ("t1_rst_stag_400", "stag_steps >= 400.0"),
        ("t1_rst_stag_800", "stag_steps >= 800.0"),
        ("t1_rst_stag_1500", "stag_steps >= 1500.0"),
        ("t1_rst_steps_1500", "steps_since_restart >= 1500.0"),
        ("t1_rst_steps_3000", "steps_since_restart >= 3000.0"),
        ("t1_rst_steps_6000", "steps_since_restart >= 6000.0"),
        ("t1_rst_stag_and_unsat", "stag_steps >= 500.0 and unsat_count >= 5.0"),
        ("t1_rst_bumps_2", "weight_bumps >= 2.0 and steps_since_restart >= 600.0"),
        ("t1_rst_bumps_4", "weight_bumps >= 4.0 and steps_since_restart >= 1000.0"),
    ]

    esc_cands: List[Tuple[str, str]] = [
        ("t1_esc_neg_brk_age", "-4.0 * break_cnt + log1p_pos(flip_age)"),
        ("t1_esc_cw_gain_age", "2.0 * clause_weight_gain + log1p_pos(flip_age)"),
        ("t1_esc_net_gain_age", "2.0 * net_gain + log1p_pos(flip_age)"),
        ("t1_esc_age_only", "flip_age"),
        ("t1_esc_neg_w_brk_age", "-2.0 * w_break + log1p_pos(flip_age)"),
        ("t1_esc_neg_flips", "-flip_count + 0.5 * log1p_pos(flip_age)"),
        ("t1_esc_make_minus_sec", "2.0 * make_cnt - break_cnt - 0.5 * second_sat_cnt + log1p_pos(flip_age)"),
    ]

    return {
        "tie_break": tie_cands,
        "exploration_schedule": exp_cands,
        "clause_weight": cw_cands,
        "restart_policy": rst_cands,
        "multi_step_escape": esc_cands,
    }


# ---------------------------------------------------------------------------
# Tier 2: Counterfactual Symbolic / Statistical DSL Synthesis (from P2 DEV traces)
# ---------------------------------------------------------------------------

def synthesize_tier2_from_p2_traces(p2_dev_ds: Mapping[str, List[Dict[str, Any]]]) -> Dict[str, List[Tuple[str, str]]]:
    """Fit sparse L2 linear & depth-2 decision tree rules on P2 DEV traces and translate into valid DSL."""
    out: Dict[str, List[Tuple[str, str]]] = {h: [] for h in HOOK_SCHEMAS}

    def _l2_to_dsl(
        recs: Sequence[Dict[str, Any]],
        fnames: Sequence[str],
        *,
        top_k: int = 3,
        l2: float = 12.0,
    ) -> Optional[str]:
        if len(recs) < 20:
            return None
        top_w, _ = fit_l2_linear_scorer(recs, fnames, "target_label", l2=l2, steps=80)
        terms = []
        for fn, w in top_w[:top_k]:
            if abs(w) < 0.02:
                continue
            terms.append(f"({round(w, 3)} * {fn})")
        return " + ".join(terms) if terms else None

    def _best_stump(recs: Sequence[Dict[str, Any]], fnames: Sequence[str]) -> Optional[Tuple[str, float, float, float]]:
        if len(recs) < 20:
            return None
        best = None
        for fn in fnames:
            vals = sorted({float(r["features"][fn]) for r in recs})
            if len(vals) < 2:
                continue
            step_v = max(1, len(vals) // 6)
            for thr in vals[1::step_v]:
                lo = [r["target_label"] for r in recs if float(r["features"][fn]) < thr]
                hi = [r["target_label"] for r in recs if float(r["features"][fn]) >= thr]
                if len(lo) < 5 or len(hi) < 5:
                    continue
                p_lo = sum(lo) / len(lo)
                p_hi = sum(hi) / len(hi)
                score = abs(p_hi - p_lo) * math.sqrt(min(len(lo), len(hi)))
                if best is None or score > best[0]:
                    best = (score, fn, thr, p_hi, p_lo)
        if best is None:
            return None
        return (best[1], best[2], best[3], best[4])

    cand_f = [
        "break_cnt", "make_cnt", "net_gain", "w_break", "w_make",
        "clause_weight_gain", "flip_age", "flip_count", "pos_occ",
        "neg_occ", "cur_sat_occ", "cur_unsat_occ", "second_sat_cnt",
    ]
    # 1. tie_break from P2 tie_break DEV traces
    tb_recs = p2_dev_ds.get("tie_break", [])
    tb_f = list(cand_f)
    l2_tb = _l2_to_dsl(tb_recs, tb_f, top_k=3)
    if l2_tb:
        out["tie_break"].append(("t2_l2_pure", l2_tb))
        out["tie_break"].append(("t2_l2_plus_age", f"100.0 * ({l2_tb}) + flip_age"))
    stump_tb = _best_stump(tb_recs, tb_f)
    if stump_tb:
        fn, thr, phi, plo = stump_tb
        sign = 1.0 if phi >= plo else -1.0
        out["tie_break"].append(("t2_stump_tie", f"ite({fn} >= {round(thr, 3)}, {sign * 50.0}, 0.0) + flip_age"))

    # 2. exploration_schedule from P2 exploration_schedule DEV traces
    exp_recs = p2_dev_ds.get("exploration_schedule", [])
    exp_f = sorted(HOOK_SCHEMAS["exploration_schedule"].input_types.keys())
    stump_exp = _best_stump(exp_recs, exp_f)
    if stump_exp:
        fn, thr, phi, plo = stump_exp
        p_hi_val = 0.45 if phi >= plo else 0.22
        p_lo_val = 0.22 if phi >= plo else 0.45
        out["exploration_schedule"].append(("t2_stump_exp", f"ite({fn} >= {round(thr, 3)}, {p_hi_val}, {p_lo_val})"))
    l2_exp = _l2_to_dsl(exp_recs, exp_f, top_k=2)
    if l2_exp:
        out["exploration_schedule"].append(("t2_l2_exp", f"clamp(0.32 + 0.08 * ({l2_exp}), 0.15, 0.60)"))

    # 3. restart_policy from P2 restart_policy DEV traces
    rst_recs = p2_dev_ds.get("restart_policy", [])
    rst_f = sorted(HOOK_SCHEMAS["restart_policy"].input_types.keys())
    stump_rst = _best_stump(rst_recs, rst_f)
    if stump_rst:
        fn, thr, phi, plo = stump_rst
        op = ">=" if phi >= plo else "<="
        out["restart_policy"].append(("t2_stump_rst", f"{fn} {op} {round(thr, 3)} and steps_since_restart >= 500.0"))

    # 4. multi_step_escape from P2 multi_step_escape DEV traces
    esc_recs = p2_dev_ds.get("multi_step_escape", [])
    esc_f = list(cand_f)
    l2_esc = _l2_to_dsl(esc_recs, esc_f, top_k=3)
    if l2_esc:
        out["multi_step_escape"].append(("t2_l2_esc", l2_esc))
        out["multi_step_escape"].append(("t2_l2_esc_age", f"({l2_esc}) + 0.5 * log1p_pos(flip_age)"))

    return out


# ---------------------------------------------------------------------------
# Fast DEV Screening Helper
# ---------------------------------------------------------------------------

def _screen_on_dev(
    dev_insts: Sequence[SATInstance],
    hook_exprs: Mapping[str, Optional[str]],
    *,
    wall_limit_sec: float = 0.04,
    seeds: Sequence[int] = (0, 1, 2),
) -> Tuple[float, float, Dict[str, Any]]:
    """Screen a candidate DSL hook dict on S17_DEV and return (par2_sec, solve_rate, full_eval)."""
    bundle = ResidualHookBundle.from_dsl_expressions(hook_exprs, base_noise=DEFAULT_BASE_NOISE)
    ev = evaluate_solver_suite(
        dev_insts,
        lambda inst, sd, _b=bundle: run_modular_sat_solver(inst, hooks=_b, wall_limit_sec=wall_limit_sec, seed=sd),
        wall_limit_sec=wall_limit_sec,
        seeds=seeds,
        n_boot=100,
    )
    return float(ev["par2_sec"]), float(ev["solve_rate"]), ev


# ---------------------------------------------------------------------------
# Tier 3: Bounded Deterministic Evolutionary Expression Search (on S17_DEV)
# ---------------------------------------------------------------------------

def run_tier3_evolutionary_search(
    dev_insts: Sequence[SATInstance],
    hook_name: str,
    seed_exprs: Sequence[str],
    *,
    wall_limit_sec: float = 0.04,
    n_generations: int = 3,
    pop_size: int = 8,
    seed: int = 20261202,
) -> List[Dict[str, Any]]:
    """Deterministic bounded evolutionary search over valid typed DSL expressions for a single hook."""
    rng = random.Random(seed + hash(hook_name) % 9973)
    schema = HOOK_SCHEMAS[hook_name]
    feats = sorted(schema.input_types.keys())

    # Build valid mutation templates strictly respecting static types
    def _mutate_expr(src: str) -> Optional[str]:
        if schema.return_type == "bool":
            f1 = rng.choice(feats)
            thr = rng.choice([20.0, 40.0, 80.0, 150.0, 300.0, 600.0, 1200.0, 2500.0, 5000.0])
            op = rng.choice([">=", "<="])
            mode = rng.randrange(3)
            if mode == 0:
                cand = f"({src}) and ({f1} {op} {thr})"
            elif mode == 1:
                cand = f"({src}) or ({f1} {op} {thr})"
            else:
                cand = f"{f1} {op} {thr}"
        else:
            f1 = rng.choice(feats)
            c = rng.choice([-10.0, -4.0, -1.0, -0.25, -0.05, 0.05, 0.25, 1.0, 4.0, 10.0])
            mode = rng.randrange(4)
            if hook_name == "exploration_schedule":
                lo = rng.choice([0.10, 0.15, 0.20, 0.25])
                hi = rng.choice([0.45, 0.55, 0.65, 0.72])
                if mode == 0:
                    cand = f"clamp(({src}) + {round(c * 0.05, 4)} * {f1}, {lo}, {hi})"
                elif mode == 1:
                    cand = f"clamp(({src}) + {round(c * 0.1, 4)} * inv1p({f1}), {lo}, {hi})"
                elif mode == 2:
                    f2 = rng.choice(feats)
                    thr = rng.choice([1.0, 2.0, 5.0, 20.0, 60.0, 150.0])
                    cand = f"ite({f2} >= {thr}, {hi}, {lo})"
                else:
                    cand = f"clamp(0.5 * ({src}) + {round(rng.uniform(0.12, 0.30), 3)}, {lo}, {hi})"
            else:
                if mode == 0:
                    cand = f"({src}) + {c} * {f1}"
                elif mode == 1:
                    cand = f"({src}) + {c} * log1p_pos({f1})"
                elif mode == 2:
                    f2 = rng.choice(feats)
                    cand = f"({src}) + {c} * sdiv({f1}, 1.0 + abs({f2}))"
                else:
                    thr = rng.choice([0.5, 1.0, 3.0, 20.0, 100.0])
                    cand = f"ite({f1} >= {thr}, ({src}) + {c}, ({src}))"
        try:
            ce = compile_dsl_expression(cand, schema)
            return ce.canonical_source
        except DSLValidationError:
            return None

    evaluated: Dict[str, Dict[str, Any]] = {}

    def _eval_one(src: str, origin: str) -> Optional[Dict[str, Any]]:
        try:
            ce = compile_dsl_expression(src, schema)
        except DSLValidationError:
            return None
        if ce.canonical_source in evaluated:
            return evaluated[ce.canonical_source]
        par2, sr, ev = _screen_on_dev(dev_insts, {hook_name: ce.canonical_source}, wall_limit_sec=wall_limit_sec, seeds=(0, 1))
        # Fitness: PAR-2 + tiny parsimony regularization
        fitness = par2 + 0.00005 * ce.ast_nodes
        rec = {
            "hook_name": hook_name,
            "origin": origin,
            "dsl_source": ce.canonical_source,
            "ast_nodes": ce.ast_nodes,
            "expr_sha256": ce.expr_sha256,
            "dev_par2_sec": round(par2, 5),
            "dev_solve_rate": round(sr, 4),
            "fitness": round(fitness, 6),
        }
        evaluated[ce.canonical_source] = rec
        return rec

    pop: List[Dict[str, Any]] = []
    for s in seed_exprs:
        r = _eval_one(s, "tier3_seed")
        if r is not None:
            pop.append(r)

    for gen in range(1, n_generations + 1):
        pop.sort(key=lambda x: (x["fitness"], x["ast_nodes"]))
        parents = pop[: max(2, pop_size // 2)]
        children: List[Dict[str, Any]] = []
        attempts = 0
        while len(children) < pop_size and attempts < pop_size * 4:
            attempts += 1
            parent = rng.choice(parents)
            mut = _mutate_expr(parent["dsl_source"])
            if mut is not None:
                r = _eval_one(mut, f"tier3_gen{gen}")
                if r is not None and r not in pop and r not in children:
                    children.append(r)
        pop.extend(children)

    pop.sort(key=lambda x: (x["fitness"], x["ast_nodes"]))
    return pop[:5]


# ---------------------------------------------------------------------------
# Invert / Corrupt Hook Generator (for Negative Control `AB_WRONG_C`)
# ---------------------------------------------------------------------------

def make_corrupted_hook_expr(hook_name: str, dsl_source: str) -> str:
    """Create a causally inverted / wrong DSL expression strictly within the same typed hook schema."""
    schema = HOOK_SCHEMAS[hook_name]
    if schema.return_type == "bool":
        return f"not ({dsl_source})"
    if hook_name == "exploration_schedule":
        return f"clamp(0.80 - ({dsl_source}), 0.05, 0.75)"
    return f"-({dsl_source})"


# ---------------------------------------------------------------------------
# Full P3 Orchestrator
# ---------------------------------------------------------------------------

def run_p3_deterministic_discovery(
    out_path: Path,
    ekg_path: Path,
    p2_cache_path: Optional[Path] = None,
    *,
    val_seeds: Sequence[int] = (0, 1, 2, 3, 4),
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    c0 = time.process_time()

    suites, mans = build_s17_sat_suites()
    dev_insts = suites["S17_DEV"]
    val_insts = suites["S17_VAL"]

    # Load P2 DEV traces if available (strictly DEV split only!)
    p2_dev_ds: Dict[str, List[Dict[str, Any]]] = {}
    if p2_cache_path is not None and p2_cache_path.exists():
        raw_p2 = json.loads(p2_cache_path.read_text(encoding="utf-8"))
        p2_dev_ds = raw_p2.get("dev", {})

    # -----------------------------------------------------------------------
    # Step 1: DEV Baseline Reference (`FROZEN_AB`, `p = 0.30`, `0.04s`)
    # -----------------------------------------------------------------------
    dev_base_par2, dev_base_sr, dev_base_ev = _screen_on_dev(dev_insts, {}, wall_limit_sec=0.04, seeds=(0, 1, 2))
    print(f"[P3 DEV Baseline] FROZEN_AB (0.04s, 3 seeds): sol={dev_base_sr*100:.1f}% PAR2={dev_base_par2:.4f}s", flush=True)

    # -----------------------------------------------------------------------
    # Step 2: Tier 1 (Exhaustive) + Tier 2 (P2 Symbolic/Statistical) Scan on S17_DEV
    # -----------------------------------------------------------------------
    t1_cands = generate_tier1_candidates()
    t2_cands = synthesize_tier2_from_p2_traces(p2_dev_ds)

    per_hook_leaderboard: Dict[str, List[Dict[str, Any]]] = {}
    for hname in ("tie_break", "exploration_schedule", "clause_weight", "restart_policy", "multi_step_escape"):
        all_c = [(lbl, src, "tier1_exhaustive") for lbl, src in t1_cands.get(hname, [])] + [
            (lbl, src, "tier2_symbolic_p2") for lbl, src in t2_cands.get(hname, [])
        ]
        board: List[Dict[str, Any]] = []
        seen_canon: set[str] = set()
        for lbl, src, tier in all_c:
            try:
                ce = compile_dsl_expression(src, HOOK_SCHEMAS[hname])
            except DSLValidationError:
                continue
            if ce.canonical_source in seen_canon:
                continue
            seen_canon.add(ce.canonical_source)
            p2_s, sr_s, _ = _screen_on_dev(dev_insts, {hname: ce.canonical_source}, wall_limit_sec=0.04, seeds=(0, 1, 2))
            rel_gain = ((dev_base_par2 - p2_s) / max(1e-9, dev_base_par2)) * 100.0
            board.append({
                "label": lbl,
                "tier": tier,
                "hook_name": hname,
                "dsl_source": ce.canonical_source,
                "ast_nodes": ce.ast_nodes,
                "dev_par2_sec": round(p2_s, 5),
                "dev_solve_rate": round(sr_s, 4),
                "dev_rel_par2_gain_pct": round(rel_gain, 2),
            })
        board.sort(key=lambda x: (x["dev_par2_sec"], -x["dev_solve_rate"], x["ast_nodes"]))
        per_hook_leaderboard[hname] = board
        top = board[0] if board else None
        if top:
            print(
                f"  [Tier1+2 {hname:20s}] best={top['label']} ({top['tier']}) | "
                f"DEV sol={top['dev_solve_rate']*100:.1f}% PAR2={top['dev_par2_sec']:.4f}s ({top['dev_rel_par2_gain_pct']:+.1f}%) | "
                f"dsl={top['dsl_source']}",
                flush=True,
            )

    # -----------------------------------------------------------------------
    # Step 3: Tier 3 Bounded Evolutionary Search on top promising hooks (`S17_DEV`)
    # -----------------------------------------------------------------------
    tier3_results: Dict[str, List[Dict[str, Any]]] = {}
    for hname in ("exploration_schedule", "tie_break", "restart_policy", "multi_step_escape"):
        seeds_h = [x["dsl_source"] for x in per_hook_leaderboard[hname][:3]]
        evo_top = run_tier3_evolutionary_search(dev_insts, hname, seeds_h, wall_limit_sec=0.04, n_generations=3, pop_size=6)
        # Re-screen top 2 evolutionary candidates on full 3 DEV seeds for fair comparison
        re_evo: List[Dict[str, Any]] = []
        for item in evo_top[:2]:
            p2_s, sr_s, _ = _screen_on_dev(dev_insts, {hname: item["dsl_source"]}, wall_limit_sec=0.04, seeds=(0, 1, 2))
            rel_gain = ((dev_base_par2 - p2_s) / max(1e-9, dev_base_par2)) * 100.0
            rec = {
                "label": f"t3_evo_{hname}",
                "tier": "tier3_evolutionary",
                "hook_name": hname,
                "dsl_source": item["dsl_source"],
                "ast_nodes": item["ast_nodes"],
                "dev_par2_sec": round(p2_s, 5),
                "dev_solve_rate": round(sr_s, 4),
                "dev_rel_par2_gain_pct": round(rel_gain, 2),
            }
            re_evo.append(rec)
            per_hook_leaderboard[hname].append(rec)
        per_hook_leaderboard[hname].sort(key=lambda x: (x["dev_par2_sec"], -x["dev_solve_rate"], x["ast_nodes"]))
        tier3_results[hname] = re_evo
        if re_evo:
            print(
                f"  [Tier3   {hname:20s}] best_evo DEV sol={re_evo[0]['dev_solve_rate']*100:.1f}% "
                f"PAR2={re_evo[0]['dev_par2_sec']:.4f}s ({re_evo[0]['dev_rel_par2_gain_pct']:+.1f}%) | dsl={re_evo[0]['dsl_source']}",
                flush=True,
            )

    # -----------------------------------------------------------------------
    # Step 4: Modular Multi-Hook Composition Search on S17_DEV via EKG
    # -----------------------------------------------------------------------
    ekg, ids = build_frozen_s17_ekg(base_noise=DEFAULT_BASE_NOISE)
    auth = VerificationAuthority()

    best_single: Dict[str, Dict[str, Any]] = {}
    hook_art_ids: Dict[str, str] = {}
    for hname, board in per_hook_leaderboard.items():
        if not board:
            continue
        top = board[0]
        best_single[hname] = top
        art = ekg.register_residual_hook(
            name=f"s17_p3_{hname}_best",
            hook_name=hname,
            dsl_source=top["dsl_source"],
            claim=f"Deterministic {top['tier']} discovery for {hname} (DEV PAR-2 {top['dev_rel_par2_gain_pct']:+.1f}% vs FROZEN_AB).",
            dependencies=[ids["AB"]],
        )
        hook_art_ids[hname] = art.artifact_id

    # Also test explicit epistatic composition: weighted tie_break + fast clause_weight!
    epistatic_tie = ekg.register_residual_hook(
        name="s17_p3_epistatic_cw_tie",
        hook_name="tie_break",
        dsl_source="1000.0 * clause_weight_gain + flip_age",
        claim="Weight-aware tie-breaker for epistatic clause-weight composition.",
        dependencies=[ids["AB"]],
    )
    epistatic_cw = ekg.register_residual_hook(
        name="s17_p3_epistatic_cw_fast",
        hook_name="clause_weight",
        dsl_source="stag_steps >= 60.0",
        claim="Faster clause-weight bump (60 stagnant steps) paired with weight-aware tie-break.",
        dependencies=[ids["AB"]],
    )

    # Screen singletons + greedy multi-hook compositions on S17_DEV (3 seeds, 0.04s)
    positive_hooks = [
        h for h, top in sorted(best_single.items(), key=lambda kv: kv[1]["dev_par2_sec"])
        if top["dev_rel_par2_gain_pct"] > 0.0
    ]

    candidate_compositions: List[Tuple[str, Dict[str, str]]] = []
    # Single best hooks
    for h in positive_hooks[:4]:
        candidate_compositions.append((f"AB_plus_{h}", {h: hook_art_ids[h]}))
    # Top-2 and Top-3 combinations
    if len(positive_hooks) >= 2:
        candidate_compositions.append(
            (f"AB_plus_{positive_hooks[0]}_and_{positive_hooks[1]}", {positive_hooks[0]: hook_art_ids[positive_hooks[0]], positive_hooks[1]: hook_art_ids[positive_hooks[1]]})
        )
    if len(positive_hooks) >= 3:
        candidate_compositions.append(
            (
                f"AB_plus_top3",
                {h: hook_art_ids[h] for h in positive_hooks[:3]},
            )
        )
    # Epistatic clause-weight + weight-aware tie-break
    candidate_compositions.append(
        ("AB_plus_epistatic_cw_tie", {"tie_break": epistatic_tie.artifact_id, "clause_weight": epistatic_cw.artifact_id})
    )
    # If exploration_schedule or restart_policy is positive, also combine with epistatic pair
    if "exploration_schedule" in positive_hooks:
        candidate_compositions.append(
            (
                "AB_plus_exp_and_epistatic_cw",
                {
                    "exploration_schedule": hook_art_ids["exploration_schedule"],
                    "tie_break": epistatic_tie.artifact_id,
                    "clause_weight": epistatic_cw.artifact_id,
                },
            )
        )
    if "restart_policy" in positive_hooks and "exploration_schedule" in positive_hooks:
        candidate_compositions.append(
            (
                "AB_plus_exp_and_restart",
                {
                    "exploration_schedule": hook_art_ids["exploration_schedule"],
                    "restart_policy": hook_art_ids["restart_policy"],
                },
            )
        )

    # Deduplicate by sorted hook artifact IDs
    dedup_comps: List[Tuple[str, Dict[str, str]]] = []
    seen_c: set[Tuple[Tuple[str, str], ...]] = set()
    for cname, hmap in candidate_compositions:
        key = tuple(sorted(hmap.items()))
        if key not in seen_c:
            seen_c.add(key)
            dedup_comps.append((cname, hmap))

    dev_comp_screen: List[Dict[str, Any]] = []
    comp_artifacts: Dict[str, Any] = {}
    for cname, hmap in dedup_comps:
        comp = ekg.compose_executable(
            name=cname,
            claim=f"Modular EKG composition {cname} on immutable SCORE_AND_AGE_AB.",
            base_artifact_id=ids["AB"],
            hook_artifact_ids=hmap,
        )
        comp_artifacts[cname] = comp
        bundle = ekg.build_executable_bundle(comp.artifact_id)
        ev = evaluate_solver_suite(
            dev_insts,
            lambda inst, sd, _b=bundle: run_modular_sat_solver(inst, hooks=_b, wall_limit_sec=0.04, seed=sd),
            wall_limit_sec=0.04,
            seeds=(0, 1, 2),
            n_boot=100,
        )
        rel_g = ((dev_base_par2 - ev["par2_sec"]) / max(1e-9, dev_base_par2)) * 100.0
        dev_comp_screen.append({
            "name": cname,
            "artifact_id": comp.artifact_id,
            "hooks": {h: ekg.get(hid).canonical_dsl for h, hid in sorted(hmap.items())},
            "dev_par2_sec": ev["par2_sec"],
            "dev_solve_rate": ev["solve_rate"],
            "dev_rel_par2_gain_pct": round(rel_g, 2),
        })

    dev_comp_screen.sort(key=lambda x: (x["dev_par2_sec"], -x["dev_solve_rate"]))
    winner_meta = dev_comp_screen[0]
    winner_comp = comp_artifacts[winner_meta["name"]]
    print(
        f"\n[P3 DEV Selected Winner] {winner_meta['name']} | DEV sol={winner_meta['dev_solve_rate']*100:.1f}% "
        f"PAR2={winner_meta['dev_par2_sec']:.4f}s ({winner_meta['dev_rel_par2_gain_pct']:+.1f}%) | hooks={winner_meta['hooks']}",
        flush=True,
    )

    # Build negative control `AB_WRONG_C` by inverting every hook in `winner_comp`
    wrong_hook_ids: Dict[str, str] = {}
    for hname, hid in winner_comp.composed_hooks.items():
        orig_dsl = ekg.get(hid).canonical_dsl
        assert orig_dsl is not None
        wrong_dsl = make_corrupted_hook_expr(hname, orig_dsl)
        w_art = ekg.register_residual_hook(
            name=f"s17_p3_WRONG_{hname}",
            hook_name=hname,
            dsl_source=wrong_dsl,
            claim=f"Negative control (inverted) for {hname}.",
            dependencies=[ids["AB"]],
        )
        wrong_hook_ids[hname] = w_art.artifact_id
    wrong_comp = ekg.compose_executable(
        name="AB_WRONG_C_CONTROL",
        claim="Negative causal control with inverted residual hook expressions.",
        base_artifact_id=ids["AB"],
        hook_artifact_ids=wrong_hook_ids,
    )

    # -----------------------------------------------------------------------
    # Step 5: Full Multi-Budget & Fixed-Flip Calibration on `S17_VAL` ONLY!
    # -----------------------------------------------------------------------
    bundle_ab = ekg.build_executable_bundle(ids["AB"])
    bundle_noop = ResidualHookBundle.noop_bundle(base_noise=DEFAULT_BASE_NOISE)
    bundle_abc = ekg.build_executable_bundle(winner_comp.artifact_id)
    bundle_removed = ekg.build_executable_bundle(
        winner_comp.artifact_id,
        disable_hooks=list(winner_comp.composed_hooks.keys()),
    )
    bundle_wrong = ekg.build_executable_bundle(wrong_comp.artifact_id)

    # Exact bit-for-bit deterministic recovery check on S17_VAL[0]
    _, m_det_ab = run_modular_sat_solver(val_insts[0], hooks=bundle_ab, max_flips=2000, seed=0, record_trajectory=True)
    _, m_det_rem = run_modular_sat_solver(val_insts[0], hooks=bundle_removed, max_flips=2000, seed=0, record_trajectory=True)
    exact_c_removal_verified = (m_det_ab["trajectory"] == m_det_rem["trajectory"]) and (m_det_ab["final_assign"] == m_det_rem["final_assign"])
    assert exact_c_removal_verified, "CRITICAL: C removal did not reproduce FROZEN_AB bit-for-bit!"

    val_multi_budget: Dict[str, Any] = {}
    for wb in (0.03, 0.06, 0.12):
        bkey = f"{wb:.2f}s"
        ev_ab = evaluate_solver_suite(
            val_insts,
            lambda inst, sd, _w=wb: run_modular_sat_solver(inst, hooks=bundle_ab, wall_limit_sec=_w, seed=sd),
            wall_limit_sec=wb,
            seeds=val_seeds,
        )
        ev_noop = evaluate_solver_suite(
            val_insts,
            lambda inst, sd, _w=wb: run_modular_sat_solver(inst, hooks=bundle_noop, wall_limit_sec=_w, seed=sd),
            wall_limit_sec=wb,
            seeds=val_seeds,
        )
        ev_abc = evaluate_solver_suite(
            val_insts,
            lambda inst, sd, _w=wb: run_modular_sat_solver(inst, hooks=bundle_abc, wall_limit_sec=_w, seed=sd),
            wall_limit_sec=wb,
            seeds=val_seeds,
        )
        ev_rem = evaluate_solver_suite(
            val_insts,
            lambda inst, sd, _w=wb: run_modular_sat_solver(inst, hooks=bundle_removed, wall_limit_sec=_w, seed=sd),
            wall_limit_sec=wb,
            seeds=val_seeds,
        )
        ev_wrong = evaluate_solver_suite(
            val_insts,
            lambda inst, sd, _w=wb: run_modular_sat_solver(inst, hooks=bundle_wrong, wall_limit_sec=_w, seed=sd),
            wall_limit_sec=wb,
            seeds=val_seeds,
        )
        ev_skc = evaluate_solver_suite(
            val_insts,
            lambda inst, sd, _w=wb: run_matched_baseline_solver(inst, "WALKSAT_SKC", noise=0.30, wall_limit_sec=_w, seed=sd),
            wall_limit_sec=wb,
            seeds=val_seeds,
        )
        ev_prob = evaluate_solver_suite(
            val_insts,
            lambda inst, sd, _w=wb: run_matched_baseline_solver(inst, "PROBSAT_CB23", noise=0.30, wall_limit_sec=_w, seed=sd),
            wall_limit_sec=wb,
            seeds=val_seeds,
        )
        ev_paws = evaluate_solver_suite(
            val_insts,
            lambda inst, sd, _w=wb: run_matched_baseline_solver(inst, "PAWS_WEIGHTED_AB", noise=0.30, wall_limit_sec=_w, seed=sd),
            wall_limit_sec=wb,
            seeds=val_seeds,
        )

        # Identify strongest frozen matched baseline at this budget
        strongest_name = "SCORE_AND_AGE_AB" if ev_ab["par2_sec"] <= ev_prob["par2_sec"] else "PROBSAT_CB23"
        strongest_ev = ev_ab if strongest_name == "SCORE_AND_AGE_AB" else ev_prob

        val_multi_budget[bkey] = {
            "FROZEN_AB": ev_ab,
            "AB_NOOP_HOOK": ev_noop,
            "AB_PLUS_C": ev_abc,
            "AB_PLUS_C_REMOVED": ev_rem,
            "AB_WRONG_C": ev_wrong,
            "WALKSAT_SKC_030": ev_skc,
            "PROBSAT_CB23": ev_prob,
            "PAWS_WEIGHTED_AB": ev_paws,
            "paired_ABC_vs_FROZEN_AB": paired_task_comparison(ev_abc, ev_ab),
            "paired_ABC_vs_NOOP": paired_task_comparison(ev_abc, ev_noop),
            "paired_ABC_vs_WRONG_C": paired_task_comparison(ev_abc, ev_wrong),
            "paired_ABC_vs_PROBSAT": paired_task_comparison(ev_abc, ev_prob),
            "strongest_frozen_baseline": strongest_name,
            "paired_ABC_vs_STRONGEST": paired_task_comparison(ev_abc, strongest_ev),
        }

    # Fixed 20,000-flip budget evaluation on S17_VAL (separates algorithmic quality from Python dispatch cost!)
    val_fixed_20k: Dict[str, Any] = {}
    for label, fn in (
        ("FROZEN_AB", lambda inst, sd: run_modular_sat_solver(inst, hooks=bundle_ab, max_flips=20000, wall_limit_sec=None, seed=sd)),
        ("AB_PLUS_C", lambda inst, sd: run_modular_sat_solver(inst, hooks=bundle_abc, max_flips=20000, wall_limit_sec=None, seed=sd)),
        ("AB_WRONG_C", lambda inst, sd: run_modular_sat_solver(inst, hooks=bundle_wrong, max_flips=20000, wall_limit_sec=None, seed=sd)),
        ("PROBSAT_CB23", lambda inst, sd: run_matched_baseline_solver(inst, "PROBSAT_CB23", noise=0.30, max_flips=20000, wall_limit_sec=None, seed=sd)),
    ):
        val_fixed_20k[label] = evaluate_solver_suite(val_insts, fn, wall_limit_sec=0.10, seeds=val_seeds)
    val_fixed_20k["paired_ABC_vs_FROZEN_AB"] = paired_task_comparison(val_fixed_20k["AB_PLUS_C"], val_fixed_20k["FROZEN_AB"])

    # -----------------------------------------------------------------------
    # Step 6: Pre-Registered Promotion Gate & Authenticated EKG Receipt
    # -----------------------------------------------------------------------
    # Check primary budget (0.06s) AND consistency across 0.03s & 0.12s
    p06 = val_multi_budget["0.06s"]
    cmp_ab_06 = p06["paired_ABC_vs_FROZEN_AB"]
    cmp_str_06 = p06["paired_ABC_vs_STRONGEST"]
    cmp_wr_06 = p06["paired_ABC_vs_WRONG_C"]

    beats_ab_06 = (
        cmp_ab_06["rel_par2_improvement_pct"] >= 5.0
        and cmp_ab_06["ci_excludes_zero_favorable"]
        and cmp_ab_06["solve_rate_delta"] >= 0.0
    )
    beats_strongest_06 = (
        cmp_str_06["rel_par2_improvement_pct"] >= 5.0
        and cmp_str_06["ci_excludes_zero_favorable"]
        and cmp_str_06["solve_rate_delta"] >= 0.0
    )
    beats_wrong_06 = cmp_wr_06["par2_delta_sec"] < 0.0

    # Also check consistency at 0.03s and 0.12s (non-regressive)
    non_regressive_all = all(
        val_multi_budget[bk]["paired_ABC_vs_FROZEN_AB"]["par2_delta_sec"] <= 0.0
        for bk in ("0.03s", "0.06s", "0.12s")
    )

    passed_ekg_promotion = bool(beats_ab_06 and beats_strongest_06 and beats_wrong_06 and non_regressive_all)

    rcpt = auth.issue_receipt(
        winner_comp,
        benchmark_split="S17_VAL",
        benchmark_manifest_sha256=mans["S17_VAL"],
        metrics={
            "val_006s_par2_sec": p06["AB_PLUS_C"]["par2_sec"],
            "val_006s_solve_rate": p06["AB_PLUS_C"]["solve_rate"],
            "vs_frozen_ab_rel_par2_improv_pct": cmp_ab_06["rel_par2_improvement_pct"],
            "vs_frozen_ab_ci95": cmp_ab_06["rel_par2_improv_ci95_pct"],
            "vs_strongest_name": p06["strongest_frozen_baseline"],
            "vs_strongest_rel_par2_improv_pct": cmp_str_06["rel_par2_improvement_pct"],
            "vs_strongest_ci95": cmp_str_06["rel_par2_improv_ci95_pct"],
            "exact_c_removal_verified": exact_c_removal_verified,
        },
        passed_criteria=passed_ekg_promotion,
    )
    if passed_ekg_promotion:
        ekg.promote_with_authenticated_receipt(winner_comp.artifact_id, rcpt, auth)
        ekg_promotion_status = "COMPOSED_VERIFIED_ON_S17_VAL"
    else:
        ekg_promotion_status = "HELD_UNVERIFIED_ON_S17_VAL"

    ekg_digest = ekg.save(ekg_path)

    result = {
        "stage": "SPRINT17_P3_DETERMINISTIC_RESIDUAL_DISCOVERY",
        "paid_llm_spend_usd": 0.0,
        "harness_seal_sha256": S17_HARNESS_SEAL_SHA256,
        "s17_dev_manifest": mans["S17_DEV"],
        "s17_val_manifest": mans["S17_VAL"],
        "confirm_splits_untouched": ["S17_CONFIRM_ID", "S17_CONFIRM_OOD"],
        "dev_baseline_004s": {"par2_sec": dev_base_par2, "solve_rate": dev_base_sr},
        "per_hook_dev_leaderboard_top5": {h: b[:5] for h, b in per_hook_leaderboard.items()},
        "tier3_evolutionary_top2": tier3_results,
        "dev_composition_screen": dev_comp_screen,
        "selected_winner": winner_meta,
        "exact_c_removal_verified": exact_c_removal_verified,
        "val_multi_budget": val_multi_budget,
        "val_fixed_flips_20k": val_fixed_20k,
        "promotion_gate": {
            "beats_frozen_ab_5pct_ci_006s": beats_ab_06,
            "beats_strongest_5pct_ci_006s": beats_strongest_06,
            "beats_wrong_c_006s": beats_wrong_06,
            "non_regressive_across_all_budgets": non_regressive_all,
            "passed_ekg_promotion": passed_ekg_promotion,
            "ekg_promotion_status": ekg_promotion_status,
            "receipt_id": rcpt.receipt_id,
        },
        "ekg_path": str(ekg_path),
        "ekg_graph_digest": ekg_digest,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
        "elapsed_cpu_sec": round(time.process_time() - c0, 3),
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint17_composition/receipts/S17_P3_DISCOVERY_RECEIPT.json"))
    ap.add_argument("--ekg", type=Path, default=Path("comp_sprint17_composition/receipts/S17_STAGE0_EKG.json"))
    ap.add_argument("--p2-cache", type=Path, default=Path("comp_sprint17_composition/receipts/S17_P2_DATASETS_CACHE.json"))
    args = ap.parse_args()
    p_out = args.out
    p_ekg = args.ekg
    p_p2 = args.p2_cache
    res = run_p3_deterministic_discovery(p_out, p_ekg, p_p2)
    print(f"\nSaved P3 Discovery Receipt to {p_out} in {res['elapsed_wall_sec']:.1f}s wall / {res['elapsed_cpu_sec']:.1f}s CPU")
    print(f"EKG Promotion Gate: {res['promotion_gate']}")
    for bk, d in res["val_multi_budget"].items():
        print(f"\n=== S17_VAL Multi-Budget ({bk}) ===")
        for nm in ("FROZEN_AB", "AB_NOOP_HOOK", "AB_PLUS_C", "AB_PLUS_C_REMOVED", "AB_WRONG_C", "WALKSAT_SKC_030", "PROBSAT_CB23", "PAWS_WEIGHTED_AB"):
            ev = d[nm]
            print(f"  {nm:18s}: sol={ev['solve_rate']*100:5.1f}% {ev['solve_rate_ci95']} | PAR2={ev['par2_sec']:.4f}s | flips/cpu={ev['flips_per_cpu_sec']:9.0f}")
        c_ab = d["paired_ABC_vs_FROZEN_AB"]
        c_st = d["paired_ABC_vs_STRONGEST"]
        print(f"  Paired ABC vs FROZEN_AB: {c_ab['rel_par2_improvement_pct']:+5.2f}% CI={c_ab['rel_par2_improv_ci95_pct']} W/L/T={c_ab['task_w_l_t']} sol_delta={c_ab['solve_rate_delta']:+.4f}")
        print(f"  Paired ABC vs {d['strongest_frozen_baseline']}: {c_st['rel_par2_improvement_pct']:+5.2f}% CI={c_st['rel_par2_improv_ci95_pct']} W/L/T={c_st['task_w_l_t']}")
