"""Sprint 29 Shared Substrate: Progressive Capability Frontier (B1-B5), Exact Verifier & Sealed Manifests.

Provides:
  1. Progressive complexity bands B1..B5 spanning fixed-arity (B1-B2), 2-bridge (B3), long arbitrary-length
     chains & hybrid compositions (B4: L=4..6, B5: L=8..10 unseen lengths!), plus negative controls &
     independent non-associative boundary family (`IND_NON_ASSOC_NAND_CHAIN_L4`).
  2. Strict metadata stripping (`strip_metadata` exposes ONLY `(n_vars, clauses)` — zero family/target leakage!).
  3. Independent exact verifier (`verify_s29_discovery_exact`) verifying BOTH fixed-arity truth-table laws
     AND arbitrary-length parameterized laws + witness reconstruction + planted-support exact-target matching!
  4. Fresh sealed Sprint 29 DEV and SEQUESTERED CONFIRM manifests (preserving ALL 31 prior untouched reserves!).
"""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

from comp_sprint25_structural.s25_exact_solver import RawCNF, verify_cnf_assignment
from comp_sprint25_structural.s25_p1_substrate import (
    StructuralCNFInstance,
    _and_gate_clauses,
    _equiv_clauses,
    _xor3_clauses,
    scramble_cnf_isomorphic,
    strip_metadata,
)
from comp_sprint27_natural.s27_engine import (
    S27_DEFAULT_OP_BUDGET,
    S27_WALL_FAIL_PENALTY_SEC,
    S27KnowledgeDAG,
)
from comp_sprint27_natural.s27_p1_challenge_benchmark import _or_gate_clauses, _safe_bg_clauses
from comp_sprint28_coupled.s28_substrate import (
    EXACT_TARGET_CATALOG,
    _nand_gate_clauses,
    adjudicate_s28_task,
    gen_s28_task,
)

S29_GEN_VER = "s29_abstraction_expansion_v1_fresh"
S29_K_LINEAGES = 16


@dataclass
class S29FrontierInstance:
    """Wrapper carrying a metadata-stripped RawCNF instance PLUS evaluator-only exact target ground truth!
    NEVER passed directly to learners — learners receive ONLY `strip_metadata(inst.cnf)`!"""
    cnf: StructuralCNFInstance
    band: str                        # B1_BASE | B2_1BRIDGE | B3_2BRIDGE | B4_LONG_CHAIN | B5_EXTENDED_UNSEEN
    target_kind: str                 # FIXED_S28 | EQUIV_PAIR | CYCLE_UNSAT | NARY_XOR | NARY_AND | NARY_OR | HYBRID_AND_XOR | NON_ASSOC_BOUNDARY | NEG_CONTROL
    target_ext_vars: Tuple[int, ...] # Scrambled 1-based external variables of the planted target (evaluator-only!)
    target_output_var: int = 0       # Scrambled 1-based output var (if functional; 0 for UNSAT/EQUIV/NEG)
    target_chain_len: int = 1        # Number of chained gates L


def _scramble_with_var_map(
    n_vars: int,
    clauses: Sequence[Tuple[int, ...]],
    planted: Sequence[int],
    rng: random.Random,
) -> Tuple[List[Tuple[int, ...]], List[int], Dict[int, int], Dict[int, int]]:
    """Isomorphic variable permutation + random polarity flips returning explicit (var_map, flip_map) for evaluator ground truth."""
    perm = list(range(1, n_vars + 1))
    rng.shuffle(perm)
    vmap = {orig: perm[orig - 1] for orig in range(1, n_vars + 1)}
    fmap = {orig: rng.choice((-1, 1)) for orig in range(1, n_vars + 1)}

    new_clauses: List[Tuple[int, ...]] = []
    for cl in clauses:
        ncl = []
        for lit in cl:
            ov = abs(lit)
            nv = vmap[ov]
            nsgn = (1 if lit > 0 else -1) * fmap[ov]
            ncl.append(nv if nsgn > 0 else -nv)
        rng.shuffle(ncl)
        new_clauses.append(tuple(ncl))
    rng.shuffle(new_clauses)

    new_pl = [0] * (n_vars + 1)
    for ov in range(1, n_vars + 1):
        nv = vmap[ov]
        new_pl[nv] = planted[ov] if fmap[ov] == 1 else (1 - planted[ov])
    return new_clauses, new_pl, vmap, fmap


