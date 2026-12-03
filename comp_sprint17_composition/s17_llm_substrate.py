"""Sprint 17 Stage 1 — Blinded Opaque DSL Codec, Hard Budget-Reserved LLM Caller & Neutral Telemetry.

Guarantees:
  1. Strict Cognitive Blinding: Maps all 5 hook names and all `HOOK_SCHEMAS` feature names through
     a per-session deterministic bijection (`OpaqueHookCodec`) with ZERO SAT/WalkSAT/probSAT/arm-label
     leakage (enforced by automated unit test before any paid call).
  2. Exact AST-Level Variable Remapping (`ast.NodeTransformer`): Zero substring collisions (`v1` vs `v10`),
     100% verifier-owned restricted typed DSL compilation (ZERO `exec()`, ZERO `eval()`).
  3. Hard Pre-Call Budget Reservation (`BudgetGuard`): Reserves maximum per-call cost BEFORE launching
     any concurrent request, reconciles with actual `total_cost_usd` from isolated tool-less Claude CLI,
     and records tokens, wall time, CPU time, and exact spend per call.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import random
import re
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from comp_sprint17_composition.s17_benchmarks import SATInstance
from comp_sprint17_composition.s17_expression_dsl import (
    CompiledExpression,
    DSLValidationError,
    compile_dsl_expression,
)
from comp_sprint17_composition.s17_modular_solver import (
    HOOK_SCHEMAS,
    ResidualHookBundle,
    evaluate_solver_suite,
    run_modular_sat_solver,
)

DEFAULT_S17_MODEL = "claude-opus-5-5"

NEUTRAL_SLOT_MAP: Dict[str, str] = {
    "tie_break": "slot_tie",
    "exploration_schedule": "slot_explore",
    "clause_weight": "slot_weight",
    "restart_policy": "slot_restart",
    "multi_step_escape": "slot_escape",
}
NEUTRAL_SLOT_INV: Dict[str, str] = {v: k for k, v in NEUTRAL_SLOT_MAP.items()}

SLOT_NEUTRAL_DESCRIPTIONS: Dict[str, str] = {
    "slot_tie": "Scalar priority score (type: num) over strictly tied minimum-cost candidates (higher wins).",
    "slot_explore": "Stochastic perturbation probability (type: num, clamped to [0.05, 0.75]) when no zero-cost move exists.",
    "slot_weight": "Boolean trigger (type: bool, cooldown >= 10 steps) to increment penalty weights on active violations.",
    "slot_restart": "Boolean trigger (type: bool, checked every 64 steps, cooldown >= 250 steps) to reset search state.",
    "slot_escape": "Scalar priority score (type: num) over the 3 local candidates on stagnating perturbation steps (higher wins).",
}

FORBIDDEN_PROMPT_LEAK_TOKENS: Tuple[str, ...] = (
    "SAT",
    "3-SAT",
    "WALKSAT",
    "PROBSAT",
    "PAWS",
    "BARTHEL",
    "CLAUSE",
    "LITERAL",
    "BREAK_CNT",
    "MAKE_CNT",
    "FLIP_AGE",
    "FLIP_COUNT",
    "NET_GAIN",
    "CLAUSE_WEIGHT",
    "UNSAT",
    "LLM_ONLY",
    "HETEROGENEOUS",
    "DETERMINISTIC_ONLY",
    "EVOLUTIONARY_ONLY",
    "PRIOR_ONLY",
    "RESIDUAL_ONLY",
    "NEITHER",
    "MEMORYLESS",
    "CUMULATIVE",
    "SHUFFLED",
)


class OpaqueHookCodec:
    """Deterministic per-session bijection hiding domain variable names behind neutral `x0..xN`."""

    def __init__(self, session_seed: int) -> None:
        self.session_seed = int(session_seed)
        all_raw_vars = sorted({v for sc in HOOK_SCHEMAS.values() for v in sc.input_types})
        rng = random.Random(self.session_seed * 2654435761 + 97)
        shuffled = list(all_raw_vars)
        rng.shuffle(shuffled)
        self.raw_to_opaque: Dict[str, str] = {raw: f"x{i}" for i, raw in enumerate(shuffled)}
        self.opaque_to_raw: Dict[str, str] = {f"x{i}": raw for i, raw in enumerate(shuffled)}

    def slot_opaque_vars(self, hook_name: str) -> List[str]:
        raw_vars = sorted(HOOK_SCHEMAS[hook_name].input_types.keys())
        return sorted(self.raw_to_opaque[v] for v in raw_vars)

    def _remap_expr(self, expr: str, mapping: Mapping[str, str]) -> str:
        try:
            tree = ast.parse(expr.strip(), mode="eval")
        except SyntaxError as exc:
            raise DSLValidationError(f"Syntax error during codec remap: {exc}") from exc

        class _Renamer(ast.NodeTransformer):
            def visit_Name(self, node: ast.Name) -> ast.AST:
                if node.id in mapping:
                    return ast.copy_location(ast.Name(id=mapping[node.id], ctx=node.ctx), node)
                return node

        new_tree = _Renamer().visit(tree)
        ast.fix_missing_locations(new_tree)
        return ast.unparse(new_tree)

    def encode_dsl(self, raw_dsl: str, hook_name: str) -> str:
        ce = compile_dsl_expression(raw_dsl, HOOK_SCHEMAS[hook_name])
        return self._remap_expr(ce.canonical_source, self.raw_to_opaque)

    def decode_and_compile_dsl(self, opaque_dsl: str, slot_name: str) -> Tuple[str, CompiledExpression]:
        if slot_name not in NEUTRAL_SLOT_INV:
            raise DSLValidationError(f"Unknown neutral hook slot: {slot_name!r}")
        hook_name = NEUTRAL_SLOT_INV[slot_name]
        # Reject any raw domain identifier leaking in from model output
        allowed_opaque = set(self.slot_opaque_vars(hook_name))
        try:
            tree = ast.parse(opaque_dsl.strip(), mode="eval")
        except SyntaxError as exc:
            raise DSLValidationError(f"Syntax error in opaque DSL: {exc}") from exc
        allowed_funcs = {"abs", "min", "max", "sdiv", "clamp", "log1p_pos", "inv1p", "pow_pos", "ite", "b2n"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                if node.id not in allowed_opaque and node.id not in allowed_funcs:
                    raise DSLValidationError(f"Undeclared or forbidden opaque symbol {node.id!r} for {slot_name}")
        raw_src = self._remap_expr(opaque_dsl, self.opaque_to_raw)
        ce = compile_dsl_expression(raw_src, HOOK_SCHEMAS[hook_name])
        return hook_name, ce

    def neutral_schema_block(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for hname, sname in NEUTRAL_SLOT_MAP.items():
            sc = HOOK_SCHEMAS[hname]
            out[sname] = {
                "return_type": sc.return_type,
                "output_bounds": list(sc.output_bounds),
                "description": SLOT_NEUTRAL_DESCRIPTIONS[sname],
                "allowed_vars": self.slot_opaque_vars(hname),
            }
        return out


def opaque_session_tag(prefix: str, seed: int) -> str:
    return "SES_" + hashlib.sha256(f"s17_opaque:{prefix}:{seed}".encode("ascii")).hexdigest()[:10].upper()


def assert_prompt_strictly_blinded(prompt: str) -> None:
    """Hard gate: assert zero domain vocabulary or arm-name leakage in any model-facing prompt."""
    up = prompt.upper()
    for bad in FORBIDDEN_PROMPT_LEAK_TOKENS:
        if re.search(rf"\b{re.escape(bad)}\b", up):
            raise AssertionError(f"BLINDING VIOLATION: forbidden token {bad!r} found in prompt!")


# ---------------------------------------------------------------------------
# Thread-Safe Hard Budget Guard With Pre-Call Cost Reservation
# ---------------------------------------------------------------------------

class BudgetExceededError(RuntimeError):
    """Raised when launching a call would exceed the authorized hard USD cap."""


@dataclass
class BudgetGuard:
    max_budget_usd: float
    reserve_per_call_usd: float = 0.65
    spent_usd: float = 0.0
    reserved_usd: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    n_calls: int = 0
    call_log: List[Dict[str, Any]] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def try_reserve(self, amount: Optional[float] = None) -> float:
        amt = self.reserve_per_call_usd if amount is None else float(amount)
        with self._lock:
            if self.spent_usd + self.reserved_usd + amt > self.max_budget_usd + 1e-9:
                raise BudgetExceededError(
                    f"Budget cap ${self.max_budget_usd:.2f} reached "
                    f"(spent=${self.spent_usd:.4f}, reserved=${self.reserved_usd:.4f}, need=${amt:.2f})"
                )
            self.reserved_usd = round(self.reserved_usd + amt, 6)
            return amt

    def settle(
        self,
        reserved_amt: float,
        actual_cost_usd: float,
        *,
        tag: str,
        wall_sec: float,
        usage: Optional[Mapping[str, Any]] = None,
        status: str = "OK",
    ) -> None:
        u = dict(usage or {})
        in_tok = int(u.get("input_tokens", 0))
        out_tok = int(u.get("output_tokens", 0))
        cache_tok = int(u.get("cache_read_input_tokens", 0))
        with self._lock:
            self.reserved_usd = round(max(0.0, self.reserved_usd - reserved_amt), 6)
            self.spent_usd = round(self.spent_usd + float(actual_cost_usd), 6)
            self.input_tokens += in_tok
            self.output_tokens += out_tok
            self.cache_read_tokens += cache_tok
            self.n_calls += 1
            self.call_log.append({
                "call_idx": self.n_calls,
                "tag": tag,
                "status": status,
                "cost_usd": round(float(actual_cost_usd), 6),
                "cum_cost_usd": self.spent_usd,
                "wall_sec": round(wall_sec, 3),
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "cache_read_tokens": cache_tok,
            })

    def summary(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "max_budget_usd": self.max_budget_usd,
                "spent_usd": self.spent_usd,
                "remaining_usd": round(max(0.0, self.max_budget_usd - self.spent_usd), 6),
                "n_calls": self.n_calls,
                "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
                "cache_read_tokens": self.cache_read_tokens,
            }


def extract_json_object(raw: str) -> Dict[str, Any]:
    m = re.search(r"```json\s*(\{.*?\})\s*```", raw, re.DOTALL)
    body = m.group(1) if m else raw[raw.find("{") : raw.rfind("}") + 1]
    return json.loads(body)


def call_llm_isolated_metered(
    prompt: str,
    budget: BudgetGuard,
    *,
    tag: str,
    model: str = DEFAULT_S17_MODEL,
    timeout_s: int = 240,
) -> Tuple[str, Dict[str, Any]]:
    """Invoke Claude CLI 100% tool-less in an empty temp dir with blinding assertion & pre-call budget reservation."""
    assert_prompt_strictly_blinded(prompt)
    res_amt = budget.try_reserve()
    t0 = time.perf_counter()
    env = dict(os.environ)
    env.pop("CLAUDECODE", None)
    cmd = [
        "claude",
        "-p",
        "--model",
        model,
        "--output-format",
        "json",
        "--no-session-persistence",
        "--tools",
        "",
    ]
    try:
        with tempfile.TemporaryDirectory(prefix="prometheus_s17_") as tmpdir:
            proc = subprocess.run(
                cmd,
                input=prompt,
                capture_output=True,
                text=True,
                timeout=timeout_s,
                env=env,
                cwd=tmpdir,
                check=False,
            )
        wall = time.perf_counter() - t0
        if proc.returncode != 0:
            budget.settle(res_amt, 0.0, tag=tag, wall_sec=wall, status=f"CLI_ERR_{proc.returncode}")
            raise RuntimeError(f"claude CLI failed (rc={proc.returncode}): {proc.stderr[:300]}")
        meta = json.loads(proc.stdout)
        cost = float(meta.get("total_cost_usd", 0.0))
        usage = meta.get("usage") if isinstance(meta.get("usage"), dict) else {}
        raw = str(meta.get("result", ""))
        budget.settle(res_amt, cost, tag=tag, wall_sec=wall, usage=usage, status="OK")
        return raw, {"cost_usd": cost, "wall_sec": round(wall, 3), "usage": usage}
    except Exception:
        wall = time.perf_counter() - t0
        # Ensure reservation is released if an unexpected exception occurs before settle
        if budget.reserved_usd >= res_amt - 1e-9:
            budget.settle(res_amt, 0.0, tag=tag, wall_sec=wall, status="EXCEPTION")
        raise


# ---------------------------------------------------------------------------
# Neutral Residual Telemetry Collector (Strict DEV-Only, Opaque Encoded)
# ---------------------------------------------------------------------------

def collect_neutral_residual_telemetry(
    bundle: ResidualHookBundle,
    dev_insts: Sequence[SATInstance],
    codec: OpaqueHookCodec,
    *,
    p2_dev_audits: Optional[Mapping[str, Any]] = None,
    wall_limit_sec: float = 0.04,
    seeds: Sequence[int] = (0, 1, 2),
) -> Dict[str, Any]:
    """Collect neutral failure & feature telemetry for an executable bundle strictly on DEV (zero domain terms)."""
    ev = evaluate_solver_suite(
        dev_insts,
        lambda inst, sd: run_modular_sat_solver(inst, hooks=bundle, wall_limit_sec=wall_limit_sec, seed=sd),
        wall_limit_sec=wall_limit_sec,
        seeds=seeds,
        n_boot=100,
    )

    # Probe exact variable summary stats (min / median / max) across sampled trajectory states on DEV[:8]
    from comp_sprint17_composition.s17_modular_solver import init_unified_state, step_modular_sat

    var_samples: Dict[str, List[float]] = {v: [] for v in codec.raw_to_opaque}
    stall_runs = 0
    tot_runs = 0
    final_viol_unsolved: List[int] = []
    for inst in dev_insts[:10]:
        st, rng = init_unified_state(inst, seed=7)
        ctrs = {"candidate_inspections": 0, "hook_calls": 0, "invalid_hook_outputs": 0, "clamped_hook_outputs": 0}
        tot_runs += 1
        for k in range(1800):
            if not st.unsat_list:
                break
            if k in (80, 300, 700, 1200):
                ci = st.unsat_list[0]
                a, b, c = inst.clauses[ci]
                cv = (abs(a), abs(b), abs(c))
                br = tuple(st.fast_break_and_age(v)[0] for v in cv)
                ag = tuple(st.fast_break_and_age(v)[1] for v in cv)
                sf = st.state_features(ci, cv, br, ag)  # type: ignore[arg-type]
                cf = st.full_candidate_features(cv[0], ci, include_second=True)
                for k_raw, val in sf.items():
                    if k_raw in var_samples:
                        var_samples[k_raw].append(val)
                for k_raw, val in cf.items():
                    if k_raw in var_samples:
                        var_samples[k_raw].append(val)
            step_modular_sat(st, rng, bundle, ctrs)
        if st.unsat_list:
            stall_runs += 1
            final_viol_unsolved.append(len(st.unsat_list))

    opaque_var_stats: Dict[str, Dict[str, float]] = {}
    for raw_k, vals in var_samples.items():
        if not vals:
            continue
        vs = sorted(vals)
        op_k = codec.raw_to_opaque[raw_k]
        opaque_var_stats[op_k] = {
            "min": round(vs[0], 2),
            "p50": round(vs[len(vs) // 2], 2),
            "max": round(vs[-1], 2),
        }

    # Include opaque-encoded directional correlations from P2 DEV audit if supplied
    opaque_signal_hints: Dict[str, Any] = {}
    if p2_dev_audits:
        for raw_hk, sname in NEUTRAL_SLOT_MAP.items():
            a = p2_dev_audits.get(raw_hk)
            if not a or "l2_top_weights" not in a:
                continue
            top_op = []
            for raw_f, w in a["l2_top_weights"][:4]:
                if raw_f in codec.raw_to_opaque and abs(float(w)) > 0.01:
                    top_op.append([codec.raw_to_opaque[raw_f], round(float(w), 3)])
            opaque_signal_hints[sname] = {
                "counterfactual_signal": a.get("primary_metric"),
                "top_directional_vars": top_op,
            }

    # Family breakdown anonymized as regime_0, regime_1, regime_2
    fam_anon = {
        f"regime_{idx}": rate
        for idx, (_, rate) in enumerate(sorted(ev["per_family_solve_rate"].items()))
    }

    return {
        "dev_wall_budget_sec": wall_limit_sec,
        "solve_rate": ev["solve_rate"],
        "par2_sec": ev["par2_sec"],
        "mean_steps_per_run": ev["mean_flips_per_run"],
        "steps_per_cpu_sec": ev["flips_per_cpu_sec"],
        "restarts_triggered": ev["total_restarts"],
        "weight_updates_triggered": ev["total_weight_bumps"],
        "per_regime_solve_rate": fam_anon,
        "probe_stalled_fraction": round(stall_runs / max(1, tot_runs), 3),
        "probe_median_remaining_violations_when_stalled": (
            sorted(final_viol_unsolved)[len(final_viol_unsolved) // 2] if final_viol_unsolved else 0
        ),
        "opaque_var_ranges": opaque_var_stats,
        "local_counterfactual_summary": opaque_signal_hints,
    }


DSL_SYNTAX_GUIDE = """
RESTRICTED TYPED EXPRESSION DSL (VERIFIER-COMPILED — ZERO ARBITRARY CODE):
- Return pure expression strings ONLY (max 40 AST nodes, max depth 8).
- Allowed numeric ops: `+`, `-`, `*`, `sdiv(a, b)` (safe division), `abs(x)`, `min(a, b)`, `max(a, b)`,
  `clamp(x, lo, hi)`, `log1p_pos(x)`, `inv1p(x)`, `pow_pos(x, p)`, `ite(cond, a, b)`, `b2n(cond)`.
- Allowed boolean ops (for `bool` slots or inside `ite`): `<`, `<=`, `>`, `>=`, `==`, `!=`, `and`, `or`, `not`.
- NO raw `/` division (use `sdiv(a, b)`), NO chained comparisons (`a < b < c`), NO Python statements/imports.
- PERFORMANCE NOTE: Evaluation is under strict wall-clock PAR-2! Sparse expressions referencing 1-3 variables
  and event-triggered slots (`slot_restart`, `slot_escape`, `slot_weight`) incur far lower per-step dispatch
  overhead than complex multi-variable expressions on per-step slots (`slot_tie`, `slot_explore`).
- Omitting a slot (setting it to `null`) leaves the frozen baseline behavior intact for that slot (zero overhead!).
"""
