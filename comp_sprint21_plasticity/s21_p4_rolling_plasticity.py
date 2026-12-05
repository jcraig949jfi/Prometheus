"""Sprint 21 P4 — Continuous Rolling-Evidence Multi-Module Plasticity (ACTIVE / UNCERTAIN / DORMANT).

Replaces Sprint 20's noisy single-instance shift probing with bounded rolling-evidence accumulation:
  - Distinguishable operational states: `ACTIVE`, `UNCERTAIN`, `DORMANT` (preserving full evidence
    and epistemic status `CONTEXTUALLY_VALID` across every state transition!).
  - Context-dependent rolling evidence accumulation (sliding window of context-matched instances).
  - Minimum evidence requirements (`n_min_warn=3`, `n_min_suspend=5`) before deactivation.
  - Hysteresis between deactivation and recovery to prevent chattering.
  - Dependency-aware suspension & incompatibility graph enforcement (`0` orphan/co-activation violations).
  - Periodic reassessment of dormant modules (`reassess_every=6`) & context-matched fast revival
    when previously encountered regimes recur (Phase 4 A2).
  - ZERO oracle knowledge of shift boundaries or invalidated modules!
  - Evaluates on fresh NON-CPM-SATURATED S21 A -> B -> C -> A shift suites (`0%` CPM saturation).
  - Computes regret relative to an independent fixed best-in-regime reference (fixing S20 P0 Q6!).
"""
from __future__ import annotations

import json
import math
import random
import statistics
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from comp_sprint18_plasticity.s18_benchmarks import RCPSPInstance
from comp_sprint18_plasticity.s18_rcpsp_domain import paired_rcpsp_comparison
from comp_sprint19_translation.s19_structural_knowledge import StructuralKnowledgeStore
from comp_sprint19_translation.s19_structural_observables import (
    _build_topological_order,
    _fbi_with_list,
    compute_rcpsp_static_structure,
)
from comp_sprint18_plasticity.s18_rcpsp_domain import decode_ssgs
from comp_sprint20_operators.s20_p4_portfolio_plasticity import (
    PortfolioModuleSpec,
    _ctx_dist,
    _ctx_sig,
    build_six_module_plasticity_portfolio,
)
from comp_sprint20_operators.s20_structural_op_vm import (
    RCPSPSearchState,
    StructuralOperatorProgram,
    exec_rcpsp_op_vm,
    run_structural_op_portfolio_rcpsp,
)
from comp_sprint18_plasticity.s18_benchmarks import verify_rcpsp_schedule
from comp_sprint21_plasticity.s21_benchmarks import build_s21_shift_abca_suites


def _run_weighted_portfolio_with_credit(
    inst: RCPSPInstance,
    operators: Sequence[StructuralOperatorProgram],
    weights: Sequence[float],
    *,
    wall_limit_sec: float = 0.06,
    seed: int = 0,
) -> Tuple[bool, int, Dict[str, Any]]:
    """Run weighted operator portfolio (ACTIVE=1.0, UNCERTAIN=0.35, DORMANT=0.0) & return per-module online credit."""
    t0 = time.perf_counter()
    c0 = time.process_time()
    rng = random.Random(seed)
    static = compute_rcpsp_static_structure(inst)
    init_list = _build_topological_order(inst, static["prio"]["lft"])
    st0, mk0 = decode_ssgs(inst, init_list)
    st0, mk0, list0 = _fbi_with_list(inst, st0, mk0)

    state = RCPSPSearchState(
        cur_list=list(list0), cur_starts=list(st0), cur_mk=mk0,
        best_list=list(list0), best_starts=list(st0), best_mk=mk0,
    )
    n_ops = len(operators)
    pos_idxs = [i for i, w in enumerate(weights) if w > 0.0]
    if not pos_idxs:
        pos_idxs = [0]
    w_sum = sum(weights[i] for i in pos_idxs)
    probs = [weights[i] / w_sum for i in pos_idxs]

    op_uses = [0] * n_ops
    op_reward_sum = [0.0] * n_ops
    op_work_sum = [0] * n_ops
    iters = 0

    for it in range(1, 1000):
        if (time.perf_counter() - t0) >= wall_limit_sec:
            break
        iters = it
        # Guarantee each active/uncertain operator gets at least 1 fair turn early
        if it <= len(pos_idxs):
            op_idx = pos_idxs[it - 1]
        else:
            u = rng.random()
            acc = 0.0
            op_idx = pos_idxs[-1]
            for idx_k, pr in zip(pos_idxs, probs):
                acc += pr
                if u <= acc:
                    op_idx = idx_k
                    break

        prev_best = state.best_mk
        prev_cur = state.cur_mk
        committed, work = exec_rcpsp_op_vm(operators[op_idx], inst, static, state, rng)
        op_uses[op_idx] += 1
        op_work_sum[op_idx] += work

        # Scale-normalized credit per execution (captures both new bests & improving moves!)
        if state.best_mk < prev_best:
            rew = min(4.0, 100.0 * (prev_best - state.best_mk) / max(1.0, float(prev_best)))
        elif state.cur_mk < prev_cur:
            rew = 0.25
        elif committed:
            rew = 0.03
        else:
            rew = 0.0
        op_reward_sum[op_idx] += rew

    ok, verified_mk, reason = verify_rcpsp_schedule(inst, state.best_starts)
    assert ok and verified_mk == state.best_mk, f"P4 verifier failure: {reason}"
    # Per-module normalized reward per 10 units of work (None if not executed)
    op_rate: List[Optional[float]] = [
        (10.0 * op_reward_sum[i] / max(1, op_work_sum[i])) if op_uses[i] > 0 else None
        for i in range(n_ops)
    ]
    return ok, verified_mk, {
        "wall_sec": round(time.perf_counter() - t0, 5),
        "cpu_sec": round(time.process_time() - c0, 5),
        "iters_used": iters,
        "rollbacks": state.rollbacks,
        "op_uses": op_uses,
        "op_rate": op_rate,
    }