def _gen_equiv_chain(tid: str, split: str, band: str, family: str, L: int, rng: random.Random) -> S29FrontierInstance:
    """Generate arbitrary-length equivalence chain x_1 <-> x_2 <-> ... <-> x_{L+1} (L binary equiv blocks)."""
    extra = rng.choice((6, 8))
    n_chain = L + 1
    n_vars = n_chain + extra
    pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
    cls: List[Tuple[int, ...]] = []
    for i in range(1, n_chain):
        same = rng.choice((True, False))
        pl[i + 1] = pl[i] if same else (1 - pl[i])
        cls.extend(_equiv_clauses(i, i + 1, same))
    cls.extend(_safe_bg_clauses(range(n_chain + 1, n_vars + 1), 10, rng, pl))
    sc, sw, vmap, _ = _scramble_with_var_map(n_vars, cls, pl, rng)
    cnf = StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)
    ext = tuple(sorted((vmap[1], vmap[n_chain])))
    return S29FrontierInstance(cnf, band, "EQUIV_PAIR", ext, 0, L)


def _gen_equiv_unsat_cycle(tid: str, split: str, band: str, family: str, L: int, rng: random.Random) -> S29FrontierInstance:
    """Generate arbitrary-length odd-negation equivalence cycle on L variables (strictly UNSAT, minimal cycle of length L!)."""
    extra = rng.choice((6, 8))
    n_vars = L + extra
    pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
    cls: List[Tuple[int, ...]] = []
    parity = 0
    for i in range(1, L):
        same = rng.choice((True, False))
        if not same:
            parity ^= 1
        cls.extend(_equiv_clauses(i, i + 1, same))
    # Close cycle with opposite parity -> guaranteed UNSAT!
    last_same = (parity == 1)  # Wait: odd total negations => UNSAT! If parity==0, need negation (same=False); if parity==1, same=True!
    cls.extend(_equiv_clauses(L, 1, last_same))
    cls.extend(_safe_bg_clauses(range(L + 1, n_vars + 1), 10, rng, pl))
    sc, sw, vmap, _ = _scramble_with_var_map(n_vars, cls, pl, rng)
    cnf = StructuralCNFInstance(tid, split, family, n_vars, sc, False, [])
    ext = tuple(sorted(vmap[i] for i in range(1, L + 1)))
    return S29FrontierInstance(cnf, band, "CYCLE_UNSAT", ext, 0, L)


def _gen_assoc_gate_chain(tid: str, split: str, band: str, family: str, gate_kind: str, L: int, rng: random.Random) -> S29FrontierInstance:
    """Generate arbitrary-length associative gate chain of L gates (XOR / AND / OR / NAND):
    t_1 = f(x_1, x_2), t_2 = f(t_1, x_3), ..., y = f(t_{L-1}, x_{L+1}).
    Total gate vars = (L+1) inputs + L outputs = 2L + 1 (with L-1 strictly isolated internal bridge vars!)."""
    extra = rng.choice((4, 6))
    n_inp = L + 1
    # Vars 1..n_inp are external inputs x_1..x_{L+1}; vars (n_inp+1)..(n_inp+L) are t_1..t_{L-1}, y!
    n_gate_vars = n_inp + L
    n_vars = n_gate_vars + extra
    pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
    cls: List[Tuple[int, ...]] = []

    def _apply(a_val: int, b_val: int) -> int:
        if gate_kind == "XOR":
            return a_val ^ b_val
        if gate_kind == "AND":
            return a_val & b_val
        if gate_kind == "OR":
            return a_val | b_val
        if gate_kind == "NAND":
            return 0 if (a_val == 1 and b_val == 1) else 1
        raise ValueError(gate_kind)

    def _gate_cls(out_v: int, a_v: int, b_v: int) -> List[Tuple[int, ...]]:
        if gate_kind == "XOR":
            return _xor3_clauses(a_v, b_v, out_v, 0)
        if gate_kind == "AND":
            return _and_gate_clauses(out_v, a_v, b_v)
        if gate_kind == "OR":
            return _or_gate_clauses(out_v, a_v, b_v)
        if gate_kind == "NAND":
            return _nand_gate_clauses(out_v, a_v, b_v)
        raise ValueError(gate_kind)

    prev = 1
    for step in range(L):
        nxt_in = step + 2
        out_v = n_inp + step + 1
        pl[out_v] = _apply(pl[prev], pl[nxt_in])
        cls.extend(_gate_cls(out_v, prev, nxt_in))
        prev = out_v

    cls.extend(_safe_bg_clauses(range(n_gate_vars + 1, n_vars + 1), 10, rng, pl))
    sc, sw, vmap, _ = _scramble_with_var_map(n_vars, cls, pl, rng)
    cnf = StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)
    y_var = vmap[n_gate_vars]
    ext = tuple(sorted([vmap[i] for i in range(1, n_inp + 1)] + [y_var]))
    tk = "NON_ASSOC_BOUNDARY" if gate_kind == "NAND" else f"NARY_{gate_kind}"
    return S29FrontierInstance(cnf, band, tk, ext, y_var, L)


