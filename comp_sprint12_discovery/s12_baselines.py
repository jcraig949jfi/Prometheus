"""Priority 0.6 & Priority 3 — Strong Reference Baselines for F_2 Bilinear Tensor Rank Search.

Implements two literature-grounded, general unstructured F_2 flip-graph baselines with identical
`IncrementalFlipState` primitives and optional `SearchObserver` telemetry hooks:
  1. `km2023_monitored`: Faithful Kauers & Moosbauer (ISSAC 2023) Flip-Graph Random Walk with
     long paths (`L = 8,000`), equal-rank scheme pool, and fused atomic Plus transitions.
  2. `aih2024_adaptive_search`: Arai, Ichikawa & Hukushima (ISSAC 2024, arXiv:2312.16960)
     Adaptive Flip Graph Algorithm — adaptive path-length schedule, least-visited pool selection,
     and adaptive multi-depth Plus excursions (`depth = 1..2`) under stagnation.
"""
from __future__ import annotations

import random
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from comp_sprint10_alphatensor.s10_core import (
    BilinearTensorF2,
    reduce_bilinear_terms,
    verify_bilinear_decomp,
)
from comp_sprint11_audit.phase_a_km2023 import IncrementalFlipState
from comp_sprint12_discovery.s12_observatory import SearchObserver, canonical_state_hash


def km2023_monitored(
    target: BilinearTensorF2,
    *,
    time_limit_sec: float = 0.50,
    path_limit: int = 8000,
    pool_size: int = 16,
    seed: int = 0,
    observer: Optional[SearchObserver] = None,
    submit_cb: Optional[Callable[[Sequence[Tuple[int, int, int]]], bool]] = None,
) -> Tuple[List[Tuple[int, int, int]], Dict[str, Any]]:
    """Faithful Kauers & Moosbauer (ISSAC 2023) reference solver with neutral observer hooks."""
    t0 = time.perf_counter()
    deadline = t0 + time_limit_sec
    rng = random.Random(seed * 2654435761 + 17)
    init_red = reduce_bilinear_terms(target.init_terms)
    best_terms = list(init_red)
    best_rank = len(best_terms)
    pool: List[List[Tuple[int, int, int]]] = [list(best_terms)]
    total_flips = 0
    total_plus = 0
    walks = 0

    while time.perf_counter() < deadline and best_rank > 1:
        walks += 1
        base_scheme = pool[rng.randrange(len(pool))]
        st = IncrementalFlipState(base_scheme)
        if observer is not None and walks > 1:
            observer.record_restart(st.terms)

        if walks > 3 and (walks % 2 == 0):
            before = list(st.terms) if observer is not None else None
            ok = st.apply_plus_random(rng, target.na, target.nb, target.nc)
            total_plus += 1
            if observer is not None and before is not None:
                observer.record_escape(before, st.terms, ok)

        step = 0
        while step < path_limit:
            if (step & 127) == 0 and time.perf_counter() >= deadline:
                break
            total_flips += 1
            step += 1
            r_before = len(st.terms)
            reduced = st.sample_and_flip(rng)
            r = len(st.terms)
            if observer is not None:
                observer.record_flip(st.terms, r_before, succeeded=(r != r_before or reduced or True))
            if r < best_rank:
                best_rank = r
                best_terms = list(st.terms)
                if submit_cb is not None:
                    submit_cb(best_terms)
                pool = [list(best_terms)]
                walks = 0
                step = 0
            elif r == best_rank and reduced and len(pool) < pool_size:
                pool.append(list(st.terms))
            elif r > best_rank + 1:
                break
        if len(st.terms) == best_rank and len(pool) < pool_size:
            pool.append(list(st.terms))

    assert verify_bilinear_decomp(target, best_terms)
    meta: Dict[str, Any] = {
        "baseline": "KM2023_REF",
        "rank": best_rank,
        "wall_sec": round(time.perf_counter() - t0, 4),
        "total_flips": total_flips,
        "total_plus": total_plus,
        "walks": walks,
    }
    if observer is not None:
        meta["trace"] = observer.finalize(best_terms)
    return best_terms, meta


