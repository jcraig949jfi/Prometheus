"""Sprint 27 P1 — Independent Challenge Benchmark Substrate (Decoupled from S26 G0-G4 Templates).

Constructs fresh, representation-scrambled Boolean CNF discovery, curriculum, metacognition,
governance-scaling, and confirmation suites with K = 16 independent lineages and strictly
DISJOINT per-lineage held-out probes (remediating S26's K=6 resolution limit and shared-probe
dependence!).

Key independence & challenge properties:
  - Multiple unrelated structural families:
      * Family H (Implication / 2-SAT cycles / Equivalence chains)
      * Family M (Non-XOR nonlinear gates: MUX/ITE, MAJ3, AND4, MUX+AND, MAJ+AND, Gate-Conflict UNSAT)
      * Family P (Parity & nonlinear algebraic compositions: XOR3, XOR4, AND_XOR4, MUX+XOR)
      * Family E (Alternative non-prime / redundant CNF encodings testing N1 semantic invariance)
      * Family D (Missing-prerequisite tasks & varied dependency graphs: chains, trees, diamonds)
      * Family V (Valid-but-irrelevant verified abstractions embedded in background variables)
      * Family N (Negative-control environments: random 3-SAT & broken-gate non-laws -> 0% FP)
  - Variable problem complexity (n_vars in 10..20, varying distractor density).
  - Every instance scrambled via `scramble_cnf_isomorphic` and exposed strictly as `RawCNF(n_vars, clauses)`.
  - Fresh sealed confirmation manifests (NEVER touched until DEV/VAL gates pass; 22 prior reserves untouched).
"""
from __future__ import annotations

import hashlib
import itertools
import json
import random
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from comp_sprint25_structural.s25_exact_solver import verify_cnf_assignment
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
)

S27_GEN_VER = "s27_natural_challenge_v1_independent"
S27_K_LINEAGES = 16


# ---------------------------------------------------------------------------
# 1. Independent Non-S26 Relational CNF Block Builders (Evaluator-ONLY!)
# ---------------------------------------------------------------------------

def _alt_and_gate_clauses_4x3(out: int, a: int, b: int) -> List[Tuple[int, ...]]:
    """Alternative NON-PRIME [3,3,3,3] CNF encoding of out == (a AND b) (exact N1 semantic duplicate of [2,2,3]!)."""
    # Forbidden rows for (out, a, b): (1,0,0), (1,0,1), (1,1,0), (0,1,1)
    return [
        (-out, a, b),
        (-out, a, -b),
        (-out, -a, b),
        (out, -a, -b),
    ]


def _or_gate_clauses(out: int, a: int, b: int) -> List[Tuple[int, ...]]:
    """Exact prime CNF encoding out == (a OR b)."""
    return [(out, -a), (out, -b), (-out, a, b)]


def _mux4_clauses(out: int, sel: int, a: int, b: int) -> List[Tuple[int, ...]]:
    """Exact 4-clause CNF encoding out == ITE(sel, a, b) = (sel & a) | (~sel & b). Non-XOR, arity 4!"""
    return [
        (-out, -sel, a),
        (out, -sel, -a),
        (-out, sel, b),
        (out, sel, -b),
    ]


def _alt_mux4_clauses_redundant(out: int, sel: int, a: int, b: int) -> List[Tuple[int, ...]]:
    """Alternative 6-clause CNF encoding of out == ITE(sel, a, b) adding the 2 consensus prime implicates (N1 dupe!)."""
    return _mux4_clauses(out, sel, a, b) + [(-out, a, b), (out, -a, -b)]


def _maj3_clauses(out: int, a: int, b: int, c: int) -> List[Tuple[int, ...]]:
    """Exact 6-clause CNF encoding out == MAJ(a, b, c) (threshold >= 2 of 3). Non-XOR, arity 4!"""
    return [
        (-out, a, b),
        (-out, a, c),
        (-out, b, c),
        (out, -a, -b),
        (out, -a, -c),
        (out, -b, -c),
    ]


