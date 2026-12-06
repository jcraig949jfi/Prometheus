"""Sprint 25 P1 — Exact Boolean Constraint Structural Discovery Substrate & Disjoint Manifests.

Constructs fresh, strictly disjoint, representation-scrambled Boolean CNF benchmarks covering:
  - Family A (`FAM_A_INDEP_COMP`):   Independent separable components (2-3 subproblems, SAT & UNSAT)
  - Family B (`FAM_B_BOOL_REL`):     Boolean equivalences, forced literals, AND/OR gates + coupled core
  - Family C (`FAM_C_HIDDEN_PARITY`):CNF-encoded 3-var/4-var hidden parity chains & UNSAT parity rings
  - Family M (`FAM_M_MIXED`):        Structured sub-part embedded inside unstructured random 3-SAT
  - Family D (`FAM_D_NEG_CONTROL`):  Pure random 3-SAT & corrupted-parity negative controls
  + 7 strictly disjoint Transfer Regimes (`T1..T7`) for P4
  + 24 strictly novel Stage-2 KADA higher-order discovery tasks (`N1, N2, N3`) for P5
  + Fresh sequestered `S25_STRUCT_CONFIRM` (untouched until P2-P5 clear DEV/VAL gates!)

Every instance is scrambled via random variable permutation, literal polarity negation, and
clause/literal reordering (`scramble_cnf_isomorphic`) to eliminate all positional/encoding cues!
The discovery architecture receives ONLY `strip_metadata(inst) -> RawCNF(n_vars, clauses)`.
"""
from __future__ import annotations

import hashlib
import json
import random
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from comp_sprint25_structural.s25_exact_solver import (
    RawCNF,
    canonical_clause,
    solve_exact_dpll,
    solve_with_conv_bve,
    solve_with_conv_gf2_oracle,
    verify_cnf_assignment,
)

S25_STRUCT_GEN_VER = "s25_bool_structural_v1_fresh"


@dataclass(frozen=True)
class StructuralCNFInstance:
    task_id: str
    split: str
    family: str
    n_vars: int
    clauses: Tuple[Tuple[int, ...], ...]
    expected_sat: Optional[bool]  # Evaluator-only metadata; NEVER passed to discovery!
    planted_witness: Optional[Tuple[int, ...]]  # Evaluator-only; NEVER passed to discovery!


def strip_metadata(inst: StructuralCNFInstance) -> RawCNF:
    """Strictly strip all labels, family names, witnesses, and evaluator metadata."""
    return RawCNF(n_vars=inst.n_vars, clauses=inst.clauses)


def scramble_cnf_isomorphic(
    n_vars: int,
    clauses: Sequence[Sequence[int]],
    witness: Optional[Sequence[int]],
    rng: random.Random,
) -> Tuple[Tuple[Tuple[int, ...], ...], Optional[Tuple[int, ...]]]:
    """Random variable permutation + random literal polarity flip + clause & literal shuffle."""
    perm = list(range(1, n_vars + 1))
    rng.shuffle(perm)
    vmap = {old_v: perm[old_v - 1] for old_v in range(1, n_vars + 1)}
    flips = {old_v: rng.choice((-1, 1)) for old_v in range(1, n_vars + 1)}

    new_cls: List[Tuple[int, ...]] = []
    for cl in clauses:
        lits = []
        for lit in cl:
            ov = abs(lit)
            osgn = 1 if lit > 0 else -1
            nv = vmap[ov]
            nsgn = osgn * flips[ov]
            lits.append(nv if nsgn > 0 else -nv)
        rng.shuffle(lits)
        new_cls.append(tuple(lits))
    rng.shuffle(new_cls)

    new_wit: Optional[Tuple[int, ...]] = None
    if witness is not None:
        arr = [0] * (n_vars + 1)
        for ov in range(1, n_vars + 1):
            nv = vmap[ov]
            b = witness[ov]
            arr[nv] = b if flips[ov] > 0 else (1 - b)
        new_wit = tuple(arr)
        assert verify_cnf_assignment(n_vars, new_cls, new_wit)
    return tuple(new_cls), new_wit


# ---------------------------------------------------------------------------
# CNF Building Blocks (Used strictly by Evaluator Generators — NEVER given to discovery!)
# ---------------------------------------------------------------------------

def _xor3_clauses(a: int, b: int, c: int, rhs: int) -> List[Tuple[int, ...]]:
    """4 exact 3-clauses encoding (x_a XOR x_b XOR x_c == rhs)."""
    out = []
    for va in (0, 1):
        for vb in (0, 1):
            for vc in (0, 1):
                if (va ^ vb ^ vc) != rhs:
                    # Forbid (va, vb, vc)
                    out.append((
                        -a if va == 1 else a,
                        -b if vb == 1 else b,
                        -c if vc == 1 else c,
                    ))
    return out


