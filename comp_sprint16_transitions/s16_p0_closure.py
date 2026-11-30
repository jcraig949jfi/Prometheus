"""Sprint 16 Priority 0 — Matched Causal Closure Ablations & Full Dual Resource Accounting ($0 LLM Spend).

Closes all four Sprint 15 audit qualifications on BOTH `REGIME_A` and `REGIME_B` using identical
fixed code implementations where ONLY the knowledge predicate changes (zero LLM code-regeneration
confound), recording BOTH operation-budget throughput AND actual computational cost:
  - wall_sec, cpu_sec, verify_sec
  - ops_used, steps_attempted, steps_succeeded, steps_bounced, bounce_rate
  - candidate_inspections, speculative_lookahead_checks
  - final_rank (paired Wilcoxon vs OFF and vs RULE_DISABLED / GREEDY_ONLY)

Evaluates under BOTH:
  1. Fixed operation budget (`max_op_budget = 1600`, exact Sprint 15 protocol)
  2. Matched wall-clock budget (`wall_limit_sec = 0.08`, honestly charging CPU lookahead cost!)
"""
from __future__ import annotations

import random
import statistics
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from comp_sprint3.sprint3_runner import paired_wilcoxon_stats
from comp_sprint10_alphatensor.s10_core import BilinearTensorF2, verify_bilinear_decomp
from comp_sprint11_audit.phase_a_km2023 import IncrementalFlipState
from comp_sprint12_discovery.s12_benchmarks import S12BenchmarkTask
from comp_sprint15_causality.s15_hidden_world import (
    _secret_regime_triggers,
    compute_hw_step_observables,
)
from comp_sprint15_causality.s15_rref_saturation import (
    apply_flip_candidate,
    rref_fixpoint_compress,
    sample_flip_candidates,
)

# Exact Sprint 15 discovered predicates vs exact withheld oracles vs wrong rule
RULE_PREDICATES: Dict[str, Dict[str, Callable[[Dict[str, int]], bool]]] = {
    "REGIME_A": {
        "DISABLED": lambda obs: False,
        # Approximate rule autonomously discovered by Sprint 15 HW_REAL (93.3% held-out bacc)
        "DISCOVERED": lambda obs: (obs["shared_wt"] >= 3) and (obs["new_fac_wt"] >= 2),
        # Exact withheld Regime A law (100.0% held-out bacc)
        "ORACLE": lambda obs: (obs["new_fac_wt"] % 2 == 0) and (obs["shared_wt"] >= 3),
        "WRONG_RULE": lambda obs: obs["mode"] == 0,
    },
    "REGIME_B": {
        "DISABLED": lambda obs: False,
        # Exact rule autonomously discovered 3/3 by Sprint 15 HW_REAL (100.0% held-out bacc)
        "DISCOVERED": lambda obs: (obs["overlap_wt"] >= 2) and (obs["keep_xor_wt"] % 2 == 1),
        "ORACLE": lambda obs: (obs["overlap_wt"] >= 2) and (obs["keep_xor_wt"] % 2 == 1),
        "WRONG_RULE": lambda obs: obs["mode"] == 0,
    },
}


def make_matched_filter_selector(
    avoid_pred: Callable[[Dict[str, int]], bool],
    counters: Dict[str, int],
) -> Callable[..., int]:
    """Identical lightweight filter `select_flip`; ONLY `avoid_pred` varies across ablations."""
    def _select(terms: Tuple[Tuple[int, int, int], ...], candidates: Tuple[Tuple[int, int, int, int], ...], na: int, nb: int, nc: int, rng: random.Random) -> int:
        good: List[int] = []
        for idx, cand in enumerate(candidates):
            counters["candidate_inspections"] += 1
            obs = compute_hw_step_observables(terms, cand)
            if not avoid_pred(obs):
                good.append(idx)
        if good:
            return rng.choice(good)
        return rng.randrange(len(candidates))
    return _select


