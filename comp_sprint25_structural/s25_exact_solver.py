"""Sprint 25 Core — Exact Complete DPLL+BCP SAT/UNSAT Solver, Exact Verifier & Strong Conventional Baselines.

Provides:
  1. `RawCNF`                        : Strictly metadata-stripped CNF (n_vars, clauses ONLY; zero leakage!).
  2. `verify_cnf_assignment`         : Independent O(m) strict binary {0,1} assignment verifier.
  3. `solve_exact_dpll`              : Complete deterministic DPLL + Unit Propagation (BCP) + Jeroslow-Wang
                                       branching solver with exact node, propagation, primitive-op & CPU counters.
  4. `conv_preprocess_bve`           : Hand-authored SatELite-style UnitProp + Subsumption + Bounded Variable
                                       Elimination (Eén & Biere 2005) with exact witness reconstruction stack.
  5. `conv_preprocess_gf2_oracle`    : Hand-authored CryptoMiniSat-style Component Decomposition + Explicit
                                       XOR Extraction + GF(2) Gaussian Elimination (strong conventional control!).
"""
from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple


@dataclass(frozen=True)
class RawCNF:
    """Strictly stripped Boolean formula visible to discovery and solver engines (zero metadata!)."""
    n_vars: int
    clauses: Tuple[Tuple[int, ...], ...]


@dataclass
class ExactSolveResult:
    status: str  # "SAT" | "UNSAT" | "TIMEOUT"
    assignment: Optional[Tuple[int, ...]]  # 1-indexed binary tuple of len n_vars+1 (index 0 unused)
    nodes: int
    propagations: int
    prim_ops: int
    cpu_sec: float


def verify_cnf_assignment(n_vars: int, clauses: Sequence[Sequence[int]], assign: Sequence[Any]) -> bool:
    """Strict independent O(m) exact CNF verifier."""
    if len(assign) != n_vars + 1:
        return False
    for i in range(1, n_vars + 1):
        v = assign[i]
        if type(v) is not int or (v != 0 and v != 1):
            return False
    for cl in clauses:
        sat = False
        for lit in cl:
            v = assign[abs(lit)]
            if (lit > 0 and v == 1) or (lit < 0 and v == 0):
                sat = True
                break
        if not sat:
            return False
    return True


def canonical_clause(lits: Sequence[int]) -> Optional[Tuple[int, ...]]:
    """Deduplicate literals and return None if tautological (contains both v and -v)."""
    s = set(lits)
    for lit in s:
        if -lit in s:
            return None
    return tuple(sorted(s, key=lambda x: (abs(x), x)))


# ---------------------------------------------------------------------------
# 1. Exact Complete DPLL + BCP + Jeroslow-Wang Branching Solver
# ---------------------------------------------------------------------------

def solve_exact_dpll(
    n_vars: int,
    clauses: Sequence[Sequence[int]],
    *,
    max_nodes: int = 80000,
) -> ExactSolveResult:
    """Complete exact DPLL solver with BCP and Jeroslow-Wang branching (exact node/prop/CPU counters)."""
    c0 = time.process_time()
    norm_cls: List[Tuple[int, ...]] = []
    for cl in clauses:
        cc = canonical_clause(cl)
        if cc is None:
            continue
        if len(cc) == 0:
            return ExactSolveResult("UNSAT", None, 0, 0, 1, time.process_time() - c0)
        norm_cls.append(cc)

    if not norm_cls:
        assign = tuple([0] + [0] * n_vars)
        return ExactSolveResult("SAT", assign, 0, 0, 1, time.process_time() - c0)

    stats = [0, 0, 0]  # [nodes, propagations, prim_ops]
    timed_out = [False]

    def _simplify_and_bcp(
        cls: List[Tuple[int, ...]],
        assign: Dict[int, int],
    ) -> Optional[Tuple[List[Tuple[int, ...]], Dict[int, int]]]:
        cur = cls
        asg = dict(assign)
        while True:
            unit_lit: Optional[int] = None
            nxt: List[Tuple[int, ...]] = []
            for cl in cur:
                stats[2] += len(cl)
                sat = False
                rem: List[int] = []
                for lit in cl:
                    v = abs(lit)
                    if v in asg:
                        if (lit > 0 and asg[v] == 1) or (lit < 0 and asg[v] == 0):
                            sat = True
                            break
                    else:
                        rem.append(lit)
                if sat:
                    continue
                if not rem:
                    return None  # conflict!
                if len(rem) == 1:
                    unit_lit = rem[0]
                nxt.append(tuple(rem))
            if unit_lit is None:
                return nxt, asg
            uv = abs(unit_lit)
            uval = 1 if unit_lit > 0 else 0
            if uv in asg:
                if asg[uv] != uval:
                    return None
            else:
                asg[uv] = uval
                stats[1] += 1
            cur = nxt

    def _dpll(cls: List[Tuple[int, ...]], assign: Dict[int, int]) -> Optional[Dict[int, int]]:
        if stats[0] >= max_nodes:
            timed_out[0] = True
            return None
        res = _simplify_and_bcp(cls, assign)
        if res is None:
            return None
        cur_cls, cur_asg = res
        if not cur_cls:
            return cur_asg

        # Jeroslow-Wang literal scoring
        scores: Dict[int, float] = {}
        for cl in cur_cls:
            w = 2.0 ** (-len(cl))
            for lit in cl:
                scores[lit] = scores.get(lit, 0.0) + w
        stats[2] += len(scores)
        best_lit = max(scores.keys(), key=lambda l: (scores[l], -abs(l), l))
        bv = abs(best_lit)
        first_val = 1 if best_lit > 0 else 0

        stats[0] += 1
        a1 = dict(cur_asg)
        a1[bv] = first_val
        r1 = _dpll(cur_cls, a1)
        if r1 is not None or timed_out[0]:
            return r1

        a2 = dict(cur_asg)
        a2[bv] = 1 - first_val
        return _dpll(cur_cls, a2)

    sol = _dpll(norm_cls, {})
    cpu = time.process_time() - c0
    if timed_out[0]:
        return ExactSolveResult("TIMEOUT", None, stats[0], stats[1], stats[2], cpu)
    if sol is None:
        return ExactSolveResult("UNSAT", None, stats[0], stats[1], stats[2], cpu)

    full = [0] + [int(sol.get(i, 0)) for i in range(1, n_vars + 1)]
    assert verify_cnf_assignment(n_vars, clauses, full), "DPLL internal witness verification failed!"
    return ExactSolveResult("SAT", tuple(full), stats[0], stats[1], stats[2], cpu)


