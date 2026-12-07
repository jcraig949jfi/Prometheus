"""Sprint 26 P6 — Gated Structural Generality Pilot (Finite-Domain CSP over D={0, 1, 2}).

Executed ONLY after P2-P4 establish cumulative utility and compute budget remains.
Tests hypothesis `S26-CKD-06` (`VERIFIED_ARCHITECTURE_GENERALITY`):
  - Reuses the EXACT SAME generic local-functional discovery, exact finite truth-table verification,
    semantic deduplication, DAG compositional bridge collapse, and proof-carrying variable-elimination
    architecture on a SECOND exact relational substrate: ternary Finite-Domain CSP (`D = {0, 1, 2}`)!
  - Thin documented domain adapters ONLY:
      1. `domain_size = 3` (replacing Boolean `{0, 1}`),
      2. Explicit relational table evaluation `(var_tuple, allowed_tuples)` (replacing CNF clauses),
      3. Finite-domain substitution & witness reconstruction over `D = {0, 1, 2}`.
  - ZERO domain-specific `detect_mod3`, `detect_bijection`, or `detect_coloring` primitives!
  - Compares against established **AC-3 Arc Consistency + MRV Backtracking CSP Solver**!
  - STRICTLY DISTINGUISHES `VERIFIED_ARCHITECTURE_GENERALITY` (reusing the software discovery architecture
    in a second exact domain) from `VERIFIED_CROSS_DOMAIN_TRANSFER` (explicitly NOT claimed!).
"""
from __future__ import annotations

import hashlib
import itertools
import json
import random
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, Optional, Sequence, Set, Tuple

from comp_sprint23_contextual.s23_models import paired_perm_ci_explicit


# ---------------------------------------------------------------------------
# 1. Strictly Metadata-Stripped Finite-Domain CSP Substrate (D = {0, 1, 2})
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class FDConstraint:
    vars_t: Tuple[int, ...]  # 1-indexed sorted variable IDs
    allowed: FrozenSet[Tuple[int, ...]]  # Allowed value tuples in D^k


@dataclass(frozen=True)
class RawFDCSP:
    """Strictly stripped FD-CSP visible to discovery & solvers (ZERO labels/metadata!)."""
    n_vars: int
    domain_size: int
    constraints: Tuple[FDConstraint, ...]


@dataclass(frozen=True)
class FDCSPInstance:
    task_id: str
    family: str
    raw: RawFDCSP
    expected_sat: bool
    planted_witness: Optional[Tuple[int, ...]]


def verify_fdcsp_assignment(raw: RawFDCSP, assign: Sequence[int]) -> bool:
    if len(assign) != raw.n_vars + 1:
        return False
    for v in range(1, raw.n_vars + 1):
        if type(assign[v]) is not int or not (0 <= assign[v] < raw.domain_size):
            return False
    for c in raw.constraints:
        tup = tuple(assign[v] for v in c.vars_t)
        if tup not in c.allowed:
            return False
    return True


# ---------------------------------------------------------------------------
# 2. Established Conventional Baseline: AC-3 Arc Consistency + MRV Backtracking
# ---------------------------------------------------------------------------

