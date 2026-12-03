"""Sprint 18 P1 — Policy-Versioned Adaptive Transition Observatory ($0.00 Spend).

Replaces Sprint 17's static $S_0$-only observation table with policy-versioned counterfactual
observations bound to the exact executable architecture digest (`source_policy_digest`):
  1. Tracks failure-landscape signatures (`per_family_solve_rate`, stagnation profile,
     hook firing rates, remaining violations) per executable architecture version.
  2. Quantifies failure-landscape drift (`overall_drift`, `per_hook_drift`) whenever verified
     composition evolves $S_{t-1} -> S_t$.
  3. Benchmarks FOUR observation refresh policies under STRICTLY MATCHED TOTAL CPU BUDGETS
     (explicitly charging every millisecond of observation generation against search budget!):
       - `FROZEN_OBS`      : observe once at $S_0$, never refresh (0 refresh CPU, growing staleness)
       - `FULL_REFRESH`    : re-observe all 5 hooks at every cycle (0 staleness, high observation tax)
       - `PARTIAL_REFRESH` : re-observe only the top-2 drifted hooks at every cycle
       - `ADAPTIVE_REFRESH`: skip refresh when `overall_drift < tau`; targeted refresh of drifted
                             hooks only when `overall_drift >= tau`
"""
from __future__ import annotations

import hashlib
import json
import random
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from comp_sprint16_transitions.s16_offline_signal_audit import (
    fit_l2_linear_scorer,
    task_clustered_bootstrap_eval,
)
from comp_sprint17_composition.s17_benchmarks import SATInstance
from comp_sprint17_composition.s17_modular_solver import (
    DEFAULT_BASE_NOISE,
    ESCAPE_MIN_STAG_STEPS,
    HOOK_SCHEMAS,
    RESTART_MIN_COOLDOWN,
    S17_HARNESS_SEAL_SHA256,
    ResidualHookBundle,
    evaluate_solver_suite,
    init_unified_state,
    run_modular_sat_solver,
    step_modular_sat,
)
from comp_sprint17_composition.s17_residual_observatory import (
    CANDIDATE_VARYING_FEATURES,
    _rollout_ab_multi,
)
from comp_sprint18_plasticity.s18_benchmarks import build_s18_sat_suites

OBS_HOOKS = ("tie_break", "exploration_schedule", "clause_weight", "restart_policy", "multi_step_escape")


def policy_architecture_digest(domain_name: str, hooks_raw: Mapping[str, str], harness_seal: str = S17_HARNESS_SEAL_SHA256) -> str:
    payload = {
        "domain": domain_name,
        "harness_seal": harness_seal,
        "hooks": {k: hooks_raw[k] for k in sorted(hooks_raw)},
    }
    return "pol_" + hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:24]


@dataclass(frozen=True)
class FailureLandscapeSignature:
    policy_digest: str
    domain_name: str
    solve_rate: float
    par2_sec: float
    mean_flips: float
    mean_stag_on_probe: float
    per_family_solve_rate: Dict[str, float]
    hook_firing_rates: Dict[str, float]
    probe_cpu_sec: float