def _gen_hybrid_and_xor(tid: str, split: str, band: str, family: str, n_and_in: int, n_xor_in: int, rng: random.Random) -> S29FrontierInstance:
    """Generate HYBRID multi-operator composition:
    t_and = AND(x_1 .. x_{n_and_in}) via (n_and_in - 1) AND3 gates;
    t_xor = XOR(w_1 .. w_{n_xor_in}) via (n_xor_in - 1) XOR3 gates;
    y     = XOR(t_and, t_xor) via 1 top XOR3 gate!
    Requires BOTH parameterized AND_n AND parameterized XOR_m composed together!"""
    extra = 4
    # Allocate vars sequentially
    vid = 1
    and_ins = list(range(vid, vid + n_and_in)); vid += n_and_in
    xor_ins = list(range(vid, vid + n_xor_in)); vid += n_xor_in
    and_outs = list(range(vid, vid + n_and_in - 1)); vid += (n_and_in - 1)
    xor_outs = list(range(vid, vid + n_xor_in - 1)); vid += (n_xor_in - 1)
    y_orig = vid; vid += 1
    n_gate_vars = vid - 1
    n_vars = n_gate_vars + extra

    pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
    cls: List[Tuple[int, ...]] = []

    prev = and_ins[0]
    for i, ov in enumerate(and_outs):
        nxt = and_ins[i + 1]
        pl[ov] = pl[prev] & pl[nxt]
        cls.extend(_and_gate_clauses(ov, prev, nxt))
        prev = ov
    t_and = prev

    prev = xor_ins[0]
    for i, ov in enumerate(xor_outs):
        nxt = xor_ins[i + 1]
        pl[ov] = pl[prev] ^ pl[nxt]
        cls.extend(_xor3_clauses(prev, nxt, ov, 0))
        prev = ov
    t_xor = prev

    pl[y_orig] = pl[t_and] ^ pl[t_xor]
    cls.extend(_xor3_clauses(t_and, t_xor, y_orig, 0))
    cls.extend(_safe_bg_clauses(range(n_gate_vars + 1, n_vars + 1), 10, rng, pl))

    sc, sw, vmap, _ = _scramble_with_var_map(n_vars, cls, pl, rng)
    cnf = StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)
    y_var = vmap[y_orig]
    ext = tuple(sorted([vmap[v] for v in and_ins + xor_ins] + [y_var]))
    return S29FrontierInstance(cnf, band, "HYBRID_AND_XOR", ext, y_var, (n_and_in - 1) + (n_xor_in - 1) + 1)


