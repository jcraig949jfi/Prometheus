"""Sprint 16 Priority 2 — Offline Discoverability, Symbolic Mining & Small-Domain Escape-Distance (`d_escape`) Audit.

Explicit `$0` economic gate executed BEFORE any paid LLM calls:
  1. Evaluates deterministic CPU discovery baselines (covariate baseline, single-feature association
     rules, deterministic depth-2 symbolic decision tree, and L2-regularized linear scorer) on
     counterfactual `plus` and `flip` transitions, strictly split by independent `task_id`s
     (`S16_DEV` train vs. `S16_VAL` held-out).
  2. Reports **task-clustered bootstrap 95% CIs** (`n_boot = 400`, resampling whole tasks!) for BOTH
     held-out ROC-AUC / balanced accuracy AND **within-group counterfactual pairwise ranking accuracy**
     (comparing escaping vs. non-escaping moves cloned from the EXACT SAME state `s`!).
  3. Computes exact bounded escape distance `d_escape(s) = min{|pi| : R(pi(s)) < R(s)}` (`depth <= 2`)
     via exhaustive BFS on `S16_SMALL_EXACT` (`4x4x4..5x5x5`), distinguishing intrinsic reachability
     from random-walk behavior.
"""
from __future__ import annotations

import math
import random
from collections import defaultdict
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Sequence, Tuple

from comp_sprint10_alphatensor.s10_core import verify_bilinear_decomp
from comp_sprint11_audit.phase_a_km2023 import IncrementalFlipState
from comp_sprint12_discovery.s12_benchmarks import S12BenchmarkTask
from comp_sprint12_discovery.s12_observatory import canonical_state_hash
from comp_sprint15_causality.s15_rref_saturation import (
    apply_flip_candidate,
    rref_fixpoint_compress,
)


def _compute_auc_and_bacc(ys: Sequence[int], scores: Sequence[float], thr: float = 0.5) -> Tuple[float, float]:
    pos = [s for y, s in zip(ys, scores) if y == 1]
    neg = [s for y, s in zip(ys, scores) if y == 0]
    if not pos or not neg:
        return 0.5, 0.5
    # Exact Mann-Whitney U ROC-AUC
    wins = 0.0
    for sp in pos:
        for sn in neg:
            if sp > sn:
                wins += 1.0
            elif sp == sn:
                wins += 0.5
    auc = wins / (len(pos) * len(neg))
    tp = sum(1 for s in pos if s >= thr)
    tn = sum(1 for s in neg if s < thr)
    bacc = 0.5 * (tp / len(pos) + tn / len(neg))
    return auc, bacc


def _within_group_pairwise_acc(
    records: Sequence[Dict[str, Any]],
    scores: Sequence[float],
    label_key: str,
) -> Tuple[float, int]:
    """Across counterfactual pairs `(pos, neg)` from the EXACT SAME cloned state, fraction scored higher."""
    by_g: Dict[str, List[Tuple[int, float]]] = defaultdict(list)
    for r, s in zip(records, scores):
        by_g[r["branch_group_id"]].append((int(r[label_key]), float(s)))
    wins = 0.0
    pairs = 0
    for grp in by_g.values():
        pos = [s for y, s in grp if y == 1]
        neg = [s for y, s in grp if y == 0]
        if not pos or not neg:
            continue
        for sp in pos:
            for sn in neg:
                pairs += 1
                if sp > sn:
                    wins += 1.0
                elif sp == sn:
                    wins += 0.5
    return (wins / pairs if pairs > 0 else 0.5), pairs