@dataclass(frozen=True)
class PolicyVersionedObservation:
    obs_id: str
    domain_name: str
    source_policy_digest: str
    benchmark_manifest_sha256: str
    validity_scope: Dict[str, Any]
    landscape_signature: FailureLandscapeSignature
    hook_top_weights: Dict[str, List[Tuple[str, float]]]
    hook_sample_counts: Dict[str, int]
    hook_dataset_digests: Dict[str, str]
    observation_cpu_sec: float
    refresh_mode: str
    refreshed_hooks: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def probe_sat_failure_landscape(
    instances: Sequence[SATInstance],
    hooks_raw: Mapping[str, str],
    *,
    wall_limit_sec: float = 0.04,
    seeds: Sequence[int] = (0, 1),
) -> FailureLandscapeSignature:
    """Cheap O(1)-instrumented failure-landscape signature for an executable SAT architecture."""
    c0 = time.process_time()
    p_dig = policy_architecture_digest("barthel_3sat", hooks_raw)
    bundle = (
        ResidualHookBundle.from_dsl_expressions(hooks_raw, base_noise=DEFAULT_BASE_NOISE)
        if hooks_raw
        else ResidualHookBundle(base_noise=DEFAULT_BASE_NOISE)
    )
    ev = evaluate_solver_suite(
        instances,
        lambda inst, sd: run_modular_sat_solver(inst, hooks=bundle, wall_limit_sec=wall_limit_sec, seed=sd),
        wall_limit_sec=wall_limit_sec,
        seeds=seeds,
        n_boot=50,
    )
    # Estimate hook-triggering & stagnation frequencies across a fast 400-step probe on first 6 instances
    stag_sum = 0.0
    stag_cnt = 0
    hook_fires = {h: 0 for h in OBS_HOOKS}
    tot_steps = 0
    for inst in instances[:6]:
        st, rng = init_unified_state(inst, seed=3)
        ctrs = {"candidate_inspections": 0, "hook_calls": 0, "invalid_hook_outputs": 0, "clamped_hook_outputs": 0}
        for _ in range(400):
            if not st.unsat_list:
                break
            ci = st.unsat_list[0]
            a, b, c = inst.clauses[ci]
            cv = (abs(a), abs(b), abs(c))
            br = (st.fast_break_and_age(cv[0])[0], st.fast_break_and_age(cv[1])[0], st.fast_break_and_age(cv[2])[0])
            n_zero = sum(1 for x in br if x == 0)
            mb = min(br)
            if n_zero >= 2 or (n_zero == 0 and sum(1 for x in br if x == mb) >= 2):
                hook_fires["tie_break"] += 1
            if n_zero == 0:
                hook_fires["exploration_schedule"] += 1
                if st.stag_steps >= ESCAPE_MIN_STAG_STEPS:
                    hook_fires["multi_step_escape"] += 1
            if st.stag_steps >= 20:
                hook_fires["clause_weight"] += 1
            if st.steps_since_restart >= RESTART_MIN_COOLDOWN:
                hook_fires["restart_policy"] += 1
            stag_sum += st.stag_steps
            stag_cnt += 1
            tot_steps += 1
            step_modular_sat(st, rng, bundle, ctrs)

    rates = {h: round(hook_fires[h] / max(1, tot_steps), 4) for h in OBS_HOOKS}
    return FailureLandscapeSignature(
        policy_digest=p_dig,
        domain_name="barthel_3sat",
        solve_rate=float(ev["solve_rate"]),
        par2_sec=float(ev["par2_sec"]),
        mean_flips=float(ev["mean_flips_per_run"]),
        mean_stag_on_probe=round(stag_sum / max(1, stag_cnt), 2),
        per_family_solve_rate=dict(ev["per_family_solve_rate"]),
        hook_firing_rates=rates,
        probe_cpu_sec=round(time.process_time() - c0, 4),
    )


def compute_landscape_drift(
    prev_sig: FailureLandscapeSignature,
    cur_sig: FailureLandscapeSignature,
) -> Tuple[float, Dict[str, float]]:
    """Compute bounded [0, 1] overall failure-landscape drift and per-hook drift scores."""
    fams = sorted(set(prev_sig.per_family_solve_rate.keys()) | set(cur_sig.per_family_solve_rate.keys()))
    fam_l1 = sum(
        abs(prev_sig.per_family_solve_rate.get(f, 0.0) - cur_sig.per_family_solve_rate.get(f, 0.0))
        for f in fams
    ) / max(1, len(fams))
    par2_rel = abs(prev_sig.par2_sec - cur_sig.par2_sec) / max(1e-6, prev_sig.par2_sec)
    stag_rel = abs(prev_sig.mean_stag_on_probe - cur_sig.mean_stag_on_probe) / max(1.0, prev_sig.mean_stag_on_probe)

    per_hook: Dict[str, float] = {}
    for h in OBS_HOOKS:
        r_prev = prev_sig.hook_firing_rates.get(h, 0.0)
        r_cur = cur_sig.hook_firing_rates.get(h, 0.0)
        # Combine direct firing-rate shift + stagnation/regime sensitivity
        raw_d = abs(r_cur - r_prev) + 0.35 * fam_l1 + (0.25 * min(1.0, stag_rel) if h in ("restart_policy", "multi_step_escape", "clause_weight", "exploration_schedule") else 0.0)
        per_hook[h] = round(min(1.0, raw_d), 4)

    overall = min(1.0, 0.40 * fam_l1 + 0.35 * min(1.0, par2_rel) + 0.25 * min(1.0, stag_rel))
    return round(overall, 4), per_hook