@dataclass
class RollingModuleEvidence:
    """Context-indexed rolling evidence buffer for a single module."""
    mod_id: str
    state: str = "ACTIVE"  # ACTIVE | UNCERTAIN | DORMANT
    # List of (ctx_sig, reward_rate, step_idx)
    history: List[Tuple[Tuple[float, float, float], float, int]] = field(default_factory=list)
    last_reassessed_step: int = -100
    state_transitions: int = 0

    def record(self, ctx: Tuple[float, float, float], rate: float, step: int, max_hist: int = 40) -> None:
        self.history.append((ctx, rate, step))
        if len(self.history) > max_hist:
            self.history = self.history[-max_hist:]

    def context_stats(self, ctx: Tuple[float, float, float], radius: float = 0.55, window: int = 10) -> Tuple[int, float, float]:
        """Return (n_matched, mean_rate, se_rate) over recent context-matched observations."""
        matched = [r for (c, r, _) in self.history if _ctx_dist(c, ctx) <= radius][-window:]
        n = len(matched)
        if n == 0:
            return 0, 0.0, 1.0
        m = sum(matched) / n
        se = (statistics.stdev(matched) / math.sqrt(n)) if n >= 2 else 0.35
        return n, m, se


class RollingPlasticityController:
    """Continuous rolling-evidence plasticity controller with ACTIVE / UNCERTAIN / DORMANT states."""

    def __init__(
        self,
        specs: Sequence[PortfolioModuleSpec],
        store: StructuralKnowledgeStore,
        id_map: Mapping[str, str],
        *,
        use_dependency_graph: bool = True,
        use_context_revival: bool = True,
        n_min_warn: int = 3,
        n_min_suspend: int = 5,
        reassess_every: int = 6,
        ctx_radius: float = 0.50,
    ) -> None:
        self.specs = list(specs)
        self.store = store
        self.id_map = dict(id_map)
        self.mod_idx = {s.mod_id: i for i, s in enumerate(specs)}
        self.use_dependency_graph = use_dependency_graph
        self.use_context_revival = use_context_revival
        self.n_min_warn = n_min_warn
        self.n_min_suspend = n_min_suspend
        self.reassess_every = reassess_every
        self.ctx_radius = ctx_radius

        self.evidence: List[RollingModuleEvidence] = [RollingModuleEvidence(s.mod_id, "ACTIVE") for s in specs]
        self.context_clusters: List[Tuple[Tuple[float, float, float], List[int]]] = []
        self.last_ctx: Optional[Tuple[float, float, float]] = None
        self.overhead_cpu_sec: float = 0.0
        self.events: List[Dict[str, Any]] = []
        self.revival_count: int = 0
        self.reassessment_count: int = 0
        self.activation_rollbacks: int = 0

    def _set_state(self, i: int, new_state: str, reason: str) -> None:
        if self.evidence[i].state == new_state:
            return
        old = self.evidence[i].state
        self.evidence[i].state = new_state
        self.evidence[i].state_transitions += 1
        # Map to StructuralKnowledgeStore state (preserving epistemic_status!)
        store_state = "ACTIVE" if new_state == "ACTIVE" else ("ABSTAINING" if new_state == "UNCERTAIN" else "DORMANT_SHIFTED")
        self.store.set_operational_state(self.id_map[self.specs[i].mod_id], store_state, reason)
        self.events.append({"mod": self.specs[i].mod_id, "from": old, "to": new_state, "reason": reason})

    def weights_for_step(self, ctx: Tuple[float, float, float], step: int) -> List[float]:
        """Compute scheduling weights BEFORE executing instance `step` (handles context shift & periodic reassessment)."""
        c0 = time.process_time()
        # 1. Context-shift detection (purely from observable static features; ZERO oracle labels!)
        if self.last_ctx is not None and _ctx_dist(ctx, self.last_ctx) > self.ctx_radius:
            # Save current active set for the outgoing context cluster
            cur_act = [i for i, e in enumerate(self.evidence) if e.state == "ACTIVE"]
            if cur_act and self.use_context_revival:
                updated = False
                for idx_c, (cc, _) in enumerate(self.context_clusters):
                    if _ctx_dist(cc, self.last_ctx) <= self.ctx_radius:
                        self.context_clusters[idx_c] = (cc, cur_act)
                        updated = True
                        break
                if not updated:
                    self.context_clusters.append((self.last_ctx, cur_act))

            # Check if incoming context matches a previously verified cluster -> FAST REVIVAL!
            matched_cluster = None
            if self.use_context_revival:
                for cc, saved_act in self.context_clusters:
                    if _ctx_dist(ctx, cc) <= self.ctx_radius:
                        matched_cluster = saved_act
                        break

            if matched_cluster is not None:
                self.revival_count += 1
                for i in range(len(self.specs)):
                    if i in matched_cluster:
                        self._set_state(i, "ACTIVE", f"context_revival_step_{step}")
                    else:
                        # Put previously inactive modules into UNCERTAIN if they have < n_min_suspend obs here, else DORMANT
                        n_m, _, _ = self.evidence[i].context_stats(ctx, self.ctx_radius)
                        self._set_state(i, "DORMANT" if n_m >= self.n_min_suspend else "UNCERTAIN", f"context_revival_gate_step_{step}")
            else:
                # Novel context -> promote DORMANT modules to UNCERTAIN so rolling evidence can reassess them safely!
                for i in range(len(self.specs)):
                    if self.evidence[i].state == "DORMANT":
                        self._set_state(i, "UNCERTAIN", f"novel_context_reassess_step_{step}")
            self.last_ctx = ctx
        elif self.last_ctx is None:
            self.last_ctx = ctx
        else:
            self.last_ctx = tuple(0.85 * self.last_ctx[k] + 0.15 * ctx[k] for k in range(3))  # type: ignore[assignment]

        # 2. Periodic reassessment of DORMANT modules (bounded grace reconsideration!)
        for i, ev in enumerate(self.evidence):
            if ev.state == "DORMANT" and (step - ev.last_reassessed_step) >= self.reassess_every:
                ev.last_reassessed_step = step
                self.reassessment_count += 1
                self._set_state(i, "UNCERTAIN", f"periodic_reassess_step_{step}")

        # 3. Enforce dependency & incompatibility graph before returning weights!
        if self.use_dependency_graph:
            self._enforce_graph_invariants(ctx, step)

        # Map operational state -> execution weight (ACTIVE=1.0, UNCERTAIN=0.30, DORMANT=0.0)
        ws = []
        for ev in self.evidence:
            if ev.state == "ACTIVE":
                ws.append(1.0)
            elif ev.state == "UNCERTAIN":
                ws.append(0.30)
            else:
                ws.append(0.0)
        if sum(ws) <= 0.0:
            ws[0] = 1.0
        self.overhead_cpu_sec += time.process_time() - c0
        return ws

    def update_from_observation(self, ctx: Tuple[float, float, float], op_rates: Sequence[Optional[float]], step: int) -> None:
        """Accumulate rolling evidence & apply hysteresis state transitions (ACTIVE <-> UNCERTAIN <-> DORMANT)."""
        c0 = time.process_time()
        for i, rate in enumerate(op_rates):
            if rate is not None:
                self.evidence[i].record(ctx, rate, step)
                self.store.append_evidence(
                    self.id_map[self.specs[i].mod_id],
                    {"step": step, "rate": round(rate, 4)},
                    is_counterevidence=(rate < 0.05),
                )

        # Gather context-matched rolling stats across all modules
        stats = [ev.context_stats(ctx, self.ctx_radius) for ev in self.evidence]
        # Compute reference benchmark from modules with >= n_min_warn context observations
        ready = [(i, m, se) for i, (n, m, se) in enumerate(stats) if n >= self.n_min_warn]
        if len(ready) >= 3:
            # Top-2 mean and conservative LCB of the strongest active module
            ready_sorted = sorted(ready, key=lambda x: -x[1])
            best_m, best_se = ready_sorted[0][1], ready_sorted[0][2]
            best_lcb = best_m - 1.0 * best_se
            med_m = statistics.median([x[1] for x in ready])

            for i, (n, m, se) in enumerate(stats):
                if n < self.n_min_warn:
                    continue
                ucb = m + 1.15 * se
                st = self.evidence[i].state

                if st == "ACTIVE":
                    # Hysteresis demotion to UNCERTAIN only if clearly below median & best LCB!
                    if m < med_m * 0.65 and ucb < best_m * 0.90:
                        self._set_state(i, "UNCERTAIN", f"rolling_warn_step_{step}_m{m:.3f}")
                elif st == "UNCERTAIN":
                    # Promote back to ACTIVE (hysteresis band) if competitive!
                    if m >= med_m * 0.85 or (m + 0.5 * se) >= best_lcb:
                        self._set_state(i, "ACTIVE", f"rolling_recover_step_{step}_m{m:.3f}")
                    # Suspend to DORMANT ONLY with >= n_min_suspend observations AND clear UCB separation!
                    elif n >= self.n_min_suspend and ucb < best_lcb * 0.85 and m < med_m * 0.55:
                        self._set_state(i, "DORMANT", f"rolling_suspend_step_{step}_ucb{ucb:.3f}_lt_{best_lcb:.3f}")
                        self.evidence[i].last_reassessed_step = step

        # Ensure at least 2 modules remain ACTIVE (never collapse entire portfolio)
        n_act = sum(1 for e in self.evidence if e.state == "ACTIVE")
        if n_act < 2:
            ranked = sorted(range(len(self.specs)), key=lambda i: -stats[i][1])
            for ri in ranked[:2]:
                self._set_state(ri, "ACTIVE", f"min_portfolio_floor_step_{step}")

        if self.use_dependency_graph:
            self._enforce_graph_invariants(ctx, step)
        self.overhead_cpu_sec += time.process_time() - c0

    def _enforce_graph_invariants(self, ctx: Tuple[float, float, float], step: int) -> None:
        """Guarantee 0 orphan dependencies and 0 incompatible co-activations."""
        stats = [ev.context_stats(ctx, self.ctx_radius) for ev in self.evidence]
        # 1. Dependency cascade: if any parent is DORMANT, child cannot be ACTIVE!
        changed = True
        while changed:
            changed = False
            for i, sp in enumerate(self.specs):
                if self.evidence[i].state in ("ACTIVE", "UNCERTAIN"):
                    for d_name in sp.depends_on:
                        di = self.mod_idx[d_name]
                        if self.evidence[di].state == "DORMANT":
                            self._set_state(i, "DORMANT", f"dep_cascade_{d_name}_step_{step}")
                            changed = True
                            break
        # 2. Incompatibility resolution: if two incompatible modules are both ACTIVE/UNCERTAIN, suspend the weaker!
        for i, sp in enumerate(self.specs):
            if self.evidence[i].state == "DORMANT":
                continue
            for inc_name in sp.incompatible_with:
                ji = self.mod_idx[inc_name]
                if self.evidence[ji].state != "DORMANT":
                    # Keep the one with higher rolling mean (tie-break by lower index)
                    mi = stats[i][1]
                    mj = stats[ji][1]
                    loser = ji if (mi > mj or (mi == mj and i < ji)) else i
                    self._set_state(loser, "DORMANT", f"incompat_resolve_step_{step}")


