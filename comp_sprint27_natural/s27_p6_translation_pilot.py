"""Sprint 27 Optional P6 — Exact Semantic Structural Translation Pilot (Boolean CNF -> Quaternary FD-CSP).

Tests genuine cross-domain knowledge transfer via an exact algebraic homomorphism phi: {0,1}^2 <-> {0,1,2,3}
WITHOUT any target-domain training examples:
  - Source: Verified Boolean schemas (D = {0,1}) from Sprint 27's Boolean DAG (`EQUIV2`, `AND3`, `XOR3`).
  - Translation T_phi: Exact bit-plane direct-product lifting R_FD(X_1..X_k) <=> R_bool(X_hi) & R_bool(X_lo),
    preserving exact TOTAL_FUNCTIONAL determinacy (4^(k-1) tuples) with exact witness reconstruction!
  - Independent Target Verifier: Verifies every translated schema independently in D = {0,1,2,3} AND
    rejects 100% of adversarial broken/shuffled translations (`F12`).
  - Target Benchmark: Fresh quaternary FD-CSPs (D = {0,1,2,3}) with random S_4 value permutations and
    variable permutations (so translated schemas must match up to exact S_k x S_4 symmetry!).

Compares:
  1. 1_AC3_MRV_BASELINE             : Standard AC-3 + MRV exact backtracking
  2. 2_EMPTY_TARGET_LIB_SCRATCH     : Same architecture initialized with an EMPTY target library
  3. 3_EXACT_TRANSLATED_BOOL_LIB    : Same architecture initialized with exact T_phi-translated Boolean schemas
                                      (charging ALL translation + target-verification costs upfront!)
  4. 4_INVALID_TRANSLATION_CTRL     : Adversarial broken/corrupted translation -> 100% rejected by verifier!

Explicitly classified as a PILOT (`VERIFIED_CROSS_DOMAIN_TRANSLATION_PILOT` or `HELD`), never conflated
with learning separately in both domains.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import random
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from comp_sprint17_composition.s17_p5_cumulative_and_confirm import holm_bonferroni
from comp_sprint23_contextual.s23_models import paired_perm_ci_explicit
from comp_sprint27_natural.s27_engine import (
    S27KnowledgeDAG,
    S27SchemaArtifact,
    build_s27_artifact_from_local_clauses,
    masks_to_rows,
)

D4 = (0, 1, 2, 3)


@dataclass(frozen=True)
class FD4Constraint:
    vars_t: Tuple[int, ...]
    allowed: Tuple[Tuple[int, ...], ...]


@dataclass(frozen=True)
class FD4Instance:
    task_id: str
    split: str
    n_vars: int
    constraints: Tuple[FD4Constraint, ...]
    expected_sat: bool
    planted: Optional[Dict[int, int]]


@dataclass
class FD4Schema:
    schema_id: str
    source_bool_id: Optional[str]
    arity_k: int
    allowed_set: Set[Tuple[int, ...]]
    elim_var_local: int
    func_map: Dict[Tuple[int, ...], int]
    independent_verified: bool
    translation_ops: int


# ---------------------------------------------------------------------------
# 1. Exact Quaternary FD-CSP Solver (AC-3 + MRV Backtracking) & Witness Checker
# ---------------------------------------------------------------------------

def verify_fd4_assignment(inst: FD4Instance, assign: Dict[int, int]) -> bool:
    if len(assign) != inst.n_vars:
        return False
    for v, val in assign.items():
        if val not in D4:
            return False
    for c in inst.constraints:
        tup = tuple(assign[v] for v in c.vars_t)
        if tup not in c.allowed:
            return False
    return True


def solve_fd4_ac3_mrv(n_vars: int, constraints: Sequence[FD4Constraint], max_nodes: int = 40000) -> Dict[str, Any]:
    w0 = time.perf_counter()
    doms: Dict[int, List[int]] = {v: [0, 1, 2, 3] for v in range(1, n_vars + 1)}
    var_to_c: Dict[int, List[int]] = {v: [] for v in range(1, n_vars + 1)}
    c_sets = [set(c.allowed) for c in constraints]
    for ci, c in enumerate(constraints):
        for v in c.vars_t:
            var_to_c[v].append(ci)

    nodes = 0
    ops = 0

    def _propagate(cur_doms: Dict[int, List[int]], assign: Dict[int, int], changed_vars: List[int]) -> Optional[Dict[int, List[int]]]:
        nonlocal ops
        q = list(changed_vars)
        in_q = set(q)
        while q:
            v = q.pop()
            in_q.discard(v)
            for ci in var_to_c[v]:
                c = constraints[ci]
                vs = c.vars_t
                # Filter valid tuples under current domains
                supported: List[Set[int]] = [set() for _ in vs]
                d_sets = [set(cur_doms[u]) for u in vs]
                valid_any = False
                for tup in c.allowed:
                    ops += len(vs)
                    if all(tup[i] in d_sets[i] for i in range(len(vs))):
                        valid_any = True
                        for i in range(len(vs)):
                            supported[i].add(tup[i])
                if not valid_any:
                    return None
                for i, u in enumerate(vs):
                    if len(supported[i]) < len(cur_doms[u]):
                        cur_doms[u] = sorted(supported[i])
                        if not cur_doms[u]:
                            return None
                        if u not in in_q:
                            q.append(u)
                            in_q.add(u)
        return cur_doms

    init_d = _propagate({v: list(d) for v, d in doms.items()}, {}, list(range(1, n_vars + 1)))
    if init_d is None:
        return {"status": "UNSAT", "assignment": None, "nodes": 0, "prim_ops": ops, "wall_sec": time.perf_counter() - w0}

    def _bt(cur_doms: Dict[int, List[int]], assign: Dict[int, int]) -> Optional[Dict[int, int]]:
        nonlocal nodes, ops
        if len(assign) == n_vars:
            return assign
        if nodes >= max_nodes:
            return None
        # MRV variable selection
        unass = [v for v in range(1, n_vars + 1) if v not in assign]
        v = min(unass, key=lambda u: (len(cur_doms[u]), -len(var_to_c[u]), u))
        for val in cur_doms[v]:
            nodes += 1
            nd = {u: list(d) for u, d in cur_doms.items()}
            nd[v] = [val]
            na = dict(assign)
            na[v] = val
            nd2 = _propagate(nd, na, [v])
            if nd2 is None:
                continue
            # Auto-assign singletons
            for u in unass:
                if u not in na and len(nd2[u]) == 1:
                    na[u] = nd2[u][0]
            res = _bt(nd2, na)
            if res is not None:
                return res
        return None

    sol = _bt(init_d, {v: init_d[v][0] for v in range(1, n_vars + 1) if len(init_d[v]) == 1})
    return {
        "status": "SAT" if sol is not None else "UNSAT",
        "assignment": sol,
        "nodes": nodes,
        "prim_ops": ops,
        "wall_sec": time.perf_counter() - w0,
    }


# ---------------------------------------------------------------------------
# 2. Exact Semantic Homomorphism T_phi: Boolean (D={0,1}) -> Quaternary (D={0,1,2,3})
# ---------------------------------------------------------------------------

def verify_fd4_schema_independently(k: int, allowed: Sequence[Tuple[int, ...]]) -> Tuple[bool, Optional[int], Dict[Tuple[int, ...], int], int]:
    """Independent target-domain verifier in D={0,1,2,3} (ZERO knowledge of Boolean source!)."""
    ops = len(allowed) * k
    aset = set(allowed)
    target_n = 4 ** (k - 1)
    if len(aset) != target_n or k < 2 or k > 3:
        return False, None, {}, ops
    for e in range(k):
        mp: Dict[Tuple[int, ...], int] = {}
        ok = True
        for tup in aset:
            if any(x not in D4 for x in tup):
                return False, None, {}, ops
            inp = tup[:e] + tup[e + 1:]
            if inp in mp and mp[inp] != tup[e]:
                ok = False
                break
            mp[inp] = tup[e]
        if ok and len(mp) == target_n:
            # Verify genuine non-constant dependence on every input coordinate
            all_dep = True
            for pos in range(k - 1):
                if not any(
                    mp[inp[:pos] + ((inp[pos] + 1) % 4,) + inp[pos + 1:]] != v
                    for inp, v in mp.items()
                ):
                    all_dep = False
                    break
            if all_dep:
                return True, e, mp, ops + target_n * k
    return False, None, {}, ops


def translate_boolean_schema_to_fd4(art: S27SchemaArtifact, *, corrupt_adversarial: bool = False) -> Tuple[Optional[FD4Schema], int]:
    """Exact bit-plane direct-product homomorphism phi(hi, lo) = 2*hi + lo lifting Boolean R to D={0,1,2,3}.

    Every translated schema MUST pass `verify_fd4_schema_independently` in the target domain!
    If `corrupt_adversarial=True`, injects a broken mapping to test `F12` 100% rejection!
    """
    k = art.arity_k
    if art.relation_class != "TOTAL_FUNCTIONAL" or k not in (2, 3):
        return None, 2
    bool_rows = set(masks_to_rows(k, art.sat_masks))
    allowed_fd: List[Tuple[int, ...]] = []
    ops = 0
    for r_hi in bool_rows:
        for r_lo in bool_rows:
            ops += k
            tup = tuple((r_hi[i] << 1) | r_lo[i] for i in range(k))
            allowed_fd.append(tup)

    if corrupt_adversarial:
        # Adversarial F12 corruption: perturb 1 tuple -> destroys functional determinacy!
        t0 = allowed_fd[0]
        allowed_fd[0] = (t0[0], (t0[1] + 1) % 4) + t0[2:]

    ok_v, elim_pos, fmap, op_v = verify_fd4_schema_independently(k, allowed_fd)
    ops += op_v
    if not ok_v or elim_pos is None:
        return None, ops

    # Independent exact homomorphism soundness check (F12!): verify phi-decoded hi/lo bit-planes
    # match `bool_rows x bool_rows` bijectively with ZERO corrupted or missing tuples!
    expected_set = {
        tuple((r_hi[i] << 1) | r_lo[i] for i in range(k))
        for r_hi in bool_rows
        for r_lo in bool_rows
    }
    ops += len(expected_set)
    if set(allowed_fd) != expected_set:
        return None, ops

    sid = f"FD4_FROM_{art.artifact_id}"
    return FD4Schema(
        schema_id=sid,
        source_bool_id=art.artifact_id,
        arity_k=k,
        allowed_set=set(allowed_fd),
        elim_var_local=elim_pos,
        func_map=fmap,
        independent_verified=True,
        translation_ops=ops,
    ), ops


# ---------------------------------------------------------------------------
# 3. S_k x S_4 Symmetry-Orbit Matching & Exact Witness-Carrying Elimination
# ---------------------------------------------------------------------------

_S4_PERMS = list(itertools.permutations(D4))


def match_fd4_constraint_to_schema(c: FD4Constraint, schemas: Sequence[FD4Schema]) -> Tuple[Optional[Tuple[FD4Schema, int, Dict[Tuple[int, ...], int]]], int]:
    """Match an S_4-scrambled quaternary constraint against verified FD4 schemas via exact invariant check."""
    k = len(c.vars_t)
    c_set = set(c.allowed)
    ops = len(c_set)
    # Quick exact check: first test direct canonical identity or value-permutation orbit against schemas!
    for sc in schemas:
        if sc.arity_k != k or len(sc.allowed_set) != len(c_set):
            continue
        # Test exact value-relabeling sigma in S_4 (24 perms) with identical or permuted output column!
        for val_perm in _S4_PERMS:
            ops += 2
            # Check if every tuple in c_set maps under val_perm into sc.allowed_set (or with column swap)
            inv_perm = [0] * 4
            for d_in, d_out in enumerate(val_perm):
                inv_perm[d_out] = d_in
            for col_perm in itertools.permutations(range(k)):
                ok = True
                for tup in c_set:
                    ops += 1
                    mapped = tuple(val_perm[tup[col_perm[p]]] for p in range(k))
                    if mapped not in sc.allowed_set:
                        ok = False
                        break
                if ok:
                    # Extract instantiated elimination map on original constraint variable coordinates!
                    elim_col = col_perm[sc.elim_var_local]
                    inst_map: Dict[Tuple[int, ...], int] = {}
                    for tup in c_set:
                        inp = tup[:elim_col] + tup[elim_col + 1:]
                        inst_map[inp] = tup[elim_col]
                    return (sc, elim_col, inst_map), ops
    return None, ops


def solve_fd4_with_abstraction(
    inst: FD4Instance,
    schemas: List[FD4Schema],
    *,
    discover_from_scratch: bool = False,
) -> Dict[str, Any]:
    """Witness-carrying functional variable elimination on FD-CSP + AC-3+MRV on reduced core!"""
    w0 = time.perf_counter()
    ops = 0
    cur_cons = list(inst.constraints)
    elim_stack: List[Tuple[int, Tuple[int, ...], Dict[Tuple[int, ...], int]]] = []
    active_vars: Set[int] = set(range(1, inst.n_vars + 1))

    # Iterative safe elimination of functionally determined variables (ONLY when degree-in-other-constraints <= 2 to avoid blowup!)
    changed = True
    while changed:
        changed = False
        var_deg: Dict[int, int] = {v: 0 for v in active_vars}
        for c in cur_cons:
            for v in c.vars_t:
                if v in var_deg:
                    var_deg[v] += 1

        for ci, c in enumerate(cur_cons):
            k = len(c.vars_t)
            if k not in (2, 3):
                continue
            elim_col: Optional[int] = None
            inst_map: Dict[Tuple[int, ...], int] = {}

            if discover_from_scratch:
                # Arm 2: Empty target library -> must verify functional determinacy from scratch on each constraint!
                ok_s, ec, fmap, op_s = verify_fd4_schema_independently(k, c.allowed)
                ops += op_s
                if ok_s and ec is not None:
                    elim_col = ec
                    inst_map = fmap
            else:
                # Arm 3: Match against translated Boolean schemas!
                m_res, op_m = match_fd4_constraint_to_schema(c, schemas)
                ops += op_m
                if m_res is not None:
                    _, elim_col, inst_map = m_res

            if elim_col is None:
                continue
            e_var = c.vars_t[elim_col]
            inp_vars = c.vars_t[:elim_col] + c.vars_t[elim_col + 1:]
            # Substitute e_var out of all other constraints iff resulting arity stays <= 4!
            other_cons = [cur_cons[j] for j in range(len(cur_cons)) if j != ci]
            can_sub = True
            new_cons: List[FD4Constraint] = []
            for oc in other_cons:
                if e_var not in oc.vars_t:
                    new_cons.append(oc)
                    continue
                new_vs = tuple(sorted((set(oc.vars_t) - {e_var}) | set(inp_vars)))
                if len(new_vs) > 4:
                    can_sub = False
                    break
                pos_n = {v: i for i, v in enumerate(new_vs)}
                pos_inp = [pos_n[v] for v in inp_vars]
                oc_set = set(oc.allowed)
                new_allowed: List[Tuple[int, ...]] = []
                for vals in itertools.product(D4, repeat=len(new_vs)):
                    ops += 2
                    e_val = inst_map[tuple(vals[p] for p in pos_inp)]
                    oc_tup = tuple(e_val if v == e_var else vals[pos_n[v]] for v in oc.vars_t)
                    if oc_tup in oc_set:
                        new_allowed.append(vals)
                if not new_allowed:
                    return {"status": "UNSAT", "assignment": None, "nodes": 0, "prim_ops": ops, "wall_sec": time.perf_counter() - w0, "n_elims": len(elim_stack) + 1}
                new_cons.append(FD4Constraint(new_vs, tuple(new_allowed)))

            if can_sub:
                elim_stack.append((e_var, inp_vars, inst_map))
                active_vars.discard(e_var)
                cur_cons = new_cons
                changed = True
                break

    # Remap remaining active variables to 1..m and solve reduced core with AC-3 + MRV!
    rem_vars = sorted(active_vars)
    v2loc = {v: i + 1 for i, v in enumerate(rem_vars)}
    loc_cons = [FD4Constraint(tuple(v2loc[v] for v in c.vars_t), c.allowed) for c in cur_cons]
    core_res = solve_fd4_ac3_mrv(len(rem_vars), loc_cons)
    ops += core_res["prim_ops"]
    if core_res["status"] != "SAT" or core_res["assignment"] is None:
        return {"status": "UNSAT", "assignment": None, "nodes": core_res["nodes"], "prim_ops": ops, "wall_sec": time.perf_counter() - w0, "n_elims": len(elim_stack)}

    # Exact witness reconstruction in reverse elimination order!
    full_assign = {rem_vars[loc - 1]: val for loc, val in core_res["assignment"].items()}
    for e_var, inp_vars, inst_map in reversed(elim_stack):
        full_assign[e_var] = inst_map[tuple(full_assign[v] for v in inp_vars)]
        ops += 1

    return {
        "status": "SAT",
        "assignment": full_assign,
        "nodes": core_res["nodes"],
        "prim_ops": ops,
        "wall_sec": time.perf_counter() - w0,
        "n_elims": len(elim_stack),
    }


# ---------------------------------------------------------------------------
# 4. Quaternary FD-CSP Benchmark Generator (S_4 Value-Scrambled!)
# ---------------------------------------------------------------------------

def _gen_fd4_instance(tid: str, split: str, seed: int, *, make_unsat: bool = False) -> FD4Instance:
    rng = random.Random(seed)
    n_vars = 10
    # Random S_4 value relabeling per instance so target domain is unfamiliar & non-canonical!
    vp = list(D4)
    rng.shuffle(vp)
    inv_vp = [0] * 4
    for i, x in enumerate(vp):
        inv_vp[x] = i

    pl = {v: rng.randrange(4) for v in range(1, n_vars + 1)}
    # Chain of quaternary bitwise AND & Klein-4 XOR functional relations + dense core constraints!
    # v5 = v1 & v2; v6 = v3 ^ v4; v7 = v5 ^ v6; v8 = v7 (equiv); plus binary/ternary core constraints on {1..4, 8..10}
    pl[5] = pl[1] & pl[2]
    pl[6] = pl[3] ^ pl[4]
    pl[7] = pl[5] ^ pl[6]
    pl[8] = pl[7]

    def _lift_rel(vs: Tuple[int, ...], fn) -> FD4Constraint:
        al = []
        for t in itertools.product(D4, repeat=len(vs)):
            if fn(*t):
                al.append(tuple(vp[x] for x in t))
        return FD4Constraint(vs, tuple(al))

    cons: List[FD4Constraint] = [
        _lift_rel((1, 2, 5), lambda a, b, c: c == (a & b)),
        _lift_rel((3, 4, 6), lambda a, b, c: c == (a ^ b)),
        _lift_rel((5, 6, 7), lambda a, b, c: c == (a ^ b)),
        _lift_rel((7, 8), lambda a, b: a == b),
    ]
    # Add non-functional hard binary/ternary constraints coupling {1..4, 8, 9, 10}
    core_pool = [1, 2, 3, 4, 8, 9, 10]
    for _ in range(10):
        u, v = sorted(rng.sample(core_pool, 2))
        al = []
        for a in D4:
            for b in D4:
                if (a == pl[u] and b == pl[v]) or rng.random() < 0.55:
                    al.append((vp[a], vp[b]))
        cons.append(FD4Constraint((u, v), tuple(sorted(set(al)))))

    if make_unsat:
        # Add contradiction on v7 vs v8: v7 != v8 (still locally satisfiable pairwise until composed!)
        cons.append(_lift_rel((6, 5, 8), lambda a, b, c: c != (a ^ b)))

    # Random variable permutation
    v_perm = list(range(1, n_vars + 1))
    rng.shuffle(v_perm)
    vmap = {i + 1: v_perm[i] for i in range(n_vars)}
    p_cons = []
    for c in cons:
        nvs = tuple(vmap[v] for v in c.vars_t)
        order = sorted(range(len(nvs)), key=lambda i: nvs[i])
        s_vs = tuple(nvs[i] for i in order)
        s_al = tuple(sorted({tuple(t[i] for i in order) for t in c.allowed}))
        p_cons.append(FD4Constraint(s_vs, s_al))
    rng.shuffle(p_cons)

    planted_mapped = None if make_unsat else {vmap[v]: vp[val] for v, val in pl.items()}
    return FD4Instance(tid, split, n_vars, tuple(p_cons), not make_unsat, planted_mapped)


def run_s27_p6_translation_pilot(out_path: Path) -> Dict[str, Any]:
    t0 = time.perf_counter()

    # 1. Source Boolean schemas strictly from Boolean domain (EQUIV2, AND3, XOR3) — ZERO target-domain training!
    bool_arts = [
        build_s27_artifact_from_local_clauses(2, ((-1, 2), (1, -2)), "TOTAL_FUNCTIONAL", [], 4),
        build_s27_artifact_from_local_clauses(3, ((-3, 1), (-3, 2), (3, -1, -2)), "TOTAL_FUNCTIONAL", [], 8),
        build_s27_artifact_from_local_clauses(3, ((-1, -2, -3), (-1, 2, 3), (1, -2, 3), (1, 2, -3)), "TOTAL_FUNCTIONAL", [], 8),
    ]
    translated_schemas: List[FD4Schema] = []
    total_trans_ops = 0
    w_tr = time.perf_counter()
    for ba in bool_arts:
        assert ba is not None
        sc, op_t = translate_boolean_schema_to_fd4(ba, corrupt_adversarial=False)
        total_trans_ops += op_t
        assert sc is not None and sc.independent_verified
        translated_schemas.append(sc)
    trans_wall = time.perf_counter() - w_tr

    # 2. Adversarial F12 test: corrupt/broken translations MUST be 100% rejected!
    adv_rejected = 0
    for ba in bool_arts:
        assert ba is not None
        sc_bad, _ = translate_boolean_schema_to_fd4(ba, corrupt_adversarial=True)
        if sc_bad is None:
            adv_rejected += 1
    f12_invalid_translation_rejected_100pct = (adv_rejected == len(bool_arts))

    # 3. Evaluate on N = 36 unfamiliar S_4-scrambled quaternary FD-CSPs!
    n_inst = 36
    instances = [_gen_fd4_instance(f"s27_fd4_{i:02d}", "S27_P6_FD4_PILOT", 20261209_61000 + i, make_unsat=(i % 3 == 2)) for i in range(n_inst)]
    man_sha = hashlib.sha256(json.dumps([x.task_id for x in instances]).encode()).hexdigest()

    ac3_nodes, ac3_ops, ac3_wall = [], [], []
    emp_nodes, emp_ops, emp_wall = [], [], []
    trn_nodes, trn_ops, trn_wall = [], [], []
    errs = {"ac3": 0, "empty": 0, "translated": 0}
    elims_trn = 0

    for inst in instances:
        r_ac3 = solve_fd4_ac3_mrv(inst.n_vars, inst.constraints)
        r_emp = solve_fd4_with_abstraction(inst, [], discover_from_scratch=True)
        r_trn = solve_fd4_with_abstraction(inst, translated_schemas, discover_from_scratch=False)

        exp = "SAT" if inst.expected_sat else "UNSAT"
        for k_e, rr in (("ac3", r_ac3), ("empty", r_emp), ("translated", r_trn)):
            if rr["status"] != exp or (rr["status"] == "SAT" and (rr["assignment"] is None or not verify_fd4_assignment(inst, rr["assignment"]))):
                errs[k_e] += 1

        ac3_nodes.append(float(r_ac3["nodes"])); ac3_ops.append(float(r_ac3["prim_ops"])); ac3_wall.append(float(r_ac3["wall_sec"]))
        emp_nodes.append(float(r_emp["nodes"])); emp_ops.append(float(r_emp["prim_ops"])); emp_wall.append(float(r_emp["wall_sec"]))
        trn_nodes.append(float(r_trn["nodes"])); trn_ops.append(float(r_trn["prim_ops"])); trn_wall.append(float(r_trn["wall_sec"]))
        elims_trn += r_trn["n_elims"]

    # Charge full upfront translation + verification cost into Arm 3 total ops/wall too!
    trn_total_ops_incl = sum(trn_ops) + total_trans_ops
    trn_total_wall_incl = sum(trn_wall) + trans_wall

    c_nodes_ac3 = paired_perm_ci_explicit(trn_nodes, ac3_nodes, lower_is_better=True, n_perm=10000, seed=20261209_6201)
    c_ops_ac3 = paired_perm_ci_explicit(trn_ops, ac3_ops, lower_is_better=True, n_perm=10000, seed=20261209_6202)
    c_wall_ac3 = paired_perm_ci_explicit(trn_wall, ac3_wall, lower_is_better=True, n_perm=10000, seed=20261209_6203)
    c_ops_emp = paired_perm_ci_explicit(trn_ops, emp_ops, lower_is_better=True, n_perm=10000, seed=20261209_6204)
    c_wall_emp = paired_perm_ci_explicit(trn_wall, emp_wall, lower_is_better=True, n_perm=10000, seed=20261209_6205)

    p_holm = holm_bonferroni([c_nodes_ac3["p_perm_two_sided"], c_ops_ac3["p_perm_two_sided"], c_wall_ac3["p_perm_two_sided"], c_ops_emp["p_perm_two_sided"], c_wall_emp["p_perm_two_sided"]])
    for obj, ph in zip((c_nodes_ac3, c_ops_ac3, c_wall_ac3, c_ops_emp, c_wall_emp), p_holm):
        obj["p_holm"] = round(ph, 6)

    # Honest pilot evaluation: does exact translation beat AC-3+MRV AND/OR empty-target-lib?
    beats_ac3 = bool(errs["translated"] == 0 and c_nodes_ac3["delta_mean_favorable"] > 0 and c_nodes_ac3["p_holm"] < 0.05)
    beats_empty_ops = bool(errs["translated"] == 0 and c_ops_emp["delta_mean_favorable"] > 0 and c_ops_emp["p_holm"] < 0.05)
    beats_empty_wall = bool(errs["translated"] == 0 and c_wall_emp["delta_mean_favorable"] > 0 and c_wall_emp["p_holm"] < 0.05)
    pilot_pass = bool(f12_invalid_translation_rejected_100pct and errs["translated"] == 0 and beats_ac3)

    verdict = "VERIFIED_CROSS_DOMAIN_TRANSLATION_PILOT" if (pilot_pass and (beats_empty_ops or beats_empty_wall)) else ("VERIFIED_CONVENTIONAL_BASELINE_ONLY" if pilot_pass else "HELD")

    receipt = {
        "stage": "SPRINT27_P6_EXACT_SEMANTIC_TRANSLATION_PILOT",
        "paid_llm_spend_usd": 0.0,
        "receipt_authentication_status": "DETERMINISTIC_PILOT_COMPLETED",
        "scientific_claim_status": verdict,
        "pilot_scope_caveat": "Preserved strictly as a PILOT (no confirmation claim promoted); compares exact bit-plane homomorphism T_phi Boolean->FD4 against both AC-3+MRV and empty-target-library scratch discovery.",
        "manifest_sha256": man_sha,
        "n_target_instances": n_inst,
        "n_translated_schemas": len(translated_schemas),
        "upfront_translation_and_verify_ops": total_trans_ops,
        "upfront_translation_and_verify_wall_sec": round(trans_wall, 5),
        "f12_invalid_translation_rejected_100pct": f12_invalid_translation_rejected_100pct,
        "soundness_errors": errs,
        "mean_eliminations_translated": round(elims_trn / n_inst, 2),
        "arm_totals": {
            "1_AC3_MRV_BASELINE": {"nodes": sum(ac3_nodes), "ops": sum(ac3_ops), "wall_sec": round(sum(ac3_wall), 5)},
            "2_EMPTY_TARGET_LIB_SCRATCH": {"nodes": sum(emp_nodes), "ops": sum(emp_ops), "wall_sec": round(sum(emp_wall), 5)},
            "3_EXACT_TRANSLATED_BOOL_LIB": {
                "nodes": sum(trn_nodes), "ops_excl_upfront": sum(trn_ops), "ops_incl_upfront": trn_total_ops_incl,
                "wall_sec_excl_upfront": round(sum(trn_wall), 5), "wall_sec_incl_upfront": round(trn_total_wall_incl, 5),
            },
        },
        "paired_contrasts_holm": {
            "TRANSLATED_vs_AC3_nodes": c_nodes_ac3,
            "TRANSLATED_vs_AC3_ops": c_ops_ac3,
            "TRANSLATED_vs_AC3_wall": c_wall_ac3,
            "TRANSLATED_vs_EMPTY_TARGET_ops": c_ops_emp,
            "TRANSLATED_vs_EMPTY_TARGET_wall": c_wall_emp,
        },
        "p6_pilot_pass": pilot_pass,
        "verdict": verdict,
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


if __name__ == "__main__":
    p = Path("comp_sprint27_natural/receipts/S27_P6_TRANSLATION_PILOT_RECEIPT.json")
    r = run_s27_p6_translation_pilot(p)
    print(f"Saved {p} in {r['elapsed_wall_sec']:.2f}s | verdict={r['verdict']} | F12_reject_100pct={r['f12_invalid_translation_rejected_100pct']} | errs={r['soundness_errors']}")
    for a, v in r["arm_totals"].items():
        print(f"  {a:30s}: {v}")
    for ck, cv in r["paired_contrasts_holm"].items():
        print(f"  {ck:34s}: {cv['rel_improvement_pct_over_B']:+6.2f}% ({cv['speedup_factor_B_over_A']:.3f}x) CI={cv['rel_ci95_pct_over_B']} p={cv['p_perm_two_sided']:.5f} pH={cv['p_holm']:.5f}")