def collect_policy_versioned_counterfactuals(
    instances: Sequence[SATInstance],
    hooks_raw: Mapping[str, str],
    *,
    hooks_to_collect: Sequence[str] = OBS_HOOKS,
    seed_base: int = 20261202,
    samples_per_inst: int = 6,
    n_rollouts: int = 2,
) -> Tuple[Dict[str, List[Dict[str, Any]]], float]:
    """Collect counterfactual intervention traces UNDER THE CURRENT EVOLVED POLICY `hooks_raw`."""
    c0 = time.process_time()
    wanted = set(hooks_to_collect)
    bundle = (
        ResidualHookBundle.from_dsl_expressions(hooks_raw, base_noise=DEFAULT_BASE_NOISE)
        if hooks_raw
        else ResidualHookBundle(base_noise=DEFAULT_BASE_NOISE)
    )
    ds: Dict[str, List[Dict[str, Any]]] = {h: [] for h in wanted}

    for idx_i, inst in enumerate(instances):
        st, rng = init_unified_state(inst, seed=idx_i + (seed_base % 991))
        ctrs = {"candidate_inspections": 0, "hook_calls": 0, "invalid_hook_outputs": 0, "clamped_hook_outputs": 0}
        counts = {h: 0 for h in wanted}

        # Warm up under the CURRENT evolved policy bundle!
        for _ in range(100):
            if not st.unsat_list:
                break
            step_modular_sat(st, rng, bundle, ctrs)

        for pstep in range(2400):
            if not st.unsat_list:
                break
            if all(counts[h] >= samples_per_inst for h in wanted):
                break
            ci = st.unsat_list[rng.randrange(len(st.unsat_list))]
            a, b, c = inst.clauses[ci]
            c_vars = (abs(a), abs(b), abs(c))
            b0, a0 = st.fast_break_and_age(c_vars[0])
            b1, a1 = st.fast_break_and_age(c_vars[1])
            b2, a2 = st.fast_break_and_age(c_vars[2])
            breaks = (b0, b1, b2)
            ages = (a0, a1, a2)
            zeros = [i for i in (0, 1, 2) if breaks[i] == 0]
            mb = min(breaks)
            mins = [i for i in (0, 1, 2) if breaks[i] == mb]

            if "tie_break" in wanted and counts["tie_break"] < samples_per_inst and (pstep % 23 == 0) and (len(zeros) >= 2 or (not zeros and len(mins) >= 2)):
                tied = zeros if len(zeros) >= 2 else mins
                gid = f"{inst.task_id}_tb_{counts['tie_break']}"
                f_seed = seed_base ^ (idx_i * 7919 + counts["tie_break"] * 131 + 11)
                outs = {}
                fmap = {}
                for i in tied:
                    fmap[i] = st.full_candidate_features(c_vars[i], ci, include_second=True)
                    ch = st.clone()
                    ch.flip(c_vars[i])
                    outs[i] = _rollout_ab_multi(ch, horizon=70, seed=f_seed, n_rollouts=n_rollouts, hooks=bundle)
                scs = {i: 10.0 * o["solved"] - o["min_unsat"] - 0.25 * o["final_unsat"] for i, o in outs.items()}
                bs, ws = max(scs.values()), min(scs.values())
                for i in tied:
                    lbl = 1 if (bs - ws > 0.25 and abs(scs[i] - bs) < 1e-6) else 0
                    ds["tie_break"].append({"task_id": inst.task_id, "branch_group_id": gid, "target_label": lbl, "features": fmap[i]})
                counts["tie_break"] += 1

            if "exploration_schedule" in wanted and counts["exploration_schedule"] < samples_per_inst and (pstep % 41 == 5) and not zeros:
                gid = f"{inst.task_id}_ex_{counts['exploration_schedule']}"
                f_seed = seed_base ^ (idx_i * 6133 + counts["exploration_schedule"] * 173 + 22)
                sf = st.state_features(ci, c_vars, breaks, ages)
                h_hi = dict(hooks_raw)
                h_hi["exploration_schedule"] = "0.50"
                h_lo = dict(hooks_raw)
                h_lo["exploration_schedule"] = "0.15"
                o50 = _rollout_ab_multi(st, horizon=90, seed=f_seed, n_rollouts=n_rollouts, hooks=ResidualHookBundle.from_dsl_expressions(h_hi))
                o15 = _rollout_ab_multi(st, horizon=90, seed=f_seed, n_rollouts=n_rollouts, hooks=ResidualHookBundle.from_dsl_expressions(h_lo))
                sc50 = 10.0 * o50["solved"] - o50["min_unsat"]
                sc15 = 10.0 * o15["solved"] - o15["min_unsat"]
                ds["exploration_schedule"].append({"task_id": inst.task_id, "branch_group_id": gid, "target_label": 1 if sc50 > sc15 else 0, "features": sf})
                counts["exploration_schedule"] += 1

            if "clause_weight" in wanted and counts["clause_weight"] < samples_per_inst and (pstep % 47 == 11) and st.stag_steps >= 20 and st.steps_since_bump >= 10:
                gid = f"{inst.task_id}_cw_{counts['clause_weight']}"
                f_seed = seed_base ^ (idx_i * 5119 + counts["clause_weight"] * 197 + 33)
                cw_f = {k: v for k, v in st.state_features(ci, c_vars, breaks, ages).items() if k in HOOK_SCHEMAS["clause_weight"].input_types}
                ow = _rollout_ab_multi(st, horizon=90, seed=f_seed, n_rollouts=n_rollouts, hooks=bundle)
                ch_b = st.clone()
                ch_b.bump_unsat_weights()
                ob = _rollout_ab_multi(ch_b, horizon=90, seed=f_seed, n_rollouts=n_rollouts, hooks=bundle)
                g_cw = (ow["min_unsat"] - ob["min_unsat"]) + 10.0 * (ob["solved"] - ow["solved"])
                ds["clause_weight"].append({"task_id": inst.task_id, "branch_group_id": gid, "target_label": 1 if g_cw > 0.05 else 0, "features": cw_f})
                counts["clause_weight"] += 1

            if "restart_policy" in wanted and counts["restart_policy"] < samples_per_inst and st.step > 0 and (st.step % 256 == 0) and st.steps_since_restart >= RESTART_MIN_COOLDOWN:
                gid = f"{inst.task_id}_rs_{counts['restart_policy']}"
                f_seed = seed_base ^ (idx_i * 4409 + counts["restart_policy"] * 229 + 44)
                rf = {k: v for k, v in st.state_features(ci, c_vars, breaks, ages).items() if k in HOOK_SCHEMAS["restart_policy"].input_types}
                oc = _rollout_ab_multi(st, horizon=600, seed=f_seed, n_rollouts=n_rollouts, hooks=bundle)
                ch_r = st.clone()
                ch_r.restart(random.Random(f_seed ^ 0x5A5A))
                orst = _rollout_ab_multi(ch_r, horizon=575, seed=f_seed, n_rollouts=n_rollouts, hooks=bundle)
                g_r = (oc["min_unsat"] - orst["min_unsat"]) + 10.0 * (orst["solved"] - oc["solved"])
                ds["restart_policy"].append({"task_id": inst.task_id, "branch_group_id": gid, "target_label": 1 if g_r > 0.1 else 0, "features": rf})
                counts["restart_policy"] += 1

            if "multi_step_escape" in wanted and counts["multi_step_escape"] < samples_per_inst and (pstep % 23 == 7) and (not zeros) and st.stag_steps >= ESCAPE_MIN_STAG_STEPS:
                gid = f"{inst.task_id}_es_{counts['multi_step_escape']}"
                f_seed = seed_base ^ (idx_i * 3571 + counts["multi_step_escape"] * 251 + 55)
                outs = {}
                fmap = {}
                for i in (0, 1, 2):
                    fmap[i] = st.full_candidate_features(c_vars[i], ci, include_second=True)
                    ch = st.clone()
                    ch.flip(c_vars[i])
                    outs[i] = _rollout_ab_multi(ch, horizon=80, seed=f_seed, n_rollouts=n_rollouts, hooks=bundle)
                scs = {i: 10.0 * o["solved"] - o["min_unsat"] - 0.25 * o["final_unsat"] for i, o in outs.items()}
                bs, ws = max(scs.values()), min(scs.values())
                for i in (0, 1, 2):
                    lbl = 1 if (bs - ws > 0.25 and abs(scs[i] - bs) < 1e-6) else 0
                    ds["multi_step_escape"].append({"task_id": inst.task_id, "branch_group_id": gid, "target_label": lbl, "features": fmap[i]})
                counts["multi_step_escape"] += 1

            step_modular_sat(st, rng, bundle, ctrs)

    return ds, round(time.process_time() - c0, 4)


