"""Sprint 17 P0/P1 — Unified SAT Transition Machinery, Frozen Immutable `SCORE_AND_AGE_AB`, & 5 Residual Hooks.

Design Guarantees:
  1. Single Unified Transition Engine (`_UnifiedSATState` + `step_modular_sat`) used identically by BOTH
     deployed solver runs and P2 counterfactual branching traces (closes Sprint 16 P0 Finding #4).
  2. Immutable Frozen Baseline `SCORE_AND_AGE_AB` (`p = 0.30` matched-noise) protected by two
     verifier-enforced structural invariants:
       - Invariant I1 (Zero-Break Freebie): Whenever any candidate in the selected unsatisfied clause
         has `break_cnt == 0`, selection is strictly restricted to the zero-break subset.
       - Invariant I2 (Authorized Scope): Residual hooks can ONLY act within their typed scope,
         have outputs clamped/type-checked, and fail closed to baseline defaults on invalid outputs.
  3. Five Verifier-Owned Residual Hooks:
       - `tie_break`            (num): scores strictly tied `break_cnt` candidates (default: `flip_age`)
       - `exploration_schedule` (num): sets noise `p in [0.05, 0.75]` on `min_break >= 1` (default: `0.30`)
       - `clause_weight`        (bool): triggers unsat clause-weight bump (default: `stag_steps >= 200`)
       - `restart_policy`       (bool): triggers clean state restart (rate-limited >= 250 steps; default: `False`)
       - `multi_step_escape`    (num): scores 3 clause literals on stagnating (`stag_steps >= 15`)
                                       non-zero-break exploration steps (default: disabled/uniform random)
  4. Exact Determinism: Disabling/removing `C` reproduces frozen `SCORE_AND_AGE_AB` bit-for-bit.
  5. Complete Resource Accounting: wall_sec, cpu_sec, flips_used, candidate_inspections, hook_calls,
     invalid_hook_outputs, restarts, weight_bumps, verify_sec.
"""
from __future__ import annotations

import hashlib
import inspect
import math
import random
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from comp_sprint17_composition.s17_benchmarks import SATInstance, verify_sat_assignment
from comp_sprint17_composition.s17_expression_dsl import (
    CompiledExpression,
    HookSchema,
    compile_dsl_expression,
)

# ---------------------------------------------------------------------------
# Typed Hook Schemas (Verifier-Owned Contracts)
# ---------------------------------------------------------------------------

TIE_BREAK_SCHEMA = HookSchema(
    hook_name="tie_break",
    input_types={
        "break_cnt": "num",
        "make_cnt": "num",
        "net_gain": "num",
        "w_break": "num",
        "w_make": "num",
        "clause_weight_gain": "num",
        "flip_age": "num",
        "flip_count": "num",
        "pos_occ": "num",
        "neg_occ": "num",
        "cur_sat_occ": "num",
        "cur_unsat_occ": "num",
        "second_sat_cnt": "num",
        "is_zero_break": "num",
        "unsat_count": "num",
        "stag_steps": "num",
        "step": "num",
        "clause_w": "num",
    },
    return_type="num",
    output_bounds=(-1e6, 1e6),
    description="Scores tied minimum-break_cnt candidates (higher wins; strictly restricted to tied set).",
)

EXPLORATION_SCHEDULE_SCHEMA = HookSchema(
    hook_name="exploration_schedule",
    input_types={
        "unsat_count": "num",
        "best_unsat": "num",
        "unsat_gap": "num",
        "stag_steps": "num",
        "step": "num",
        "steps_since_restart": "num",
        "restarts": "num",
        "n_vars": "num",
        "n_clauses": "num",
        "min_break": "num",
        "max_break": "num",
        "sum_break": "num",
        "max_make": "num",
        "max_age": "num",
        "min_age": "num",
        "clause_w": "num",
        "max_clause_w": "num",
        "weight_bumps": "num",
        "steps_since_bump": "num",
        "avg_cand_flips": "num",
    },
    return_type="num",
    output_bounds=(0.05, 0.75),
    description="Returns exploration probability p clamped to [0.05, 0.75] on non-zero-break steps.",
)

CLAUSE_WEIGHT_SCHEMA = HookSchema(
    hook_name="clause_weight",
    input_types={
        "unsat_count": "num",
        "best_unsat": "num",
        "unsat_gap": "num",
        "stag_steps": "num",
        "step": "num",
        "steps_since_restart": "num",
        "n_vars": "num",
        "min_break": "num",
        "clause_w": "num",
        "max_clause_w": "num",
        "weight_bumps": "num",
        "steps_since_bump": "num",
        "avg_cand_flips": "num",
    },
    return_type="bool",
    output_bounds=(0.0, 1.0),
    description="Returns True to bump weights of currently unsatisfied clauses (cooldown >= 10 steps, weight cap 64).",
)

RESTART_POLICY_SCHEMA = HookSchema(
    hook_name="restart_policy",
    input_types={
        "unsat_count": "num",
        "best_unsat": "num",
        "unsat_gap": "num",
        "stag_steps": "num",
        "step": "num",
        "steps_since_restart": "num",
        "restarts": "num",
        "n_vars": "num",
        "n_clauses": "num",
        "max_clause_w": "num",
        "weight_bumps": "num",
        "avg_cand_flips": "num",
    },
    return_type="bool",
    output_bounds=(0.0, 1.0),
    description="Checked every 64 steps (min cooldown 250 steps); returns True to trigger clean restart.",
)

MULTI_STEP_ESCAPE_SCHEMA = HookSchema(
    hook_name="multi_step_escape",
    input_types={
        "break_cnt": "num",
        "make_cnt": "num",
        "net_gain": "num",
        "w_break": "num",
        "w_make": "num",
        "clause_weight_gain": "num",
        "flip_age": "num",
        "flip_count": "num",
        "pos_occ": "num",
        "neg_occ": "num",
        "cur_sat_occ": "num",
        "cur_unsat_occ": "num",
        "second_sat_cnt": "num",
        "unsat_count": "num",
        "unsat_gap": "num",
        "stag_steps": "num",
        "step": "num",
        "clause_w": "num",
    },
    return_type="num",
    output_bounds=(-1e6, 1e6),
    description="Scores the 3 clause literals on stagnating (stag_steps >= 15) non-zero-break exploration steps.",
)

HOOK_SCHEMAS: Dict[str, HookSchema] = {
    "tie_break": TIE_BREAK_SCHEMA,
    "exploration_schedule": EXPLORATION_SCHEDULE_SCHEMA,
    "clause_weight": CLAUSE_WEIGHT_SCHEMA,
    "restart_policy": RESTART_POLICY_SCHEMA,
    "multi_step_escape": MULTI_STEP_ESCAPE_SCHEMA,
}