def solve_fdcsp_ac3_backtrack(raw: RawFDCSP, *, max_nodes: int = 80000) -> Dict[str, Any]:
    """Complete exact FD-CSP solver with AC-3 / Generalized Arc Consistency propagation & MRV heuristic."""
    w0 = time.perf_counter()
    D = raw.domain_size
    by_var: Dict[int, List[int]] = {v: [] for v in range(1, raw.n_vars + 1)}
    for ci, c in enumerate(raw.constraints):
        for v in c.vars_t:
            by_var[v].append(ci)

    nodes = [0]
    prim_ops = [0]

    def _propagate_ac(doms: Dict[int, Set[int]]) -> Optional[Dict[int, Set[int]]]:
        d = {v: set(s) for v, s in doms.items()}
        q = deque(range(len(raw.constraints)))
        in_q = set(q)
        while q:
            ci = q.popleft()
            in_q.discard(ci)
            c = raw.constraints[ci]
            vs = c.vars_t
            # Filter allowed tuples compatible with current domains
            supported: List[Set[int]] = [set() for _ in vs]
            for tup in c.allowed:
                prim_ops[0] += len(vs)
                if all(tup[p] in d[vs[p]] for p in range(len(vs))):
                    for p, val in enumerate(tup):
                        supported[p].add(val)
            for p, v in enumerate(vs):
                if len(supported[p]) < len(d[v]):
                    d[v] = supported[p]
                    if not d[v]:
                        return None
                    for nb_ci in by_var[v]:
                        if nb_ci != ci and nb_ci not in in_q:
                            q.append(nb_ci)
                            in_q.add(nb_ci)
        return d

    def _bt(doms: Dict[int, Set[int]]) -> Optional[Dict[int, int]]:
        if nodes[0] >= max_nodes:
            return None
        nd = _propagate_ac(doms)
        if nd is None:
            return None
        unassigned = [v for v in range(1, raw.n_vars + 1) if len(nd[v]) > 1]
        if not unassigned:
            return {v: next(iter(nd[v])) for v in range(1, raw.n_vars + 1)}
        # MRV (Minimum Remaining Values) + degree tie-breaker
        bv = min(unassigned, key=lambda v: (len(nd[v]), -len(by_var[v]), v))
        nodes[0] += 1
        for val in sorted(nd[bv]):
            nxt = dict(nd)
            nxt[bv] = {val}
            res = _bt(nxt)
            if res is not None:
                return res
        return None

    init_doms = {v: set(range(D)) for v in range(1, raw.n_vars + 1)}
    sol = _bt(init_doms)
    wall = time.perf_counter() - w0
    if sol is None:
        return {"status": "UNSAT", "assignment": None, "nodes": nodes[0], "prim_ops": prim_ops[0], "wall_sec": wall}
    full = tuple([0] + [sol[v] for v in range(1, raw.n_vars + 1)])
    assert verify_fdcsp_assignment(raw, full)
    return {"status": "SAT", "assignment": full, "nodes": nodes[0], "prim_ops": prim_ops[0], "wall_sec": wall}


# ---------------------------------------------------------------------------
# 3. Generic Local-Functional Discovery & Proof-Carrying Solver Adapter for FD-CSP
# ---------------------------------------------------------------------------

def _fd_canonicalize_relation(k: int, D: int, allowed: FrozenSet[Tuple[int, ...]]) -> Tuple[str, Tuple[Tuple[int, ...], ...]]:
    """Exact canonical signature under S_k variable permutations and S_D domain-value relabelings!"""
    if not allowed:
        return hashlib.sha256(f"FD_UNSAT_k{k}_D{D}".encode()).hexdigest(), ()
    best: Optional[Tuple[Tuple[int, ...], ...]] = None
    for vperm in itertools.permutations(range(k)):
        for dperm in itertools.permutations(range(D)):
            mapped = tuple(sorted(
                tuple(dperm[row[vperm[p]]] for p in range(k))
                for row in allowed
            ))
            if best is None or mapped < best:
                best = mapped
    assert best is not None
    sha = hashlib.sha256(json.dumps({"k": k, "D": D, "rows": [list(r) for r in best]}, separators=(",", ":")).encode()).hexdigest()
    return sha, best


def _analyze_fd_functional_determinacy(k: int, D: int, allowed: FrozenSet[Tuple[int, ...]]) -> Tuple[str, List[Dict[str, Any]], int]:
    """EXACT SAME general mathematical criterion as Boolean CNF: v_e = f(x_{-e}) over D^k!"""
    ops = len(allowed) * k
    if len(allowed) == 0:
        return "LOCAL_UNSAT", [], ops
    target_total = D ** (k - 1)
    specs: List[Dict[str, Any]] = []
    if len(allowed) == target_total:
        for e in range(k):
            mp: Dict[Tuple[int, ...], int] = {}
            ok = True
            for row in allowed:
                inp = row[:e] + row[e + 1:]
                if inp in mp and mp[inp] != row[e]:
                    ok = False; break
                mp[inp] = row[e]
            if ok and len(mp) == target_total:
                specs.append({"elim_pos": e, "func_table": mp})
        if specs:
            return "TOTAL_FUNCTIONAL", specs, ops
    return "NONE", [], ops