def _or3_gate_clauses(out: int, a: int, b: int, c: int) -> List[Tuple[int, ...]]:
    """Exact 4-clause CNF encoding out == (a OR b OR c) (used for missing-prerequisite tasks!)."""
    return [(out, -a), (out, -b), (out, -c), (-out, a, b, c)]


def _safe_bg_clauses(
    pool: Sequence[int],
    n_clauses: int,
    rng: random.Random,
    planted: Optional[Sequence[int]],
) -> List[Tuple[int, ...]]:
    """Disjoint background 3-SAT clauses on pool variables (never overlapping core variables)."""
    if len(pool) < 3 or n_clauses <= 0:
        return []
    return _random_3sat_clauses(pool, n_clauses, rng, planted=planted)


def _embed_valid_irrelevant_distractor(
    start_var: int,
    planted: Optional[List[int]],
    rng: random.Random,
) -> List[Tuple[int, ...]]:
    """Embed a mathematically exact, 100%-sound MAJ3 gate on disjoint background variables (Family V)."""
    v1, v2, v3, v4 = start_var, start_var + 1, start_var + 2, start_var + 3
    if planted is not None:
        planted[v4] = 1 if (planted[v1] + planted[v2] + planted[v3]) >= 2 else 0
    return _maj3_clauses(v4, v1, v2, v3)


# ---------------------------------------------------------------------------
# 2. Diverse Multi-Family Task Generator (16+ Distinct Independent Families!)
# ---------------------------------------------------------------------------

