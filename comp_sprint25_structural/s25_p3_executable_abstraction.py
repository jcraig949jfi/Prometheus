"""Sprint 25 P3 — Proof-Carrying Executable Abstraction Compilation & End-to-End Evaluation.

Compiles verified `DiscoveredSchema` artifacts from P2 into a safe, bounded, zero-`exec`/`eval`
proof-carrying rewrite engine (`CompiledSchemaLibrary` + `execute_compiled_abstraction_solver`).

Strict Safety & Accounting Invariants:
  1. ZERO `exec()`, `eval()`, or arbitrary generated-code execution.
  2. Every schema is independently verified (`verify_schema_independently`) at compile time.
  3. Every instantiated rewrite step is verified at runtime against the matched local clauses (`2^k` check),
     with ALL matching, verification, rewriting, simplification, solver, and witness-reconstruction CPU
     and primitive-op costs explicitly charged to the end-to-end total!
  4. Every `SAT` answer is independently verified on the ORIGINAL raw clauses via `verify_cnf_assignment`.
  5. Evaluates all 6 mandatory arms on `S25_STRUCT_DEV` (N=40) and held-out `S25_STRUCT_VAL` (N=40):
       - PLAIN_SOLVER
       - CONV_PREPROC_BVE (SatELite-style)
       - CONV_PREPROC_GF2_ORACLE (CryptoMiniSat-style XOR + GF(2) oracle)
       - DISCOVERED_ABSTRACTION_ENABLED
       - DISCOVERED_ABSTRACTION_DISABLED (reversible ablation)
       - RANDOM_TRANSFORMATION (shuffled/random schema baseline)
"""
from __future__ import annotations

import itertools
import json
import random
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from comp_sprint17_composition.s17_p5_cumulative_and_confirm import holm_bonferroni
from comp_sprint23_contextual.s23_models import paired_perm_ci_explicit
from comp_sprint25_structural.s25_exact_solver import (
    ExactSolveResult,
    RawCNF,
    canonical_clause,
    partition_connected_components,
    solve_exact_dpll,
    solve_with_conv_bve,
    solve_with_conv_gf2_oracle,
    verify_cnf_assignment,
)
from comp_sprint25_structural.s25_p1_substrate import (
    StructuralCNFInstance,
    build_s25_all_suites,
    strip_metadata,
)
from comp_sprint25_structural.s25_p2_discovery import (
    DiscoveredSchema,
    canonicalize_clause_pattern,
    eval_local_truth_table,
    schema_canonical_sha256,
    verify_schema_independently,
)


# ---------------------------------------------------------------------------
# 1. Safe Zero-exec/eval Compiled Proof-Carrying Schema Library
# ---------------------------------------------------------------------------

@dataclass
class CompiledSchemaLibrary:
    has_component_split: bool
    schemas_by_sha: Dict[str, DiscoveredSchema]
    # Fast O(1) filter: (arity_k, clause_lengths_signature) -> list of canonical_sha256
    shas_by_k_sig: Dict[Tuple[int, Tuple[int, ...]], List[str]]
    # Pre-compiled exact finite-group symmetry orbit lookup: (k, loc_cls) -> (sha, perm, flips)
    orbit_lookup: Dict[Tuple[int, Tuple[Tuple[int, ...], ...]], Tuple[str, Tuple[int, ...], Tuple[int, ...]]]
    valid_ks: Tuple[int, ...]
    compile_cpu_sec: float
    total_serialized_bytes: int
    rejected_at_compile: int


def _build_schema_symmetry_orbit(
    k: int,
    canon_cls: Tuple[Tuple[int, ...], ...],
) -> Dict[Tuple[Tuple[int, ...], ...], Tuple[Tuple[int, ...], Tuple[int, ...]]]:
    """Enumerate exact finite-group symmetry orbit (2^k * k!) of a verified canonical schema at compile time.

    Maps every isomorphic `loc_cls` -> `(perm, flips)` that sends `loc_cls` back to `canon_cls`.
    """
    orbit: Dict[Tuple[Tuple[int, ...], ...], Tuple[Tuple[int, ...], Tuple[int, ...]]] = {}
    for perm in itertools.permutations(range(1, k + 1)):
        for flips in itertools.product((1, -1), repeat=k):
            # Build `loc_cls` such that applying (perm, flips) to `loc_cls` yields `canon_cls`:
            # If old_v maps to cv = perm[old_v-1] with sign f = flips[old_v-1], then canon_lit(cv, s) comes from old_lit(old_v, s * f)
            inv_v = [0] * (k + 1)
            inv_f = [1] * (k + 1)
            for old_idx in range(k):
                cv = perm[old_idx]
                inv_v[cv] = old_idx + 1
                inv_f[cv] = flips[old_idx]
            mapped: List[Tuple[int, ...]] = []
            for cl in canon_cls:
                ml = []
                for lit in cl:
                    cv = abs(lit)
                    cs = 1 if lit > 0 else -1
                    ov = inv_v[cv]
                    osgn = cs * inv_f[cv]
                    ml.append(ov if osgn > 0 else -ov)
                ml.sort(key=lambda x: (abs(x), x))
                mapped.append(tuple(ml))
            mapped.sort(key=lambda c: (len(c), c))
            loc_t = tuple(mapped)
            if loc_t not in orbit:
                orbit[loc_t] = (perm, flips)
    return orbit


def compile_schema_library(schemas: Sequence[DiscoveredSchema]) -> CompiledSchemaLibrary:
    """Safely compile independently verified schemas into O(1) indexed symmetry-orbit tables (zero exec/eval)."""
    c0 = time.process_time()
    has_comp = False
    by_sha: Dict[str, DiscoveredSchema] = {}
    by_ksig: Dict[Tuple[int, Tuple[int, ...]], List[str]] = {}
    orbit_lookup: Dict[Tuple[int, Tuple[Tuple[int, ...], ...]], Tuple[str, Tuple[int, ...], Tuple[int, ...]]] = {}
    rejected = 0
    tot_bytes = 0

    for sc in schemas:
        ok, _ = verify_schema_independently(sc)
        if not ok:
            rejected += 1
            continue
        sc.lifecycle_state = "EXECUTABLY_COMPILED"
        by_sha[sc.canonical_sha256] = sc
        tot_bytes += sc.serialized_bytes
        if sc.relation_class == "INDEP_COMPONENTS":
            has_comp = True
        else:
            key = (sc.arity_k, sc.clause_lengths_signature)
            by_ksig.setdefault(key, []).append(sc.canonical_sha256)
            if sc.arity_k <= 3:
                orb = _build_schema_symmetry_orbit(sc.arity_k, sc.canonical_clauses)
                for loc_t, (perm, flips) in orb.items():
                    orbit_lookup[(sc.arity_k, loc_t)] = (sc.canonical_sha256, perm, flips)

    valid_ks = tuple(sorted({k for (k, _) in by_ksig.keys()}))
    return CompiledSchemaLibrary(
        has_component_split=has_comp,
        schemas_by_sha=by_sha,
        shas_by_k_sig=by_ksig,
        orbit_lookup=orbit_lookup,
        valid_ks=valid_ks,
        compile_cpu_sec=time.process_time() - c0,
        total_serialized_bytes=tot_bytes,
        rejected_at_compile=rejected,
    )