BASELINE_NOOP_EXPRESSIONS: Dict[str, str] = {
    "tie_break": "flip_age",
    "exploration_schedule": "0.30",
    "clause_weight": "stag_steps >= 200",
    "restart_policy": "False",
}

MAX_CLAUSE_WEIGHT = 64
CLAUSE_WEIGHT_COOLDOWN = 10
RESTART_CHECK_INTERVAL = 64
RESTART_MIN_COOLDOWN = 250
ESCAPE_MIN_STAG_STEPS = 15
DEFAULT_BASE_NOISE = 0.30


# ---------------------------------------------------------------------------
# Unified Fast Deterministic SAT State (O(1) Unsat List + O(1) Telemetry)
# ---------------------------------------------------------------------------

class _UnifiedSATState:
    """Single canonical SAT local-search state shared by deployed solver and P2 observatory."""

    __slots__ = (
        "inst",
        "assign",
        "n_vars",
        "n_clauses",
        "pos_occ",
        "neg_occ",
        "sat_cnt",
        "clause_weight",
        "unsat_list",
        "unsat_pos",
        "last_flip_step",
        "flip_count",
        "step",
        "best_unsat",
        "stag_steps",
        "steps_since_restart",
        "restarts",
        "weight_bumps",
        "steps_since_bump",
        "max_clause_w",
    )

    def __init__(self, inst: SATInstance, assign: Sequence[int]) -> None:
        self.inst = inst
        self.assign = list(assign)
        self.n_vars = inst.n_vars
        self.n_clauses = len(inst.clauses)
        self.pos_occ: List[List[int]] = [[] for _ in range(self.n_vars + 1)]
        self.neg_occ: List[List[int]] = [[] for _ in range(self.n_vars + 1)]
        self.sat_cnt: List[int] = [0] * self.n_clauses
        self.clause_weight: List[int] = [1] * self.n_clauses
        self.unsat_list: List[int] = []
        self.unsat_pos: List[int] = [-1] * self.n_clauses
        self.last_flip_step: List[int] = [0] * (self.n_vars + 1)
        self.flip_count: List[int] = [0] * (self.n_vars + 1)
        self.step: int = 0
        self.restarts: int = 0
        self.weight_bumps: int = 0
        self.steps_since_bump: int = 0
        self.steps_since_restart: int = 0
        self.max_clause_w: int = 1

        for ci, (a, b, c) in enumerate(inst.clauses):
            cnt = 0
            for lit in (a, b, c):
                v = abs(lit)
                if lit > 0:
                    self.pos_occ[v].append(ci)
                    if self.assign[v] == 1:
                        cnt += 1
                else:
                    self.neg_occ[v].append(ci)
                    if self.assign[v] == 0:
                        cnt += 1
            self.sat_cnt[ci] = cnt
            if cnt == 0:
                self.unsat_pos[ci] = len(self.unsat_list)
                self.unsat_list.append(ci)

        self.best_unsat: int = len(self.unsat_list)
        self.stag_steps: int = 0

    def clone(self) -> "_UnifiedSATState":
        c = _UnifiedSATState.__new__(_UnifiedSATState)
        c.inst = self.inst
        c.assign = list(self.assign)
        c.n_vars = self.n_vars
        c.n_clauses = self.n_clauses
        c.pos_occ = self.pos_occ
        c.neg_occ = self.neg_occ
        c.sat_cnt = list(self.sat_cnt)
        c.clause_weight = list(self.clause_weight)
        c.unsat_list = list(self.unsat_list)
        c.unsat_pos = list(self.unsat_pos)
        c.last_flip_step = list(self.last_flip_step)
        c.flip_count = list(self.flip_count)
        c.step = self.step
        c.best_unsat = self.best_unsat
        c.stag_steps = self.stag_steps
        c.steps_since_restart = self.steps_since_restart
        c.restarts = self.restarts
        c.weight_bumps = self.weight_bumps
        c.steps_since_bump = self.steps_since_bump
        c.max_clause_w = self.max_clause_w
        return c

    def _add_unsat(self, ci: int) -> None:
        if self.unsat_pos[ci] == -1:
            self.unsat_pos[ci] = len(self.unsat_list)
            self.unsat_list.append(ci)

    def _remove_unsat(self, ci: int) -> None:
        pos = self.unsat_pos[ci]
        if pos != -1:
            last = self.unsat_list.pop()
            if pos < len(self.unsat_list):
                self.unsat_list[pos] = last
                self.unsat_pos[last] = pos
            self.unsat_pos[ci] = -1

    def flip(self, var: int) -> None:
        self.step += 1
        self.steps_since_restart += 1
        self.steps_since_bump += 1
        cur = self.assign[var]
        dec_list = self.pos_occ[var] if cur == 1 else self.neg_occ[var]
        inc_list = self.neg_occ[var] if cur == 1 else self.pos_occ[var]
        sat_cnt = self.sat_cnt
        for ci in dec_list:
            nv = sat_cnt[ci] - 1
            sat_cnt[ci] = nv
            if nv == 0:
                self._add_unsat(ci)
        for ci in inc_list:
            nv = sat_cnt[ci]
            if nv == 0:
                self._remove_unsat(ci)
            sat_cnt[ci] = nv + 1
        self.assign[var] = 1 - cur
        self.last_flip_step[var] = self.step
        self.flip_count[var] += 1

        cur_u = len(self.unsat_list)
        if cur_u < self.best_unsat:
            self.best_unsat = cur_u
            self.stag_steps = 0
        else:
            self.stag_steps += 1

    def bump_unsat_weights(self) -> None:
        cw = self.clause_weight
        mw = self.max_clause_w
        for ci in self.unsat_list:
            nw = cw[ci] + 1
            if nw > MAX_CLAUSE_WEIGHT:
                nw = MAX_CLAUSE_WEIGHT
            cw[ci] = nw
            if nw > mw:
                mw = nw
        self.max_clause_w = mw
        self.weight_bumps += 1
        self.steps_since_bump = 0
        self.stag_steps = 0

    def restart(self, rng: random.Random) -> None:
        """Clean re-randomization preserving step counter & static incidence lists."""
        self.restarts += 1
        self.steps_since_restart = 0
        self.stag_steps = 0
        self.steps_since_bump = 0
        self.clause_weight = [1] * self.n_clauses
        self.max_clause_w = 1
        self.unsat_list.clear()
        self.unsat_pos = [-1] * self.n_clauses
        for v in range(1, self.n_vars + 1):
            self.assign[v] = rng.randrange(2)
            self.last_flip_step[v] = self.step
        for ci, (a, b, c) in enumerate(self.inst.clauses):
            cnt = 0
            for lit in (a, b, c):
                v = abs(lit)
                if (lit > 0 and self.assign[v] == 1) or (lit < 0 and self.assign[v] == 0):
                    cnt += 1
            self.sat_cnt[ci] = cnt
            if cnt == 0:
                self.unsat_pos[ci] = len(self.unsat_list)
                self.unsat_list.append(ci)
        self.best_unsat = len(self.unsat_list)

    def fast_break_and_age(self, var: int) -> Tuple[int, int]:
        cur = self.assign[var]
        cur_sat = self.pos_occ[var] if cur == 1 else self.neg_occ[var]
        sat_cnt = self.sat_cnt
        brk = 0
        for ci in cur_sat:
            if sat_cnt[ci] == 1:
                brk += 1
        return brk, self.step - self.last_flip_step[var]

    def fast_weight_gain(self, var: int) -> float:
        cur = self.assign[var]
        if cur == 1:
            cur_sat = self.pos_occ[var]
            cur_unsat = self.neg_occ[var]
        else:
            cur_sat = self.neg_occ[var]
            cur_unsat = self.pos_occ[var]
        sat_cnt = self.sat_cnt
        cw = self.clause_weight
        gain = 0
        for ci in cur_unsat:
            if sat_cnt[ci] == 0:
                gain += cw[ci]
        for ci in cur_sat:
            if sat_cnt[ci] == 1:
                gain -= cw[ci]
        return float(gain)

    def fast_make_cnt(self, var: int) -> float:
        cur = self.assign[var]
        cur_unsat = self.neg_occ[var] if cur == 1 else self.pos_occ[var]
        sat_cnt = self.sat_cnt
        mk = 0
        for ci in cur_unsat:
            if sat_cnt[ci] == 0:
                mk += 1
        return float(mk)

    def full_candidate_features(self, var: int, ci_selected: int, *, include_second: bool = True) -> Dict[str, float]:
        cur = self.assign[var]
        pos_l = self.pos_occ[var]
        neg_l = self.neg_occ[var]
        cur_sat = pos_l if cur == 1 else neg_l
        cur_unsat = neg_l if cur == 1 else pos_l
        sat_cnt = self.sat_cnt
        cw = self.clause_weight

        brk = 0
        mk = 0
        w_brk = 0
        w_mk = 0
        sec = 0
        for ci in cur_sat:
            sc = sat_cnt[ci]
            if sc == 1:
                brk += 1
                w_brk += cw[ci]
            elif include_second and sc == 2:
                sec += 1
        for ci in cur_unsat:
            if sat_cnt[ci] == 0:
                mk += 1
                w_mk += cw[ci]

        return {
            "break_cnt": float(brk),
            "make_cnt": float(mk),
            "net_gain": float(mk - brk),
            "w_break": float(w_brk),
            "w_make": float(w_mk),
            "clause_weight_gain": float(w_mk - w_brk),
            "flip_age": float(self.step - self.last_flip_step[var]),
            "flip_count": float(self.flip_count[var]),
            "pos_occ": float(len(pos_l)),
            "neg_occ": float(len(neg_l)),
            "cur_sat_occ": float(len(cur_sat)),
            "cur_unsat_occ": float(len(cur_unsat)),
            "second_sat_cnt": float(sec),
            "is_zero_break": 1.0 if brk == 0 else 0.0,
            "unsat_count": float(len(self.unsat_list)),
            "unsat_gap": float(len(self.unsat_list) - self.best_unsat),
            "stag_steps": float(self.stag_steps),
            "step": float(self.step),
            "clause_w": float(cw[ci_selected]),
        }

    def state_features(
        self,
        ci_selected: int,
        c_vars: Tuple[int, int, int],
        breaks: Tuple[int, int, int],
        ages: Tuple[int, int, int],
        max_make: Optional[int] = None,
    ) -> Dict[str, float]:
        if max_make is None:
            mm = 0
            sat_cnt = self.sat_cnt
            for v in c_vars:
                cur_u = self.neg_occ[v] if self.assign[v] == 1 else self.pos_occ[v]
                mk = 0
                for ci in cur_u:
                    if sat_cnt[ci] == 0:
                        mk += 1
                if mk > mm:
                    mm = mk
            max_make = mm
        fc = self.flip_count
        return {
            "unsat_count": float(len(self.unsat_list)),
            "best_unsat": float(self.best_unsat),
            "unsat_gap": float(len(self.unsat_list) - self.best_unsat),
            "stag_steps": float(self.stag_steps),
            "step": float(self.step),
            "steps_since_restart": float(self.steps_since_restart),
            "restarts": float(self.restarts),
            "n_vars": float(self.n_vars),
            "n_clauses": float(self.n_clauses),
            "min_break": float(min(breaks)),
            "max_break": float(max(breaks)),
            "sum_break": float(breaks[0] + breaks[1] + breaks[2]),
            "max_make": float(max_make),
            "max_age": float(max(ages)),
            "min_age": float(min(ages)),
            "clause_w": float(self.clause_weight[ci_selected]),
            "max_clause_w": float(self.max_clause_w),
            "weight_bumps": float(self.weight_bumps),
            "steps_since_bump": float(self.steps_since_bump),
            "avg_cand_flips": float(fc[c_vars[0]] + fc[c_vars[1]] + fc[c_vars[2]]) / 3.0,
        }