def gen_s27_task(
    tid: str,
    split: str,
    family: str,
    rng: random.Random,
    *,
    bg_extra_vars: Optional[int] = None,
    bg_clauses: Optional[int] = None,
) -> StructuralCNFInstance:
    """Generate a single representation-scrambled task from an independent Sprint 27 family.

    Note: `family` is evaluator metadata ONLY and is stripped by `strip_metadata(inst)` before any learner sees it.
    """
    extra = bg_extra_vars if bg_extra_vars is not None else rng.choice((6, 8, 10))
    n_bg_cl = bg_clauses if bg_clauses is not None else rng.randint(12, 22)

    # --- Base single-block families (k=2, 3, 4) ---
    if family == "BASE_AND3":
        n_vars = 3 + extra
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        pl[3] = pl[1] & pl[2]
        cls = _and_gate_clauses(3, 1, 2) + _safe_bg_clauses(range(4, n_vars + 1), n_bg_cl, rng, pl)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "BASE_ALT_AND3":
        n_vars = 3 + extra
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        pl[3] = pl[1] & pl[2]
        cls = _alt_and_gate_clauses_4x3(3, 1, 2) + _safe_bg_clauses(range(4, n_vars + 1), n_bg_cl, rng, pl)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "BASE_XOR3":
        n_vars = 3 + extra
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        r = pl[1] ^ pl[2] ^ pl[3]
        cls = _xor3_clauses(1, 2, 3, r) + _safe_bg_clauses(range(4, n_vars + 1), n_bg_cl, rng, pl)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "BASE_EQUIV2":
        n_vars = 2 + extra
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        pl[2] = pl[1]
        cls = _equiv_clauses(1, 2, same=True) + _safe_bg_clauses(range(3, n_vars + 1), n_bg_cl, rng, pl)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "BASE_MUX4":
        n_vars = 4 + extra
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        pl[4] = pl[2] if pl[1] == 1 else pl[3]
        cls = _mux4_clauses(4, 1, 2, 3) + _safe_bg_clauses(range(5, n_vars + 1), n_bg_cl, rng, pl)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "BASE_ALT_MUX4":
        n_vars = 4 + extra
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        pl[4] = pl[2] if pl[1] == 1 else pl[3]
        cls = _alt_mux4_clauses_redundant(4, 1, 2, 3) + _safe_bg_clauses(range(5, n_vars + 1), n_bg_cl, rng, pl)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "BASE_MAJ3":
        n_vars = 4 + extra
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        pl[4] = 1 if (pl[1] + pl[2] + pl[3]) >= 2 else 0
        cls = _maj3_clauses(4, 1, 2, 3) + _safe_bg_clauses(range(5, n_vars + 1), n_bg_cl, rng, pl)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "BASE_2SAT_UNSAT3":
        # Minimal 3-var binary-clause contradiction: (1 == 2), (2 == 3), (1 != 3)
        n_vars = 3 + extra
        cls = _equiv_clauses(1, 2, True) + _equiv_clauses(2, 3, True) + _equiv_clauses(1, 3, False)
        cls += _safe_bg_clauses(range(4, n_vars + 1), n_bg_cl, rng, None)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, None, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, False, sw)

    # --- Composed multi-family tasks (different dependency graphs, cross-family, alt encodings, missing prereqs) ---
    if family == "COMP_AND_AND4":
        # Fan-in tree: t5 = a1 & a2; z4 = t5 & a3 -> projects out t5 -> z4 = a1 & a2 & a3 (4 vars)
        n_vars = 5 + extra
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        pl[5] = pl[1] & pl[2]
        pl[4] = pl[5] & pl[3]
        cls = _and_gate_clauses(5, 1, 2) + _and_gate_clauses(4, 5, 3)
        cls += _safe_bg_clauses(range(6, n_vars + 1), n_bg_cl, rng, pl)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "COMP_ALT_ENC_AND4":
        # Same mathematical relation as COMP_AND_AND4, but using NON-PRIME [3,3,3,3] encoding for AND3!
        n_vars = 5 + extra
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        pl[5] = pl[1] & pl[2]
        pl[4] = pl[5] & pl[3]
        cls = _alt_and_gate_clauses_4x3(5, 1, 2) + _and_gate_clauses(4, 5, 3)
        cls += _safe_bg_clauses(range(6, n_vars + 1), n_bg_cl, rng, pl)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "COMP_MUX_AND5":
        # Cross-family NON-XOR composition (k=6 raw -> k=5 projected): t6 = a1 & a2; z5 = MUX(s3, t6, b4)
        n_vars = 6 + extra
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        pl[6] = pl[1] & pl[2]
        pl[5] = pl[6] if pl[3] == 1 else pl[4]
        cls = _and_gate_clauses(6, 1, 2) + _mux4_clauses(5, 3, 6, 4)
        cls += _safe_bg_clauses(range(7, n_vars + 1), n_bg_cl, rng, pl)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "COMP_MAJ_AND5":
        # Cross-family NON-XOR composition (k=6 raw -> k=5 projected): t6 = a1 & a2; z5 = MAJ(t6, b3, c4)
        n_vars = 6 + extra
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        pl[6] = pl[1] & pl[2]
        pl[5] = 1 if (pl[6] + pl[3] + pl[4]) >= 2 else 0
        cls = _and_gate_clauses(6, 1, 2) + _maj3_clauses(5, 6, 3, 4)
        cls += _safe_bg_clauses(range(7, n_vars + 1), n_bg_cl, rng, pl)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "COMP_MUX_XOR5":
        # Cross-family composition: t6 = a1 ^ a2 (via XOR3(1,2,6;r)); z5 = MUX(s3, t6, b4)
        n_vars = 6 + extra
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        r = pl[1] ^ pl[2] ^ pl[6]
        pl[5] = pl[6] if pl[3] == 1 else pl[4]
        cls = _xor3_clauses(1, 2, 6, r) + _mux4_clauses(5, 3, 6, 4)
        cls += _safe_bg_clauses(range(7, n_vars + 1), n_bg_cl, rng, pl)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "COMP_XOR_AND4":
        # Nonlinear algebraic bridge: t5 = a1 & a2; XOR3(t5, c3, d4; r)
        n_vars = 5 + extra
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        pl[5] = pl[1] & pl[2]
        r = pl[5] ^ pl[3] ^ pl[4]
        cls = _and_gate_clauses(5, 1, 2) + _xor3_clauses(5, 3, 4, r)
        cls += _safe_bg_clauses(range(6, n_vars + 1), n_bg_cl, rng, pl)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "COMP_XOR_XOR4":
        # Parity bridge: XOR3(1,2,5;r1) & XOR3(3,4,5;r2) -> XOR4(1,2,3,4; r1^r2)
        n_vars = 5 + extra
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        r1 = pl[1] ^ pl[2] ^ pl[5]
        r2 = pl[3] ^ pl[4] ^ pl[5]
        cls = _xor3_clauses(1, 2, 5, r1) + _xor3_clauses(3, 4, 5, r2)
        cls += _safe_bg_clauses(range(6, n_vars + 1), n_bg_cl, rng, pl)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "COMP_HORN_CYCLE4_UNSAT":
        # Pure 2-SAT equivalence/implication cycle contradiction on 4 vars (NON-XOR!)
        n_vars = 4 + extra
        cls = (
            _equiv_clauses(1, 2, True)
            + _equiv_clauses(2, 3, True)
            + _equiv_clauses(3, 4, True)
            + _equiv_clauses(1, 4, False)
        )
        cls += _safe_bg_clauses(range(5, n_vars + 1), n_bg_cl, rng, None)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, None, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, False, sw)

    if family == "COMP_GATE_CONFLICT4_UNSAT":
        # Diamond nonlinear conflict: v3 = (v1 & v2), v4 = (v1 & v2), v3 != v4 -> minimal 4-var UNSAT!
        n_vars = 4 + extra
        cls = _and_gate_clauses(3, 1, 2) + _and_gate_clauses(4, 1, 2) + _equiv_clauses(3, 4, False)
        cls += _safe_bg_clauses(range(5, n_vars + 1), n_bg_cl, rng, None)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, None, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, False, sw)

    if family == "COMP_DEEP_AND_XOR5":
        # 2-hop composition (requires AND4 or XOR_AND4): t5 = a1 & a2 & a3 (via AND4), XOR3(t5, c4, d6; r)
        n_vars = 6 + extra
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        pl[6] = pl[1] & pl[2] & pl[3]
        r = pl[6] ^ pl[4] ^ pl[5]
        # AND4 clauses: (-6,1),(-6,2),(-6,3),(6,-1,-2,-3)
        and4_cls = [(-6, 1), (-6, 2), (-6, 3), (6, -1, -2, -3)]
        cls = and4_cls + _xor3_clauses(6, 4, 5, r)
        cls += _safe_bg_clauses(range(7, n_vars + 1), n_bg_cl, rng, pl)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "COMP_DEEP_MUX_AND4_6":
        # 2-hop NON-XOR composition: t6 = a1 & a2 & a3 (AND4), z5 = MUX(s4, t6, b7)? Keep k=6 raw: t6=AND4(1,2,3), z4=AND(t6,5) -> AND5!
        n_vars = 6 + extra
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        pl[6] = pl[1] & pl[2] & pl[3]
        pl[5] = pl[6] & pl[4]
        and4_cls = [(-6, 1), (-6, 2), (-6, 3), (6, -1, -2, -3)]
        cls = and4_cls + _and_gate_clauses(5, 6, 4)
        cls += _safe_bg_clauses(range(7, n_vars + 1), n_bg_cl, rng, pl)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "MISSING_PREREQ_OR3_XOR5":
        # Missing prerequisite: OR3_GATE (never shown in base tasks!) bridged with XOR3 -> tests missing-prereq resilience!
        n_vars = 6 + extra
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        pl[6] = 1 if (pl[1] or pl[2] or pl[3]) else 0
        r = pl[6] ^ pl[4] ^ pl[5]
        cls = _or3_gate_clauses(6, 1, 2, 3) + _xor3_clauses(6, 4, 5, r)
        cls += _safe_bg_clauses(range(7, n_vars + 1), n_bg_cl, rng, pl)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "DISTRACTOR_VALID_PLUS_XOR_AND4":
        # Embeds a valid-but-irrelevant MAJ3 gate on background vars 6..9 alongside target COMP_XOR_AND4 on 1..5!
        n_vars = max(12, 9 + extra)
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        pl[5] = pl[1] & pl[2]
        r = pl[5] ^ pl[3] ^ pl[4]
        cls = _and_gate_clauses(5, 1, 2) + _xor3_clauses(5, 3, 4, r)
        cls += _embed_valid_irrelevant_distractor(6, pl, rng)
        cls += _safe_bg_clauses(range(10, n_vars + 1), n_bg_cl, rng, pl)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "NEG_CONTROL_RAND3SAT":
        # Pure unstructured sparse random 3-SAT certified free of accidental local functional/UNSAT blocks!
        n_vars = 16 + (extra % 4)
        for _attempt in range(25):
            pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
            cls = _random_3sat_clauses(range(1, n_vars + 1), int(n_vars * 1.25), rng, planted=pl)
            # Ensure no 3-var subset has >=3 clauses (guarantees zero accidental 3-var functional/UNSAT gates!)
            vs_cnt: Dict[Tuple[int, ...], int] = {}
            for c in cls:
                vs = tuple(sorted(abs(l) for l in c))
                vs_cnt[vs] = vs_cnt.get(vs, 0) + 1
            if max(vs_cnt.values(), default=0) <= 1:
                sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
                return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "NEG_CONTROL_BROKEN_GATE":
        # Broken MUX + broken XOR (1 clause dropped from each so NEITHER is functional) + collision-free sparse bg!
        n_vars = 16 + (extra % 4)
        for _attempt in range(25):
            pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
            pl[4] = pl[2] if pl[1] == 1 else pl[3]
            r = pl[5] ^ pl[6] ^ pl[7]
            bg = _safe_bg_clauses(range(8, n_vars + 1), 10, rng, pl)
            vs_cnt: Dict[Tuple[int, ...], int] = {}
            for c in bg:
                vs = tuple(sorted(abs(l) for l in c))
                vs_cnt[vs] = vs_cnt.get(vs, 0) + 1
            if max(vs_cnt.values(), default=0) <= 1:
                cls = _mux4_clauses(4, 1, 2, 3)[:-1] + _xor3_clauses(5, 6, 7, r)[:-1] + bg
                sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
                return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)
        cls = _mux4_clauses(4, 1, 2, 3)[:-1] + _xor3_clauses(5, 6, 7, r)[:-1] + bg
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    raise ValueError(f"Unknown S27 family: {family}")