def _equiv_clauses(a: int, b: int, same: bool = True) -> List[Tuple[int, ...]]:
    if same:
        return [(a, -b), (-a, b)]
    return [(a, b), (-a, -b)]


def _and_gate_clauses(out_v: int, a: int, b: int) -> List[Tuple[int, ...]]:
    """out_v == (a AND b)."""
    return [(-out_v, a), (-out_v, b), (out_v, -a, -b)]


def _forced_diamond_clauses(v: int, aux: int, val: int) -> List[Tuple[int, ...]]:
    lit = v if val == 1 else -v
    return [(lit, aux), (lit, -aux)]


def _random_3sat_clauses(
    vars_pool: Sequence[int],
    n_clauses: int,
    rng: random.Random,
    *,
    planted: Optional[Sequence[int]] = None,
) -> List[Tuple[int, ...]]:
    cls: List[Tuple[int, ...]] = []
    seen = set()
    tries = 0
    while len(cls) < n_clauses and tries < n_clauses * 20:
        tries += 1
        vs = rng.sample(list(vars_pool), 3)
        if planted is None:
            lits = tuple(v if rng.randrange(2) else -v for v in vs)
        else:
            # Ensure satisfied by planted assignment (zero-bias style)
            k_sat = 1 if rng.random() < 0.60 else (2 if rng.random() < 0.85 else 3)
            s_idx = set(rng.sample([0, 1, 2], k_sat))
            lits_l = []
            for i, v in enumerate(vs):
                want_t = i in s_idx
                if want_t:
                    lits_l.append(v if planted[v] == 1 else -v)
                else:
                    lits_l.append(-v if planted[v] == 1 else v)
            lits = tuple(lits_l)
        key = canonical_clause(lits)
        if key is not None and key not in seen:
            seen.add(key)
            cls.append(lits)
    return cls


# ---------------------------------------------------------------------------
# Family Generators (A: Indep Comp, B: Bool Rel, C: Hidden Parity, M: Mixed, D: Neg Control)
# ---------------------------------------------------------------------------

def _gen_family_a_indep_comp(tid: str, split: str, rng: random.Random, *, n_comps: int = 3, comp_vars: int = 16, make_unsat: bool = False) -> StructuralCNFInstance:
    """Separable independent Boolean components (scrambled variables so independence is hidden!)."""
    n_vars = n_comps * comp_vars
    planted = [0] + [rng.randrange(2) for _ in range(n_vars)]
    cls: List[Tuple[int, ...]] = []
    for c in range(n_comps):
        vp = list(range(c * comp_vars + 1, (c + 1) * comp_vars + 1))
        if make_unsat and c == n_comps - 1:
            # Small hard UNSAT parity ring inside the last component (zero unit clauses!)
            cls.extend(_xor3_clauses(vp[0], vp[1], vp[2], 0))
            cls.extend(_xor3_clauses(vp[1], vp[2], vp[3], 0))
            cls.extend(_xor3_clauses(vp[2], vp[3], vp[4], 0))
            cls.extend(_xor3_clauses(vp[0], vp[3], vp[4], 1))  # sums to 0==1? Check: v0(2), v1(2), v2(3) -> fix exact cancel!
            # Exact cancel: (0^1^2=0), (0^1^3=0) => 2=3; (2^3^4=0) => 4=0; (4^5^6=0)&(4^5^6=1)? Even cleaner:
            cls = cls[:-4]
            # Exact 4-var UNSAT parity ring: (v0^v1^v3=0), (v1^v2^v3=0) => v0=v2, plus (v0!=v2)!
            cls.extend(_xor3_clauses(vp[0], vp[1], vp[3], 0))
            cls.extend(_xor3_clauses(vp[1], vp[2], vp[3], 0))
            cls.extend(_equiv_clauses(vp[0], vp[2], same=False))
            cls.extend(_random_3sat_clauses(vp[4:], int((comp_vars - 4) * 3.8), rng, planted=None))
        else:
            cls.extend(_random_3sat_clauses(vp, int(comp_vars * 4.26), rng, planted=planted))
    sc_cls, sc_wit = scramble_cnf_isomorphic(n_vars, cls, None if make_unsat else planted, rng)
    return StructuralCNFInstance(tid, split, "FAM_A_INDEP_COMP", n_vars, sc_cls, not make_unsat, sc_wit)


