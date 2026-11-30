"""Fresh Disjoint Sprint 15 F_2 Tensor Benchmark Suites (0 Overlap With Sprints 10–14).

Splits:
  - `S15_CALIB` (`N = 18`, `9x9x9..11x11x11`): P1 offline RREF saturation ablation & headroom check.
  - `S15_DEV` (`N = 20`, `9x9x9..11x11x11`): P2/P3 trajectory & trace collection.
  - `S15_VAL` (`N = 24`, `9x9x9..11x11x11`): P2/P3 held-out trajectory prediction & ON/OFF VAL screening.
  - `S15_SEALED_ID` (`N = 36`, `9x9x9..11x11x11`): Untouched in-distribution final confirmation.
  - `S15_SEALED_OOD` (`N = 24`, `8x11x12..11x11x12`): Untouched OOD confirmation.
  - `S15_HW_DEV` (`N = 12`), `S15_HW_VAL` (`N = 16`), `S15_HW_TEST` (`N = 24`): P4 Hidden-Mechanism Calibration splits.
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
from comp_sprint14_blind_scientist.s14_benchmarks import build_s14_benchmarks


def _all_prior_s10_to_s14_keys() -> Set[Tuple[int, int, int, int]]:
    used: Set[Tuple[int, int, int, int]] = set(_existing_prior_sprint_keys())
    for builder in (build_s12_benchmarks, build_s13_tensor_suites, build_s14_benchmarks):
        sp_map, _ = builder()
        for tasks in sp_map.values():
            for t in tasks:
                used.add((t.tensor.na, t.tensor.nb, t.tensor.nc, t.tensor.tensor_mask))
    return used


def build_s15_benchmarks() -> Tuple[Dict[str, List[S12BenchmarkTask]], Dict[str, str]]:
    """Build deterministic, verified, higher-difficulty Sprint 15 suites strictly disjoint from Sprints 10–14."""
    used = _all_prior_s10_to_s14_keys()
    suites: Dict[str, List[S12BenchmarkTask]] = {
        "S15_CALIB": [],
        "S15_DEV": [],
        "S15_VAL": [],
        "S15_SEALED_ID": [],
        "S15_SEALED_OOD": [],
        "S15_HW_DEV": [],
        "S15_HW_VAL": [],
        "S15_HW_TEST": [],
    }
    split_specs = {
        "S15_CALIB": (
            20261130_1501,
            [(9, 9, 9, 36), (10, 10, 10, 44), (11, 11, 11, 52)] * 6,
        ),
        "S15_DEV": (
            20261130_1502,
            [(9, 9, 9, 36), (10, 10, 10, 44), (11, 11, 11, 52)] * 6 + [(9, 9, 9, 36), (10, 10, 10, 44)],
        ),
        "S15_VAL": (
            20261130_1503,
            [(9, 9, 9, 36), (10, 10, 10, 44), (11, 11, 11, 52)] * 8,
        ),
        "S15_SEALED_ID": (
            20261130_1504,
            [(9, 9, 9, 36), (10, 10, 10, 44), (11, 11, 11, 52)] * 12,
        ),
        "S15_SEALED_OOD": (
            20261130_1505,
            [(8, 11, 12, 42), (9, 11, 12, 46), (10, 11, 12, 50), (11, 11, 12, 54)] * 6,
        ),
        "S15_HW_DEV": (
            20261130_1511,
            [(7, 7, 7, 22), (8, 8, 8, 28), (9, 9, 9, 34)] * 4,
        ),
        "S15_HW_VAL": (
            20261130_1512,
            [(7, 7, 7, 22), (8, 8, 8, 28), (9, 9, 9, 34), (8, 9, 9, 32)] * 4,
        ),
        "S15_HW_TEST": (
            20261130_1513,
            [(7, 7, 7, 22), (8, 8, 8, 28), (9, 9, 9, 34), (10, 10, 10, 40)] * 6,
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
                if len(wit) < max(14, target_wit - 4):
                    continue
                mask = tensor_mask_from_terms(na, nb, nc, wit)
                if mask == 0:
                    continue
                key = (na, nb, nc, mask)
                if key in used:
                    continue
                canon = _canonical_terms_from_mask(na, nb, nc, mask)
                if len(canon) < len(wit) + 18:
                    continue
                if start_kind == "canonical":
                    init_terms = canon
                else:
                    init_terms = _inflate_start_decomp(na, nb, nc, wit, target_plus=28, random_flips=120, rng=rng)
                    if len(init_terms) < len(wit) + 16:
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