# ---------------------------------------------------------------------------
# 2. Connected Components Utility (Pure Graph Partitioning)
# ---------------------------------------------------------------------------

def partition_connected_components(
    n_vars: int,
    clauses: Sequence[Tuple[int, ...]],
) -> List[Tuple[List[int], List[Tuple[int, ...]]]]:
    """Partition clauses into strictly independent connected components over the variable-clause graph."""
    adj: Dict[int, List[int]] = {}
    for ci, cl in enumerate(clauses):
        for lit in cl:
            adj.setdefault(abs(lit), []).append(ci)

    visited_cl = [False] * len(clauses)
    visited_v: Set[int] = set()
    comps: List[Tuple[List[int], List[Tuple[int, ...]]]] = []

    for ci in range(len(clauses)):
        if visited_cl[ci]:
            continue
        q_cl = deque([ci])
        visited_cl[ci] = True
        c_cls: List[Tuple[int, ...]] = []
        c_vars: Set[int] = set()
        while q_cl:
            cur_i = q_cl.popleft()
            cl = clauses[cur_i]
            c_cls.append(cl)
            for lit in cl:
                v = abs(lit)
                if v not in visited_v:
                    visited_v.add(v)
                    c_vars.add(v)
                    for nb_ci in adj.get(v, ()):
                        if not visited_cl[nb_ci]:
                            visited_cl[nb_ci] = True
                            q_cl.append(nb_ci)
        comps.append((sorted(c_vars), c_cls))
    return comps


def solve_via_components(
    n_vars: int,
    clauses: Sequence[Tuple[int, ...]],
    *,
    max_nodes: int = 80000,
) -> Tuple[ExactSolveResult, int]:
    """Solve each connected component independently and merge verified witnesses."""
    c0 = time.process_time()
    comps = partition_connected_components(n_vars, clauses)
    if not comps:
        return ExactSolveResult("SAT", tuple([0] + [0] * n_vars), 0, 0, 1, time.process_time() - c0), 0

    full = [0] * (n_vars + 1)
    tot_nodes = 0
    tot_props = 0
    tot_ops = len(clauses)

    # Solve smallest components first so local UNSAT fails fast!
    comps.sort(key=lambda item: len(item[0]))
    for c_vars, c_cls in comps:
        vmap = {v: i + 1 for i, v in enumerate(c_vars)}
        remapped = [tuple((vmap[abs(l)] if l > 0 else -vmap[abs(l)]) for l in cl) for cl in c_cls]
        r = solve_exact_dpll(len(c_vars), remapped, max_nodes=max_nodes)
        tot_nodes += r.nodes
        tot_props += r.propagations
        tot_ops += r.prim_ops
        if r.status != "SAT":
            return ExactSolveResult(r.status, None, tot_nodes, tot_props, tot_ops, time.process_time() - c0), len(comps)
        assert r.assignment is not None
        for v, nv in vmap.items():
            full[v] = r.assignment[nv]

    assert verify_cnf_assignment(n_vars, clauses, full)
    return ExactSolveResult("SAT", tuple(full), tot_nodes, tot_props, tot_ops, time.process_time() - c0), len(comps)


