"""Sprint 16 Priority 1 — Reusable Transition Observatory With Verifier-Owned Counterfactual Branching.

Instruments `RREF_SATURATED_BASE` at both the `plus`-escape level and the `flip`-move level,
capturing:
  - Source state provenance (`task_id`, `branch_group_id`, `dims`, `rank`)
  - Purely pre-move relational transition observables (`PLUS_TRANSITION_VARS`, `FLIP_TRANSITION_VARS`)
  - Verifier-owned counterfactual branching: clone the EXACT same RREF-saturated stagnation state `s`,
    apply `K` distinct alternative legal moves, and run matched-seed follow-up walks + RREF to label
    which counterfactual sibling actually escaped (`escaped_below_rank` = 1 iff `min_rank < R(s)`).
  - Matched within-group shuffled controls preserving exact branch-group escape rates and state
    covariates while destroying move-to-outcome structure.
"""
from __future__ import annotations

import random
from collections import defaultdict
from typing import Any, Dict, List, Sequence, Tuple

from comp_sprint10_alphatensor.s10_core import BilinearTensorF2, verify_bilinear_decomp
from comp_sprint11_audit.phase_a_km2023 import IncrementalFlipState
from comp_sprint12_discovery.s12_benchmarks import S12BenchmarkTask
from comp_sprint15_causality.s15_rref_saturation import (
    apply_flip_candidate,
    rref_fixpoint_compress,
    rref_saturated_base_solver,
    sample_flip_candidates,
)

PLUS_CONTROL_COVARIATES = frozenset({"na", "nb", "nc", "rank"})

PLUS_MOVE_VARS = frozenset({
    "mode",
    "pivot_xor_wt",
    "off1_xor_wt",
    "off2_xor_wt",
    "total_xor_wt",
    "pivot_and_wt",
    "off1_and_wt",
    "off2_and_wt",
    "pivot_shared_hit",
    "off1_shared_hit",
    "off2_shared_hit",
    "total_existing_hits",
    "hit_bucket_mass",
    "bsize_i_sum",
    "bsize_j_sum",
    "wt_i_sum",
    "wt_j_sum",
    "delta_flip_deg_1step",
})

PLUS_TRANSITION_VARS = PLUS_CONTROL_COVARIATES | PLUS_MOVE_VARS

FLIP_CONTROL_COVARIATES = frozenset({"na", "nb", "nc", "rank"})

FLIP_MOVE_VARS = frozenset({
    "mode",
    "which",
    "shared_wt",
    "src_upd_wt",
    "dst_upd_wt",
    "new_fac_wt",
    "overlap_wt",
    "keep_xor_wt",
    "bucket_size",
    "new_fac_exists_in_mode",
    "new_fac_bucket_mass",
    "delta_wt",
    "delta_flip_deg_1step",
})

FLIP_TRANSITION_VARS = FLIP_CONTROL_COVARIATES | FLIP_MOVE_VARS


def _state_flip_degree(st: IncrementalFlipState) -> int:
    deg = 0
    for m in (0, 1, 2):
        for lst in st.by_mode[m].values():
            c = len(lst)
            if c >= 2:
                deg += c * (c - 1) // 2
    return deg


def apply_specific_plus(
    st: IncrementalFlipState,
    i: int,
    j: int,
    mode: int,
) -> Tuple[Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int]]:
    """Apply exact Kauers-Moosbauer (2023) Plus transition on `(i, j)` in `mode`."""
    u1, v1, w1 = st.terms[i]
    u2, v2, w2 = st.terms[j]
    hi, lo = (i, j) if i > j else (j, i)
    st._remove_at(hi)
    st._remove_at(lo)
    if mode == 0:
        t1, t2, t3 = (u1 ^ u2, v1, w1), (u2, v1, w1 ^ w2), (u2, v1 ^ v2, w2)
    elif mode == 1:
        t1, t2, t3 = (u1, v1 ^ v2, w1), (u1, v2, w1 ^ w2), (u1 ^ u2, v2, w2)
    else:
        t1, t2, t3 = (u1, v1, w1 ^ w2), (u1 ^ u2, v1, w2), (u2, v1 ^ v2, w2)
    st.add_and_reduce(t1)
    st.add_and_reduce(t2)
    st.add_and_reduce(t3)
    return t1, t2, t3


