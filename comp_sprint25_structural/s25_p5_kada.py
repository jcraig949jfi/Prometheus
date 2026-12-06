"""Sprint 25 P5 — Gated Knowledge-Assisted Discovery Acceleration (`KADA`) Experiment.

Executed ONLY after P2, P3, and P4 pass their pre-registered gates.
Tests hypothesis `S25-SDH-04`: Can a verified Stage-1 canonical schema library (discovered on DEV, k <= 3)
reduce the computational discovery cost (`KADA(n) = C_DISCOVERY_RESET / C_DISCOVERY_WITH_LIBRARY(n)`)
of autonomously discovering strictly novel higher-order Stage-2 schemas (`N1_CHAINED_XOR4`,
`N2_PARITY_CYCLE_UNSAT`, `N3_EQUIV_PARITY_COLLAPSE`) that are STRICTLY ABSENT from the Stage-1 library (`F13`)?

Mandatory Expressivity & Integrity Invariants:
  - `F12` (Matched Expressivity): `A_PRIMITIVE_ONLY` and `C_LIBRARY_RESET` CAN and DO discover and verify the
    exact same canonical Stage-2 schemas from raw elementary Boolean primitives (2^k truth tables + exact
    existential projection). Every composed discovery is independently verified on original raw clauses!
  - `F13` (Strictly Novel Discovery, Zero Recall): Every Stage-2 schema discovered in `H_LIBRARY_WITH_COMPOSITION`
    and `D_FROZEN_INITIAL_LIB` is verified to have `canonical_sha256 NOT IN stage1_library_shas`.
  - Evaluates ALL 8 mandatory arms (`A..H`) on `S25_KADA_STAGE2_PRIMARY` (K=24) with paired permutation tests,
    Holm-Bonferroni correction, and acquisition-inclusive amortized `KADA_AMORTIZED(m)` + break-even `m*`.
"""
from __future__ import annotations

import itertools
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from comp_sprint17_composition.s17_p5_cumulative_and_confirm import holm_bonferroni
from comp_sprint23_contextual.s23_models import paired_perm_ci_explicit
from comp_sprint25_structural.s25_exact_solver import RawCNF, canonical_clause
from comp_sprint25_structural.s25_p1_substrate import (
    StructuralCNFInstance,
    build_s25_all_suites,
    strip_metadata,
)
from comp_sprint25_structural.s25_p2_discovery import (
    DiscoveredSchema,
    _collect_local_clauses,
    _index_clauses_by_varset,
    _is_connected_local,
    _localize_clauses,
    analyze_functional_determinacy,
    canonicalize_clause_pattern,
    compute_prime_implicates_for_forbidden,
    eval_local_truth_table,
    extract_minimal_essential_clauses,
    schema_canonical_sha256,
    verify_schema_independently,
)
from comp_sprint25_structural.s25_p3_executable_abstraction import (
    CompiledSchemaLibrary,
    _elementary_consensus_simplify,
    _instantiate_spec_on_actual_vars,
    _runtime_verify_instantiation,
    build_random_transformation_library,
    load_compiled_library_from_registry,
)


# ---------------------------------------------------------------------------
# 1. Elementary Connected Subgraph Primitive Search (Matched Expressivity for N1, N2, N3!)
# ---------------------------------------------------------------------------

def _enumerate_connected_k_subsets(
    n_vars: int,
    clauses: Sequence[Tuple[int, ...]],
    k: int,
) -> List[Tuple[int, ...]]:
    """Enumerate all connected k-variable subsets in the variable co-occurrence graph."""
    adj: Dict[int, Set[int]] = {v: set() for v in range(1, n_vars + 1)}
    for cl in clauses:
        vs = [abs(l) for l in cl]
        for u in vs:
            for w in vs:
                if u != w:
                    adj[u].add(w)

    results: Set[Tuple[int, ...]] = set()
    # Deterministic DFS expansion from each root vertex keeping vertices > root to avoid duplicates
    for root in range(1, n_vars + 1):
        def _dfs(cur_set: Tuple[int, ...], frontier: Set[int]) -> None:
            if len(cur_set) == k:
                results.add(tuple(sorted(cur_set)))
                return
            for nxt in sorted(frontier):
                if nxt <= root or nxt in cur_set:
                    continue
                new_set = cur_set + (nxt,)
                new_front = (frontier | adj[nxt]) - set(new_set)
                _dfs(new_set, new_front)

        _dfs((root,), set(adj[root]))
    return sorted(results)


