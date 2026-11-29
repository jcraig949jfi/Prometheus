"""Priority 3 — Verified, Unsaturated, Strictly Disjoint F_2 Tensor Benchmark Suites.

Builds four strictly disjoint suites with ZERO tensor-mask overlap across splits AND ZERO overlap
with Sprint 10 and Sprint 11 suites:
  1. `CALIBRATION` (`N = 6`): Small tensors with independently certified exact optimum ranks
     (Winograd 1971 `2x2x2 -> 7`, Hopcroft-Kerr 1971 `2x2x3 -> 11`, `2x2x4 -> 14`, plus 3
     flattening-rank-certified basis-transformed diagonal tensors where `flattening_lb == witness_ub`).
  2. `DEV` (`N = 24`): Hard unsaturated `6x6x6`, `7x7x7`, `8x8x8` tensors with explicit verified
     witness decompositions (`witness_rank_upper_bound`, NEVER equated with optimal rank!) and
     diverse starting decompositions (`canonical` and `inflated_random`).
  3. `VAL` (`N = 24`): Disjoint `6x6x6`, `7x7x7`, `8x8x8` selection split (never traced for prompts).
  4. `SEALED_TEST` (`N = 40`): Untouched final confirmation split with held-out rectangular and
     higher dimensions (`5x7x8`, `6x8x9`, `7x7x8`, `8x8x8`) + structural and starting diversity.
"""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from comp_sprint10_alphatensor.s10_benchmarks import build_s10_benchmarks, make_matmul_tensor
from comp_sprint10_alphatensor.s10_core import (
    BilinearTensorF2,
    reduce_bilinear_terms,
    tensor_mask_from_terms,
    verify_bilinear_decomp,
)
from comp_sprint11_audit.phase_a_km2023 import IncrementalFlipState
from comp_sprint11_audit.phase_b_attribution import build_s11_attribution_suite


@dataclass(frozen=True)
class S12BenchmarkTask:
    task_id: str
    split: str  # CALIBRATION | DEV | VAL | SEALED_TEST
    family: str  # certified_matmul | certified_flattening | dense_witness | block_structured | shared_subspace
    start_kind: str  # canonical | inflated_random
    tensor: BilinearTensorF2
    base_rank: int
    witness_rank_upper_bound: Optional[int]  # Explicitly an UPPER BOUND, never equated with rank*(T)
    certified_optimum_rank: Optional[int]    # Non-None ONLY when independently proven optimal
    certification_source: Optional[str]


def _gf2_rank_rows(rows: Sequence[int]) -> int:
    """Exact rank over F_2 of a list of integer bitmask rows."""
    basis: Dict[int, int] = {}
    for r in rows:
        x = int(r)
        while x:
            piv = x.bit_length() - 1
            b = basis.get(piv)
            if b is None:
                basis[piv] = x
                break
            x ^= b
    return len(basis)


def mode1_flattening_rank(na: int, nb: int, nc: int, tensor_mask: int) -> int:
    """Exact F_2 matrix rank of the mode-0 flattening `T_(0) in F_2^{na x (nb*nc)}` (a certified lower bound on rank*(T))."""
    rows: List[int] = []
    stride = nb * nc
    row_mask = (1 << stride) - 1
    for i in range(na):
        rows.append((tensor_mask >> (i * stride)) & row_mask)
    return _gf2_rank_rows(rows)


def _canonical_terms_from_mask(na: int, nb: int, nc: int, mask: int) -> List[Tuple[int, int, int]]:
    terms: List[Tuple[int, int, int]] = []
    for i in range(na):
        for j in range(nb):
            row = (mask >> ((i * nb + j) * nc)) & ((1 << nc) - 1)
            if row:
                terms.append((1 << i, 1 << j, row))
    return reduce_bilinear_terms(terms)


def _random_invertible_basis(n: int, rng: random.Random) -> List[int]:
    """Sample a random nonsingular `n x n` basis over F_2 (each row a nonzero n-bit mask)."""
    while True:
        rows = [rng.randint(1, (1 << n) - 1) for _ in range(n)]
        if _gf2_rank_rows(rows) == n:
            return rows


def _inflate_start_decomp(
    na: int,
    nb: int,
    nc: int,
    seed_terms: Sequence[Tuple[int, int, int]],
    target_plus: int,
    random_flips: int,
    rng: random.Random,
) -> List[Tuple[int, int, int]]:
    """Produce a diverse, valid non-canonical starting decomposition via exact Plus + flip scrambling."""
    st = IncrementalFlipState(seed_terms)
    for _ in range(target_plus):
        st.apply_plus_random(rng, na, nb, nc)
    for _ in range(random_flips):
        st.sample_and_flip(rng)
    return reduce_bilinear_terms(st.terms)