def make_matched_greedy_selector(
    avoid_pred: Callable[[Dict[str, int]], bool],
    counters: Dict[str, int],
) -> Callable[..., int]:
    """Identical 1-step greedy merge-seeking `select_flip`; ONLY `avoid_pred` varies across ablations."""
    other_map = ((1, 2), (0, 2), (0, 1))

    def _select(terms: Tuple[Tuple[int, int, int], ...], candidates: Tuple[Tuple[int, int, int, int], ...], na: int, nb: int, nc: int, rng: random.Random) -> int:
        # Build 2-factor lookup tables for speculative 1-step merge detection (honestly counted!)
        pair_maps = (set(), set(), set())
        for u, v, w in terms:
            pair_maps[0].add((v, w))
            pair_maps[1].add((u, w))
            pair_maps[2].add((u, v))
            counters["speculative_checks"] += 1

        safe_merges: List[int] = []
        safe_any: List[int] = []
        unsafe_merges: List[int] = []

        for idx, cand in enumerate(candidates):
            counters["candidate_inspections"] += 1
            obs = compute_hw_step_observables(terms, cand)
            is_bad = avoid_pred(obs)

            i, j, mode, which = cand
            ti = terms[i]
            tj = terms[j]
            m_upd = other_map[mode][which]
            m_keep = other_map[mode][1 - which]
            new_fac = ti[m_upd] ^ tj[m_upd]
            counters["speculative_checks"] += 1

            # Check whether either resulting term collides with an existing 2-factor pair
            is_merge = (new_fac == 0)
            if not is_merge:
                # Candidate term 1 replaces m_upd in ti with new_fac -> check pair matching m_keep or mode
                t1 = [ti[0], ti[1], ti[2]]
                t1[m_upd] = new_fac
                if (t1[1], t1[2]) in pair_maps[0] or (t1[0], t1[2]) in pair_maps[1] or (t1[0], t1[1]) in pair_maps[2]:
                    is_merge = True

            if not is_bad:
                safe_any.append(idx)
                if is_merge:
                    safe_merges.append(idx)
            elif is_merge:
                unsafe_merges.append(idx)

        if safe_merges:
            return rng.choice(safe_merges)
        if safe_any:
            return rng.choice(safe_any)
        if unsafe_merges:
            return rng.choice(unsafe_merges)
        return rng.randrange(len(candidates))

    return _select