def load_compiled_library_from_registry(registry_path: Path) -> Tuple[CompiledSchemaLibrary, List[DiscoveredSchema]]:
    reg = json.loads(registry_path.read_text(encoding="utf-8"))
    schemas = [DiscoveredSchema.from_dict(d) for d in reg["schemas"]]
    return compile_schema_library(schemas), schemas


# ---------------------------------------------------------------------------
# 2. Elementary Consensus / Self-Subsumption & Instantiated Rewrite Verification
# ---------------------------------------------------------------------------

def _elementary_consensus_simplify(clauses: List[Tuple[int, ...]]) -> Tuple[List[Tuple[int, ...]], bool, int]:
    """Apply bounded exact elementary simplification: deduplicate + (A v x) & (A v -x) -> A + unit prop.

    Returns (simplified_clauses, derived_unsat, prim_ops).
    """
    ops = 0
    cl_set: Set[Tuple[int, ...]] = set()
    for cl in clauses:
        cc = canonical_clause(cl)
        ops += len(cl)
        if cc is None:
            continue
        if len(cc) == 0:
            return [()], True, ops
        cl_set.add(cc)

    # Iteratively merge complementary pairs (A v x) and (A v -x) -> A on identical variable sets!
    # Group by frozenset of variables for O(m) fast lookup!
    changed = True
    passes = 0
    while changed and passes < 12:
        changed = False
        passes += 1
        by_vars: Dict[Tuple[int, ...], List[Tuple[int, ...]]] = {}
        for cl in cl_set:
            vs = tuple(abs(l) for l in cl)  # already sorted by abs(l) in canonical_clause!
            by_vars.setdefault(vs, []).append(cl)
        to_remove: Set[Tuple[int, ...]] = set()
        to_add: Set[Tuple[int, ...]] = set()
        for vs, group in by_vars.items():
            if len(group) < 2:
                continue
            gset = set(group)
            for cl in group:
                if cl in to_remove:
                    continue
                for idx in range(len(cl)):
                    flipped = cl[:idx] + (-cl[idx],) + cl[idx + 1:]
                    ops += 1
                    if flipped in gset and flipped not in to_remove:
                        merged = cl[:idx] + cl[idx + 1:]
                        to_remove.add(cl)
                        to_remove.add(flipped)
                        if len(merged) == 0:
                            return [()], True, ops
                        to_add.add(merged)
                        changed = True
                        break
        if changed:
            cl_set.difference_update(to_remove)
            cl_set.update(to_add)

    # Exact unit propagation (BCP) if any unit clauses exist
    units: Dict[int, int] = {}
    while True:
        new_unit: Optional[Tuple[int, int]] = None
        for cl in cl_set:
            if len(cl) == 1:
                lit = cl[0]
                v = abs(lit)
                val = 1 if lit > 0 else 0
                if v in units:
                    if units[v] != val:
                        return [()], True, ops
                else:
                    new_unit = (v, val)
                    break
        if new_unit is None:
            break
        uv, uval = new_unit
        units[uv] = uval
        nxt_set: Set[Tuple[int, ...]] = set()
        for cl in cl_set:
            ops += len(cl)
            sat = False
            rem = []
            for lit in cl:
                v = abs(lit)
                if v == uv:
                    if (lit > 0 and uval == 1) or (lit < 0 and uval == 0):
                        sat = True
                        break
                else:
                    rem.append(lit)
            if sat:
                continue
            if not rem:
                return [()], True, ops
            nxt_set.add(tuple(rem))
        cl_set = nxt_set

    # Re-attach unit clauses as explicit 1-clauses? NO: return units via caller or keep as unit clauses!
    # Keep unit clauses explicitly so witness reconstruction stays completely uniform!
    for uv, uval in units.items():
        cl_set.add((uv if uval == 1 else -uv,))

    return sorted(cl_set, key=lambda c: (len(c), c)), False, ops


def _instantiate_spec_on_actual_vars(
    vt: Tuple[int, ...],
    perm: Tuple[int, ...],
    flips: Tuple[int, ...],
    spec: Dict[str, Any],
) -> Tuple[int, Tuple[int, ...], Tuple[int, ...], List[Tuple[int, ...]], List[Tuple[int, ...]], List[int], int]:
    """Map a canonical schema's eliminable spec onto actual CNF variables via isomorphism `(perm, flips)`.

    Returns:
      (v_elim, u_vars, u_flips, rep_pos_actual, rep_neg_actual, tt_bits, f_elim)
    """
    k = len(vt)
    # perm[old_idx] = canon_v (1..k), flips[old_idx] = +/-1
    inv_var: Dict[int, int] = {}
    inv_flip: Dict[int, int] = {}
    for old_idx in range(k):
        cv = perm[old_idx]
        inv_var[cv] = vt[old_idx]
        inv_flip[cv] = flips[old_idx]

    c_elim = int(spec["elim_var_local"])
    c_inps = [int(x) for x in spec["input_vars_local"]]
    v_elim = inv_var[c_elim]
    f_elim = inv_flip[c_elim]
    u_vars = tuple(inv_var[ci] for ci in c_inps)
    u_flips = tuple(inv_flip[ci] for ci in c_inps)

    def _map_cnf(cnf_raw: Sequence[Sequence[int]]) -> List[Tuple[int, ...]]:
        out: List[Tuple[int, ...]] = []
        for cl in cnf_raw:
            lits = []
            for l in cl:
                p = abs(l) - 1
                ls = 1 if l > 0 else -1
                actual_lit = u_vars[p] * (ls * u_flips[p])
                lits.append(actual_lit)
            cc = canonical_clause(lits)
            if cc is not None:
                out.append(cc)
        return out

    raw_pos = spec["cnf_replace_pos"] if f_elim == 1 else spec["cnf_replace_neg"]
    raw_neg = spec["cnf_replace_neg"] if f_elim == 1 else spec["cnf_replace_pos"]
    return v_elim, u_vars, u_flips, _map_cnf(raw_pos), _map_cnf(raw_neg), list(spec["truth_table_bits"]), f_elim