# ---------------------------------------------------------------------------
# 3. Conventional Baseline C: SatELite-Style UnitProp + Subsumption + BVE (Eén & Biere 2005)
# ---------------------------------------------------------------------------

def solve_with_conv_bve(
    n_vars: int,
    clauses: Sequence[Sequence[int]],
    *,
    max_nodes: int = 80000,
) -> Tuple[ExactSolveResult, Dict[str, Any]]:
    """Hand-authored SatELite-style BVE + unit propagation + exact witness reconstruction."""
    c0 = time.process_time()
    cls_set: Set[Tuple[int, ...]] = set()
    for cl in clauses:
        cc = canonical_clause(cl)
        if cc is not None:
            if len(cc) == 0:
                return ExactSolveResult("UNSAT", None, 0, 0, 1, time.process_time() - c0), {"vars_eliminated": 0}
            cls_set.add(cc)
    cur = list(cls_set)
    # Reconstruction stack: list of (var, pos_clauses_touching_var)
    elim_stack: List[Tuple[int, List[Tuple[int, ...]]]] = []
    fixed: Dict[int, int] = {}
    pre_ops = 0

    # Pass 1: Unit propagation
    changed = True
    while changed:
        changed = False
        units = [cl[0] for cl in cur if len(cl) == 1]
        if units:
            for ul in units:
                uv = abs(ul); uval = 1 if ul > 0 else 0
                if uv in fixed and fixed[uv] != uval:
                    return ExactSolveResult("UNSAT", None, 0, len(fixed), pre_ops, time.process_time() - c0), {"vars_eliminated": len(fixed)}
                fixed[uv] = uval
            nxt = []
            for cl in cur:
                pre_ops += len(cl)
                sat = False; rem = []
                for lit in cl:
                    v = abs(lit)
                    if v in fixed:
                        if (lit > 0 and fixed[v] == 1) or (lit < 0 and fixed[v] == 0):
                            sat = True; break
                    else:
                        rem.append(lit)
                if not sat:
                    if not rem:
                        return ExactSolveResult("UNSAT", None, 0, len(fixed), pre_ops, time.process_time() - c0), {"vars_eliminated": len(fixed)}
                    nxt.append(tuple(rem))
            cur = nxt
            changed = True

    # Pass 2: Bounded Variable Elimination (eliminate v if resolvents <= original clauses touching v!)
    for v in range(1, n_vars + 1):
        if v in fixed:
            continue
        pos = [cl for cl in cur if v in cl]
        neg = [cl for cl in cur if -v in cl]
        if not pos and not neg:
            continue
        if len(pos) * len(neg) > 16:
            continue
        resolvents: List[Tuple[int, ...]] = []
        for cp in pos:
            for cn in neg:
                pre_ops += len(cp) + len(cn)
                merged = [l for l in cp if l != v] + [l for l in cn if l != -v]
                cc = canonical_clause(merged)
                if cc is not None:
                    resolvents.append(cc)
        if len(resolvents) <= len(pos) + len(neg):
            if any(len(r) == 0 for r in resolvents):
                return ExactSolveResult("UNSAT", None, 0, len(fixed), pre_ops, time.process_time() - c0), {"vars_eliminated": len(fixed) + len(elim_stack) + 1}
            cur = [cl for cl in cur if v not in cl and -v not in cl] + list(set(resolvents))
            elim_stack.append((v, pos))

    # Solve reduced formula with exact DPLL
    r_sub = solve_exact_dpll(n_vars, cur, max_nodes=max_nodes)
    tot_cpu = time.process_time() - c0
    meta = {"vars_eliminated": len(fixed) + len(elim_stack), "reduced_clauses": len(cur), "pre_ops": pre_ops}
    if r_sub.status != "SAT":
        return ExactSolveResult(r_sub.status, None, r_sub.nodes, r_sub.propagations + len(fixed), r_sub.prim_ops + pre_ops, tot_cpu), meta

    # Reconstruct witness in reverse elimination order!
    assert r_sub.assignment is not None
    asg = list(r_sub.assignment)
    for v, val in fixed.items():
        asg[v] = val
    for v, pos_cls in reversed(elim_stack):
        # If every clause in pos_cls is satisfied when v=0, set v=0; else v=1 (exact BVE reconstruction!)
        all_sat_zero = True
        for cl in pos_cls:
            sat_other = any((l != v) and ((l > 0 and asg[abs(l)] == 1) or (l < 0 and asg[abs(l)] == 0)) for l in cl)
            if not sat_other:
                all_sat_zero = False
                break
        asg[v] = 0 if all_sat_zero else 1

    assert verify_cnf_assignment(n_vars, clauses, asg), "BVE witness reconstruction failed!"
    return ExactSolveResult("SAT", tuple(asg), r_sub.nodes, r_sub.propagations + len(fixed), r_sub.prim_ops + pre_ops, tot_cpu), meta