def run_instrumented_hw_episode(
    tensor: BilinearTensorF2,
    *,
    regime_id: str,
    select_fn: Optional[Callable[..., int]],
    counters: Dict[str, int],
    max_op_budget: Optional[int] = 1600,
    wall_limit_sec: Optional[float] = None,
    bounce_penalty_ops: int = 18,
    seed: int = 0,
) -> Tuple[List[Tuple[int, int, int]], Dict[str, Any]]:
    """Instrumented HiddenWorld runner recording BOTH op-budget AND true wall/CPU/inspection costs."""
    t0 = time.perf_counter()
    c0 = time.process_time()
    rng = random.Random(seed * 3141593 + tensor.na * 733 + tensor.nb * 101 + tensor.nc)
    plugin_rng = random.Random(seed * 6364136223846793005 + 997)

    init_red = rref_fixpoint_compress(tensor.init_terms, rng)
    if not verify_bilinear_decomp(tensor, init_red):
        init_red = list(tensor.init_terms)

    state = IncrementalFlipState(init_red)
    best = list(state.terms)
    best_rank = len(best)

    ops_used = 0
    steps_attempted = 0
    steps_succeeded = 0
    steps_bounced = 0
    walk_budget = 60
    stag_walks = 0
    deadline = (t0 + wall_limit_sec) if wall_limit_sec is not None else None

    def _within_budget() -> bool:
        if max_op_budget is not None and ops_used >= max_op_budget:
            return False
        if deadline is not None and time.perf_counter() >= deadline:
            return False
        return True

    while _within_budget():
        improved = False
        for _ in range(walk_budget):
            if not _within_budget():
                break
            cands = sample_flip_candidates(state, rng, max_cands=32)
            if not cands:
                break
            if select_fn is not None:
                idx = select_fn(tuple(state.terms), tuple(cands), tensor.na, tensor.nb, tensor.nc, plugin_rng)
                chosen = cands[idx] if isinstance(idx, int) and 0 <= idx < len(cands) else rng.choice(cands)
            else:
                chosen = rng.choice(cands)

            obs = compute_hw_step_observables(state.terms, chosen)
            bounced = _secret_regime_triggers(obs, regime_id)
            steps_attempted += 1
            if bounced:
                ops_used += bounce_penalty_ops
                steps_bounced += 1
            else:
                ops_used += 1
                steps_succeeded += 1
                apply_flip_candidate(state, chosen)
                if len(state.terms) < best_rank:
                    best = list(state.terms)
                    best_rank = len(best)
                    improved = True
                    stag_walks = 0

        if improved:
            walk_budget = max(35, int(walk_budget * 0.85))
            continue
        stag_walks += 1
        walk_budget = min(180, int(walk_budget * 1.2) + 8)
        if stag_walks >= 2:
            state = IncrementalFlipState(best)
            if len(state.terms) >= 2:
                state.apply_plus_random(rng, tensor.na, tensor.nb, tensor.nc)
                ops_used += 5
            stag_walks = 0

    wall_sec = time.perf_counter() - t0
    cpu_sec = time.process_time() - c0
    tv0 = time.perf_counter()
    ok = verify_bilinear_decomp(tensor, best)
    verify_sec = time.perf_counter() - tv0
    assert ok, f"Exactness violation on {tensor.name}!"

    return best, {
        "best_rank": best_rank,
        "ops_used": ops_used,
        "steps_attempted": steps_attempted,
        "steps_succeeded": steps_succeeded,
        "steps_bounced": steps_bounced,
        "bounce_rate": steps_bounced / max(1, steps_attempted),
        "wall_sec": wall_sec,
        "cpu_sec": cpu_sec,
        "verify_sec": verify_sec,
        "candidate_inspections": counters["candidate_inspections"],
        "speculative_checks": counters["speculative_checks"],
    }


