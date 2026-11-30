"""Fresh Disjoint Sprint 16 F_2 Tensor Benchmark Suites (0 Overlap With Sprints 10–15).

Splits:
  - `S16_DEV` (`N = 20`, `9x9x9..11x11x11`): P1/P2 counterfactual transition collection (train tasks).
  - `S16_VAL` (`N = 20`, `9x9x9..11x11x11`): P2 held-out task-clustered prediction & VAL screening.
  - `S16_SEALED_ID` (`N = 32`, `9x9x9..11x11x11`): Untouched in-distribution final confirmation.
  - `S16_SEALED_OOD` (`N = 24`, `8x11x12..11x11x12`): Untouched OOD final confirmation.
  - `S16_SMALL_EXACT` (`N = 24`, `4x4x4..5x5x5`): Small-domain exact bounded escape-distance `d_escape(s)` suite.
"""
from __future__ import annotations

import hashlib
import json
import random
from typing import Dict, List, Set, Tuple

from comp_sprint10_alphatensor.s10_core import (
    BilinearTensorF2,
    tensor_mask_from_terms,
    verify_bilinear_decomp,
)
from comp_sprint12_discovery.s12_benchmarks import (
    S12BenchmarkTask,
    _canonical_terms_from_mask,
    _inflate_start_decomp,
    _sample_witness_terms,
)
from comp_sprint15_causality.s15_benchmarks import _all_prior_s10_to_s14_keys, build_s15_benchmarks


def _all_prior_s10_to_s15_keys() -> Set[Tuple[int, int, int, int]]:
    used = _all_prior_s10_to_s14_keys()
    s15_map, _ = build_s15_benchmarks()
    for tasks in s15_map.values():
        for t in tasks:
            used.add((t.tensor.na, t.tensor.nb, t.tensor.nc, t.tensor.tensor_mask))
    return used


def build_s16_benchmarks() -> Tuple[Dict[str, List[S12BenchmarkTask]], Dict[str, str]]:
    """Build deterministic, verified Sprint 16 suites strictly disjoint from Sprints 10–15."""
    used = _all_prior_s10_to_s15_keys()
    suites: Dict[str, List[S12BenchmarkTask]] = {
        "S16_DEV": [],
        "S16_VAL": [],
        "S16_SEALED_ID": [],
        "S16_SEALED_OOD": [],
        "S16_SMALL_EXACT": [],
    }
    split_specs = {
        "S16_DEV": (
            20261130_1601,
            [(9, 9, 9, 36), (10, 10, 10, 44), (11, 11, 11, 52)] * 6 + [(9, 9, 9, 36), (10, 10, 10, 44)],
            18,
        ),
        "S16_VAL": (
            20261130_1602,
            [(9, 9, 9, 36), (10, 10, 10, 44), (11, 11, 11, 52)] * 6 + [(10, 10, 10, 44), (11, 11, 11, 52)],
            18,
        ),
        "S16_SEALED_ID": (
            20261130_1603,
            [(9, 9, 9, 36), (10, 10, 10, 44), (11, 11, 11, 52)] * 10 + [(9, 9, 9, 36), (10, 10, 10, 44)],
            18,
        ),
        "S16_SEALED_OOD": (
            20261130_1604,
            [(8, 11, 12, 42), (9, 11, 12, 46), (10, 11, 12, 50), (11, 11, 12, 54)] * 6,
            18,
        ),
        "S16_SMALL_EXACT": (
            20261130_1605,
            [(4, 4, 4, 7), (4, 4, 5, 8), (5, 5, 5, 10), (5, 5, 5, 12)] * 6,
            4,
        ),
    }
    families = ("dense_witness", "block_structured", "shared_subspace")

    for split_name, (seed_base, dims_list, min_gap) in split_specs.items():
        rng = random.Random(seed_base)
        for i, (na, nb, nc, target_wit) in enumerate(dims_list):
            fam = families[i % len(families)]
            start_kind = "canonical" if (i % 2 == 0) else "inflated_random"
            while True:
                wit = _sample_witness_terms(na, nb, nc, target_wit, fam, rng)
                if len(wit) < max(5, target_wit - 3):
                    continue
                mask = tensor_mask_from_terms(na, nb, nc, wit)
                if mask == 0:
                    continue
                key = (na, nb, nc, mask)
                if key in used:
                    continue
                canon = _canonical_terms_from_mask(na, nb, nc, mask)
                if len(canon) < len(wit) + min_gap:
                    continue
                if start_kind == "canonical":
                    init_terms = canon
                else:
                    tp = 28 if min_gap >= 10 else 6
                    rf = 120 if min_gap >= 10 else 30
                    init_terms = _inflate_start_decomp(na, nb, nc, wit, target_plus=tp, random_flips=rf, rng=rng)
                    if len(init_terms) < len(wit) + max(3, min_gap - 2):
                        init_terms = canon
                tid = f"{split_name.lower()}_{i:02d}_{na}x{nb}x{nc}_{fam[:3]}"
                ten = BilinearTensorF2(tid, na, nb, nc, mask, tuple(init_terms))
                assert verify_bilinear_decomp(ten, wit) and verify_bilinear_decomp(ten, init_terms)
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
                used.add(key)
                break

    manifests = {
        sp: hashlib.sha256(
            json.dumps(
                [
                    {
                        "id": t.task_id,
                        "dims": [t.tensor.na, t.tensor.nb, t.tensor.nc],
                        "fam": t.family,
                        "start": t.start_kind,
                        "base": t.base_rank,
                        "wit_ub": t.witness_rank_upper_bound,
                        "mask_sha": hashlib.sha256(str(t.tensor.tensor_mask).encode("ascii")).hexdigest()[:16],
                    }
                    for t in tasks
                ],
                sort_keys=True,
                separators=(",", ":"),
            ).encode("ascii")
        ).hexdigest()
        for sp, tasks in suites.items()
    }
    return suites, manifests