# ---------------------------------------------------------------------------
# Residual Hook Bundle & Safe Verifier Dispatch
# ---------------------------------------------------------------------------

HookFn = Callable[[Mapping[str, float]], Any]
SlotFn = Callable[[Sequence[float]], Any]

_STATE_SLOT_GETTERS: Dict[str, Callable[[_UnifiedSATState, int, Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int]], float]] = {
    "unsat_count": lambda st, ci, cv, br, ag: float(len(st.unsat_list)),
    "best_unsat": lambda st, ci, cv, br, ag: float(st.best_unsat),
    "unsat_gap": lambda st, ci, cv, br, ag: float(len(st.unsat_list) - st.best_unsat),
    "stag_steps": lambda st, ci, cv, br, ag: float(st.stag_steps),
    "step": lambda st, ci, cv, br, ag: float(st.step),
    "steps_since_restart": lambda st, ci, cv, br, ag: float(st.steps_since_restart),
    "restarts": lambda st, ci, cv, br, ag: float(st.restarts),
    "n_vars": lambda st, ci, cv, br, ag: float(st.n_vars),
    "n_clauses": lambda st, ci, cv, br, ag: float(st.n_clauses),
    "min_break": lambda st, ci, cv, br, ag: float(min(br)),
    "max_break": lambda st, ci, cv, br, ag: float(max(br)),
    "sum_break": lambda st, ci, cv, br, ag: float(br[0] + br[1] + br[2]),
    "max_make": lambda st, ci, cv, br, ag: max(st.fast_make_cnt(cv[0]), st.fast_make_cnt(cv[1]), st.fast_make_cnt(cv[2])),
    "max_age": lambda st, ci, cv, br, ag: float(max(ag)),
    "min_age": lambda st, ci, cv, br, ag: float(min(ag)),
    "clause_w": lambda st, ci, cv, br, ag: float(st.clause_weight[ci]),
    "max_clause_w": lambda st, ci, cv, br, ag: float(st.max_clause_w),
    "weight_bumps": lambda st, ci, cv, br, ag: float(st.weight_bumps),
    "steps_since_bump": lambda st, ci, cv, br, ag: float(st.steps_since_bump),
    "avg_cand_flips": lambda st, ci, cv, br, ag: float(st.flip_count[cv[0]] + st.flip_count[cv[1]] + st.flip_count[cv[2]]) / 3.0,
}