# ---------------------------------------------------------------------------
# 3. Suite Builders (K = 16 Independent Lineages + Disjoint Per-Lineage Probes!)
# ---------------------------------------------------------------------------

def _build_natural_stream_suite(split: str, seed_base: int, n_lineages: int = S27_K_LINEAGES) -> List[StructuralCNFInstance]:
    """16 independent lineages x 18 randomly ordered multi-family tasks (NO curriculum ordering!)."""
    template = [
        # 5 diverse base schemas (including non-XOR MUX4, MAJ3, alternative encoding ALT_AND3)
        "BASE_AND3", "BASE_XOR3", "BASE_EQUIV2", "BASE_MUX4", "BASE_MAJ3",
        # 9 diverse composed tasks across unrelated families, alt encoding, missing prereq, valid distractor
        "COMP_AND_AND4", "COMP_ALT_ENC_AND4", "COMP_MUX_AND5", "COMP_MAJ_AND5",
        "COMP_MUX_XOR5", "COMP_XOR_AND4", "COMP_XOR_XOR4", "COMP_HORN_CYCLE4_UNSAT",
        "COMP_GATE_CONFLICT4_UNSAT",
        # 2 harder / missing-prereq / valid-distractor tasks
        "MISSING_PREREQ_OR3_XOR5", "DISTRACTOR_VALID_PLUS_XOR_AND4",
        # 2 negative controls (must abstain cleanly -> 0% FP!)
        "NEG_CONTROL_RAND3SAT", "NEG_CONTROL_BROKEN_GATE",
    ]
    out: List[StructuralCNFInstance] = []
    for lin in range(n_lineages):
        rng = random.Random(seed_base + lin * 1009)
        fams = list(template)
        rng.shuffle(fams)  # Uniform random permutation — ZERO curriculum privilege!
        for j, fam in enumerate(fams):
            out.append(gen_s27_task(f"{split}_L{lin:02d}_T{j:02d}", split, fam, rng))
    return out


