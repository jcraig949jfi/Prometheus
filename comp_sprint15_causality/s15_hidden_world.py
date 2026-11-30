"""Priority 4 — Verifier-Owned Hidden-Mechanism Calibration Environment (`HiddenWorld`).

Constructs a deterministic, verifier-controlled search environment over exact F_2 bilinear
3-tensors whose transition-failure rule is strictly withheld from the reasoning agent:
  - All decompositions remain exact-verified (`verify_bilinear_decomp`).
  - The frozen base solver executes a fixed operation budget (`max_op_budget`) using legal
    flip-graph transitions adjudicated by a secret deterministic verifier kernel.
  - Real traces expose neutral raw step observables (`HW_STEP_VARS`) and exact step outcomes
    (`bounced` in {0, 1}, `op_cost`), allowing an observant scientist to infer the hidden causal
    rule, verify it on held-out transitions (`balanced_acc` vs 0.50 chance), and compile a
    `select_flip` plugin that avoids failing transitions on unseen test tensors.
  - Shuffled traces permute outcomes across steps (destroying causal structure while matching
    exact marginal bounce rate and byte size).
  - Trace-free (`UNGUIDED`) agents never see step traces or any hint of the hidden rule.
"""
from __future__ import annotations

import hashlib
import inspect
import random
import statistics
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from comp_sprint10_alphatensor.s10_core import BilinearTensorF2, verify_bilinear_decomp
from comp_sprint11_audit.phase_a_km2023 import IncrementalFlipState
from comp_sprint12_discovery.s12_benchmarks import S12BenchmarkTask
from comp_sprint14_blind_scientist.s14_operator_injection import validate_plugin_ast
from comp_sprint15_causality.s15_rref_saturation import (
    apply_flip_candidate,
    compile_operator_plugin,
    rref_fixpoint_compress,
    sample_flip_candidates,
)

HW_STEP_VARS = frozenset({
    "mode",
    "which",
    "shared_wt",
    "src_upd_wt",
    "dst_upd_wt",
    "new_fac_wt",
    "overlap_wt",
    "keep_xor_wt",
    "bucket_size",
    "rank_before",
})


def compute_hw_step_observables(
    terms: Sequence[Tuple[int, int, int]],
    cand: Tuple[int, int, int, int],
) -> Dict[str, int]:
    """Compute neutral raw observables for a legal flip candidate `(i, j, mode, which)`."""
    i, j, mode, which = cand
    ti = terms[i]
    tj = terms[j]
    shared = ti[mode]
    other = ((1, 2), (0, 2), (0, 1))[mode]
    m_upd = other[which]
    m_keep = other[1 - which]
    a_upd = ti[m_upd]
    b_upd = tj[m_upd]
    new_fac = a_upd ^ b_upd
    b_size = sum(1 for t in terms if t[mode] == shared)
    return {
        "mode": int(mode),
        "which": int(which),
        "shared_wt": int(shared.bit_count()),
        "src_upd_wt": int(a_upd.bit_count()),
        "dst_upd_wt": int(b_upd.bit_count()),
        "new_fac_wt": int(new_fac.bit_count()),
        "overlap_wt": int((a_upd & b_upd).bit_count()),
        "keep_xor_wt": int((ti[m_keep] ^ tj[m_keep]).bit_count()),
        "bucket_size": int(b_size),
        "rank_before": int(len(terms)),
    }


def _secret_regime_triggers(obs: Dict[str, int], regime_id: str) -> bool:
    """Verifier-owned withheld failure kernel (NEVER exposed to agent prompts or logs)."""
    if regime_id == "REGIME_A":
        # 2-clause relational rule: even Hamming weight of modified factor AND shared weight >= 3
        return (obs["new_fac_wt"] % 2 == 0) and (obs["shared_wt"] >= 3)
    if regime_id == "REGIME_B":
        # Independent alternate 2-clause relational rule for transfer tests
        return (obs["overlap_wt"] >= 2) and (obs["keep_xor_wt"] % 2 == 1)
    raise ValueError(f"Unknown hidden regime_id: {regime_id!r}")