_CAND_SLOT_GETTERS: Dict[str, Callable[[_UnifiedSATState, int, int, int, int], float]] = {
    "break_cnt": lambda st, v, ci, brk, age: float(brk),
    "make_cnt": lambda st, v, ci, brk, age: st.fast_make_cnt(v),
    "net_gain": lambda st, v, ci, brk, age: st.fast_make_cnt(v) - float(brk),
    "clause_weight_gain": lambda st, v, ci, brk, age: st.fast_weight_gain(v),
    "flip_age": lambda st, v, ci, brk, age: float(age),
    "flip_count": lambda st, v, ci, brk, age: float(st.flip_count[v]),
    "pos_occ": lambda st, v, ci, brk, age: float(len(st.pos_occ[v])),
    "neg_occ": lambda st, v, ci, brk, age: float(len(st.neg_occ[v])),
    "cur_sat_occ": lambda st, v, ci, brk, age: float(len(st.pos_occ[v] if st.assign[v] == 1 else st.neg_occ[v])),
    "cur_unsat_occ": lambda st, v, ci, brk, age: float(len(st.neg_occ[v] if st.assign[v] == 1 else st.pos_occ[v])),
    "is_zero_break": lambda st, v, ci, brk, age: 1.0 if brk == 0 else 0.0,
    "unsat_count": lambda st, v, ci, brk, age: float(len(st.unsat_list)),
    "unsat_gap": lambda st, v, ci, brk, age: float(len(st.unsat_list) - st.best_unsat),
    "stag_steps": lambda st, v, ci, brk, age: float(st.stag_steps),
    "step": lambda st, v, ci, brk, age: float(st.step),
    "clause_w": lambda st, v, ci, brk, age: float(st.clause_weight[ci]),
}


@dataclass(frozen=True)
class ResidualHookBundle:
    """Verifier-owned container of optional residual hooks layered onto immutable SCORE_AND_AGE_AB."""

    base_noise: float = DEFAULT_BASE_NOISE
    tie_break: Optional[HookFn] = None
    exploration_schedule: Optional[HookFn] = None
    clause_weight: Optional[HookFn] = None
    restart_policy: Optional[HookFn] = None
    multi_step_escape: Optional[HookFn] = None
    # Static zero-allocation slot-compiled hooks (populated by verifier from CompiledExpression)
    tie_slot_fn: Optional[SlotFn] = None
    tie_slot_getters: Optional[Tuple[Callable[..., float], ...]] = None
    exp_slot_fn: Optional[SlotFn] = None
    exp_slot_getters: Optional[Tuple[Callable[..., float], ...]] = None
    cw_slot_fn: Optional[SlotFn] = None
    cw_slot_getters: Optional[Tuple[Callable[..., float], ...]] = None
    rst_slot_fn: Optional[SlotFn] = None
    rst_slot_getters: Optional[Tuple[Callable[..., float], ...]] = None
    esc_slot_fn: Optional[SlotFn] = None
    esc_slot_getters: Optional[Tuple[Callable[..., float], ...]] = None
    need_second_sat: bool = True
    need_full_cand_for_tie: bool = True
    hook_digests: Dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_dsl_expressions(
        cls,
        exprs: Mapping[str, Optional[str]],
        *,
        base_noise: float = DEFAULT_BASE_NOISE,
    ) -> "ResidualHookBundle":
        compiled: Dict[str, CompiledExpression] = {}
        for hname, src in exprs.items():
            if src is None:
                continue
            if hname not in HOOK_SCHEMAS:
                raise ValueError(f"Unknown residual hook: {hname!r}")
            compiled[hname] = compile_dsl_expression(src, HOOK_SCHEMAS[hname])
        return cls.from_compiled(compiled, base_noise=base_noise)

    @classmethod
    def from_compiled(
        cls,
        compiled: Mapping[str, Optional[CompiledExpression]],
        *,
        base_noise: float = DEFAULT_BASE_NOISE,
    ) -> "ResidualHookBundle":
        fns: Dict[str, Optional[HookFn]] = {k: None for k in HOOK_SCHEMAS}
        slot_fns: Dict[str, Optional[SlotFn]] = {k: None for k in HOOK_SCHEMAS}
        slot_getters: Dict[str, Optional[Tuple[Callable[..., float], ...]]] = {k: None for k in HOOK_SCHEMAS}
        digests: Dict[str, str] = {}
        need_sec = False
        need_full_tie = False
        for hname, cexpr in compiled.items():
            if cexpr is None:
                continue
            if hname not in HOOK_SCHEMAS:
                raise ValueError(f"Unknown residual hook: {hname!r}")
            if cexpr.hook_name != hname:
                raise ValueError(f"Compiled expression hook mismatch: {cexpr.hook_name!r} != {hname!r}")
            fns[hname] = cexpr.evaluate
            digests[hname] = cexpr.expr_sha256
            if "second_sat_cnt" in cexpr.used_vars:
                need_sec = True
            if hname == "tie_break" and any(v not in ("break_cnt", "flip_age", "is_zero_break") for v in cexpr.used_vars):
                need_full_tie = True
            # Bind zero-allocation slot getters if all used vars have fast slot extractors
            if hname in ("exploration_schedule", "clause_weight", "restart_policy"):
                if all(v in _STATE_SLOT_GETTERS for v in cexpr.used_vars):
                    slot_fns[hname] = cexpr.evaluate_slots
                    slot_getters[hname] = tuple(_STATE_SLOT_GETTERS[v] for v in cexpr.used_vars)
            elif hname in ("tie_break", "multi_step_escape"):
                if all(v in _CAND_SLOT_GETTERS for v in cexpr.used_vars):
                    slot_fns[hname] = cexpr.evaluate_slots
                    slot_getters[hname] = tuple(_CAND_SLOT_GETTERS[v] for v in cexpr.used_vars)
        return cls(
            base_noise=base_noise,
            tie_break=fns["tie_break"],
            exploration_schedule=fns["exploration_schedule"],
            clause_weight=fns["clause_weight"],
            restart_policy=fns["restart_policy"],
            multi_step_escape=fns["multi_step_escape"],
            tie_slot_fn=slot_fns["tie_break"],
            tie_slot_getters=slot_getters["tie_break"],
            exp_slot_fn=slot_fns["exploration_schedule"],
            exp_slot_getters=slot_getters["exploration_schedule"],
            cw_slot_fn=slot_fns["clause_weight"],
            cw_slot_getters=slot_getters["clause_weight"],
            rst_slot_fn=slot_fns["restart_policy"],
            rst_slot_getters=slot_getters["restart_policy"],
            esc_slot_fn=slot_fns["multi_step_escape"],
            esc_slot_getters=slot_getters["multi_step_escape"],
            need_second_sat=need_sec,
            need_full_cand_for_tie=need_full_tie,
            hook_digests=digests,
        )

    @classmethod
    def noop_bundle(cls, *, base_noise: float = DEFAULT_BASE_NOISE) -> "ResidualHookBundle":
        """Runs full modular hook dispatch using exact baseline default expressions (measures overhead)."""
        exprs = dict(BASELINE_NOOP_EXPRESSIONS)
        exprs["exploration_schedule"] = f"{base_noise:.4g}"
        return cls.from_dsl_expressions(exprs, base_noise=base_noise)