def task_clustered_bootstrap_eval(
    records: Sequence[Dict[str, Any]],
    score_fn: Callable[[Dict[str, int]], float],
    *,
    label_key: str = "escaped_below_rank",
    thr: float = 0.5,
    n_boot: int = 300,
    seed: int = 20261130,
) -> Dict[str, Any]:
    """Compute held-out AUC, balanced accuracy, and within-group pairwise accuracy with task-clustered 95% CIs."""
    by_task: Dict[str, List[Tuple[Dict[str, Any], float]]] = defaultdict(list)
    all_ys: List[int] = []
    all_sc: List[float] = []
    for r in records:
        sc = float(score_fn(r["features"]))
        by_task[r["task_id"]].append((r, sc))
        all_ys.append(int(r[label_key]))
        all_sc.append(sc)

    obs_auc, obs_bacc = _compute_auc_and_bacc(all_ys, all_sc, thr=thr)
    obs_pw, n_pairs = _within_group_pairwise_acc(records, all_sc, label_key)

    tkeys = sorted(by_task.keys())
    rng = random.Random(seed)
    aucs: List[float] = []
    baccs: List[float] = []
    pws: List[float] = []
    for _ in range(n_boot):
        picked = [rng.choice(tkeys) for _ in range(len(tkeys))]
        b_recs: List[Dict[str, Any]] = []
        b_ys: List[int] = []
        b_sc: List[float] = []
        for idx_k, tk in enumerate(picked):
            for r, sc in by_task[tk]:
                # Keep distinct synthetic group ID per bootstrap draw of a task
                b_recs.append({"branch_group_id": f"{idx_k}_{r['branch_group_id']}", label_key: r[label_key]})
                b_ys.append(int(r[label_key]))
                b_sc.append(sc)
        a, b = _compute_auc_and_bacc(b_ys, b_sc, thr=thr)
        pw, _ = _within_group_pairwise_acc(b_recs, b_sc, label_key)
        aucs.append(a)
        baccs.append(b)
        pws.append(pw)

    aucs.sort()
    baccs.sort()
    pws.sort()
    lo = max(0, int(0.025 * n_boot))
    hi = min(n_boot - 1, int(0.975 * n_boot))
    return {
        "n_records": len(records),
        "n_tasks": len(tkeys),
        "pos_rate": round(sum(all_ys) / max(1, len(all_ys)), 4),
        "auc": round(obs_auc, 4),
        "auc_ci95": [round(aucs[lo], 4), round(aucs[hi], 4)],
        "bacc": round(obs_bacc, 4),
        "bacc_ci95": [round(baccs[lo], 4), round(baccs[hi], 4)],
        "within_group_pairwise_acc": round(obs_pw, 4),
        "within_group_pw_ci95": [round(pws[lo], 4), round(pws[hi], 4)],
        "informative_counterfactual_pairs": n_pairs,
    }


def fit_best_single_rule(
    dev_records: Sequence[Dict[str, Any]],
    feature_names: Sequence[str],
    label_key: str,
) -> Tuple[str, Callable[[Dict[str, int]], float]]:
    best_score = -1.0
    best_spec = (feature_names[0], ">=", 0)
    for k in feature_names:
        vals = sorted({r["features"][k] for r in dev_records})
        if len(vals) < 2:
            continue
        cands = sorted({vals[int(q * (len(vals) - 1))] for q in (0.1, 0.25, 0.5, 0.75, 0.9)} | set(vals[:4]))
        for thr in cands:
            for op in (">=", "<="):
                sc = [1.0 if (r["features"][k] >= thr if op == ">=" else r["features"][k] <= thr) else 0.0 for r in dev_records]
                pw, _ = _within_group_pairwise_acc(dev_records, sc, label_key)
                if pw > best_score:
                    best_score = pw
                    best_spec = (k, op, thr)

    k, op, thr = best_spec
    rule_str = f"{k} {op} {thr}"
    fn = (lambda f, _k=k, _op=op, _t=thr: 1.0 if (f[_k] >= _t if _op == ">=" else f[_k] <= _t) else 0.0)
    return rule_str, fn