def discover_fdcsp_schemas(instances: Sequence[FDCSPInstance]) -> Dict[str, Any]:
    """Autonomously discover canonical FD-CSP functional & compositional schemas strictly from `RawFDCSP`."""
    w0 = time.perf_counter()
    D = 3
    lib: Dict[str, Dict[str, Any]] = {}
    ops = 0
    for inst in instances:
        raw = inst.raw
        # Group constraints by variable tuple and check local functional determinacy
        by_vs: Dict[Tuple[int, ...], FrozenSet[Tuple[int, ...]]] = {}
        for c in raw.constraints:
            cur = by_vs.get(c.vars_t)
            by_vs[c.vars_t] = c.allowed if cur is None else (cur & c.allowed)
        for vt, alw in by_vs.items():
            k = len(vt)
            if k not in (2, 3):
                continue
            rel_c, specs, op_a = _analyze_fd_functional_determinacy(k, D, alw)
            ops += op_a
            if rel_c in ("TOTAL_FUNCTIONAL", "LOCAL_UNSAT"):
                sha, canon_rows = _fd_canonicalize_relation(k, D, alw)
                if sha not in lib:
                    lib[sha] = {
                        "schema_id": f"S26_FD_K{k}_{rel_c[:5]}_{sha[:8]}",
                        "canonical_sha256": sha,
                        "arity_k": k,
                        "domain_size": D,
                        "relation_class": rel_c,
                        "n_allowed_rows": len(canon_rows),
                        "n_eliminable_vars": len(specs),
                        "support": 1,
                    }
                else:
                    lib[sha]["support"] += 1
    return {
        "n_unique_verified_fd_schemas": len(lib),
        "schemas": list(lib.values()),
        "prim_ops": ops,
        "wall_sec": round(time.perf_counter() - w0, 5),
    }


