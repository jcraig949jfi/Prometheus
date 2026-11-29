"""Priority 1 — Failure-Landscape Observatory for F_2 Bilinear Tensor Search.

Produces deterministic, immutable, strategy-neutral machine-readable traces (`s12_failure_trace_v1`)
of stalled search states, transition outcomes, cycle revisits, flip-degree trajectories, and
factor-frequency distributions.

Strict Neutrality Guarantee:
  - Model-facing telemetry NEVER pre-classifies failures with suggested algorithms, named
    textbook methods, or hidden witness/planted ranks.
  - `assert_neutral_telemetry()` deterministically enforces schema validity and zero forbidden
    hint leakage on every trace before persistence or prompt injection.
  - `make_shuffled_control_trace()` builds format-matched, size-matched (`+-5%` bytes)
    non-informative traces for Arm C (`SHUFFLED_CONTROL`).
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import re
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA_VERSION = "s12_failure_trace_v1"

# Forbidden strategy/hint/ground-truth tokens that MUST NEVER appear in model-facing telemetry
FORBIDDEN_TELEMETRY_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(r"\bgf2\b", re.IGNORECASE),
    re.compile(r"\brref\b", re.IGNORECASE),
    re.compile(r"slice[_\s-]*rank", re.IGNORECASE),
    re.compile(r"\blookahead\b", re.IGNORECASE),
    re.compile(r"xor[_\s-]*triangle", re.IGNORECASE),
    re.compile(r"\bgaussian\b", re.IGNORECASE),
    re.compile(r"\bstrassen\b", re.IGNORECASE),
    re.compile(r"\bladerman\b", re.IGNORECASE),
    re.compile(r"\btodd\b", re.IGNORECASE),
    re.compile(r"flat[_\s-]*kick", re.IGNORECASE),
    re.compile(r"witness[_\s-]*rank", re.IGNORECASE),
    re.compile(r"planted[_\s-]*rank", re.IGNORECASE),
    re.compile(r"optimal[_\s-]*rank", re.IGNORECASE),
)

REQUIRED_TRACE_KEYS: Tuple[str, ...] = (
    "schema_version",
    "trace_id",
    "task_id",
    "dims",
    "baseline_name",
    "seed",
    "time_limit_sec",
    "init_rank",
    "final_best_rank",
    "elapsed_wall_sec",
    "elapsed_cpu_sec",
    "total_ops",
    "stagnation_steps",
    "stagnation_wall_sec",
    "cycle_revisits",
    "unique_states_sampled",
    "transition_counts",
    "escape_events",
    "rank_trajectory",
    "stall_snapshots",
)


def canonical_state_hash(terms: Sequence[Tuple[int, int, int]]) -> str:
    """Deterministic 16-hex digest of a canonicalized (sorted) decomposition."""
    s = sorted((int(u), int(v), int(w)) for u, v, w in terms)
    raw = json.dumps(s, separators=(",", ":")).encode("ascii")
    return hashlib.blake2b(raw, digest_size=8).hexdigest()


def compute_state_observables(terms: Sequence[Tuple[int, int, int]]) -> Dict[str, Any]:
    """Compute purely observable structural metrics of a decomposition state (zero algorithm hints)."""
    R = len(terms)
    mode_flip_degrees: List[int] = []
    mode_unique_factors: List[int] = []
    mode_max_bucket: List[int] = []
    mode_singleton_frac: List[float] = []
    mode_entropy: List[float] = []
    mode_top_freqs: List[List[int]] = []

    for m in (0, 1, 2):
        counts: Dict[int, int] = {}
        for t in terms:
            f = t[m]
            counts[f] = counts.get(f, 0) + 1
        deg_m = sum(c * (c - 1) // 2 for c in counts.values())
        uniq = len(counts)
        max_b = max(counts.values()) if counts else 0
        singletons = sum(1 for c in counts.values() if c == 1)
        s_frac = round(singletons / max(1, R), 4)
        ent = 0.0
        if R > 0:
            for c in counts.values():
                p = c / R
                ent -= p * math.log2(p)
        top_f = sorted(counts.values(), reverse=True)[:5]
        mode_flip_degrees.append(deg_m)
        mode_unique_factors.append(uniq)
        mode_max_bucket.append(max_b)
        mode_singleton_frac.append(s_frac)
        mode_entropy.append(round(ent, 4))
        mode_top_freqs.append(top_f)

    return {
        "rank": R,
        "state_hash": canonical_state_hash(terms),
        "flip_degree": sum(mode_flip_degrees),
        "mode_flip_degrees": mode_flip_degrees,
        "mode_unique_factors": mode_unique_factors,
        "mode_max_bucket": mode_max_bucket,
        "mode_singleton_frac": mode_singleton_frac,
        "mode_entropy": mode_entropy,
        "mode_top_freqs": mode_top_freqs,
    }


def assert_neutral_telemetry(trace: Dict[str, Any]) -> None:
    """Validate immutable schema compliance and verify zero strategy/ground-truth leakage."""
    if trace.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"Invalid telemetry schema_version: {trace.get('schema_version')!r}")
    missing = [k for k in REQUIRED_TRACE_KEYS if k not in trace]
    if missing:
        raise ValueError(f"Missing required telemetry keys: {missing}")
    blob = json.dumps(trace, sort_keys=True)
    for pat in FORBIDDEN_TELEMETRY_PATTERNS:
        m = pat.search(blob)
        if m:
            raise ValueError(f"Neutrality violation in telemetry: forbidden token {m.group(0)!r}")


class SearchObserver:
    """Deterministic telemetry observer attached to F_2 tensor flip-graph reference solvers."""

    def __init__(
        self,
        *,
        task_id: str,
        dims: Tuple[int, int, int],
        baseline_name: str,
        seed: int,
        time_limit_sec: float,
        init_terms: Sequence[Tuple[int, int, int]],
        sample_every: int = 250,
        max_snapshots: int = 8,
        max_escapes: int = 16,
    ) -> None:
        self.task_id = task_id
        self.dims = [int(dims[0]), int(dims[1]), int(dims[2])]
        self.baseline_name = baseline_name
        self.seed = int(seed)
        self.time_limit_sec = float(time_limit_sec)
        self.init_rank = len(init_terms)
        self.best_rank = self.init_rank
        self.sample_every = max(1, int(sample_every))
        self.max_snapshots = max(1, int(max_snapshots))
        self.max_escapes = max(1, int(max_escapes))

        self._t0 = time.perf_counter()
        self._c0 = time.process_time()
        self._last_improve_wall = self._t0
        self._stagnation_steps = 0
        self._total_ops = 0

        self.flips_attempted = 0
        self.flips_reduced = 0
        self.flips_rank_preserving = 0
        self.flips_failed = 0
        self.plus_attempted = 0
        self.plus_succeeded = 0
        self.restarts = 0

        self._seen_hashes: Dict[str, int] = {}
        self.cycle_revisits = 0

        self.rank_trajectory: List[Dict[str, Any]] = []
        self.stall_snapshots: List[Dict[str, Any]] = []
        self.escape_events: List[Dict[str, Any]] = []
        self._stall_milestones = [250, 1000, 2500, 5000, 10000, 25000]
        self._next_milestone_idx = 0

        init_obs = compute_state_observables(init_terms)
        self._seen_hashes[init_obs["state_hash"]] = 1
        self.rank_trajectory.append(
            {
                "op": 0,
                "elapsed_wall_sec": 0.0,
                "current_rank": self.init_rank,
                "best_rank": self.best_rank,
                "flip_degree": init_obs["flip_degree"],
            }
        )

    def record_flip(self, terms: Sequence[Tuple[int, int, int]], rank_before: int, succeeded: bool) -> None:
        self._total_ops += 1
        self.flips_attempted += 1
        r = len(terms)
        if not succeeded:
            self.flips_failed += 1
            self._stagnation_steps += 1
        elif r < rank_before:
            self.flips_reduced += 1
            if r < self.best_rank:
                self.best_rank = r
                self._stagnation_steps = 0
                self._last_improve_wall = time.perf_counter()
                self._next_milestone_idx = 0
            else:
                self._stagnation_steps += 1
        else:
            self.flips_rank_preserving += 1
            self._stagnation_steps += 1

        if (self._total_ops % self.sample_every) == 0:
            self._sample_state(terms)

        if (
            self._next_milestone_idx < len(self._stall_milestones)
            and self._stagnation_steps >= self._stall_milestones[self._next_milestone_idx]
            and len(self.stall_snapshots) < self.max_snapshots
        ):
            self._next_milestone_idx += 1
            self._capture_stall_snapshot(terms)

    def record_restart(self, terms: Sequence[Tuple[int, int, int]], before_deg: Optional[int] = None) -> None:
        self.restarts += 1
        if len(self.escape_events) < self.max_escapes:
            obs = compute_state_observables(terms)
            self.escape_events.append(
                {
                    "kind": "restart",
                    "op": self._total_ops,
                    "rank_after": obs["rank"],
                    "flip_degree_after": obs["flip_degree"],
                    "available_move_delta": (obs["flip_degree"] - before_deg) if before_deg is not None else 0,
                }
            )

    def record_escape(
        self,
        terms_before: Sequence[Tuple[int, int, int]],
        terms_after: Sequence[Tuple[int, int, int]],
        succeeded: bool,
    ) -> None:
        self._total_ops += 1
        self.plus_attempted += 1
        if succeeded:
            self.plus_succeeded += 1
        if len(self.escape_events) < self.max_escapes:
            deg_b = compute_state_observables(terms_before)["flip_degree"]
            obs_a = compute_state_observables(terms_after)
            self.escape_events.append(
                {
                    "kind": "plus_escape",
                    "op": self._total_ops,
                    "succeeded": bool(succeeded),
                    "rank_before": len(terms_before),
                    "rank_after": obs_a["rank"],
                    "flip_degree_before": deg_b,
                    "flip_degree_after": obs_a["flip_degree"],
                    "available_move_delta": obs_a["flip_degree"] - deg_b,
                }
            )

    def _sample_state(self, terms: Sequence[Tuple[int, int, int]]) -> None:
        obs = compute_state_observables(terms)
        h = obs["state_hash"]
        prev = self._seen_hashes.get(h, 0)
        if prev > 0:
            self.cycle_revisits += 1
        self._seen_hashes[h] = prev + 1
        if len(self.rank_trajectory) < 32:
            self.rank_trajectory.append(
                {
                    "op": self._total_ops,
                    "elapsed_wall_sec": round(time.perf_counter() - self._t0, 4),
                    "current_rank": obs["rank"],
                    "best_rank": self.best_rank,
                    "flip_degree": obs["flip_degree"],
                }
            )

    def _capture_stall_snapshot(self, terms: Sequence[Tuple[int, int, int]]) -> None:
        obs = compute_state_observables(terms)
        self.stall_snapshots.append(
            {
                "op": self._total_ops,
                "stagnation_steps": self._stagnation_steps,
                "stagnation_wall_sec": round(time.perf_counter() - self._last_improve_wall, 4),
                "best_rank": self.best_rank,
                **obs,
            }
        )

    def finalize(self, final_terms: Sequence[Tuple[int, int, int]]) -> Dict[str, Any]:
        now = time.perf_counter()
        cpu_now = time.process_time()
        if not self.stall_snapshots or len(self.stall_snapshots) < self.max_snapshots:
            self._capture_stall_snapshot(final_terms)
        tid_payload = json.dumps(
            {
                "task_id": self.task_id,
                "baseline": self.baseline_name,
                "seed": self.seed,
                "time_limit_sec": round(self.time_limit_sec, 4),
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("ascii")
        trace_id = "tr_" + hashlib.sha256(tid_payload).hexdigest()[:16]
        trace: Dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "trace_id": trace_id,
            "task_id": self.task_id,
            "dims": list(self.dims),
            "baseline_name": self.baseline_name,
            "seed": self.seed,
            "time_limit_sec": round(self.time_limit_sec, 4),
            "init_rank": self.init_rank,
            "final_best_rank": self.best_rank,
            "elapsed_wall_sec": round(now - self._t0, 4),
            "elapsed_cpu_sec": round(cpu_now - self._c0, 4),
            "total_ops": self._total_ops,
            "stagnation_steps": self._stagnation_steps,
            "stagnation_wall_sec": round(now - self._last_improve_wall, 4),
            "cycle_revisits": self.cycle_revisits,
            "unique_states_sampled": len(self._seen_hashes),
            "transition_counts": {
                "flips_attempted": self.flips_attempted,
                "flips_reduced": self.flips_reduced,
                "flips_rank_preserving": self.flips_rank_preserving,
                "flips_failed": self.flips_failed,
                "plus_attempted": self.plus_attempted,
                "plus_succeeded": self.plus_succeeded,
                "restarts": self.restarts,
            },
            "escape_events": list(self.escape_events),
            "rank_trajectory": list(self.rank_trajectory),
            "stall_snapshots": list(self.stall_snapshots),
        }
        assert_neutral_telemetry(trace)
        return trace


def make_shuffled_control_trace(real_trace: Dict[str, Any], seed: int = 0) -> Dict[str, Any]:
    """Generate an Arm C (`SHUFFLED_CONTROL`) trace matched in exact schema and byte size (+-5%)
    to `real_trace`, while destroying genuine structural correlations via deterministic permutation."""
    assert_neutral_telemetry(real_trace)
    rng = random.Random(seed * 1000003 + int(real_trace["trace_id"][3:11], 16))
    ctrl = json.loads(json.dumps(real_trace))
    ctrl["trace_id"] = "tr_shuf_" + hashlib.sha256(f"{real_trace['trace_id']}:{seed}".encode("ascii")).hexdigest()[:11]

    # Shuffle rank trajectory values and escape deltas independently
    traj = ctrl["rank_trajectory"]
    if len(traj) > 1:
        f_degs = [p["flip_degree"] for p in traj]
        c_ranks = [p["current_rank"] for p in traj]
        rng.shuffle(f_degs)
        rng.shuffle(c_ranks)
        for p, fd, cr in zip(traj, f_degs, c_ranks):
            p["flip_degree"] = fd
            p["current_rank"] = cr

    escapes = ctrl["escape_events"]
    if len(escapes) > 1:
        deltas = [e.get("available_move_delta", 0) for e in escapes]
        rng.shuffle(deltas)
        for e, d in zip(escapes, deltas):
            e["available_move_delta"] = d
        rng.shuffle(escapes)

    # Permute mode-level vectors & randomize state hashes inside stall snapshots
    for snap in ctrl["stall_snapshots"]:
        snap["state_hash"] = hashlib.blake2b(f"{snap['state_hash']}:{rng.randrange(1 << 30)}".encode("ascii"), digest_size=8).hexdigest()
        perm = [0, 1, 2]
        rng.shuffle(perm)
        for key in ("mode_flip_degrees", "mode_unique_factors", "mode_max_bucket", "mode_singleton_frac", "mode_entropy", "mode_top_freqs"):
            arr = snap[key]
            snap[key] = [arr[i] for i in perm]
        snap["flip_degree"] = sum(snap["mode_flip_degrees"])

    # Shuffle transition counter values among same-scale integer buckets
    tc = ctrl["transition_counts"]
    tc["flips_reduced"], tc["plus_succeeded"] = tc["plus_succeeded"], tc["flips_reduced"]
    ctrl["cycle_revisits"] = rng.randint(0, max(1, ctrl["unique_states_sampled"]))

    assert_neutral_telemetry(ctrl)
    return ctrl