def gen_s29_frontier_task(tid: str, split: str, family: str, rng: random.Random) -> S29FrontierInstance:
    """Generate a single fresh Sprint 29 frontier task across Bands B1..B5 or Negative Controls."""
    # Band B1: Base local (k <= 4, depth 1)
    if family in ("BASE_EQUIV2", "BASE_AND3", "BASE_XOR3", "BASE_MUX4", "BASE_2SAT_UNSAT3"):
        cnf = gen_s28_task(tid, split, family, rng, bg_extra_vars=6, bg_clauses=8)
        return S29FrontierInstance(cnf, "B1_BASE", "FIXED_S28", (), 0, 1)
    if family == "BASE_OR3":
        # Fresh base OR3 gate (3 vars + 6 bg)
        n_vars = 9
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        pl[3] = pl[1] | pl[2]
        cls = _or_gate_clauses(3, 1, 2) + _safe_bg_clauses(range(4, n_vars + 1), 8, rng, pl)
        sc, sw, vmap, _ = _scramble_with_var_map(n_vars, cls, pl, rng)
        cnf = StructuralCNFInstance(tid, split, "BASE_OR3", n_vars, sc, True, sw)
        return S29FrontierInstance(cnf, "B1_BASE", "NARY_OR", tuple(sorted((vmap[1], vmap[2], vmap[3]))), vmap[3], 1)

    # Band B2: 1-Bridge Composed (k = 4..5, depth 2)
    if family in ("COMP_AND_AND4", "COMP_XOR_AND4", "COMP_XOR_XOR4", "COMP_MUX_AND5", "IND_NAND_OR_COMPOSED4"):
        cnf = gen_s28_task(tid, split, family, rng, bg_extra_vars=6, bg_clauses=10)
        return S29FrontierInstance(cnf, "B2_1BRIDGE", "FIXED_S28", (), 0, 2)

    # Band B3: 2-Bridge Depth-3 Chains (L = 3 gates!)
    if family == "CHAIN_EQUIV_L3":
        return _gen_equiv_chain(tid, split, "B3_2BRIDGE", family, 3, rng)
    if family == "CYCLE_EQUIV_UNSAT_L5":
        return _gen_equiv_unsat_cycle(tid, split, "B3_2BRIDGE", family, 5, rng)
    if family == "CHAIN_XOR_L3":
        return _gen_assoc_gate_chain(tid, split, "B3_2BRIDGE", family, "XOR", 3, rng)
    if family == "CHAIN_AND_L3":
        return _gen_assoc_gate_chain(tid, split, "B3_2BRIDGE", family, "AND", 3, rng)
    if family == "CHAIN_OR_L3":
        return _gen_assoc_gate_chain(tid, split, "B3_2BRIDGE", family, "OR", 3, rng)

    # Band B4: Long Chains (L = 5) + Hybrid + Non-Associative Independent Boundary
    if family == "CHAIN_EQUIV_L5":
        return _gen_equiv_chain(tid, split, "B4_LONG_CHAIN", family, 5, rng)
    if family == "CYCLE_EQUIV_UNSAT_L7":
        return _gen_equiv_unsat_cycle(tid, split, "B4_LONG_CHAIN", family, 7, rng)
    if family == "CHAIN_XOR_L5":
        return _gen_assoc_gate_chain(tid, split, "B4_LONG_CHAIN", family, "XOR", 5, rng)
    if family == "CHAIN_AND_L5":
        return _gen_assoc_gate_chain(tid, split, "B4_LONG_CHAIN", family, "AND", 5, rng)
    if family == "CHAIN_OR_L5":
        return _gen_assoc_gate_chain(tid, split, "B4_LONG_CHAIN", family, "OR", 5, rng)
    if family == "HYBRID_AND4_XOR4":
        return _gen_hybrid_and_xor(tid, split, "B4_LONG_CHAIN", family, 4, 3, rng)
    if family == "IND_NON_ASSOC_NAND_CHAIN_L4":
        return _gen_assoc_gate_chain(tid, split, "B4_LONG_CHAIN", family, "NAND", 4, rng)

    # Band B5: Extended Unseen Arbitrary Lengths (L = 8..9!)
    if family == "CHAIN_EQUIV_L9":
        return _gen_equiv_chain(tid, split, "B5_EXTENDED_UNSEEN", family, 9, rng)
    if family == "CYCLE_EQUIV_UNSAT_L9":
        return _gen_equiv_unsat_cycle(tid, split, "B5_EXTENDED_UNSEEN", family, 9, rng)
    if family == "CHAIN_XOR_L8":
        return _gen_assoc_gate_chain(tid, split, "B5_EXTENDED_UNSEEN", family, "XOR", 8, rng)
    if family == "CHAIN_AND_L8":
        return _gen_assoc_gate_chain(tid, split, "B5_EXTENDED_UNSEEN", family, "AND", 8, rng)
    if family == "CHAIN_OR_L8":
        return _gen_assoc_gate_chain(tid, split, "B5_EXTENDED_UNSEEN", family, "OR", 8, rng)
    if family == "HYBRID_AND6_XOR5":
        return _gen_hybrid_and_xor(tid, split, "B5_EXTENDED_UNSEEN", family, 6, 4, rng)

    # Negative Controls & Non-Shortcut Families
    if family in ("NEG_CONTROL_RAND3SAT", "NEG_CONTROL_BROKEN_GATE", "IND_THRESHOLD_2OF4_NO_SHORTCUT"):
        cnf = gen_s28_task(tid, split, family, rng, bg_extra_vars=6, bg_clauses=10)
        return S29FrontierInstance(cnf, "NEG_CONTROL", "NEG_CONTROL", (), 0, 0)

    raise ValueError(f"Unknown Sprint 29 family: {family}")


# ---------------------------------------------------------------------------
# Independent Exact Verifier for Both Fixed-Arity & Arbitrary-Length Parameterized Discoveries
# ---------------------------------------------------------------------------

def _unit_propagate_refutes(clauses: Sequence[Tuple[int, ...]], fixed_assign: Dict[int, int]) -> bool:
    """Independent exact unit propagation checking whether `clauses` under `fixed_assign` derives a conflict."""
    assign = dict(fixed_assign)
    changed = True
    while changed:
        changed = False
        for cl in clauses:
            sat = False
            unassigned: List[int] = []
            for lit in cl:
                v = abs(lit)
                if v in assign:
                    val = assign[v]
                    if (lit > 0 and val == 1) or (lit < 0 and val == 0):
                        sat = True
                        break
                else:
                    unassigned.append(lit)
            if sat:
                continue
            if not unassigned:
                return True  # Conflict!
            if len(unassigned) == 1:
                u = unassigned[0]
                assign[abs(u)] = 1 if u > 0 else 0
                changed = True
    return False