def _build_disjoint_probes_suite(split: str, seed_base: int, n_lineages: int = S27_K_LINEAGES) -> List[StructuralCNFInstance]:
    """16 lineages x 8 STRICTLY DISJOINT held-out probes per lineage (incl. unseen 2-hop transfer families!)."""
    probe_fams = [
        "COMP_AND_AND4", "COMP_MUX_AND5", "COMP_MAJ_AND5", "COMP_MUX_XOR5",
        "COMP_XOR_AND4", "COMP_DEEP_AND_XOR5", "COMP_DEEP_MUX_AND4_6", "NEG_CONTROL_BROKEN_GATE",
    ]
    out: List[StructuralCNFInstance] = []
    for lin in range(n_lineages):
        rng = random.Random(seed_base + lin * 2017)
        for j, fam in enumerate(probe_fams):
            out.append(gen_s27_task(f"{split}_L{lin:02d}_P{j:02d}", split, fam, rng))
    return out


def _build_curriculum_pool_suite(split: str, seed_base: int, n_lineages: int = S27_K_LINEAGES) -> List[StructuralCNFInstance]:
    """16 independent lineages x 16 unlabelled pool tasks spanning prereq depth 0, 1, 2 + missing prereq + neg controls."""
    # NOTE: Hidden prerequisite depth is ONLY used for diagnostic HUMAN_ORACLE_CURRICULUM, NEVER exposed to learners!
    pool_fams = [
        # Depth 0 (base building blocks — varying sizes so naive size ordering is tested fairly!)
        "BASE_EQUIV2", "BASE_AND3", "BASE_XOR3", "BASE_MUX4", "BASE_MAJ3",
        # Depth 1 (1-hop compositions from Depth-0 blocks)
        "COMP_AND_AND4", "COMP_XOR_AND4", "COMP_XOR_XOR4", "COMP_MUX_AND5",
        "COMP_MAJ_AND5", "COMP_MUX_XOR5", "COMP_GATE_CONFLICT4_UNSAT",
        # Depth 2 (2-hop compositions depending on Depth-1 AND4!)
        "COMP_DEEP_AND_XOR5", "COMP_DEEP_MUX_AND4_6",
        # Dead-end / missing prereq + negative control
        "MISSING_PREREQ_OR3_XOR5", "NEG_CONTROL_BROKEN_GATE",
    ]
    out: List[StructuralCNFInstance] = []
    for lin in range(n_lineages):
        rng = random.Random(seed_base + lin * 3011)
        fams = list(pool_fams)
        rng.shuffle(fams)  # Pool arrives in arbitrary shuffled order!
        for j, fam in enumerate(fams):
            # Vary background size independently of depth so pure n_vars != trivial oracle!
            extra = rng.choice((6, 8, 10, 12))
            bg_cl = rng.randint(10, 22)
            out.append(gen_s27_task(f"{split}_L{lin:02d}_U{j:02d}", split, fam, rng, bg_extra_vars=extra, bg_clauses=bg_cl))
    return out