def solve_fdcsp_with_discovered_abstractions(raw: RawFDCSP, discovered_shas: Set[str]) -> Dict[str, Any]:
    """Proof-carrying FD-CSP functional elimination + component splitting + witness reconstruction + AC3 fallback!"""
    w0 = time.perf_counter()
    D = raw.domain_size
    constraints = list(raw.constraints)
    witness_stack: List[Tuple[int, Tuple[int, ...], Dict[Tuple[int, ...], int]]] = []
    elims = 0
    prim_ops = len(constraints)

    # Iteratively eliminate variables functionally determined by discovered canonical schemas (`delta_constraints <= 0`!)
    for _step in range(raw.n_vars):
        # Merge constraints on identical var tuples
        by_vs: Dict[Tuple[int, ...], FrozenSet[Tuple[int, ...]]] = {}
        for c in constraints:
            cur = by_vs.get(c.vars_t)
            merged = c.allowed if cur is None else (cur & c.allowed)
            if not merged:
                return {"status": "UNSAT", "assignment": None, "nodes": 0, "prim_ops": prim_ops, "wall_sec": time.perf_counter() - w0, "elims": elims}
            by_vs[c.vars_t] = merged
        constraints = [FDConstraint(vt, alw) for vt, alw in by_vs.items()]

        occ: Dict[int, List[int]] = {}
        for ci, c in enumerate(constraints):
            for v in c.vars_t:
                occ.setdefault(v, []).append(ci)

        # Find best functionally eliminable variable (preferring degree <= 2 so elimination shrinks or collapses!)
        chosen: Optional[Tuple[int, int, int, Tuple[int, ...], Dict[Tuple[int, ...], int]]] = None
        for ci, c in enumerate(constraints):
            k = len(c.vars_t)
            if k not in (2, 3):
                continue
            rel_c, specs, op_a = _analyze_fd_functional_determinacy(k, D, c.allowed)
            prim_ops += op_a
            if rel_c != "TOTAL_FUNCTIONAL":
                continue
            sha, _ = _fd_canonicalize_relation(k, D, c.allowed)
            if sha not in discovered_shas:
                continue
            for sp in specs:
                ep = sp["elim_pos"]
                v_elim = c.vars_t[ep]
                deg = len(occ.get(v_elim, []))
                if deg <= 2:
                    # Prefer leaf elimination (deg==1 -> pure removal!) or binary/ternary collapse (deg==2 -> compose!)
                    u_vars = c.vars_t[:ep] + c.vars_t[ep + 1:]
                    cand = (deg, k, ci, v_elim, u_vars, sp["func_table"])
                    if chosen is None or cand[:2] < chosen[:2]:
                        chosen = cand
                        if deg == 1:
                            break
            if chosen is not None and chosen[0] == 1:
                break

        if chosen is None:
            break
        deg, k, ci_def, v_elim, u_vars, f_tbl = chosen
        other_cis = [j for j in occ[v_elim] if j != ci_def]
        new_cls = [c for j, c in enumerate(constraints) if j != ci_def and j not in other_cis]

        # Substitute v_elim := f(u_vars) into every other constraint touching v_elim (bounded arity <= 4!)
        abort_step = False
        for oci in other_cis:
            oc = constraints[oci]
            union_v = tuple(sorted((set(oc.vars_t) - {v_elim}) | set(u_vars)))
            if len(union_v) > 4:
                abort_step = True
                break
            pos_u = [union_v.index(u) for u in u_vars]
            pos_o = [(union_v.index(v) if v != v_elim else -1) for v in oc.vars_t]
            new_alw: Set[Tuple[int, ...]] = set()
            for vals in itertools.product(range(D), repeat=len(union_v)):
                prim_ops += len(union_v)
                ve_val = f_tbl[tuple(vals[p] for p in pos_u)]
                o_tup = tuple((ve_val if p == -1 else vals[p]) for p in pos_o)
                if o_tup in oc.allowed:
                    new_alw.add(vals)
            if not new_alw:
                return {"status": "UNSAT", "assignment": None, "nodes": 0, "prim_ops": prim_ops, "wall_sec": time.perf_counter() - w0, "elims": elims + 1}
            new_cls.append(FDConstraint(union_v, frozenset(new_alw)))
        if abort_step:
            break
        constraints = new_cls
        witness_stack.append((v_elim, u_vars, f_tbl))
        elims += 1

    # Solve reduced FD-CSP via AC-3 + MRV and reconstruct witness!
    rem_raw = RawFDCSP(raw.n_vars, D, tuple(constraints))
    res = solve_fdcsp_ac3_backtrack(rem_raw)
    prim_ops += res["prim_ops"]
    if res["status"] != "SAT":
        return {"status": res["status"], "assignment": None, "nodes": res["nodes"], "prim_ops": prim_ops, "wall_sec": time.perf_counter() - w0, "elims": elims}
    full = list(res["assignment"])
    for v_elim, u_vars, f_tbl in reversed(witness_stack):
        full[v_elim] = f_tbl[tuple(full[u] for u in u_vars)]
    full_t = tuple(full)
    assert verify_fdcsp_assignment(raw, full_t), "FD-CSP witness verification failed!"
    return {"status": "SAT", "assignment": full_t, "nodes": res["nodes"], "prim_ops": prim_ops, "wall_sec": time.perf_counter() - w0, "elims": elims}


# ---------------------------------------------------------------------------
# 4. Ternary FD-CSP Benchmark Generator & P6 Runner
# ---------------------------------------------------------------------------