def _safe_eval_num(
    fn: HookFn,
    env: Mapping[str, float],
    lo: float,
    hi: float,
    default: float,
    counters: Dict[str, int],
) -> float:
    counters["hook_calls"] += 1
    try:
        raw = fn(env)
    except Exception:
        counters["invalid_hook_outputs"] += 1
        return default
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        counters["invalid_hook_outputs"] += 1
        return default
    val = float(raw)
    if not math.isfinite(val):
        counters["invalid_hook_outputs"] += 1
        return default
    if val < lo:
        counters["clamped_hook_outputs"] += 1
        return lo
    if val > hi:
        counters["clamped_hook_outputs"] += 1
        return hi
    return val


def _safe_eval_bool(
    fn: HookFn,
    env: Mapping[str, float],
    default: bool,
    counters: Dict[str, int],
) -> bool:
    counters["hook_calls"] += 1
    try:
        raw = fn(env)
    except Exception:
        counters["invalid_hook_outputs"] += 1
        return default
    if type(raw) is not bool:
        counters["invalid_hook_outputs"] += 1
        return default
    return raw


# ---------------------------------------------------------------------------
# Single-Step Unified Transition Function (Used by BOTH Solver & Observatory!)
# ---------------------------------------------------------------------------

def step_modular_sat(
    st: _UnifiedSATState,
    rng: random.Random,
    hooks: Optional[ResidualHookBundle],
    counters: Dict[str, int],
) -> int:
    """Execute one unified transition step of frozen `SCORE_AND_AGE_AB` + optional verifier-owned hooks.

    Returns the flipped variable ID (1..n_vars).
    """
    # Optional restart policy check (rate-limited every 64 steps and >= 250 steps since last restart)
    if (
        hooks is not None
        and hooks.restart_policy is not None
        and st.step > 0
        and (st.step & (RESTART_CHECK_INTERVAL - 1)) == 0
        and st.steps_since_restart >= RESTART_MIN_COOLDOWN
    ):
        ci_peek = st.unsat_list[0]
        a0, b0, c0 = st.inst.clauses[ci_peek]
        cv_peek = (abs(a0), abs(b0), abs(c0))
        env_r = {
            "unsat_count": float(len(st.unsat_list)),
            "best_unsat": float(st.best_unsat),
            "unsat_gap": float(len(st.unsat_list) - st.best_unsat),
            "stag_steps": float(st.stag_steps),
            "step": float(st.step),
            "steps_since_restart": float(st.steps_since_restart),
            "restarts": float(st.restarts),
            "n_vars": float(st.n_vars),
            "n_clauses": float(st.n_clauses),
            "max_clause_w": float(st.max_clause_w),
            "weight_bumps": float(st.weight_bumps),
            "avg_cand_flips": float(st.flip_count[cv_peek[0]] + st.flip_count[cv_peek[1]] + st.flip_count[cv_peek[2]]) / 3.0,
        }
        if _safe_eval_bool(hooks.restart_policy, env_r, False, counters):
            st.restart(rng)
            if not st.unsat_list:
                return 0

    ci = st.unsat_list[rng.randrange(len(st.unsat_list))]
    a, b, c = st.inst.clauses[ci]
    c_vars = (abs(a), abs(b), abs(c))
    b0, a0 = st.fast_break_and_age(c_vars[0])
    b1, a1 = st.fast_break_and_age(c_vars[1])
    b2, a2 = st.fast_break_and_age(c_vars[2])
    breaks = (b0, b1, b2)
    ages = (a0, a1, a2)
    counters["candidate_inspections"] += 3

    base_noise = hooks.base_noise if hooks is not None else DEFAULT_BASE_NOISE

    # -----------------------------------------------------------------------
    # PROTECTED INVARIANT I1: Zero-Break Freebie MUST be taken whenever available!
    # -----------------------------------------------------------------------
    zeros = [i for i in (0, 1, 2) if breaks[i] == 0]
    if zeros:
        if len(zeros) == 1:
            pick = zeros[0]
        elif hooks is None or hooks.tie_break is None:
            best_age = max(ages[i] for i in zeros)
            best_z = [i for i in zeros if ages[i] == best_age]
            pick = best_z[0] if len(best_z) == 1 else rng.choice(best_z)
        else:
            scores = []
            if hooks.tie_slot_fn is not None and hooks.tie_slot_getters is not None:
                gs = hooks.tie_slot_getters
                sfn = hooks.tie_slot_fn
                for i in zeros:
                    v = c_vars[i]
                    ag = ages[i]
                    slots = [g(st, v, ci, 0, ag) for g in gs]
                    sc = _safe_eval_num(sfn, slots, -1e6, 1e6, float(ag), counters)  # type: ignore[arg-type]
                    scores.append(sc)
            else:
                for i in zeros:
                    if hooks.need_full_cand_for_tie:
                        env = st.full_candidate_features(c_vars[i], ci, include_second=hooks.need_second_sat)
                    else:
                        env = {
                            "break_cnt": 0.0,
                            "flip_age": float(ages[i]),
                            "is_zero_break": 1.0,
                        }
                    sc = _safe_eval_num(hooks.tie_break, env, -1e6, 1e6, float(ages[i]), counters)
                    scores.append(sc)
            best_sc = max(scores)
            best_z = [zeros[k] for k, sc in enumerate(scores) if sc == best_sc]
            pick = best_z[0] if len(best_z) == 1 else rng.choice(best_z)
    else:
        # Non-zero-break step (`min_break >= 1`)
        if hooks is not None and hooks.exploration_schedule is not None:
            if hooks.exp_slot_fn is not None and hooks.exp_slot_getters is not None:
                slots = [g(st, ci, c_vars, breaks, ages) for g in hooks.exp_slot_getters]
                p_exp = _safe_eval_num(hooks.exp_slot_fn, slots, 0.05, 0.75, base_noise, counters)  # type: ignore[arg-type]
            else:
                st_env = st.state_features(ci, c_vars, breaks, ages)
                p_exp = _safe_eval_num(hooks.exploration_schedule, st_env, 0.05, 0.75, base_noise, counters)
        else:
            p_exp = base_noise

        if rng.random() < p_exp:
            # Exploration branch: optional bounded multi-step escape hook ONLY when stagnating
            if (
                hooks is not None
                and hooks.multi_step_escape is not None
                and st.stag_steps >= ESCAPE_MIN_STAG_STEPS
            ):
                scores = []
                if hooks.esc_slot_fn is not None and hooks.esc_slot_getters is not None:
                    gs = hooks.esc_slot_getters
                    sfn = hooks.esc_slot_fn
                    for i in (0, 1, 2):
                        v = c_vars[i]
                        slots = [g(st, v, ci, breaks[i], ages[i]) for g in gs]
                        sc = _safe_eval_num(sfn, slots, -1e6, 1e6, 0.0, counters)  # type: ignore[arg-type]
                        scores.append(sc)
                else:
                    for i in (0, 1, 2):
                        env = st.full_candidate_features(c_vars[i], ci, include_second=hooks.need_second_sat)
                        sc = _safe_eval_num(hooks.multi_step_escape, env, -1e6, 1e6, 0.0, counters)
                        scores.append(sc)
                best_sc = max(scores)
                best_e = [i for i, sc in enumerate(scores) if sc == best_sc]
                pick = best_e[0] if len(best_e) == 1 else rng.choice(best_e)
            else:
                pick = rng.randrange(3)
        else:
            # PROTECTED INVARIANT I2: Greedy branch strictly restricts to min break_cnt!
            mb = min(breaks)
            mins = [i for i in (0, 1, 2) if breaks[i] == mb]
            if len(mins) == 1:
                pick = mins[0]
            elif hooks is None or hooks.tie_break is None:
                best_age = max(ages[i] for i in mins)
                best_m = [i for i in mins if ages[i] == best_age]
                pick = best_m[0] if len(best_m) == 1 else rng.choice(best_m)
            else:
                scores = []
                if hooks.tie_slot_fn is not None and hooks.tie_slot_getters is not None:
                    gs = hooks.tie_slot_getters
                    sfn = hooks.tie_slot_fn
                    for i in mins:
                        v = c_vars[i]
                        ag = ages[i]
                        slots = [g(st, v, ci, breaks[i], ag) for g in gs]
                        sc = _safe_eval_num(sfn, slots, -1e6, 1e6, float(ag), counters)  # type: ignore[arg-type]
                        scores.append(sc)
                else:
                    for i in mins:
                        if hooks.need_full_cand_for_tie:
                            env = st.full_candidate_features(c_vars[i], ci, include_second=hooks.need_second_sat)
                        else:
                            env = {
                                "break_cnt": float(breaks[i]),
                                "flip_age": float(ages[i]),
                                "is_zero_break": 0.0,
                            }
                        sc = _safe_eval_num(hooks.tie_break, env, -1e6, 1e6, float(ages[i]), counters)
                        scores.append(sc)
                best_sc = max(scores)
                best_m = [mins[k] for k, sc in enumerate(scores) if sc == best_sc]
                pick = best_m[0] if len(best_m) == 1 else rng.choice(best_m)

    chosen_var = c_vars[pick]
    st.flip(chosen_var)

    # Clause-weight schedule (unified between deployed solver and observatory)
    if st.unsat_list:
        if hooks is None or hooks.clause_weight is None:
            if st.stag_steps >= 200:
                st.bump_unsat_weights()
        elif st.steps_since_bump >= CLAUSE_WEIGHT_COOLDOWN and st.stag_steps >= CLAUSE_WEIGHT_COOLDOWN:
            env_w = {
                "unsat_count": float(len(st.unsat_list)),
                "best_unsat": float(st.best_unsat),
                "unsat_gap": float(len(st.unsat_list) - st.best_unsat),
                "stag_steps": float(st.stag_steps),
                "step": float(st.step),
                "steps_since_restart": float(st.steps_since_restart),
                "n_vars": float(st.n_vars),
                "min_break": float(min(breaks)),
                "clause_w": float(st.clause_weight[ci]),
                "max_clause_w": float(st.max_clause_w),
                "weight_bumps": float(st.weight_bumps),
                "steps_since_bump": float(st.steps_since_bump),
                "avg_cand_flips": float(st.flip_count[c_vars[0]] + st.flip_count[c_vars[1]] + st.flip_count[c_vars[2]]) / 3.0,
            }
            if _safe_eval_bool(hooks.clause_weight, env_w, st.stag_steps >= 200, counters):
                st.bump_unsat_weights()

    return chosen_var