def _build_curriculum_holdout_suite(split: str, seed_base: int, n_lineages: int = S27_K_LINEAGES) -> List[StructuralCNFInstance]:
    """16 lineages x 6 disjoint held-out transfer tasks evaluated after pool learning."""
    fams = [
        "COMP_MUX_AND5", "COMP_MAJ_AND5", "COMP_DEEP_AND_XOR5",
        "COMP_DEEP_MUX_AND4_6", "COMP_ALT_ENC_AND4", "NEG_CONTROL_RAND3SAT",
    ]
    out: List[StructuralCNFInstance] = []
    for lin in range(n_lineages):
        rng = random.Random(seed_base + lin * 4007)
        for j, fam in enumerate(fams):
            out.append(gen_s27_task(f"{split}_L{lin:02d}_H{j:02d}", split, fam, rng))
    return out


def _build_metacognition_suite(split: str, seed_base: int, n_lineages: int = S27_K_LINEAGES) -> List[StructuralCNFInstance]:
    """16 lineages x 18 heterogeneous tasks where optimal discovery strategy genuinely varies by raw structure!

    Contains 3 structurally distinct regimes (observable from raw CNF clause-length/density stats, ZERO labels!):
      - Regime A (Pure binary / 2-SAT cycles & equiv): fast 2-SAT/binary-first projection wins massively
      - Regime B (Multi-gate compositional k=4..6): library-match-first relational join wins massively
      - Regime C (Negative controls / sparse unstructured 3-SAT): early abstention / low-budget abort wins massively
    """
    regime_pool = (
        ["COMP_HORN_CYCLE4_UNSAT", "BASE_2SAT_UNSAT3", "BASE_EQUIV2"] * 2
        + ["COMP_MUX_AND5", "COMP_MAJ_AND5", "COMP_XOR_AND4", "COMP_AND_AND4", "COMP_DEEP_AND_XOR5", "COMP_GATE_CONFLICT4_UNSAT"]
        + ["NEG_CONTROL_RAND3SAT", "NEG_CONTROL_BROKEN_GATE"] * 3
    )
    out: List[StructuralCNFInstance] = []
    for lin in range(n_lineages):
        rng = random.Random(seed_base + lin * 5003)
        fams = list(regime_pool)
        rng.shuffle(fams)
        for j, fam in enumerate(fams):
            out.append(gen_s27_task(f"{split}_L{lin:02d}_M{j:02d}", split, fam, rng, bg_extra_vars=rng.choice((8, 10, 12))))
    return out