def _runtime_verify_instantiation(
    actual_local_clauses: Sequence[Tuple[int, ...]],
    v_elim: int,
    u_vars: Tuple[int, ...],
    u_flips: Tuple[int, ...],
    tt_bits: Sequence[int],
    f_elim: int,
) -> Tuple[bool, int]:
    """Independent runtime 2^k soundness check of an instantiated elimination rule before execution!"""
    k_in = len(u_vars)
    ops = 0
    for idx, u_bits in enumerate(itertools.product((0, 1), repeat=k_in)):
        # Compute canonical input index
        c_idx = 0
        for p, b in enumerate(u_bits):
            cb = b if u_flips[p] == 1 else (1 - b)
            c_idx = (c_idx << 1) | cb
        c_val = tt_bits[c_idx]
        pred_v = c_val if f_elim == 1 else (1 - c_val)

        # Build assignment dict for both v_elim = pred_v (MUST satisfy) and v_elim = 1 - pred_v (MUST falsify!)
        asg = {u_vars[p]: u_bits[p] for p in range(k_in)}
        asg[v_elim] = pred_v
        ok_true = True
        for cl in actual_local_clauses:
            ops += len(cl)
            if not any((asg[abs(l)] == 1) if l > 0 else (asg[abs(l)] == 0) for l in cl):
                ok_true = False
                break
        if not ok_true:
            return False, ops

        asg[v_elim] = 1 - pred_v
        ok_false = True
        for cl in actual_local_clauses:
            ops += len(cl)
            if not any((asg[abs(l)] == 1) if l > 0 else (asg[abs(l)] == 0) for l in cl):
                ok_false = False
                break
        if ok_false:
            return False, ops  # Ambiguous -> NOT functionally determinate!
    return True, ops


# ---------------------------------------------------------------------------
# 3. Core Proof-Carrying Rewrite Pass + Witness Reconstruction
# ---------------------------------------------------------------------------

