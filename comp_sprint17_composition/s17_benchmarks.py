"""Sprint 17 P0 — Fresh Fully Hashed Barthel Zero-Bias 3-SAT Suites (Zero Overlap With Sprint 16).

Sprint 16's previously examined sealed suites (`SAT_DEV`, `SAT_VAL`, `SAT_SEALED_ID`, `SAT_SEALED_OOD`)
are preserved strictly as historical regression suites in `comp_sprint16_transitions`.

Sprint 17 generates four fresh, disjoint, content-hashed suites:
  - `S17_DEV`         (N = 24, n = 100..130, m/n = 4.26): Observatory tracing & discovery training
  - `S17_VAL`         (N = 30, n = 100..130, m/n = 4.26): Offline calibration, selection & ablation
  - `S17_CONFIRM_ID`  (N = 36, n = 105..135, m/n = 4.26): Untouched ID confirmation (LOCKED in Stage 0!)
  - `S17_CONFIRM_OOD` (N = 30, n = 145..180, m/n = 4.26): Untouched OOD confirmation (LOCKED in Stage 0!)
"""
from __future__ import annotations

import hashlib
import json
import random
from typing import Dict, List, Sequence, Tuple

from comp_sprint16_transitions.s16_sat_observatory import (
    SATInstance,
    _generate_planted_3sat,
    build_s16_sat_suites,
    verify_sat_assignment,
)

S17_SAT_GENERATOR_VERSION = "s17_sat_v1_barthel_zerobias_fresh"


def s17_suite_manifest_sha256(instances: Sequence[SATInstance]) -> str:
    """Full-content canonical SHA-256 digest over ALL clauses, dims, family, version & witness hash."""
    payload = {
        "generator_version": S17_SAT_GENERATOR_VERSION,
        "count": len(instances),
        "instances": [
            {
                "id": x.task_id,
                "split": x.split,
                "family": x.family,
                "n_vars": x.n_vars,
                "n_clauses": len(x.clauses),
                "clauses": [list(c) for c in x.clauses],
                "witness_sha256": hashlib.sha256(
                    ",".join(str(b) for b in x.planted_assignment[1:]).encode("ascii")
                ).hexdigest(),
            }
            for x in instances
        ],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def build_s17_sat_suites() -> Tuple[Dict[str, List[SATInstance]], Dict[str, str]]:
    """Build four fresh, disjoint Barthel zero-bias 3-SAT suites for Sprint 17."""
    specs = {
        "S17_DEV": (20261202_711, [(100, 426), (115, 490), (130, 554)] * 8),
        "S17_VAL": (20261202_721, [(100, 426), (115, 490), (130, 554)] * 10),
        "S17_CONFIRM_ID": (20261202_731, [(105, 447), (120, 511), (135, 575)] * 12),
        "S17_CONFIRM_OOD": (20261202_741, [(145, 618), (160, 682), (180, 767)] * 10),
    }
    families = ("barthel_uniform", "barthel_community", "barthel_hard_backbone")
    suites: Dict[str, List[SATInstance]] = {}

    for sp, (seed_base, dims) in specs.items():
        rng = random.Random(seed_base)
        lst: List[SATInstance] = []
        for idx, (nv, nc) in enumerate(dims):
            fam = families[idx % len(families)]
            clauses, assign = _generate_planted_3sat(nv, nc, fam, rng)
            inst = SATInstance(
                task_id=f"{sp.lower()}_{idx:02d}_n{nv}_{fam[8:12]}",
                split=sp,
                family=fam,
                n_vars=nv,
                clauses=clauses,
                planted_assignment=assign,
            )
            assert verify_sat_assignment(inst, inst.planted_assignment), f"Planted witness invalid for {inst.task_id}"
            lst.append(inst)
        suites[sp] = lst

    manifests = {sp: s17_suite_manifest_sha256(lst) for sp, lst in suites.items()}
    return suites, manifests


def verify_disjoint_from_s16() -> Tuple[bool, int]:
    """Confirm zero clause-set overlap between all Sprint 17 suites and Sprint 16 historical suites."""
    s16, _ = build_s16_sat_suites()
    s17, _ = build_s17_sat_suites()
    k16 = {inst.clauses for lst in s16.values() for inst in lst}
    k17 = {inst.clauses for lst in s17.values() for inst in lst}
    overlap = len(k16 & k17)
    return overlap == 0, overlap


__all__ = [
    "S17_SAT_GENERATOR_VERSION",
    "SATInstance",
    "build_s17_sat_suites",
    "s17_suite_manifest_sha256",
    "verify_disjoint_from_s16",
    "verify_sat_assignment",
]