def init_unified_state(inst: SATInstance, seed: int) -> Tuple[_UnifiedSATState, random.Random]:
    rng = random.Random(seed * 1000003 + inst.n_vars * 97 + len(inst.clauses))
    init_a = [0] + [rng.randrange(2) for _ in range(inst.n_vars)]
    return _UnifiedSATState(inst, init_a), rng


def run_modular_sat_solver(
    inst: SATInstance,
    *,
    hooks: Optional[ResidualHookBundle] = None,
    max_flips: int = 200000,
    wall_limit_sec: Optional[float] = None,
    seed: int = 0,
    record_trajectory: bool = False,
) -> Tuple[bool, Dict[str, Any]]:
    """Run frozen `SCORE_AND_AGE_AB` with optional verifier-owned residual hooks."""
    t0 = time.perf_counter()
    c0 = time.process_time()
    deadline = (t0 + wall_limit_sec) if wall_limit_sec is not None else None

    st, rng = init_unified_state(inst, seed)
    counters = {
        "candidate_inspections": 0,
        "hook_calls": 0,
        "invalid_hook_outputs": 0,
        "clamped_hook_outputs": 0,
    }
    traj: Optional[List[int]] = [] if record_trajectory else None

    for step in range(max_flips):
        if not st.unsat_list:
            break
        if deadline is not None and (step & 31) == 0 and time.perf_counter() >= deadline:
            break
        flipped = step_modular_sat(st, rng, hooks, counters)
        if traj is not None:
            traj.append(flipped)

    tv0 = time.perf_counter()
    solved = (len(st.unsat_list) == 0) and verify_sat_assignment(inst, st.assign)
    verify_sec = time.perf_counter() - tv0
    wall_sec = time.perf_counter() - t0
    cpu_sec = time.process_time() - c0

    out: Dict[str, Any] = {
        "harness_seal_sha256": S17_HARNESS_SEAL_SHA256,
        "solved": solved,
        "best_unsat": st.best_unsat,
        "final_unsat": len(st.unsat_list),
        "flips_used": st.step,
        "candidate_inspections": counters["candidate_inspections"],
        "hook_calls": counters["hook_calls"],
        "invalid_hook_outputs": counters["invalid_hook_outputs"],
        "clamped_hook_outputs": counters["clamped_hook_outputs"],
        "restarts": st.restarts,
        "weight_bumps": st.weight_bumps,
        "wall_sec": round(wall_sec, 6),
        "cpu_sec": round(cpu_sec, 6),
        "verify_sec": round(verify_sec, 6),
    }
    if traj is not None:
        out["trajectory"] = traj
        out["final_assign"] = tuple(st.assign)
    return solved, out