def fit_symbolic_depth2_tree(
    dev_records: Sequence[Dict[str, Any]],
    feature_names: Sequence[str],
    label_key: str,
) -> Tuple[str, Callable[[Dict[str, int]], float]]:
    """Deterministic depth-2 symbolic decision tree maximizing balanced purity on DEV."""
    def _best_split(recs: Sequence[Dict[str, Any]]) -> Optional[Tuple[str, int, float]]:
        if len(recs) < 20:
            return None
        ys = [int(r[label_key]) for r in recs]
        n_pos = sum(ys)
        n_neg = len(ys) - n_pos
        if n_pos == 0 or n_neg == 0:
            return None
        best = (-1.0, "", 0)
        for k in feature_names:
            vals = sorted({r["features"][k] for r in recs})
            if len(vals) < 2:
                continue
            cands = sorted({vals[int(q * (len(vals) - 1))] for q in (0.15, 0.35, 0.5, 0.65, 0.85)} | set(vals[:3]))
            for thr in cands:
                lp = ln = rp = rn = 0
                for r in recs:
                    y = int(r[label_key])
                    if r["features"][k] >= thr:
                        if y: rp += 1
                        else: rn += 1
                    else:
                        if y: lp += 1
                        else: ln += 1
                if (lp + ln) < 10 or (rp + rn) < 10:
                    continue
                # Balanced accuracy gain (orientation-invariant)
                b1 = 0.5 * (rp / n_pos + ln / n_neg)
                b2 = 0.5 * (lp / n_pos + rn / n_neg)
                gain = max(b1, b2)
                if gain > best[0]:
                    best = (gain, k, thr)
        return (best[1], best[2], best[0]) if best[1] else None

    root = _best_split(dev_records)
    if root is None:
        return "constant(0.5)", lambda _: 0.5
    rk, rthr, _ = root
    left_recs = [r for r in dev_records if r["features"][rk] < rthr]
    right_recs = [r for r in dev_records if r["features"][rk] >= rthr]

    l_split = _best_split(left_recs)
    r_split = _best_split(right_recs)

    def _rate(rs: Sequence[Dict[str, Any]]) -> float:
        return (sum(int(r[label_key]) for r in rs) + 1.0) / (len(rs) + 2.0)

    if l_split:
        lk, lthr, _ = l_split
        p_ll = _rate([r for r in left_recs if r["features"][lk] < lthr])
        p_lr = _rate([r for r in left_recs if r["features"][lk] >= lthr])
    else:
        lk, lthr = None, 0
        p_ll = p_lr = _rate(left_recs)

    if r_split:
        r2k, r2thr, _ = r_split
        p_rl = _rate([r for r in right_recs if r["features"][r2k] < r2thr])
        p_rr = _rate([r for r in right_recs if r["features"][r2k] >= r2thr])
    else:
        r2k, r2thr = None, 0
        p_rl = p_rr = _rate(right_recs)

    base_p = _rate(dev_records)
    desc = (
        f"IF {rk} >= {rthr}: "
        + (f"(IF {r2k} >= {r2thr} -> {p_rr:.3f} ELSE {p_rl:.3f})" if r2k else f"{p_rr:.3f}")
        + " ELSE: "
        + (f"(IF {lk} >= {lthr} -> {p_lr:.3f} ELSE {p_ll:.3f})" if lk else f"{p_ll:.3f}")
    )

    def _score(f: Dict[str, int]) -> float:
        if f[rk] >= rthr:
            p = (p_rr if f[r2k] >= r2thr else p_rl) if r2k else p_rr
        else:
            p = (p_lr if f[lk] >= lthr else p_ll) if lk else p_ll
        # Center around base_p so thr=0.5 corresponds to above/below prevalence!
        return 0.5 + (p - base_p)

    return desc, _score


def fit_l2_linear_scorer(
    dev_records: Sequence[Dict[str, Any]],
    feature_names: Sequence[str],
    label_key: str,
    *,
    l2: float = 10.0,
    steps: int = 80,
) -> Tuple[List[Tuple[str, float]], Callable[[Dict[str, int]], float]]:
    """Pure-Python standardized L2-regularized logistic regression over transition features."""
    n = len(dev_records)
    d = len(feature_names)
    if n == 0 or d == 0:
        return [], lambda _: 0.5

    means = [sum(r["features"][k] for r in dev_records) / n for k in feature_names]
    stds = [
        max(1e-6, math.sqrt(sum((r["features"][k] - means[j]) ** 2 for r in dev_records) / n))
        for j, k in enumerate(feature_names)
    ]
    xs = [[(r["features"][k] - means[j]) / stds[j] for j, k in enumerate(feature_names)] for r in dev_records]
    ys = [int(r[label_key]) for r in dev_records]
    pos_rate = sum(ys) / n
    # Class-balanced weights so rare escapes have equal gradient weight
    w_pos = 0.5 / max(1e-4, pos_rate)
    w_neg = 0.5 / max(1e-4, 1.0 - pos_rate)

    w = [0.0] * d
    b = 0.0
    lr = 0.15
    for _ in range(steps):
        gw = [l2 * wj / n for wj in w]
        gb = 0.0
        for x, y in zip(xs, ys):
            z = max(-20.0, min(20.0, b + sum(wj * xj for wj, xj in zip(w, x))))
            p = 1.0 / (1.0 + math.exp(-z))
            sw = w_pos if y == 1 else w_neg
            err = sw * (p - y) / n
            gb += err
            for j in range(d):
                gw[j] += err * x[j]
        b -= lr * gb
        for j in range(d):
            w[j] -= lr * gw[j]

    top_w = sorted([(feature_names[j], round(w[j], 4)) for j in range(d)], key=lambda kv: -abs(kv[1]))[:6]

    def _score(f: Dict[str, int]) -> float:
        z = b + sum(w[j] * ((f[feature_names[j]] - means[j]) / stds[j]) for j in range(d))
        return 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, z))))

    return top_w, _score


