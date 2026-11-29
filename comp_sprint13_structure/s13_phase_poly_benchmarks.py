"""Priority 1 Offline — Fresh, Disjoint Five-Arm Phase-Polynomial Benchmark Suites.

Strictly disjoint (`0` `(n_qubits, L, Q, T)` hash overlap) from Sprints 7, 8, 9, AND Sprint 12 S8:
  1. `S13_VAL` (`N = 24`, `n = 8..12`): Candidate selection & offline headroom calibration only.
  2. `S13_SEALED_ID` (`N = 40`, `n = 8..12`): Untouched in-distribution confirmation split.
  3. `S13_SEALED_OOD` (`N = 32`, `n = 13..16`): Untouched distribution-shifted confirmation split
     combining higher qubit dimensions (`n = 13..16`), structured multi-control Toffoli / CCZ ladders,
     and high-T-count (`40..84`) random phase-polynomials!
"""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass
from typing import Dict, List, Set, Tuple

from comp_sprint7_clifford_t.s7_benchmarks import build_s7_benchmarks
from comp_sprint7_clifford_t.s7_core import extract_phase_poly
from comp_sprint8_science.s8_benchmarks import _exact_ccz_network, build_s8_benchmarks
from comp_sprint8_science.s8_core import _reduce_parities_xor, odd_t_parities
from comp_sprint9_poly_scale.s9_benchmarks import build_s9_benchmarks
from comp_sprint9_poly_scale.s9_poly_core import fast_lin_quad_cubic_parity
from comp_sprint12_discovery.s12_sprint8_attribution import build_s8_attribution_suites


@dataclass(frozen=True)
class S13PhasePolyTask:
    task_id: str
    split: str  # S13_VAL | S13_SEALED_ID | S13_SEALED_OOD
    family: str  # ccz_network | random_poly | ladder_ccz | dense_high_t
    n_qubits: int
    init_parities: Tuple[int, ...]
    target_lqt: Tuple[int, int, int]
    base_t: int
    sha256: str


def _prior_phase_poly_hashes() -> Set[str]:
    """Collect exact `(n_qubits, L, Q, T)` hashes from Sprints 7, 8, 9, and Sprint 12 S8."""
    forbidden: Set[str] = set()
    for builder in (build_s7_benchmarks, build_s8_benchmarks, build_s9_benchmarks):
        for tasks in builder().values():
            for t in tasks:
                circ = t.circuit
                poly, _ = extract_phase_poly(circ)
                odd = tuple(sorted(odd_t_parities(poly)))
                lqt = fast_lin_quad_cubic_parity(circ.n_qubits, odd)
                forbidden.add(hashlib.sha256(f"{circ.n_qubits}:{lqt}".encode("ascii")).hexdigest())
    s12_s8, _ = build_s8_attribution_suites()
    for tasks in s12_s8.values():
        for t in tasks:
            forbidden.add(t.sha256)
    return forbidden


def _make_ladder_ccz_parities(n: int, rng: random.Random) -> Tuple[int, ...]:
    """Structured overlapping CCZ ladder (mimics quantum adder / ripple-carry carry chains) + CNOT mixing."""
    triples: List[Tuple[int, int, int]] = []
    # Overlapping sliding-window CCZ chain + cross-register couplings
    for start in range(0, n - 2):
        triples.append((start, start + 1, start + 2))
    for _ in range(rng.randint(3, 6)):
        triples.append(tuple(sorted(rng.sample(range(n), 3))))
    pre_cnots = [(a, b) for a, b in (rng.sample(range(n), 2) for _ in range(rng.randint(8, 16)))]
    circ = _exact_ccz_network(n, triples, pre_cnots=pre_cnots)
    poly, _ = extract_phase_poly(circ)
    return tuple(sorted(_reduce_parities_xor(odd_t_parities(poly))))