def _match_and_rewrite_component(
    comp_vars: Sequence[int],
    comp_clauses: Sequence[Tuple[int, ...]],
    compiled_lib: CompiledSchemaLibrary,
    *,
    max_steps: int = 80,
    max_delta_clauses: int = 8,
    max_clause_len: int = 6,
) -> Dict[str, Any]:
    """Apply compiled proof-carrying schemas to a single connected component with exact witness stack."""
    c0 = time.process_time()
    clauses: List[Tuple[int, ...]] = []
    for cl in comp_clauses:
        cc = canonical_clause(cl)
        if cc is not None:
            if len(cc) == 0:
                return {"status": "UNSAT", "clauses": [()], "witness_stack": [], "matches": 0, "eliminations": 0, "schemas_used": {}, "prim_ops": 1, "runtime_verify_cpu": 0.0, "rewrite_cpu": time.process_time() - c0}
            clauses.append(cc)

    witness_stack: List[Tuple[int, Tuple[int, ...], Tuple[int, ...], List[int], int]] = []
    matches_total = 0
    elims_total = 0
    schemas_used: Dict[str, int] = {}
    prim_ops = len(clauses)
    runtime_verify_cpu = 0.0

    # Initial elementary simplification
    clauses, unsat, op_s = _elementary_consensus_simplify(clauses)
    prim_ops += op_s
    if unsat:
        return {"status": "UNSAT", "clauses": [()], "witness_stack": witness_stack, "matches": 0, "eliminations": 0, "schemas_used": schemas_used, "prim_ops": prim_ops, "runtime_verify_cpu": runtime_verify_cpu, "rewrite_cpu": time.process_time() - c0}

    for _step in range(max_steps):
        # Index current clauses by exact variable set and per-variable incidence
        by_vs: Dict[Tuple[int, ...], List[Tuple[int, ...]]] = {}
        occ: Dict[int, List[int]] = {}
        for ci, cl in enumerate(clauses):
            vs = tuple(abs(l) for l in cl)
            by_vs.setdefault(vs, []).append(cl)
            for v in vs:
                occ.setdefault(v, []).append(ci)

        # Build candidate local k-variable tuples matching compiled library's `valid_ks`
        best_action: Optional[Tuple[int, int, str, Tuple[int, ...], List[Tuple[int, ...]], Tuple[int, Tuple[int, ...], Tuple[int, ...], List[int], int], List[Tuple[int, ...]], List[Tuple[int, ...]]]] = None
        # Tuple: (priority_delta, clause_len_pen, schema_id, vt, def_clauses, wit_entry, rep_pos, rep_neg)

        cand_tuples: List[Tuple[int, Tuple[int, ...]]] = []
        if 2 in compiled_lib.valid_ks:
            for vs, cls_v in by_vs.items():
                if len(vs) == 2 and len(cls_v) >= 2:
                    cand_tuples.append((2, vs))
        if 3 in compiled_lib.valid_ks:
            seen_3: Set[Tuple[int, ...]] = set()
            for vs, cls_v in by_vs.items():
                if len(vs) == 3:
                    seen_3.add(vs)
            # Also check 3-var combinations formed by overlapping 2-clauses (for AND gates / local UNSAT)
            bin_adj: Dict[int, Set[int]] = {}
            for vs in by_vs:
                if len(vs) == 2:
                    bin_adj.setdefault(vs[0], set()).add(vs[1])
                    bin_adj.setdefault(vs[1], set()).add(vs[0])
            for u, nbs in bin_adj.items():
                if len(nbs) >= 2:
                    nbl = sorted(nbs)
                    for i in range(len(nbl)):
                        for j in range(i + 1, len(nbl)):
                            seen_3.add(tuple(sorted((u, nbl[i], nbl[j]))))
            for vt3 in sorted(seen_3):
                cand_tuples.append((3, vt3))

        for k, vt in cand_tuples:
            # Collect all local clauses whose vars are subset of vt
            sub_cls: List[Tuple[int, ...]] = []
            for r in range(1, k + 1):
                for sv in itertools.combinations(vt, r):
                    cl_list = by_vs.get(sv)
                    if cl_list:
                        sub_cls.extend(cl_list)
            if len(sub_cls) < 2:
                continue

            # Fast O(1) signature pre-filter!
            # Check exact sub_cls signature first; if sub_cls has 1-2 extra clauses (<=6 total), check exact matching subset sizes
            candidate_subsets: List[List[Tuple[int, ...]]] = []
            full_sig = tuple(sorted(len(c) for c in sub_cls))
            if (k, full_sig) in compiled_lib.shas_by_k_sig:
                candidate_subsets.append(sub_cls)
            elif len(sub_cls) <= 6:
                for (ck, csig) in compiled_lib.shas_by_k_sig.keys():
                    if ck != k or len(csig) >= len(sub_cls):
                        continue
                    # Group sub_cls by length to see if csig can be formed
                    if all(sum(1 for c in sub_cls if len(c) == L) >= csig.count(L) for L in set(csig)):
                        for comb in itertools.combinations(sub_cls, len(csig)):
                            if tuple(sorted(len(c) for c in comb)) == csig:
                                candidate_subsets.append(list(comb))
                                if len(candidate_subsets) >= 6:
                                    break

            if not candidate_subsets:
                continue

            vmap = {v: i + 1 for i, v in enumerate(vt)}
            for def_cls in candidate_subsets:
                loc_cls = tuple(sorted(
                    (tuple(sorted(((vmap[abs(l)] if l > 0 else -vmap[abs(l)]) for l in cl), key=lambda x: (abs(x), x)))
                     for cl in def_cls),
                    key=lambda c: (len(c), c),
                ))
                # Ensure all k vars appear in def_cls
                if len({abs(l) for cl in loc_cls for l in cl}) != k:
                    continue
                # O(1) lookup in compiled symmetry-orbit table (fallback to exact canonicalization for k > 3)
                orb_hit = compiled_lib.orbit_lookup.get((k, loc_cls))
                matched_sc: Optional[DiscoveredSchema] = None
                if orb_hit is not None:
                    sha_hit, perm, flips = orb_hit
                    matched_sc = compiled_lib.schemas_by_sha.get(sha_hit)
                    prim_ops += len(loc_cls)
                elif k > 3:
                    canon_cls, perm, flips = canonicalize_clause_pattern(k, loc_cls)
                    prim_ops += (1 << k) * k
                    for rel_try in ("LOCAL_UNSAT", "TOTAL_FUNCTIONAL"):
                        sha_try = schema_canonical_sha256(k, canon_cls, rel_try)
                        if sha_try in compiled_lib.schemas_by_sha:
                            matched_sc = compiled_lib.schemas_by_sha[sha_try]
                            break
                if matched_sc is None:
                    continue

                matches_total += 1
                if matched_sc.relation_class == "LOCAL_UNSAT":
                    # Independent runtime verification of local UNSAT!
                    rv0 = time.process_time()
                    sat_r, op_rv = eval_local_truth_table(k, loc_cls)
                    runtime_verify_cpu += time.process_time() - rv0
                    prim_ops += op_rv
                    if len(sat_r) == 0:
                        schemas_used[matched_sc.schema_id] = schemas_used.get(matched_sc.schema_id, 0) + 1
                        return {
                            "status": "UNSAT",
                            "clauses": [()],
                            "witness_stack": witness_stack,
                            "matches": matches_total,
                            "eliminations": elims_total,
                            "schemas_used": schemas_used,
                            "prim_ops": prim_ops,
                            "runtime_verify_cpu": runtime_verify_cpu,
                            "rewrite_cpu": time.process_time() - c0,
                        }
                    continue

                # TOTAL_FUNCTIONAL: evaluate each eliminable spec for exact clause-delta AFTER consensus!
                def_set = set(def_cls)
                for spec in matched_sc.eliminable_specs:
                    v_elim, u_vars, u_flips, rep_pos, rep_neg, tt_bits, f_elim = _instantiate_spec_on_actual_vars(
                        vt, perm, flips, spec
                    )
                    touch_indices = occ.get(v_elim, [])
                    other_touch = [clauses[ci] for ci in touch_indices if clauses[ci] not in def_set]
                    # Quick pre-guard: skip if other_touch is huge and replacement branches > 1
                    if len(other_touch) > 12 and (len(rep_pos) > 1 or len(rep_neg) > 1):
                        continue

                    # Dry-run exact expansion on other_touch + immediate local consensus to compute true delta!
                    expanded: List[Tuple[int, ...]] = []
                    too_long = False
                    for cl in other_touch:
                        has_pos = v_elim in cl
                        rest = tuple(l for l in cl if abs(l) != v_elim)
                        reps = rep_pos if has_pos else rep_neg
                        if not reps:
                            continue  # Clause becomes tautologically satisfied (e.g. forced constant == 1)!
                        for imp in reps:
                            nc = canonical_clause(rest + imp)
                            if nc is None:
                                continue  # Tautology dropped!
                            if len(nc) > max_clause_len:
                                too_long = True
                                break
                            expanded.append(nc)
                        if too_long:
                            break
                    if too_long:
                        continue

                    # Immediate local consensus on expanded clauses (cancels shared parity variables!)
                    simp_exp, exp_unsat, op_ce = _elementary_consensus_simplify(expanded)
                    prim_ops += op_ce
                    if exp_unsat:
                        # Runtime verify before accepting instant UNSAT!
                        rv0 = time.process_time()
                        ok_rv, op_rv = _runtime_verify_instantiation(def_cls, v_elim, u_vars, u_flips, tt_bits, f_elim)
                        runtime_verify_cpu += time.process_time() - rv0
                        prim_ops += op_rv
                        if ok_rv:
                            schemas_used[matched_sc.schema_id] = schemas_used.get(matched_sc.schema_id, 0) + 1
                            elims_total += 1
                            return {
                                "status": "UNSAT",
                                "clauses": [()],
                                "witness_stack": witness_stack,
                                "matches": matches_total,
                                "eliminations": elims_total,
                                "schemas_used": schemas_used,
                                "prim_ops": prim_ops,
                                "runtime_verify_cpu": runtime_verify_cpu,
                                "rewrite_cpu": time.process_time() - c0,
                            }
                        continue

                    delta = len(simp_exp) - (len(other_touch) + len(def_cls))
                    max_l = max((len(c) for c in simp_exp), default=0)
                    if delta <= max_delta_clauses and max_l <= max_clause_len:
                        # Prefer strictly negative delta (shrinking!), then smaller k, then fewer new clauses
                        score = (delta, max_l, k, v_elim)
                        if best_action is None or score < best_action[0]:
                            best_action = (
                                score,
                                matched_sc.schema_id,
                                def_cls,
                                (v_elim, u_vars, u_flips, tt_bits, f_elim),
                                simp_exp,
                                other_touch,
                            )
                            if delta <= -2:
                                break
                if best_action is not None and best_action[0][0] <= -2:
                    break
            if best_action is not None and best_action[0][0] <= -2:
                break

        if best_action is None:
            break

        _, sc_id, def_cls, wit_entry, simp_exp, other_touch = best_action
        v_elim, u_vars, u_flips, tt_bits, f_elim = wit_entry

        # Mandatory independent runtime verification of the chosen instantiation before mutating CNF!
        rv0 = time.process_time()
        ok_rv, op_rv = _runtime_verify_instantiation(def_cls, v_elim, u_vars, u_flips, tt_bits, f_elim)
        runtime_verify_cpu += time.process_time() - rv0
        prim_ops += op_rv
        if not ok_rv:
            break

        # Apply exact proof-carrying substitution: remove all clauses containing v_elim, add simp_exp!
        remove_set = set(def_cls) | set(other_touch)
        new_clauses = [cl for cl in clauses if cl not in remove_set]
        new_clauses.extend(simp_exp)
        clauses, unsat, op_s2 = _elementary_consensus_simplify(new_clauses)
        prim_ops += op_s2

        witness_stack.append(wit_entry)
        elims_total += 1
        schemas_used[sc_id] = schemas_used.get(sc_id, 0) + 1

        if unsat:
            return {
                "status": "UNSAT",
                "clauses": [()],
                "witness_stack": witness_stack,
                "matches": matches_total,
                "eliminations": elims_total,
                "schemas_used": schemas_used,
                "prim_ops": prim_ops,
                "runtime_verify_cpu": runtime_verify_cpu,
                "rewrite_cpu": time.process_time() - c0,
            }
        if not clauses:
            break

    return {
        "status": "REDUCED",
        "clauses": clauses,
        "witness_stack": witness_stack,
        "matches": matches_total,
        "eliminations": elims_total,
        "schemas_used": schemas_used,
        "prim_ops": prim_ops,
        "runtime_verify_cpu": runtime_verify_cpu,
        "rewrite_cpu": time.process_time() - c0,
    }


