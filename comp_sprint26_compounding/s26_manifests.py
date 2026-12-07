"""Sprint 26 Fresh Disjoint Manifest Substrate (Category A Curricula, Category B Shuffled, Economics, Governance & Confirm).

All manifests use fresh Sprint 26 seeds completely disjoint from Sprints 16-25.
Every Boolean CNF instance is representation-scrambled (`scramble_cnf_isomorphic`: random variable permutation,
literal polarity flip, clause/literal shuffle) and exposed to discovery/solving strictly via `strip_metadata(inst)`.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import random
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from comp_sprint25_structural.s25_exact_solver import RawCNF, canonical_clause, verify_cnf_assignment
from comp_sprint25_structural.s25_p1_substrate import (
    StructuralCNFInstance,
    _and_gate_clauses,
    _equiv_clauses,
    _forced_diamond_clauses,
    _gen_family_a_indep_comp,
    _gen_family_b_bool_rel,
    _gen_family_c_hidden_parity,
    _gen_family_d_neg_control,
    _gen_family_m_mixed,
    _random_3sat_clauses,
    _xor3_clauses,
    scramble_cnf_isomorphic,
    strip_metadata,
)

S26_GEN_VER = "s26_compounding_v1_fresh"


# ---------------------------------------------------------------------------
# General k-Variable CNF Block Builders (Evaluator-ONLY; NEVER visible to discovery!)
# ---------------------------------------------------------------------------

def _xor_k_clauses(vars_k: Sequence[int], rhs: int) -> List[Tuple[int, ...]]:
    """Exact 2^(k-1) clauses of length k encoding XOR(vars_k) == rhs."""
    k = len(vars_k)
    out: List[Tuple[int, ...]] = []
    for bits in itertools.product((0, 1), repeat=k):
        if (sum(bits) & 1) != (rhs & 1):
            out.append(tuple((-vars_k[i] if bits[i] == 1 else vars_k[i]) for i in range(k)))
    return out


def _and_xor_k_clauses(a: int, b: int, lin_vars: Sequence[int], rhs: int) -> List[Tuple[int, ...]]:
    """Exact prime-implicate CNF encoding (a AND b) XOR XOR(lin_vars) == rhs (NONLINEAR Boolean law!).

    Note: Because of (a AND b), this relation is strictly NONLINEAR over GF(2) — GF(2) RREF cannot express it!
    When a=0 or b=0: XOR(lin_vars) == rhs -> clauses forbidding wrong parity on lin_vars, guarded by (+a) or (+b).
    When a=1 and b=1: XOR(lin_vars) == 1 - rhs -> clauses forbidding wrong parity on lin_vars, guarded by (-a, -b).
    Total clauses: 2^(m-1) * 3 for m = len(lin_vars) (e.g., 6 clauses for k=4, 12 clauses for k=5, 24 clauses for k=6!).
    """
    m = len(lin_vars)
    out: List[Tuple[int, ...]] = []
    for bits in itertools.product((0, 1), repeat=m):
        par = sum(bits) & 1
        base_lits = tuple((-lin_vars[i] if bits[i] == 1 else lin_vars[i]) for i in range(m))
        if par != (rhs & 1):
            # Forbidden whenever (a AND b) == 0, i.e., a == 0 OR b == 0 -> add (+a) and (+b) guards!
            out.append((a,) + base_lits)
            out.append((b,) + base_lits)
        else:
            # Forbidden whenever (a AND b) == 1, i.e., a == 1 AND b == 1 -> add (-a, -b) guard!
            out.append((-a, -b) + base_lits)
    return out


def _safe_distractor_clauses(
    pool: Sequence[int],
    n_clauses: int,
    rng: random.Random,
    planted: Optional[Sequence[int]],
) -> List[Tuple[int, ...]]:
    """Background 3-SAT distractors on pool variables (disjoint from the planted target core to avoid accidental collisions)."""
    if len(pool) < 3 or n_clauses <= 0:
        return []
    return _random_3sat_clauses(pool, n_clauses, rng, planted=planted)


# ---------------------------------------------------------------------------
# Multi-Generation Discovery Task Generators (`G0`, `G1`, `G2`, `G3`, `G4`)
# ---------------------------------------------------------------------------

def gen_s26_gen0_task(tid: str, split: str, kind: str, rng: random.Random) -> StructuralCNFInstance:
    """Gen 0 (Base k<=3): yields INDEP_COMP, FORCED2, EQUIV2, UNSAT2, AND3, XOR3."""
    if kind == "G0_BOOL_GATES":
        return _gen_family_b_bool_rel(tid, split, rng, n_core=10, n_eq=4, n_gates=3, make_unsat=(rng.random() < 0.35))
    if kind == "G0_PARITY3":
        return _gen_family_c_hidden_parity(tid, split, rng, n_vars=14, n_xors=4, make_unsat=False)
    return _gen_family_a_indep_comp(tid, split, rng, n_comps=2, comp_vars=9, make_unsat=False)


def gen_s26_gen1_task(tid: str, split: str, kind: str, rng: random.Random) -> StructuralCNFInstance:
    """Gen 1 (Arity 4 — G0 + G0 bridge): XOR4, AND_XOR4 (nonlinear!), UNSAT_CYCLE4."""
    n_vars = 12
    planted = [0] + [rng.randrange(2) for _ in range(n_vars)]
    cls: List[Tuple[int, ...]] = []
    if kind == "G1_XOR4":
        r1 = planted[1] ^ planted[2] ^ planted[5]
        r2 = planted[3] ^ planted[4] ^ planted[5]
        cls.extend(_xor3_clauses(1, 2, 5, r1))
        cls.extend(_xor3_clauses(3, 4, 5, r2))
        cls.extend(_safe_distractor_clauses(list(range(6, 13)), 14, rng, planted))
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, planted, rng)
        return StructuralCNFInstance(tid, split, kind, n_vars, sc, True, sw)
    if kind == "G1_AND_XOR4":
        planted[5] = 1 if (planted[1] == 1 and planted[2] == 1) else 0
        r = planted[5] ^ planted[3] ^ planted[4]
        cls.extend(_and_gate_clauses(5, 1, 2))
        cls.extend(_xor3_clauses(5, 3, 4, r))
        cls.extend(_safe_distractor_clauses(list(range(6, 13)), 14, rng, planted))
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, planted, rng)
        return StructuralCNFInstance(tid, split, kind, n_vars, sc, True, sw)
    # G1_UNSAT_CYCLE4: (1^2^4=0) & (2^3^4=0) & (1!=3)
    cls.extend(_xor3_clauses(1, 2, 4, 0))
    cls.extend(_xor3_clauses(2, 3, 4, 0))
    cls.extend(_equiv_clauses(1, 3, same=False))
    cls.extend(_safe_distractor_clauses(list(range(5, 13)), 16, rng, None))
    sc, sw = scramble_cnf_isomorphic(n_vars, cls, None, rng)
    return StructuralCNFInstance(tid, split, "G1_UNSAT_CYCLE4", n_vars, sc, False, sw)


def gen_s26_gen2_task(tid: str, split: str, kind: str, rng: random.Random) -> StructuralCNFInstance:
    """Gen 2 (Arity 5 — G1 + G0 bridge): XOR5, AND_XOR5 (nonlinear!), UNSAT_CYCLE5."""
    n_vars = 13
    planted = [0] + [rng.randrange(2) for _ in range(n_vars)]
    cls: List[Tuple[int, ...]] = []
    if kind == "G2_XOR5":
        # G1.XOR4(1,2,3,6; r1) + G0.XOR3(4,5,6; r2) -> bridge 6 -> XOR5(1,2,3,4,5; r1^r2)
        r1 = planted[1] ^ planted[2] ^ planted[3] ^ planted[6]
        r2 = planted[4] ^ planted[5] ^ planted[6]
        cls.extend(_xor_k_clauses((1, 2, 3, 6), r1))
        cls.extend(_xor3_clauses(4, 5, 6, r2))
        cls.extend(_safe_distractor_clauses(list(range(7, 14)), 14, rng, planted))
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, planted, rng)
        return StructuralCNFInstance(tid, split, kind, n_vars, sc, True, sw)
    if kind == "G2_AND_XOR5":
        # G1.AND_XOR4(1,2; [3,6]; r1) + G0.XOR3(4,5,6; r2) -> bridge 6 -> AND_XOR5(1,2; [3,4,5]; r1^r2)
        r1 = (planted[1] & planted[2]) ^ planted[3] ^ planted[6]
        r2 = planted[4] ^ planted[5] ^ planted[6]
        cls.extend(_and_xor_k_clauses(1, 2, (3, 6), r1))
        cls.extend(_xor3_clauses(4, 5, 6, r2))
        cls.extend(_safe_distractor_clauses(list(range(7, 14)), 14, rng, planted))
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, planted, rng)
        return StructuralCNFInstance(tid, split, kind, n_vars, sc, True, sw)
    # G2_UNSAT_CYCLE5: XOR4(1,2,3,5; 0) & XOR4(2,3,4,5; 0) & (1 != 4)
    cls.extend(_xor_k_clauses((1, 2, 3, 5), 0))
    cls.extend(_xor_k_clauses((2, 3, 4, 5), 0))
    cls.extend(_equiv_clauses(1, 4, same=False))
    cls.extend(_safe_distractor_clauses(list(range(6, 14)), 16, rng, None))
    sc, sw = scramble_cnf_isomorphic(n_vars, cls, None, rng)
    return StructuralCNFInstance(tid, split, "G2_UNSAT_CYCLE5", n_vars, sc, False, sw)


def gen_s26_gen3_task(tid: str, split: str, kind: str, rng: random.Random) -> StructuralCNFInstance:
    """Gen 3 (Arity 6 — G2 + G0 bridge): XOR6, AND_XOR6 (nonlinear!), UNSAT_CYCLE6."""
    n_vars = 14
    planted = [0] + [rng.randrange(2) for _ in range(n_vars)]
    cls: List[Tuple[int, ...]] = []
    if kind == "G3_XOR6":
        # G2.XOR5(1,2,3,4,7; r1) + G0.XOR3(5,6,7; r2) -> bridge 7 -> XOR6(1..6; r1^r2)
        r1 = planted[1] ^ planted[2] ^ planted[3] ^ planted[4] ^ planted[7]
        r2 = planted[5] ^ planted[6] ^ planted[7]
        cls.extend(_xor_k_clauses((1, 2, 3, 4, 7), r1))
        cls.extend(_xor3_clauses(5, 6, 7, r2))
        cls.extend(_safe_distractor_clauses(list(range(8, 15)), 14, rng, planted))
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, planted, rng)
        return StructuralCNFInstance(tid, split, kind, n_vars, sc, True, sw)
    if kind == "G3_AND_XOR6":
        # G2.AND_XOR5(1,2; [3,4,7]; r1) + G0.XOR3(5,6,7; r2) -> bridge 7 -> AND_XOR6(1,2; [3,4,5,6]; r1^r2)
        r1 = (planted[1] & planted[2]) ^ planted[3] ^ planted[4] ^ planted[7]
        r2 = planted[5] ^ planted[6] ^ planted[7]
        cls.extend(_and_xor_k_clauses(1, 2, (3, 4, 7), r1))
        cls.extend(_xor3_clauses(5, 6, 7, r2))
        cls.extend(_safe_distractor_clauses(list(range(8, 15)), 14, rng, planted))
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, planted, rng)
        return StructuralCNFInstance(tid, split, kind, n_vars, sc, True, sw)
    # G3_UNSAT_CYCLE6: XOR5(1,2,3,4,6; 0) & XOR5(2,3,4,5,6; 0) & (1 != 5)
    cls.extend(_xor_k_clauses((1, 2, 3, 4, 6), 0))
    cls.extend(_xor_k_clauses((2, 3, 4, 5, 6), 0))
    cls.extend(_equiv_clauses(1, 5, same=False))
    cls.extend(_safe_distractor_clauses(list(range(7, 15)), 16, rng, None))
    sc, sw = scramble_cnf_isomorphic(n_vars, cls, None, rng)
    return StructuralCNFInstance(tid, split, "G3_UNSAT_CYCLE6", n_vars, sc, False, sw)


def gen_s26_gen4_task(tid: str, split: str, kind: str, rng: random.Random) -> StructuralCNFInstance:
    """Gen 4 (4th Acquired Generation — G3 + G0/G3 bridge): XOR6_EQUIV_COLLAPSE, AND_XOR6_FORCED, UNSAT_CYCLE7."""
    n_vars = 14
    planted = [0] + [rng.randrange(2) for _ in range(n_vars)]
    cls: List[Tuple[int, ...]] = []
    if kind == "G4_XOR6_EQUIV_REDUCE":
        # G3.XOR6(1,2,3,4,5,6; r) + G0.EQUIV2(5=6) -> eliminates 5,6 canceling parity into XOR4(1,2,3,4; r)!
        planted[6] = planted[5]
        r = planted[1] ^ planted[2] ^ planted[3] ^ planted[4]
        cls.extend(_xor_k_clauses((1, 2, 3, 4, 5, 6), r))
        cls.extend(_equiv_clauses(5, 6, same=True))
        cls.extend(_safe_distractor_clauses(list(range(7, 15)), 14, rng, planted))
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, planted, rng)
        return StructuralCNFInstance(tid, split, kind, n_vars, sc, True, sw)
    if kind == "G4_AND_XOR6_GATE_REDUCE":
        # G3.AND_XOR6(1,2; [3,4,5,6]; r) + G0.FORCED2(1 = 0) -> collapses nonlinear gate into XOR4(3,4,5,6; r)!
        planted[1] = 0
        r = planted[3] ^ planted[4] ^ planted[5] ^ planted[6]
        cls.extend(_and_xor_k_clauses(1, 2, (3, 4, 5, 6), r))
        cls.extend(_forced_diamond_clauses(1, 7, 0))
        cls.extend(_safe_distractor_clauses(list(range(8, 15)), 14, rng, planted))
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, planted, rng)
        return StructuralCNFInstance(tid, split, kind, n_vars, sc, True, sw)
    # G4_UNSAT_CYCLE7: G3.XOR6(1,2,3,4,5,7; 0) & G3.XOR6(2,3,4,5,6,7; 0) & (1 != 6)
    cls.extend(_xor_k_clauses((1, 2, 3, 4, 5, 7), 0))
    cls.extend(_xor_k_clauses((2, 3, 4, 5, 6, 7), 0))
    cls.extend(_equiv_clauses(1, 6, same=False))
    cls.extend(_safe_distractor_clauses(list(range(8, 15)), 14, rng, None))
    sc, sw = scramble_cnf_isomorphic(n_vars, cls, None, rng)
    return StructuralCNFInstance(tid, split, "G4_UNSAT_CYCLE7", n_vars, sc, False, sw)


# ---------------------------------------------------------------------------
# Economic Mixed Workload & Governance Benchmark Generators (P4 & P5)
# ---------------------------------------------------------------------------

def _gen_mixed_deployment_stream(split: str, seed: int, n_tasks: int) -> List[StructuralCNFInstance]:
    """Mixed workload: easy instances, harder structural, negative controls, repeated & new multi-gen discovery."""
    rng = random.Random(seed)
    out: List[StructuralCNFInstance] = []
    g1_kinds = ("G1_XOR4", "G1_AND_XOR4", "G1_UNSAT_CYCLE4")
    g2_kinds = ("G2_XOR5", "G2_AND_XOR5", "G2_UNSAT_CYCLE5")
    g3_kinds = ("G3_XOR6", "G3_AND_XOR6", "G3_UNSAT_CYCLE6")
    for i in range(n_tasks):
        bucket = i % 10
        if bucket in (0, 1):
            # Easy small random/mixed instances (where plain DPLL is <0.5ms -> exposes easy-instance overhead!)
            out.append(_gen_family_m_mixed(f"{split}_easy_{i:03d}", split, rng, n_vars=18))
        elif bucket in (2, 3):
            # Harder scaled hidden parity (where structural abstraction yields large speedups!)
            out.append(_gen_family_c_hidden_parity(f"{split}_hard_{i:03d}", split, rng, n_vars=28 + (i % 2) * 2, n_xors=9, make_unsat=(i % 4 == 2)))
        elif bucket == 4:
            # Independent components + Boolean relations (medium-hard structured)
            out.append(_gen_family_a_indep_comp(f"{split}_comp_{i:03d}", split, rng, n_comps=3, comp_vars=16, make_unsat=(i % 2 == 0)))
        elif bucket == 5:
            # Negative control (unstructured random 3-SAT / broken parity -> tests abstention & overhead!)
            out.append(_gen_family_d_neg_control(f"{split}_neg_{i:03d}", split, rng, n_vars=20, broken_parity=(i % 2 == 1)))
        elif bucket in (6, 7):
            # Stage-2 / Gen-1 discovery tasks
            out.append(gen_s26_gen1_task(f"{split}_g1_{i:03d}", split, g1_kinds[i % 3], rng))
        elif bucket == 8:
            # Gen-2 higher-order discovery tasks
            out.append(gen_s26_gen2_task(f"{split}_g2_{i:03d}", split, g2_kinds[i % 3], rng))
        else:
            # Gen-3 higher-order discovery tasks
            out.append(gen_s26_gen3_task(f"{split}_g3_{i:03d}", split, g3_kinds[i % 3], rng))
    return out


def _gen_governance_suite(split: str, seed: int, n_tasks: int = 60) -> List[StructuralCNFInstance]:
    """Balanced mix of trivially easy (20), negative controls (15), and harder structured (25) solving tasks."""
    rng = random.Random(seed)
    out: List[StructuralCNFInstance] = []
    for i in range(n_tasks):
        m = i % 12
        if m in (0, 1, 2, 3):
            # Trivially easy (plain DPLL solves in <0.5ms; applying full rewrite hurts wall-clock!)
            out.append(_gen_family_m_mixed(f"{split}_easy_{i:02d}", split, rng, n_vars=18))
        elif m in (4, 5, 6):
            # Negative controls (random 3-SAT / broken parity)
            out.append(_gen_family_d_neg_control(f"{split}_neg_{i:02d}", split, rng, n_vars=20, broken_parity=(i % 2 == 1)))
        elif m in (7, 8, 9):
            # Hard hidden parity (big abstraction win!)
            out.append(_gen_family_c_hidden_parity(f"{split}_hardp_{i:02d}", split, rng, n_vars=28 + (i % 3) * 2, n_xors=9, make_unsat=(i % 2 == 1)))
        elif m == 10:
            # Independent components (big component-split win!)
            out.append(_gen_family_a_indep_comp(f"{split}_comp_{i:02d}", split, rng, n_comps=3, comp_vars=16, make_unsat=(i % 2 == 0)))
        else:
            # Boolean gates & equivalences
            out.append(_gen_family_b_bool_rel(f"{split}_bool_{i:02d}", split, rng, n_core=18, n_eq=7, n_gates=5, make_unsat=(i % 3 == 2)))
    return out


# ---------------------------------------------------------------------------
# Full Suite Construction & Manifest SHA-256 Lock
# ---------------------------------------------------------------------------

def s26_manifest_sha256(instances: Sequence[StructuralCNFInstance]) -> str:
    payload = {
        "ver": S26_GEN_VER,
        "count": len(instances),
        "instances": [
            {
                "id": x.task_id, "split": x.split, "family": x.family,
                "n_vars": x.n_vars, "clauses": [list(c) for c in x.clauses],
                "sat": x.expected_sat,
            }
            for x in instances
        ],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _build_cat_a_lineages(split: str, seed_base: int, n_lineages: int = 6) -> List[StructuralCNFInstance]:
    g0_k = ("G0_BOOL_GATES", "G0_PARITY3", "G0_INDEP_COMP")
    g1_k = ("G1_XOR4", "G1_AND_XOR4", "G1_UNSAT_CYCLE4")
    g2_k = ("G2_XOR5", "G2_AND_XOR5", "G2_UNSAT_CYCLE5")
    g3_k = ("G3_XOR6", "G3_AND_XOR6", "G3_UNSAT_CYCLE6")
    g4_k = ("G4_XOR6_EQUIV_REDUCE", "G4_AND_XOR6_GATE_REDUCE", "G4_UNSAT_CYCLE7")
    out: List[StructuralCNFInstance] = []
    for lin in range(n_lineages):
        rng = random.Random(seed_base + lin * 997)
        for j, knd in enumerate(g0_k):
            out.append(gen_s26_gen0_task(f"{split}_L{lin}_G0_{j}", split, knd, rng))
        for j, knd in enumerate(g1_k):
            out.append(gen_s26_gen1_task(f"{split}_L{lin}_G1_{j}", split, knd, rng))
        for j, knd in enumerate(g2_k):
            out.append(gen_s26_gen2_task(f"{split}_L{lin}_G2_{j}", split, knd, rng))
        for j, knd in enumerate(g3_k):
            out.append(gen_s26_gen3_task(f"{split}_L{lin}_G3_{j}", split, knd, rng))
        for j, knd in enumerate(g4_k):
            out.append(gen_s26_gen4_task(f"{split}_L{lin}_G4_{j}", split, knd, rng))
    return out


def _build_common_probes(split: str, seed: int, n_per_kind: int = 2) -> List[StructuralCNFInstance]:
    rng = random.Random(seed)
    out: List[StructuralCNFInstance] = []
    for gen_tag, fn, kinds in (
        ("G1", gen_s26_gen1_task, ("G1_XOR4", "G1_AND_XOR4", "G1_UNSAT_CYCLE4")),
        ("G2", gen_s26_gen2_task, ("G2_XOR5", "G2_AND_XOR5", "G2_UNSAT_CYCLE5")),
        ("G3", gen_s26_gen3_task, ("G3_XOR6", "G3_AND_XOR6", "G3_UNSAT_CYCLE6")),
        ("G4", gen_s26_gen4_task, ("G4_XOR6_EQUIV_REDUCE", "G4_AND_XOR6_GATE_REDUCE", "G4_UNSAT_CYCLE7")),
    ):
        for r_i in range(n_per_kind):
            for knd in kinds:
                out.append(fn(f"{split}_{gen_tag}_{knd}_{r_i}", split, knd, rng))
    return out


def _build_cat_b_shuffled(split: str, seed_base: int, n_lineages: int = 6) -> List[StructuralCNFInstance]:
    """Naturally shuffled streams (G0..G3 tasks randomly permuted per lineage — ZERO curriculum ordering!)."""
    out: List[StructuralCNFInstance] = []
    for lin in range(n_lineages):
        rng = random.Random(seed_base + lin * 1301)
        pool = [
            gen_s26_gen0_task(f"{split}_L{lin}_0a", split, "G0_BOOL_GATES", rng),
            gen_s26_gen0_task(f"{split}_L{lin}_0b", split, "G0_PARITY3", rng),
            gen_s26_gen0_task(f"{split}_L{lin}_0c", split, "G0_INDEP_COMP", rng),
            gen_s26_gen1_task(f"{split}_L{lin}_1a", split, "G1_XOR4", rng),
            gen_s26_gen1_task(f"{split}_L{lin}_1b", split, "G1_AND_XOR4", rng),
            gen_s26_gen1_task(f"{split}_L{lin}_1c", split, "G1_UNSAT_CYCLE4", rng),
            gen_s26_gen2_task(f"{split}_L{lin}_2a", split, "G2_XOR5", rng),
            gen_s26_gen2_task(f"{split}_L{lin}_2b", split, "G2_AND_XOR5", rng),
            gen_s26_gen2_task(f"{split}_L{lin}_2c", split, "G2_UNSAT_CYCLE5", rng),
            gen_s26_gen3_task(f"{split}_L{lin}_3a", split, "G3_XOR6", rng),
            gen_s26_gen3_task(f"{split}_L{lin}_3b", split, "G3_AND_XOR6", rng),
            gen_s26_gen3_task(f"{split}_L{lin}_3c", split, "G3_UNSAT_CYCLE6", rng),
        ]
        rng.shuffle(pool)  # Independent uniform shuffle — NO privileged curriculum!
        out.extend(pool)
    return out


def build_s26_all_suites() -> Tuple[Dict[str, List[StructuralCNFInstance]], Dict[str, str]]:
    suites: Dict[str, List[StructuralCNFInstance]] = {
        # Development & Validation Suites
        "S26_CAT_A_DEV_LINEAGES": _build_cat_a_lineages("S26_CAT_A_DEV", 20261207_10001, n_lineages=6),
        "S26_CAT_A_DEV_PROBES": _build_common_probes("S26_PROBE_DEV", 20261207_10501, n_per_kind=2),
        "S26_CAT_B_SHUFFLED_DEV": _build_cat_b_shuffled("S26_CAT_B_DEV", 20261207_11001, n_lineages=6),
        "S26_ECON_MIXED_512": _gen_mixed_deployment_stream("S26_ECON_512", 20261207_12001, n_tasks=512),
        "S26_S25_BREAKEVEN_DIRECT_256": [
            gen_s26_gen1_task(f"s26_bk_{i:03d}", "S26_BK_256", ("G1_XOR4", "G1_AND_XOR4", "G1_UNSAT_CYCLE4")[i % 3], random.Random(20261207_12500 + i))
            for i in range(256)
        ],
        "S26_GOV_DEV": _gen_governance_suite("S26_GOV_DEV", 20261207_13001, n_tasks=60),
        "S26_GOV_VAL": _gen_governance_suite("S26_GOV_VAL", 20261207_13501, n_tasks=60),
        # Sequestered Untouched Confirmation Suites (NEVER touched until DEV/VAL gates pass!)
        "S26_CAT_A_CONFIRM_LINEAGES": _build_cat_a_lineages("S26_CAT_A_CONF", 20261207_91001, n_lineages=6),
        "S26_CAT_A_CONFIRM_PROBES": _build_common_probes("S26_PROBE_CONF", 20261207_91501, n_per_kind=2),
        "S26_CAT_B_CONFIRM_SHUFFLED": _build_cat_b_shuffled("S26_CAT_B_CONF", 20261207_92001, n_lineages=6),
        "S26_ECON_CONFIRM_256": _gen_mixed_deployment_stream("S26_ECON_CONF", 20261207_93001, n_tasks=256),
        "S26_GOV_CONFIRM": _gen_governance_suite("S26_GOV_CONF", 20261207_94001, n_tasks=60),
    }
    return suites, {k: s26_manifest_sha256(v) for k, v in suites.items()}


if __name__ == "__main__":
    suites, mans = build_s26_all_suites()
    all_inst = [x for lst in suites.values() for x in lst]
    uniq = len({x.clauses for x in all_inst}) == len(all_inst)
    wit_ok = all(
        verify_cnf_assignment(x.n_vars, x.clauses, x.planted_witness)
        for x in all_inst if x.expected_sat and x.planted_witness is not None
    )
    print(f"Built {len(suites)} S26 manifests | total={len(all_inst)} | all_unique={uniq} | planted_witnesses_valid={wit_ok}")
    for k, sha in mans.items():
        print(f"  {k:32s} (N={len(suites[k]):3d}): {sha}")