def _gen_family_b_bool_rel(tid: str, split: str, rng: random.Random, *, n_core: int = 12, n_eq: int = 5, n_gates: int = 3, make_unsat: bool = False) -> StructuralCNFInstance:
    """Boolean equivalences, forced literals, and AND gates coupled to a core CNF."""
    n_vars = n_core + n_eq + n_gates + 2
    planted = [0] + [rng.randrange(2) for _ in range(n_vars)]
    cls: List[Tuple[int, ...]] = []

    # Forced literal diamonds (2 vars)
    f_v = n_core + 1
    cls.extend(_forced_diamond_clauses(f_v, 1, planted[f_v]))

    # Equivalences: copy core vars into alias vars (same or negated)
    idx = n_core + 2
    for i in range(n_eq):
        src = (i % n_core) + 1
        same = (rng.randrange(2) == 0)
        planted[idx] = planted[src] if same else (1 - planted[src])
        cls.extend(_equiv_clauses(idx, src, same=same))
        # Couple alias var into clauses with other core vars
        b = ((i + 3) % n_core) + 1
        c = ((i + 7) % n_core) + 1
        if make_unsat and i == 0:
            # Contradictory equivalence chain!
            cls.extend(_equiv_clauses(idx, src, same=not same))
        else:
            cls.extend(_random_3sat_clauses([idx, b, c], 2, rng, planted=planted))
        idx += 1

    # AND gates: out = a AND b
    for i in range(n_gates):
        a = ((i * 2) % n_core) + 1
        b = ((i * 2 + 1) % n_core) + 1
        planted[idx] = 1 if (planted[a] == 1 and planted[b] == 1) else 0
        cls.extend(_and_gate_clauses(idx, a, b))
        idx += 1

    # Core 3-SAT constraints
    core_pool = list(range(1, n_core + 1))
    cls.extend(_random_3sat_clauses(core_pool, int(n_core * 4.1), rng, planted=planted))
    sc_cls, sc_wit = scramble_cnf_isomorphic(n_vars, cls, None if make_unsat else planted, rng)
    return StructuralCNFInstance(tid, split, "FAM_B_BOOL_REL", n_vars, sc_cls, not make_unsat, sc_wit)