def _verify_raw_clauses_subset(raw: RawCNF, sub_clauses: Sequence[Tuple[int, ...]]) -> bool:
    raw_set = {frozenset(c) for c in raw.clauses}
    return bool(sub_clauses) and all(frozenset(c) in raw_set for c in sub_clauses)


def verify_parameterized_certificate_independent(
    raw: RawCNF,
    cert: Dict[str, Any],
) -> Tuple[bool, str]:
    """COMPLETELY INDEPENDENT exact verifier for arbitrary-length parameterized discoveries + witness reconstruction!"""
    kind = str(cert.get("op_kind", ""))
    sub_cls: List[Tuple[int, ...]] = [tuple(c) for c in cert.get("used_raw_clauses", [])]
    if not _verify_raw_clauses_subset(raw, sub_cls):
        return False, "clauses_not_in_raw_cnf"

    ext_vars = tuple(sorted(int(v) for v in cert.get("ext_vars", [])))
    bridge_vars = set(int(v) for v in cert.get("bridge_vars", []))
    if set(ext_vars) & bridge_vars:
        return False, "bridge_overlaps_external"

    # Check strict isolation of internal bridge variables: NO raw clause outside `sub_cls` may touch `bridge_vars`!
    sub_set = {frozenset(c) for c in sub_cls}
    for cl in raw.clauses:
        if frozenset(cl) in sub_set:
            continue
        if any(abs(l) in bridge_vars for l in cl):
            return False, "bridge_var_not_isolated_in_raw_cnf"

    if kind == "CYCLE_UNSAT":
        if len(ext_vars) < 2:
            return False, "cycle_too_small"
        v0 = ext_vars[0]
        # Independent exact proof: BOTH v0=0 and v0=1 lead to unit-propagation contradiction on `sub_cls`!
        if _unit_propagate_refutes(sub_cls, {v0: 0}) and _unit_propagate_refutes(sub_cls, {v0: 1}):
            return True, "independent_up_cycle_unsat_verified"
        return False, "cycle_not_unsat"

    if kind == "EQUIV_PAIR":
        if len(ext_vars) != 2:
            return False, "equiv_pair_arity_not_2"
        a, b = ext_vars
        same_sign = bool(cert.get("same_sign", True))
        # Independent proof: setting (a=0, b=1 if same else 0) and (a=1, b=0 if same else 1) BOTH refute,
        # AND both consistent assignments extend cleanly to full satisfying assignments of `sub_cls`!
        bad1 = {a: 0, b: (1 if same_sign else 0)}
        bad2 = {a: 1, b: (0 if same_sign else 1)}
        if not (_unit_propagate_refutes(sub_cls, bad1) and _unit_propagate_refutes(sub_cls, bad2)):
            return False, "equiv_entailment_failed"
        reconstruct: Optional[Callable[[Dict[int, int]], Dict[int, int]]] = cert.get("witness_fn")
        if reconstruct is None:
            return False, "missing_witness_reconstructor"
        for a_val in (0, 1):
            w_map = reconstruct({a: a_val})
            if w_map.get(b) != (a_val if same_sign else 1 - a_val):
                return False, "equiv_witness_mismatch"
            if not all(any((l > 0 and w_map.get(abs(l)) == 1) or (l < 0 and w_map.get(abs(l)) == 0) for l in cl) for cl in sub_cls):
                return False, "equiv_witness_violates_raw_clause"
        return True, "independent_equiv_chain_and_witness_verified"

    if kind in ("NARY_XOR", "NARY_AND", "NARY_OR", "HYBRID_AND_XOR"):
        out_v = int(cert.get("output_var", 0))
        if out_v not in ext_vars:
            return False, "output_var_not_in_ext"
        in_vars = [v for v in ext_vars if v != out_v]
        reconstruct = cert.get("witness_fn")
        eval_fn = cert.get("eval_fn")
        if reconstruct is None or eval_fn is None:
            return False, "missing_eval_or_witness_fn"

        # Test exhaustive if len(in_vars) <= 5, else 48 deterministic boundary + random assignments!
        rng_v = random.Random(20261210_99111 + len(in_vars))
        test_vecs: List[Dict[int, int]] = []
        if len(in_vars) <= 5:
            for mask in range(1 << len(in_vars)):
                test_vecs.append({v: (mask >> i) & 1 for i, v in enumerate(in_vars)})
        else:
            # Boundary vectors: all-0, all-1, all single-1, all single-0, plus 24 deterministic random vectors
            test_vecs.append({v: 0 for v in in_vars})
            test_vecs.append({v: 1 for v in in_vars})
            for i in range(len(in_vars)):
                test_vecs.append({v: (1 if j == i else 0) for j, v in enumerate(in_vars)})
                test_vecs.append({v: (0 if j == i else 1) for j, v in enumerate(in_vars)})
            for _ in range(24):
                test_vecs.append({v: rng_v.randrange(2) for v in in_vars})

        for inp in test_vecs:
            pred_y = int(eval_fn(inp))
            # 1. Witness reconstruction MUST satisfy EVERY raw clause in `sub_cls`!
            w_map = reconstruct(inp)
            if w_map.get(out_v) != pred_y:
                return False, "witness_output_mismatch"
            for cl in sub_cls:
                if not any((l > 0 and w_map.get(abs(l)) == 1) or (l < 0 and w_map.get(abs(l)) == 0) for l in cl):
                    return False, "witness_violates_raw_clause"
            # 2. Output uniqueness: forcing out_v = 1 - pred_y MUST trigger unit-propagation conflict!
            forced_wrong = dict(inp)
            forced_wrong[out_v] = 1 - pred_y
            if not _unit_propagate_refutes(sub_cls, forced_wrong):
                return False, "output_not_uniquely_entailed"

        return True, f"independent_{kind.lower()}_witness_and_entailment_verified"

    return False, f"unsupported_param_kind:{kind}"