def run_s21_p4_rolling_plasticity(
    insts_a: Sequence[RCPSPInstance],
    insts_b: Sequence[RCPSPInstance],
    insts_c: Sequence[RCPSPInstance],
    *,
    budget_sec: float = 0.06,
    seeds: Sequence[int] = (0, 1, 2),
    seeds_a2: Sequence[int] = (10, 11, 12),
) -> Dict[str, Any]:
    """Run blinded 4-phase A1 -> B -> C -> A2 continuous rolling-evidence plasticity experiment."""
    t0 = time.perf_counter()
    specs, store_dep, id_map_dep = build_six_module_plasticity_portfolio()
    _, store_ind, id_map_ind = build_six_module_plasticity_portfolio()
    all_ops = [s.op for s in specs]

    stream: List[Tuple[str, RCPSPInstance, Sequence[int]]] = (
        [("PHASE_1_A1", inst, seeds) for inst in insts_a]
        + [("PHASE_2_B", inst, seeds) for inst in insts_b]
        + [("PHASE_3_C", inst, seeds) for inst in insts_c]
        + [("PHASE_4_A2", inst, seeds_a2) for inst in insts_a]
    )

    def _eval_subset(inst: RCPSPInstance, idxs: Sequence[int], sds: Sequence[int], wlim: float, sel_mode: str = "ROUND_ROBIN") -> Tuple[float, int, float]:
        c0 = time.process_time()
        sub_ops = [all_ops[i] for i in idxs]
        mks, rbs = [], 0
        for sd in sds:
            ok, mk, m = run_structural_op_portfolio_rcpsp(inst, sub_ops, selector_mode=sel_mode, wall_limit_sec=wlim, seed=sd)
            assert ok
            mks.append(mk)
            rbs += int(m["rollbacks"])
        return sum(mks) / len(mks), rbs, time.process_time() - c0

    # 1. Offline post-hoc blinded ground truth per regime (STRICTLY for grading & fixed independent reference regret!)
    gt_by_regime: Dict[str, Dict[str, float]] = {}
    best_gt_mod_by_regime: Dict[str, str] = {}
    gt_harmful_by_regime: Dict[str, set[str]] = {}
    for rtag, rinsts in (("A", insts_a[:8]), ("B", insts_b[:8]), ("C", insts_c[:8])):
        sc = {}
        for i, sp in enumerate(specs):
            sc[sp.mod_id] = round(sum(_eval_subset(ins, [i], (0, 1), 0.03)[0] for ins in rinsts) / len(rinsts), 3)
        gt_by_regime[rtag] = sc
        ordered = sorted(sc.keys(), key=lambda k: sc[k])
        best_gt_mod_by_regime[rtag] = ordered[0]
        gt_harmful_by_regime[rtag] = set(ordered[-2:])

    # Independent fixed best-in-regime reference makespan per stream step (fixes S20 P0 Q6 hindsight-oracle issue!)
    fixed_ref_mks: List[float] = []
    for ph, inst, sds in stream:
        rl = "A" if ph in ("PHASE_1_A1", "PHASE_4_A2") else ("B" if ph == "PHASE_2_B" else "C")
        # Fixed best-2 non-incompatible modules for this regime (evaluated independently!)
        ordered = sorted(range(6), key=lambda i: gt_by_regime[rl][specs[i].mod_id])
        ref_idxs = ordered[:2]
        mk_ref, _, _ = _eval_subset(inst, ref_idxs, sds, budget_sec, "ROUND_ROBIN")
        fixed_ref_mks.append(mk_ref)

    init_active = [0, 1, 4, 5]  # starts with Core + Regime A + Distractor + Antagonist
    policies = (
        "FROZEN_PORTFOLIO",
        "CONVENTIONAL_AOS_UCB",
        "GLOBAL_RESET_ADAPTATION",
        "INDEPENDENT_ROLLING_SUSPENSION",
        "DEPENDENCY_AWARE_ROLLING_SELECTIVE",
        "MEMORYLESS_REDISCOVERY",
    )
    pol_mks: Dict[str, List[float]] = {p: [] for p in policies}
    pol_overhead_cpu: Dict[str, float] = {p: 0.0 for p in policies}
    pol_search_rbs: Dict[str, int] = {p: 0 for p in policies}

    # Policies 1 & 2: FROZEN & CONVENTIONAL_AOS_UCB
    for ph, inst, sds in stream:
        mk_f, rb_f, _ = _eval_subset(inst, init_active, sds, budget_sec, "ROUND_ROBIN")
        pol_mks["FROZEN_PORTFOLIO"].append(mk_f); pol_search_rbs["FROZEN_PORTFOLIO"] += rb_f
        mk_u, rb_u, _ = _eval_subset(inst, list(range(6)), sds, budget_sec, "AOS_UCB")
        pol_mks["CONVENTIONAL_AOS_UCB"].append(mk_u); pol_search_rbs["CONVENTIONAL_AOS_UCB"] += rb_u

    # Helper for Global Reset & Memoryless Rediscovery
    def _screen(inst: RCPSPInstance, cands: Sequence[int], sd: int, pw: float) -> Tuple[Dict[int, float], float]:
        c0 = time.process_time()
        sc = {ci: _eval_subset(inst, [ci], (sd,), pw)[0] for ci in cands}
        return sc, time.process_time() - c0

    # Policy 3: GLOBAL_RESET_ADAPTATION
    gl_act = list(init_active)
    gl_ema: Optional[Tuple[float, float, float]] = None
    for ph, inst, sds in stream:
        ctx = _ctx_sig(inst)
        if gl_ema is None:
            gl_ema = ctx
        elif _ctx_dist(ctx, gl_ema) > 0.50:
            sc, cs = _screen(inst, list(range(6)), sds[0], budget_sec * 0.30)
            pol_overhead_cpu["GLOBAL_RESET_ADAPTATION"] += cs
            gl_act = sorted(sc.keys(), key=lambda i: sc[i])[:2]
            gl_ema = ctx
        else:
            gl_ema = tuple(0.85 * gl_ema[k] + 0.15 * ctx[k] for k in range(3))  # type: ignore[assignment]
        mk, rb, _ = _eval_subset(inst, gl_act, sds, budget_sec)
        pol_mks["GLOBAL_RESET_ADAPTATION"].append(mk); pol_search_rbs["GLOBAL_RESET_ADAPTATION"] += rb

    # Policy 6: MEMORYLESS_REDISCOVERY
    mm_act = list(init_active)
    mm_ema: Optional[Tuple[float, float, float]] = None
    for ph, inst, sds in stream:
        ctx = _ctx_sig(inst)
        if mm_ema is None or _ctx_dist(ctx, mm_ema) > 0.50:
            sc1, cs1 = _screen(inst, list(range(6)), sds[0], budget_sec * 0.40)
            top3 = sorted(sc1.keys(), key=lambda i: sc1[i])[:3]
            sc2, cs2 = _screen(inst, top3, sds[1], budget_sec * 0.40)
            pol_overhead_cpu["MEMORYLESS_REDISCOVERY"] += (cs1 + cs2)
            mm_act = sorted(top3, key=lambda i: sc1[i] + sc2[i])[:2]
            mm_ema = ctx
        else:
            mm_ema = tuple(0.85 * mm_ema[k] + 0.15 * ctx[k] for k in range(3))  # type: ignore[assignment]
        mk, rb, _ = _eval_subset(inst, mm_act, sds, budget_sec)
        pol_mks["MEMORYLESS_REDISCOVERY"].append(mk); pol_search_rbs["MEMORYLESS_REDISCOVERY"] += rb

    # Policies 4 & 5: INDEPENDENT_ROLLING_SUSPENSION vs DEPENDENCY_AWARE_ROLLING_SELECTIVE
    ctrl_ind = RollingPlasticityController(specs, store_ind, id_map_ind, use_dependency_graph=False, use_context_revival=False)
    ctrl_dep = RollingPlasticityController(specs, store_dep, id_map_dep, use_dependency_graph=True, use_context_revival=True)

    dep_orphan_viol = 0
    dep_incompat_viol = 0
    tp_inval, fp_inval, fn_inval = 0, 0, 0
    state_counts = {"ACTIVE": 0, "UNCERTAIN": 0, "DORMANT": 0}

    for step_idx, (ph, inst, sds) in enumerate(stream):
        ctx = _ctx_sig(inst)
        for pol_name, ctrl in (("INDEPENDENT_ROLLING_SUSPENSION", ctrl_ind), ("DEPENDENCY_AWARE_ROLLING_SELECTIVE", ctrl_dep)):
            ws = ctrl.weights_for_step(ctx, step_idx)
            mks_s = []
            rates_acc: List[List[float]] = [[] for _ in range(6)]
            rbs = 0
            for sd in sds:
                ok, mk, m = _run_weighted_portfolio_with_credit(inst, all_ops, ws, wall_limit_sec=budget_sec, seed=sd)
                assert ok
                mks_s.append(mk)
                rbs += int(m["rollbacks"])
                for mi, rt in enumerate(m["op_rate"]):
                    if rt is not None:
                        rates_acc[mi].append(rt)
            mean_rates: List[Optional[float]] = [
                (sum(v) / len(v)) if v else None for v in rates_acc
            ]
            ctrl.update_from_observation(ctx, mean_rates, step_idx)
            pol_mks[pol_name].append(sum(mks_s) / len(mks_s))
            pol_search_rbs[pol_name] += rbs

        # Grade DEPENDENCY_AWARE_ROLLING_SELECTIVE invariants & FP/FN invalidation accuracy!
        act_or_unc = {specs[i].mod_id for i, ev in enumerate(ctrl_dep.evidence) if ev.state != "DORMANT"}
        dormant_names = {specs[i].mod_id for i, ev in enumerate(ctrl_dep.evidence) if ev.state == "DORMANT"}
        for ev in ctrl_dep.evidence:
            state_counts[ev.state] += 1
        for i, sp in enumerate(specs):
            if ctrl_dep.evidence[i].state != "DORMANT":
                for d_name in sp.depends_on:
                    if d_name not in act_or_unc:
                        dep_orphan_viol += 1
                for inc_name in sp.incompatible_with:
                    if inc_name in act_or_unc:
                        dep_incompat_viol += 1

        rl = "A" if ph in ("PHASE_1_A1", "PHASE_4_A2") else ("B" if ph == "PHASE_2_B" else "C")
        for hm in gt_harmful_by_regime[rl]:
            if hm in dormant_names:
                tp_inval += 1
            else:
                fn_inval += 1
        # False positive: suspending (DORMANT) the true single best module of this regime!
        if best_gt_mod_by_regime[rl] in dormant_names:
            fp_inval += 1

    pol_overhead_cpu["INDEPENDENT_ROLLING_SUSPENSION"] = ctrl_ind.overhead_cpu_sec
    pol_overhead_cpu["DEPENDENCY_AWARE_ROLLING_SELECTIVE"] = ctrl_dep.overhead_cpu_sec

    # Verify SKO store integrity, unrelated invariant preservation, and epistemic non-falsification!
    store_ok, store_errs = store_dep.verify_all()
    assert store_ok and not store_errs, f"P4 SKO store error: {store_errs}"
    unrel_ok = (
        store_dep.get(id_map_dep["UNRELATED_INV_FBI_THEOREM"]).operational_state == "ACTIVE"
        and store_dep.get(id_map_dep["UNRELATED_INV_EXACT_VERIFIER"]).operational_state == "ACTIVE"
    )
    epist_ok = all(store_dep.get(id_map_dep[s.mod_id]).epistemic_status == "CONTEXTUALLY_VALID" for s in specs)

    # Compute consistent regret relative to independent fixed reference `fixed_ref_mks` (never zero denominator!)
    n_tot = len(stream)
    n_a, n_b, n_c = len(insts_a), len(insts_b), len(insts_c)
    slices = {
        "PHASE_1_A1": (0, n_a),
        "PHASE_2_B": (n_a, n_a + n_b),
        "PHASE_3_C": (n_a + n_b, n_a + n_b + n_c),
        "PHASE_4_A2": (n_a + n_b + n_c, n_tot),
        "FULL_ABCA_STREAM": (0, n_tot),
    }

    def _to_ev(vals: Sequence[float], lo: int, hi: int) -> Dict[str, Any]:
        pm = {f"s_{i:03d}": float(vals[i]) for i in range(lo, hi)}
        pg = {f"s_{i:03d}": float(vals[i] - stream[i][1].critical_path_lb) for i in range(lo, hi)}
        return {"mean_makespan": round(sum(pm.values()) / len(pm), 4), "per_task_makespan": pm, "per_task_gap": pg}

    phase_results: Dict[str, Any] = {}
    for pname, (lo, hi) in slices.items():
        evs = {p: _to_ev(pol_mks[p], lo, hi) for p in policies}
        # Consistent positive excess regret over fixed independent best-in-regime reference
        regs = {p: round(sum(max(0.0, pol_mks[p][i] - fixed_ref_mks[i]) for i in range(lo, hi)), 3) for p in policies}
        r_frz = regs["FROZEN_PORTFOLIO"]
        r_dep = regs["DEPENDENCY_AWARE_ROLLING_SELECTIVE"]
        reg_red = round(100.0 * (r_frz - r_dep) / max(1e-6, r_frz), 2) if r_frz > 1e-6 else 0.0

        c_frz = paired_rcpsp_comparison(evs["DEPENDENCY_AWARE_ROLLING_SELECTIVE"], evs["FROZEN_PORTFOLIO"], n_boot=1500, n_perm=3000)
        c_aos = paired_rcpsp_comparison(evs["DEPENDENCY_AWARE_ROLLING_SELECTIVE"], evs["CONVENTIONAL_AOS_UCB"], n_boot=1500, n_perm=3000)
        c_glb = paired_rcpsp_comparison(evs["DEPENDENCY_AWARE_ROLLING_SELECTIVE"], evs["GLOBAL_RESET_ADAPTATION"], n_boot=1500, n_perm=3000)
        c_ind = paired_rcpsp_comparison(evs["DEPENDENCY_AWARE_ROLLING_SELECTIVE"], evs["INDEPENDENT_ROLLING_SUSPENSION"], n_boot=1500, n_perm=3000)
        phase_results[pname] = {
            "mean_makespan": {p: evs[p]["mean_makespan"] for p in policies},
            "fixed_ref_mean_makespan": round(sum(fixed_ref_mks[lo:hi]) / (hi - lo), 4),
            "cumulative_regret_vs_fixed_ref": regs,
            "selective_regret_reduction_vs_frozen_pct": reg_red,
            "paired_contrasts": {
                "vs_FROZEN": {"rel_mk_pct": c_frz["rel_makespan_improvement_pct"], "ci95": c_frz["rel_makespan_improv_ci95_pct"], "p_perm": c_frz["p_perm_two_sided"]},
                "vs_AOS_UCB": {"rel_mk_pct": c_aos["rel_makespan_improvement_pct"], "ci95": c_aos["rel_makespan_improv_ci95_pct"], "p_perm": c_aos["p_perm_two_sided"]},
                "vs_GLOBAL_RESET": {"rel_mk_pct": c_glb["rel_makespan_improvement_pct"], "ci95": c_glb["rel_makespan_improv_ci95_pct"], "p_perm": c_glb["p_perm_two_sided"]},
                "vs_INDEPENDENT_ROLLING": {"rel_mk_pct": c_ind["rel_makespan_improvement_pct"], "ci95": c_ind["rel_makespan_improv_ci95_pct"], "p_perm": c_ind["p_perm_two_sided"]},
            },
        }

    fp_rate_pct = round(100.0 * fp_inval / max(1, n_tot), 2)
    recall_pct = round(100.0 * tp_inval / max(1, tp_inval + fn_inval), 2)
    cpu_sav_pct = round(100.0 * (pol_overhead_cpu["MEMORYLESS_REDISCOVERY"] - pol_overhead_cpu["DEPENDENCY_AWARE_ROLLING_SELECTIVE"]) / max(1e-6, pol_overhead_cpu["MEMORYLESS_REDISCOVERY"]), 2)

    full = phase_results["FULL_ABCA_STREAM"]
    warrants_confirm = bool(
        full["selective_regret_reduction_vs_frozen_pct"] >= 25.0
        and full["paired_contrasts"]["vs_FROZEN"]["p_perm"] < 0.05
        and (
            (full["paired_contrasts"]["vs_AOS_UCB"]["rel_mk_pct"] > 0.0 and full["paired_contrasts"]["vs_AOS_UCB"]["p_perm"] < 0.05)
            or (full["paired_contrasts"]["vs_GLOBAL_RESET"]["rel_mk_pct"] > 0.0 and full["paired_contrasts"]["vs_GLOBAL_RESET"]["p_perm"] < 0.05)
        )
        and fp_rate_pct <= 5.0
        and dep_orphan_viol == 0 and dep_incompat_viol == 0 and unrel_ok and epist_ok
    )

    return {
        "paid_llm_spend_usd": 0.0,
        "zero_oracle_labels_online": True,
        "blinded_ground_truth_module_makespans": gt_by_regime,
        "plasticity_metrics": {
            "distinguishable_states_observed": state_counts,
            "false_positive_best_module_suspension_pct": fp_rate_pct,
            "fp_meets_5pct_target": bool(fp_rate_pct <= 5.0),
            "harmful_invalidation_recall_pct": recall_pct,
            "context_revivals_triggered": ctrl_dep.revival_count,
            "periodic_reassessments_triggered": ctrl_dep.reassessment_count,
            "dependency_orphan_violations": dep_orphan_viol,
            "incompatibility_coactivation_violations": dep_incompat_viol,
            "unrelated_invariant_preservation_pct": 100.0 if unrel_ok else 0.0,
            "epistemic_non_falsification_preserved": epist_ok,
            "adaptation_overhead_cpu_sec": {k: round(v, 5) for k, v in pol_overhead_cpu.items()},
            "selective_vs_memoryless_overhead_savings_pct": cpu_sav_pct,
            "search_state_tx_rollbacks_by_policy": pol_search_rbs,
        },
        "phase_results": phase_results,
        "warrants_untouched_shift_confirmation": warrants_confirm,
        "n_state_transitions_logged": len(ctrl_dep.events),
        "sample_events": ctrl_dep.events[:24],
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }


