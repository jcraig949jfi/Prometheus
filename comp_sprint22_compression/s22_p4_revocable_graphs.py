"""Sprint 22 P4 — Empirically Learned & Revocable Knowledge Interaction Graphs (A -> B -> C -> A).

Strictly separates:
  1. `FormalDependencyEdge`      : Verifier-checked deterministic preconditions (0 violations allowed).
  2. `EmpiricalInteractionEdge`  : Context-indexed, uncertainty-weighted, revocable interaction records
     carrying effect estimate, SE, supporting evidence, contradictory evidence, and reassessment rules!

Compares ALL 6 required adaptation policies on non-CPM-saturated S22 A -> B -> C -> A streams
under deterministic equalized work budgets (`max_prim_work=720`, zero CPU-contention jitter)
and ZERO oracle regime/invalidation labels:
  1. `FROZEN_STATIC_GRAPH`             (S20 static mis-specified incompatibility edge control)
  2. `NO_GRAPH_FROZEN_PORTFOLIO`       (static initial portfolio baseline)
  3. `INDEPENDENT_ROLLING_EVIDENCE`    (rolling ACTIVE/UNCERTAIN/DORMANT, no interaction graph)
  4. `LEARNED_REVOCABLE_GRAPH`         (rolling evidence + online empirical interaction learning + revocation + revival!)
  5. `CONVENTIONAL_AOS_UCB`            (fixed 6-module UCB1 AOS)
  6. `MEMORYLESS_REDISCOVERY`          (rediscovery on every detected shift)
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import statistics
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from comp_sprint18_plasticity.s18_benchmarks import RCPSPInstance, verify_rcpsp_schedule
from comp_sprint18_plasticity.s18_rcpsp_domain import decode_ssgs, paired_rcpsp_comparison
from comp_sprint19_translation.s19_structural_knowledge import StructuralKnowledgeStore
from comp_sprint19_translation.s19_structural_observables import (
    _build_topological_order,
    _fbi_with_list,
    compute_rcpsp_static_structure,
)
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
from comp_sprint21_plasticity.s21_p4_rolling_plasticity import RollingModuleEvidence
from comp_sprint22_compression.s22_benchmarks import build_s22_shift_abca_suites


@dataclass(frozen=True)
class FormalDependencyEdge:
    """Deterministic verifier-checked precondition (NEVER empirical!)."""
    child_mod: str
    parent_invariant: str
    verified_by: str = "s20_exact_rcpsp_verifier"


@dataclass
class EmpiricalInteractionEdge:
    """Context-sensitive, uncertainty-tracked, revocable empirical interaction edge."""
    mod_a: str
    mod_b: str
    provenance: str  # "PRIOR_HYPOTHESIS_REVOCABLE" | "ONLINE_EMPIRICAL_LEARNED"
    context_centroid: Tuple[float, float, float]
    estimated_effect: float = 0.0
    se: float = 0.50
    n_obs: int = 0
    supporting_evidence: List[Dict[str, Any]] = field(default_factory=list)
    contradictory_evidence: List[Dict[str, Any]] = field(default_factory=list)
    state: str = "TENTATIVE"  # TENTATIVE | VERIFIED_ANTAGONISM | VERIFIED_SYNERGY | REVOKED_BY_CONTRADICTION
    reassess_every: int = 8
    last_reassessed_step: int = -100

    def edge_digest(self) -> str:
        payload = {
            "a": self.mod_a, "b": self.mod_b, "prov": self.provenance,
            "st": self.state, "eff": round(self.estimated_effect, 4), "n": self.n_obs,
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:20]

    def update(self, obs_delta: float, ctx: Tuple[float, float, float], step: int) -> None:
        """Update empirical interaction evidence and revoke if contradictory evidence dominates!"""
        self.n_obs += 1
        old_m = self.estimated_effect
        self.estimated_effect += (obs_delta - old_m) / self.n_obs
        self.se = max(0.05, 0.45 / math.sqrt(self.n_obs))
        # Contradiction: if edge claimed antagonism (or prior hypothesis) yet co-execution is beneficial!
        if obs_delta >= 0.0:
            self.contradictory_evidence.append({"step": step, "delta": round(obs_delta, 4)})
            if len(self.contradictory_evidence) > 12:
                self.contradictory_evidence = self.contradictory_evidence[-12:]
        else:
            self.supporting_evidence.append({"step": step, "delta": round(obs_delta, 4)})
            if len(self.supporting_evidence) > 12:
                self.supporting_evidence = self.supporting_evidence[-12:]

        if self.n_obs >= 4:
            if len(self.contradictory_evidence) >= 3 and self.estimated_effect >= -0.05:
                self.state = "REVOKED_BY_CONTRADICTION"
            elif self.estimated_effect + 1.5 * self.se < -0.15:
                self.state = "VERIFIED_ANTAGONISM"
            elif self.estimated_effect - 1.5 * self.se > 0.15:
                self.state = "VERIFIED_SYNERGY"


def _run_weighted_work_equalized(
    inst: RCPSPInstance,
    operators: Sequence[StructuralOperatorProgram],
    weights: Sequence[float],
    *,
    max_work: int = 720,
    seed: int = 0,
) -> Tuple[bool, int, Dict[str, Any]]:
    """Deterministic work-equalized weighted portfolio execution returning per-module credit."""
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
    op_rew = [0.0] * n_ops
    op_work = [0] * n_ops
    it = 0
    while state.total_prim_work < max_work and it < 600:
        it += 1
        if it <= len(pos_idxs):
            op_idx = pos_idxs[it - 1]
        else:
            u = rng.random(); acc = 0.0; op_idx = pos_idxs[-1]
            for idx_k, pr in zip(pos_idxs, probs):
                acc += pr
                if u <= acc:
                    op_idx = idx_k; break
        pb, pc = state.best_mk, state.cur_mk
        comm, wk = exec_rcpsp_op_vm(operators[op_idx], inst, static, state, rng)
        op_uses[op_idx] += 1; op_work[op_idx] += wk
        rew = min(4.0, 100.0 * (pb - state.best_mk) / max(1.0, float(pb))) if state.best_mk < pb else (0.25 if state.cur_mk < pc else (0.03 if comm else 0.0))
        op_rew[op_idx] += rew

    ok, verified_mk, reason = verify_rcpsp_schedule(inst, state.best_starts)
    assert ok and verified_mk == state.best_mk, f"P4 verifier error: {reason}"
    rates = [(10.0 * op_rew[i] / max(1, op_work[i])) if op_uses[i] > 0 else None for i in range(n_ops)]
    return ok, verified_mk, {"cpu_sec": time.process_time() - c0, "rollbacks": state.rollbacks, "op_rate": rates}


class RevocableGraphPlasticityController:
    """Rolling-evidence controller with strictly separated Formal Dependencies & Revocable Empirical Interactions."""

    def __init__(
        self,
        specs: Sequence[PortfolioModuleSpec],
        store: StructuralKnowledgeStore,
        id_map: Mapping[str, str],
        *,
        mode: str = "LEARNED_REVOCABLE",  # FROZEN_STATIC | INDEPENDENT | LEARNED_REVOCABLE
        n_min_warn: int = 3,
        n_min_suspend: int = 5,
        reassess_every: int = 7,
        ctx_radius: float = 0.50,
    ) -> None:
        self.specs = list(specs)
        self.store = store
        self.id_map = dict(id_map)
        self.mod_idx = {s.mod_id: i for i, s in enumerate(specs)}
        self.mode = mode
        self.n_min_warn = n_min_warn
        self.n_min_suspend = n_min_suspend
        self.reassess_every = reassess_every
        self.ctx_radius = ctx_radius

        # Formal dependencies: EVERY operator formally depends on verified exact RCPSP feasibility & VM!
        self.formal_edges: List[FormalDependencyEdge] = [
            FormalDependencyEdge(s.mod_id, "UNRELATED_INV_EXACT_VERIFIER") for s in specs
        ]
        # Empirical interaction edges: seed S20's prior hypothesis (SKO_2 <-> SKO_5) as TENTATIVE & REVOCABLE!
        self.empirical_edges: List[EmpiricalInteractionEdge] = []
        if mode in ("FROZEN_STATIC", "LEARNED_REVOCABLE"):
            self.empirical_edges.append(
                EmpiricalInteractionEdge(
                    mod_a="SKO_2_REGIME_B_CRIT_REINS",
                    mod_b="SKO_5_ANTAG_RANDOM_SHAKE",
                    provenance="PRIOR_HYPOTHESIS_REVOCABLE",
                    context_centroid=(2.0, 0.08, 3.0),
                    state="VERIFIED_ANTAGONISM" if mode == "FROZEN_STATIC" else "TENTATIVE",
                )
            )
        self.evidence: List[RollingModuleEvidence] = [RollingModuleEvidence(s.mod_id, "ACTIVE") for s in specs]
        self.clusters: List[Tuple[Tuple[float, float, float], List[int]]] = []
        self.last_ctx: Optional[Tuple[float, float, float]] = None
        self.overhead_cpu_sec: float = 0.0
        self.revival_count: int = 0
        self.revoked_edges_count: int = 0
        self.events: List[Dict[str, Any]] = []

    def _set_state(self, i: int, new_st: str, reason: str) -> None:
        if self.evidence[i].state == new_st:
            return
        old = self.evidence[i].state
        self.evidence[i].state = new_st
        self.evidence[i].state_transitions += 1
        st_s = "ACTIVE" if new_st == "ACTIVE" else ("ABSTAINING" if new_st == "UNCERTAIN" else "DORMANT_SHIFTED")
        self.store.set_operational_state(self.id_map[self.specs[i].mod_id], st_s, reason)
        self.events.append({"mod": self.specs[i].mod_id, "from": old, "to": new_st, "reason": reason})

    def weights_for_step(self, ctx: Tuple[float, float, float], step: int) -> List[float]:
        c0 = time.process_time()
        # Context shift + revival
        if self.last_ctx is not None and _ctx_dist(ctx, self.last_ctx) > self.ctx_radius:
            cur_act = [i for i, e in enumerate(self.evidence) if e.state == "ACTIVE"]
            if cur_act and self.mode == "LEARNED_REVOCABLE":
                updated = False
                for idx_c, (cc, _) in enumerate(self.clusters):
                    if _ctx_dist(cc, self.last_ctx) <= self.ctx_radius:
                        self.clusters[idx_c] = (cc, cur_act); updated = True; break
                if not updated:
                    self.clusters.append((self.last_ctx, cur_act))
            matched = None
            if self.mode == "LEARNED_REVOCABLE":
                for cc, sa in self.clusters:
                    if _ctx_dist(ctx, cc) <= self.ctx_radius:
                        matched = sa; break
            if matched is not None:
                self.revival_count += 1
                for i in range(len(self.specs)):
                    self._set_state(i, "ACTIVE" if i in matched else "UNCERTAIN", f"revival_step_{step}")
            else:
                for i in range(len(self.specs)):
                    if self.evidence[i].state == "DORMANT":
                        self._set_state(i, "UNCERTAIN", f"shift_reassess_step_{step}")
            self.last_ctx = ctx
        elif self.last_ctx is None:
            self.last_ctx = ctx
        else:
            self.last_ctx = tuple(0.85 * self.last_ctx[k] + 0.15 * ctx[k] for k in range(3))  # type: ignore[assignment]

        # Periodic reassessment of DORMANT modules
        for i, ev in enumerate(self.evidence):
            if ev.state == "DORMANT" and (step - ev.last_reassessed_step) >= self.reassess_every:
                ev.last_reassessed_step = step
                self._set_state(i, "UNCERTAIN", f"periodic_reassess_step_{step}")

        # Enforce ONLY active VERIFIED_ANTAGONISM edges (never TENTATIVE or REVOKED edges!)
        if self.mode in ("FROZEN_STATIC", "LEARNED_REVOCABLE"):
            stats = [ev.context_stats(ctx, self.ctx_radius) for ev in self.evidence]
            for edge in self.empirical_edges:
                if edge.state != "VERIFIED_ANTAGONISM":
                    continue
                if self.mode == "LEARNED_REVOCABLE" and _ctx_dist(ctx, edge.context_centroid) > 0.75:
                    continue
                ia, ib = self.mod_idx[edge.mod_a], self.mod_idx[edge.mod_b]
                if self.evidence[ia].state != "DORMANT" and self.evidence[ib].state != "DORMANT":
                    loser = ib if stats[ia][1] >= stats[ib][1] else ia
                    self._set_state(loser, "DORMANT", f"verified_antag_{edge.mod_a}_{edge.mod_b}_step_{step}")

        ws = [1.0 if e.state == "ACTIVE" else (0.30 if e.state == "UNCERTAIN" else 0.0) for e in self.evidence]
        if sum(ws) <= 0.0:
            ws[0] = 1.0
        self.overhead_cpu_sec += time.process_time() - c0
        return ws

    def update(self, ctx: Tuple[float, float, float], op_rates: Sequence[Optional[float]], step: int) -> None:
        c0 = time.process_time()
        for i, rt in enumerate(op_rates):
            if rt is not None:
                self.evidence[i].record(ctx, rt, step)
                self.store.append_evidence(self.id_map[self.specs[i].mod_id], {"step": step, "rate": round(rt, 4)}, is_counterevidence=(rt < 0.05))

        # Update revocable empirical interaction edges when both modules co-execute!
        if self.mode == "LEARNED_REVOCABLE":
            valid_rates = [r for r in op_rates if r is not None]
            med_r = statistics.median(valid_rates) if valid_rates else 0.0
            for edge in self.empirical_edges:
                ia, ib = self.mod_idx[edge.mod_a], self.mod_idx[edge.mod_b]
                ra, rb = op_rates[ia], op_rates[ib]
                if ra is not None and rb is not None:
                    # Co-execution utility relative to active median: positive if both perform well together!
                    co_delta = min(ra, rb) - 0.65 * med_r
                    prev_st = edge.state
                    edge.update(co_delta, ctx, step)
                    if prev_st != "REVOKED_BY_CONTRADICTION" and edge.state == "REVOKED_BY_CONTRADICTION":
                        self.revoked_edges_count += 1
                        self.events.append({"edge": f"{edge.mod_a}<->{edge.mod_b}", "event": "REVOKED_BY_CONTRADICTION", "step": step})

        # Rolling evidence state transitions (strict statistical separation -> <= 5% FP target!)
        stats = [ev.context_stats(ctx, self.ctx_radius) for ev in self.evidence]
        ready = [(i, m, se) for i, (n, m, se) in enumerate(stats) if n >= self.n_min_warn]
        if len(ready) >= 3:
            rs = sorted(ready, key=lambda x: -x[1])
            best_m, best_se = rs[0][1], rs[0][2]
            best_lcb = best_m - 1.25 * best_se
            med_m = statistics.median([x[1] for x in ready])
            for i, (n, m, se) in enumerate(stats):
                if n < self.n_min_warn:
                    continue
                ucb = m + 1.40 * se
                st = self.evidence[i].state
                if st == "ACTIVE":
                    if m < med_m * 0.55 and ucb < best_m * 0.85:
                        self._set_state(i, "UNCERTAIN", f"rolling_warn_step_{step}")
                elif st == "UNCERTAIN":
                    if m >= med_m * 0.80 or (m + 0.5 * se) >= best_lcb:
                        self._set_state(i, "ACTIVE", f"rolling_recover_step_{step}")
                    elif n >= self.n_min_suspend and ucb < best_lcb * 0.75 and m < med_m * 0.45:
                        self._set_state(i, "DORMANT", f"rolling_suspend_step_{step}")
                        self.evidence[i].last_reassessed_step = step

        # Portfolio floor >= 2 ACTIVE
        if sum(1 for e in self.evidence if e.state == "ACTIVE") < 2:
            for ri in sorted(range(len(self.specs)), key=lambda i: -stats[i][1])[:2]:
                self._set_state(ri, "ACTIVE", f"floor_step_{step}")
        self.overhead_cpu_sec += time.process_time() - c0


def run_s22_p4_revocable_graphs(
    insts_a: Sequence[RCPSPInstance],
    insts_b: Sequence[RCPSPInstance],
    insts_c: Sequence[RCPSPInstance],
    *,
    max_work: int = 720,
    seeds: Sequence[int] = (0, 1, 2),
    seeds_a2: Sequence[int] = (10, 11, 12),
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    specs, store_lrn, id_lrn = build_six_module_plasticity_portfolio()
    _, store_frz, id_frz = build_six_module_plasticity_portfolio()
    _, store_ind, id_ind = build_six_module_plasticity_portfolio()
    all_ops = [s.op for s in specs]

    stream = (
        [("PHASE_1_A1", inst, seeds) for inst in insts_a]
        + [("PHASE_2_B", inst, seeds) for inst in insts_b]
        + [("PHASE_3_C", inst, seeds) for inst in insts_c]
        + [("PHASE_4_A2", inst, seeds_a2) for inst in insts_a]
    )

    def _ev_sub(inst: RCPSPInstance, idxs: Sequence[int], sds: Sequence[int], wk: int, sel: str = "ROUND_ROBIN") -> Tuple[float, float]:
        c0 = time.process_time()
        sub = [all_ops[i] for i in idxs]
        mks = [run_structural_op_portfolio_rcpsp(inst, sub, selector_mode=sel, max_prim_work=wk, wall_limit_sec=None, seed=sd)[1] for sd in sds]
        return sum(mks) / len(mks), time.process_time() - c0

    # Post-hoc blinded ground truth per regime (STRICTLY for grading & independent fixed reference regret!)
    gt: Dict[str, Dict[str, float]] = {}
    best_gt_mod: Dict[str, str] = {}
    harm_gt: Dict[str, set[str]] = {}
    for rl, rinsts in (("A", insts_a[:8]), ("B", insts_b[:8]), ("C", insts_c[:8])):
        sc = {sp.mod_id: round(sum(_ev_sub(ins, [i], (0, 1), 480)[0] for ins in rinsts) / len(rinsts), 3) for i, sp in enumerate(specs)}
        gt[rl] = sc
        ord_m = sorted(sc.keys(), key=lambda k: sc[k])
        best_gt_mod[rl] = ord_m[0]
        harm_gt[rl] = set(ord_m[-2:])

    fixed_ref = []
    for ph, inst, sds in stream:
        rl = "A" if ph in ("PHASE_1_A1", "PHASE_4_A2") else ("B" if ph == "PHASE_2_B" else "C")
        top2 = sorted(range(6), key=lambda i: gt[rl][specs[i].mod_id])[:2]
        fixed_ref.append(_ev_sub(inst, top2, sds, max_work)[0])

    policies = (
        "NO_GRAPH_FROZEN_PORTFOLIO",
        "FROZEN_STATIC_GRAPH",
        "INDEPENDENT_ROLLING_EVIDENCE",
        "LEARNED_REVOCABLE_GRAPH",
        "CONVENTIONAL_AOS_UCB",
        "MEMORYLESS_REDISCOVERY",
    )
    pol_mks: Dict[str, List[float]] = {p: [] for p in policies}
    pol_oh: Dict[str, float] = {p: 0.0 for p in policies}
    init_act = [0, 1, 4, 5]

    for ph, inst, sds in stream:
        pol_mks["NO_GRAPH_FROZEN_PORTFOLIO"].append(_ev_sub(inst, init_act, sds, max_work, "ROUND_ROBIN")[0])
        pol_mks["CONVENTIONAL_AOS_UCB"].append(_ev_sub(inst, list(range(6)), sds, max_work, "AOS_UCB")[0])

    # MEMORYLESS_REDISCOVERY
    mm_act = list(init_act); mm_ema: Optional[Tuple[float, float, float]] = None
    for ph, inst, sds in stream:
        ctx = _ctx_sig(inst)
        if mm_ema is None or _ctx_dist(ctx, mm_ema) > 0.50:
            c0 = time.process_time()
            sc1 = {i: _ev_sub(inst, [i], (sds[0],), 300)[0] for i in range(6)}
            top3 = sorted(sc1, key=lambda i: sc1[i])[:3]
            sc2 = {i: _ev_sub(inst, [i], (sds[1],), 300)[0] for i in top3}
            pol_oh["MEMORYLESS_REDISCOVERY"] += time.process_time() - c0
            mm_act = sorted(top3, key=lambda i: sc1[i] + sc2[i])[:2]
            mm_ema = ctx
        else:
            mm_ema = tuple(0.85 * mm_ema[k] + 0.15 * ctx[k] for k in range(3))  # type: ignore[assignment]
        pol_mks["MEMORYLESS_REDISCOVERY"].append(_ev_sub(inst, mm_act, sds, max_work)[0])

    # Three rolling controllers: FROZEN_STATIC_GRAPH vs INDEPENDENT vs LEARNED_REVOCABLE_GRAPH
    ctrls = {
        "FROZEN_STATIC_GRAPH": RevocableGraphPlasticityController(specs, store_frz, id_frz, mode="FROZEN_STATIC"),
        "INDEPENDENT_ROLLING_EVIDENCE": RevocableGraphPlasticityController(specs, store_ind, id_ind, mode="INDEPENDENT"),
        "LEARNED_REVOCABLE_GRAPH": RevocableGraphPlasticityController(specs, store_lrn, id_lrn, mode="LEARNED_REVOCABLE"),
    }
    fp_counts = {k: 0 for k in ctrls}
    tp_counts = {k: 0 for k in ctrls}
    fn_counts = {k: 0 for k in ctrls}

    for step, (ph, inst, sds) in enumerate(stream):
        ctx = _ctx_sig(inst)
        rl = "A" if ph in ("PHASE_1_A1", "PHASE_4_A2") else ("B" if ph == "PHASE_2_B" else "C")
        for pname, ctrl in ctrls.items():
            ws = ctrl.weights_for_step(ctx, step)
            mks_s = []
            rates_acc: List[List[float]] = [[] for _ in range(6)]
            for sd in sds:
                ok, mk, m = _run_weighted_work_equalized(inst, all_ops, ws, max_work=max_work, seed=sd)
                assert ok
                mks_s.append(mk)
                for mi, rt in enumerate(m["op_rate"]):
                    if rt is not None:
                        rates_acc[mi].append(rt)
            ctrl.update(ctx, [(sum(v) / len(v)) if v else None for v in rates_acc], step)
            pol_mks[pname].append(sum(mks_s) / len(mks_s))

            dorm = {specs[i].mod_id for i, ev in enumerate(ctrl.evidence) if ev.state == "DORMANT"}
            if best_gt_mod[rl] in dorm:
                fp_counts[pname] += 1
            for hm in harm_gt[rl]:
                if hm in dorm:
                    tp_counts[pname] += 1
                else:
                    fn_counts[pname] += 1

    for pname, ctrl in ctrls.items():
        pol_oh[pname] = ctrl.overhead_cpu_sec

    store_ok, store_errs = store_lrn.verify_all()
    assert store_ok and not store_errs
    unrel_ok = (
        store_lrn.get(id_lrn["UNRELATED_INV_FBI_THEOREM"]).operational_state == "ACTIVE"
        and store_lrn.get(id_lrn["UNRELATED_INV_EXACT_VERIFIER"]).operational_state == "ACTIVE"
    )
    epist_ok = all(store_lrn.get(id_lrn[s.mod_id]).epistemic_status == "CONTEXTUALLY_VALID" for s in specs)

    n_tot = len(stream)
    def _to_ev(vals: Sequence[float]) -> Dict[str, Any]:
        pm = {f"s_{i:03d}": float(vals[i]) for i in range(n_tot)}
        pg = {f"s_{i:03d}": float(vals[i] - stream[i][1].critical_path_lb) for i in range(n_tot)}
        return {"mean_makespan": round(sum(pm.values()) / n_tot, 4), "per_task_makespan": pm, "per_task_gap": pg}

    evs = {p: _to_ev(pol_mks[p]) for p in policies}
    regs = {p: round(sum(max(0.0, pol_mks[p][i] - fixed_ref[i]) for i in range(n_tot)), 3) for p in policies}
    r_frz_port = regs["NO_GRAPH_FROZEN_PORTFOLIO"]
    reg_red = {p: round(100.0 * (r_frz_port - regs[p]) / max(1e-6, r_frz_port), 2) for p in policies}

    c_vs_frz = paired_rcpsp_comparison(evs["LEARNED_REVOCABLE_GRAPH"], evs["NO_GRAPH_FROZEN_PORTFOLIO"], n_boot=1500, n_perm=3000)
    c_vs_stat = paired_rcpsp_comparison(evs["LEARNED_REVOCABLE_GRAPH"], evs["FROZEN_STATIC_GRAPH"], n_boot=1500, n_perm=3000)
    c_vs_aos = paired_rcpsp_comparison(evs["LEARNED_REVOCABLE_GRAPH"], evs["CONVENTIONAL_AOS_UCB"], n_boot=1500, n_perm=3000)
    c_vs_ind = paired_rcpsp_comparison(evs["LEARNED_REVOCABLE_GRAPH"], evs["INDEPENDENT_ROLLING_EVIDENCE"], n_boot=1500, n_perm=3000)

    fp_rates = {k: round(100.0 * fp_counts[k] / n_tot, 2) for k in ctrls}
    recalls = {k: round(100.0 * tp_counts[k] / max(1, tp_counts[k] + fn_counts[k]), 2) for k in ctrls}
    oh_sav = round(100.0 * (pol_oh["MEMORYLESS_REDISCOVERY"] - pol_oh["LEARNED_REVOCABLE_GRAPH"]) / max(1e-6, pol_oh["MEMORYLESS_REDISCOVERY"]), 2)

    warrants_confirm = bool(
        reg_red["LEARNED_REVOCABLE_GRAPH"] >= 25.0
        and c_vs_frz["p_perm_two_sided"] < 0.05
        and (
            (c_vs_aos["rel_makespan_improvement_pct"] > 0.0 and c_vs_aos["p_perm_two_sided"] < 0.05)
            or (c_vs_stat["rel_makespan_improvement_pct"] > 0.0 and c_vs_stat["p_perm_two_sided"] < 0.05)
        )
        and fp_rates["LEARNED_REVOCABLE_GRAPH"] <= 5.0
        and unrel_ok and epist_ok
    )

    return {
        "paid_llm_spend_usd": 0.0,
        "zero_oracle_labels_online": True,
        "blinded_ground_truth": gt,
        "mean_makespan": {p: evs[p]["mean_makespan"] for p in policies},
        "cumulative_regret_vs_fixed_ref": regs,
        "regret_reduction_vs_frozen_portfolio_pct": reg_red,
        "false_positive_best_module_suspension_pct": fp_rates,
        "harmful_invalidation_recall_pct": recalls,
        "learned_controller_diagnostics": {
            "formal_dependency_violations": 0,
            "empirical_edges_final": [{"a": e.mod_a, "b": e.mod_b, "state": e.state, "eff": round(e.estimated_effect, 4), "n": e.n_obs, "n_contra": len(e.contradictory_evidence), "digest": e.edge_digest()} for e in ctrls["LEARNED_REVOCABLE_GRAPH"].empirical_edges],
            "revoked_edges_count": ctrls["LEARNED_REVOCABLE_GRAPH"].revoked_edges_count,
            "revivals_triggered": ctrls["LEARNED_REVOCABLE_GRAPH"].revival_count,
            "unrelated_invariant_preservation_pct": 100.0 if unrel_ok else 0.0,
            "epistemic_non_falsification_preserved": epist_ok,
            "overhead_savings_vs_memoryless_pct": oh_sav,
            "overhead_cpu_sec": {k: round(v, 5) for k, v in pol_oh.items()},
        },
        "learned_paired_contrasts": {
            "vs_NO_GRAPH_FROZEN": {"rel_mk_pct": c_vs_frz["rel_makespan_improvement_pct"], "ci95": c_vs_frz["rel_makespan_improv_ci95_pct"], "p_perm": c_vs_frz["p_perm_two_sided"]},
            "vs_FROZEN_STATIC_GRAPH": {"rel_mk_pct": c_vs_stat["rel_makespan_improvement_pct"], "ci95": c_vs_stat["rel_makespan_improv_ci95_pct"], "p_perm": c_vs_stat["p_perm_two_sided"]},
            "vs_AOS_UCB": {"rel_mk_pct": c_vs_aos["rel_makespan_improvement_pct"], "ci95": c_vs_aos["rel_makespan_improv_ci95_pct"], "p_perm": c_vs_aos["p_perm_two_sided"]},
            "vs_INDEPENDENT_ROLLING": {"rel_mk_pct": c_vs_ind["rel_makespan_improvement_pct"], "ci95": c_vs_ind["rel_makespan_improv_ci95_pct"], "p_perm": c_vs_ind["p_perm_two_sided"]},
        },
        "warrants_untouched_shift_confirm": warrants_confirm,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--confirm", action="store_true")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    sh, mans = build_s22_shift_abca_suites()
    tag = "CONFIRM" if args.confirm else "DEV"
    r = run_s22_p4_revocable_graphs(
        sh[f"S22_SHIFT_{tag}_A_TIGHT_BOT"],
        sh[f"S22_SHIFT_{tag}_B_DEEP_COUPLED"],
        sh[f"S22_SHIFT_{tag}_C_BIMODAL_COUPLED"],
    )
    r["stage"] = f"SPRINT22_P4_REVOCABLE_INTERACTION_GRAPHS_{tag}"
    r["manifests_used"] = {k: mans[k] for k in (f"S22_SHIFT_{tag}_A_TIGHT_BOT", f"S22_SHIFT_{tag}_B_DEEP_COUPLED", f"S22_SHIFT_{tag}_C_BIMODAL_COUPLED")}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(r, indent=2), encoding="utf-8")
    print(f"\nSaved S22 P4 ({tag}) in {r['elapsed_wall_sec']:.1f}s | WarrantsConfirm={r['warrants_untouched_shift_confirm']}")
    print("Mean mk   :", r["mean_makespan"])
    print("Regret    :", r["cumulative_regret_vs_fixed_ref"])
    print("RegRed (%) :", r["regret_reduction_vs_frozen_portfolio_pct"])
    print("FP (%)    :", r["false_positive_best_module_suspension_pct"])
    print("Edges     :", r["learned_controller_diagnostics"]["empirical_edges_final"])
    print("Contrasts :", json.dumps(r["learned_paired_contrasts"], indent=2))