def aih2024_adaptive_search(
    target: BilinearTensorF2,
    *,
    time_limit_sec: float = 0.50,
    min_path_limit: int = 500,
    max_path_limit: int = 16000,
    pool_size: int = 24,
    seed: int = 0,
    observer: Optional[SearchObserver] = None,
    submit_cb: Optional[Callable[[Sequence[Tuple[int, int, int]]], bool]] = None,
) -> Tuple[List[Tuple[int, int, int]], Dict[str, Any]]:
    """Arai, Ichikawa & Hukushima (ISSAC 2024, arXiv:2312.16960) Adaptive Flip Graph Algorithm.

    Key post-KM-2023 adaptations for unstructured F_2 tensors:
      1. Least-visited / diversity-tracked pool of best-rank schemes (keyed by canonical hash).
      2. Adaptive path length `cur_path_limit` expanding on productive basins and contracting
         when walks stagnate without discovering new schemes.
      3. Adaptive Plus excursion depth (`1` for mild stagnation, `2` for deeper stagnation) with
         controlled descent threshold `best_rank + plus_depth`.
    """
    t0 = time.perf_counter()
    deadline = t0 + time_limit_sec
    rng = random.Random(seed * 11400714819323198485 + 31)
    init_red = reduce_bilinear_terms(target.init_terms)
    best_terms = list(init_red)
    best_rank = len(best_terms)

    h0 = canonical_state_hash(best_terms)
    pool_terms: Dict[str, List[Tuple[int, int, int]]] = {h0: list(best_terms)}
    pool_visits: Dict[str, int] = {h0: 0}

    cur_path_limit = 2000
    stagnant_walks = 0
    total_flips = 0
    total_plus = 0
    walks = 0

    while time.perf_counter() < deadline and best_rank > 1:
        walks += 1
        # Select least-visited pool scheme (with random tie-breaking) for basin diversity
        min_v = min(pool_visits.values())
        least_keys = [k for k, v in pool_visits.items() if v == min_v]
        chosen_k = least_keys[rng.randrange(len(least_keys))]
        pool_visits[chosen_k] += 1

        st = IncrementalFlipState(pool_terms[chosen_k])
        if observer is not None and walks > 1:
            observer.record_restart(st.terms)

        # Adaptive Plus excursion depth based on stagnation duration
        plus_depth = 0
        if stagnant_walks >= 2:
            plus_depth = 2 if (stagnant_walks >= 8 and (stagnant_walks % 3 == 0)) else 1
            for _ in range(plus_depth):
                before = list(st.terms) if observer is not None else None
                ok = st.apply_plus_random(rng, target.na, target.nb, target.nc)
                total_plus += 1
                if observer is not None and before is not None:
                    observer.record_escape(before, st.terms, ok)

        max_allowed_rank = best_rank + max(1, plus_depth)
        discovered_novel = False
        improved = False
        step = 0

        while step < cur_path_limit:
            if (step & 127) == 0 and time.perf_counter() >= deadline:
                break
            total_flips += 1
            step += 1
            r_before = len(st.terms)
            reduced = st.sample_and_flip(rng)
            r = len(st.terms)
            if observer is not None:
                observer.record_flip(st.terms, r_before, succeeded=True)

            if r < best_rank:
                best_rank = r
                best_terms = list(st.terms)
                if submit_cb is not None:
                    submit_cb(best_terms)
                hk = canonical_state_hash(best_terms)
                pool_terms = {hk: list(best_terms)}
                pool_visits = {hk: 0}
                stagnant_walks = 0
                cur_path_limit = min(max_path_limit, max(2000, cur_path_limit))
                improved = True
                discovered_novel = True
                step = 0
                max_allowed_rank = best_rank + 1
            elif r == best_rank and reduced:
                hk = canonical_state_hash(st.terms)
                if hk not in pool_terms:
                    discovered_novel = True
                    if len(pool_terms) >= pool_size:
                        # Evict most-visited scheme to keep pool fresh
                        evict_k = max(pool_visits.items(), key=lambda kv: kv[1])[0]
                        del pool_terms[evict_k]
                        del pool_visits[evict_k]
                    pool_terms[hk] = list(st.terms)
                    pool_visits[hk] = 0
            elif r > max_allowed_rank:
                break

        if not improved:
            if len(st.terms) == best_rank:
                hk = canonical_state_hash(st.terms)
                if hk not in pool_terms and len(pool_terms) < pool_size:
                    pool_terms[hk] = list(st.terms)
                    pool_visits[hk] = 0
                    discovered_novel = True
            if discovered_novel:
                stagnant_walks = max(0, stagnant_walks - 1)
                cur_path_limit = min(max_path_limit, int(cur_path_limit * 1.5))
            else:
                stagnant_walks += 1
                cur_path_limit = max(min_path_limit, int(cur_path_limit * 0.75))

    assert verify_bilinear_decomp(target, best_terms)
    meta: Dict[str, Any] = {
        "baseline": "AIH2024_ADAPTIVE",
        "rank": best_rank,
        "wall_sec": round(time.perf_counter() - t0, 4),
        "total_flips": total_flips,
        "total_plus": total_plus,
        "walks": walks,
        "final_path_limit": cur_path_limit,
        "final_pool_size": len(pool_terms),
    }
    if observer is not None:
        meta["trace"] = observer.finalize(best_terms)
    return best_terms, meta