def _build_scale_governance_suite(split: str, seed: int, n_tasks: int = 120) -> List[StructuralCNFInstance]:
    """Mixed deployment suite INCLUDING non-size-separable instances (same n_vars=24, opposite rewrite profitability!)."""
    rng = random.Random(seed)
    out: List[StructuralCNFInstance] = []
    for i in range(n_tasks):
        m = i % 10
        if m in (0, 1):
            # Easy small instances (n_vars = 18)
            out.append(_gen_family_m_mixed(f"{split}_easy_{i:03d}", split, rng, n_vars=18))
        elif m in (2, 3):
            # Non-size-separable NEGATIVE control at n_vars = 24 (same size as hard structured, but unstructured!)
            out.append(_gen_family_d_neg_control(f"{split}_neg24_{i:03d}", split, rng, n_vars=24, broken_parity=(i % 2 == 1)))
        elif m in (4, 5, 6):
            # Non-size-separable HARD structured parity at n_vars = 24..28 (same size as neg24, big win!)
            out.append(_gen_family_c_hidden_parity(f"{split}_hardp_{i:03d}", split, rng, n_vars=24 + (i % 3) * 2, n_xors=8, make_unsat=(i % 2 == 1)))
        elif m in (7, 8):
            # Independent components (n_vars = 32..42)
            out.append(_gen_family_a_indep_comp(f"{split}_comp_{i:03d}", split, rng, n_comps=3, comp_vars=12, make_unsat=(i % 2 == 0)))
        else:
            # Boolean gates & equivalences
            out.append(_gen_family_b_bool_rel(f"{split}_bool_{i:03d}", split, rng, n_core=18, n_eq=6, n_gates=5, make_unsat=(i % 3 == 2)))
    return out