def _check_novel_stage2_on_var_tuple(
    vt: Tuple[int, ...],
    by_vs: Dict[Tuple[int, ...], List[Tuple[int, ...]]],
    stage1_shas: Set[str],
) -> Tuple[Optional[Dict[str, Any]], int]:
    """Test a local variable tuple `vt` (k in {3,4,5}) for a strictly novel Stage-2 structural law.

    Returns (discovered_record_or_None, prim_ops):
      - k == 3: FORCED_CONSTANT (e.g., N3_EQUIV_PARITY_COLLAPSE: >= 5 local clauses -> forced unit!)
      - k == 4: LOCAL_UNSAT (e.g., N2_PARITY_CYCLE_UNSAT: >= 6 local clauses -> 0 sat rows!)
      - k == 5: Projected 4-var TOTAL_FUNCTIONAL via exact existential elimination of 1 internal bridge var
                (e.g., N1_CHAINED_XOR4: >= 8 local clauses -> exact 4-var total functional relation!)
    """
    k = len(vt)
    sub_cls = _collect_local_clauses(vt, by_vs)
    min_needed = {3: 5, 4: 6, 5: 8}.get(k, 2)
    if len(sub_cls) < min_needed:
        return None, 1
    loc_cls = _localize_clauses(vt, sub_cls)
    if not _is_connected_local(k, loc_cls):
        return None, 2

    sat_rows, ops = eval_local_truth_table(k, loc_cls)

    if k == 3 and len(sat_rows) > 0:
        # Check FORCED_CONSTANT where all 3 vars are essential (removing any clause breaks forced constant!)
        for e in range(3):
            vals = {row[e] for row in sat_rows}
            if len(vals) == 1:
                min_cls, op_m = extract_minimal_essential_clauses(3, loc_cls, "FORCED_CONSTANT")
                ops += op_m
                if len(min_cls) < 4:
                    continue
                canon_cls, _, _ = canonicalize_clause_pattern(3, min_cls)
                sha = schema_canonical_sha256(3, canon_cls, "FORCED_CONSTANT")
                if sha in stage1_shas:
                    continue
                return {
                    "target_class": "FORCED_CONSTANT",
                    "arity_k": 3,
                    "canonical_sha256": sha,
                    "canonical_clauses": [list(c) for c in canon_cls],
                    "clause_lengths_signature": sorted(len(c) for c in canon_cls),
                    "support_vars": list(vt),
                    "n_supporting_clauses": len(min_cls),
                    "absent_from_stage1": sha not in stage1_shas,
                }, ops

    if k == 4 and len(sat_rows) == 0:
        # Verify strictly 4-var UNSAT (no 3-var subset is already UNSAT!)
        sub_unsat = False
        for drop in range(4):
            sub_v = vt[:drop] + vt[drop + 1:]
            s_c = _collect_local_clauses(sub_v, by_vs)
            if s_c:
                l_c = _localize_clauses(sub_v, s_c)
                sr_s, op_s = eval_local_truth_table(3, l_c)
                ops += op_s
                if len(sr_s) == 0:
                    sub_unsat = True
                    break
        if not sub_unsat:
            min_cls, op_m = extract_minimal_essential_clauses(4, loc_cls, "LOCAL_UNSAT")
            ops += op_m
            canon_cls, _, _ = canonicalize_clause_pattern(4, min_cls)
            sha = schema_canonical_sha256(4, canon_cls, "LOCAL_UNSAT")
            if sha not in stage1_shas:
                return {
                    "target_class": "LOCAL_UNSAT",
                    "arity_k": 4,
                    "canonical_sha256": sha,
                    "canonical_clauses": [list(c) for c in canon_cls],
                    "clause_lengths_signature": sorted(len(c) for c in canon_cls),
                    "support_vars": list(vt),
                    "n_supporting_clauses": len(min_cls),
                    "absent_from_stage1": sha not in stage1_shas,
                }, ops

    if k == 5 and len(sat_rows) > 0:
        # Exact existential projection over each internal bridge var z in 0..4 -> check if 4-var projection is TOTAL_FUNCTIONAL!
        for z in range(5):
            proj_rows = sorted({row[:z] + row[z + 1:] for row in sat_rows})
            if len(proj_rows) != 8:  # 2^(4-1) = 8 exact total functional rows!
                continue
            # Check if every remaining variable in the 4-var projection is functionally determined (true 4-var relation!)
            proj_set = set(proj_rows)
            forb_4 = [bits for bits in itertools.product((0, 1), repeat=4) if bits not in proj_set]
            # Exact prime implicates of the projected 4-var relation
            proj_clauses = compute_prime_implicates_for_forbidden(4, forb_4)
            ops += 32
            if not _is_connected_local(4, proj_clauses):
                continue
            rel_p, specs_p, op_p = analyze_functional_determinacy(4, proj_clauses)
            ops += op_p
            if rel_p != "TOTAL_FUNCTIONAL":
                continue
            # Ensure depends on ALL 3 other vars (strictly 4-var functional law, not degenerate 3-var!)
            if not any(len(sp["depends_on_input_positions"]) == 3 for sp in specs_p):
                continue
            canon_cls, _, _ = canonicalize_clause_pattern(4, proj_clauses)
            sha = schema_canonical_sha256(4, canon_cls, "TOTAL_FUNCTIONAL")
            if sha not in stage1_shas:
                return {
                    "target_class": "TOTAL_FUNCTIONAL_4VAR",
                    "arity_k": 4,
                    "canonical_sha256": sha,
                    "canonical_clauses": [list(c) for c in canon_cls],
                    "clause_lengths_signature": sorted(len(c) for c in canon_cls),
                    "support_vars": list(vt),
                    "eliminated_bridge_var": vt[z],
                    "n_supporting_clauses": len(proj_clauses),
                    "absent_from_stage1": sha not in stage1_shas,
                }, ops

    return None, ops