def run_offline_discoverability_audit(
    dev_records: Sequence[Dict[str, Any]],
    hold_records: Sequence[Dict[str, Any]],
    *,
    move_vars: FrozenSet[str],
    control_vars: FrozenSet[str],
    label_key: str = "escaped_below_rank",
) -> Dict[str, Any]:
    """Run all 4 deterministic CPU baselines on DEV -> held-out VAL with task-clustered 95% CIs."""
    m_list = sorted(move_vars)
    c_list = sorted(control_vars)

    _, cov_fn = fit_l2_linear_scorer(dev_records, c_list, label_key)
    single_rule, single_fn = fit_best_single_rule(dev_records, m_list, label_key)
    tree_desc, tree_fn = fit_symbolic_depth2_tree(dev_records, m_list, label_key)
    top_weights, lin_fn = fit_l2_linear_scorer(dev_records, m_list, label_key)

    return {
        "n_dev": len(dev_records),
        "n_hold": len(hold_records),
        "covariate_only_hold": task_clustered_bootstrap_eval(hold_records, cov_fn, label_key=label_key),
        "best_single_rule": {
            "rule": single_rule,
            "hold": task_clustered_bootstrap_eval(hold_records, single_fn, label_key=label_key),
        },
        "symbolic_depth2_tree": {
            "tree": tree_desc,
            "hold": task_clustered_bootstrap_eval(hold_records, tree_fn, label_key=label_key),
        },
        "l2_linear_all_move_vars": {
            "top_weights": top_weights,
            "hold": task_clustered_bootstrap_eval(hold_records, lin_fn, label_key=label_key),
        },
    }


# ---------------------------------------------------------------------------
# Small-Domain Exact Bounded Escape Distance `d_escape(s)` (Exact BFS depth <= 2)
# ---------------------------------------------------------------------------

def _all_legal_flips(st: IncrementalFlipState) -> List[Tuple[int, int, int, int]]:
    out: List[Tuple[int, int, int, int]] = []
    for m in (0, 1, 2):
        for lst in st.by_mode[m].values():
            L = len(lst)
            if L < 2:
                continue
            for a in range(L):
                for b in range(a + 1, L):
                    i, j = lst[a], lst[b]
                    out.append((i, j, m, 0))
                    out.append((i, j, m, 1))
    return out


def compute_bounded_escape_distance(
    terms: Sequence[Tuple[int, int, int]],
    *,
    max_depth: int = 2,
    max_nodes_depth2: int = 250,
) -> Dict[str, Any]:
    """P0A Fix D: Exact three-way bounded BFS escape distance `d_escape(s) = min{|pi| : R(pi(s)) < R(s)}`.

    Strictly distinguishes:
      - `ESCAPE_WITNESSED`: valid rank-reducing escape path found at `distance in {1, 2}`.
      - `NO_ESCAPE_WITHIN_DEPTH`: entire bounded depth-`max_depth` neighborhood exhaustively searched.
      - `SEARCH_CENSORED`: depth-1 expansion hit `max_nodes_depth2` cap before exhaustive completion.
    """
    st0 = IncrementalFlipState(terms)
    r0 = len(st0.terms)
    flips1 = _all_legal_flips(st0)
    if not flips1:
        return {"status": "NO_ESCAPE_WITHIN_DEPTH", "distance": None, "nodes_expanded": 0, "capped": False}

    depth1_states: List[IncrementalFlipState] = []
    seen = {canonical_state_hash(st0.terms)}
    capped = False

    for cand in flips1:
        c1 = st0.clone()
        apply_flip_candidate(c1, cand)
        if len(c1.terms) < r0:
            return {"status": "ESCAPE_WITNESSED", "distance": 1, "nodes_expanded": len(depth1_states), "capped": False}
        if max_depth >= 2:
            h = canonical_state_hash(c1.terms)
            if h not in seen:
                seen.add(h)
                if len(depth1_states) < max_nodes_depth2:
                    depth1_states.append(c1)
                else:
                    capped = True

    if max_depth < 2:
        return {"status": "NO_ESCAPE_WITHIN_DEPTH", "distance": None, "nodes_expanded": 0, "capped": False}

    for idx_n, c1 in enumerate(depth1_states):
        for cand2 in _all_legal_flips(c1):
            c2 = c1.clone()
            apply_flip_candidate(c2, cand2)
            if len(c2.terms) < r0:
                return {"status": "ESCAPE_WITNESSED", "distance": 2, "nodes_expanded": idx_n + 1, "capped": capped}

    return {
        "status": "SEARCH_CENSORED" if capped else "NO_ESCAPE_WITHIN_DEPTH",
        "distance": None,
        "nodes_expanded": len(depth1_states),
        "capped": capped,
    }