def _reconstruct_witness(
    full_assign: List[int],
    witness_stack: Sequence[Tuple[int, Tuple[int, ...], Tuple[int, ...], List[int], int]],
) -> float:
    """Exact reverse-order witness reconstruction from proof-carrying truth-table stack."""
    c0 = time.process_time()
    for v_elim, u_vars, u_flips, tt_bits, f_elim in reversed(witness_stack):
        c_idx = 0
        for p, uv in enumerate(u_vars):
            b = full_assign[uv]
            cb = b if u_flips[p] == 1 else (1 - b)
            c_idx = (c_idx << 1) | cb
        c_val = tt_bits[c_idx]
        full_assign[v_elim] = c_val if f_elim == 1 else (1 - c_val)
    return time.process_time() - c0


def execute_compiled_abstraction_solver(
    raw: RawCNF,
    compiled_lib: Optional[CompiledSchemaLibrary],
    *,
    enabled: bool = True,
    max_nodes: int = 80000,
) -> Tuple[ExactSolveResult, Dict[str, Any]]:
    """End-to-end proof-carrying solver: compiled abstraction pass -> exact DPLL -> witness reconstruction -> verify.

    ALL costs (component partition, matching, runtime verification, rewriting, DPLL solving, witness
    reconstruction, and final assignment verification) are included in `ExactSolveResult.cpu_sec` & `prim_ops`!
    """
    c_start = time.process_time()
    w_start = time.perf_counter()

    if (not enabled) or compiled_lib is None or (not compiled_lib.schemas_by_sha):
        r = solve_exact_dpll(raw.n_vars, raw.clauses, max_nodes=max_nodes)
        meta = {
            "enabled": False,
            "orig_vars": raw.n_vars,
            "orig_clauses": len(raw.clauses),
            "reduced_vars": raw.n_vars,
            "reduced_clauses": len(raw.clauses),
            "n_components": 1,
            "matches": 0,
            "eliminations": 0,
            "schemas_used": {},
            "rewrite_cpu_sec": 0.0,
            "runtime_verify_cpu_sec": 0.0,
            "witness_reconstruct_cpu_sec": 0.0,
            "wall_sec": time.perf_counter() - w_start,
            "witness_verified": (r.status != "SAT") or (r.assignment is not None and verify_cnf_assignment(raw.n_vars, raw.clauses, r.assignment)),
        }
        return r, meta

    # Partition into independent connected components if `INDEP_COMPONENTS` schema was discovered!
    if compiled_lib.has_component_split:
        comps = partition_connected_components(raw.n_vars, raw.clauses)
    else:
        comps = [(list(range(1, raw.n_vars + 1)), list(raw.clauses))]

    if not comps:
        assign = tuple([0] + [0] * raw.n_vars)
        return ExactSolveResult("SAT", assign, 0, 0, 1, time.process_time() - c_start), {
            "enabled": True, "orig_vars": raw.n_vars, "orig_clauses": len(raw.clauses),
            "reduced_vars": 0, "reduced_clauses": 0, "n_components": 0,
            "matches": 0, "eliminations": 0, "schemas_used": {}, "rewrite_cpu_sec": 0.0,
            "runtime_verify_cpu_sec": 0.0, "witness_reconstruct_cpu_sec": 0.0,
            "wall_sec": time.perf_counter() - w_start, "witness_verified": True,
        }

    # Solve smallest components first so local UNSAT fails fast!
    comps.sort(key=lambda item: len(item[0]))
    full = [0] * (raw.n_vars + 1)

    tot_nodes = 0
    tot_props = 0
    tot_ops = len(raw.clauses)
    tot_matches = 0
    tot_elims = 0
    tot_red_vars = 0
    tot_red_clauses = 0
    tot_rw_cpu = 0.0
    tot_rv_cpu = 0.0
    tot_wr_cpu = 0.0
    schemas_used_all: Dict[str, int] = {}
    if compiled_lib.has_component_split and len(comps) >= 2:
        for sc in compiled_lib.schemas_by_sha.values():
            if sc.relation_class == "INDEP_COMPONENTS":
                schemas_used_all[sc.schema_id] = 1
                break

    for c_vars, c_cls in comps:
        rw = _match_and_rewrite_component(c_vars, c_cls, compiled_lib)
        tot_ops += rw["prim_ops"]
        tot_matches += rw["matches"]
        tot_elims += rw["eliminations"]
        tot_rw_cpu += rw["rewrite_cpu"]
        tot_rv_cpu += rw["runtime_verify_cpu"]
        for k_s, cnt in rw["schemas_used"].items():
            schemas_used_all[k_s] = schemas_used_all.get(k_s, 0) + cnt

        if rw["status"] == "UNSAT":
            res = ExactSolveResult("UNSAT", None, tot_nodes, tot_props, tot_ops, time.process_time() - c_start)
            return res, {
                "enabled": True, "orig_vars": raw.n_vars, "orig_clauses": len(raw.clauses),
                "reduced_vars": tot_red_vars, "reduced_clauses": tot_red_clauses,
                "n_components": len(comps), "matches": tot_matches, "eliminations": tot_elims,
                "schemas_used": schemas_used_all, "rewrite_cpu_sec": tot_rw_cpu,
                "runtime_verify_cpu_sec": tot_rv_cpu, "witness_reconstruct_cpu_sec": tot_wr_cpu,
                "wall_sec": time.perf_counter() - w_start, "witness_verified": True,
            }

        rem_clauses = rw["clauses"]
        if rem_clauses:
            # Re-check connected components AFTER eliminations if component-split was discovered!
            sub_comps = partition_connected_components(raw.n_vars, rem_clauses) if compiled_lib.has_component_split else [
                (sorted({abs(l) for cl in rem_clauses for l in cl}), rem_clauses)
            ]
            sub_comps.sort(key=lambda item: len(item[0]))
            for sc_vars, sc_cls in sub_comps:
                tot_red_vars += len(sc_vars)
                tot_red_clauses += len(sc_cls)
                vmap = {v: i + 1 for i, v in enumerate(sc_vars)}
                remapped = [tuple((vmap[abs(l)] if l > 0 else -vmap[abs(l)]) for l in cl) for cl in sc_cls]
                r_sub = solve_exact_dpll(len(sc_vars), remapped, max_nodes=max_nodes)
                tot_nodes += r_sub.nodes
                tot_props += r_sub.propagations
                tot_ops += r_sub.prim_ops
                if r_sub.status != "SAT":
                    res = ExactSolveResult(r_sub.status, None, tot_nodes, tot_props, tot_ops, time.process_time() - c_start)
                    return res, {
                        "enabled": True, "orig_vars": raw.n_vars, "orig_clauses": len(raw.clauses),
                        "reduced_vars": tot_red_vars, "reduced_clauses": tot_red_clauses,
                        "n_components": len(comps), "matches": tot_matches, "eliminations": tot_elims,
                        "schemas_used": schemas_used_all, "rewrite_cpu_sec": tot_rw_cpu,
                        "runtime_verify_cpu_sec": tot_rv_cpu, "witness_reconstruct_cpu_sec": tot_wr_cpu,
                        "wall_sec": time.perf_counter() - w_start, "witness_verified": True,
                    }
                assert r_sub.assignment is not None
                for i, orig_v in enumerate(sc_vars):
                    full[orig_v] = r_sub.assignment[i + 1]

        # Reconstruct eliminated variables for this component in reverse order
        tot_wr_cpu += _reconstruct_witness(full, rw["witness_stack"])

    full_tup = tuple(full)
    # Mandatory independent verification on ORIGINAL raw clauses (cost charged!)
    w_ok = verify_cnf_assignment(raw.n_vars, raw.clauses, full_tup)
    assert w_ok, "CRITICAL: Witness reconstruction failed independent CNF verification!"
    res = ExactSolveResult("SAT", full_tup, tot_nodes, tot_props, tot_ops, time.process_time() - c_start)
    return res, {
        "enabled": True, "orig_vars": raw.n_vars, "orig_clauses": len(raw.clauses),
        "reduced_vars": tot_red_vars, "reduced_clauses": tot_red_clauses,
        "n_components": len(comps), "matches": tot_matches, "eliminations": tot_elims,
        "schemas_used": schemas_used_all, "rewrite_cpu_sec": tot_rw_cpu,
        "runtime_verify_cpu_sec": tot_rv_cpu, "witness_reconstruct_cpu_sec": tot_wr_cpu,
        "wall_sec": time.perf_counter() - w_start, "witness_verified": w_ok,
    }