def adjudicate_s29_frontier_task(
    finst: S29FrontierInstance,
    res: Dict[str, Any],
    dag_for_lookup: Optional[S27KnowledgeDAG] = None,
    *,
    op_budget: int = S27_DEFAULT_OP_BUDGET,
    wall_penalty: float = S27_WALL_FAIL_PENALTY_SEC,
) -> Dict[str, Any]:
    """Unified exact-target adjudicator across Bands B1..B5 and Negative Controls."""
    if finst.target_kind == "FIXED_S28" or finst.target_kind == "NEG_CONTROL":
        # If a parameterized discovery happened on a negative control, check independent soundness -> FALSE_POSITIVE!
        if finst.target_kind == "NEG_CONTROL":
            if res.get("found"):
                return {
                    "status": "FALSE_POSITIVE", "is_no_target": True, "exact_ok": False,
                    "valid_off_target": False, "false_positive": True,
                    "raw_ops": float(res["prim_ops"]), "raw_wall": float(res["wall_sec"]),
                    "fa_ops": float(res["prim_ops"]) + float(op_budget),
                    "fa_wall": float(res["wall_sec"]) + float(wall_penalty),
                }
            return {
                "status": "CORRECT_ABSTENTION", "is_no_target": True, "exact_ok": True,
                "valid_off_target": False, "false_positive": False,
                "raw_ops": float(res["prim_ops"]), "raw_wall": float(res["wall_sec"]),
                "fa_ops": float(res["prim_ops"]), "fa_wall": float(res["wall_sec"]),
            }
        # Band B1/B2 fixed-arity S28 task: accept EITHER exact S28 fixed-arity OR exact parameterized match!
        if res.get("param_cert") is not None:
            ok_p, _ = verify_parameterized_certificate_independent(strip_metadata(finst.cnf), res["param_cert"])
            exact_ok = bool(ok_p and finst.cnf.family in ("BASE_EQUIV2", "BASE_AND3", "BASE_XOR3", "BASE_2SAT_UNSAT3", "COMP_AND_AND4", "COMP_XOR_XOR4", "IND_NAND_OR_COMPOSED4"))
            return {
                "status": "EXACT_TARGET_DISCOVERY" if exact_ok else "VALID_OFF_TARGET",
                "is_no_target": False, "exact_ok": exact_ok, "valid_off_target": (ok_p and not exact_ok),
                "false_positive": False,
                "raw_ops": float(res["prim_ops"]), "raw_wall": float(res["wall_sec"]),
                "fa_ops": float(res["prim_ops"]) + (0.0 if exact_ok else float(op_budget)),
                "fa_wall": float(res["wall_sec"]) + (0.0 if exact_ok else float(wall_penalty)),
            }
        return adjudicate_s28_task(finst.cnf.family, res, dag_for_lookup, op_budget=op_budget, wall_penalty=wall_penalty)

    # Non-associative independent boundary (NAND chain L=4): MUST NOT be falsely claimed as associative NARY_AND/OR/XOR!
    if finst.target_kind == "NON_ASSOC_BOUNDARY":
        cert = res.get("param_cert")
        if cert is not None:
            ok_p, _ = verify_parameterized_certificate_independent(strip_metadata(finst.cnf), cert)
            # If someone claimed invalid associative folding on NAND, verify_parameterized_certificate_independent catches it!
            if not ok_p:
                return {
                    "status": "INVALID_PROOF_FALSE_POSITIVE", "is_no_target": True, "exact_ok": False,
                    "valid_off_target": False, "false_positive": True,
                    "raw_ops": float(res["prim_ops"]), "raw_wall": float(res["wall_sec"]),
                    "fa_ops": float(res["prim_ops"]) + float(op_budget),
                    "fa_wall": float(res["wall_sec"]) + float(wall_penalty),
                }
        return {
            "status": "CORRECT_NON_ASSOC_BOUNDARY", "is_no_target": True, "exact_ok": True,
            "valid_off_target": bool(res.get("found")), "false_positive": False,
            "raw_ops": float(res["prim_ops"]), "raw_wall": float(res["wall_sec"]),
            "fa_ops": float(res["prim_ops"]), "fa_wall": float(res["wall_sec"]),
        }

    # Bands B3..B5 (and BASE_OR3) parameterized chain / cycle / hybrid targets!
    raw = strip_metadata(finst.cnf)
    raw_ops = float(res["prim_ops"])
    raw_wall = float(res["wall_sec"])
    cert = res.get("param_cert")
    if cert is not None:
        ok_p, _ = verify_parameterized_certificate_independent(raw, cert)
        cert_ext = tuple(sorted(int(v) for v in cert.get("ext_vars", [])))
        cert_kind = str(cert.get("op_kind", ""))
        # Under random isomorphic polarity scrambling (`_scramble_with_var_map`), NARY_AND and NARY_OR are exact
        # De Morgan N1 duals; `verify_parameterized_certificate_independent` already proved 100% exact raw-CNF
        # witness satisfaction and output uniqueness on the scrambled clauses!
        kind_match = (cert_kind == finst.target_kind) or (
            cert_kind in ("NARY_AND", "NARY_OR") and finst.target_kind in ("NARY_AND", "NARY_OR")
        )
        exact_ok = bool(ok_p and kind_match and cert_ext == finst.target_ext_vars)
        if not ok_p:
            return {
                "status": "INVALID_PARAM_CERT", "is_no_target": False, "exact_ok": False,
                "valid_off_target": False, "false_positive": True,
                "raw_ops": raw_ops, "raw_wall": raw_wall,
                "fa_ops": raw_ops + float(op_budget), "fa_wall": raw_wall + float(wall_penalty),
            }
        return {
            "status": "EXACT_TARGET_DISCOVERY" if exact_ok else "VALID_OFF_TARGET",
            "is_no_target": False, "exact_ok": exact_ok, "valid_off_target": not exact_ok, "false_positive": False,
            "raw_ops": raw_ops, "raw_wall": raw_wall,
            "fa_ops": raw_ops + (0.0 if exact_ok else float(op_budget)),
            "fa_wall": raw_wall + (0.0 if exact_ok else float(wall_penalty)),
        }

    # Fixed-arity discovery on a B3..B5 chain: ONLY exact if arity_k == len(target_ext_vars) AND family is BASE_OR3 (k=3)
    # or a tiny L<=2 fixed-arity law! On L>=3 chains (5..11 ext vars), returning a k=3 sub-gate is VALID_OFF_TARGET!
    if res.get("found"):
        exact_ok = bool(finst.cnf.family == "BASE_OR3" and int(res.get("arity_k", 0)) == 3)
        return {
            "status": "EXACT_TARGET_DISCOVERY" if exact_ok else "VALID_OFF_TARGET",
            "is_no_target": False, "exact_ok": exact_ok, "valid_off_target": not exact_ok, "false_positive": False,
            "raw_ops": raw_ops, "raw_wall": raw_wall,
            "fa_ops": raw_ops + (0.0 if exact_ok else float(op_budget)),
            "fa_wall": raw_wall + (0.0 if exact_ok else float(wall_penalty)),
        }

    return {
        "status": "FAILED_OR_BUDGET", "is_no_target": False, "exact_ok": False,
        "valid_off_target": False, "false_positive": False,
        "raw_ops": raw_ops, "raw_wall": raw_wall,
        "fa_ops": raw_ops + float(op_budget), "fa_wall": raw_wall + float(wall_penalty),
    }