def _sample_witness_terms(
    na: int,
    nb: int,
    nc: int,
    witness_r: int,
    family: str,
    rng: random.Random,
) -> List[Tuple[int, int, int]]:
    """Construct an explicit verified witness decomposition of target rank `<= witness_r`."""
    terms: List[Tuple[int, int, int]] = []
    if family == "dense_witness":
        for _ in range(witness_r):
            terms.append((rng.randint(1, (1 << na) - 1), rng.randint(1, (1 << nb) - 1), rng.randint(1, (1 << nc) - 1)))
    elif family == "block_structured":
        # Two overlapping sub-blocks + cross-block coupling terms
        half_a, half_b, half_c = max(2, na // 2), max(2, nb // 2), max(2, nc // 2)
        hi_a, hi_b, hi_c = na - half_a, nb - half_b, nc - half_c
        b1 = witness_r // 3
        b2 = witness_r // 3
        b3 = witness_r - b1 - b2
        for _ in range(b1):
            terms.append((rng.randint(1, (1 << half_a) - 1), rng.randint(1, (1 << half_b) - 1), rng.randint(1, (1 << half_c) - 1)))
        for _ in range(b2):
            u = rng.randint(1, (1 << hi_a) - 1) << half_a
            v = rng.randint(1, (1 << hi_b) - 1) << half_b
            w = rng.randint(1, (1 << hi_c) - 1) << half_c
            terms.append((u, v, w))
        for _ in range(b3):
            terms.append((rng.randint(1, (1 << na) - 1), rng.randint(1, (1 << nb) - 1), rng.randint(1, (1 << nc) - 1)))
    elif family == "shared_subspace":
        # Draw factors from moderately sized mode pools so structured algebraic cancellations exist
        pool_u = [rng.randint(1, (1 << na) - 1) for _ in range(max(4, witness_r // 2))]
        pool_v = [rng.randint(1, (1 << nb) - 1) for _ in range(max(4, witness_r // 2))]
        pool_w = [rng.randint(1, (1 << nc) - 1) for _ in range(max(4, witness_r // 2))]
        for _ in range(witness_r):
            terms.append((rng.choice(pool_u), rng.choice(pool_v), rng.choice(pool_w)))
    else:
        raise ValueError(f"Unknown witness family: {family}")
    return reduce_bilinear_terms(terms)


def _existing_prior_sprint_keys() -> Set[Tuple[int, int, int, int]]:
    """Collect all `(na, nb, nc, tensor_mask)` keys from Sprint 10 and Sprint 11 for strict zero-overlap."""
    keys: Set[Tuple[int, int, int, int]] = set()
    s10 = build_s10_benchmarks()
    for tasks in s10.values():
        for t in tasks:
            ten = t.tensor
            keys.add((ten.na, ten.nb, ten.nc, ten.tensor_mask))
    s11 = build_s11_attribution_suite()
    for t in s11:
        ten = t.tensor
        keys.add((ten.na, ten.nb, ten.nc, ten.tensor_mask))
    return keys


def build_s12_benchmarks() -> Tuple[Dict[str, List[S12BenchmarkTask]], Dict[str, str]]:
    """Build deterministic, verified, unsaturated, strictly disjoint Sprint 12 benchmark suites."""
    prior_keys = _existing_prior_sprint_keys()
    used_keys: Set[Tuple[int, int, int, int]] = set()
    suites: Dict[str, List[S12BenchmarkTask]] = {
        "CALIBRATION": [],
        "DEV": [],
        "VAL": [],
        "SEALED_TEST": [],
    }

    # --- 1. CALIBRATION (N = 6): Independently certified exact optimum ranks ---
    cert_matmuls = [
        ("cal_mm_2x2x2", 2, 2, 2, 7, "Winograd (1971) certified exact optimum over F_2"),
        ("cal_mm_2x2x3", 2, 2, 3, 11, "Hopcroft & Kerr (1971) certified exact optimum over F_2"),
        ("cal_mm_2x2x4", 2, 2, 4, 14, "Hopcroft & Kerr (1971) certified exact optimum over F_2"),
    ]
    for tid, p, q, r, opt_r, src in cert_matmuls:
        ten = make_matmul_tensor(p, q, r)
        ten_named = BilinearTensorF2(tid, ten.na, ten.nb, ten.nc, ten.tensor_mask, ten.init_terms)
        suites["CALIBRATION"].append(
            S12BenchmarkTask(
                task_id=tid,
                split="CALIBRATION",
                family="certified_matmul",
                start_kind="canonical",
                tensor=ten_named,
                base_rank=len(ten_named.init_terms),
                witness_rank_upper_bound=opt_r,
                certified_optimum_rank=opt_r,
                certification_source=src,
            )
        )
        used_keys.add((ten_named.na, ten_named.nb, ten_named.nc, ten_named.tensor_mask))

    rng_cal = random.Random(20261129_101)
    for idx, (n_dim, k_rank) in enumerate([(3, 3), (4, 4), (5, 5)], start=1):
        while True:
            bu = _random_invertible_basis(n_dim, rng_cal)
            bv = _random_invertible_basis(n_dim, rng_cal)
            bw = _random_invertible_basis(n_dim, rng_cal)
            wit = [(bu[i], bv[i], bw[i]) for i in range(k_rank)]
            mask = tensor_mask_from_terms(n_dim, n_dim, n_dim, wit)
            key = (n_dim, n_dim, n_dim, mask)
            if key in used_keys or key in prior_keys:
                continue
            fl_lb = mode1_flattening_rank(n_dim, n_dim, n_dim, mask)
            canon = _canonical_terms_from_mask(n_dim, n_dim, n_dim, mask)
            if fl_lb == k_rank and len(canon) >= k_rank + 3:
                ten = BilinearTensorF2(f"cal_flat_{idx}_r{k_rank}", n_dim, n_dim, n_dim, mask, tuple(canon))
                assert verify_bilinear_decomp(ten, wit) and verify_bilinear_decomp(ten, canon)
                suites["CALIBRATION"].append(
                    S12BenchmarkTask(
                        task_id=ten.name,
                        split="CALIBRATION",
                        family="certified_flattening",
                        start_kind="canonical",
                        tensor=ten,
                        base_rank=len(canon),
                        witness_rank_upper_bound=k_rank,
                        certified_optimum_rank=k_rank,
                        certification_source=f"Exact mode-0 flattening lower bound ({fl_lb}) == verified witness ({k_rank})",
                    )
                )
                used_keys.add(key)
                break

    # --- 2. Hard Unsaturated Splits (DEV=24, VAL=24, SEALED_TEST=40) ---
    split_specs: Dict[str, Tuple[int, List[Tuple[int, int, int, int]]]] = {
        "DEV": (
            20261129_202,
            [(8, 8, 8, 28), (9, 9, 9, 34), (10, 10, 10, 40)] * 8,
        ),
        "VAL": (
            20261129_303,
            [(8, 8, 8, 28), (9, 9, 9, 34), (10, 10, 10, 40)] * 8,
        ),
        "SEALED_TEST": (
            20261129_404,
            [(7, 9, 10, 30), (8, 10, 11, 36), (9, 9, 10, 38), (10, 10, 10, 42)] * 10,
        ),
    }
    families = ("dense_witness", "block_structured", "shared_subspace")

    for split_name, (seed_base, dim_list) in split_specs.items():
        rng = random.Random(seed_base)
        for i, (na, nb, nc, target_wit_r) in enumerate(dim_list):
            fam = families[i % len(families)]
            start_kind = "canonical" if (i % 2 == 0) else "inflated_random"
            while True:
                wit = _sample_witness_terms(na, nb, nc, target_wit_r, fam, rng)
                if len(wit) < max(16, target_wit_r - 4):
                    continue
                mask = tensor_mask_from_terms(na, nb, nc, wit)
                if mask == 0:
                    continue
                key = (na, nb, nc, mask)
                if key in used_keys or key in prior_keys:
                    continue
                canon = _canonical_terms_from_mask(na, nb, nc, mask)
                if len(canon) < len(wit) + 20:
                    continue
                if start_kind == "canonical":
                    init_terms = canon
                else:
                    # Inflated non-canonical starting scheme with verified excess rank above witness
                    init_terms = _inflate_start_decomp(
                        na, nb, nc, wit, target_plus=28, random_flips=120, rng=rng
                    )
                    if len(init_terms) < len(wit) + 18:
                        init_terms = canon
                tid = f"s12_{split_name.lower()}_{i:02d}_{na}x{nb}x{nc}_{fam[:3]}"
                ten = BilinearTensorF2(tid, na, nb, nc, mask, tuple(init_terms))
                assert verify_bilinear_decomp(ten, wit)
                assert verify_bilinear_decomp(ten, init_terms)
                suites[split_name].append(
                    S12BenchmarkTask(
                        task_id=tid,
                        split=split_name,
                        family=fam,
                        start_kind=start_kind,
                        tensor=ten,
                        base_rank=len(init_terms),
                        witness_rank_upper_bound=len(wit),
                        certified_optimum_rank=None,
                        certification_source=None,
                    )
                )
                used_keys.add(key)
                break

    manifests: Dict[str, str] = {}
    for split_name, tasks in suites.items():
        payload = [
            {
                "task_id": t.task_id,
                "dims": [t.tensor.na, t.tensor.nb, t.tensor.nc],
                "family": t.family,
                "start_kind": t.start_kind,
                "base_rank": t.base_rank,
                "witness_ub": t.witness_rank_upper_bound,
                "certified_opt": t.certified_optimum_rank,
                "sha256": t.tensor.sha256(),
            }
            for t in tasks
        ]
        manifests[split_name] = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("ascii")
        ).hexdigest()

    return suites, manifests