# ---------------------------------------------------------------------------
# Matched-Code Known SAT Baselines on the EXACT Same Unified `_UnifiedSATState`
# ---------------------------------------------------------------------------

def run_matched_baseline_solver(
    inst: SATInstance,
    baseline_name: str,
    *,
    noise: float = DEFAULT_BASE_NOISE,
    max_flips: int = 200000,
    wall_limit_sec: Optional[float] = None,
    seed: int = 0,
) -> Tuple[bool, Dict[str, Any]]:
    """Run matched-substrate SAT baselines on the exact same `_UnifiedSATState` for apples-to-apples ablation."""
    if baseline_name == "SCORE_AND_AGE_AB":
        return run_modular_sat_solver(
            inst,
            hooks=ResidualHookBundle(base_noise=noise),
            max_flips=max_flips,
            wall_limit_sec=wall_limit_sec,
            seed=seed,
        )

    t0 = time.perf_counter()
    c0 = time.process_time()
    deadline = (t0 + wall_limit_sec) if wall_limit_sec is not None else None
    st, rng = init_unified_state(inst, seed)
    inspections = 0

    for step in range(max_flips):
        if not st.unsat_list:
            break
        if deadline is not None and (step & 31) == 0 and time.perf_counter() >= deadline:
            break
        ci = st.unsat_list[rng.randrange(len(st.unsat_list))]
        a, b, c = st.inst.clauses[ci]
        c_vars = (abs(a), abs(b), abs(c))

        if baseline_name == "OFF_NAIVE":
            pick = rng.randrange(3)
        elif baseline_name == "WALKSAT_SKC":
            b0, _ = st.fast_break_and_age(c_vars[0])
            b1, _ = st.fast_break_and_age(c_vars[1])
            b2, _ = st.fast_break_and_age(c_vars[2])
            breaks = (b0, b1, b2)
            inspections += 3
            zeros = [i for i in (0, 1, 2) if breaks[i] == 0]
            if zeros:
                pick = zeros[0] if len(zeros) == 1 else rng.choice(zeros)
            elif rng.random() < noise:
                pick = rng.randrange(3)
            else:
                mb = min(breaks)
                mins = [i for i in (0, 1, 2) if breaks[i] == mb]
                pick = mins[0] if len(mins) == 1 else rng.choice(mins)
        elif baseline_name == "AGE_ONLY_B":
            ages = (
                st.step - st.last_flip_step[c_vars[0]],
                st.step - st.last_flip_step[c_vars[1]],
                st.step - st.last_flip_step[c_vars[2]],
            )
            inspections += 3
            if rng.random() < noise:
                pick = rng.randrange(3)
            else:
                ma = max(ages)
                best = [i for i in (0, 1, 2) if ages[i] == ma]
                pick = best[0] if len(best) == 1 else rng.choice(best)
        elif baseline_name == "PROBSAT_CB23":
            b0, _ = st.fast_break_and_age(c_vars[0])
            b1, _ = st.fast_break_and_age(c_vars[1])
            b2, _ = st.fast_break_and_age(c_vars[2])
            inspections += 3
            w0 = (0.9 + b0) ** (-2.3)
            w1 = (0.9 + b1) ** (-2.3)
            w2 = (0.9 + b2) ** (-2.3)
            r = rng.random() * (w0 + w1 + w2)
            pick = 0 if r <= w0 else (1 if r <= w0 + w1 else 2)
        elif baseline_name == "PAWS_WEIGHTED_AB":
            fs = [st.full_candidate_features(v, ci, include_second=False) for v in c_vars]
            inspections += 3
            zeros = [i for i in (0, 1, 2) if fs[i]["break_cnt"] == 0.0]
            if zeros:
                best_k = max((fs[i]["clause_weight_gain"], fs[i]["flip_age"]) for i in zeros)
                best_z = [i for i in zeros if (fs[i]["clause_weight_gain"], fs[i]["flip_age"]) == best_k]
                pick = best_z[0] if len(best_z) == 1 else rng.choice(best_z)
            elif rng.random() < noise:
                pick = rng.randrange(3)
            else:
                best_k = max((fs[i]["clause_weight_gain"], -fs[i]["break_cnt"], fs[i]["flip_age"]) for i in (0, 1, 2))
                best_m = [i for i in (0, 1, 2) if (fs[i]["clause_weight_gain"], -fs[i]["break_cnt"], fs[i]["flip_age"]) == best_k]
                pick = best_m[0] if len(best_m) == 1 else rng.choice(best_m)
        else:
            raise ValueError(f"Unknown baseline_name: {baseline_name!r}")

        st.flip(c_vars[pick])
        if st.unsat_list and st.stag_steps >= 200:
            st.bump_unsat_weights()

    tv0 = time.perf_counter()
    solved = (len(st.unsat_list) == 0) and verify_sat_assignment(inst, st.assign)
    verify_sec = time.perf_counter() - tv0
    wall_sec = time.perf_counter() - t0
    cpu_sec = time.process_time() - c0
    return solved, {
        "harness_seal_sha256": S17_HARNESS_SEAL_SHA256,
        "solved": solved,
        "best_unsat": st.best_unsat,
        "final_unsat": len(st.unsat_list),
        "flips_used": st.step,
        "candidate_inspections": inspections,
        "hook_calls": 0,
        "invalid_hook_outputs": 0,
        "clamped_hook_outputs": 0,
        "restarts": st.restarts,
        "weight_bumps": st.weight_bumps,
        "wall_sec": round(wall_sec, 6),
        "cpu_sec": round(cpu_sec, 6),
        "verify_sec": round(verify_sec, 6),
    }


# ---------------------------------------------------------------------------
# Paired Evaluation & Task-Clustered Bootstrap CI Utilities
# ---------------------------------------------------------------------------