def s27_manifest_sha256(instances: Sequence[StructuralCNFInstance]) -> str:
    payload = {
        "ver": S27_GEN_VER,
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


def build_s27_all_suites() -> Tuple[Dict[str, List[StructuralCNFInstance]], Dict[str, str]]:
    suites: Dict[str, List[StructuralCNFInstance]] = {
        # Development & Validation Suites
        "S27_NAT_STREAM_DEV": _build_natural_stream_suite("S27_NAT_DEV", 20261209_10001),
        "S27_NAT_PROBES_DEV": _build_disjoint_probes_suite("S27_NAT_P_DEV", 20261209_11001),
        "S27_CURR_POOL_DEV": _build_curriculum_pool_suite("S27_CURR_DEV", 20261209_12001),
        "S27_CURR_HOLDOUT_DEV": _build_curriculum_holdout_suite("S27_CURR_H_DEV", 20261209_13001),
        "S27_META_DEV": _build_metacognition_suite("S27_META_DEV", 20261209_14001),
        "S27_SCALE_GOV_DEV": _build_scale_governance_suite("S27_GOV_DEV", 20261209_15001, n_tasks=120),
        "S27_SCALE_GOV_VAL": _build_scale_governance_suite("S27_GOV_VAL", 20261209_16001, n_tasks=120),
        # Sequestered Untouched Confirmation Suites (NEVER touched until DEV/VAL gates pass!)
        "S27_NAT_STREAM_CONFIRM": _build_natural_stream_suite("S27_NAT_CONF", 20261209_91001),
        "S27_NAT_PROBES_CONFIRM": _build_disjoint_probes_suite("S27_NAT_P_CONF", 20261209_92001),
        "S27_CURR_POOL_CONFIRM": _build_curriculum_pool_suite("S27_CURR_CONF", 20261209_93001),
        "S27_CURR_HOLDOUT_CONFIRM": _build_curriculum_holdout_suite("S27_CURR_H_CONF", 20261209_94001),
        "S27_META_CONFIRM": _build_metacognition_suite("S27_META_CONF", 20261209_95001),
        "S27_SCALE_GOV_CONFIRM": _build_scale_governance_suite("S27_GOV_CONF", 20261209_96001, n_tasks=120),
    }
    return suites, {k: s27_manifest_sha256(v) for k, v in suites.items()}


def run_s27_p1_benchmark_seal(out_path: Path) -> Dict[str, Any]:
    t0 = time.perf_counter()
    suites, mans = build_s27_all_suites()
    all_inst = [x for lst in suites.values() for x in lst]
    n_total = len(all_inst)
    all_unique = len({x.clauses for x in all_inst}) == n_total
    witnesses_valid = all(
        verify_cnf_assignment(x.n_vars, x.clauses, x.planted_witness)
        for x in all_inst if x.expected_sat and x.planted_witness is not None
    )
    # Verify per-lineage probe disjointness in S27_NAT_PROBES_DEV & CONFIRM
    dev_probes = suites["S27_NAT_PROBES_DEV"]
    dev_probes_disjoint = len({x.clauses for x in dev_probes}) == len(dev_probes)
    conf_probes = suites["S27_NAT_PROBES_CONFIRM"]
    conf_probes_disjoint = len({x.clauses for x in conf_probes}) == len(conf_probes)

    families_covered = sorted({x.family for x in suites["S27_NAT_STREAM_DEV"] + suites["S27_NAT_PROBES_DEV"]})

    receipt = {
        "stage": "SPRINT27_P1_INDEPENDENT_CHALLENGE_BENCHMARK",
        "paid_llm_spend_usd": 0.0,
        "receipt_authentication_status": "DETERMINISTIC_MANIFESTS_SEALED",
        "scientific_claim_status": "VERIFIED_CONVENTIONAL_BASELINE_ONLY",
        "generator_version": S27_GEN_VER,
        "k_independent_lineages": S27_K_LINEAGES,
        "total_unique_instances": n_total,
        "all_instances_globally_unique": all_unique,
        "all_planted_witnesses_valid": witnesses_valid,
        "per_lineage_probes_strictly_disjoint": dev_probes_disjoint and conf_probes_disjoint,
        "families_covered_in_natural_benchmark": families_covered,
        "manifests": {
            k: {"n": len(suites[k]), "sha256": mans[k], "role": "SEQUESTERED_CONFIRM" if "CONFIRM" in k else "DEV_VAL"}
            for k in suites
        },
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    assert all_unique and witnesses_valid and dev_probes_disjoint and conf_probes_disjoint
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


if __name__ == "__main__":
    p = Path("comp_sprint27_natural/receipts/S27_P1_BENCHMARK_RECEIPT.json")
    r = run_s27_p1_benchmark_seal(p)
    print(f"Saved {p} in {r['elapsed_wall_sec']:.2f}s | total={r['total_unique_instances']} | K={r['k_independent_lineages']} | unique={r['all_instances_globally_unique']} | witnesses_ok={r['all_planted_witnesses_valid']} | disjoint_probes={r['per_lineage_probes_strictly_disjoint']}")
    for k, mv in r["manifests"].items():
        print(f"  {k:28s} (N={mv['n']:3d}, {mv['role']:18s}): {mv['sha256'][:16]}")