class AdaptiveTransitionObservatory:
    """Manages policy-versioned observations with frozen, full, partial, and adaptive refresh modes."""

    def __init__(self, domain_name: str, benchmark_manifest_sha256: str, *, drift_threshold: float = 0.08) -> None:
        self.domain_name = domain_name
        self.benchmark_manifest_sha256 = benchmark_manifest_sha256
        self.drift_threshold = float(drift_threshold)
        self.history: List[PolicyVersionedObservation] = []
        self._cached_datasets: Dict[str, List[Dict[str, Any]]] = {}
        self._cached_weights: Dict[str, List[Tuple[str, float]]] = {}
        self._cached_scorers: Dict[str, Any] = {}
        self._last_sig: Optional[FailureLandscapeSignature] = None

    def _fit_hook_model(self, hname: str, recs: Sequence[Dict[str, Any]]) -> Tuple[List[Tuple[str, float]], Any]:
        fnames = list(CANDIDATE_VARYING_FEATURES) if hname in ("tie_break", "multi_step_escape") else sorted(HOOK_SCHEMAS[hname].input_types.keys())
        if len(recs) < 12:
            return [], (lambda f: 0.0)
        return fit_l2_linear_scorer(recs, fnames, "target_label", l2=12.0, steps=60)

    def observe(
        self,
        instances: Sequence[SATInstance],
        hooks_raw: Mapping[str, str],
        *,
        mode: str = "ADAPTIVE_REFRESH",
        seed_base: int = 20261202,
        samples_per_inst: int = 5,
    ) -> Tuple[PolicyVersionedObservation, float, Dict[str, float]]:
        """Update observations according to `mode` and return `(snapshot, overall_drift, per_hook_drift)`."""
        cur_sig = probe_sat_failure_landscape(instances, hooks_raw)
        if self._last_sig is None:
            overall_drift = 1.0
            per_hook_drift = {h: 1.0 for h in OBS_HOOKS}
        else:
            overall_drift, per_hook_drift = compute_landscape_drift(self._last_sig, cur_sig)

        refreshed: List[str] = []
        obs_cpu = cur_sig.probe_cpu_sec

        if not self._cached_datasets:
            # Initial S_0 observation must be collected once for all modes
            refreshed = list(OBS_HOOKS)
            ds_new, c_s = collect_policy_versioned_counterfactuals(
                instances, hooks_raw, hooks_to_collect=refreshed, seed_base=seed_base, samples_per_inst=samples_per_inst
            )
            obs_cpu += c_s
            for h, recs in ds_new.items():
                self._cached_datasets[h] = recs
                w, fn = self._fit_hook_model(h, recs)
                self._cached_weights[h] = w
                self._cached_scorers[h] = fn
            effective_mode = "INITIAL_FULL"
        elif mode == "FROZEN_OBS":
            effective_mode = "FROZEN_STALE"
            refreshed = []
        elif mode == "FULL_REFRESH":
            effective_mode = "FULL_REFRESH"
            refreshed = list(OBS_HOOKS)
            ds_new, c_s = collect_policy_versioned_counterfactuals(
                instances, hooks_raw, hooks_to_collect=refreshed, seed_base=seed_base, samples_per_inst=samples_per_inst
            )
            obs_cpu += c_s
            for h, recs in ds_new.items():
                self._cached_datasets[h] = recs
                w, fn = self._fit_hook_model(h, recs)
                self._cached_weights[h] = w
                self._cached_scorers[h] = fn
        elif mode == "PARTIAL_REFRESH":
            effective_mode = "PARTIAL_REFRESH"
            ranked = sorted(per_hook_drift.items(), key=lambda kv: -kv[1])
            refreshed = [h for h, _ in ranked[:2]]
            ds_new, c_s = collect_policy_versioned_counterfactuals(
                instances, hooks_raw, hooks_to_collect=refreshed, seed_base=seed_base, samples_per_inst=samples_per_inst
            )
            obs_cpu += c_s
            for h, recs in ds_new.items():
                self._cached_datasets[h] = recs
                w, fn = self._fit_hook_model(h, recs)
                self._cached_weights[h] = w
                self._cached_scorers[h] = fn
        elif mode == "ADAPTIVE_REFRESH":
            if overall_drift < self.drift_threshold:
                effective_mode = "ADAPTIVE_SKIPPED_LOW_DRIFT"
                refreshed = []
            else:
                effective_mode = "ADAPTIVE_TARGETED_REFRESH"
                refreshed = [h for h, d in sorted(per_hook_drift.items(), key=lambda kv: -kv[1]) if d >= self.drift_threshold][:3]
                if not refreshed:
                    refreshed = [max(per_hook_drift.items(), key=lambda kv: kv[1])[0]]
                ds_new, c_s = collect_policy_versioned_counterfactuals(
                    instances, hooks_raw, hooks_to_collect=refreshed, seed_base=seed_base, samples_per_inst=samples_per_inst
                )
                obs_cpu += c_s
                for h, recs in ds_new.items():
                    self._cached_datasets[h] = recs
                    w, fn = self._fit_hook_model(h, recs)
                    self._cached_weights[h] = w
                    self._cached_scorers[h] = fn
        else:
            raise ValueError(f"Unknown refresh mode: {mode!r}")

        ds_digests = {
            h: hashlib.sha256(json.dumps(self._cached_datasets.get(h, []), sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:16]
            for h in OBS_HOOKS
        }
        oid = "obs_" + hashlib.sha256(
            json.dumps({"pol": cur_sig.policy_digest, "mode": effective_mode, "digests": ds_digests}, sort_keys=True).encode("utf-8")
        ).hexdigest()[:20]

        snap = PolicyVersionedObservation(
            obs_id=oid,
            domain_name=self.domain_name,
            source_policy_digest=cur_sig.policy_digest,
            benchmark_manifest_sha256=self.benchmark_manifest_sha256,
            validity_scope={
                "policy_digest": cur_sig.policy_digest,
                "valid_until_drift_ge": self.drift_threshold,
                "active_hooks": sorted(hooks_raw.keys()),
            },
            landscape_signature=cur_sig,
            hook_top_weights={h: [(k, round(float(v), 4)) for k, v in self._cached_weights.get(h, [])[:4]] for h in OBS_HOOKS},
            hook_sample_counts={h: len(self._cached_datasets.get(h, [])) for h in OBS_HOOKS},
            hook_dataset_digests=ds_digests,
            observation_cpu_sec=round(obs_cpu, 4),
            refresh_mode=effective_mode,
            refreshed_hooks=refreshed,
        )
        self.history.append(snap)
        if refreshed or self._last_sig is None:
            self._last_sig = cur_sig
        return snap, overall_drift, per_hook_drift

    def get_scorer(self, hname: str) -> Any:
        return self._cached_scorers.get(hname, lambda f: 0.0)


# ---------------------------------------------------------------------------
# Controlled P1 Refresh Strategy Benchmark Under Matched Total CPU Budget
# ---------------------------------------------------------------------------

def run_p1_refresh_strategy_benchmark(out_path: Path) -> Dict[str, Any]:
    """Compare FROZEN, FULL, PARTIAL, and ADAPTIVE refresh across a 4-stage evolving architecture."""
    t0 = time.perf_counter()
    c0 = time.process_time()
    suites, mans = build_s18_sat_suites()
    dev_sub = suites["S18_SAT_DEV"][:16]
    val_sub = suites["S18_SAT_VAL"][:16]

    # 4-stage architecture sequence including BOTH major shifts AND a minor no-drift step (Stage 2 -> Stage 3)!
    stages: List[Tuple[str, Dict[str, str]]] = [
        ("S0_FROZEN_AB", {}),
        ("S1_ADD_CW_ESCAPE", {"multi_step_escape": "((2.0 * clause_weight_gain) + log1p_pos(flip_age))"}),
        ("S2_ADD_RESTART_AND_EXP", {
            "multi_step_escape": "((2.0 * clause_weight_gain) + log1p_pos(flip_age))",
            "restart_policy": "(steps_since_restart >= 1500.0)",
            "exploration_schedule": "clamp((0.22 + (0.0025 * stag_steps)), 0.2, 0.6)",
        }),
        ("S3_MINOR_TWEAK_LOW_DRIFT", {
            "multi_step_escape": "((2.0 * clause_weight_gain) + log1p_pos(flip_age))",
            "restart_policy": "(steps_since_restart >= 1550.0)",
            "exploration_schedule": "clamp((0.22 + (0.0025 * stag_steps)), 0.2, 0.6)",
        }),
    ]

    # Collect independent held-out ground-truth counterfactual sets on S18_SAT_VAL[:16] for each stage
    # so we can score how accurately each refresh strategy's DEV-fit models predict the TRUE evolved landscape!
    gt_val_by_stage: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
    for st_idx, (st_name, hmap) in enumerate(stages):
        gt_ds, _ = collect_policy_versioned_counterfactuals(
            val_sub, hmap, hooks_to_collect=OBS_HOOKS, seed_base=20261202 + 500 + st_idx * 31, samples_per_inst=4, n_rollouts=2
        )
        gt_val_by_stage[st_name] = gt_ds

    modes = ("FROZEN_OBS", "FULL_REFRESH", "PARTIAL_REFRESH", "ADAPTIVE_REFRESH")
    per_stage_total_budget_cpu = 4.0  # Matched total CPU budget per stage (obs_cpu + search_cpu)!

    strategy_results: Dict[str, Any] = {}
    for mode in modes:
        obs = AdaptiveTransitionObservatory("barthel_3sat", mans["S18_SAT_DEV"], drift_threshold=0.08)
        stage_logs: List[Dict[str, Any]] = []
        tot_obs_cpu = 0.0
        tot_rem_search_cpu = 0.0
        acc_scores: List[float] = []

        for st_idx, (st_name, hmap) in enumerate(stages):
            snap, ov_drift, ph_drift = obs.observe(
                dev_sub, hmap, mode=mode, seed_base=20261202 + st_idx * 17, samples_per_inst=4
            )
            tot_obs_cpu += snap.observation_cpu_sec
            rem_search = max(0.0, per_stage_total_budget_cpu - snap.observation_cpu_sec)
            tot_rem_search_cpu += rem_search

            # Measure held-out alignment on TRUE current stage S_t across all 5 hooks (mean AUC / pw)
            hook_accs: Dict[str, float] = {}
            for h in OBS_HOOKS:
                gt_recs = gt_val_by_stage[st_name].get(h, [])
                if len(gt_recs) < 10:
                    continue
                ev_h = task_clustered_bootstrap_eval(gt_recs, obs.get_scorer(h), label_key="target_label", n_boot=60, seed=20261202)
                metric = ev_h["within_group_pairwise_acc"] if h in ("tie_break", "multi_step_escape") else ev_h["auc"]
                hook_accs[h] = round(float(metric), 4)
            mean_acc = round(sum(hook_accs.values()) / max(1, len(hook_accs)), 4)
            acc_scores.append(mean_acc)
            stage_logs.append({
                "stage": st_name,
                "policy_digest": snap.source_policy_digest,
                "refresh_mode_taken": snap.refresh_mode,
                "refreshed_hooks": snap.refreshed_hooks,
                "overall_drift": ov_drift,
                "per_hook_drift": ph_drift,
                "obs_cpu_sec": snap.observation_cpu_sec,
                "remaining_search_cpu_sec": round(rem_search, 4),
                "heldout_alignment_by_hook": hook_accs,
                "mean_heldout_alignment": mean_acc,
                "clause_weight_pos_rate_gt": round(
                    sum(r["target_label"] for r in gt_val_by_stage[st_name]["clause_weight"]) / max(1, len(gt_val_by_stage[st_name]["clause_weight"])),
                    4,
                ),
            })

        strategy_results[mode] = {
            "total_budget_cpu_sec": round(per_stage_total_budget_cpu * len(stages), 3),
            "total_obs_cpu_sec": round(tot_obs_cpu, 4),
            "total_remaining_search_cpu_sec": round(tot_rem_search_cpu, 4),
            "obs_budget_fraction_pct": round((tot_obs_cpu / (per_stage_total_budget_cpu * len(stages))) * 100.0, 2),
            "mean_heldout_alignment_all_stages": round(sum(acc_scores) / len(acc_scores), 4),
            "mean_heldout_alignment_evolved_s1_s3": round(sum(acc_scores[1:]) / max(1, len(acc_scores[1:])), 4),
            "stages": stage_logs,
        }

    result = {
        "stage": "SPRINT18_P1_ADAPTIVE_TRANSITION_OBSERVATORY",
        "paid_llm_spend_usd": 0.0,
        "s18_sat_dev_manifest": mans["S18_SAT_DEV"],
        "s18_sat_val_manifest": mans["S18_SAT_VAL"],
        "drift_threshold": 0.08,
        "per_stage_matched_budget_cpu_sec": per_stage_total_budget_cpu,
        "strategies": strategy_results,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
        "elapsed_cpu_sec": round(time.process_time() - c0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint18_plasticity/receipts/S18_P1_OBSERVATORY_RECEIPT.json"))
    args = ap.parse_args()
    res = run_p1_refresh_strategy_benchmark(args.out)
    print(f"Saved S18 P1 Adaptive Observatory Receipt to {args.out} in {res['elapsed_wall_sec']:.1f}s")
    for m, d in res["strategies"].items():
        print(
            f"  {m:18s}: obs_cpu={d['total_obs_cpu_sec']:5.2f}s ({d['obs_budget_fraction_pct']:4.1f}% of budget) | "
            f"rem_search={d['total_remaining_search_cpu_sec']:5.2f}s | align_evolved={d['mean_heldout_alignment_evolved_s1_s3']:.4f}"
        )
        for sl in d["stages"]:
            print(f"      {sl['stage']:25s}: {sl['refresh_mode_taken']:26s} drift={sl['overall_drift']:.3f} obs={sl['obs_cpu_sec']:.2f}s align={sl['mean_heldout_alignment']:.4f} cw_pos={sl['clause_weight_pos_rate_gt']:.3f}")