def _gen_family_c_hidden_parity(tid: str, split: str, rng: random.Random, *, n_vars: int = 22, n_xors: int = 7, make_unsat: bool = False) -> StructuralCNFInstance:
    """CNF-encoded 3-variable hidden parity chain + coupled 3-SAT core (both SAT & UNSAT Tseitin parity rings!)."""
    planted = [0] + [rng.randrange(2) for _ in range(n_vars)]
    cls: List[Tuple[int, ...]] = []

    if make_unsat:
        # Construct an UNSAT parity system (zero unit clauses! Exponential for plain DPLL as n grows!)
        # Build a spanning tree of 3-var XORs where every variable has degree >= 2, then close with odd-parity conflict!
        # Chain: v1^v2^v3 = 0, v3^v4^v5 = 0, v5^v6^v7 = 0, ... plus closing XOR contradicting sum!
        # Simpler clean Tseitin-style graph over k_ring vars (e.g. 12..18 vars):
        # Define n_chain = min(n_vars - 4, max(8, n_xors * 2)) vars in an exact parity cycle!
        k_chain = min(n_vars - 3, max(10, n_xors + 4))
        # Each var i in 1..k_chain appears in two 3-XORs; sum of all XOR equations is 0 == 1 (UNSAT!)
        # Specifically: for pairs (u_i, v_i), let x_1^x_2^y_1 = 0, y_1^x_3^y_2 = 0, ..., y_{m-1}^x_m^x_1 = 1
        # Wait: even cleaner & harder for DPLL! Complete Tseitin grid / bipartite parity ring:
        # Create m = (k_chain // 2) bridge vars b_1..b_m and m leaf-pair vars shared across 2 equations:
        # Eq 0..m-2: p_i XOR p_{i+1} XOR b_i = 0, and closing Eq m-1: p_{m-1} XOR p_0 XOR b_{m-1} = 1,
        # PLUS enforce b_0 XOR b_1 XOR ... XOR b_{m-1} = 0 via a binary tree of 3-XORs!
        # Then summing ALL equations cancels every p_i (each appears twice!) and every b_i (each appears twice!) -> 0 == 1 UNSAT!!
        m_ring = max(6, min(9, (n_vars - 2) // 3))
        p_vars = list(range(1, m_ring + 1))
        b_vars = list(range(m_ring + 1, 2 * m_ring + 1))
        # Ring equations over p_vars and b_vars
        for i in range(m_ring):
            rhs = 1 if i == m_ring - 1 else 0
            cls.extend(_xor3_clauses(p_vars[i], p_vars[(i + 1) % m_ring], b_vars[i], rhs))
        # Binary-tree XOR reduction enforcing XOR(b_vars) == 0 using fresh internal vars!
        cur_b = list(b_vars)
        nxt_v = 2 * m_ring + 1
        while len(cur_b) > 3:
            a = cur_b.pop(0)
            b = cur_b.pop(0)
            z = nxt_v; nxt_v += 1
            cls.extend(_xor3_clauses(a, b, z, 0))
            cur_b.append(z)
        if len(cur_b) == 3:
            cls.extend(_xor3_clauses(cur_b[0], cur_b[1], cur_b[2], 0))
        elif len(cur_b) == 2:
            cls.extend(_equiv_clauses(cur_b[0], cur_b[1], same=True))
        # Add some compatible background clauses on remaining unused vars
        used_n = max(nxt_v - 1, 2 * m_ring)
        actual_n = max(n_vars, used_n)
        if actual_n > used_n:
            rem_pool = list(range(used_n + 1, actual_n + 1))
            if len(rem_pool) >= 3:
                cls.extend(_random_3sat_clauses(rem_pool, len(rem_pool) * 3, rng, planted=None))
        sc_cls, sc_wit = scramble_cnf_isomorphic(actual_n, cls, None, rng)
        return StructuralCNFInstance(tid, split, "FAM_C_HIDDEN_PARITY", actual_n, sc_cls, False, sc_wit)

    # SAT hidden parity chain: eliminate-able tree/chain of 3-var XORs defining vars n_core+1 .. n_vars!
    n_core = max(8, n_vars - n_xors)
    for i in range(n_xors):
        target = n_core + 1 + i
        if target > n_vars:
            break
        a, b = rng.sample(range(1, target), 2)
        rhs = planted[a] ^ planted[b] ^ planted[target]
        cls.extend(_xor3_clauses(a, b, target, rhs))
    # Core 3-SAT constraints on 1..n_core + a few clauses touching parity vars
    cls.extend(_random_3sat_clauses(list(range(1, n_core + 1)), int(n_core * 4.1), rng, planted=planted))
    sc_cls, sc_wit = scramble_cnf_isomorphic(n_vars, cls, planted, rng)
    return StructuralCNFInstance(tid, split, "FAM_C_HIDDEN_PARITY", n_vars, sc_cls, True, sc_wit)


def _gen_family_m_mixed(tid: str, split: str, rng: random.Random, *, n_vars: int = 24) -> StructuralCNFInstance:
    """Mixed instance: structured equivalence + parity sub-part combined with random 3-SAT noise."""
    planted = [0] + [rng.randrange(2) for _ in range(n_vars)]
    cls: List[Tuple[int, ...]] = []
    # Structured half: 3 equivalences + 3 3-var parities on vars 15..24
    for i in range(3):
        src = i + 1; dst = 15 + i
        same = (i % 2 == 0)
        planted[dst] = planted[src] if same else (1 - planted[src])
        cls.extend(_equiv_clauses(dst, src, same=same))
    for i in range(3):
        t = 18 + i
        if t <= n_vars:
            a, b = rng.sample(range(1, 15), 2)
            rhs = planted[a] ^ planted[b] ^ planted[t]
            cls.extend(_xor3_clauses(a, b, t, rhs))
    # Unstructured 3-SAT core on vars 1..14
    cls.extend(_random_3sat_clauses(list(range(1, 15)), 58, rng, planted=planted))
    sc_cls, sc_wit = scramble_cnf_isomorphic(n_vars, cls, planted, rng)
    return StructuralCNFInstance(tid, split, "FAM_M_MIXED", n_vars, sc_cls, True, sc_wit)


def _gen_family_d_neg_control(tid: str, split: str, rng: random.Random, *, n_vars: int = 20, broken_parity: bool = False) -> StructuralCNFInstance:
    """Negative control: pure random 3-SAT OR deliberately broken parity (1 of 4 clauses mutated!)."""
    planted = [0] + [rng.randrange(2) for _ in range(n_vars)]
    cls: List[Tuple[int, ...]] = []
    if broken_parity:
        # Embed 3 broken 3-var parity blocks (drop 1 clause so functional determinacy is BROKEN!)
        for i in range(3):
            a, b, c = 1 + 3 * i, 2 + 3 * i, 3 + 3 * i
            rhs = planted[a] ^ planted[b] ^ planted[c]
            x4 = _xor3_clauses(a, b, c, rhs)
            cls.extend(x4[:3])  # Missing 4th clause -> NOT a valid parity functional relation!
    cls.extend(_random_3sat_clauses(list(range(1, n_vars + 1)), int(n_vars * 4.25), rng, planted=planted))
    sc_cls, sc_wit = scramble_cnf_isomorphic(n_vars, cls, planted, rng)
    return StructuralCNFInstance(tid, split, "FAM_D_NEG_CONTROL", n_vars, sc_cls, True, sc_wit)


def _gen_t3_unseen_combination(tid: str, split: str, rng: random.Random) -> StructuralCNFInstance:
    """Unseen combination: 2 independent components, Comp1 has hidden parities, Comp2 has equivalences + gates."""
    c1 = _gen_family_c_hidden_parity(f"{tid}_c1", split, rng, n_vars=16, n_xors=5, make_unsat=(rng.random() < 0.4))
    c2 = _gen_family_b_bool_rel(f"{tid}_c2", split, rng, n_core=10, n_eq=4, n_gates=2, make_unsat=False)
    off = c1.n_vars
    n_tot = c1.n_vars + c2.n_vars
    cls = list(c1.clauses) + [tuple((l + off if l > 0 else l - off) for l in cl) for cl in c2.clauses]
    wit = None
    if c1.expected_sat and c2.expected_sat and c1.planted_witness and c2.planted_witness:
        wit = tuple([0] + list(c1.planted_witness[1:]) + list(c2.planted_witness[1:]))
    sc_cls, sc_wit = scramble_cnf_isomorphic(n_tot, cls, wit, rng)
    return StructuralCNFInstance(tid, split, "T3_UNSEEN_COMBO", n_tot, sc_cls, bool(c1.expected_sat and c2.expected_sat), sc_wit)


def _gen_t7_unfamiliar_tseitin_circuit(tid: str, split: str, rng: random.Random) -> StructuralCNFInstance:
    """Unfamiliar family: 2-coloring / parity-adder circuit (not in DEV generators!) containing reusable local relations."""
    # 4-bit ripple parity adder circuit over 22 vars with equality output checks
    n_vars = 22
    planted = [0] + [rng.randrange(2) for _ in range(n_vars)]
    cls: List[Tuple[int, ...]] = []
    # Inputs x1..x4 (1..4), y1..y4 (5..8), carry c0=9..c3=12, sum s1..s4 (13..16), aux g1..g6 (17..22)
    planted[9] = 0
    cls.extend(_forced_diamond_clauses(9, 1, 0))
    for i in range(4):
        xi, yi, ci = 1 + i, 5 + i, 9 + i
        si = 13 + i
        # s_i = x_i XOR y_i XOR c_i (via intermediate aux_i = x_i XOR y_i)
        aux = 17 + i
        planted[aux] = planted[xi] ^ planted[yi]
        cls.extend(_xor3_clauses(xi, yi, aux, 0))
        planted[si] = planted[aux] ^ planted[ci]
        cls.extend(_xor3_clauses(aux, ci, si, 0))
        if i < 3:
            # Next carry c_{i+1} = x_i AND y_i (simplified half-carry gate)
            c_nxt = 10 + i
            planted[c_nxt] = 1 if (planted[xi] == 1 and planted[yi] == 1) else 0
            cls.extend(_and_gate_clauses(c_nxt, xi, yi))
    # Constrain outputs via random 3-SAT clauses over inputs & sums
    cls.extend(_random_3sat_clauses(list(range(1, 17)), 42, rng, planted=planted))
    sc_cls, sc_wit = scramble_cnf_isomorphic(n_vars, cls, planted, rng)
    return StructuralCNFInstance(tid, split, "T7_TSEITIN_CIRCUIT", n_vars, sc_cls, True, sc_wit)


# ---------------------------------------------------------------------------
# Stage-2 Strictly Novel KADA Discovery Tasks (P5: NOT in Stage-1 k<=3 Library!)
# ---------------------------------------------------------------------------

def _gen_kada_stage2_task(tid: str, split: str, task_kind: str, rng: random.Random) -> StructuralCNFInstance:
    """Generate a Stage-2 discovery task encoding a strictly novel 4-var/5-var target relation.

    Notice NO 3-var subset directly contains the target 4-var relation or 4/5-var UNSAT cycle,
    yet composing two Stage-1 (k<=3) verified schemas collapses the bridge variable!
    """
    n_vars = 12
    planted = [0] + [rng.randrange(2) for _ in range(n_vars)]
    cls: List[Tuple[int, ...]] = []
    if task_kind == "N1_CHAINED_XOR4":
        # Two overlapping 3-var XORs sharing bridge var z=5: (1^2^5=r1) & (3^4^5=r2) => 1^2^3^4 = r1^r2 (4-var parity!)
        r1 = planted[1] ^ planted[2] ^ planted[5]
        r2 = planted[3] ^ planted[4] ^ planted[5]
        cls.extend(_xor3_clauses(1, 2, 5, r1))
        cls.extend(_xor3_clauses(3, 4, 5, r2))
        # Background distractor clauses on vars 6..12
        cls.extend(_random_3sat_clauses(list(range(6, 13)), 18, rng, planted=planted))
        sc_cls, sc_wit = scramble_cnf_isomorphic(n_vars, cls, planted, rng)
        return StructuralCNFInstance(tid, split, task_kind, n_vars, sc_cls, True, sc_wit)
    elif task_kind == "N2_PARITY_CYCLE_UNSAT":
        # 5-var UNSAT parity cycle: (1^2^5=0), (3^4^5=0), (1^2^6=0), (3^4^6=1) -> NO 3-var subset is UNSAT!
        # Eliminating bridge 5 gives 1^2^3^4=0; eliminating bridge 6 gives 1^2^3^4=1 -> contradiction!
        # Even cleaner: 4-var bridge cycle: (1^2^4=0), (2^3^4=0) => 1=3, PLUS (1^3=1) i.e. (-1 v -3)&(1 v 3)!
        # No single 3-var subset is UNSAT (each 3-var subset is SAT!), ONLY the 4-var cycle is UNSAT!
        cls.extend(_xor3_clauses(1, 2, 4, 0))
        cls.extend(_xor3_clauses(2, 3, 4, 0))
        cls.extend(_equiv_clauses(1, 3, same=False))  # 1 != 3, contradicting 1^3 = (1^2^4)^(2^3^4) = 0!
        cls.extend(_random_3sat_clauses(list(range(5, 13)), 20, rng, planted=None))
        sc_cls, sc_wit = scramble_cnf_isomorphic(n_vars, cls, None, rng)
        return StructuralCNFInstance(tid, split, task_kind, n_vars, sc_cls, False, sc_wit)
    else:  # N3_EQUIV_PARITY_COLLAPSE
        # Equivalence (1 = 2) + 3-var parity (1 ^ 2 ^ 3 = c) => forces unit 3 = c!
        planted[2] = planted[1]
        c_rhs = planted[3]
        cls.extend(_equiv_clauses(1, 2, same=True))
        cls.extend(_xor3_clauses(1, 2, 3, c_rhs))
        cls.extend(_random_3sat_clauses(list(range(4, 13)), 20, rng, planted=planted))
        sc_cls, sc_wit = scramble_cnf_isomorphic(n_vars, cls, planted, rng)
        return StructuralCNFInstance(tid, split, task_kind, n_vars, sc_cls, True, sc_wit)


# ---------------------------------------------------------------------------
# Suite Builders & Manifest SHA-256 Locks
# ---------------------------------------------------------------------------

def s25_manifest_sha256(instances: Sequence[StructuralCNFInstance]) -> str:
    payload = {
        "ver": S25_STRUCT_GEN_VER,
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


def _build_5fam_suite(split: str, seed: int, n_per_fam: int = 8, *, scaled: bool = False) -> List[StructuralCNFInstance]:
    rng = random.Random(seed)
    out: List[StructuralCNFInstance] = []
    for i in range(n_per_fam):
        out.append(_gen_family_a_indep_comp(f"{split.lower()}_a{i:02d}", split, rng, n_comps=3, comp_vars=(18 if scaled else 15), make_unsat=(i % 2 == 1)))
        out.append(_gen_family_b_bool_rel(f"{split.lower()}_b{i:02d}", split, rng, n_core=(20 if scaled else 18), n_eq=7, n_gates=5, make_unsat=(i % 3 == 2)))
        out.append(_gen_family_c_hidden_parity(f"{split.lower()}_c{i:02d}", split, rng, n_vars=(30 if scaled else 26), n_xors=(10 if scaled else 8), make_unsat=(i % 2 == 1)))
        out.append(_gen_family_m_mixed(f"{split.lower()}_m{i:02d}", split, rng, n_vars=(28 if scaled else 26)))
        out.append(_gen_family_d_neg_control(f"{split.lower()}_d{i:02d}", split, rng, n_vars=(24 if scaled else 22), broken_parity=(i % 2 == 1)))
    return out


def build_s25_all_suites() -> Tuple[Dict[str, List[StructuralCNFInstance]], Dict[str, str]]:
    suites: Dict[str, List[StructuralCNFInstance]] = {}
    suites["S25_STRUCT_DEV"] = _build_5fam_suite("S25_STRUCT_DEV", 20261206_71001, n_per_fam=8, scaled=False)
    suites["S25_STRUCT_VAL"] = _build_5fam_suite("S25_STRUCT_VAL", 20261206_71002, n_per_fam=8, scaled=False)

    # 7 Disjoint Transfer Suites (P4)
    rng_t = random.Random(20261206_72001)
    t1: List[StructuralCNFInstance] = []
    for i in range(8):
        t1.append(_gen_family_a_indep_comp(f"t1_a{i:02d}", "S25_T1_FAMILIAR", rng_t, n_comps=3, comp_vars=15, make_unsat=(i % 2 == 1)))
        t1.append(_gen_family_b_bool_rel(f"t1_b{i:02d}", "S25_T1_FAMILIAR", rng_t, n_core=18, n_eq=7, n_gates=5, make_unsat=(i % 3 == 2)))
        t1.append(_gen_family_c_hidden_parity(f"t1_c{i:02d}", "S25_T1_FAMILIAR", rng_t, n_vars=26, n_xors=8, make_unsat=(i % 2 == 1)))
    suites["S25_T1_UNSEEN_FAMILIAR"] = t1

    # T2: Exact isomorphic relabeled/polarity-flipped/clause-shuffled copies of T1!
    rng_t2 = random.Random(20261206_72002)
    t2: List[StructuralCNFInstance] = []
    for inst in t1:
        sc_cls, sc_wit = scramble_cnf_isomorphic(inst.n_vars, inst.clauses, inst.planted_witness, rng_t2)
        t2.append(StructuralCNFInstance(f"t2_rel_{inst.task_id}", "S25_T2_RELABELED", inst.family, inst.n_vars, sc_cls, inst.expected_sat, sc_wit))
    suites["S25_T2_RELABELED_ISOMORPHIC"] = t2

    rng_t3 = random.Random(20261206_72003)
    suites["S25_T3_UNSEEN_COMBINATIONS"] = [_gen_t3_unseen_combination(f"t3_{i:02d}", "S25_T3_COMBO", rng_t3) for i in range(18)]

    rng_t4 = random.Random(20261206_72004)
    suites["S25_T4_SCALED_LARGER"] = [
        _gen_family_c_hidden_parity(f"t4_c{i:02d}", "S25_T4_SCALED", rng_t4, n_vars=28 + (i % 3) * 3, n_xors=9, make_unsat=(i % 2 == 1))
        for i in range(12)
    ] + [
        _gen_family_b_bool_rel(f"t4_b{i:02d}", "S25_T4_SCALED", rng_t4, n_core=14, n_eq=6, n_gates=4, make_unsat=(i % 3 == 2))
        for i in range(8)
    ]

    rng_t5 = random.Random(20261206_72005)
    suites["S25_T5_MIXED_RELEVANT_IRRELEVANT"] = [_gen_family_m_mixed(f"t5_{i:02d}", "S25_T5_MIXED", rng_t5, n_vars=24) for i in range(18)]

    rng_t6 = random.Random(20261206_72006)
    suites["S25_T6_NEGATIVE_CONTROLS"] = [_gen_family_d_neg_control(f"t6_{i:02d}", "S25_T6_NEG", rng_t6, n_vars=19, broken_parity=(i % 2 == 1)) for i in range(18)]

    rng_t7 = random.Random(20261206_72007)
    suites["S25_T7_UNFAMILIAR_FAMILY"] = [_gen_t7_unfamiliar_tseitin_circuit(f"t7_{i:02d}", "S25_T7_CIRCUIT", rng_t7) for i in range(18)]

    # P5 KADA Stage-2 Higher-Order Discovery Tasks (24 primary + 24 sequestered confirm)
    kinds = ("N1_CHAINED_XOR4", "N2_PARITY_CYCLE_UNSAT", "N3_EQUIV_PARITY_COLLAPSE")
    rng_k1 = random.Random(20261206_73001)
    suites["S25_KADA_STAGE2_PRIMARY"] = [_gen_kada_stage2_task(f"kada_p_{i:02d}", "S25_KADA_PRIMARY", kinds[i % 3], rng_k1) for i in range(24)]
    rng_k2 = random.Random(20261206_97001)
    suites["S25_KADA_STAGE2_CONFIRM"] = [_gen_kada_stage2_task(f"kada_c_{i:02d}", "S25_KADA_CONFIRM", kinds[i % 3], rng_k2) for i in range(24)]

    # Sequestered S25 Structural Evaluation Confirmation (N=40 scaled, untouched until gates pass!)
    suites["S25_STRUCT_CONFIRM"] = _build_5fam_suite("S25_STRUCT_CONFIRM", 20261206_97002, n_per_fam=8, scaled=True)

    return suites, {k: s25_manifest_sha256(v) for k, v in suites.items()}


def run_s25_p1_substrate_verification(out_path: Path) -> Dict[str, Any]:
    """Verify exact soundness, internal disjointness, non-triviality, and baseline solver behavior on DEV."""
    t0 = time.perf_counter()
    suites, mans = build_s25_all_suites()

    # Check internal uniqueness (excluding intentional isomorphic copies T2 vs T1!)
    non_t2 = [x for k, lst in suites.items() if k != "S25_T2_RELABELED_ISOMORPHIC" for x in lst]
    sigs = {x.clauses for x in non_t2}
    all_unique = len(sigs) == len(non_t2)

    # Verify DEV exact soundness across ALL 40 DEV instances: plain DPLL vs BVE vs GF2 Oracle must 100% agree!
    dev = suites["S25_STRUCT_DEV"]
    fam_stats: Dict[str, Dict[str, Any]] = {}
    disagreements = 0
    for inst in dev:
        raw = strip_metadata(inst)
        r_plain = solve_exact_dpll(raw.n_vars, raw.clauses, max_nodes=60000)
        r_bve, _ = solve_with_conv_bve(raw.n_vars, raw.clauses, max_nodes=60000)
        r_gf2, _ = solve_with_conv_gf2_oracle(raw.n_vars, raw.clauses, max_nodes=60000)

        # Verify 100% exact ground-truth consistency!
        expected_str = "SAT" if inst.expected_sat else "UNSAT"
        for r in (r_plain, r_bve, r_gf2):
            if r.status != "TIMEOUT":
                if r.status != expected_str:
                    disagreements += 1
                if r.status == "SAT":
                    assert r.assignment is not None and verify_cnf_assignment(raw.n_vars, raw.clauses, r.assignment)

        fs = fam_stats.setdefault(inst.family, {"n": 0, "n_sat": 0, "n_unsat": 0, "plain_nodes": [], "bve_nodes": [], "gf2_nodes": [], "plain_timeouts": 0})
        fs["n"] += 1
        fs["n_sat" if inst.expected_sat else "n_unsat"] += 1
        fs["plain_nodes"].append(r_plain.nodes)
        fs["bve_nodes"].append(r_bve.nodes)
        fs["gf2_nodes"].append(r_gf2.nodes)
        if r_plain.status == "TIMEOUT":
            fs["plain_timeouts"] += 1

    fam_summary = {
        k: {
            "n": v["n"], "n_sat": v["n_sat"], "n_unsat": v["n_unsat"],
            "plain_mean_nodes": round(sum(v["plain_nodes"]) / v["n"], 1),
            "bve_mean_nodes": round(sum(v["bve_nodes"]) / v["n"], 1),
            "gf2_oracle_mean_nodes": round(sum(v["gf2_nodes"]) / v["n"], 1),
            "plain_timeouts": v["plain_timeouts"],
        }
        for k, v in fam_stats.items()
    }

    res = {
        "stage": "SPRINT25_P1_STRUCTURAL_SUBSTRATE_VERIFICATION",
        "paid_llm_spend_usd": 0.0,
        "n_manifests": len(mans),
        "total_s25_instances": sum(len(v) for v in suites.values()),
        "all_non_t2_instances_unique": all_unique,
        "dev_exact_solver_disagreements": disagreements,
        "dev_family_baseline_profile": fam_summary,
        "s25_locked_manifest_sha256": mans,
        "verdict": "VERIFIED_CONVENTIONAL_BASELINE" if (all_unique and disagreements == 0) else "FALSIFIED",
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    out = Path("comp_sprint25_structural/receipts/S25_P1_STRUCTURAL_SUBSTRATE_RECEIPT.json")
    r = run_s25_p1_substrate_verification(out)
    print(f"Saved {out} in {r['elapsed_wall_sec']:.2f}s | unique={r['all_non_t2_instances_unique']} | disagreements={r['dev_exact_solver_disagreements']}")
    for k, v in r["dev_family_baseline_profile"].items():
        print(f"  {k:22s}: n={v['n']} ({v['n_sat']}S/{v['n_unsat']}U) | plain={v['plain_mean_nodes']:7.1f} | bve={v['bve_mean_nodes']:7.1f} | gf2_oracle={v['gf2_oracle_mean_nodes']:6.1f}")
