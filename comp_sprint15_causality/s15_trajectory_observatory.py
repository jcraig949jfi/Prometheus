"""Priority 2 — Matched Stalled vs. Productive Trajectory Observatory on `RREF_SATURATED_BASE`.

Captures paired structural snapshots along live `RREF_SATURATED_BASE` runs and labels each
non-censored state with its exact future behavioral outcome:
  - `stalled_next_100`: 1 iff `best_rank` fails to decrease over the next 100 flips, 0 iff it drops.

Exposes strictly raw observables (`RAW_TRAJ_VARS`) with ZERO linear-algebra / bucket-slice-rank
hints, alongside a frozen trace-free baseline predictor (`TraceFreeBaseline`) using ONLY control
covariates `(na, nb, nc, rank, init_rank, elapsed_pct)` and stratified-shuffled control
trajectories (`make_stratified_shuffled_trajectories`) that preserve exact marginal and covariate
distributions while destroying true structural-to-outcome signal.
"""
from __future__ import annotations

import hashlib
import math
import random
from collections import Counter, defaultdict
from typing import Any, Dict, List, Sequence, Tuple

from comp_sprint11_audit.phase_a_km2023 import IncrementalFlipState
from comp_sprint12_discovery.s12_benchmarks import S12BenchmarkTask
from comp_sprint15_causality.s15_rref_saturation import rref_saturated_base_solver

CONTROL_COVARIATES = frozenset({
    "na",
    "nb",
    "nc",
    "rank",
    "init_rank",
    "elapsed_pct",
    "steps_since_improve",
})

RAW_TRAJ_VARS = frozenset({
    "na",
    "nb",
    "nc",
    "rank",
    "init_rank",
    "elapsed_pct",
    "flip_degree",
    "u_unique",
    "v_unique",
    "w_unique",
    "max_shared_u",
    "max_shared_v",
    "max_shared_w",
    "singletons_u",
    "singletons_v",
    "singletons_w",
    "mean_wt_x10",
    "even_wt_pct",
    "wt1_pct",
    "recent_revisits",
    "steps_since_improve",
})