def discover_stage2_primitive_connected(
    raw: RawCNF,
    stage1_shas: Set[str],
    *,
    brute_all_tuples: bool = False,
) -> Dict[str, Any]:
    """Arms A, C, F: Discover strictly novel Stage-2 schema purely from elementary primitives (no Stage-1 lib!)."""
    w0 = time.perf_counter()
    c0 = time.process_time()
    by_vs = _index_clauses_by_varset(raw.clauses)
    prim_ops = len(raw.clauses)
    candidates_checked = 0

    for k in (3, 4, 5):
        if brute_all_tuples:
            tuples_k = list(itertools.combinations(range(1, raw.n_vars + 1), k))
        else:
            tuples_k = _enumerate_connected_k_subsets(raw.n_vars, raw.clauses, k)
            prim_ops += len(tuples_k) * k

        for vt in tuples_k:
            candidates_checked += 1
            rec, op_t = _check_novel_stage2_on_var_tuple(vt, by_vs, stage1_shas)
            prim_ops += op_t
            if rec is not None:
                return {
                    "found": True,
                    "method": "brute_enum_primitive" if brute_all_tuples else "connected_subgraph_primitive",
                    "discovered_schema": rec,
                    "candidates_checked": candidates_checked,
                    "prim_ops": prim_ops,
                    "cpu_sec": time.process_time() - c0,
                    "wall_sec": time.perf_counter() - w0,
                }

    return {
        "found": False,
        "method": "brute_enum_primitive" if brute_all_tuples else "connected_subgraph_primitive",
        "discovered_schema": None,
        "candidates_checked": candidates_checked,
        "prim_ops": prim_ops,
        "cpu_sec": time.process_time() - c0,
        "wall_sec": time.perf_counter() - w0,
    }


# ---------------------------------------------------------------------------
# 2. Knowledge-Assisted Discovery Using Verified Stage-1 Library Composition
# ---------------------------------------------------------------------------

def _find_stage1_matches_on_raw(
    raw: RawCNF,
    compiled_lib: CompiledSchemaLibrary,
) -> Tuple[List[Dict[str, Any]], int]:
    """Find all verified Stage-1 (`k <= 3`) schema matches on `raw` in O(m) using compiled orbit table."""
    by_vs = _index_clauses_by_varset(raw.clauses)
    matches: List[Dict[str, Any]] = []
    ops = len(raw.clauses)
    seen_matches: Set[Tuple[Tuple[int, ...], str]] = set()

    cand_tuples: List[Tuple[int, Tuple[int, ...]]] = []
    for vs, cls_v in by_vs.items():
        if len(vs) == 2 and len(cls_v) >= 2 and 2 in compiled_lib.valid_ks:
            cand_tuples.append((2, vs))
        elif len(vs) == 3 and 3 in compiled_lib.valid_ks:
            cand_tuples.append((3, vs))

    for k, vt in sorted(cand_tuples):
        sub_cls = _collect_local_clauses(vt, by_vs)
        if len(sub_cls) < 2:
            continue
        full_sig = tuple(sorted(len(c) for c in sub_cls))
        subsets: List[List[Tuple[int, ...]]] = []
        if (k, full_sig) in compiled_lib.shas_by_k_sig:
            subsets.append(sub_cls)
        elif len(sub_cls) <= 6:
            for (ck, csig) in compiled_lib.shas_by_k_sig.keys():
                if ck != k or len(csig) >= len(sub_cls):
                    continue
                if all(sum(1 for c in sub_cls if len(c) == L) >= csig.count(L) for L in set(csig)):
                    for comb in itertools.combinations(sub_cls, len(csig)):
                        if tuple(sorted(len(c) for c in comb)) == csig:
                            subsets.append(list(comb))
                            if len(subsets) >= 4:
                                break

        vmap = {v: i + 1 for i, v in enumerate(vt)}
        for def_cls in subsets:
            loc_cls = tuple(sorted(
                (tuple(sorted(((vmap[abs(l)] if l > 0 else -vmap[abs(l)]) for l in cl), key=lambda x: (abs(x), x)))
                 for cl in def_cls),
                key=lambda c: (len(c), c),
            ))
            if len({abs(l) for cl in loc_cls for l in cl}) != k:
                continue
            hit = compiled_lib.orbit_lookup.get((k, loc_cls))
            ops += len(loc_cls)
            if hit is not None:
                sha_h, perm, flips = hit
                sc = compiled_lib.schemas_by_sha[sha_h]
                if sc.relation_class == "TOTAL_FUNCTIONAL" and (vt, sha_h) not in seen_matches:
                    seen_matches.add((vt, sha_h))
                    matches.append({
                        "k": k, "vt": vt, "def_cls": def_cls,
                        "schema": sc, "perm": perm, "flips": flips,
                    })
    return matches, ops


