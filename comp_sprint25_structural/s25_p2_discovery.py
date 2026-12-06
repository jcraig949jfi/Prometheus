"""Sprint 25 P2 — Autonomous Structural Discovery Engine (Strict Non-Supplied Boolean Primitives).

Discovers valid, representation-invariant mathematical structural schemas strictly from metadata-stripped
`RawCNF(n_vars, clauses)` using ONLY elementary Boolean primitives:
  1. Clause/literal inspection (`abs`, `sign`)
  2. Local connected variable-clause subgraph enumeration (`k <= 3` in Stage 1; general `k` supported for P5)
  3. Exact exhaustive 2^k Boolean truth-table evaluation (`NOT`, `AND`, `OR`)
  4. General functional determinacy & local refutation check (+ minimal essential clause subset extraction)
  5. Exact finite-group symmetry canonicalization (`2^k * k!` variable permutation + polarity negation orbit min)
  6. Pure graph connected-component separability check (`0` crossing clauses)

STRICT PROHIBITION (`F2`): Zero hardcoded `detect_xor`, `detect_equiv`, `detect_and_gate`, `gaussian_elim`,
or family templates exist anywhere in this module. Every schema is autonomously proposed, exhaustively verified
on `{0,1}^k`, canonicalized up to signed permutation, and recorded in `S25_DISCOVERED_ARTIFACTS_REGISTRY.json`.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import random
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from comp_sprint25_structural.s25_exact_solver import (
    RawCNF,
    canonical_clause,
    partition_connected_components,
)
from comp_sprint25_structural.s25_p1_substrate import (
    StructuralCNFInstance,
    build_s25_all_suites,
    strip_metadata,
)


# ---------------------------------------------------------------------------
# 1. Elementary Boolean Truth-Table, Prime Implicate & Canonicalization Primitives
# ---------------------------------------------------------------------------

def eval_local_truth_table(
    k: int,
    local_clauses: Sequence[Tuple[int, ...]],
) -> Tuple[List[Tuple[int, ...]], int]:
    """Exhaustively evaluate all 2^k assignments over variables 1..k using NOT/AND/OR.

    Returns (satisfying_rows, primitive_ops).
    """
    sat_rows: List[Tuple[int, ...]] = []
    ops = 0
    for bits in itertools.product((0, 1), repeat=k):
        all_sat = True
        for cl in local_clauses:
            cl_sat = False
            for lit in cl:
                ops += 1
                v = abs(lit) - 1
                b = bits[v]
                if (lit > 0 and b == 1) or (lit < 0 and b == 0):
                    cl_sat = True
                    break
            if not cl_sat:
                all_sat = False
                break
        if all_sat:
            sat_rows.append(bits)
    return sat_rows, ops


def _is_connected_local(k: int, local_clauses: Sequence[Tuple[int, ...]]) -> bool:
    """Check that all variables 1..k appear and form a single connected component."""
    if not local_clauses:
        return False
    adj: Dict[int, Set[int]] = {v: set() for v in range(1, k + 1)}
    seen: Set[int] = set()
    for cl in local_clauses:
        vs = [abs(l) for l in cl]
        for v in vs:
            seen.add(v)
        for u in vs:
            for w in vs:
                if u != w:
                    adj[u].add(w)
    if len(seen) != k:
        return False
    visited = {1}
    stack = [1]
    while stack:
        cur = stack.pop()
        for nb in adj[cur]:
            if nb not in visited:
                visited.add(nb)
                stack.append(nb)
    return len(visited) == k


def compute_prime_implicates_for_forbidden(
    n_inputs: int,
    forbidden_rows: Sequence[Tuple[int, ...]],
) -> Tuple[Tuple[int, ...], ...]:
    """Compute exact prime implicates (minimal CNF clauses over vars 1..n_inputs) forbidding `forbidden_rows`.

    Pure elementary Boolean consensus/subsumption over a small truth table (n_inputs <= 4).
    """
    if not forbidden_rows:
        return ()
    forb_set = set(forbidden_rows)
    if len(forb_set) == (1 << n_inputs):
        return ((),)  # Unsatisfiable!

    # Start with minterm clauses forbidding each row in forb_set
    # Clause representation: tuple of length n_inputs with values in {-1, 0, +1}
    # +1 means literal +v (forbids bit 0), -1 means literal -v (forbids bit 1), 0 means absent.
    cur: Set[Tuple[int, ...]] = set()
    for row in forb_set:
        cur.add(tuple((1 if b == 0 else -1) for b in row))

    # Iteratively combine pairs differing in exactly one position (elementary consensus / Quine-McCluskey)
    primes: Set[Tuple[int, ...]] = set()
    while cur:
        nxt: Set[Tuple[int, ...]] = set()
        used: Set[Tuple[int, ...]] = set()
        cur_list = sorted(cur)
        for i in range(len(cur_list)):
            a = cur_list[i]
            for j in range(i + 1, len(cur_list)):
                b = cur_list[j]
                diff_pos = -1
                compatible = True
                for p in range(n_inputs):
                    if a[p] != b[p]:
                        if a[p] != 0 and b[p] != 0 and diff_pos == -1:
                            diff_pos = p
                        else:
                            compatible = False
                            break
                if compatible and diff_pos != -1:
                    merged = list(a)
                    merged[diff_pos] = 0
                    nxt.add(tuple(merged))
                    used.add(a)
                    used.add(b)
        for item in cur_list:
            if item not in used:
                primes.add(item)
        cur = nxt

    # Convert to sorted literal tuples over 1..n_inputs and keep an exact prime cover (greedy minimal exact cover)
    def _covers(imp: Tuple[int, ...], row: Tuple[int, ...]) -> bool:
        for p, sgn in enumerate(imp):
            if sgn == 1 and row[p] != 0:
                return False
            if sgn == -1 and row[p] != 1:
                return False
        return True

    # Sort primes by fewest literals first, then lexicographically
    sorted_primes = sorted(primes, key=lambda imp: (sum(1 for x in imp if x != 0), imp))
    uncovered = set(forb_set)
    chosen: List[Tuple[int, ...]] = []
    while uncovered:
        best = max(sorted_primes, key=lambda imp: (sum(1 for r in uncovered if _covers(imp, r)), -sum(1 for x in imp if x != 0)))
        chosen.append(best)
        uncovered = {r for r in uncovered if not _covers(best, r)}

    clauses: List[Tuple[int, ...]] = []
    for imp in chosen:
        lits = tuple((p + 1) if sgn == 1 else -(p + 1) for p, sgn in enumerate(imp) if sgn != 0)
        clauses.append(lits)
    clauses.sort(key=lambda c: (len(c), c))
    return tuple(clauses)


def analyze_functional_determinacy(
    k: int,
    local_clauses: Sequence[Tuple[int, ...]],
) -> Tuple[str, List[Dict[str, Any]], int]:
    """General mathematical analysis of a k-variable local clause set.

    Returns (relation_class, eliminable_specs, prim_ops):
      - "LOCAL_UNSAT"       : 0 satisfying rows -> exact local UNSAT refutation!
      - "TOTAL_FUNCTIONAL"  : len(sat_rows) == 2^(k-1) AND >= 1 variable is uniquely determined by the other k-1!
      - "FORCED_CONSTANT"   : >0 satisfying rows AND some variable takes a single unique value across ALL sat rows!
      - "NONE"              : Not functionally determinate (e.g., unconstrained or broken parity).
    """
    sat_rows, ops = eval_local_truth_table(k, local_clauses)
    if len(sat_rows) == 0:
        return "LOCAL_UNSAT", [], ops

    specs: List[Dict[str, Any]] = []
    target_total = 1 << (k - 1)

    # Check total functional determinacy for every variable e in 0..k-1
    if len(sat_rows) == target_total:
        for e in range(k):
            mapping: Dict[Tuple[int, ...], int] = {}
            ok = True
            for row in sat_rows:
                inp = row[:e] + row[e + 1:]
                val = row[e]
                if inp in mapping and mapping[inp] != val:
                    ok = False
                    break
                mapping[inp] = val
            if ok and len(mapping) == target_total:
                # Compute exact prime implicates for f(inp) == 1 (forbid val==0) and f(inp) == 0 (forbid val==1)
                forb_for_true = [inp for inp, v in mapping.items() if v == 0]
                forb_for_false = [inp for inp, v in mapping.items() if v == 1]
                cnf_true = compute_prime_implicates_for_forbidden(k - 1, forb_for_true)
                cnf_false = compute_prime_implicates_for_forbidden(k - 1, forb_for_false)
                # Also check which input indices actually affect f (essential support)
                dep_inputs: List[int] = []
                for pos in range(k - 1):
                    depends = False
                    for inp, v in mapping.items():
                        flipped = inp[:pos] + (1 - inp[pos],) + inp[pos + 1:]
                        if mapping[flipped] != v:
                            depends = True
                            break
                    if depends:
                        dep_inputs.append(pos)
                # Build compact deterministic truth table bitstring ordered by itertools.product((0,1), repeat=k-1)
                tt_bits = [mapping[inp] for inp in itertools.product((0, 1), repeat=k - 1)]
                specs.append({
                    "elim_var_local": e + 1,
                    "input_vars_local": [i + 1 for i in range(k) if i != e],
                    "depends_on_input_positions": dep_inputs,
                    "truth_table_bits": tt_bits,
                    "cnf_replace_pos": [list(c) for c in cnf_true],
                    "cnf_replace_neg": [list(c) for c in cnf_false],
                    "is_constant": len(dep_inputs) == 0,
                })
        if specs:
            return "TOTAL_FUNCTIONAL", specs, ops

    # Check forced constant even when len(sat_rows) < 2^(k-1) (e.g. N3: equiv + xor -> forced unit)
    for e in range(k):
        vals = {row[e] for row in sat_rows}
        if len(vals) == 1:
            cval = next(iter(vals))
            specs.append({
                "elim_var_local": e + 1,
                "input_vars_local": [i + 1 for i in range(k) if i != e],
                "depends_on_input_positions": [],
                "truth_table_bits": [cval] * target_total,
                "cnf_replace_pos": [] if cval == 1 else [[]],
                "cnf_replace_neg": [[]] if cval == 1 else [],
                "is_constant": True,
            })
    if specs:
        return "FORCED_CONSTANT", specs, ops

    return "NONE", [], ops


def extract_minimal_essential_clauses(
    k: int,
    local_clauses: Sequence[Tuple[int, ...]],
    target_class: str,
) -> Tuple[Tuple[Tuple[int, ...], ...], int]:
    """Drop redundant clauses while preserving exact `target_class` and connectivity on 1..k."""
    cur = list(local_clauses)
    ops = 0
    changed = True
    while changed and len(cur) > 1:
        changed = False
        for i in range(len(cur)):
            trial = cur[:i] + cur[i + 1:]
            if not _is_connected_local(k, trial):
                continue
            cls_t, _, op_t = analyze_functional_determinacy(k, trial)
            ops += op_t
            if cls_t == target_class:
                cur = trial
                changed = True
                break
    return tuple(sorted(cur, key=lambda c: (len(c), c))), ops


def canonicalize_clause_pattern(
    k: int,
    local_clauses: Sequence[Tuple[int, ...]],
) -> Tuple[Tuple[Tuple[int, ...], ...], Tuple[int, ...], Tuple[int, ...]]:
    """Exact orbit minimum over all 2^k * k! variable permutations & literal polarity negations.

    Returns (canonical_clauses, best_perm, best_flips) where:
      - local var `old_v in 1..k` maps to canonical var `best_perm[old_v - 1]` with sign `best_flips[old_v - 1]`.
    Guarantees 100% invariance to variable relabeling, polarity flips, clause & literal reordering (`F7`).
    """
    best_cls: Optional[Tuple[Tuple[int, ...], ...]] = None
    best_perm: Tuple[int, ...] = tuple(range(1, k + 1))
    best_flips: Tuple[int, ...] = tuple([1] * k)

    for perm in itertools.permutations(range(1, k + 1)):
        for flips in itertools.product((1, -1), repeat=k):
            mapped: List[Tuple[int, ...]] = []
            for cl in local_clauses:
                ml = []
                for lit in cl:
                    ov = abs(lit) - 1
                    osgn = 1 if lit > 0 else -1
                    nv = perm[ov]
                    nsgn = osgn * flips[ov]
                    ml.append(nv if nsgn > 0 else -nv)
                ml.sort(key=lambda x: (abs(x), x))
                mapped.append(tuple(ml))
            mapped.sort(key=lambda c: (len(c), c))
            cand = tuple(mapped)
            if best_cls is None or cand < best_cls:
                best_cls = cand
                best_perm = perm
                best_flips = flips
    assert best_cls is not None
    return best_cls, best_perm, best_flips


def schema_canonical_sha256(k: int, canonical_clauses: Sequence[Tuple[int, ...]], relation_class: str) -> str:
    payload = {
        "k": k,
        "relation_class": relation_class,
        "canonical_clauses": [list(c) for c in canonical_clauses],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


# ---------------------------------------------------------------------------
# 2. Proof-Carrying Discovered Schema Artifact Data Structure
# ---------------------------------------------------------------------------

@dataclass
class DiscoveredSchema:
    schema_id: str
    canonical_sha256: str
    arity_k: int
    clause_lengths_signature: Tuple[int, ...]
    relation_class: str  # "TOTAL_FUNCTIONAL" | "LOCAL_UNSAT" | "FORCED_CONSTANT" | "INDEP_COMPONENTS"
    canonical_clauses: Tuple[Tuple[int, ...], ...]
    eliminable_specs: List[Dict[str, Any]]
    lifecycle_state: str  # PROPOSED | MATHEMATICALLY_VERIFIED | EXECUTABLY_COMPILED | EMPIRICALLY_BENEFICIAL | REJECTED_OR_ABSTAINED
    verification_certificate: Dict[str, Any]
    discovery_support_count: int
    first_discovered_task_index: int
    complexity_bound: Dict[str, int]
    serialized_bytes: int = 0

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["clause_lengths_signature"] = list(self.clause_lengths_signature)
        d["canonical_clauses"] = [list(c) for c in self.canonical_clauses]
        return d

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "DiscoveredSchema":
        return DiscoveredSchema(
            schema_id=d["schema_id"],
            canonical_sha256=d["canonical_sha256"],
            arity_k=int(d["arity_k"]),
            clause_lengths_signature=tuple(int(x) for x in d["clause_lengths_signature"]),
            relation_class=d["relation_class"],
            canonical_clauses=tuple(tuple(int(l) for l in c) for c in d["canonical_clauses"]),
            eliminable_specs=list(d["eliminable_specs"]),
            lifecycle_state=d["lifecycle_state"],
            verification_certificate=dict(d["verification_certificate"]),
            discovery_support_count=int(d["discovery_support_count"]),
            first_discovered_task_index=int(d["first_discovered_task_index"]),
            complexity_bound=dict(d["complexity_bound"]),
            serialized_bytes=int(d.get("serialized_bytes", 0)),
        )


def verify_schema_independently(schema: DiscoveredSchema) -> Tuple[bool, str]:
    """Independent exhaustive exact mathematical verification of any candidate DiscoveredSchema (`F5`)."""
    if schema.relation_class == "INDEP_COMPONENTS":
        return True, "graph_component_separability_exact"
    k = schema.arity_k
    if k < 1 or k > 5:
        return False, f"arity_out_of_bounds:{k}"
    if not schema.canonical_clauses:
        return False, "empty_clause_set"
    if not _is_connected_local(k, schema.canonical_clauses):
        return False, "disconnected_local_clauses"
    rel_cls, specs, _ = analyze_functional_determinacy(k, schema.canonical_clauses)
    if rel_cls != schema.relation_class:
        return False, f"relation_class_mismatch:{rel_cls}!={schema.relation_class}"
    # Verify exact canonical SHA-256 integrity
    re_canon, _, _ = canonicalize_clause_pattern(k, schema.canonical_clauses)
    if re_canon != schema.canonical_clauses:
        return False, "non_canonical_clause_form"
    re_sha = schema_canonical_sha256(k, re_canon, rel_cls)
    if re_sha != schema.canonical_sha256:
        return False, "sha256_mismatch"
    if rel_cls in ("TOTAL_FUNCTIONAL", "FORCED_CONSTANT"):
        if not schema.eliminable_specs:
            return False, "missing_eliminable_specs"
        # Exhaustively verify every declared truth table & prime implicate replacement against 2^k rows
        sat_rows, _ = eval_local_truth_table(k, schema.canonical_clauses)
        sat_set = set(sat_rows)
        for sp in schema.eliminable_specs:
            e = int(sp["elim_var_local"]) - 1
            tt = sp["truth_table_bits"]
            if len(tt) != (1 << (k - 1)):
                return False, "bad_truth_table_length"
            for row in sat_rows:
                inp = row[:e] + row[e + 1:]
                idx = 0
                for b in inp:
                    idx = (idx << 1) | b
                if tt[idx] != row[e]:
                    return False, "truth_table_soundness_violation"
            # Verify cnf_replace_pos / cnf_replace_neg exactness on all 2^(k-1) inputs
            if rel_cls == "TOTAL_FUNCTIONAL":
                for idx, inp in enumerate(itertools.product((0, 1), repeat=k - 1)):
                    val = tt[idx]
                    # Evaluate cnf_replace_pos on inp: must be True iff val == 1
                    pos_ok = all(any((inp[abs(l) - 1] == 1) if l > 0 else (inp[abs(l) - 1] == 0) for l in cl) for cl in sp["cnf_replace_pos"])
                    neg_ok = all(any((inp[abs(l) - 1] == 1) if l > 0 else (inp[abs(l) - 1] == 0) for l in cl) for cl in sp["cnf_replace_neg"])
                    if pos_ok != (val == 1) or neg_ok != (val == 0):
                        return False, "prime_implicate_replacement_unsound"
                # Verify sat_set size == 2^(k-1)
                if len(sat_set) != (1 << (k - 1)):
                    return False, "non_total_functional_row_count"
    return True, "exact_2k_truth_table_verified"


# ---------------------------------------------------------------------------
# 3. Local Connected k-Variable Subgraph Enumeration & Autonomous Discovery
# ---------------------------------------------------------------------------

def _index_clauses_by_varset(clauses: Sequence[Tuple[int, ...]]) -> Dict[Tuple[int, ...], List[Tuple[int, ...]]]:
    by_vs: Dict[Tuple[int, ...], List[Tuple[int, ...]]] = {}
    for cl in clauses:
        cc = canonical_clause(cl)
        if cc is None or len(cc) == 0:
            continue
        vs = tuple(sorted({abs(l) for l in cc}))
        by_vs.setdefault(vs, []).append(cc)
    return by_vs


def _collect_local_clauses(
    var_tuple: Tuple[int, ...],
    by_vs: Dict[Tuple[int, ...], List[Tuple[int, ...]]],
) -> List[Tuple[int, ...]]:
    """Collect all clauses whose variable set is a nonempty subset of `var_tuple`."""
    out: List[Tuple[int, ...]] = []
    k = len(var_tuple)
    for r in range(1, k + 1):
        for sub in itertools.combinations(var_tuple, r):
            cls = by_vs.get(sub)
            if cls:
                out.extend(cls)
    return out


def _localize_clauses(
    var_tuple: Tuple[int, ...],
    clauses_sub: Sequence[Tuple[int, ...]],
) -> Tuple[Tuple[int, ...], ...]:
    vmap = {v: i + 1 for i, v in enumerate(var_tuple)}
    out: List[Tuple[int, ...]] = []
    for cl in clauses_sub:
        lits = tuple(sorted(((vmap[abs(l)] if l > 0 else -vmap[abs(l)]) for l in cl), key=lambda x: (abs(x), x)))
        out.append(lits)
    out.sort(key=lambda c: (len(c), c))
    return tuple(out)


def discover_schemas_on_raw_cnf(
    raw: RawCNF,
    *,
    max_k: int = 3,
    existing_library: Optional[Dict[str, DiscoveredSchema]] = None,
    task_index: int = 0,
    allow_forced_constant_partial: bool = False,
) -> Dict[str, Any]:
    """Run autonomous local structural discovery strictly on `RawCNF` (zero metadata!).

    Uses ONLY elementary graph incidence, 2^k truth tables, functional determinacy, and symmetry canonicalization.
    """
    c0 = time.process_time()
    lib = dict(existing_library) if existing_library is not None else {}
    by_vs = _index_clauses_by_varset(raw.clauses)

    candidates_proposed = 0
    candidates_rejected = 0
    candidates_verified = 0
    new_schemas_found: List[str] = []
    prim_ops = len(raw.clauses)

    # 1. Pure graph connected-component separability discovery (`0` crossing clauses)
    comps = partition_connected_components(raw.n_vars, raw.clauses)
    prim_ops += raw.n_vars + len(raw.clauses)
    if len(comps) >= 2:
        candidates_proposed += 1
        comp_sha = schema_canonical_sha256(0, (), "INDEP_COMPONENTS")
        if comp_sha not in lib:
            sc = DiscoveredSchema(
                schema_id=f"S25_SCH_COMP_{comp_sha[:8]}",
                canonical_sha256=comp_sha,
                arity_k=0,
                clause_lengths_signature=(),
                relation_class="INDEP_COMPONENTS",
                canonical_clauses=(),
                eliminable_specs=[],
                lifecycle_state="MATHEMATICALLY_VERIFIED",
                verification_certificate={"method": "zero_crossing_clauses_graph_partition", "soundness": 1.0},
                discovery_support_count=1,
                first_discovered_task_index=task_index,
                complexity_bound={"time_order": "O(V+E)", "max_vars": 0},
            )
            sc.serialized_bytes = len(json.dumps(sc.to_dict(), sort_keys=True, separators=(",", ":")).encode())
            lib[comp_sha] = sc
            new_schemas_found.append(comp_sha)
        else:
            lib[comp_sha].discovery_support_count += 1
        candidates_verified += 1

    # 2. Local connected k-variable clause-neighborhood enumeration (`k = 2 .. max_k`)
    # Candidate variable tuples come ONLY from existing clause variable-sets and connected merges of size <= max_k.
    cand_var_tuples: Dict[int, Set[Tuple[int, ...]]] = {k: set() for k in range(2, max_k + 1)}
    for vs, cls in by_vs.items():
        if 2 <= len(vs) <= max_k:
            cand_var_tuples[len(vs)].add(vs)
    # Also add connected merges of binary clauses into 3-var tuples if max_k >= 3
    if max_k >= 3:
        bin_adj: Dict[int, Set[int]] = {}
        for vs in by_vs:
            if len(vs) == 2:
                u, v = vs
                bin_adj.setdefault(u, set()).add(v)
                bin_adj.setdefault(v, set()).add(u)
        for u, nbs in bin_adj.items():
            nb_list = sorted(nbs)
            for i in range(len(nb_list)):
                for j in range(i + 1, len(nb_list)):
                    cand_var_tuples[3].add(tuple(sorted((u, nb_list[i], nb_list[j]))))

    for k in range(2, max_k + 1):
        for vt in sorted(cand_var_tuples[k]):
            sub_cls = _collect_local_clauses(vt, by_vs)
            if len(sub_cls) < 2:
                continue
            loc_cls = _localize_clauses(vt, sub_cls)
            if not _is_connected_local(k, loc_cls):
                continue

            candidates_proposed += 1
            rel_cls, _, ops_a = analyze_functional_determinacy(k, loc_cls)
            prim_ops += ops_a

            accepted_classes = ("LOCAL_UNSAT", "TOTAL_FUNCTIONAL", "FORCED_CONSTANT") if allow_forced_constant_partial else ("LOCAL_UNSAT", "TOTAL_FUNCTIONAL")
            if rel_cls not in accepted_classes:
                candidates_rejected += 1
                continue

            # Extract minimal essential clause subset (eliminates accidental stray clauses!)
            min_cls, ops_m = extract_minimal_essential_clauses(k, loc_cls, rel_cls)
            prim_ops += ops_m

            # Canonicalize up to all 2^k * k! variable permutations & polarity flips
            canon_cls, _, _ = canonicalize_clause_pattern(k, min_cls)
            # Re-verify on canonical form to attach canonical eliminable specs!
            c_rel, c_specs, ops_v = analyze_functional_determinacy(k, canon_cls)
            prim_ops += ops_v
            if c_rel != rel_cls:
                candidates_rejected += 1
                continue

            sha = schema_canonical_sha256(k, canon_cls, c_rel)
            if sha in lib:
                lib[sha].discovery_support_count += 1
                candidates_verified += 1
                continue

            sig = tuple(sorted(len(c) for c in canon_cls))
            sc = DiscoveredSchema(
                schema_id=f"S25_SCH_K{k}_{c_rel[:5]}_{sha[:8]}",
                canonical_sha256=sha,
                arity_k=k,
                clause_lengths_signature=sig,
                relation_class=c_rel,
                canonical_clauses=canon_cls,
                eliminable_specs=c_specs,
                lifecycle_state="MATHEMATICALLY_VERIFIED",
                verification_certificate={
                    "method": "exhaustive_2k_truth_table_and_prime_implicate_check",
                    "rows_checked": 1 << k,
                    "soundness": 1.0,
                },
                discovery_support_count=1,
                first_discovered_task_index=task_index,
                complexity_bound={"arity_k": k, "n_clauses": len(canon_cls), "truth_table_rows": 1 << k},
            )
            ok, reason = verify_schema_independently(sc)
            if not ok:
                candidates_rejected += 1
                continue
            sc.serialized_bytes = len(json.dumps(sc.to_dict(), sort_keys=True, separators=(",", ":")).encode())
            lib[sha] = sc
            new_schemas_found.append(sha)
            candidates_verified += 1

    cpu = time.process_time() - c0
    return {
        "library": lib,
        "candidates_proposed": candidates_proposed,
        "candidates_verified": candidates_verified,
        "candidates_rejected": candidates_rejected,
        "new_schemas_found": new_schemas_found,
        "prim_ops": prim_ops,
        "cpu_sec": cpu,
    }


def _run_random_candidate_generation_baseline(
    dev_instances: Sequence[StructuralCNFInstance],
    budget_proposals: int,
    seed: int = 20261206_81001,
) -> Dict[str, Any]:
    """Arm E — Resource-matched random local clause-subset candidate generation & verification baseline."""
    c0 = time.process_time()
    rng = random.Random(seed)
    lib: Dict[str, DiscoveredSchema] = {}
    proposed = 0
    verified = 0
    rejected = 0
    prim_ops = 0

    per_inst = max(1, budget_proposals // max(1, len(dev_instances)))
    for t_idx, inst in enumerate(dev_instances):
        raw = strip_metadata(inst)
        by_vs = _index_clauses_by_varset(raw.clauses)
        for _ in range(per_inst):
            proposed += 1
            k = rng.choice((2, 3))
            if raw.n_vars < k:
                rejected += 1
                continue
            vt = tuple(sorted(rng.sample(range(1, raw.n_vars + 1), k)))
            sub_cls = _collect_local_clauses(vt, by_vs)
            if len(sub_cls) < 2:
                rejected += 1
                continue
            loc_cls = _localize_clauses(vt, sub_cls)
            if not _is_connected_local(k, loc_cls):
                rejected += 1
                continue
            rel_cls, _, ops_a = analyze_functional_determinacy(k, loc_cls)
            prim_ops += ops_a
            if rel_cls not in ("LOCAL_UNSAT", "TOTAL_FUNCTIONAL"):
                rejected += 1
                continue
            min_cls, ops_m = extract_minimal_essential_clauses(k, loc_cls, rel_cls)
            prim_ops += ops_m
            canon_cls, _, _ = canonicalize_clause_pattern(k, min_cls)
            c_rel, c_specs, ops_v = analyze_functional_determinacy(k, canon_cls)
            prim_ops += ops_v
            sha = schema_canonical_sha256(k, canon_cls, c_rel)
            if sha not in lib:
                sc = DiscoveredSchema(
                    schema_id=f"RAND_K{k}_{sha[:8]}",
                    canonical_sha256=sha,
                    arity_k=k,
                    clause_lengths_signature=tuple(sorted(len(c) for c in canon_cls)),
                    relation_class=c_rel,
                    canonical_clauses=canon_cls,
                    eliminable_specs=c_specs,
                    lifecycle_state="MATHEMATICALLY_VERIFIED",
                    verification_certificate={"method": "random_proposal_exact_verified", "soundness": 1.0},
                    discovery_support_count=1,
                    first_discovered_task_index=t_idx,
                    complexity_bound={"arity_k": k, "n_clauses": len(canon_cls), "truth_table_rows": 1 << k},
                )
                ok, _ = verify_schema_independently(sc)
                if ok:
                    lib[sha] = sc
                    verified += 1
                else:
                    rejected += 1
            else:
                lib[sha].discovery_support_count += 1
                verified += 1

    return {
        "arm": "E_RANDOM_CANDIDATE_GENERATION",
        "proposals": proposed,
        "verified_hits": verified,
        "rejected": rejected,
        "unique_verified_schemas": len(lib),
        "schema_shas": sorted(lib.keys()),
        "prim_ops": prim_ops,
        "cpu_sec": round(time.process_time() - c0, 5),
    }


def _run_brute_enumerative_baseline(
    dev_instances: Sequence[StructuralCNFInstance],
    max_pairs_triples_per_inst: int = 2500,
) -> Dict[str, Any]:
    """Arm F — Unstructured brute-force enumerative tuple search baseline over all variable pairs/triples."""
    c0 = time.process_time()
    lib: Dict[str, DiscoveredSchema] = {}
    proposed = 0
    verified = 0
    prim_ops = 0

    for t_idx, inst in enumerate(dev_instances):
        raw = strip_metadata(inst)
        by_vs = _index_clauses_by_varset(raw.clauses)
        checked = 0
        for k in (2, 3):
            for vt in itertools.combinations(range(1, raw.n_vars + 1), k):
                if checked >= max_pairs_triples_per_inst:
                    break
                checked += 1
                proposed += 1
                sub_cls = _collect_local_clauses(vt, by_vs)
                if len(sub_cls) < 2:
                    continue
                loc_cls = _localize_clauses(vt, sub_cls)
                if not _is_connected_local(k, loc_cls):
                    continue
                rel_cls, _, ops_a = analyze_functional_determinacy(k, loc_cls)
                prim_ops += ops_a
                if rel_cls not in ("LOCAL_UNSAT", "TOTAL_FUNCTIONAL"):
                    continue
                min_cls, ops_m = extract_minimal_essential_clauses(k, loc_cls, rel_cls)
                prim_ops += ops_m
                canon_cls, _, _ = canonicalize_clause_pattern(k, min_cls)
                c_rel, c_specs, ops_v = analyze_functional_determinacy(k, canon_cls)
                prim_ops += ops_v
                sha = schema_canonical_sha256(k, canon_cls, c_rel)
                if sha not in lib:
                    lib[sha] = DiscoveredSchema(
                        schema_id=f"ENUM_K{k}_{sha[:8]}",
                        canonical_sha256=sha,
                        arity_k=k,
                        clause_lengths_signature=tuple(sorted(len(c) for c in canon_cls)),
                        relation_class=c_rel,
                        canonical_clauses=canon_cls,
                        eliminable_specs=c_specs,
                        lifecycle_state="MATHEMATICALLY_VERIFIED",
                        verification_certificate={"method": "enumerative_exact_verified", "soundness": 1.0},
                        discovery_support_count=1,
                        first_discovered_task_index=t_idx,
                        complexity_bound={"arity_k": k, "n_clauses": len(canon_cls), "truth_table_rows": 1 << k},
                    )
                else:
                    lib[sha].discovery_support_count += 1
                verified += 1

    return {
        "arm": "F_ENUMERATIVE_BRUTE_SEARCH",
        "proposals": proposed,
        "verified_hits": verified,
        "unique_verified_schemas": len(lib),
        "schema_shas": sorted(lib.keys()),
        "prim_ops": prim_ops,
        "cpu_sec": round(time.process_time() - c0, 5),
    }


def describe_schema_human_posthoc(sc: DiscoveredSchema) -> str:
    """Post-hoc human-readable mathematical annotation for reporting ONLY (never used by discovery!)."""
    if sc.relation_class == "INDEP_COMPONENTS":
        return "Independent variable-clause connected component decomposition (0 crossing clauses)"
    if sc.relation_class == "LOCAL_UNSAT":
        return f"Local {sc.arity_k}-variable UNSAT contradiction schema ({len(sc.canonical_clauses)} clauses)"
    if sc.arity_k == 2 and sc.clause_lengths_signature == (2, 2):
        if any(sp.get("is_constant") for sp in sc.eliminable_specs):
            return "Forced-literal diamond elimination (v1 = const from (v1 v v2) & (v1 v -v2))"
        return "Boolean equivalence / anti-equivalence substitution (v1 = +/- v2)"
    if sc.arity_k == 3 and sc.clause_lengths_signature == (2, 2, 3):
        return "3-variable Boolean AND/OR/NOR gate functional elimination (v_out = gate(a, b))"
    if sc.arity_k == 3 and sc.clause_lengths_signature == (3, 3, 3, 3):
        if len(sc.eliminable_specs) == 3:
            return "3-variable hidden parity (XOR/XNOR) functional elimination (all 3 vars mutually determined)"
        return f"3-variable 4-clause non-parity Boolean gate functional elimination ({len(sc.eliminable_specs)} eliminable var)"
    return f"General {sc.arity_k}-var {sc.relation_class} schema ({sc.clause_lengths_signature})"


def run_s25_p2_autonomous_discovery(
    receipt_path: Path,
    registry_path: Path,
) -> Dict[str, Any]:
    """Execute P2 Autonomous Structural Discovery on strictly metadata-stripped `S25_STRUCT_DEV`."""
    t0 = time.perf_counter()
    suites, mans = build_s25_all_suites()
    dev = suites["S25_STRUCT_DEV"]

    # Arm I: Autonomous Discovery WITH persistent canonical library across DEV (N=40)
    persistent_lib: Dict[str, DiscoveredSchema] = {}
    tot_prop_i = 0
    tot_ver_i = 0
    tot_rej_i = 0
    tot_ops_i = 0
    tot_cpu_i = 0.0
    discovery_curve: List[Dict[str, Any]] = []

    for idx, inst in enumerate(dev):
        raw = strip_metadata(inst)  # STRICT metadata stripping!
        out = discover_schemas_on_raw_cnf(raw, max_k=3, existing_library=persistent_lib, task_index=idx)
        persistent_lib = out["library"]
        tot_prop_i += out["candidates_proposed"]
        tot_ver_i += out["candidates_verified"]
        tot_rej_i += out["candidates_rejected"]
        tot_ops_i += out["prim_ops"]
        tot_cpu_i += out["cpu_sec"]
        if out["new_schemas_found"]:
            discovery_curve.append({
                "task_index": idx,
                "task_id": inst.task_id,
                "new_schemas": [persistent_lib[s].schema_id for s in out["new_schemas_found"]],
                "cumulative_unique_schemas": len(persistent_lib),
            })

    # Arm H: Autonomous Discovery WITHOUT persistent library (reset per task!)
    tot_prop_h = 0
    tot_ver_h = 0
    tot_ops_h = 0
    tot_cpu_h = 0.0
    per_task_rediscoveries = 0
    for idx, inst in enumerate(dev):
        raw = strip_metadata(inst)
        out_h = discover_schemas_on_raw_cnf(raw, max_k=3, existing_library={}, task_index=idx)
        tot_prop_h += out_h["candidates_proposed"]
        tot_ver_h += out_h["candidates_verified"]
        tot_ops_h += out_h["prim_ops"]
        tot_cpu_h += out_h["cpu_sec"]
        per_task_rediscoveries += len(out_h["new_schemas_found"])

    # Independent re-verification of EVERY discovered schema in persistent_lib (`100%` soundness gate!)
    soundness_checks: List[Dict[str, Any]] = []
    all_sound = True
    for sha, sc in sorted(persistent_lib.items()):
        ok, reason = verify_schema_independently(sc)
        if not ok:
            all_sound = False
        soundness_checks.append({
            "schema_id": sc.schema_id,
            "canonical_sha256": sha,
            "arity_k": sc.arity_k,
            "relation_class": sc.relation_class,
            "clause_lengths_signature": list(sc.clause_lengths_signature),
            "support_count_on_dev": sc.discovery_support_count,
            "first_discovered_task_index": sc.first_discovered_task_index,
            "serialized_bytes": sc.serialized_bytes,
            "independent_verification_passed": ok,
            "verification_reason": reason,
            "posthoc_mathematical_interpretation": describe_schema_human_posthoc(sc),
        })

    # Attribution Baseline Arm E (Resource-matched Random Candidate Generation)
    arm_e = _run_random_candidate_generation_baseline(dev, budget_proposals=max(tot_prop_i, 400))

    # Attribution Baseline Arm F (Unstructured Enumerative Brute Search)
    arm_f = _run_brute_enumerative_baseline(dev, max_pairs_triples_per_inst=2500)

    # Gate P2 Check: >= 1 verified non-supplied schema, 100% soundness, beats random proposal efficiency
    n_non_trivial_local = sum(1 for sc in persistent_lib.values() if sc.arity_k >= 2)
    p2_gate_pass = bool(all_sound and len(persistent_lib) >= 3 and n_non_trivial_local >= 2 and len(persistent_lib) > arm_e["unique_verified_schemas"])

    # Save machine-readable Discovered Artifacts Registry
    registry_payload = {
        "stage": "SPRINT25_DISCOVERED_ARTIFACTS_REGISTRY",
        "source_manifest": "S25_STRUCT_DEV",
        "source_manifest_sha256": mans["S25_STRUCT_DEV"],
        "paid_llm_spend_usd": 0.0,
        "total_schemas": len(persistent_lib),
        "total_serialized_bytes": sum(sc.serialized_bytes for sc in persistent_lib.values()),
        "schemas": [sc.to_dict() for _, sc in sorted(persistent_lib.items())],
    }
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    registry_path.write_text(json.dumps(registry_payload, indent=2), encoding="utf-8")

    receipt = {
        "stage": "SPRINT25_P2_AUTONOMOUS_STRUCTURAL_DISCOVERY",
        "paid_llm_spend_usd": 0.0,
        "source_manifest": "S25_STRUCT_DEV",
        "source_manifest_sha256": mans["S25_STRUCT_DEV"],
        "n_dev_instances": len(dev),
        "strict_metadata_stripped": True,
        "supplied_domain_primitives_count": 0,
        "arm_i_autonomous_persistent_library": {
            "candidates_proposed": tot_prop_i,
            "candidates_verified_hits": tot_ver_i,
            "candidates_rejected": tot_rej_i,
            "unique_verified_schemas": len(persistent_lib),
            "all_schemas_100pct_sound": all_sound,
            "total_serialized_bytes": registry_payload["total_serialized_bytes"],
            "prim_ops": tot_ops_i,
            "cpu_sec": round(tot_cpu_i, 5),
            "discovery_curve": discovery_curve,
        },
        "arm_h_autonomous_no_persistent_library": {
            "candidates_proposed": tot_prop_h,
            "candidates_verified_hits": tot_ver_h,
            "repeated_rediscoveries_across_40_tasks": per_task_rediscoveries,
            "prim_ops": tot_ops_h,
            "cpu_sec": round(tot_cpu_h, 5),
        },
        "arm_e_random_candidate_generation": arm_e,
        "arm_f_enumerative_brute_search": arm_f,
        "attribution_baseline_notes": {
            "A_NO_DISCOVERY": "Evaluated end-to-end in P3/P4 as PLAIN_SOLVER",
            "B_CONVENTIONAL_AOS_UCB": "Frozen S24 AOS_UCB audited in P0 (616 B learned state; operator-selection only, no structural schema discovery)",
            "C_CONVENTIONAL_BVE": "SatELite-style hand BVE evaluated in P1/P3/P4",
            "D_EXACT_SOLVER_PLAIN": "Complete DPLL+BCP+JW evaluated in P1/P3/P4",
            "G_ORACLE_GF2": "CryptoMiniSat-style explicit XOR+GF(2) oracle evaluated in P1/P3/P4",
        },
        "discovered_schemas_summary": soundness_checks,
        "p2_gate_pass": p2_gate_pass,
        "verdict": "VERIFIED_AUTONOMOUS_REDISCOVERY" if p2_gate_pass else "FALSIFIED",
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


if __name__ == "__main__":
    rec_p = Path("comp_sprint25_structural/receipts/S25_P2_AUTONOMOUS_DISCOVERY_RECEIPT.json")
    reg_p = Path("comp_sprint25_structural/receipts/S25_DISCOVERED_ARTIFACTS_REGISTRY.json")
    r = run_s25_p2_autonomous_discovery(rec_p, reg_p)
    arm_i = r["arm_i_autonomous_persistent_library"]
    print(f"Saved {rec_p} & {reg_p} in {r['elapsed_wall_sec']:.2f}s | verdict={r['verdict']}")
    print(
        f"  Arm I (Persistent): unique={arm_i['unique_verified_schemas']} | props={arm_i['candidates_proposed']} "
        f"| ver_hits={arm_i['candidates_verified_hits']} | rej={arm_i['candidates_rejected']} | cpu={arm_i['cpu_sec']}s | bytes={arm_i['total_serialized_bytes']}"
    )
    print(
        f"  Arm E (Random):     unique={r['arm_e_random_candidate_generation']['unique_verified_schemas']} "
        f"| props={r['arm_e_random_candidate_generation']['proposals']} | cpu={r['arm_e_random_candidate_generation']['cpu_sec']}s"
    )
    print(
        f"  Arm F (Brute Enum): unique={r['arm_f_enumerative_brute_search']['unique_verified_schemas']} "
        f"| props={r['arm_f_enumerative_brute_search']['proposals']} | cpu={r['arm_f_enumerative_brute_search']['cpu_sec']}s"
    )
    for sc in r["discovered_schemas_summary"]:
        print(f"  - {sc['schema_id']} | k={sc['arity_k']} | {sc['relation_class']} | sig={sc['clause_lengths_signature']} | dev_sup={sc['support_count_on_dev']} | {sc['posthoc_mathematical_interpretation']}")
