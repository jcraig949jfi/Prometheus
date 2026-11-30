"""Priority 1 — Known-Operator Saturation Ablation & SHA-256-Sealed `RREF_SATURATED_BASE`.

Systematically ablates every known RREF/bucket-slice mechanism from Sprints 13 and 14 across
multiple wall-clock budgets (`0.10s`, `0.25s`, `0.50s`, `1.00s`) to separate:
  1. Front-loaded initialization compression (`RREF_MIN2_INIT_ONLY`)
  2. Stagnation-triggered compression (`RREF_MIN2_STAG_ONLY`)
  3. Repeated 3-mode fixpoint compression (`RREF_MIN2_INIT_STAG`)
  4. Exact-preserving slice basis-shear escape (`RREF_MIN2_FULL_JUMP`, matching Sprint 14's #1 `SliceRankCompression`)
  5. Sprint 13 `HYP08` (`min_k = 3`, single pass)

Freezes the verified saturated baseline `rref_saturated_base_solver` (SHA-256 sealed) with
externally enforced verifier-owned `OperatorPlugin` injection (`EnforcedSaturatedRunner`),
where `OFF` executes ZERO lines of model-authored code.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import queue
import random
import statistics
import subprocess
import sys
import threading
import time
from collections import defaultdict
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from comp_sprint10_alphatensor.s10_core import (
    BilinearTensorF2,
    reduce_bilinear_terms,
    verify_bilinear_decomp,
)
from comp_sprint11_audit.phase_a_km2023 import IncrementalFlipState
from comp_sprint12_discovery.s12_benchmarks import S12BenchmarkTask
from comp_sprint12_discovery.s12_observatory import canonical_state_hash
from comp_sprint14_blind_scientist.s14_operator_injection import (
    S13_HYP08_FROZEN_PLUGIN_SOURCE,
    EnforcedPluginRunner,
    validate_plugin_ast,
)


def compile_operator_plugin(plugin_source: str) -> Dict[str, Callable[..., Any]]:
    """AST-validate and compile a standalone OperatorPlugin into hook callables."""
    ast_err = validate_plugin_ast(plugin_source)
    if ast_err is not None:
        raise ValueError(f"plugin_ast_rejected: {ast_err}")
    ns: Dict[str, Any] = {}
    exec(compile(plugin_source, "s15_operator_plugin", "exec"), ns)
    hooks: Dict[str, Callable[..., Any]] = {}
    for hname in ("on_init", "on_stagnation", "select_flip"):
        if callable(ns.get(hname)):
            hooks[hname] = ns[hname]
    if not hooks:
        raise ValueError("plugin_missing_hooks: must define at least one of on_init, on_stagnation, select_flip")
    return hooks


def sample_flip_candidates(
    st: IncrementalFlipState,
    rng: random.Random,
    max_cands: int = 32,
) -> List[Tuple[int, int, int, int]]:
    """Collect up to `max_cands` legal flip candidates `(i, j, mode, which)` without O(R^2) blowup."""
    cands: List[Tuple[int, int, int, int]] = []
    for m in (0, 1, 2):
        for lst in st.by_mode[m].values():
            L = len(lst)
            if L < 2:
                continue
            for a in range(L):
                for b in range(a + 1, L):
                    i, j = lst[a], lst[b]
                    cands.append((i, j, m, 0))
                    cands.append((i, j, m, 1))
    if len(cands) > max_cands:
        return rng.sample(cands, max_cands)
    return cands


def apply_flip_candidate(st: IncrementalFlipState, cand: Tuple[int, int, int, int]) -> bool:
    """Execute a specific legal flip `(i, j, mode, which)` on `IncrementalFlipState`. Returns True if rank dropped."""
    i, j, m, tw = cand
    if i < j:
        i, j = j, i
    u1, v1, w1 = st.terms[i]
    u2, v2, w2 = st.terms[j]
    if m == 0:
        nt1, nt2 = ((u1, v1, w1 ^ w2), (u2, v1 ^ v2, w2)) if tw == 0 else ((u1, v1 ^ v2, w1), (u2, v2, w1 ^ w2))
    elif m == 1:
        nt1, nt2 = ((u1, v1, w1 ^ w2), (u1 ^ u2, v2, w2)) if tw == 0 else ((u1 ^ u2, v1, w1), (u2, v2, w1 ^ w2))
    else:
        nt1, nt2 = ((u1, v1 ^ v2, w1), (u1 ^ u2, v2, w2)) if tw == 0 else ((u1 ^ u2, v1, w1), (u2, v1 ^ v2, w2))
    rb = len(st.terms)
    st._remove_at(i)
    st._remove_at(j)
    st.add_and_reduce(nt1)
    st.add_and_reduce(nt2)
    return len(st.terms) < rb


# ---------------------------------------------------------------------------
# Ablation Plugin Sources (Exact-Preserving Known Linear-Algebra Mechanisms)
# ---------------------------------------------------------------------------

_RREF_CORE_HELPERS = '''
from collections import defaultdict

_OTHERS = {0: (1, 2), 1: (0, 2), 2: (0, 1)}

def _bits(x):
    i = 0
    while x:
        if x & 1:
            yield i
        x >>= 1
        i += 1

def _factor_slice(rows, rng, do_shear):
    idx = [i for i in rows if rows[i]]
    if do_shear:
        rng.shuffle(idx)
    ech = []
    chosen = []
    expr = {}
    for i in idx:
        x = rows[i]
        acc = 0
        for pv, vec, cb in ech:
            if (x >> pv) & 1:
                x ^= vec
                acc ^= cb
        if x:
            k = len(chosen)
            chosen.append(rows[i])
            ech.append((x.bit_length() - 1, x, acc ^ (1 << k)))
            expr[i] = 1 << k
        else:
            expr[i] = acc
    r = len(chosen)
    vs = [0] * r
    for i, e in expr.items():
        for k in _bits(e):
            vs[k] |= 1 << i
    if do_shear and r >= 2:
        for _ in range(rng.randint(1, 2 * r)):
            a = rng.randrange(r)
            b = rng.randrange(r)
            if a != b:
                chosen[a] ^= chosen[b]
                vs[b] ^= vs[a]
    return vs, chosen

def _compress_mode(terms, m, rng, min_k=2, jump_key=None):
    p, q = _OTHERS[m]
    groups = defaultdict(list)
    order = []
    for t in terms:
        if t[m] not in groups:
            order.append(t[m])
        groups[t[m]].append(t)
    out = []
    changed = False
    for key in order:
        g = groups[key]
        jump = (key == jump_key)
        if len(g) < min_k and not jump:
            out.extend(g)
            continue
        rows = {}
        for t in g:
            for i in _bits(t[p]):
                rows[i] = rows.get(i, 0) ^ t[q]
        vs, cs = _factor_slice(rows, rng, jump)
        if len(vs) < len(g):
            changed = True
        elif not jump:
            out.extend(g)
            continue
        for v, c in zip(vs, cs):
            if v and c:
                t = [0, 0, 0]
                t[m] = key
                t[p] = v
                t[q] = c
                out.append(tuple(t))
    return out, changed

def _reduce_fixpoint(terms, rng, min_k=2):
    cur = [t for t in terms if t[0] and t[1] and t[2]]
    for _ in range(12):
        any_ch = False
        for m in (0, 1, 2):
            cur, ch = _compress_mode(cur, m, rng, min_k=min_k)
            any_ch = any_ch or ch
        if not any_ch:
            break
    return cur
'''

RREF_MIN2_INIT_ONLY_SOURCE = _RREF_CORE_HELPERS + '''
def on_init(terms, na, nb, nc, rng):
    red = _reduce_fixpoint(list(terms), rng, min_k=2)
    return red if len(red) < len(terms) else None
'''

RREF_MIN2_STAG_ONLY_SOURCE = _RREF_CORE_HELPERS + '''
def on_stagnation(terms, na, nb, nc, best_rank, stag_walks, rng):
    red = _reduce_fixpoint(list(terms), rng, min_k=2)
    return red if len(red) < len(terms) else None
'''

RREF_MIN2_INIT_STAG_SOURCE = _RREF_CORE_HELPERS + '''
def on_init(terms, na, nb, nc, rng):
    red = _reduce_fixpoint(list(terms), rng, min_k=2)
    return red if len(red) < len(terms) else None

def on_stagnation(terms, na, nb, nc, best_rank, stag_walks, rng):
    red = _reduce_fixpoint(list(terms), rng, min_k=2)
    return red if len(red) < len(terms) else None
'''

RREF_MIN2_FULL_JUMP_SOURCE = _RREF_CORE_HELPERS + '''
def on_init(terms, na, nb, nc, rng):
    red = _reduce_fixpoint(list(terms), rng, min_k=2)
    return red if len(red) < len(terms) else None

def on_stagnation(terms, na, nb, nc, best_rank, stag_walks, rng):
    base = list(terms)
    red = _reduce_fixpoint(base, rng, min_k=2)
    if len(red) < len(base):
        return red
    if rng.random() < 0.4:
        return None
    modes = [0, 1, 2]
    rng.shuffle(modes)
    for m in modes:
        cnt = defaultdict(int)
        for t in red:
            cnt[t[m]] += 1
        keys = [k for k, c in cnt.items() if c >= 2]
        if not keys:
            continue
        key = rng.choice(keys)
        jumped, _ = _compress_mode(red, m, rng, min_k=2, jump_key=key)
        out = _reduce_fixpoint(jumped, rng, min_k=2)
        if out and len(out) <= len(base):
            return out
    return None
'''

P1_ABLATION_VARIANTS: Dict[str, Optional[str]] = {
    "OFF_BASE_S14": None,
    "S13_HYP08_MIN3": S13_HYP08_FROZEN_PLUGIN_SOURCE,
    "RREF_MIN2_INIT_ONLY": RREF_MIN2_INIT_ONLY_SOURCE,
    "RREF_MIN2_STAG_ONLY": RREF_MIN2_STAG_ONLY_SOURCE,
    "RREF_MIN2_INIT_STAG": RREF_MIN2_INIT_STAG_SOURCE,
    "RREF_MIN2_FULL_JUMP": RREF_MIN2_FULL_JUMP_SOURCE,
}


# ---------------------------------------------------------------------------
# Frozen, Exact-Preserving `RREF_SATURATED_BASE` Solver (SHA-256 Sealed!)
# ---------------------------------------------------------------------------

def _sat_bits(x: int):
    i = 0
    while x:
        if x & 1:
            yield i
        x >>= 1
        i += 1


def _sat_factor_slice(rows: Dict[int, int], rng: random.Random, do_shear: bool) -> Tuple[List[int], List[int]]:
    idx = [i for i in rows if rows[i]]
    if do_shear:
        rng.shuffle(idx)
    ech: List[Tuple[int, int, int]] = []
    chosen: List[int] = []
    expr: Dict[int, int] = {}
    for i in idx:
        x = rows[i]
        acc = 0
        for pv, vec, cb in ech:
            if (x >> pv) & 1:
                x ^= vec
                acc ^= cb
        if x:
            k = len(chosen)
            chosen.append(rows[i])
            ech.append((x.bit_length() - 1, x, acc ^ (1 << k)))
            expr[i] = 1 << k
        else:
            expr[i] = acc
    r = len(chosen)
    vs = [0] * r
    for i, e in expr.items():
        for k in _sat_bits(e):
            vs[k] |= 1 << i
    if do_shear and r >= 2:
        for _ in range(rng.randint(1, 2 * r)):
            a = rng.randrange(r)
            b = rng.randrange(r)
            if a != b:
                chosen[a] ^= chosen[b]
                vs[b] ^= vs[a]
    return vs, chosen


def _sat_compress_mode(
    terms: Sequence[Tuple[int, int, int]],
    m: int,
    rng: random.Random,
    jump_key: Optional[int] = None,
) -> Tuple[List[Tuple[int, int, int]], bool]:
    p, q = ((1, 2), (0, 2), (0, 1))[m]
    groups: Dict[int, List[Tuple[int, int, int]]] = defaultdict(list)
    order: List[int] = []
    for t in terms:
        if t[m] not in groups:
            order.append(t[m])
        groups[t[m]].append(t)
    out: List[Tuple[int, int, int]] = []
    changed = False
    for key in order:
        g = groups[key]
        jump = (key == jump_key)
        if len(g) < 2 and not jump:
            out.extend(g)
            continue
        rows: Dict[int, int] = {}
        for t in g:
            for i in _sat_bits(t[p]):
                rows[i] = rows.get(i, 0) ^ t[q]
        vs, cs = _sat_factor_slice(rows, rng, jump)
        if len(vs) < len(g):
            changed = True
        elif not jump:
            out.extend(g)
            continue
        for v, c in zip(vs, cs):
            if v and c:
                tt = [0, 0, 0]
                tt[m] = key
                tt[p] = v
                tt[q] = c
                out.append((tt[0], tt[1], tt[2]))
    return out, changed


def rref_fixpoint_compress(
    terms: Sequence[Tuple[int, int, int]],
    rng: random.Random,
) -> List[Tuple[int, int, int]]:
    """Repeated 3-mode exact GF(2) bucket-slice RREF compression (min_k = 2)."""
    cur = [t for t in terms if t[0] and t[1] and t[2]]
    for _ in range(12):
        any_ch = False
        for m in (0, 1, 2):
            cur, ch = _sat_compress_mode(cur, m, rng)
            any_ch = any_ch or ch
        if not any_ch:
            break
    return reduce_bilinear_terms(cur)


def rref_basis_shear_escape(
    terms: Sequence[Tuple[int, int, int]],
    rng: random.Random,
) -> Optional[List[Tuple[int, int, int]]]:
    """Exact-preserving slice basis-shear + re-compression escape on RREF-saturated states."""
    modes = [0, 1, 2]
    rng.shuffle(modes)
    for m in modes:
        cnt: Dict[int, int] = defaultdict(int)
        for t in terms:
            cnt[t[m]] += 1
        keys = [k for k, c in cnt.items() if c >= 2]
        if not keys:
            continue
        key = rng.choice(keys)
        jumped, _ = _sat_compress_mode(terms, m, rng, jump_key=key)
        out = rref_fixpoint_compress(jumped, rng)
        if out and len(out) <= len(terms):
            return out
    return None


def rref_saturated_base_solver(
    tensor: BilinearTensorF2,
    *,
    time_limit_sec: float = 0.50,
    seed: int = 0,
    plugin_hooks: Optional[Dict[str, Callable[..., Any]]] = None,
    step_callback: Optional[Callable[[int, Tuple[Tuple[int, int, int], ...], int, float], None]] = None,
) -> Tuple[List[Tuple[int, int, int]], Dict[str, Any]]:
    """SHA-256-sealed `RREF_SATURATED_BASE` solver (`AIH2024_ADAPTIVE` + full RREF + basis-shear).

    When `plugin_hooks is None` (`OFF`), literally ZERO lines of model-authored code execute.
    """
    t0 = time.perf_counter()
    deadline = t0 + time_limit_sec
    rng = random.Random(seed * 11400714819323198485 + 31)
    plugin_rng = random.Random(seed * 6364136223846793005 + 1442695040888963407)

    base_init = rref_fixpoint_compress(tensor.init_terms, rng)
    if not verify_bilinear_decomp(tensor, base_init):
        base_init = reduce_bilinear_terms(tensor.init_terms)

    best_terms = list(base_init)
    best_rank = len(best_terms)

    hook_calls = 0
    hook_accepted_reductions = 0
    hook_accepted_escapes = 0
    hook_rejected_invalid = 0
    hook_wall_sec = 0.0
    total_flips = 0
    stagnation_restarts = 0
    base_rref_reductions = len(tensor.init_terms) - len(base_init)
    last_improve_flip = 0

    def _try_state_hook(
        hook_fn: Callable[..., Any],
        args: Tuple[Any, ...],
        cur_rank: int,
        allow_escape: bool,
    ) -> Optional[List[Tuple[int, int, int]]]:
        nonlocal hook_calls, hook_accepted_reductions, hook_accepted_escapes, hook_rejected_invalid, hook_wall_sec
        if time.perf_counter() >= deadline:
            return None
        hook_calls += 1
        ht0 = time.perf_counter()
        try:
            cand_raw = hook_fn(*args)
        except Exception:
            hook_rejected_invalid += 1
            hook_wall_sec += time.perf_counter() - ht0
            return None
        hook_wall_sec += time.perf_counter() - ht0
        if cand_raw is None or not isinstance(cand_raw, (list, tuple)):
            return None
        try:
            cand_clean = [(int(x[0]), int(x[1]), int(x[2])) for x in cand_raw]
        except Exception:
            hook_rejected_invalid += 1
            return None
        red = reduce_bilinear_terms(cand_clean)
        if not verify_bilinear_decomp(tensor, red):
            hook_rejected_invalid += 1
            return None
        if len(red) < cur_rank:
            hook_accepted_reductions += 1
            return red
        if allow_escape and len(red) <= cur_rank + 2 and tuple(sorted(red)) != tuple(sorted(args[0])):
            hook_accepted_escapes += 1
            return red
        return None

    if plugin_hooks is not None and "on_init" in plugin_hooks:
        cand = _try_state_hook(plugin_hooks["on_init"], (tuple(best_terms), tensor.na, tensor.nb, tensor.nc, plugin_rng), best_rank, allow_escape=False)
        if cand is not None and len(cand) < best_rank:
            best_terms = list(cand)
            best_rank = len(best_terms)

    pool_terms: Dict[str, List[Tuple[int, int, int]]] = {canonical_state_hash(best_terms): list(best_terms)}
    pool_visits: Dict[str, int] = {next(iter(pool_terms)): 0}
    pool_size = 16
    cur_path_limit = 2000
    max_path_limit = 16000
    stagnant_walks = 0
    max_allowed_rank = best_rank + 1
    select_fn = plugin_hooks.get("select_flip") if plugin_hooks is not None else None

    while time.perf_counter() < deadline:
        # Pick least-visited pool state
        min_v = min(pool_visits.values())
        least = [k for k, v in pool_visits.items() if v == min_v]
        pick_k = rng.choice(least)
        pool_visits[pick_k] += 1
        st = IncrementalFlipState(pool_terms[pick_k])

        improved = False
        discovered_novel = False
        step = 0
        while step < cur_path_limit:
            if (step & 31) == 0 and time.perf_counter() >= deadline:
                break
            if step_callback is not None and (total_flips % 40 == 0):
                step_callback(total_flips, tuple(st.terms), best_rank, (time.perf_counter() - t0) / max(1e-6, time_limit_sec))

            step += 1
            used_select = False
            reduced = False
            if select_fn is not None and (step & 15) == 0:
                cands = sample_flip_candidates(st, plugin_rng, max_cands=24)
                if cands:
                    hook_calls += 1
                    ht0 = time.perf_counter()
                    try:
                        pick = select_fn(tuple(st.terms), tuple(cands), tensor.na, tensor.nb, tensor.nc, plugin_rng)
                    except Exception:
                        pick = None
                        hook_rejected_invalid += 1
                    hook_wall_sec += time.perf_counter() - ht0
                    if isinstance(pick, int) and 0 <= pick < len(cands):
                        reduced = apply_flip_candidate(st, cands[pick])
                        if reduced:
                            hook_accepted_reductions += 1
                        used_select = True
                    elif pick is not None:
                        hook_rejected_invalid += 1

            if not used_select:
                reduced = st.sample_and_flip(rng)
            total_flips += 1

            r = len(st.terms)
            if r < best_rank:
                best_rank = r
                best_terms = list(st.terms)
                hk = canonical_state_hash(best_terms)
                pool_terms = {hk: list(best_terms)}
                pool_visits = {hk: 0}
                stagnant_walks = 0
                cur_path_limit = min(max_path_limit, max(2000, cur_path_limit))
                improved = True
                discovered_novel = True
                step = 0
                max_allowed_rank = best_rank + 1
                last_improve_flip = total_flips
            elif r == best_rank and reduced:
                hk = canonical_state_hash(st.terms)
                if hk not in pool_terms:
                    discovered_novel = True
                    if len(pool_terms) >= pool_size:
                        evict_k = max(pool_visits.items(), key=lambda kv: kv[1])[0]
                        del pool_terms[evict_k]
                        del pool_visits[evict_k]
                    pool_terms[hk] = list(st.terms)
                    pool_visits[hk] = 0
            elif r > max_allowed_rank:
                break

        if not improved:
            stagnant_walks += 1
            stagnation_restarts += 1
            if not discovered_novel:
                cur_path_limit = min(max_path_limit, int(cur_path_limit * 1.35))

            # Built-in saturated RREF fixpoint + slice basis-shear escape
            red_b = rref_fixpoint_compress(best_terms, rng)
            if len(red_b) < best_rank and verify_bilinear_decomp(tensor, red_b):
                base_rref_reductions += (best_rank - len(red_b))
                best_rank = len(red_b)
                best_terms = list(red_b)
                hk = canonical_state_hash(best_terms)
                pool_terms = {hk: list(best_terms)}
                pool_visits = {hk: 0}
                stagnant_walks = 0
                last_improve_flip = total_flips
                continue
            elif rng.random() < 0.6:
                jumped = rref_basis_shear_escape(best_terms, rng)
                if jumped is not None and verify_bilinear_decomp(tensor, jumped):
                    if len(jumped) < best_rank:
                        base_rref_reductions += (best_rank - len(jumped))
                        best_rank = len(jumped)
                        best_terms = list(jumped)
                        hk = canonical_state_hash(best_terms)
                        pool_terms = {hk: list(best_terms)}
                        pool_visits = {hk: 0}
                        stagnant_walks = 0
                        last_improve_flip = total_flips
                        continue
                    hk = canonical_state_hash(jumped)
                    if hk not in pool_terms:
                        if len(pool_terms) >= pool_size:
                            evict_k = max(pool_visits.items(), key=lambda kv: kv[1])[0]
                            del pool_terms[evict_k]
                            del pool_visits[evict_k]
                        pool_terms[hk] = list(jumped)
                        pool_visits[hk] = 0

            if plugin_hooks is not None and "on_stagnation" in plugin_hooks and time.perf_counter() < deadline:
                cand = _try_state_hook(
                    plugin_hooks["on_stagnation"],
                    (tuple(best_terms), tensor.na, tensor.nb, tensor.nc, best_rank, stagnant_walks, plugin_rng),
                    best_rank,
                    allow_escape=True,
                )
                if cand is not None:
                    if len(cand) < best_rank:
                        best_rank = len(cand)
                        best_terms = list(cand)
                        hk = canonical_state_hash(best_terms)
                        pool_terms = {hk: list(best_terms)}
                        pool_visits = {hk: 0}
                        stagnant_walks = 0
                        last_improve_flip = total_flips
                        continue
                    hk = canonical_state_hash(cand)
                    if hk not in pool_terms:
                        if len(pool_terms) >= pool_size:
                            evict_k = max(pool_visits.items(), key=lambda kv: kv[1])[0]
                            del pool_terms[evict_k]
                            del pool_visits[evict_k]
                        pool_terms[hk] = list(cand)
                        pool_visits[hk] = 0

            if stagnant_walks >= 2:
                st_plus = IncrementalFlipState(best_terms)
                if st_plus.apply_plus_random(rng, tensor.na, tensor.nb, tensor.nc):
                    max_allowed_rank = best_rank + 2
                    for _ in range(min(300, cur_path_limit)):
                        if time.perf_counter() >= deadline:
                            break
                        st_plus.sample_and_flip(rng)
                        total_flips += 1
                        if len(st_plus.terms) < best_rank:
                            best_rank = len(st_plus.terms)
                            best_terms = list(st_plus.terms)
                            hk = canonical_state_hash(best_terms)
                            pool_terms = {hk: list(best_terms)}
                            pool_visits = {hk: 0}
                            last_improve_flip = total_flips
                            break
                stagnant_walks = 0

    meta = {
        "base_solver_sha256": RREF_SATURATED_BASE_SHA256,
        "best_rank": best_rank,
        "init_rank": len(tensor.init_terms),
        "post_init_rref_rank": len(base_init),
        "base_rref_reductions": base_rref_reductions,
        "total_flips": total_flips,
        "stagnation_restarts": stagnation_restarts,
        "flips_since_last_improve": total_flips - last_improve_flip,
        "plugin_telemetry": {
            "injected": plugin_hooks is not None,
            "hook_calls": hook_calls,
            "hook_accepted_reductions": hook_accepted_reductions,
            "hook_accepted_escapes": hook_accepted_escapes,
            "hook_rejected_invalid": hook_rejected_invalid,
            "hook_wall_sec": round(hook_wall_sec, 4),
        },
    }
    return best_terms, meta


RREF_SATURATED_BASE_SHA256 = hashlib.sha256(
    (
        inspect.getsource(_sat_factor_slice)
        + inspect.getsource(_sat_compress_mode)
        + inspect.getsource(rref_fixpoint_compress)
        + inspect.getsource(rref_basis_shear_escape)
        + inspect.getsource(rref_saturated_base_solver)
    ).encode("utf-8")
).hexdigest()


# ---------------------------------------------------------------------------
# Subprocess-Enforced Hard-Kill Runner Around `RREF_SATURATED_BASE`
# ---------------------------------------------------------------------------

def _s15_sat_worker_main() -> None:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        req = json.loads(line)
        if req.get("cmd") == "quit":
            return
        td = req["tensor"]
        target = BilinearTensorF2(
            name=td["name"],
            na=int(td["na"]),
            nb=int(td["nb"]),
            nc=int(td["nc"]),
            tensor_mask=int(td["tensor_mask_hex"], 16),
            init_terms=tuple((int(u), int(v), int(w)) for u, v, w in td["init_terms"]),
        )
        time_limit_sec = float(req["time_limit_sec"])
        seed = int(req.get("seed", 0))
        inject = bool(req.get("inject_operator", False))
        plugin_src = req.get("plugin_source")

        hooks = None
        err = None
        if inject:
            try:
                hooks = compile_operator_plugin(plugin_src or "")
            except Exception as exc:
                err = str(exc)

        sys.stdout.write(json.dumps({"event": "started"}) + "\n")
        sys.stdout.flush()
        if err is not None:
            sys.stdout.write(json.dumps({"event": "done", "ok": False, "error": err, "terms": None, "meta": {}, "wall_sec": 0.0, "cpu_sec": 0.0}) + "\n")
            sys.stdout.flush()
            continue

        t0 = time.perf_counter()
        c0 = time.process_time()
        try:
            terms, meta = rref_saturated_base_solver(target, time_limit_sec=time_limit_sec, seed=seed, plugin_hooks=hooks)
            sys.stdout.write(json.dumps({
                "event": "done",
                "ok": True,
                "error": None,
                "terms": [[int(u), int(v), int(w)] for u, v, w in terms],
                "meta": meta,
                "wall_sec": round(time.perf_counter() - t0, 4),
                "cpu_sec": round(time.process_time() - c0, 4),
            }) + "\n")
        except Exception as exc:
            sys.stdout.write(json.dumps({
                "event": "done",
                "ok": False,
                "error": f"{type(exc).__name__}: {exc}",
                "terms": None,
                "meta": {},
                "wall_sec": round(time.perf_counter() - t0, 4),
                "cpu_sec": round(time.process_time() - c0, 4),
            }) + "\n")
        sys.stdout.flush()


class EnforcedSaturatedRunner:
    """Verifier-owned subprocess hard-kill runner around SHA-256-sealed `RREF_SATURATED_BASE`."""

    def __init__(self, hard_kill_grace_sec: float = 0.25) -> None:
        self.hard_kill_grace_sec = float(hard_kill_grace_sec)
        self._proc: Optional[subprocess.Popen[str]] = None
        self._q: Optional[queue.Queue[Optional[str]]] = None
        self._reader: Optional[threading.Thread] = None

    def _start(self) -> None:
        self.close()
        self._proc = subprocess.Popen(
            [sys.executable, "-m", "comp_sprint15_causality.s15_rref_saturation", "--sat-worker"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        self._q = queue.Queue()
        assert self._proc.stdout is not None
        out_pipe = self._proc.stdout
        q_ref = self._q

        def _read_loop() -> None:
            for ln in out_pipe:
                q_ref.put(ln)
            q_ref.put(None)

        self._reader = threading.Thread(target=_read_loop, daemon=True)
        self._reader.start()

    def close(self) -> None:
        if self._proc is not None:
            try:
                if self._proc.poll() is None and self._proc.stdin is not None:
                    try:
                        self._proc.stdin.write(json.dumps({"cmd": "quit"}) + "\n")
                        self._proc.stdin.flush()
                    except Exception:
                        pass
                self._proc.wait(timeout=0.2)
            except Exception:
                try:
                    self._proc.kill()
                    self._proc.wait(timeout=0.2)
                except Exception:
                    pass
            self._proc = None
        self._q = None
        self._reader = None

    def __enter__(self) -> "EnforcedSaturatedRunner":
        self._start()
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    def run_task(
        self,
        tensor: BilinearTensorF2,
        *,
        inject_operator: bool,
        plugin_source: Optional[str] = None,
        time_limit_sec: float = 0.50,
        seed: int = 0,
    ) -> Dict[str, Any]:
        if inject_operator:
            ast_err = validate_plugin_ast(plugin_source or "")
            if ast_err is not None:
                return {
                    "rank": len(tensor.init_terms),
                    "valid": False,
                    "hard_killed": False,
                    "late_submissions_rejected": 0,
                    "wall_sec": 0.0,
                    "cpu_sec": 0.0,
                    "verify_sec": 0.0,
                    "error": f"plugin_ast_rejected: {ast_err}",
                    "meta": {"base_solver_sha256": RREF_SATURATED_BASE_SHA256},
                }

        if self._proc is None or self._proc.poll() is not None:
            self._start()
        assert self._proc is not None and self._proc.stdin is not None and self._q is not None

        req = {
            "tensor": {
                "name": tensor.name,
                "na": tensor.na,
                "nb": tensor.nb,
                "nc": tensor.nc,
                "tensor_mask_hex": hex(tensor.tensor_mask),
                "init_terms": [[int(u), int(v), int(w)] for u, v, w in tensor.init_terms],
            },
            "time_limit_sec": float(time_limit_sec),
            "seed": int(seed),
            "inject_operator": bool(inject_operator),
            "plugin_source": plugin_source if inject_operator else None,
        }
        self._proc.stdin.write(json.dumps(req) + "\n")
        self._proc.stdin.flush()

        # Wait for worker started ack
        try:
            ln0 = self._q.get(timeout=5.0)
            if ln0 is None:
                raise RuntimeError("worker_died_on_start")
        except Exception:
            self.close()
            return {
                "rank": len(tensor.init_terms),
                "valid": False,
                "hard_killed": True,
                "late_submissions_rejected": 0,
                "wall_sec": 0.0,
                "cpu_sec": None,
                "verify_sec": 0.0,
                "error": "worker_start_timeout",
                "meta": {"base_solver_sha256": RREF_SATURATED_BASE_SHA256},
            }

        t_start = time.perf_counter()
        hard_deadline = time_limit_sec + self.hard_kill_grace_sec
        try:
            ln1 = self._q.get(timeout=hard_deadline)
            if ln1 is None:
                raise RuntimeError("worker_eof")
            payload = json.loads(ln1)
        except Exception:
            wall = time.perf_counter() - t_start
            self.close()
            return {
                "rank": len(tensor.init_terms),
                "valid": False,
                "hard_killed": True,
                "late_submissions_rejected": 0,
                "wall_sec": round(wall, 4),
                "cpu_sec": None,
                "verify_sec": 0.0,
                "error": f"hard_killed_after_{hard_deadline:.2f}s",
                "meta": {"base_solver_sha256": RREF_SATURATED_BASE_SHA256},
            }

        wall = time.perf_counter() - t_start
        if not payload.get("ok") or not payload.get("terms"):
            return {
                "rank": len(tensor.init_terms),
                "valid": False,
                "hard_killed": False,
                "late_submissions_rejected": 0,
                "wall_sec": round(wall, 4),
                "cpu_sec": round(float(payload.get("cpu_sec") or 0.0), 4),
                "verify_sec": 0.0,
                "error": payload.get("error") or "solver_failed",
                "meta": payload.get("meta") or {},
            }

        terms = [(int(u), int(v), int(w)) for u, v, w in payload["terms"]]
        late = 1 if wall > (time_limit_sec + 0.12) else 0
        tv0 = time.perf_counter()
        ok = verify_bilinear_decomp(tensor, terms)
        vsec = time.perf_counter() - tv0
        if not ok:
            return {
                "rank": len(tensor.init_terms),
                "valid": False,
                "hard_killed": False,
                "late_submissions_rejected": late,
                "wall_sec": round(wall, 4),
                "cpu_sec": round(float(payload.get("cpu_sec") or 0.0), 4),
                "verify_sec": round(vsec, 5),
                "error": "final_decomposition_verification_failed",
                "meta": payload.get("meta") or {},
            }

        return {
            "rank": len(terms),
            "valid": True,
            "hard_killed": False,
            "late_submissions_rejected": late,
            "wall_sec": round(wall, 4),
            "cpu_sec": round(float(payload.get("cpu_sec") or 0.0), 4),
            "verify_sec": round(vsec, 5),
            "error": None,
            "meta": payload.get("meta") or {},
        }


def run_p1_rref_saturation_ablation(
    tasks: Sequence[S12BenchmarkTask],
    *,
    budgets: Sequence[float] = (0.10, 0.25, 0.50, 1.00),
    seeds: Sequence[int] = (0, 1, 2),
) -> Dict[str, Any]:
    """Run P1 controlled ablation of known RREF mechanisms across multiple search budgets."""
    total_wit_ub = sum(t.witness_rank_upper_bound for t in tasks)
    total_init = sum(t.base_rank for t in tasks)
    results: Dict[str, Dict[str, Any]] = {}

    with EnforcedPluginRunner(hard_kill_grace_sec=0.25) as s14_runner, EnforcedSaturatedRunner(hard_kill_grace_sec=0.25) as sat_runner:
        for b in budgets:
            bkey = f"{b:.2f}s"
            results[bkey] = {}
            for name, src in P1_ABLATION_VARIANTS.items():
                per_task = {}
                rej = hk = errs = 0
                for t in tasks:
                    ranks = []
                    for sd in seeds:
                        r = s14_runner.run_task(t.tensor, inject_operator=(src is not None), plugin_source=src, time_limit_sec=b, seed=sd)
                        ranks.append(int(r["rank"]))
                        hk += int(bool(r["hard_killed"]))
                        errs += int(bool(r["error"]))
                        pt = (r.get("meta") or {}).get("plugin_telemetry") or {}
                        rej += int(pt.get("hook_rejected_invalid", 0))
                    per_task[t.task_id] = int(statistics.median(ranks))
                tot = sum(per_task.values())
                results[bkey][name] = {
                    "total_rank": tot,
                    "gap_above_witness_ub": tot - total_wit_ub,
                    "pct_above_witness_ub": round(100.0 * (tot - total_wit_ub) / max(1, total_wit_ub), 2),
                    "hard_kills": hk,
                    "errors": errs,
                    "hook_rejected_invalid": rej,
                }
            per_task_sat = {}
            stag_flips = []
            for t in tasks:
                ranks = []
                for sd in seeds:
                    r = sat_runner.run_task(t.tensor, inject_operator=False, time_limit_sec=b, seed=sd)
                    ranks.append(int(r["rank"]))
                    stag_flips.append(int((r.get("meta") or {}).get("flips_since_last_improve", 0)))
                per_task_sat[t.task_id] = int(statistics.median(ranks))
            tot_sat = sum(per_task_sat.values())
            results[bkey]["FROZEN_RREF_SATURATED_BASE"] = {
                "total_rank": tot_sat,
                "gap_above_witness_ub": tot_sat - total_wit_ub,
                "pct_above_witness_ub": round(100.0 * (tot_sat - total_wit_ub) / max(1, total_wit_ub), 2),
                "median_flips_since_last_improve": int(statistics.median(stag_flips)) if stag_flips else 0,
                "base_solver_sha256": RREF_SATURATED_BASE_SHA256,
            }

    return {
        "n_tasks": len(tasks),
        "total_init_rank": total_init,
        "total_witness_ub": total_wit_ub,
        "base_solver_sha256": RREF_SATURATED_BASE_SHA256,
        "by_budget": results,
    }


if __name__ == "__main__":
    if "--sat-worker" in sys.argv:
        _s15_sat_worker_main()