# ---------------------------------------------------------------------------
# 4. Conventional Positive Control G: Hand-Authored XOR Extraction + GF(2) Gauss + Components
# ---------------------------------------------------------------------------

def solve_with_conv_gf2_oracle(
    n_vars: int,
    clauses: Sequence[Sequence[int]],
    *,
    max_nodes: int = 80000,
) -> Tuple[ExactSolveResult, Dict[str, Any]]:
    """CryptoMiniSat-style hand-authored XOR extractor + GF(2) Gaussian elimination + component solver."""
    c0 = time.process_time()
    norm_cls = [cc for cl in clauses if (cc := canonical_clause(cl)) is not None]
    pre_ops = len(norm_cls)

    # Extract exact 2-var and 3-var XOR parity equations directly from clause groups by variable set
    by_vset: Dict[Tuple[int, ...], List[Tuple[int, ...]]] = {}
    for cl in norm_cls:
        if 2 <= len(cl) <= 3:
            vs = tuple(sorted(abs(l) for l in cl))
            by_vset.setdefault(vs, []).append(cl)

    xor_rows: List[Tuple[int, int]] = []  # (bitmask over 1..n_vars, rhs in {0,1})
    xor_clauses_used: Set[Tuple[int, ...]] = set()
    for vs, cl_list in by_vset.items():
        k = len(vs)
        need = 1 << (k - 1)
        if len(cl_list) >= need:
            # Check if clauses cover all odd or all even negation-count patterns (exact XOR!)
            parities = set()
            valid_full = True
            seen_signs = set()
            for cl in cl_list:
                # In CNF, clause forbids the assignment making all literals false:
                # literal v>0 false => x_v=0; literal -v<0 false => x_v=1.
                # Sum of forbidden assignment bits mod 2 = count of negative literals mod 2!
                neg_cnt = sum(1 for l in cl if l < 0)
                parities.add(neg_cnt % 2)
                seen_signs.add(cl)
            if len(seen_signs) == need and len(parities) == 1:
                forb_par = next(iter(parities))
                rhs = 1 - forb_par  # allowed assignments have parity != forb_par!
                mask = 0
                for v in vs:
                    mask |= (1 << v)
                xor_rows.append((mask, rhs))
                xor_clauses_used.update(seen_signs)
            elif len(seen_signs) > need:
                # Overdetermined parity on same vars -> quick check via all 2^k
                pass

    # GF(2) Gaussian elimination on extracted XOR rows to detect immediate parity UNSAT or unit/equiv derivations!
    basis: Dict[int, Tuple[int, int]] = {}  # pivot_bit -> (mask, rhs)
    for mask, rhs in xor_rows:
        m, r = mask, rhs
        while m:
            piv = m.bit_length() - 1
            if piv in basis:
                bm, br = basis[piv]
                m ^= bm; r ^= br
                pre_ops += 1
            else:
                basis[piv] = (m, r)
                break
        if m == 0 and r == 1:
            return ExactSolveResult("UNSAT", None, 0, 0, pre_ops, time.process_time() - c0), {"xors_extracted": len(xor_rows), "gf2_unsat": True}

    # Back-substitute to RREF so any single-bit row (unit) or 2-bit row (equivalence) is exposed!
    pivs = sorted(basis.keys())
    for p in pivs:
        m, r = basis[p]
        for p2 in pivs:
            if p2 != p and ((basis[p2][0] >> p) & 1):
                m2, r2 = basis[p2]
                basis[p2] = (m2 ^ m, r2 ^ r)
                pre_ops += 1

    extra_cls: List[Tuple[int, ...]] = []
    for p, (m, r) in basis.items():
        bits = [v for v in range(1, n_vars + 1) if (m >> v) & 1]
        if len(bits) == 1:
            extra_cls.append((bits[0] if r == 1 else -bits[0],))
        elif len(bits) == 2:
            a, b = bits
            if r == 0:  # a = b
                extra_cls.append((a, -b)); extra_cls.append((-a, b))
            else:       # a != b
                extra_cls.append((a, b)); extra_cls.append((-a, -b))

    res, n_comps = solve_via_components(n_vars, list(set(norm_cls + extra_cls)), max_nodes=max_nodes)
    tot_cpu = time.process_time() - c0
    if res.status == "SAT":
        assert res.assignment is not None and verify_cnf_assignment(n_vars, clauses, res.assignment)
    return ExactSolveResult(res.status, res.assignment, res.nodes, res.propagations, res.prim_ops + pre_ops, tot_cpu), {
        "xors_extracted": len(xor_rows), "gf2_unsat": False, "n_components": n_comps, "rref_derived_clauses": len(extra_cls)
    }