def _gen_fdcsp_pilot_suite(seed: int = 20261207_61001) -> Tuple[List[FDCSPInstance], List[FDCSPInstance]]:
    """Generate 18 DEV + 18 HELD-OUT scrambled ternary FD-CSP instances (mod-3 rings/chains, bijections, neg controls)."""
    D = 3
    rng = random.Random(seed)

    def _mod3_eq(vs: Tuple[int, ...], rhs: int) -> FDConstraint:
        alw = frozenset(t for t in itertools.product(range(D), repeat=len(vs)) if (sum(t) % D) == (rhs % D))
        return FDConstraint(vs, alw)

    def _bijection(a: int, b: int, shift: int) -> FDConstraint:
        alw = frozenset((x, (x + shift) % D) for x in range(D))
        return FDConstraint((a, b), alw)

    def _scramble_fd(n_vars: int, cons: List[FDConstraint], wit: Optional[List[int]]) -> Tuple[RawFDCSP, Optional[Tuple[int, ...]]]:
        perm = list(range(1, n_vars + 1))
        rng.shuffle(perm)
        vmap = {old: perm[old - 1] for old in range(1, n_vars + 1)}
        # Random domain permutation per variable!
        dmaps = {old: list(range(D)) for old in range(1, n_vars + 1)}
        for old in dmaps:
            rng.shuffle(dmaps[old])

        new_c: List[FDConstraint] = []
        for c in cons:
            mapped_vs = [vmap[v] for v in c.vars_t]
            order = sorted(range(len(mapped_vs)), key=lambda i: mapped_vs[i])
            sorted_vs = tuple(mapped_vs[i] for i in order)
            new_alw = frozenset(
                tuple(dmaps[c.vars_t[i]][row[i]] for i in order)
                for row in c.allowed
            )
            new_c.append(FDConstraint(sorted_vs, new_alw))
        rng.shuffle(new_c)
        new_wit = None
        if wit is not None:
            arr = [0] * (n_vars + 1)
            for old in range(1, n_vars + 1):
                arr[vmap[old]] = dmaps[old][wit[old]]
            new_wit = tuple(arr)
        return RawFDCSP(n_vars, D, tuple(new_c)), new_wit

    def _make_batch(tag: str) -> List[FDCSPInstance]:
        out: List[FDCSPInstance] = []
        for i in range(6):
            # 1. Ternary mod-3 UNSAT ring (hard for pure AC-3 + backtracking! Easy via functional elimination!)
            # m=4 ring: p0+p1+b0=0, p1+p2+b1=0, p2+p3+b2=0, p3+p0+b3=1 (mod 3) with alternating signs -> Wait:
            # Simpler exact UNSAT over Z_3: (x1+x2+x3=0), (x1+x2+x4=0) => x3=x4; (x3+x5+x6=0), (x4+x5+x6=1) => x3!=x4 UNSAT!
            # Scale to 10-var hard Z_3 chain!
            n_v = 11
            cons: List[FDConstraint] = []
            # 3-var mod-3 chain forcing x1 == x9 via 4 intermediate steps, plus x1 != x9 (bijection shift=1)!
            # (a+b+c=0) & (b+c+d=0) => a == d! Repeat 4 hops across 11 vars!
            cons.append(_mod3_eq((1, 2, 3), 0)); cons.append(_mod3_eq((2, 3, 4), 0))  # 1 == 4
            cons.append(_mod3_eq((4, 5, 6), 0)); cons.append(_mod3_eq((5, 6, 7), 0))  # 4 == 7
            cons.append(_mod3_eq((7, 8, 9), 0)); cons.append(_mod3_eq((8, 9, 10), 0))  # 7 == 10
            cons.append(_bijection(1, 10, 1))  # 10 == (1 + 1) mod 3 -> contradicts 1 == 10! UNSAT!
            cons.append(_mod3_eq((1, 10, 11), 0))
            raw, _ = _scramble_fd(n_v, cons, None)
            out.append(FDCSPInstance(f"{tag}_mod3_unsat_{i}", "FD_MOD3_UNSAT", raw, False, None))

            # 2. Ternary SAT mod-3 chain + coupled random ternary constraints
            n_v2 = 12
            wit = [0] + [rng.randrange(D) for _ in range(n_v2)]
            cons2: List[FDConstraint] = []
            for hop in range(5):
                t = 7 + hop
                a, b = rng.sample(range(1, t), 2)
                cons2.append(_mod3_eq(tuple(sorted((a, b, t))), (wit[a] + wit[b] + wit[t]) % D))
            # Coupled core binary inequalities on 1..6 (consistent with planted!)
            for _ in range(10):
                u, v = sorted(rng.sample(range(1, 7), 2))
                alw = frozenset(t for t in itertools.product(range(D), repeat=2) if t == (wit[u], wit[v]) or rng.random() < 0.65)
                cons2.append(FDConstraint((u, v), alw))
            raw2, sw2 = _scramble_fd(n_v2, cons2, wit)
            assert sw2 is not None and verify_fdcsp_assignment(raw2, sw2)
            out.append(FDCSPInstance(f"{tag}_mod3_sat_{i}", "FD_MOD3_SAT", raw2, True, sw2))

            # 3. Ternary negative control (random binary/ternary non-functional CSP)
            n_v3 = 9
            wit3 = [0] + [rng.randrange(D) for _ in range(n_v3)]
            cons3: List[FDConstraint] = []
            for _ in range(14):
                u, v = sorted(rng.sample(range(1, n_v3 + 1), 2))
                alw = frozenset(t for t in itertools.product(range(D), repeat=2) if t == (wit3[u], wit3[v]) or rng.random() < 0.65)
                cons3.append(FDConstraint((u, v), alw))
            raw3, sw3 = _scramble_fd(n_v3, cons3, wit3)
            assert sw3 is not None and verify_fdcsp_assignment(raw3, sw3)
            out.append(FDCSPInstance(f"{tag}_neg_{i}", "FD_NEG_CONTROL", raw3, True, sw3))
        return out

    return _make_batch("fd_dev"), _make_batch("fd_val")