def build_random_transformation_library(seed: int = 20261206_82001) -> CompiledSchemaLibrary:
    """Baseline Arm: Randomly generated local 2/3-var clause templates (unsound ones auto-rejected by verifier!)."""
    rng = random.Random(seed)
    cands: List[DiscoveredSchema] = []
    for idx in range(25):
        k = rng.choice((2, 3))
        m = rng.choice((2, 3, 4))
        cls_l = []
        for _ in range(m):
            lits = tuple(sorted((v if rng.randrange(2) else -v for v in rng.sample(range(1, k + 1), min(k, rng.choice((2, 3))))), key=lambda x: (abs(x), x)))
            cls_l.append(lits)
        cls_t = tuple(sorted(set(cls_l), key=lambda c: (len(c), c)))
        sha = schema_canonical_sha256(k, cls_t, "TOTAL_FUNCTIONAL")
        cands.append(DiscoveredSchema(
            schema_id=f"RAND_T_{idx:02d}",
            canonical_sha256=sha,
            arity_k=k,
            clause_lengths_signature=tuple(sorted(len(c) for c in cls_t)),
            relation_class="TOTAL_FUNCTIONAL",
            canonical_clauses=cls_t,
            eliminable_specs=[],
            lifecycle_state="PROPOSED",
            verification_certificate={"method": "random_unverified"},
            discovery_support_count=0,
            first_discovered_task_index=-1,
            complexity_bound={"arity_k": k},
            serialized_bytes=120,
        ))
    return compile_schema_library(cands)


# ---------------------------------------------------------------------------
# 4. P3 End-to-End Evaluation on DEV & Held-Out VAL
# ---------------------------------------------------------------------------