def compute_raw_state_features(
    terms: Sequence[Tuple[int, int, int]],
    na: int,
    nb: int,
    nc: int,
    init_rank: int,
    elapsed_frac: float,
    recent_revisits: int,
    steps_since_improve: int,
) -> Dict[str, int]:
    """Compute strictly raw integer observables (ZERO linear-algebra rank hints)."""
    rank = len(terms)
    cu = Counter(t[0] for t in terms)
    cv = Counter(t[1] for t in terms)
    cw = Counter(t[2] for t in terms)

    flip_deg = sum(c * (c - 1) // 2 for c in cu.values())
    flip_deg += sum(c * (c - 1) // 2 for c in cv.values())
    flip_deg += sum(c * (c - 1) // 2 for c in cw.values())

    wts: List[int] = []
    even_cnt = 0
    wt1_cnt = 0
    for u, v, w in terms:
        for x in (u, v, w):
            pc = x.bit_count()
            wts.append(pc)
            if (pc & 1) == 0:
                even_cnt += 1
            if pc == 1:
                wt1_cnt += 1

    n_fac = max(1, len(wts))
    return {
        "na": int(na),
        "nb": int(nb),
        "nc": int(nc),
        "rank": int(rank),
        "init_rank": int(init_rank),
        "elapsed_pct": int(min(100, max(0, round(elapsed_frac * 100.0)))),
        "flip_degree": int(flip_deg),
        "u_unique": len(cu),
        "v_unique": len(cv),
        "w_unique": len(cw),
        "max_shared_u": max(cu.values()) if cu else 0,
        "max_shared_v": max(cv.values()) if cv else 0,
        "max_shared_w": max(cw.values()) if cw else 0,
        "singletons_u": sum(1 for c in cu.values() if c == 1),
        "singletons_v": sum(1 for c in cv.values() if c == 1),
        "singletons_w": sum(1 for c in cw.values() if c == 1),
        "mean_wt_x10": int(round(10.0 * sum(wts) / n_fac)),
        "even_wt_pct": int(round(100.0 * even_cnt / n_fac)),
        "wt1_pct": int(round(100.0 * wt1_cnt / n_fac)),
        "recent_revisits": int(recent_revisits),
        "steps_since_improve": int(steps_since_improve),
    }


def collect_saturated_trajectories(
    tasks: Sequence[S12BenchmarkTask],
    *,
    time_limit_sec: float = 0.20,
    seeds: Sequence[int] = (0, 1),
    horizon_flips: int = 100,
) -> List[Dict[str, Any]]:
    """Collect labeled (stalled vs productive) trajectory snapshots from `RREF_SATURATED_BASE`."""
    records: List[Dict[str, Any]] = []
    for t in tasks:
        ten = t.tensor
        for sd in seeds:
            raw_snaps: List[Tuple[int, Tuple[Tuple[int, int, int], ...], int, float]] = []

            def _cb(flip_idx: int, terms_tup: Tuple[Tuple[int, int, int], ...], best_r: int, efrac: float) -> None:
                raw_snaps.append((flip_idx, terms_tup, best_r, efrac))

            rref_saturated_base_solver(
                ten,
                time_limit_sec=time_limit_sec,
                seed=sd,
                plugin_hooks=None,
                step_callback=_cb,
            )
            if len(raw_snaps) < 6:
                continue

            seen_hashes: List[str] = []
            last_best = raw_snaps[0][2]
            last_imp_flip = raw_snaps[0][0]
            max_flip = raw_snaps[-1][0]

            for idx, (fidx, terms_tup, best_r, efrac) in enumerate(raw_snaps):
                if best_r < last_best:
                    last_best = best_r
                    last_imp_flip = fidx
                # Require full horizon observation (no right-censoring!)
                if fidx + horizon_flips > max_flip:
                    break
                # Find first snapshot at or after fidx + horizon_flips
                fut_best = best_r
                for f2, _, br2, _ in raw_snaps[idx + 1 :]:
                    fut_best = br2
                    if f2 >= fidx + horizon_flips:
                        break
                stalled_label = 1 if fut_best >= best_r else 0

                sh = hashlib.blake2b(repr(sorted(terms_tup)).encode("ascii"), digest_size=6).hexdigest()
                revisits = sum(1 for prev_h in seen_hashes[-12:] if prev_h == sh)
                seen_hashes.append(sh)

                feats = compute_raw_state_features(
                    terms_tup,
                    ten.na,
                    ten.nb,
                    ten.nc,
                    len(ten.init_terms),
                    efrac,
                    revisits,
                    fidx - last_imp_flip,
                )
                records.append({
                    "task_id": t.task_id,
                    "seed": sd,
                    "flip_idx": fidx,
                    "features": feats,
                    "stalled_next_100": stalled_label,
                })
    return records


def _stratum_key(feats: Dict[str, int]) -> Tuple[int, int, int, int, int]:
    return (
        feats["na"],
        feats["nb"],
        feats["nc"],
        feats["rank"] // 6,
        feats["elapsed_pct"] // 20,
    )


def make_stratified_shuffled_trajectories(
    real_records: Sequence[Dict[str, Any]],
    *,
    seed: int = 20261130,
) -> List[Dict[str, Any]]:
    """Destroy true structural-to-outcome correlations while preserving exact `(dims, rank, elapsed)` strata."""
    rng = random.Random(seed)
    by_stratum: Dict[Tuple[int, int, int, int, int], List[int]] = defaultdict(list)
    for i, rec in enumerate(real_records):
        by_stratum[_stratum_key(rec["features"])].append(i)

    out = [
        {
            "task_id": r["task_id"],
            "seed": r["seed"],
            "flip_idx": r["flip_idx"],
            "features": dict(r["features"]),
            "stalled_next_100": int(r["stalled_next_100"]),
        }
        for r in real_records
    ]
    struct_keys = sorted(RAW_TRAJ_VARS - CONTROL_COVARIATES)
    for idxs in by_stratum.values():
        if len(idxs) <= 1:
            continue
        perm = list(idxs)
        rng.shuffle(perm)
        for dst_i, src_i in zip(idxs, perm):
            for k in struct_keys:
                out[dst_i]["features"][k] = real_records[src_i]["features"][k]
    return out


class TraceFreeBaseline:
    """Frozen control predictor using ONLY `(na, nb, nc, rank, init_rank, elapsed_pct)` (ZERO structural trace observables)."""

    def __init__(self, smoothing: float = 2.0) -> None:
        self.smoothing = float(smoothing)
        self.global_rate: float = 0.5
        self.stratum_rates: Dict[Tuple[int, int, int, int, int], float] = {}

    def fit(self, records: Sequence[Dict[str, Any]], label_key: str = "stalled_next_100") -> "TraceFreeBaseline":
        ys = [int(r[label_key]) for r in records]
        self.global_rate = sum(ys) / max(1, len(ys))
        counts: Dict[Tuple[int, int, int, int, int], List[int]] = defaultdict(lambda: [0, 0])
        for r in records:
            sk = _stratum_key(r["features"])
            counts[sk][0] += 1
            counts[sk][1] += int(r[label_key])
        self.stratum_rates = {
            sk: (pos + self.smoothing * self.global_rate) / (n + self.smoothing)
            for sk, (n, pos) in counts.items()
        }
        return self

    def predict_proba(self, feats: Dict[str, int]) -> float:
        return self.stratum_rates.get(_stratum_key(feats), self.global_rate)

    def predict_label(self, feats: Dict[str, int]) -> int:
        # Prevalence-calibrated Bayes threshold maximizes balanced accuracy under severe class imbalance!
        return 1 if self.predict_proba(feats) >= self.global_rate else 0

    def evaluate(self, records: Sequence[Dict[str, Any]], label_key: str = "stalled_next_100") -> Dict[str, float]:
        if not records:
            return {"n": 0, "pos_rate": 0.0, "balanced_acc": 0.5, "brier": 0.25}
        ys = [int(r[label_key]) for r in records]
        ps = [self.predict_proba(r["features"]) for r in records]
        preds = [self.predict_label(r["features"]) for r in records]
        tp = sum(1 for y, pr in zip(ys, preds) if y == 1 and pr == 1)
        fn = sum(1 for y, pr in zip(ys, preds) if y == 1 and pr == 0)
        tn = sum(1 for y, pr in zip(ys, preds) if y == 0 and pr == 0)
        fp = sum(1 for y, pr in zip(ys, preds) if y == 0 and pr == 1)
        tpr = tp / max(1, tp + fn)
        tnr = tn / max(1, tn + fp)
        brier = sum((p - y) ** 2 for p, y in zip(ps, ys)) / len(ys)
        return {
            "n": len(ys),
            "pos_rate": round(sum(ys) / len(ys), 4),
            "balanced_acc": round(0.5 * (tpr + tnr), 4),
            "brier": round(brier, 4),
        }


def probe_raw_observables_signal(
    dev_records: Sequence[Dict[str, Any]],
    hold_records: Sequence[Dict[str, Any]],
    *,
    label_key: str = "stalled_next_100",
) -> Dict[str, Any]:
    """Offline P2 diagnostic: measure best single-feature predictive lift over TraceFreeBaseline on held-out trajectories."""
    tf = TraceFreeBaseline().fit(dev_records, label_key=label_key)
    tf_hold = tf.evaluate(hold_records, label_key=label_key)

    struct_keys = sorted(RAW_TRAJ_VARS - CONTROL_COVARIATES)
    best_feat = None
    best_bacc = 0.0
    per_feat: Dict[str, Dict[str, Any]] = {}

    for k in struct_keys:
        vals = sorted({r["features"][k] for r in dev_records})
        if len(vals) < 2:
            continue
        # Test quantile thresholds on DEV, evaluate winner on HOLD
        cands = [vals[int(q * (len(vals) - 1))] for q in (0.2, 0.35, 0.5, 0.65, 0.8)]
        best_dev = (-1.0, cands[0], ">=")
        for thr in cands:
            for op in (">=", "<="):
                tp = fn = tn = fp = 0
                for r in dev_records:
                    pr = 1 if (r["features"][k] >= thr if op == ">=" else r["features"][k] <= thr) else 0
                    y = int(r[label_key])
                    if y == 1 and pr == 1: tp += 1
                    elif y == 1 and pr == 0: fn += 1
                    elif y == 0 and pr == 0: tn += 1
                    else: fp += 1
                bacc = 0.5 * (tp / max(1, tp + fn) + tn / max(1, tn + fp))
                if bacc > best_dev[0]:
                    best_dev = (bacc, thr, op)
        _, thr, op = best_dev
        tp = fn = tn = fp = 0
        for r in hold_records:
            pr = 1 if (r["features"][k] >= thr if op == ">=" else r["features"][k] <= thr) else 0
            y = int(r[label_key])
            if y == 1 and pr == 1: tp += 1
            elif y == 1 and pr == 0: fn += 1
            elif y == 0 and pr == 0: tn += 1
            else: fp += 1
        hold_bacc = 0.5 * (tp / max(1, tp + fn) + tn / max(1, tn + fp))
        per_feat[k] = {
            "rule": f"{k} {op} {thr}",
            "dev_bacc": round(best_dev[0], 4),
            "hold_bacc": round(hold_bacc, 4),
            "lift_vs_trace_free": round(hold_bacc - tf_hold["balanced_acc"], 4),
        }
        if hold_bacc > best_bacc:
            best_bacc = hold_bacc
            best_feat = k

    return {
        "n_dev": len(dev_records),
        "n_hold": len(hold_records),
        "trace_free_hold": tf_hold,
        "best_single_feature": best_feat,
        "best_single_hold_bacc": round(best_bacc, 4),
        "best_lift_over_trace_free": round(best_bacc - tf_hold["balanced_acc"], 4),
        "top5_features": sorted(per_feat.items(), key=lambda kv: -kv[1]["hold_bacc"])[:5],
    }