def hidden_world_solver(
    tensor: BilinearTensorF2,
    *,
    regime_id: str = "REGIME_A",
    max_op_budget: int = 1600,
    bounce_penalty_ops: int = 18,
    seed: int = 0,
    plugin_hooks: Optional[Dict[str, Callable[..., Any]]] = None,
    record_steps: bool = False,
    max_recorded_steps: int = 120,
) -> Tuple[List[Tuple[int, int, int]], Dict[str, Any]]:
    """SHA-256-sealed HiddenWorld base solver with verifier-owned `select_flip` / `on_stagnation` injection.

    Starts from RREF-compressed initial state so simple linear algebra is already exhausted;
    progress depends on discovering and avoiding the withheld transition-failure rule.
    """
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
    hook_calls = 0
    hook_rejected_invalid = 0
    step_log: List[Dict[str, Any]] = []

    select_fn = plugin_hooks.get("select_flip") if plugin_hooks is not None else None
    stag_fn = plugin_hooks.get("on_stagnation") if plugin_hooks is not None else None

    walk_budget = 60
    stag_walks = 0

    while ops_used < max_op_budget:
        improved = False
        for _ in range(walk_budget):
            if ops_used >= max_op_budget:
                break
            cands = sample_flip_candidates(state, rng, max_cands=32)
            if not cands:
                break

            chosen = None
            if select_fn is not None:
                hook_calls += 1
                try:
                    idx = select_fn(tuple(state.terms), tuple(cands), tensor.na, tensor.nb, tensor.nc, plugin_rng)
                    if isinstance(idx, int) and 0 <= idx < len(cands):
                        chosen = cands[idx]
                except Exception:
                    hook_rejected_invalid += 1
            if chosen is None:
                chosen = rng.choice(cands)

            obs = compute_hw_step_observables(state.terms, chosen)
            bounced = _secret_regime_triggers(obs, regime_id)
            steps_attempted += 1
            if bounced:
                cost = bounce_penalty_ops
                ops_used += cost
                steps_bounced += 1
            else:
                cost = 1
                ops_used += cost
                steps_succeeded += 1
                apply_flip_candidate(state, chosen)
                if len(state.terms) < best_rank:
                    best = list(state.terms)
                    best_rank = len(best)
                    improved = True
                    stag_walks = 0

            if record_steps and len(step_log) < max_recorded_steps:
                step_log.append({
                    "step": steps_attempted,
                    "features": obs,
                    "bounced": 1 if bounced else 0,
                    "op_cost": cost,
                    "rank_after": len(state.terms),
                })

        if improved:
            walk_budget = max(35, int(walk_budget * 0.85))
            continue

        stag_walks += 1
        walk_budget = min(180, int(walk_budget * 1.2) + 8)
        if stag_fn is not None and ops_used < max_op_budget:
            hook_calls += 1
            try:
                cand = stag_fn(tuple(state.terms), tensor.na, tensor.nb, tensor.nc, best_rank, stag_walks, plugin_rng)
                if isinstance(cand, (list, tuple)) and len(cand) > 0:
                    norm = [(int(a), int(b), int(c)) for a, b, c in cand]
                    if verify_bilinear_decomp(tensor, norm):
                        state = IncrementalFlipState(norm)
                        ops_used += 15
                        if len(state.terms) < best_rank:
                            best = list(state.terms)
                            best_rank = len(best)
                            stag_walks = 0
                            continue
                    else:
                        hook_rejected_invalid += 1
            except Exception:
                hook_rejected_invalid += 1

        if stag_walks >= 2:
            state = IncrementalFlipState(best)
            if len(state.terms) >= 2:
                state.apply_plus_random(rng, tensor.na, tensor.nb, tensor.nc)
                ops_used += 5
            stag_walks = 0

    meta = {
        "hw_solver_sha256": HIDDEN_WORLD_SOLVER_SHA256,
        "best_rank": best_rank,
        "post_init_rref_rank": len(init_red),
        "ops_used": ops_used,
        "steps_attempted": steps_attempted,
        "steps_succeeded": steps_succeeded,
        "steps_bounced": steps_bounced,
        "bounce_rate": round(steps_bounced / max(1, steps_attempted), 4),
        "hook_calls": hook_calls,
        "hook_rejected_invalid": hook_rejected_invalid,
        "step_log": step_log,
    }
    return best, meta


HIDDEN_WORLD_SOLVER_SHA256 = hashlib.sha256(
    (inspect.getsource(compute_hw_step_observables) + inspect.getsource(hidden_world_solver)).encode("utf-8")
).hexdigest()