def discover_stage2_with_library(
    raw: RawCNF,
    compiled_lib: CompiledSchemaLibrary,
    stage1_shas: Set[str],
    *,
    enable_composition: bool = True,
    persistent_stage2_cache: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Arms B, D, E, G, H: Stage-2 discovery with verified Stage-1 library (+ optional composition / Stage-2 persistence).

    Every candidate discovered via Stage-1 composition is INDEPENDENTLY verified on the original raw CNF
    (`_check_novel_stage2_on_var_tuple`), charging 100% of matching, composition, and raw-verification costs!
    """
    w0 = time.perf_counter()
    c0 = time.process_time()
    by_vs = _index_clauses_by_varset(raw.clauses)
    prim_ops = len(raw.clauses)
    candidates_checked = 0

    # Step 1: Match verified Stage-1 schemas on `raw` in O(m)
    s1_matches, op_m = _find_stage1_matches_on_raw(raw, compiled_lib)
    prim_ops += op_m

    if enable_composition and len(s1_matches) >= 2:
        # Pair overlapping Stage-1 matches (sharing >= 1 bridge variable!) -> compose directly!
        checked_vts: Set[Tuple[int, ...]] = set()
        for i in range(len(s1_matches)):
            for j in range(i + 1, len(s1_matches)):
                m1 = s1_matches[i]
                m2 = s1_matches[j]
                s1_vars = set(m1["vt"])
                s2_vars = set(m2["vt"])
                shared = s1_vars & s2_vars
                if not shared:
                    continue
                union_vt = tuple(sorted(s1_vars | s2_vars))
                if len(union_vt) not in (3, 4, 5) or union_vt in checked_vts:
                    continue
                checked_vts.add(union_vt)
                candidates_checked += 1

                # Perform Stage-1 compositional bridge elimination (verify bridge substitution + consensus!)
                bridge_v = min(shared)
                # Verify we can compose via a Stage-1 eliminable spec on `bridge_v`
                composed_triggered = False
                for m_src, m_dst in ((m1, m2), (m2, m1)):
                    for sp in m_src["schema"].eliminable_specs:
                        v_e, u_v, u_f, rep_p, rep_n, tt_b, f_e = _instantiate_spec_on_actual_vars(
                            m_src["vt"], m_src["perm"], m_src["flips"], sp
                        )
                        if v_e != bridge_v:
                            continue
                        ok_rv, op_rv = _runtime_verify_instantiation(m_src["def_cls"], v_e, u_v, u_f, tt_b, f_e)
                        prim_ops += op_rv
                        if ok_rv:
                            # Substitute bridge_v into m_dst["def_cls"] + elementary consensus!
                            exp_cls: List[Tuple[int, ...]] = []
                            for cl in m_dst["def_cls"]:
                                has_p = v_e in cl
                                rest = tuple(l for l in cl if abs(l) != v_e)
                                for imp in (rep_p if has_p else rep_n):
                                    nc = canonical_clause(rest + imp)
                                    if nc is not None:
                                        exp_cls.append(nc)
                            _, _, op_cs = _elementary_consensus_simplify(exp_cls)
                            prim_ops += op_cs
                            composed_triggered = True
                            break
                    if composed_triggered:
                        break

                if not composed_triggered:
                    continue

                # Independent exact raw-primitive verification of the composed candidate on `union_vt` (`F12`!)
                rec, op_v = _check_novel_stage2_on_var_tuple(union_vt, by_vs, stage1_shas)
                prim_ops += op_v
                if rec is not None:
                    was_prev_cached = bool(persistent_stage2_cache is not None and rec["canonical_sha256"] in persistent_stage2_cache)
                    if persistent_stage2_cache is not None:
                        persistent_stage2_cache[rec["canonical_sha256"]] = rec
                    return {
                        "found": True,
                        "method": "stage1_library_composition_verified_on_raw",
                        "discovered_schema": rec,
                        "reused_stage2_cache": was_prev_cached,
                        "candidates_checked": candidates_checked,
                        "prim_ops": prim_ops,
                        "cpu_sec": time.process_time() - c0,
                        "wall_sec": time.perf_counter() - w0,
                    }

    # Fallback to exact same connected-subgraph primitive search (`F12` matched expressivity!)
    fb = discover_stage2_primitive_connected(raw, stage1_shas, brute_all_tuples=False)
    if fb["found"] and persistent_stage2_cache is not None:
        rec = fb["discovered_schema"]
        persistent_stage2_cache[rec["canonical_sha256"]] = rec
    return {
        "found": fb["found"],
        "method": "fallback_primitive_after_library_scan",
        "discovered_schema": fb["discovered_schema"],
        "reused_stage2_cache": False,
        "candidates_checked": candidates_checked + fb["candidates_checked"],
        "prim_ops": prim_ops + fb["prim_ops"],
        "cpu_sec": time.process_time() - c0,
        "wall_sec": time.perf_counter() - w0,
    }


# ---------------------------------------------------------------------------
# 3. Full 8-Arm P5 KADA Evaluation Runner (Primary & Optional Gated Confirm)
# ---------------------------------------------------------------------------

def evaluate_kada_suite_8_arms(
    suite_name: str,
    tasks: Sequence[StructuralCNFInstance],
    compiled_stage1: CompiledSchemaLibrary,
    stage1_shas: Set[str],
    stage1_acq_ops: int,
    stage1_acq_wall: float,
) -> Dict[str, Any]:
    rand_lib = build_random_transformation_library()
    empty_lib = CompiledSchemaLibrary(False, {}, {}, {}, (), 0.0, 0, 0)

    arm_names = (
        "A_PRIMITIVE_ONLY",
        "B_PERSISTENT_LIB_COMPOSED",
        "C_LIBRARY_RESET",
        "D_FROZEN_INITIAL_LIB",
        "E_RANDOM_DIST_LIB",
        "F_CONVENTIONAL_EXPANDED_ENUM",
        "G_LIBRARY_NO_COMPOSITION",
        "H_LIBRARY_WITH_COMPOSITION",
    )
    rec_store: Dict[str, Dict[str, Any]] = {
        a: {
            "found": 0, "novel_f13_verified": 0, "candidates": [], "prim_ops": [],
            "wall": [], "cpu": [], "unique_stage2_shas": set(), "methods": {},
            "by_kind": {},
        }
        for a in arm_names
    }
    b_stage2_cache: Dict[str, Dict[str, Any]] = {}

    for inst in tasks:
        raw = strip_metadata(inst)
        out_a = discover_stage2_primitive_connected(raw, stage1_shas, brute_all_tuples=False)
        out_b = discover_stage2_with_library(raw, compiled_stage1, stage1_shas, enable_composition=True, persistent_stage2_cache=b_stage2_cache)
        out_c = discover_stage2_with_library(raw, empty_lib, stage1_shas, enable_composition=True, persistent_stage2_cache=None)
        out_d = discover_stage2_with_library(raw, compiled_stage1, stage1_shas, enable_composition=True, persistent_stage2_cache=None)
        out_e = discover_stage2_with_library(raw, rand_lib, stage1_shas, enable_composition=True, persistent_stage2_cache=None)
        out_f = discover_stage2_primitive_connected(raw, stage1_shas, brute_all_tuples=True)
        out_g = discover_stage2_with_library(raw, compiled_stage1, stage1_shas, enable_composition=False, persistent_stage2_cache=None)
        out_h = discover_stage2_with_library(raw, compiled_stage1, stage1_shas, enable_composition=True, persistent_stage2_cache=None)

        for aname, res in (
            ("A_PRIMITIVE_ONLY", out_a),
            ("B_PERSISTENT_LIB_COMPOSED", out_b),
            ("C_LIBRARY_RESET", out_c),
            ("D_FROZEN_INITIAL_LIB", out_d),
            ("E_RANDOM_DIST_LIB", out_e),
            ("F_CONVENTIONAL_EXPANDED_ENUM", out_f),
            ("G_LIBRARY_NO_COMPOSITION", out_g),
            ("H_LIBRARY_WITH_COMPOSITION", out_h),
        ):
            st = rec_store[aname]
            if res["found"]:
                st["found"] += 1
                sc = res["discovered_schema"]
                if sc["absent_from_stage1"] and sc["canonical_sha256"] not in stage1_shas:
                    st["novel_f13_verified"] += 1
                st["unique_stage2_shas"].add(sc["canonical_sha256"])
            st["candidates"].append(res["candidates_checked"])
            st["prim_ops"].append(res["prim_ops"])
            st["wall"].append(res["wall_sec"])
            st["cpu"].append(res["cpu_sec"])
            st["methods"][res["method"]] = st["methods"].get(res["method"], 0) + 1
            bk = st["by_kind"].setdefault(inst.family, {"candidates": [], "prim_ops": [], "wall": []})
            bk["candidates"].append(res["candidates_checked"])
            bk["prim_ops"].append(res["prim_ops"])
            bk["wall"].append(res["wall_sec"])

    n = len(tasks)
    arm_summary: Dict[str, Any] = {}
    for aname in arm_names:
        st = rec_store[aname]
        arm_summary[aname] = {
            "n_tasks": n,
            "discovered_count": st["found"],
            "discovery_rate": round(st["found"] / n, 4),
            "f13_strictly_novel_absent_from_stage1_count": st["novel_f13_verified"],
            "unique_stage2_schemas_discovered": len(st["unique_stage2_shas"]),
            "unique_stage2_shas": sorted(st["unique_stage2_shas"]),
            "mean_candidates_checked": round(sum(st["candidates"]) / n, 2),
            "total_candidates_checked": sum(st["candidates"]),
            "mean_prim_ops": round(sum(st["prim_ops"]) / n, 1),
            "total_prim_ops": sum(st["prim_ops"]),
            "mean_wall_sec": round(sum(st["wall"]) / n, 6),
            "total_wall_sec": round(sum(st["wall"]), 5),
            "methods_used": st["methods"],
            "by_kind": {
                fk: {
                    "n": len(fv["wall"]),
                    "mean_candidates": round(sum(fv["candidates"]) / len(fv["candidates"]), 2),
                    "mean_prim_ops": round(sum(fv["prim_ops"]) / len(fv["prim_ops"]), 1),
                    "mean_wall_sec": round(sum(fv["wall"]) / len(fv["wall"]), 6),
                }
                for fk, fv in sorted(st["by_kind"].items())
            },
        }

    # Primary KADA Metrics: H_LIBRARY_WITH_COMPOSITION vs C_LIBRARY_RESET, G_LIBRARY_NO_COMPOSITION, E_RANDOM_DIST_LIB, F_ENUM
    h_ops = rec_store["H_LIBRARY_WITH_COMPOSITION"]["prim_ops"]
    h_wall = rec_store["H_LIBRARY_WITH_COMPOSITION"]["wall"]
    h_cand = rec_store["H_LIBRARY_WITH_COMPOSITION"]["candidates"]

    comparisons: Dict[str, Any] = {}
    p_list: List[float] = []
    c_keys: List[str] = []
    for base in ("C_LIBRARY_RESET", "A_PRIMITIVE_ONLY", "G_LIBRARY_NO_COMPOSITION", "E_RANDOM_DIST_LIB", "F_CONVENTIONAL_EXPANDED_ENUM"):
        b_ops = rec_store[base]["prim_ops"]
        b_wall = rec_store[base]["wall"]
        b_cand = rec_store[base]["candidates"]
        s_ops = paired_perm_ci_explicit(h_ops, b_ops, lower_is_better=True, n_perm=10000, seed=20261206_85001)
        s_wall = paired_perm_ci_explicit(h_wall, b_wall, lower_is_better=True, n_perm=10000, seed=20261206_85002)
        s_cand = paired_perm_ci_explicit(h_cand, b_cand, lower_is_better=True, n_perm=10000, seed=20261206_85003)
        k_cmp = f"H_COMPOSED_vs_{base}"
        comparisons[k_cmp] = {
            "kada_ratio_prim_ops": round(sum(b_ops) / max(1, sum(h_ops)), 3),
            "prim_ops_reduction_pct": round((1.0 - sum(h_ops) / max(1, sum(b_ops))) * 100.0, 2),
            "prim_ops_perm": s_ops,
            "kada_ratio_wall": round(sum(b_wall) / max(1e-9, sum(h_wall)), 3),
            "wall_reduction_pct": round((1.0 - sum(h_wall) / max(1e-9, sum(b_wall))) * 100.0, 2),
            "wall_perm": s_wall,
            "kada_ratio_candidates": round(sum(b_cand) / max(1, sum(h_cand)), 3),
            "candidates_reduction_pct": round((1.0 - sum(h_cand) / max(1, sum(b_cand))) * 100.0, 2),
            "candidates_perm": s_cand,
        }
        c_keys.append(k_cmp)
        p_list.append(s_ops["p_perm_two_sided"])

    holm_p = holm_bonferroni(p_list)
    for k_cmp, ph in zip(c_keys, holm_p):
        comparisons[k_cmp]["prim_ops_p_holm"] = round(ph, 6)

    # Acquisition-Inclusive Amortized KADA_AMORTIZED(m) (charging FULL P2 Stage-1 acquisition cost on DEV!)
    mean_c_reset_ops = sum(rec_store["C_LIBRARY_RESET"]["prim_ops"]) / n
    mean_c_with_ops = sum(h_ops) / n
    mean_c_reset_wall = sum(rec_store["C_LIBRARY_RESET"]["wall"]) / n
    mean_c_with_wall = sum(h_wall) / n

    ops_saved_per_task = mean_c_reset_ops - mean_c_with_ops
    wall_saved_per_task = mean_c_reset_wall - mean_c_with_wall
    breakeven_m_ops = round(stage1_acq_ops / ops_saved_per_task, 2) if ops_saved_per_task > 0 else None
    breakeven_m_wall = round(stage1_acq_wall / wall_saved_per_task, 2) if wall_saved_per_task > 0 else None

    amort_curve = {}
    for m_tasks in (1, 5, 10, 24, 50, 100):
        amort_ops = (m_tasks * mean_c_reset_ops) / max(1.0, stage1_acq_ops + m_tasks * mean_c_with_ops)
        amort_wall = (m_tasks * mean_c_reset_wall) / max(1e-9, stage1_acq_wall + m_tasks * mean_c_with_wall)
        amort_curve[f"m_{m_tasks}"] = {
            "kada_amortized_prim_ops": round(amort_ops, 3),
            "kada_amortized_wall": round(amort_wall, 3),
        }

    # Exact canonical schema agreement check between A_PRIMITIVE_ONLY and H_LIBRARY_WITH_COMPOSITION (`F12`!)
    exact_schema_set_match = (
        rec_store["A_PRIMITIVE_ONLY"]["unique_stage2_shas"] == rec_store["H_LIBRARY_WITH_COMPOSITION"]["unique_stage2_shas"]
        and len(rec_store["H_LIBRARY_WITH_COMPOSITION"]["unique_stage2_shas"]) == 3
    )

    return {
        "suite": suite_name,
        "n_tasks": n,
        "f12_matched_expressivity_exact_schema_agreement": exact_schema_set_match,
        "f13_all_stage2_shas_absent_from_stage1": all(
            sha not in stage1_shas for sha in rec_store["H_LIBRARY_WITH_COMPOSITION"]["unique_stage2_shas"]
        ),
        "arm_summary": arm_summary,
        "paired_comparisons": comparisons,
        "acquisition_inclusive_amortization": {
            "stage1_dev_acquisition_prim_ops": stage1_acq_ops,
            "stage1_dev_acquisition_wall_sec": round(stage1_acq_wall, 5),
            "mean_stage2_reset_prim_ops": round(mean_c_reset_ops, 1),
            "mean_stage2_with_lib_prim_ops": round(mean_c_with_ops, 1),
            "breakeven_tasks_m_star_prim_ops": breakeven_m_ops,
            "breakeven_tasks_m_star_wall": breakeven_m_wall,
            "amortized_kada_curve": amort_curve,
        },
    }


def run_s25_p5_kada(
    p2_receipt_path: Path,
    p3_receipt_path: Path,
    p4_receipt_path: Path,
    registry_path: Path,
    receipt_path: Path,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    p2_rec = json.loads(p2_receipt_path.read_text(encoding="utf-8"))
    p3_rec = json.loads(p3_receipt_path.read_text(encoding="utf-8"))
    p4_rec = json.loads(p4_receipt_path.read_text(encoding="utf-8"))

    # Strict Staged Gate Check: P5 executes ONLY if P2, P3, and P4 ALL passed!
    if not (p2_rec.get("p2_gate_pass") and p3_rec.get("p3_gate_pass") and p4_rec.get("p4_gate_pass")):
        out = {
            "stage": "SPRINT25_P5_KNOWLEDGE_ASSISTED_DISCOVERY",
            "paid_llm_spend_usd": 0.0,
            "p5_executed": False,
            "verdict": "NOT_EXECUTED_GATE_FAILED",
            "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
        }
        receipt_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
        return out

    suites, mans = build_s25_all_suites()
    compiled_s1, s1_schemas = load_compiled_library_from_registry(registry_path)
    stage1_shas = set(compiled_s1.schemas_by_sha.keys())
    stage1_acq_ops = int(p2_rec["arm_i_autonomous_persistent_library"]["prim_ops"])
    stage1_acq_wall = float(p2_rec["arm_i_autonomous_persistent_library"]["cpu_sec"])

    primary_eval = evaluate_kada_suite_8_arms(
        "S25_KADA_STAGE2_PRIMARY",
        suites["S25_KADA_STAGE2_PRIMARY"],
        compiled_s1,
        stage1_shas,
        stage1_acq_ops,
        stage1_acq_wall,
    )

    cmp_reset = primary_eval["paired_comparisons"]["H_COMPOSED_vs_C_LIBRARY_RESET"]
    cmp_nocomp = primary_eval["paired_comparisons"]["H_COMPOSED_vs_G_LIBRARY_NO_COMPOSITION"]
    h_arm = primary_eval["arm_summary"]["H_LIBRARY_WITH_COMPOSITION"]

    # Gate P5 Primary:
    # - 100% discovery rate & 100% F13 non-membership & 100% F12 exact schema agreement
    # - >= 10% discovery-cost reduction (`KADA >= 1.111x`, `p_Holm < 0.05`) vs BOTH C_LIBRARY_RESET and G_LIBRARY_NO_COMPOSITION!
    p5_primary_gate_pass = bool(
        h_arm["discovery_rate"] == 1.0
        and h_arm["f13_strictly_novel_absent_from_stage1_count"] == h_arm["n_tasks"]
        and primary_eval["f12_matched_expressivity_exact_schema_agreement"]
        and primary_eval["f13_all_stage2_shas_absent_from_stage1"]
        and cmp_reset["prim_ops_reduction_pct"] >= 10.0
        and cmp_reset["wall_reduction_pct"] >= 10.0
        and cmp_reset["prim_ops_p_holm"] < 0.05
        and cmp_nocomp["prim_ops_reduction_pct"] >= 10.0
        and cmp_nocomp["prim_ops_p_holm"] < 0.05
    )

    receipt = {
        "stage": "SPRINT25_P5_KNOWLEDGE_ASSISTED_DISCOVERY",
        "paid_llm_spend_usd": 0.0,
        "p5_executed": True,
        "upstream_gates_verified": {"P2": True, "P3": True, "P4": True},
        "primary_manifest": "S25_KADA_STAGE2_PRIMARY",
        "primary_manifest_sha256": mans["S25_KADA_STAGE2_PRIMARY"],
        "stage1_library_schema_count": len(stage1_shas),
        "primary_evaluation": primary_eval,
        "p5_primary_gate_pass": p5_primary_gate_pass,
        "verdict": "VERIFIED_KNOWLEDGE_ASSISTED_DISCOVERY" if p5_primary_gate_pass else "HELD",
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


if __name__ == "__main__":
    rec_p = Path("comp_sprint25_structural/receipts/S25_P5_KNOWLEDGE_ASSISTED_DISCOVERY_RECEIPT.json")
    r = run_s25_p5_kada(
        Path("comp_sprint25_structural/receipts/S25_P2_AUTONOMOUS_DISCOVERY_RECEIPT.json"),
        Path("comp_sprint25_structural/receipts/S25_P3_EXECUTABLE_ABSTRACTION_RECEIPT.json"),
        Path("comp_sprint25_structural/receipts/S25_P4_STRUCTURAL_TRANSFER_RECEIPT.json"),
        Path("comp_sprint25_structural/receipts/S25_DISCOVERED_ARTIFACTS_REGISTRY.json"),
        rec_p,
    )
    pe = r["primary_evaluation"]
    print(f"Saved {rec_p} in {r['elapsed_wall_sec']:.2f}s | verdict={r['verdict']} | F12_agree={pe['f12_matched_expressivity_exact_schema_agreement']} | F13_novel={pe['f13_all_stage2_shas_absent_from_stage1']}")
    for aname, s in pe["arm_summary"].items():
        print(f"  {aname:30s}: disc={s['discovered_count']:2d}/{s['n_tasks']} (F13={s['f13_strictly_novel_absent_from_stage1_count']:2d}) | cands={s['mean_candidates_checked']:7.1f} | ops={s['mean_prim_ops']:9.1f} | wall={s['total_wall_sec']:.4f}s")
    print("=== KADA PAIRED COMPARISONS (H_COMPOSED vs BASELINES) ===")
    for k, c in pe["paired_comparisons"].items():
        print(f"  {k:44s}: KADA_ops={c['kada_ratio_prim_ops']:6.2f}x ({c['prim_ops_reduction_pct']:+6.2f}%, p_Holm={c['prim_ops_p_holm']:.5f}) | KADA_wall={c['kada_ratio_wall']:6.2f}x ({c['wall_reduction_pct']:+6.2f}%) | KADA_cand={c['kada_ratio_candidates']:6.2f}x")
    am = pe["acquisition_inclusive_amortization"]
    print(f"=== AMORTIZATION: Stage1_acq={am['stage1_dev_acquisition_prim_ops']} ops / {am['stage1_dev_acquisition_wall_sec']}s | m*_ops={am['breakeven_tasks_m_star_prim_ops']} | m*_wall={am['breakeven_tasks_m_star_wall']} | m=24: ops={am['amortized_kada_curve']['m_24']['kada_amortized_prim_ops']}x, wall={am['amortized_kada_curve']['m_24']['kada_amortized_wall']}x ===")