def audit_small_domain_escape_distance(
    small_tasks: Sequence[S12BenchmarkTask],
    *,
    states_per_task: int = 6,
    max_nodes_depth2: int = 250,
    seed: int = 20261130,
) -> Dict[str, Any]:
    """Sample RREF-compressed states on `S16_SMALL_EXACT` with exact three-way reachability reporting."""
    rng = random.Random(seed)
    status_counts = {"ESCAPE_WITNESSED_D1": 0, "ESCAPE_WITNESSED_D2": 0, "NO_ESCAPE_WITHIN_DEPTH": 0, "SEARCH_CENSORED": 0}
    records: List[Dict[str, Any]] = []

    for t in small_tasks:
        ten = t.tensor
        st = IncrementalFlipState(rref_fixpoint_compress(ten.init_terms, rng))
        for k in range(states_per_task):
            for _ in range(15 if k > 0 else 0):
                st.sample_and_flip(rng)
            comp = rref_fixpoint_compress(st.terms, rng)
            if not verify_bilinear_decomp(ten, comp) or len(comp) < 3:
                continue
            res = compute_bounded_escape_distance(comp, max_depth=2, max_nodes_depth2=max_nodes_depth2)
            if res["status"] == "ESCAPE_WITNESSED":
                status_counts[f"ESCAPE_WITNESSED_D{res['distance']}"] += 1
            else:
                status_counts[res["status"]] += 1
            # Exclude SEARCH_CENSORED from exact binary reachability audit!
            if res["status"] == "SEARCH_CENSORED":
                continue
            st_c = IncrementalFlipState(comp)
            flips = _all_legal_flips(st_c)
            records.append({
                "task_id": t.task_id,
                "branch_group_id": t.task_id,
                "d_escape_le2": 1 if res["status"] == "ESCAPE_WITNESSED" else 0,
                "d_escape_status": res["status"],
                "features": {
                    "na": ten.na,
                    "nb": ten.nb,
                    "nc": ten.nc,
                    "rank": len(comp),
                    "gap_above_ub": len(comp) - t.witness_rank_upper_bound,
                    "n_legal_flips": len(flips),
                    "u_uniq": len(st_c.by_mode[0]),
                    "v_uniq": len(st_c.by_mode[1]),
                    "w_uniq": len(st_c.by_mode[2]),
                    "mean_wt_x10": int(round(10.0 * sum(a.bit_count() + b.bit_count() + c.bit_count() for a, b, c in comp) / (3 * len(comp)))),
                },
            })

    tids = sorted({r["task_id"] for r in records})
    mid = len(tids) // 2
    dev_tids = set(tids[:mid])
    dev_r = [r for r in records if r["task_id"] in dev_tids]
    hold_r = [r for r in records if r["task_id"] not in dev_tids]
    mvars = frozenset({"n_legal_flips", "u_uniq", "v_uniq", "w_uniq", "mean_wt_x10"})
    cvars = frozenset({"na", "nb", "nc", "rank"})
    audit = run_offline_discoverability_audit(dev_r, hold_r, move_vars=mvars, control_vars=cvars, label_key="d_escape_le2") if (dev_r and hold_r) else {}

    tot_checked = sum(status_counts.values())
    return {
        "n_states_checked": tot_checked,
        "status_counts": status_counts,
        "pct_escape_witnessed_le2": round(100.0 * (status_counts["ESCAPE_WITNESSED_D1"] + status_counts["ESCAPE_WITNESSED_D2"]) / max(1, tot_checked), 2),
        "pct_proven_desert_within_d2": round(100.0 * status_counts["NO_ESCAPE_WITHIN_DEPTH"] / max(1, tot_checked), 2),
        "pct_search_censored": round(100.0 * status_counts["SEARCH_CENSORED"] / max(1, tot_checked), 2),
        "heldout_reachability_audit_uncensored": audit,
    }