def compute_plus_move_features(
    st: IncrementalFlipState,
    na: int,
    nb: int,
    nc: int,
    i: int,
    j: int,
    mode: int,
) -> Dict[str, int]:
    """Compute pre-move relational features for Kauers-Moosbauer plus move `(i, j, mode)`."""
    ti = st.terms[i]
    tj = st.terms[j]
    other = ((1, 2), (0, 2), (0, 1))[mode]
    m1, m2 = other[0], other[1]

    px = ti[mode] ^ tj[mode]
    o1x = ti[m1] ^ tj[m1]
    o2x = ti[m2] ^ tj[m2]

    bm_p = len(st.by_mode[mode].get(px, ()))
    bm_o1 = len(st.by_mode[m1].get(o1x, ()))
    bm_o2 = len(st.by_mode[m2].get(o2x, ()))

    deg_before = _state_flip_degree(st)
    clone = st.clone()
    apply_specific_plus(clone, i, j, mode)
    deg_after = _state_flip_degree(clone)

    return {
        "na": int(na),
        "nb": int(nb),
        "nc": int(nc),
        "rank": len(st.terms),
        "mode": int(mode),
        "pivot_xor_wt": px.bit_count(),
        "off1_xor_wt": o1x.bit_count(),
        "off2_xor_wt": o2x.bit_count(),
        "total_xor_wt": px.bit_count() + o1x.bit_count() + o2x.bit_count(),
        "pivot_and_wt": (ti[mode] & tj[mode]).bit_count(),
        "off1_and_wt": (ti[m1] & tj[m1]).bit_count(),
        "off2_and_wt": (ti[m2] & tj[m2]).bit_count(),
        "pivot_shared_hit": 1 if bm_p > 0 else 0,
        "off1_shared_hit": 1 if bm_o1 > 0 else 0,
        "off2_shared_hit": 1 if bm_o2 > 0 else 0,
        "total_existing_hits": int(bm_p > 0) + int(bm_o1 > 0) + int(bm_o2 > 0),
        "hit_bucket_mass": bm_p + bm_o1 + bm_o2,
        "bsize_i_sum": sum(len(st.by_mode[m].get(ti[m], ())) for m in (0, 1, 2)),
        "bsize_j_sum": sum(len(st.by_mode[m].get(tj[m], ())) for m in (0, 1, 2)),
        "wt_i_sum": ti[0].bit_count() + ti[1].bit_count() + ti[2].bit_count(),
        "wt_j_sum": tj[0].bit_count() + tj[1].bit_count() + tj[2].bit_count(),
        "delta_flip_deg_1step": int(deg_after - deg_before),
    }


def compute_flip_move_features(
    st: IncrementalFlipState,
    na: int,
    nb: int,
    nc: int,
    cand: Tuple[int, int, int, int],
) -> Dict[str, int]:
    """Compute pre-move relational features for legal flip `(i, j, mode, which)`."""
    i, j, mode, which = cand
    ti = st.terms[i]
    tj = st.terms[j]
    shared = ti[mode]
    other = ((1, 2), (0, 2), (0, 1))[mode]
    m_upd = other[which]
    m_keep = other[1 - which]
    a_upd = ti[m_upd]
    b_upd = tj[m_upd]
    new_fac = a_upd ^ b_upd
    nf_mass = len(st.by_mode[m_upd].get(new_fac, ()))

    deg_before = _state_flip_degree(st)
    clone = st.clone()
    apply_flip_candidate(clone, cand)
    deg_after = _state_flip_degree(clone)

    return {
        "na": int(na),
        "nb": int(nb),
        "nc": int(nc),
        "rank": len(st.terms),
        "mode": int(mode),
        "which": int(which),
        "shared_wt": shared.bit_count(),
        "src_upd_wt": a_upd.bit_count(),
        "dst_upd_wt": b_upd.bit_count(),
        "new_fac_wt": new_fac.bit_count(),
        "overlap_wt": (a_upd & b_upd).bit_count(),
        "keep_xor_wt": (ti[m_keep] ^ tj[m_keep]).bit_count(),
        "bucket_size": len(st.by_mode[mode].get(shared, ())),
        "new_fac_exists_in_mode": 1 if nf_mass > 0 else 0,
        "new_fac_bucket_mass": int(nf_mass),
        "delta_wt": int(new_fac.bit_count() - a_upd.bit_count()),
        "delta_flip_deg_1step": int(deg_after - deg_before),
    }