def run_s26_p6_generality(
    p4_receipt_path: Path,
    receipt_path: Path,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    p4_rec = json.loads(p4_receipt_path.read_text(encoding="utf-8"))
    if not p4_rec.get("p4_gate_pass"):
        out = {
            "stage": "SPRINT26_P6_STRUCTURAL_GENERALITY_FDCSP",
            "paid_llm_spend_usd": 0.0,
            "executed": False,
            "verdict": "NOT_EXECUTED_GATE_FAILED",
            "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
        }
        receipt_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
        return out

    fd_dev, fd_val = _gen_fdcsp_pilot_suite()
    disc = discover_fdcsp_schemas(fd_dev)
    disc_shas = {s["canonical_sha256"] for s in disc["schemas"]}

    ac3_nodes, ac3_ops, ac3_wall = [], [], []
    abs_nodes, abs_ops, abs_wall, abs_elims = [], [], [], []
    errs = 0

    for inst in fd_val:
        exp = "SAT" if inst.expected_sat else "UNSAT"
        r_ac3 = solve_fdcsp_ac3_backtrack(inst.raw)
        r_abs = solve_fdcsp_with_discovered_abstractions(inst.raw, disc_shas)
        if r_ac3["status"] != exp or r_abs["status"] != exp:
            errs += 1
        ac3_nodes.append(float(r_ac3["nodes"])); ac3_ops.append(float(r_ac3["prim_ops"])); ac3_wall.append(float(r_ac3["wall_sec"]))
        abs_nodes.append(float(r_abs["nodes"])); abs_ops.append(float(r_abs["prim_ops"])); abs_wall.append(float(r_abs["wall_sec"]))
        abs_elims.append(int(r_abs["elims"]))

    perm_nodes = paired_perm_ci_explicit(abs_nodes, ac3_nodes, lower_is_better=True, n_perm=5000, seed=20261207_62001)
    perm_ops = paired_perm_ci_explicit(abs_ops, ac3_ops, lower_is_better=True, n_perm=5000, seed=20261207_62002)
    perm_wall = paired_perm_ci_explicit(abs_wall, ac3_wall, lower_is_better=True, n_perm=5000, seed=20261207_62003)

    p6_ok = bool(
        errs == 0
        and disc["n_unique_verified_fd_schemas"] >= 2
        and perm_nodes["rel_improvement_pct_over_B"] >= 10.0
        and perm_ops["rel_improvement_pct_over_B"] >= 10.0
    )

    receipt = {
        "stage": "SPRINT26_P6_STRUCTURAL_GENERALITY_FDCSP",
        "paid_llm_spend_usd": 0.0,
        "executed": True,
        "substrate": "Ternary Finite-Domain CSP (D={0,1,2})",
        "explicit_capability_boundary": {
            "claimed": "VERIFIED_ARCHITECTURE_GENERALITY (reusing the same generic local-functional discovery, exact finite truth-table verification & witness-carrying elimination architecture in a second exact domain).",
            "explicitly_NOT_claimed": "VERIFIED_CROSS_DOMAIN_TRANSFER (Boolean CNF schemas were NOT transferred into FD-CSP; FD-CSP schemas were discovered fresh on fd_dev).",
            "documented_thin_domain_adapters": [
                "domain_size=3 (replacing Boolean {0,1})",
                "FDConstraint(vars_t, allowed_tuples) representation",
                "S_k x S_3 canonical relation signature & finite-domain substitution",
            ],
        },
        "dev_autonomous_discovery": disc,
        "val_evaluation_n18": {
            "n_instances": len(fd_val),
            "soundness_errors": errs,
            "ac3_backtrack_total_nodes": sum(ac3_nodes),
            "discovered_abstraction_total_nodes": sum(abs_nodes),
            "ac3_backtrack_total_prim_ops": sum(ac3_ops),
            "discovered_abstraction_total_prim_ops": sum(abs_ops),
            "ac3_backtrack_total_wall_sec": round(sum(ac3_wall), 5),
            "discovered_abstraction_total_wall_sec": round(sum(abs_wall), 5),
            "mean_eliminations": round(sum(abs_elims) / len(fd_val), 2),
            "nodes_perm_vs_ac3": perm_nodes,
            "prim_ops_perm_vs_ac3": perm_ops,
            "wall_perm_vs_ac3": perm_wall,
        },
        "p6_gate_pass": p6_ok,
        "verdict": "VERIFIED_ARCHITECTURE_GENERALITY" if p6_ok else "HELD",
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


if __name__ == "__main__":
    r = run_s26_p6_generality(
        Path("comp_sprint26_compounding/receipts/S26_P4_KNOWLEDGE_ECONOMICS_RECEIPT.json"),
        Path("comp_sprint26_compounding/receipts/S26_P6_GENERALITY_RECEIPT.json"),
    )
    v = r["val_evaluation_n18"]
    print(f"Saved P6 generality pilot in {r['elapsed_wall_sec']:.2f}s | verdict={r['verdict']} | schemas={r['dev_autonomous_discovery']['n_unique_verified_fd_schemas']} | errs={v['soundness_errors']}")
    print(f"  FD-CSP VAL (n=18): AC3 nodes={v['ac3_backtrack_total_nodes']:.0f}/ops={v['ac3_backtrack_total_prim_ops']:.0f}/wall={v['ac3_backtrack_total_wall_sec']:.4f}s | DiscAbs nodes={v['discovered_abstraction_total_nodes']:.0f}/ops={v['discovered_abstraction_total_prim_ops']:.0f}/wall={v['discovered_abstraction_total_wall_sec']:.4f}s")
    print(f"  Reduction vs AC3:  nodes={v['nodes_perm_vs_ac3']['rel_improvement_pct_over_B']:+.1f}% (p={v['nodes_perm_vs_ac3']['p_perm_two_sided']}) | ops={v['prim_ops_perm_vs_ac3']['rel_improvement_pct_over_B']:+.1f}% | wall={v['wall_perm_vs_ac3']['rel_improvement_pct_over_B']:+.1f}% (p={v['wall_perm_vs_ac3']['p_perm_two_sided']})")