def build_s13_phase_poly_suites() -> Tuple[Dict[str, List[S13PhasePolyTask]], Dict[str, str]]:
    """Build deterministic, verified, strictly disjoint Sprint 13 phase-polynomial benchmark suites."""
    seen = _prior_phase_poly_hashes()
    suites: Dict[str, List[S13PhasePolyTask]] = {
        "S13_VAL": [],
        "S13_SEALED_ID": [],
        "S13_SEALED_OOD": [],
    }

    # In-distribution splits: VAL (24) and SEALED_ID (40), n = 8..12
    for split_name, count, seed in (("S13_VAL", 24, 20261129_1301), ("S13_SEALED_ID", 40, 20261129_1302)):
        rng = random.Random(seed)
        ns = (8, 9, 10, 11, 12)
        while len(suites[split_name]) < count:
            idx = len(suites[split_name])
            n = ns[idx % len(ns)]
            if idx % 2 == 0:
                fam = "ccz_network"
                n_ccz = rng.randint(6, 10)
                triples = [tuple(sorted(rng.sample(range(n), 3))) for _ in range(n_ccz)]
                pre_cnots = [(a, b) for a, b in (rng.sample(range(n), 2) for _ in range(rng.randint(5, 12)))]
                circ = _exact_ccz_network(n, triples, pre_cnots=pre_cnots)
                poly, _ = extract_phase_poly(circ)
                odd = tuple(sorted(_reduce_parities_xor(odd_t_parities(poly))))
            else:
                fam = "random_poly"
                n_t = rng.randint(28, 52)
                odd = tuple(sorted(_reduce_parities_xor([rng.randint(1, (1 << n) - 1) for _ in range(n_t)])))
            if len(odd) < 18:
                continue
            lqt = fast_lin_quad_cubic_parity(n, odd)
            h = hashlib.sha256(f"{n}:{lqt}".encode("ascii")).hexdigest()
            if h in seen:
                continue
            seen.add(h)
            suites[split_name].append(
                S13PhasePolyTask(
                    task_id=f"{split_name.lower()}_{idx:02d}_n{n}_{fam[:3]}",
                    split=split_name,
                    family=fam,
                    n_qubits=n,
                    init_parities=odd,
                    target_lqt=lqt,
                    base_t=len(odd),
                    sha256=h,
                )
            )

    # Distribution-shifted OOD split: SEALED_OOD (32), n = 13..16, overlapping CCZ ladders & high-T dense polynomials
    rng_ood = random.Random(20261129_1303)
    ns_ood = (13, 14, 15, 16)
    while len(suites["S13_SEALED_OOD"]) < 32:
        idx = len(suites["S13_SEALED_OOD"])
        n = ns_ood[idx % len(ns_ood)]
        if idx % 2 == 0:
            fam = "ladder_ccz"
            odd = _make_ladder_ccz_parities(n, rng_ood)
        else:
            fam = "dense_high_t"
            n_t = rng_ood.randint(44, 84)
            # Sample biased low-to-medium Hamming weight parities (weights 1..6) as in real arithmetic circuits
            raw_p: List[int] = []
            for _ in range(n_t):
                w = rng_ood.randint(1, min(6, n))
                bits = rng_ood.sample(range(n), w)
                mask = 0
                for b in bits:
                    mask |= 1 << b
                raw_p.append(mask)
            odd = tuple(sorted(_reduce_parities_xor(raw_p)))
        if len(odd) < 28:
            continue
        lqt = fast_lin_quad_cubic_parity(n, odd)
        h = hashlib.sha256(f"{n}:{lqt}".encode("ascii")).hexdigest()
        if h in seen:
            continue
        seen.add(h)
        suites["S13_SEALED_OOD"].append(
            S13PhasePolyTask(
                task_id=f"s13_ood_{idx:02d}_n{n}_{fam[:3]}",
                split="S13_SEALED_OOD",
                family=fam,
                n_qubits=n,
                init_parities=odd,
                target_lqt=lqt,
                base_t=len(odd),
                sha256=h,
            )
        )

    manifests = {
        sp: hashlib.sha256(
            json.dumps(
                [{"id": t.task_id, "n": t.n_qubits, "fam": t.family, "base": t.base_t, "sha": t.sha256} for t in ts],
                separators=(",", ":"),
            ).encode("ascii")
        ).hexdigest()
        for sp, ts in suites.items()
    }
    return suites, manifests