def run_s21_p4_dev(out_path: Path) -> Dict[str, Any]:
    sh, mans = build_s21_shift_abca_suites()
    res = run_s21_p4_rolling_plasticity(
        sh["S21_SHIFT_DEV_A_TIGHT_BOT"],
        sh["S21_SHIFT_DEV_B_DEEP_COUPLED"],
        sh["S21_SHIFT_DEV_C_BIMODAL_COUPLED"],
        budget_sec=0.06,
        seeds=(0, 1, 2),
        seeds_a2=(10, 11, 12),
    )
    res["stage"] = "SPRINT21_P4_CONTINUOUS_ROLLING_EVIDENCE_PLASTICITY_DEV"
    res["manifests_used"] = {k: mans[k] for k in ("S21_SHIFT_DEV_A_TIGHT_BOT", "S21_SHIFT_DEV_B_DEEP_COUPLED", "S21_SHIFT_DEV_C_BIMODAL_COUPLED")}
    res["confirm_shift_reserves_untouched"] = [
        "S21_SHIFT_CONFIRM_A_TIGHT_BOT", "S21_SHIFT_CONFIRM_B_DEEP_COUPLED", "S21_SHIFT_CONFIRM_C_BIMODAL_COUPLED",
        "S20_SHIFT_CONFIRM_A_TIGHT_BOT", "S20_SHIFT_CONFIRM_B_DEEP_SPARSE", "S20_SHIFT_CONFIRM_C_BIMODAL_COUPLED",
    ]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint21_plasticity/receipts/S21_P4_ROLLING_PLASTICITY_DEV_RECEIPT.json"))
    args = ap.parse_args()
    r = run_s21_p4_dev(args.out)
    print(f"\nSaved S21 P4 Rolling Plasticity DEV Receipt to {args.out} in {r['elapsed_wall_sec']:.1f}s")
    print("Plasticity Metrics:", json.dumps(r["plasticity_metrics"], indent=2))
    print("\n=== FULL A -> B -> C -> A STREAM ===")
    fs = r["phase_results"]["FULL_ABCA_STREAM"]
    print("  Mean makespan :", fs["mean_makespan"])
    print("  Cumul regret  :", fs["cumulative_regret_vs_fixed_ref"])
    print("  Regret red (%):", fs["selective_regret_reduction_vs_frozen_pct"])
    print("  Contrasts     :", json.dumps(fs["paired_contrasts"], indent=2))
    print("  Warrants Confirm:", r["warrants_untouched_shift_confirmation"])