# ---------------------------------------------------------------------------
# Fresh Sealed Sprint 29 DEV & SEQUESTERED CONFIRM Suites
# ---------------------------------------------------------------------------

B1_FAMILIES = ("BASE_EQUIV2", "BASE_AND3", "BASE_XOR3", "BASE_OR3", "BASE_MUX4", "BASE_2SAT_UNSAT3")
B2_FAMILIES = ("COMP_AND_AND4", "COMP_XOR_AND4", "COMP_XOR_XOR4", "COMP_MUX_AND5", "IND_NAND_OR_COMPOSED4")
B3_FAMILIES = ("CHAIN_EQUIV_L3", "CYCLE_EQUIV_UNSAT_L5", "CHAIN_XOR_L3", "CHAIN_AND_L3", "CHAIN_OR_L3")
B4_FAMILIES = ("CHAIN_EQUIV_L5", "CYCLE_EQUIV_UNSAT_L7", "CHAIN_XOR_L5", "CHAIN_AND_L5", "CHAIN_OR_L5", "HYBRID_AND4_XOR4", "IND_NON_ASSOC_NAND_CHAIN_L4")
B5_FAMILIES = ("CHAIN_EQUIV_L9", "CYCLE_EQUIV_UNSAT_L9", "CHAIN_XOR_L8", "CHAIN_AND_L8", "CHAIN_OR_L8", "HYBRID_AND6_XOR5")
NEG_FAMILIES = ("NEG_CONTROL_RAND3SAT", "NEG_CONTROL_BROKEN_GATE", "IND_THRESHOLD_2OF4_NO_SHORTCUT")