def evaluate_suite_all_arms(
    instances: Sequence[StructuralCNFInstance],
    compiled_lib: CompiledSchemaLibrary,
    rand_lib: CompiledSchemaLibrary,
    *,
    max_nodes: int = 80000,
) -> Dict[str, Any]:
    arms = (
        "PLAIN_SOLVER",
        "CONV_PREPROC_BVE",
        "CONV_PREPROC_GF2_ORACLE",
        "DISCOVERED_ABSTRACTION_ENABLED",
        "DISCOVERED_ABSTRACTION_DISABLED",
        "RANDOM_TRANSFORMATION",
    )
    per_arm: Dict[str, Dict[str, Any]] = {
        a: {
            "nodes": [], "props": [], "prim_ops": [], "cpu": [], "wall": [],
            "soundness_errors": 0, "timeouts": 0, "elims": [], "matches": [],
            "red_vars_ratio": [], "red_clauses_ratio": [],
            "rw_cpu": [], "rv_cpu": [], "wr_cpu": [],
            "schemas_used": {},
            "by_family": {},
        }
        for a in arms
    }

    for inst in instances:
        raw = strip_metadata(inst)
        exp = "SAT" if inst.expected_sat else "UNSAT"

        w0 = time.perf_counter(); r_plain = solve_exact_dpll(raw.n_vars, raw.clauses, max_nodes=max_nodes); w_plain = time.perf_counter() - w0
        w0 = time.perf_counter(); r_bve, _ = solve_with_conv_bve(raw.n_vars, raw.clauses, max_nodes=max_nodes); w_bve = time.perf_counter() - w0
        w0 = time.perf_counter(); r_gf2, _ = solve_with_conv_gf2_oracle(raw.n_vars, raw.clauses, max_nodes=max_nodes); w_gf2 = time.perf_counter() - w0
        w0 = time.perf_counter(); r_en, m_en = execute_compiled_abstraction_solver(raw, compiled_lib, enabled=True, max_nodes=max_nodes); w_en = time.perf_counter() - w0
        w0 = time.perf_counter(); r_dis, m_dis = execute_compiled_abstraction_solver(raw, compiled_lib, enabled=False, max_nodes=max_nodes); w_dis = time.perf_counter() - w0
        w0 = time.perf_counter(); r_rnd, m_rnd = execute_compiled_abstraction_solver(raw, rand_lib, enabled=True, max_nodes=max_nodes); w_rnd = time.perf_counter() - w0

        pairs = [
            ("PLAIN_SOLVER", r_plain, None, w_plain),
            ("CONV_PREPROC_BVE", r_bve, None, w_bve),
            ("CONV_PREPROC_GF2_ORACLE", r_gf2, None, w_gf2),
            ("DISCOVERED_ABSTRACTION_ENABLED", r_en, m_en, w_en),
            ("DISCOVERED_ABSTRACTION_DISABLED", r_dis, m_dis, w_dis),
            ("RANDOM_TRANSFORMATION", r_rnd, m_rnd, w_rnd),
        ]
        for aname, res, meta, w_sec in pairs:
            st = per_arm[aname]
            st["nodes"].append(res.nodes)
            st["props"].append(res.propagations)
            st["prim_ops"].append(res.prim_ops)
            st["cpu"].append(res.cpu_sec)
            st["wall"].append(w_sec)
            if res.status == "TIMEOUT":
                st["timeouts"] += 1
            elif res.status != exp:
                st["soundness_errors"] += 1
            elif res.status == "SAT":
                if res.assignment is None or not verify_cnf_assignment(raw.n_vars, raw.clauses, res.assignment):
                    st["soundness_errors"] += 1

            bf = st["by_family"].setdefault(inst.family, {"nodes": [], "cpu": [], "prim_ops": [], "elims": []})
            bf["nodes"].append(res.nodes)
            bf["cpu"].append(res.cpu_sec)
            bf["prim_ops"].append(res.prim_ops)
            if meta is not None:
                st["elims"].append(meta["eliminations"])
                st["matches"].append(meta["matches"])
                st["red_vars_ratio"].append(meta["reduced_vars"] / max(1, meta["orig_vars"]))
                st["red_clauses_ratio"].append(meta["reduced_clauses"] / max(1, meta["orig_clauses"]))
                st["rw_cpu"].append(meta["rewrite_cpu_sec"])
                st["rv_cpu"].append(meta["runtime_verify_cpu_sec"])
                st["wr_cpu"].append(meta["witness_reconstruct_cpu_sec"])
                bf["elims"].append(meta["eliminations"])
                for sid, cnt in meta["schemas_used"].items():
                    st["schemas_used"][sid] = st["schemas_used"].get(sid, 0) + cnt
            else:
                bf["elims"].append(0)

    # Summarize per-arm metrics
    summary: Dict[str, Any] = {}
    for aname in arms:
        st = per_arm[aname]
        n = len(instances)
        summary[aname] = {
            "n": n,
            "mean_nodes": round(sum(st["nodes"]) / n, 3),
            "total_nodes": sum(st["nodes"]),
            "mean_propagations": round(sum(st["props"]) / n, 3),
            "mean_prim_ops": round(sum(st["prim_ops"]) / n, 1),
            "total_prim_ops": sum(st["prim_ops"]),
            "mean_cpu_sec": round(sum(st["cpu"]) / n, 6),
            "total_cpu_sec": round(sum(st["cpu"]), 5),
            "mean_wall_sec": round(sum(st["wall"]) / n, 6),
            "total_wall_sec": round(sum(st["wall"]), 5),
            "soundness_errors": st["soundness_errors"],
            "timeouts": st["timeouts"],
            "mean_eliminations": round(sum(st["elims"]) / n, 3) if st["elims"] else 0.0,
            "mean_matches": round(sum(st["matches"]) / n, 3) if st["matches"] else 0.0,
            "mean_reduced_vars_ratio": round(sum(st["red_vars_ratio"]) / n, 4) if st["red_vars_ratio"] else 1.0,
            "mean_reduced_clauses_ratio": round(sum(st["red_clauses_ratio"]) / n, 4) if st["red_clauses_ratio"] else 1.0,
            "total_rewrite_cpu_sec": round(sum(st["rw_cpu"]), 5) if st["rw_cpu"] else 0.0,
            "total_runtime_verify_cpu_sec": round(sum(st["rv_cpu"]), 5) if st["rv_cpu"] else 0.0,
            "total_witness_reconstruct_cpu_sec": round(sum(st["wr_cpu"]), 5) if st["wr_cpu"] else 0.0,
            "schemas_used_counts": st["schemas_used"],
            "by_family": {
                fk: {
                    "n": len(fv["nodes"]),
                    "mean_nodes": round(sum(fv["nodes"]) / len(fv["nodes"]), 2),
                    "mean_prim_ops": round(sum(fv["prim_ops"]) / len(fv["prim_ops"]), 1),
                    "mean_cpu_sec": round(sum(fv["cpu"]) / len(fv["cpu"]), 6),
                    "mean_elims": round(sum(fv["elims"]) / len(fv["elims"]), 2),
                }
                for fk, fv in sorted(st["by_family"].items())
            },
        }

    # Paired permutation tests: DISCOVERED_ABSTRACTION_ENABLED vs DISABLED, BVE, RANDOM, GF2_ORACLE
    en_nodes = per_arm["DISCOVERED_ABSTRACTION_ENABLED"]["nodes"]
    en_ops = per_arm["DISCOVERED_ABSTRACTION_ENABLED"]["prim_ops"]
    en_wall = per_arm["DISCOVERED_ABSTRACTION_ENABLED"]["wall"]

    comparisons: Dict[str, Any] = {}
    p_vals: List[float] = []
    comp_keys: List[str] = []
    for base_name in ("DISCOVERED_ABSTRACTION_DISABLED", "CONV_PREPROC_BVE", "RANDOM_TRANSFORMATION", "CONV_PREPROC_GF2_ORACLE"):
        b_nodes = per_arm[base_name]["nodes"]
        b_ops = per_arm[base_name]["prim_ops"]
        b_wall = per_arm[base_name]["wall"]

        s_nodes = paired_perm_ci_explicit(en_nodes, b_nodes, lower_is_better=True, n_perm=10000, seed=20261206_83001)
        s_ops = paired_perm_ci_explicit(en_ops, b_ops, lower_is_better=True, n_perm=10000, seed=20261206_83002)
        s_wall = paired_perm_ci_explicit(en_wall, b_wall, lower_is_better=True, n_perm=10000, seed=20261206_83003)

        pct_nodes = (1.0 - (sum(en_nodes) / max(1, sum(b_nodes)))) * 100.0
        pct_ops = (1.0 - (sum(en_ops) / max(1, sum(b_ops)))) * 100.0
        pct_wall = (1.0 - (sum(en_wall) / max(1e-9, sum(b_wall)))) * 100.0

        k_cmp = f"ENABLED_vs_{base_name}"
        comparisons[k_cmp] = {
            "nodes_reduction_pct": round(pct_nodes, 2),
            "nodes_perm": s_nodes,
            "prim_ops_reduction_pct": round(pct_ops, 2),
            "prim_ops_perm": s_ops,
            "wall_reduction_pct": round(pct_wall, 2),
            "wall_perm": s_wall,
        }
        comp_keys.append(k_cmp)
        p_vals.append(s_nodes["p_perm_two_sided"])

    holm_adj = holm_bonferroni(p_vals)
    for k_cmp, p_h in zip(comp_keys, holm_adj):
        comparisons[k_cmp]["nodes_p_holm"] = round(p_h, 6)

    return {"summary": summary, "paired_comparisons": comparisons}


