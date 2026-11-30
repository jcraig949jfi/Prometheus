"""Priority 2 — Fresh Disjoint Sprint 14 F_2 Tensor Benchmark Suites (0 Overlap With Sprints 10–13).

Splits:
  - `S14_DEV` (`N = 20`, `8x8x8..10x10x10`): Used strictly for neutral failure-trace generation.
  - `S14_VAL` (`N = 24`, `8x8x8..10x10x10`): Used strictly inside episodes for automated ON vs OFF screening.
  - `S14_SEALED_ID` (`N = 40`, `8x8x8..10x10x10`): Untouched in-distribution final confirmation split.
  - `S14_SEALED_OOD` (`N = 32`, held-out `7x10x11`, `8x11x11`, `9x10x11`, `10x10x11`): Untouched OOD confirmation.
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
    _existing_prior_sprint_keys,
    _inflate_start_decomp,
    _sample_witness_terms,
    build_s12_benchmarks,
)
from comp_sprint13_structure.s13_tensor_benchmarks import build_s13_tensor_suites


def build_s14_benchmarks() -> Tuple[Dict[str, List[S12BenchmarkTask]], Dict[str, str]]:
    """Build deterministic, verified, unsaturated Sprint 14 suites strictly disjoint from Sprints 10–13."""
    used: Set[Tuple[int, int, int, int]] = set(_existing_prior_sprint_keys())
    for builder in (build_s12_benchmarks, build_s13_tensor_suites):
        sp_map, _ = builder()
        for tasks in sp_map.values():
            for t in tasks:
                used.add((t.tensor.na, t.tensor.nb, t.tensor.nc, t.tensor.tensor_mask))

    suites: Dict[str, List[S12BenchmarkTask]] = {
        "S14_DEV": [],
        "S14_VAL": [],
        "S14_SEALED_ID": [],
        "S14_SEALED_OOD": [],
    }
    split_specs = {
        "S14_DEV": (
            20261130_1401,
            [(8, 8, 8, 28), (9, 9, 9, 34), (10, 10, 10, 40)] * 6 + [(8, 8, 8, 28), (9, 9, 9, 34)],
        ),
        "S14_VAL": (
            20261130_1402,
            [(8, 8, 8, 28), (9, 9, 9, 34), (10, 10, 10, 40)] * 8,
        ),
        "S14_SEALED_ID": (
            20261130_1403,
            [(8, 8, 8, 28), (9, 9, 9, 34), (10, 10, 10, 40)] * 13 + [(8, 8, 8, 28)],
        ),
        "S14_SEALED_OOD": (
            20261130_1404,
            [(7, 10, 11, 32), (8, 11, 11, 36), (9, 10, 11, 40), (10, 10, 11, 42)] * 8,
        ),
    }
    families = ("dense_witness", "block_structured", "shared_subspace")

    for split_name, (seed_base, dims_list) in split_specs.items():
        rng = random.Random(seed_base)
        for i, (na, nb, nc, target_wit) in enumerate(dims_list):
            fam = families[i % len(families)]
            start_kind = "canonical" if (i % 2 == 0) else "inflated_random"
            while True:
                wit = _sample_witness_terms(na, nb, nc, target_wit, fam, rng)
                if len(wit) < max(16, target_wit - 4):
                    continue
                mask = tensor_mask_from_terms(na, nb, nc, wit)
                if mask == 0:
                    continue
                key = (na, nb, nc, mask)
                if key in used:
                    continue
                canon = _canonical_terms_from_mask(na, nb, nc, mask)
                if len(canon) < len(wit) + 20:
                    continue
                if start_kind == "canonical":
                    init_terms = canon
                else:
                    init_terms = _inflate_start_decomp(na, nb, nc, wit, target_plus=28, random_flips=120, rng=rng)
                    if len(init_terms) < len(wit) + 18:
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
                        "sha": t.tensor.sha256(),
                    }
                    for t in ts
                ],
                separators=(",", ":"),
            ).encode("ascii")
        ).hexdigest()
        for sp, ts in suites.items()
    }
    return suites, manifests