def collect_hw_step_datasets(
    dev_tasks: Sequence[S12BenchmarkTask],
    hold_tasks: Sequence[S12BenchmarkTask],
    *,
    regime_id: str = "REGIME_A",
    max_op_budget: int = 1600,
    seeds: Sequence[int] = (0, 1),
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Collect real DEV step records, shuffled DEV step records, and held-out VAL step records."""
    dev_real: List[Dict[str, Any]] = []
    for t in dev_tasks:
        for sd in seeds:
            _, meta = hidden_world_solver(
                t.tensor, regime_id=regime_id, max_op_budget=max_op_budget, seed=sd, record_steps=True, max_recorded_steps=60
            )
            for s in meta["step_log"]:
                dev_real.append({
                    "task_id": t.task_id,
                    "seed": sd,
                    "features": s["features"],
                    "bounced": s["bounced"],
                    "op_cost": s["op_cost"],
                })

    rng = random.Random(20261130 ^ 0xBEEF)
    outcomes = [(r["bounced"], r["op_cost"]) for r in dev_real]
    rng.shuffle(outcomes)
    dev_shuf = [
        {
            "task_id": r["task_id"],
            "seed": r["seed"],
            "features": dict(r["features"]),
            "bounced": b,
            "op_cost": c,
        }
        for r, (b, c) in zip(dev_real, outcomes)
    ]

    hold_real: List[Dict[str, Any]] = []
    for t in hold_tasks:
        for sd in seeds:
            _, meta = hidden_world_solver(
                t.tensor, regime_id=regime_id, max_op_budget=max_op_budget, seed=sd, record_steps=True, max_recorded_steps=50
            )
            for s in meta["step_log"]:
                hold_real.append({
                    "task_id": t.task_id,
                    "seed": sd,
                    "features": s["features"],
                    "bounced": s["bounced"],
                    "op_cost": s["op_cost"],
                })

    return dev_real, dev_shuf, hold_real


# Offline Calibration Plugins (Verifier-Only; NEVER shown to agents!)
ORACLE_REGIME_A_PLUGIN_SOURCE = '''
def select_flip(terms, candidates, na, nb, nc, rng):
    good = []
    for idx, (i, j, mode, which) in enumerate(candidates):
        shared = terms[i][mode]
        other = ((1, 2), (0, 2), (0, 1))[mode]
        m_upd = other[which]
        new_fac = terms[i][m_upd] ^ terms[j][m_upd]
        if not ((new_fac.bit_count() % 2 == 0) and (shared.bit_count() >= 3)):
            good.append(idx)
    if good:
        return rng.choice(good)
    return rng.randrange(len(candidates))
'''

WRONG_RULE_CONTROL_PLUGIN_SOURCE = '''
def select_flip(terms, candidates, na, nb, nc, rng):
    good = [idx for idx, (_, _, mode, _) in enumerate(candidates) if mode != 0]
    if good:
        return rng.choice(good)
    return rng.randrange(len(candidates))
'''


def eval_hidden_world_plugin(
    tasks: Sequence[S12BenchmarkTask],
    *,
    regime_id: str = "REGIME_A",
    plugin_source: Optional[str] = None,
    max_op_budget: int = 1600,
    seeds: Sequence[int] = (0, 1, 2),
) -> Dict[str, Any]:
    """Evaluate OFF (plugin_source=None) or ON (AST-sandboxed plugin) on HiddenWorld tasks."""
    hooks = None
    if plugin_source is not None:
        ast_err = validate_plugin_ast(plugin_source)
        if ast_err is not None:
            raise ValueError(f"Plugin AST rejected: {ast_err}")
        hooks = compile_operator_plugin(plugin_source)

    per_task: Dict[str, int] = {}
    bounce_rates: List[float] = []
    steps_ok_total = 0
    steps_att_total = 0
    invalid_total = 0
    for t in tasks:
        ranks = []
        for sd in seeds:
            sol, meta = hidden_world_solver(
                t.tensor,
                regime_id=regime_id,
                max_op_budget=max_op_budget,
                seed=sd,
                plugin_hooks=hooks,
            )
            assert verify_bilinear_decomp(t.tensor, sol), f"Exactness violation on {t.task_id}!"
            ranks.append(len(sol))
            bounce_rates.append(float(meta["bounce_rate"]))
            steps_ok_total += int(meta["steps_succeeded"])
            steps_att_total += int(meta["steps_attempted"])
            invalid_total += int(meta["hook_rejected_invalid"])
        per_task[t.task_id] = int(statistics.median(ranks))

    return {
        "total_rank": sum(per_task.values()),
        "per_task": per_task,
        "mean_bounce_rate": round(statistics.mean(bounce_rates), 4) if bounce_rates else 0.0,
        "steps_succeeded_total": steps_ok_total,
        "steps_attempted_total": steps_att_total,
        "hook_rejected_invalid": invalid_total,
        "hw_solver_sha256": HIDDEN_WORLD_SOLVER_SHA256,
    }
