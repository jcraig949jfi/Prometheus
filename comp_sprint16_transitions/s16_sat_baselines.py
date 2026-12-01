"""Sprint 16 P2A — Known-SAT Saturation Benchmark & Frozen `SAT_STRONG_BASE` ($0 LLM Spend).

Benchmarks matched-substrate SAT local-search heuristics across diverse satisfiable families
(`planted_uniform`, `planted_community`, `planted_backbone`) on harder Stage 1 instances
(`n = 75..100` ID, `n = 100..125` OOD) with:
  - Solve-rate curves across multiple wall-clock (`0.02s`, `0.05s`, `0.15s`) & flip budgets
  - PAR-2 penalized time-to-solution (unsolved runs penalized at `2 * wall_limit_sec`)
  - Task-clustered bootstrap 95% confidence intervals
  - Exact candidate inspection & CPU resource accounting

Baselines included:
  1. `OFF_NAIVE`: Uniform random literal in random unsatisfied clause
  2. `WALKSAT_SKC`: Zero-break freebie, else with `p = 0.35` random else min `break_cnt`
  3. `SCORE_AND_AGE_AB`: Zero-break freebie, else `p = 0.30` random else `(min break_cnt, max flip_age)`
  4. `PROBSAT_CB23`: Balint-Schoning (2012) polynomial `probSAT` (`P(v) ~ (eps + break_cnt)^(-2.3)`)
  5. `PAWS_WEIGHTED_AB`: Dynamic clause-weight gain + breakcount + age tie-breaking
"""
from __future__ import annotations

import hashlib
import inspect
import random
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from comp_sprint16_transitions.s16_sat_observatory import (
    SATInstance,
    sat_naive_base_solver,
)


def make_walksat_skc_selector(noise: float = 0.35) -> Callable[[Sequence[Dict[str, int]], random.Random], int]:
    def _sel(feats: Sequence[Dict[str, int]], rng: random.Random) -> int:
        zeros = [i for i, f in enumerate(feats) if f["break_cnt"] == 0]
        if zeros:
            return rng.choice(zeros)
        if rng.random() < noise:
            return rng.randrange(len(feats))
        mb = min(f["break_cnt"] for f in feats)
        return rng.choice([i for i, f in enumerate(feats) if f["break_cnt"] == mb])
    return _sel


def make_score_and_age_selector(noise: float = 0.30) -> Callable[[Sequence[Dict[str, int]], random.Random], int]:
    def _sel(feats: Sequence[Dict[str, int]], rng: random.Random) -> int:
        zeros = [i for i, f in enumerate(feats) if f["break_cnt"] == 0]
        if zeros:
            best_age = max(feats[i]["flip_age"] for i in zeros)
            return rng.choice([i for i in zeros if feats[i]["flip_age"] == best_age])
        if rng.random() < noise:
            return rng.randrange(len(feats))
        best_key = min((f["break_cnt"], -f["flip_age"]) for f in feats)
        return rng.choice([i for i, f in enumerate(feats) if (f["break_cnt"], -f["flip_age"]) == best_key])
    return _sel


def make_probsat_selector(cb: float = 2.3, eps: float = 0.9) -> Callable[[Sequence[Dict[str, int]], random.Random], int]:
    def _sel(feats: Sequence[Dict[str, int]], rng: random.Random) -> int:
        ws = [(eps + f["break_cnt"]) ** (-cb) for f in feats]
        tot = sum(ws)
        r = rng.random() * tot
        acc = 0.0
        for i, w in enumerate(ws):
            acc += w
            if r <= acc:
                return i
        return len(feats) - 1
    return _sel


def make_paws_weighted_selector(noise: float = 0.25) -> Callable[[Sequence[Dict[str, int]], random.Random], int]:
    def _sel(feats: Sequence[Dict[str, int]], rng: random.Random) -> int:
        zeros = [i for i, f in enumerate(feats) if f["break_cnt"] == 0]
        if zeros:
            best_w = max((feats[i]["clause_weight_gain"], feats[i]["flip_age"]) for i in zeros)
            return rng.choice([i for i in zeros if (feats[i]["clause_weight_gain"], feats[i]["flip_age"]) == best_w])
        if rng.random() < noise:
            return rng.randrange(len(feats))
        best_k = max((f["clause_weight_gain"], -f["break_cnt"], f["flip_age"]) for f in feats)
        return rng.choice([i for i, f in enumerate(feats) if (f["clause_weight_gain"], -f["break_cnt"], f["flip_age"]) == best_k])
    return _sel


KNOWN_SAT_BASELINES: Dict[str, Optional[Callable[[Sequence[Dict[str, int]], random.Random], int]]] = {
    "OFF_NAIVE": None,
    "WALKSAT_SKC": make_walksat_skc_selector(0.35),
    "SCORE_AND_AGE_AB": make_score_and_age_selector(0.30),
    "PROBSAT_CB23": make_probsat_selector(2.3, 0.9),
    "PAWS_WEIGHTED_AB": make_paws_weighted_selector(0.25),
}