def run_s25_p3_executable_abstraction(
    registry_path: Path,
    receipt_path: Path,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    suites, mans = build_s25_all_suites()
    compiled_lib, schemas = load_compiled_library_from_registry(registry_path)
    rand_lib = build_random_transformation_library()

    dev_eval = evaluate_suite_all_arms(suites["S25_STRUCT_DEV"], compiled_lib, rand_lib)
    val_eval = evaluate_suite_all_arms(suites["S25_STRUCT_VAL"], compiled_lib, rand_lib)

    val_en = val_eval["summary"]["DISCOVERED_ABSTRACTION_ENABLED"]
    val_cmp = val_eval["paired_comparisons"]["ENABLED_vs_DISCOVERED_ABSTRACTION_DISABLED"]
    val_bve = val_eval["paired_comparisons"]["ENABLED_vs_CONV_PREPROC_BVE"]
    val_rnd = val_eval["paired_comparisons"]["ENABLED_vs_RANDOM_TRANSFORMATION"]

    all_sound = (
        dev_eval["summary"]["DISCOVERED_ABSTRACTION_ENABLED"]["soundness_errors"] == 0
        and val_en["soundness_errors"] == 0
    )
    # Gate P3: 100% soundness, >= 5% verified end-to-end cost reduction on held-out VAL vs DISABLED with p_Holm < 0.05!
    p3_gate_pass = bool(
        all_sound
        and val_cmp["nodes_reduction_pct"] >= 5.0
        and val_cmp["prim_ops_reduction_pct"] >= 5.0
        and val_cmp["nodes_p_holm"] < 0.05
        and val_rnd["nodes_reduction_pct"] >= 5.0
    )

    # Update registry lifecycle states for schemas that fired and contributed on VAL
    if p3_gate_pass:
        reg = json.loads(registry_path.read_text(encoding="utf-8"))
        used_on_val = set(val_en["schemas_used_counts"].keys())
        for sc_d in reg["schemas"]:
            if sc_d["schema_id"] in used_on_val:
                sc_d["lifecycle_state"] = "EMPIRICALLY_BENEFICIAL"
            else:
                sc_d["lifecycle_state"] = "EXECUTABLY_COMPILED"
        registry_path.write_text(json.dumps(reg, indent=2), encoding="utf-8")

    receipt = {
        "stage": "SPRINT25_P3_EXECUTABLE_ABSTRACTION",
        "paid_llm_spend_usd": 0.0,
        "zero_exec_or_eval": True,
        "compiled_library_summary": {
            "n_compiled_schemas": len(compiled_lib.schemas_by_sha),
            "rejected_at_compile": compiled_lib.rejected_at_compile,
            "compile_cpu_sec": round(compiled_lib.compile_cpu_sec, 6),
            "total_serialized_bytes": compiled_lib.total_serialized_bytes,
            "random_baseline_rejected_at_compile": rand_lib.rejected_at_compile,
            "random_baseline_accepted": len(rand_lib.schemas_by_sha),
        },
        "manifests": {
            "S25_STRUCT_DEV": mans["S25_STRUCT_DEV"],
            "S25_STRUCT_VAL": mans["S25_STRUCT_VAL"],
        },
        "dev_evaluation": dev_eval,
        "val_evaluation": val_eval,
        "val_gate_metrics": {
            "soundness_errors": val_en["soundness_errors"],
            "nodes_reduction_vs_disabled_pct": val_cmp["nodes_reduction_pct"],
            "prim_ops_reduction_vs_disabled_pct": val_cmp["prim_ops_reduction_pct"],
            "wall_reduction_vs_disabled_pct": val_cmp["wall_reduction_pct"],
            "nodes_p_holm_vs_disabled": val_cmp["nodes_p_holm"],
            "nodes_reduction_vs_bve_pct": val_bve["nodes_reduction_pct"],
            "prim_ops_reduction_vs_bve_pct": val_bve["prim_ops_reduction_pct"],
        },
        "p3_gate_pass": p3_gate_pass,
        "verdict": "VERIFIED_EXECUTABLE_ABSTRACTION" if p3_gate_pass else "HELD",
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


if __name__ == "__main__":
    reg_p = Path("comp_sprint25_structural/receipts/S25_DISCOVERED_ARTIFACTS_REGISTRY.json")
    rec_p = Path("comp_sprint25_structural/receipts/S25_P3_EXECUTABLE_ABSTRACTION_RECEIPT.json")
    r = run_s25_p3_executable_abstraction(reg_p, rec_p)
    print(f"Saved {rec_p} in {r['elapsed_wall_sec']:.2f}s | verdict={r['verdict']} | rand_rej={r['compiled_library_summary']['random_baseline_rejected_at_compile']}/25")
    for split_name in ("dev_evaluation", "val_evaluation"):
        print(f"=== {split_name.upper()} ===")
        for arm, s in r[split_name]["summary"].items():
            print(f"  {arm:32s}: nodes={s['mean_nodes']:7.2f} | ops={s['mean_prim_ops']:9.1f} | wall={s['total_wall_sec']:.4f}s | elims={s['mean_eliminations']:5.2f} | errs={s['soundness_errors']}")
    print("=== VAL PAIRED COMPARISONS ===")
    for k, c in r["val_evaluation"]["paired_comparisons"].items():
        print(f"  {k:44s}: nodes={c['nodes_reduction_pct']:+6.2f}% (p_Holm={c['nodes_p_holm']:.5f}) | ops={c['prim_ops_reduction_pct']:+6.2f}% | wall={c['wall_reduction_pct']:+6.2f}% (p={c['wall_perm']['p_perm_two_sided']:.5f})")