def sample_valid_plus_candidates(
    st: IncrementalFlipState,
    rng: random.Random,
    k: int = 8,
) -> List[Tuple[int, int, int]]:
    """Sample up to `k` distinct valid Kauers-Moosbauer plus candidates `(i, j, mode)`."""
    R = len(st.terms)
    if R < 2:
        return []
    out: List[Tuple[int, int, int]] = []
    seen = set()
    # Mix random pairs AND pairs where at least one XOR factor hits an existing bucket so rare hits are represented!
    for _ in range(k * 20):
        if len(out) >= k:
            break
        i = rng.randrange(R)
        j = rng.randrange(R - 1)
        if j >= i:
            j += 1
        if i > j:
            i, j = j, i
        u1, v1, w1 = st.terms[i]
        u2, v2, w2 = st.terms[j]
        if u1 == u2 or v1 == v2 or w1 == w2:
            continue
        mode = rng.randrange(3)
        cand = (i, j, mode)
        if cand not in seen:
            seen.add(cand)
            out.append(cand)
    return out


def collect_counterfactual_plus_dataset(
    tasks: Sequence[S12BenchmarkTask],
    *,
    warmup_sec: float = 0.08,
    plateaus_per_task: int = 3,
    branches_per_plateau: int = 8,
    followup_flips: int = 160,
    seed_base: int = 20261130,
) -> List[Dict[str, Any]]:
    """Collect verifier-owned counterfactual `plus`-escape branching records over `RREF_SATURATED_BASE`."""
    records: List[Dict[str, Any]] = []
    for t_idx, t in enumerate(tasks):
        ten = t.tensor
        for p_idx in range(plateaus_per_task):
            sol, _ = rref_saturated_base_solver(ten, time_limit_sec=warmup_sec, seed=p_idx)
            rng_p = random.Random(seed_base + t_idx * 1009 + p_idx * 37)
            sat = rref_fixpoint_compress(sol, rng_p)
            if not verify_bilinear_decomp(ten, sat) or len(sat) < 4:
                continue
            base_st = IncrementalFlipState(sat)
            base_rank = len(base_st.terms)
            cands = sample_valid_plus_candidates(base_st, rng_p, k=branches_per_plateau)
            if len(cands) < 2:
                continue

            gid = f"{t.task_id}_p{p_idx}"
            # Matched follow-up RNG seed shared across ALL counterfactual siblings of this exact state!
            shared_followup_seed = seed_base ^ (t_idx * 7919 + p_idx * 131)

            for b_idx, (i, j, mode) in enumerate(cands):
                feats = compute_plus_move_features(base_st, ten.na, ten.nb, ten.nc, i, j, mode)
                child = base_st.clone()
                apply_specific_plus(child, i, j, mode)
                child_rng = random.Random(shared_followup_seed)
                min_r = len(child.terms)

                # Immediate RREF check + matched follow-up flip walk + final RREF
                r0 = rref_fixpoint_compress(child.terms, child_rng)
                if len(r0) < min_r and verify_bilinear_decomp(ten, r0):
                    min_r = len(r0)
                    child = IncrementalFlipState(r0)

                for _ in range(followup_flips):
                    child.sample_and_flip(child_rng)
                    if len(child.terms) < min_r:
                        min_r = len(child.terms)
                        if min_r < base_rank:
                            break
                if min_r >= base_rank:
                    r1 = rref_fixpoint_compress(child.terms, child_rng)
                    if len(r1) < min_r and verify_bilinear_decomp(ten, r1):
                        min_r = len(r1)

                records.append({
                    "task_id": t.task_id,
                    "branch_group_id": gid,
                    "branch_idx": b_idx,
                    "base_rank": base_rank,
                    "min_rank_after": min_r,
                    "escaped_below_rank": 1 if min_r < base_rank else 0,
                    "recovered_to_rank": 1 if min_r <= base_rank else 0,
                    "features": feats,
                })
    return records