SAT_STRONG_BASE_SHA256 = hashlib.sha256(
    (
        inspect.getsource(make_walksat_skc_selector)
        + inspect.getsource(make_score_and_age_selector)
        + inspect.getsource(make_probsat_selector)
        + inspect.getsource(make_paws_weighted_selector)
    ).encode("utf-8")
).hexdigest()


def evaluate_sat_selector(
    instances: Sequence[SATInstance],
    select_var_fn: Optional[Callable[[Sequence[Dict[str, int]], random.Random], int]],
    *,
    wall_limit_sec: float = 0.05,
    max_flips: int = 200000,
    seeds: Sequence[int] = (0, 1, 2),
    codec: Any = None,
    n_boot: int = 300,
) -> Dict[str, Any]:
    """Evaluate a SAT selector with PAR-2 penalized runtime, solve rate, per-family breakdown & task-clustered 95% CIs."""
    per_task_solved: Dict[str, float] = {}
    per_task_par2: Dict[str, float] = {}
    by_fam: Dict[str, List[int]] = {}
    tot_flips = 0
    tot_cpu = 0.0
    tot_insp = 0
    tot_runs = 0
    tot_solved = 0

    for inst in instances:
        t_sol = 0
        t_par2 = 0.0
        for sd in seeds:
            ok, m = sat_naive_base_solver(
                inst,
                max_flips=max_flips,
                wall_limit_sec=wall_limit_sec,
                seed=sd,
                select_var_fn=select_var_fn,
                codec=codec,
            )
            t_sol += int(ok)
            par2 = float(m["wall_sec"]) if ok else (2.0 * wall_limit_sec)
            t_par2 += par2
            tot_flips += int(m["flips_used"])
            tot_cpu += float(m["cpu_sec"])
            tot_insp += int(m["candidate_inspections"])
            tot_runs += 1
            tot_solved += int(ok)
            by_fam.setdefault(inst.family, []).append(int(ok))
        per_task_solved[inst.task_id] = t_sol / len(seeds)
        per_task_par2[inst.task_id] = t_par2 / len(seeds)

    # Task-clustered bootstrap 95% CI over tasks!
    tkeys = sorted(per_task_solved.keys())
    rng = random.Random(20261130)
    b_sols: List[float] = []
    b_par2s: List[float] = []
    for _ in range(n_boot):
        picked = [rng.choice(tkeys) for _ in range(len(tkeys))]
        b_sols.append(sum(per_task_solved[k] for k in picked) / len(picked))
        b_par2s.append(sum(per_task_par2[k] for k in picked) / len(picked))
    b_sols.sort()
    b_par2s.sort()
    lo, hi = max(0, int(0.025 * n_boot)), min(n_boot - 1, int(0.975 * n_boot))

    mean_sol = sum(per_task_solved.values()) / max(1, len(per_task_solved))
    mean_par2 = sum(per_task_par2.values()) / max(1, len(per_task_par2))
    return {
        "n_tasks": len(instances),
        "n_runs": tot_runs,
        "solved_runs": tot_solved,
        "solve_rate": round(mean_sol, 4),
        "solve_rate_ci95": [round(b_sols[lo], 4), round(b_sols[hi], 4)],
        "par2_sec": round(mean_par2, 5),
        "par2_ci95": [round(b_par2s[lo], 5), round(b_par2s[hi], 5)],
        "total_flips": tot_flips,
        "total_cpu_sec": round(tot_cpu, 4),
        "total_inspections": tot_insp,
        "per_family_solve_rate": {fam: round(sum(v) / len(v), 4) for fam, v in sorted(by_fam.items())},
        "per_task_par2": {k: round(v, 5) for k, v in per_task_par2.items()},
    }


def run_p2a_known_sat_saturation(
    val_instances: Sequence[SATInstance],
    *,
    wall_budgets: Sequence[float] = (0.02, 0.05, 0.15),
    seeds: Sequence[int] = (0, 1, 2),
) -> Dict[str, Any]:
    """Run P2A multi-budget saturation benchmark across all known matched-substrate SAT heuristics."""
    out: Dict[str, Any] = {"sat_strong_base_sha256": SAT_STRONG_BASE_SHA256, "by_budget": {}}
    for wb in wall_budgets:
        bkey = f"{wb:.2f}s"
        out["by_budget"][bkey] = {}
        for name, fn in KNOWN_SAT_BASELINES.items():
            out["by_budget"][bkey][name] = evaluate_sat_selector(val_instances, fn, wall_limit_sec=wb, seeds=seeds)
    return out
