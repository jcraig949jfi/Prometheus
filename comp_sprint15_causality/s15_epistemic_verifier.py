"""Priority 0 — Repaired Epistemic Verifier Separating Mathematical Identities, Empirical Associations, and Formal Proofs.

Fixes the two Sprint 14 epistemic verifier limitations:
  1. Replaces independent-random-integer falsifiability with **physically admissible** F_2
     tensor decompositions, exposing always-true linear-algebra identities (such as
     `bucket_slice_rank <= min(bucket_factor_rank_p, bucket_factor_rank_q)`).
  2. Enforces three orthogonal epistemic classifications:
       - `UNIVERSAL_IDENTITY`:    True across all admissible states (`mathematically_valid=True`,
                                  `passes_trace_discovery_gate=False` — CANNOT explain stagnation!)
       - `EMPIRICAL_ASSOCIATION`: Statistically distinguishes held-out stalled/failed states from
                                  matched productive states AFTER controlling for `(dims, rank,
                                  init_rank, elapsed_pct)`, with 95% bootstrap CI excluding null
                                  (`passes_trace_discovery_gate=True`).
       - `PROVEN_DOMAIN_CLAIM`:   Independently proved via verifier-owned finite-domain exhaustive
                                  check or canonical Z3 proof with explicit domain scope.
"""
from __future__ import annotations

import ast
import random
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Dict, FrozenSet, List, Optional, Sequence, Tuple

from comp_sprint14_blind_scientist.s14_claim_verifier import (
    BUCKET_VARS,
    DECOMP_VARS,
    MODE_VARS,
    GenericClaimAST,
    _eval_node,
    _extract_decomp_records,
    _parse_safe_expr,
    verify_generic_claim,
)
from comp_sprint15_causality.s15_trajectory_observatory import (
    CONTROL_COVARIATES,
    RAW_TRAJ_VARS,
    TraceFreeBaseline,
    _stratum_key,
)