def run_p0_sprint15_causal_closure(
    tasks: Sequence[S12BenchmarkTask],
    *,
    regimes: Sequence[str] = ("REGIME_A", "REGIME_B"),
    seeds: Sequence[int] = (0, 1, 2),
    max_op_budget: int = 1600,
    wall_limit_sec: float = 0.08,
) -> Dict[str, Any]:
    """Execute full matched-code P0 closure ablations under BOTH fixed op-budget AND fixed wall-clock."""
    tids = [t.task_id for t in tasks]
    report: Dict[str, Any] = {}

    for regime in regimes:
        preds = RULE_PREDICATES[regime]
        report[regime] = {}

        for budget_mode, op_b, wall_b in (
            ("FIXED_OP_BUDGET_1600", max_op_budget, None),
            (f"FIXED_WALL_BUDGET_{wall_limit_sec:.2f}s", None, wall_limit_sec),
        ):
            variants: List[Tuple[str, Optional[str], Optional[str]]] = [
                ("OFF_BASE", None, None),
                ("FILTER_RULE_DISABLED", "filter", "DISABLED"),
                ("FILTER_DISCOVERED_RULE", "filter", "DISCOVERED"),
                ("FILTER_WRONG_RULE", "filter", "WRONG_RULE"),
                ("FILTER_EXACT_ORACLE", "filter", "ORACLE"),
                ("GREEDY_ONLY_RULE_DISABLED", "greedy", "DISABLED"),
                ("GREEDY_PLUS_DISCOVERED", "greedy", "DISCOVERED"),
                ("GREEDY_PLUS_WRONG_RULE", "greedy", "WRONG_RULE"),
                ("GREEDY_PLUS_ORACLE", "greedy", "ORACLE"),
            ]

            mode_res: Dict[str, Any] = {}
            for vname, kind, pkey in variants:
                per_task: Dict[str, int] = {}
                tot_wall = tot_cpu = tot_ver = 0.0
                tot_ops = tot_att = tot_ok = tot_bnc = tot_insp = tot_spec = 0
                for t in tasks:
                    ranks = []
                    for sd in seeds:
                        counters = {"candidate_inspections": 0, "speculative_checks": 0}
                        if kind is None:
                            sfn = None
                        elif kind == "filter":
                            sfn = make_matched_filter_selector(preds[pkey], counters)  # type: ignore[index]
                        else:
                            sfn = make_matched_greedy_selector(preds[pkey], counters)  # type: ignore[index]
                        _, m = run_instrumented_hw_episode(
                            t.tensor,
                            regime_id=regime,
                            select_fn=sfn,
                            counters=counters,
                            max_op_budget=op_b,
                            wall_limit_sec=wall_b,
                            seed=sd,
                        )
                        ranks.append(m["best_rank"])
                        tot_wall += m["wall_sec"]
                        tot_cpu += m["cpu_sec"]
                        tot_ver += m["verify_sec"]
                        tot_ops += m["ops_used"]
                        tot_att += m["steps_attempted"]
                        tot_ok += m["steps_succeeded"]
                        tot_bnc += m["steps_bounced"]
                        tot_insp += m["candidate_inspections"]
                        tot_spec += m["speculative_checks"]
                    per_task[t.task_id] = int(statistics.median(ranks))

                mode_res[vname] = {
                    "total_rank": sum(per_task.values()),
                    "per_task": per_task,
                    "bounce_rate": round(tot_bnc / max(1, tot_att), 4),
                    "steps_succeeded": tot_ok,
                    "steps_attempted": tot_att,
                    "ops_used": tot_ops,
                    "wall_sec": round(tot_wall, 3),
                    "cpu_sec": round(tot_cpu, 3),
                    "verify_sec": round(tot_ver, 4),
                    "candidate_inspections": tot_insp,
                    "speculative_checks": tot_spec,
                }

            # Compute exact matched paired Wilcoxon contrasts!
            off_pt = mode_res["OFF_BASE"]["per_task"]
            dis_pt = mode_res["FILTER_RULE_DISABLED"]["per_task"]
            grd_pt = mode_res["GREEDY_ONLY_RULE_DISABLED"]["per_task"]
            for vname, rec in mode_res.items():
                pt = rec["per_task"]
                rec["vs_off"] = paired_wilcoxon_stats([pt[tid] - off_pt[tid] for tid in tids])
                rec["vs_off_pct"] = round(-100.0 * rec["vs_off"]["sum_delta"] / max(1, mode_res["OFF_BASE"]["total_rank"]), 2)
                if vname.startswith("FILTER_"):
                    rec["vs_rule_disabled"] = paired_wilcoxon_stats([pt[tid] - dis_pt[tid] for tid in tids])
                    rec["vs_rule_disabled_pct"] = round(-100.0 * rec["vs_rule_disabled"]["sum_delta"] / max(1, mode_res["FILTER_RULE_DISABLED"]["total_rank"]), 2)
                elif vname.startswith("GREEDY_"):
                    rec["vs_greedy_only"] = paired_wilcoxon_stats([pt[tid] - grd_pt[tid] for tid in tids])
                    rec["vs_greedy_only_pct"] = round(-100.0 * rec["vs_greedy_only"]["sum_delta"] / max(1, mode_res["GREEDY_ONLY_RULE_DISABLED"]["total_rank"]), 2)

            report[regime][budget_mode] = mode_res

    return report