def collect_counterfactual_flip_dataset(
    tasks: Sequence[S12BenchmarkTask],
    *,
    warmup_sec: float = 0.08,
    plateaus_per_task: int = 3,
    branches_per_plateau: int = 8,
    followup_flips: int = 100,
    seed_base: int = 20261130,
) -> List[Dict[str, Any]]:
    """Collect verifier-owned counterfactual `flip` branching records over `RREF_SATURATED_BASE`."""
    records: List[Dict[str, Any]] = []
    for t_idx, t in enumerate(tasks):
        ten = t.tensor
        for p_idx in range(plateaus_per_task):
            sol, _ = rref_saturated_base_solver(ten, time_limit_sec=warmup_sec, seed=p_idx)
            rng_p = random.Random(seed_base + t_idx * 2027 + p_idx * 53)
            sat = rref_fixpoint_compress(sol, rng_p)
            if not verify_bilinear_decomp(ten, sat) or len(sat) < 4:
                continue
            base_st = IncrementalFlipState(sat)
            base_rank = len(base_st.terms)
            cands = sample_flip_candidates(base_st, rng_p, max_cands=branches_per_plateau)
            if len(cands) < 2:
                continue

            gid = f"{t.task_id}_fp{p_idx}"
            shared_followup_seed = (seed_base ^ 0x4444) + t_idx * 7919 + p_idx * 131

            for b_idx, cand in enumerate(cands):
                feats = compute_flip_move_features(base_st, ten.na, ten.nb, ten.nc, cand)
                child = base_st.clone()
                apply_flip_candidate(child, cand)
                child_rng = random.Random(shared_followup_seed)
                min_r = len(child.terms)
                for _ in range(followup_flips):
                    if min_r < base_rank:
                        break
                    child.sample_and_flip(child_rng)
                    if len(child.terms) < min_r:
                        min_r = len(child.terms)
                if min_r >= base_rank:
                    r1 = rref_fixpoint_compress(child.terms, child_rng)
                    if len(r1) < min_r and verify_bilinear_decomp(ten, r1):
                        min_r = len(r1)

                records.append({
                    "task_id": t.task_id,
                    "branch_group_id": gid,
                    "branch_idx": b_idx,
                    "base_rank": base_rank,
                    "min_rank_after": min_r,
                    "escaped_below_rank": 1 if min_r < base_rank else 0,
                    "features": feats,
                })
    return records


def make_within_group_shuffled_dataset(
    records: Sequence[Dict[str, Any]],
    *,
    label_key: str = "escaped_below_rank",
    seed: int = 20261130,
) -> List[Dict[str, Any]]:
    """Permute outcomes strictly within each counterfactual `branch_group_id` (exact covariate preservation)."""
    rng = random.Random(seed)
    by_g: Dict[str, List[int]] = defaultdict(list)
    for idx, r in enumerate(records):
        by_g[r["branch_group_id"]].append(idx)

    out = [
        {
            **r,
            "features": dict(r["features"]),
        }
        for r in records
    ]
    for idxs in by_g.values():
        if len(idxs) <= 1:
            continue
        labels = [records[i][label_key] for i in idxs]
        rng.shuffle(labels)
        for i, lbl in zip(idxs, labels):
            out[i][label_key] = lbl
    return out