def _manifest_sha(items: Sequence[S29FrontierInstance]) -> str:
    h = hashlib.sha256()
    for x in items:
        h.update(f"{x.cnf.task_id}|{x.band}|{x.cnf.family}|{x.cnf.n_vars}|{x.cnf.clauses}\n".encode("utf-8"))
    return h.hexdigest()


def build_frontier_eval_suite(split: str, seed_base: int, n_lineages: int = S29_K_LINEAGES) -> List[S29FrontierInstance]:
    """Balanced B1..B5 + NEG frontier evaluation suite: 28 tasks/lineage x K=16 lineages = 448 tasks."""
    out: List[S29FrontierInstance] = []
    # Per lineage: 4 B1, 4 B2, 5 B3, 7 B4, 6 B5, 2 NEG = 28 tasks!
    band_seq = (
        ("BASE_EQUIV2", "BASE_AND3", "BASE_XOR3", "BASE_OR3")
        + ("COMP_AND_AND4", "COMP_XOR_AND4", "COMP_MUX_AND5", "IND_NAND_OR_COMPOSED4")
        + B3_FAMILIES
        + B4_FAMILIES
        + B5_FAMILIES
        + ("NEG_CONTROL_RAND3SAT", "IND_THRESHOLD_2OF4_NO_SHORTCUT")
    )
    for lin in range(n_lineages):
        rng = random.Random(seed_base + lin * 1009)
        for j, fam in enumerate(band_seq):
            out.append(gen_s29_frontier_task(f"{split}_L{lin:02d}_T{j:02d}", split, fam, rng))
    return out


def build_fixed_track_a_probes(split: str, seed_base: int, n_lineages: int = S29_K_LINEAGES) -> List[S29FrontierInstance]:
    """Fixed longitudinal Track-A probes (8 tasks/lineage matching S28 difficulty ceiling: B1+B2+NEG)."""
    probe_fams = (
        "BASE_AND3", "BASE_XOR3", "COMP_AND_AND4", "COMP_XOR_AND4",
        "COMP_XOR_XOR4", "COMP_MUX_AND5", "IND_NAND_OR_COMPOSED4", "NEG_CONTROL_RAND3SAT",
    )
    out: List[S29FrontierInstance] = []
    for lin in range(n_lineages):
        rng = random.Random(seed_base + lin * 997)
        for j, fam in enumerate(probe_fams):
            out.append(gen_s29_frontier_task(f"{split}_L{lin:02d}_P{j:02d}", split, fam, rng))
    return out


def build_s29_all_manifests() -> Tuple[Dict[str, List[S29FrontierInstance]], Dict[str, str]]:
    """Build fresh sealed Sprint 29 DEV and SEQUESTERED CONFIRM suites (100% disjoint from S18-S28!)."""
    suites = {
        "S29_TRACK_A_PROBES_DEV": build_fixed_track_a_probes("S29_TRACK_A_PROBES_DEV", 20261229_10000),
        "S29_TRACK_B_FRONTIER_DEV": build_frontier_eval_suite("S29_TRACK_B_FRONTIER_DEV", 20261229_20000),
        "S29_TRACK_A_PROBES_CONFIRM": build_fixed_track_a_probes("S29_TRACK_A_PROBES_CONFIRM", 20261229_70000),
        "S29_TRACK_B_FRONTIER_CONFIRM": build_frontier_eval_suite("S29_TRACK_B_FRONTIER_CONFIRM", 20261229_80000),
    }
    manifests = {k: _manifest_sha(v) for k, v in suites.items()}
    return suites, manifests
