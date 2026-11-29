"""Priority 2 Offline — Fresh Disjoint F_2 Bilinear Tensor Suites for Conjecture-to-Operator Compiler.

Strictly disjoint (`0` `(na, nb, nc, tensor_mask)` overlap) from Sprints 10, 11, AND 12:
  - `S13_TENSOR_VAL` (`N = 20`, `8x8x8..10x10x10`) for candidate operator selection & ablation checks.
  - `S13_TENSOR_SEALED` (`N = 30`, held-out `7x9x10`, `8x10x11`, `9x9x10`, `10x10x10`) for untouched confirmation.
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


def build_s13_tensor_suites() -> Tuple[Dict[str, List[S12BenchmarkTask]], Dict[str, str]]:
    """Build fresh unsaturated F_2 tensor suites strictly disjoint from Sprints 10, 11, and 12."""
    prior = _existing_prior_sprint_keys()
    s12_suites, _ = build_s12_benchmarks()
    for tasks in s12_suites.values():
        for t in tasks:
            prior.add((t.tensor.na, t.tensor.nb, t.tensor.nc, t.tensor.tensor_mask))

    used: Set[Tuple[int, int, int, int]] = set(prior)
    suites: Dict[str, List[S12BenchmarkTask]] = {"S13_TENSOR_VAL": [], "S13_TENSOR_SEALED": []}
    split_specs = {
        "S13_TENSOR_VAL": (
            20261129_1350,
            [(8, 8, 8, 28), (9, 9, 9, 34), (10, 10, 10, 40)] * 6 + [(8, 8, 8, 28), (9, 9, 9, 34)],
        ),
        "S13_TENSOR_SEALED": (
            20261129_1360,
            [(7, 9, 10, 30), (8, 10, 11, 36), (9, 9, 10, 38)] * 10,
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