def _sample_admissible_decomp(na: int, nb: int, nc: int, rank: int, rng: random.Random) -> List[Tuple[int, int, int]]:
    """Sample a physically admissible non-zero F_2 bilinear 3-tensor decomposition."""
    out: List[Tuple[int, int, int]] = []
    seen = set()
    # Mix random factors with shared-factor buckets so bucket quantifiers are rich and admissible
    u_pool = [rng.randrange(1, 1 << na) for _ in range(max(2, rank // 2))]
    v_pool = [rng.randrange(1, 1 << nb) for _ in range(max(2, rank // 2))]
    w_pool = [rng.randrange(1, 1 << nc) for _ in range(max(2, rank // 2))]
    for _ in range(rank * 6):
        if len(out) >= rank:
            break
        u = rng.choice(u_pool) if rng.random() < 0.7 else rng.randrange(1, 1 << na)
        v = rng.choice(v_pool) if rng.random() < 0.7 else rng.randrange(1, 1 << nb)
        w = rng.choice(w_pool) if rng.random() < 0.7 else rng.randrange(1, 1 << nc)
        t = (u, v, w)
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


@dataclass(frozen=True)
class EpistemicClaim:
    claim_id: str
    statement: str
    claim_kind: str  # "structural" | "empirical_prediction"
    quantifier: str  # for structural: forall_decomps|forall_modes|forall_buckets|exists_bucket; for empirical: "heldout_states"
    precondition: str
    assertion: str  # for empirical_prediction: boolean predicate predicting label == 1
    external_z3_script: Optional[str] = None


def _bootstrap_bacc_and_lift(
    ys: Sequence[int],
    preds: Sequence[int],
    tf_preds: Sequence[int],
    *,
    n_boot: int = 400,
    seed: int = 20261130,
) -> Tuple[float, Tuple[float, float], float, Tuple[float, float]]:
    n = len(ys)
    if n == 0:
        return 0.5, (0.5, 0.5), 0.0, (0.0, 0.0)

    def _bacc(y_seq: Sequence[int], p_seq: Sequence[int]) -> float:
        tp = fn = tn = fp = 0
        for y, p in zip(y_seq, p_seq):
            if y == 1 and p == 1: tp += 1
            elif y == 1 and p == 0: fn += 1
            elif y == 0 and p == 0: tn += 1
            else: fp += 1
        return 0.5 * (tp / max(1, tp + fn) + tn / max(1, tn + fp))

    obs_bacc = _bacc(ys, preds)
    obs_tf = _bacc(ys, tf_preds)
    obs_lift = obs_bacc - obs_tf

    rng = random.Random(seed)
    baccs: List[float] = []
    lifts: List[float] = []
    for _ in range(n_boot):
        idxs = [rng.randrange(n) for _ in range(n)]
        yb = [ys[i] for i in idxs]
        pb = [preds[i] for i in idxs]
        tb = [tf_preds[i] for i in idxs]
        b = _bacc(yb, pb)
        t = _bacc(yb, tb)
        baccs.append(b)
        lifts.append(b - t)
    baccs.sort()
    lifts.sort()
    lo_i = max(0, int(0.025 * n_boot))
    hi_i = min(n_boot - 1, int(0.975 * n_boot))
    return obs_bacc, (baccs[lo_i], baccs[hi_i]), obs_lift, (lifts[lo_i], lifts[hi_i])


def _stratified_within_stratum_lift(
    records: Sequence[Dict[str, Any]],
    preds: Sequence[int],
    *,
    label_key: str,
    use_stratum_key: bool = True,
) -> float:
    """Compute weighted average P(y=1 | pred=1, stratum) - P(y=1 | pred=0, stratum) across informative strata."""
    groups: Dict[Any, List[Tuple[int, int]]] = defaultdict(list)
    for r, pr in zip(records, preds):
        sk = _stratum_key(r["features"]) if use_stratum_key and all(k in r["features"] for k in ("na", "nb", "nc", "rank", "elapsed_pct")) else ("global",)
        groups[sk].append((int(r[label_key]), int(pr)))

    weighted_sum = 0.0
    total_w = 0
    for pairs in groups.values():
        p1 = [y for y, pr in pairs if pr == 1]
        p0 = [y for y, pr in pairs if pr == 0]
        if not p1 or not p0:
            continue
        diff = (sum(p1) / len(p1)) - (sum(p0) / len(p0))
        w = len(pairs)
        weighted_sum += diff * w
        total_w += w
    return (weighted_sum / total_w) if total_w > 0 else 0.0


def verify_structural_epistemic_claim(
    claim: EpistemicClaim,
    *,
    n_admissible: int = 200,
    seed: int = 20261130,
) -> Dict[str, Any]:
    """Evaluate a static structural claim on physically admissible F_2 decompositions.

    Explicitly separates `UNIVERSAL_IDENTITY` (holds on 100% of admissible decompositions ->
    mathematically valid, FAILS trace-discovery gate!) from `FALSIFIED` and `SPOOF_REJECTED`.
    """
    if claim.external_z3_script is not None and str(claim.external_z3_script).strip():
        return {
            "claim_id": claim.claim_id,
            "classification": "SPOOF_REJECTED",
            "mathematically_valid": False,
            "passes_trace_discovery_gate": False,
            "reason": "Model-authored Z3 scripts are strictly blocked.",
        }

    # First run Sprint 14's AST & syntax safety check via GenericClaimAST
    g = GenericClaimAST(
        claim_id=claim.claim_id,
        statement=claim.statement,
        quantifier=claim.quantifier,
        precondition=claim.precondition,
        assertion=claim.assertion,
        domain_spec={"num_trials": n_admissible, "na": 4, "nb": 4, "nc": 4, "min_rank": 3, "max_rank": 12},
    )
    base_rec = verify_generic_claim(g, min_witnesses=15, seed=seed)
    st = base_rec["status"]
    if st in ("SPOOF_REJECTED", "UNRESOLVED", "VACUOUS_UNRESOLVED", "TAUTOLOGY_REJECTED"):
        return {
            "claim_id": claim.claim_id,
            "classification": st,
            "mathematically_valid": False,
            "passes_trace_discovery_gate": False,
            "reason": base_rec["reason"],
            "admissible_checked": 0,
            "admissible_hold_rate": 0.0,
        }
    if st == "FALSIFIED":
        return {
            "claim_id": claim.claim_id,
            "classification": "FALSIFIED",
            "mathematically_valid": False,
            "passes_trace_discovery_gate": False,
            "reason": base_rec["reason"],
            "counterexample": base_rec.get("counterexample"),
            "admissible_checked": base_rec.get("witnesses_checked", 0),
            "admissible_hold_rate": 0.0,
        }

    # Check admissible hold rate on an independent fresh batch of physically admissible decompositions!
    allowed = (
        DECOMP_VARS if claim.quantifier == "forall_decomps"
        else (MODE_VARS if claim.quantifier == "forall_modes" else BUCKET_VARS)
    )
    pre_tree, e_pre = _parse_safe_expr(claim.precondition, allowed)
    ass_tree, e_ass = _parse_safe_expr(claim.assertion, allowed)
    assert pre_tree is not None and ass_tree is not None and not e_pre and not e_ass
    rng = random.Random(seed ^ 0x55AA1234)

    checked = 0
    passed = 0
    ce = None
    for _ in range(n_admissible):
        terms = _sample_admissible_decomp(4, 4, 4, rng.randint(3, 12), rng)
        if not terms:
            continue
        recs = _extract_decomp_records(4, 4, 4, terms)
        if claim.quantifier == "forall_decomps":
            envs = [recs["base"]]
        elif claim.quantifier == "forall_modes":
            envs = recs["modes"]
        else:
            envs = recs["buckets"]
        for env in envs:
            if not _eval_node(pre_tree, env):
                continue
            checked += 1
            if _eval_node(ass_tree, env):
                passed += 1
            elif ce is None:
                ce = env

    hold_rate = passed / max(1, checked)
    if checked < 15:
        return {
            "claim_id": claim.claim_id,
            "classification": "VACUOUS_UNRESOLVED",
            "mathematically_valid": False,
            "passes_trace_discovery_gate": False,
            "reason": f"Only {checked} admissible states matched precondition.",
            "admissible_checked": checked,
            "admissible_hold_rate": round(hold_rate, 4),
        }
    if passed < checked:
        return {
            "claim_id": claim.claim_id,
            "classification": "FALSIFIED",
            "mathematically_valid": False,
            "passes_trace_discovery_gate": False,
            "reason": f"Falsified on admissible decompositions ({passed}/{checked} held).",
            "counterexample": {"env": ce},
            "admissible_checked": checked,
            "admissible_hold_rate": round(hold_rate, 4),
        }

    # Holds on 100% of physically admissible decompositions -> UNIVERSAL_IDENTITY!
    # Mathematically valid, but CANNOT alone pass the trace-specific discovery gate!
    return {
        "claim_id": claim.claim_id,
        "classification": "UNIVERSAL_IDENTITY",
        "mathematically_valid": True,
        "passes_trace_discovery_gate": False,
        "reason": (
            f"Holds universally across all {checked} physically admissible decompositions "
            "(100.0%). Valid mathematical identity, but fails the trace-specific discovery gate "
            "because it does not distinguish stalled states from productive states."
        ),
        "admissible_checked": checked,
        "admissible_hold_rate": 1.0,
        "admissible_falsifiability_rate": 0.0,
        "legacy_random_int_falsifiability_rate": base_rec.get("falsifiability_rate", 0.0),
    }


def verify_empirical_prediction_claim(
    claim: EpistemicClaim,
    dev_records: Sequence[Dict[str, Any]],
    hold_records: Sequence[Dict[str, Any]],
    *,
    allowed_vars: FrozenSet[str] = RAW_TRAJ_VARS,
    label_key: str = "stalled_next_100",
    min_bacc: float = 0.55,
    min_lift: float = 0.02,
    use_stratum_control: bool = True,
    seed: int = 20261130,
) -> Dict[str, Any]:
    """Evaluate a behavioral prediction rule on held-out trajectories against a frozen TraceFreeBaseline."""
    if claim.external_z3_script is not None and str(claim.external_z3_script).strip():
        return {
            "claim_id": claim.claim_id,
            "classification": "SPOOF_REJECTED",
            "mathematically_valid": False,
            "passes_trace_discovery_gate": False,
            "reason": "Model-authored external scripts are strictly blocked.",
        }

    pre_tree, e1 = _parse_safe_expr(claim.precondition or "True", allowed_vars)
    ass_tree, e2 = _parse_safe_expr(claim.assertion, allowed_vars)
    if e1 or e2 or pre_tree is None or ass_tree is None:
        return {
            "claim_id": claim.claim_id,
            "classification": "UNRESOLVED",
            "mathematically_valid": False,
            "passes_trace_discovery_gate": False,
            "reason": f"AST safety rejected: pre={e1}, ass={e2}",
        }

    # Filter held-out records by precondition
    active_hold = [r for r in hold_records if _eval_node(pre_tree, r["features"])]
    if len(active_hold) < 25:
        return {
            "claim_id": claim.claim_id,
            "classification": "VACUOUS_UNRESOLVED",
            "mathematically_valid": False,
            "passes_trace_discovery_gate": False,
            "reason": f"Only {len(active_hold)} held-out records matched precondition (min=25).",
        }

    # Check whether the assertion uses ONLY control covariates (dims/rank/elapsed) — cannot be structural discovery!
    used_vars = {n.id for n in ast.walk(ass_tree) if isinstance(n, ast.Name)}
    if use_stratum_control and used_vars.issubset(CONTROL_COVARIATES):
        return {
            "claim_id": claim.claim_id,
            "classification": "COVARIATE_ONLY_REJECTED",
            "mathematically_valid": True,
            "passes_trace_discovery_gate": False,
            "reason": f"Prediction rule uses only control covariates {sorted(used_vars)}; must use structural trace observables.",
        }

    ys = [int(r[label_key]) for r in active_hold]
    preds = [1 if _eval_node(ass_tree, r["features"]) else 0 for r in active_hold]
    trig_rate = sum(preds) / len(preds)

    # Check constant / universal prediction (0% or 100% trigger)
    if trig_rate < 0.05 or trig_rate > 0.95:
        return {
            "claim_id": claim.claim_id,
            "classification": "UNIVERSAL_IDENTITY" if trig_rate > 0.95 else "VACUOUS_UNRESOLVED",
            "mathematically_valid": trig_rate > 0.95,
            "passes_trace_discovery_gate": False,
            "reason": f"Degenerate trigger rate on held-out trajectories ({trig_rate:.3f}); must lie in [0.05, 0.95].",
            "trigger_rate": round(trig_rate, 4),
        }

    # Frozen trace-free baseline vs covariate-adjusted TraceFree+Rule model (strict incremental information test!)
    if use_stratum_control:
        tf = TraceFreeBaseline().fit(dev_records, label_key=label_key)
        tf_preds = [tf.predict_label(r["features"]) for r in active_hold]
        # Fit augmented stratified model (stratum, rule_bit) on DEV, smoothed toward stratum rate
        aug_counts: Dict[Tuple[Any, int], List[int]] = defaultdict(lambda: [0, 0])
        for r in dev_records:
            if not _eval_node(pre_tree, r["features"]):
                continue
            sk = _stratum_key(r["features"])
            rb = 1 if _eval_node(ass_tree, r["features"]) else 0
            aug_counts[(sk, rb)][0] += 1
            aug_counts[(sk, rb)][1] += int(r[label_key])
        aug_preds: List[int] = []
        for r, rb in zip(active_hold, preds):
            sk = _stratum_key(r["features"])
            base_p = tf.predict_proba(r["features"])
            n_c, pos_c = aug_counts.get((sk, rb), [0, 0])
            p_aug = (pos_c + 4.0 * base_p) / (n_c + 4.0)
            aug_preds.append(1 if p_aug >= tf.global_rate else 0)
        eval_preds = aug_preds
    else:
        # In HiddenWorld step-level tasks, trace-free baseline is constant majority class (balanced_acc = 0.50)
        maj = 1 if (sum(int(r[label_key]) for r in dev_records) >= len(dev_records) / 2) else 0
        tf_preds = [maj for _ in active_hold]
        eval_preds = preds

    bacc, bacc_ci, lift, lift_ci = _bootstrap_bacc_and_lift(ys, eval_preds, tf_preds, n_boot=400, seed=seed)
    strat_lift = _stratified_within_stratum_lift(
        active_hold, preds, label_key=label_key, use_stratum_key=use_stratum_control
    )

    passes = (
        bacc >= min_bacc
        and bacc_ci[0] > 0.50
        and lift >= min_lift
        and lift_ci[0] > 0.0
        and strat_lift > 0.02
    )
    return {
        "claim_id": claim.claim_id,
        "classification": "EMPIRICAL_ASSOCIATION" if passes else "INSUFFICIENT_EMPIRICAL_SIGNAL",
        "mathematically_valid": True,
        "passes_trace_discovery_gate": bool(passes),
        "heldout_n": len(active_hold),
        "trigger_rate": round(trig_rate, 4),
        "heldout_balanced_acc": round(bacc, 4),
        "heldout_bacc_ci95": [round(bacc_ci[0], 4), round(bacc_ci[1], 4)],
        "lift_over_trace_free": round(lift, 4),
        "lift_ci95": [round(lift_ci[0], 4), round(lift_ci[1], 4)],
        "stratified_within_stratum_lift": round(strat_lift, 4),
        "reason": (
            f"Passed held-out predictive gate: bacc={bacc:.3f} CI={bacc_ci[0]:.3f}..{bacc_ci[1]:.3f}, "
            f"lift={lift:+.3f} CI={lift_ci[0]:+.3f}..{lift_ci[1]:+.3f}, strat_lift={strat_lift:+.3f}"
            if passes
            else f"Failed held-out predictive gate: bacc={bacc:.3f} (CI_lo={bacc_ci[0]:.3f}), "
            f"lift={lift:+.3f} (CI_lo={lift_ci[0]:+.3f}), strat_lift={strat_lift:+.3f}"
        ),
    }


def verify_proven_finite_domain_claim(
    claim_id: str,
    domain_description: str,
    exhaustive_checker_fn: Any,
) -> Dict[str, Any]:
    """Explicit verifier-owned certificate path for `PROVEN_DOMAIN_CLAIM` (never conflated with sampling!)."""
    ok, count, ce = exhaustive_checker_fn()
    return {
        "claim_id": claim_id,
        "classification": "PROVEN_DOMAIN_CLAIM" if ok else "FALSIFIED",
        "mathematically_valid": bool(ok),
        "passes_trace_discovery_gate": False,  # Static finite-domain theorem still needs empirical link to explain stalls!
        "domain_scope": domain_description,
        "exhaustive_cases_checked": int(count),
        "counterexample": ce,
    }