def evaluate_solver_suite(
    instances: Sequence[SATInstance],
    run_fn: Callable[[SATInstance, int], Tuple[bool, Dict[str, Any]]],
    *,
    wall_limit_sec: float,
    seeds: Sequence[int] = (0, 1, 2, 3, 4),
    n_boot: int = 400,
) -> Dict[str, Any]:
    """Evaluate a solver over a suite with PAR-2, solve rate, per-family breakdown, and task-clustered 95% CIs."""
    per_task_solved: Dict[str, float] = {}
    per_task_par2: Dict[str, float] = {}
    per_task_flips: Dict[str, float] = {}
    by_fam: Dict[str, List[int]] = {}

    tot_flips = 0
    tot_cpu = 0.0
    tot_wall = 0.0
    tot_insp = 0
    tot_hook_calls = 0
    tot_invalid_hooks = 0
    tot_restarts = 0
    tot_bumps = 0
    tot_runs = 0
    tot_solved = 0

    for inst in instances:
        t_sol = 0
        t_par2 = 0.0
        t_flips = 0
        for sd in seeds:
            ok, m = run_fn(inst, sd)
            t_sol += int(ok)
            par2 = float(m["wall_sec"]) if ok else (2.0 * wall_limit_sec)
            t_par2 += par2
            t_flips += int(m["flips_used"])
            tot_flips += int(m["flips_used"])
            tot_cpu += float(m["cpu_sec"])
            tot_wall += float(m["wall_sec"])
            tot_insp += int(m["candidate_inspections"])
            tot_hook_calls += int(m.get("hook_calls", 0))
            tot_invalid_hooks += int(m.get("invalid_hook_outputs", 0))
            tot_restarts += int(m.get("restarts", 0))
            tot_bumps += int(m.get("weight_bumps", 0))
            tot_runs += 1
            tot_solved += int(ok)
            by_fam.setdefault(inst.family, []).append(int(ok))
        per_task_solved[inst.task_id] = t_sol / len(seeds)
        per_task_par2[inst.task_id] = t_par2 / len(seeds)
        per_task_flips[inst.task_id] = t_flips / len(seeds)

    tkeys = sorted(per_task_solved.keys())
    rng = random.Random(20261202)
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
    mean_flips = sum(per_task_flips.values()) / max(1, len(per_task_flips))
    return {
        "n_tasks": len(instances),
        "n_runs": tot_runs,
        "solved_runs": tot_solved,
        "solve_rate": round(mean_sol, 4),
        "solve_rate_ci95": [round(b_sols[lo], 4), round(b_sols[hi], 4)],
        "par2_sec": round(mean_par2, 5),
        "par2_ci95": [round(b_par2s[lo], 5), round(b_par2s[hi], 5)],
        "mean_flips_per_run": round(mean_flips, 1),
        "total_flips": tot_flips,
        "total_wall_sec": round(tot_wall, 4),
        "total_cpu_sec": round(tot_cpu, 4),
        "flips_per_cpu_sec": round(tot_flips / max(1e-6, tot_cpu), 1),
        "total_inspections": tot_insp,
        "total_hook_calls": tot_hook_calls,
        "total_invalid_hooks": tot_invalid_hooks,
        "total_restarts": tot_restarts,
        "total_weight_bumps": tot_bumps,
        "per_family_solve_rate": {fam: round(sum(v) / len(v), 4) for fam, v in sorted(by_fam.items())},
        "per_task_par2": {k: round(v, 6) for k, v in per_task_par2.items()},
        "per_task_solved": {k: round(v, 4) for k, v in per_task_solved.items()},
    }


def paired_task_comparison(
    cand_eval: Dict[str, Any],
    base_eval: Dict[str, Any],
    *,
    n_boot: int = 1000,
    seed: int = 20261202,
) -> Dict[str, Any]:
    """Paired task-clustered bootstrap comparison of `cand` vs. `base` (negative PAR-2 delta = faster!)."""
    tkeys = sorted(set(cand_eval["per_task_par2"].keys()) & set(base_eval["per_task_par2"].keys()))
    if not tkeys:
        raise ValueError("No overlapping task_ids for paired comparison")
    par2_deltas = [cand_eval["per_task_par2"][k] - base_eval["per_task_par2"][k] for k in tkeys]
    sol_deltas = [cand_eval["per_task_solved"][k] - base_eval["per_task_solved"][k] for k in tkeys]

    mean_p2_delta = sum(par2_deltas) / len(tkeys)
    base_mean_p2 = sum(base_eval["per_task_par2"][k] for k in tkeys) / len(tkeys)
    rel_par2_improv_pct = (-mean_p2_delta / max(1e-9, base_mean_p2)) * 100.0
    mean_sol_delta = sum(sol_deltas) / len(tkeys)

    wins = sum(1 for d in par2_deltas if d < -1e-6)
    losses = sum(1 for d in par2_deltas if d > 1e-6)
    ties = len(tkeys) - wins - losses

    rng = random.Random(seed)
    b_p2: List[float] = []
    b_rel: List[float] = []
    b_sol: List[float] = []
    for _ in range(n_boot):
        idxs = [rng.randrange(len(tkeys)) for _ in range(len(tkeys))]
        dp2 = sum(par2_deltas[i] for i in idxs) / len(idxs)
        bp2 = sum(base_eval["per_task_par2"][tkeys[i]] for i in idxs) / len(idxs)
        dsol = sum(sol_deltas[i] for i in idxs) / len(idxs)
        b_p2.append(dp2)
        b_rel.append((-dp2 / max(1e-9, bp2)) * 100.0)
        b_sol.append(dsol)
    b_p2.sort()
    b_rel.sort()
    b_sol.sort()
    lo, hi = max(0, int(0.025 * n_boot)), min(n_boot - 1, int(0.975 * n_boot))

    ci_excludes_zero_favorable = b_p2[hi] < 0.0
    return {
        "n_tasks": len(tkeys),
        "par2_delta_sec": round(mean_p2_delta, 6),
        "par2_delta_ci95": [round(b_p2[lo], 6), round(b_p2[hi], 6)],
        "rel_par2_improvement_pct": round(rel_par2_improv_pct, 2),
        "rel_par2_improv_ci95_pct": [round(b_rel[lo], 2), round(b_rel[hi], 2)],
        "solve_rate_delta": round(mean_sol_delta, 4),
        "solve_rate_delta_ci95": [round(b_sol[lo], 4), round(b_sol[hi], 4)],
        "task_w_l_t": [wins, losses, ties],
        "ci_excludes_zero_favorable": ci_excludes_zero_favorable,
    }


S17_HARNESS_SEAL_SHA256 = hashlib.sha256(
    (
        inspect.getsource(_UnifiedSATState)
        + inspect.getsource(step_modular_sat)
        + inspect.getsource(run_modular_sat_solver)
    ).encode("utf-8")
).hexdigest()
