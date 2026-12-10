"""Sprint 27 Core Discovery, Uniform Relational-Join Composition & Independent Symbolic Baselines.

Remediates all Sprint 26 P0 engine findings:
  1. Zero S26 template coupling: ONE uniform relational-join + existential-projection operator over
     arbitrary overlapping verified truth-table relations (no Case A/B/C or k==6/k==2 special cases,
     no generation labels, no `< 6` base-schema-count heuristic).
  2. Exact semantic-equivalence matching (`N1` invariance) in addition to fast syntactic indexing,
     handling alternative/non-prime CNF encodings (e.g., 4-clause AND3, 6-clause MUX4).
  3. Completely independent raw-CNF entailment verifier checking directly on original `RawCNF`
     subclauses (zero shared code with the relational composer).
  4. Strict fixed primitive-op budget (`op_budget = 60,000`) & failure-adjusted utility accounting.
  5. Strong independent textbook symbolic baselines:
       - `H_FIXED_CONV_PREPROC`: 2-SAT Tarjan SCC + unit propagation + BVE
       - `I_STRONG_SYMBOLIC_PROJECTION`: Davis-Putnam lowest-degree bridge variable elimination
"""
from __future__ import annotations

import hashlib
import itertools
import json
import time
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from comp_sprint25_structural.s25_exact_solver import RawCNF, partition_connected_components
from comp_sprint25_structural.s25_p2_discovery import (
    _collect_local_clauses,
    _index_clauses_by_varset,
    _is_connected_local,
    _localize_clauses,
    eval_local_truth_table,
    extract_minimal_essential_clauses,
    schema_canonical_sha256,
)
from comp_sprint26_compounding.s26_p1_semantic_novelty import (
    _tt_var_balance_and_sensitivity,
    are_semantically_equivalent_signed,
    clause_var_color_profile,
    fast_canonicalize_clauses,
    fast_prime_implicates_bitmask,
    find_signed_clause_isomorphism,
)

S27_DEFAULT_OP_BUDGET = 60_000
S27_WALL_FAIL_PENALTY_SEC = 0.02


# ---------------------------------------------------------------------------
# 1. Exact Fast Bitmask Truth-Table & Independent Raw-CNF Entailment Verifier
# ---------------------------------------------------------------------------

def eval_clauses_bitmask(k: int, local_clauses: Sequence[Tuple[int, ...]]) -> Tuple[List[int], int]:
    """Exact evaluation of all 2^k assignments over vars 1..k returning satisfying integer masks & prim_ops."""
    n_rows = 1 << k
    sat_bits = [True] * n_rows
    ops = 0
    for cl in local_clauses:
        ops += n_rows * len(cl)
        req_mask = 0
        req_val = 0
        for lit in cl:
            bit_pos = k - abs(lit)
            req_mask |= (1 << bit_pos)
            if lit < 0:
                req_val |= (1 << bit_pos)
        for m in range(n_rows):
            if sat_bits[m] and (m & req_mask) == req_val:
                sat_bits[m] = False
    return [m for m in range(n_rows) if sat_bits[m]], ops


def masks_to_rows(k: int, masks: Sequence[int]) -> List[Tuple[int, ...]]:
    return [tuple((m >> (k - 1 - p)) & 1 for p in range(k)) for m in masks]


def extract_full_dep_functional_specs(k: int, sat_rows: Sequence[Tuple[int, ...]]) -> List[Dict[str, Any]]:
    """Extract all variables e in 1..k that are total functions of ALL k-1 other vars (strictly non-degenerate!)."""
    target_rows = 1 << (k - 1)
    if len(sat_rows) != target_rows or k < 2:
        return []
    specs: List[Dict[str, Any]] = []
    for e in range(k):
        mp: Dict[Tuple[int, ...], int] = {}
        ok = True
        for r in sat_rows:
            inp = r[:e] + r[e + 1:]
            if inp in mp and mp[inp] != r[e]:
                ok = False
                break
            mp[inp] = r[e]
        if not ok or len(mp) != target_rows:
            continue
        # Require genuine dependence on EVERY input variable (eliminates vacuous padded relations!)
        all_dep = True
        for pos in range(k - 1):
            if not any(mp[inp[:pos] + (1 - inp[pos],) + inp[pos + 1:]] != v for inp, v in mp.items()):
                all_dep = False
                break
        if all_dep:
            tt_bits = [mp[inp] for inp in itertools.product((0, 1), repeat=k - 1)]
            specs.append({
                "elim_var_local": e + 1,
                "input_vars_local": [i + 1 for i in range(k) if i != e],
                "truth_table_bits": tt_bits,
            })
    return specs


def verify_raw_cnf_entailment_independent(
    raw_vars: Tuple[int, ...],
    raw_sub_clauses: Sequence[Tuple[int, ...]],
    target_vars: Tuple[int, ...],
    derived_clauses_on_target_local: Sequence[Tuple[int, ...]],
    relation_class: str,
) -> Tuple[bool, str, int]:
    """COMPLETELY INDEPENDENT exact verifier checking directly on original RawCNF subclauses!

    Uses row-by-row `eval_local_truth_table` (NOT the bitmask composer) to prove:
      - For LOCAL_UNSAT: raw_sub_clauses has 0 satisfying assignments AND every (|raw_vars|-1)-subset is SAT.
      - For TOTAL_FUNCTIONAL: projecting raw satisfying assignments onto `target_vars` yields an EXACT match
        to the satisfying rows of `derived_clauses_on_target_local`, with full dependence on all k-1 inputs.
    """
    k_raw = len(raw_vars)
    if k_raw < 2 or k_raw > 7 or not raw_sub_clauses:
        return False, "invalid_raw_arity_or_empty", 1
    loc_raw = _localize_clauses(raw_vars, raw_sub_clauses)
    raw_rows, ops = eval_local_truth_table(k_raw, loc_raw)

    if relation_class == "LOCAL_UNSAT":
        if len(raw_rows) != 0:
            return False, "raw_not_unsat", ops
        # Verify minimal arity (no single-var drop already UNSAT)
        raw_by_vs = _index_clauses_by_varset(raw_sub_clauses)
        for drop in range(k_raw):
            sv = raw_vars[:drop] + raw_vars[drop + 1:]
            sc_sub = _collect_local_clauses(sv, raw_by_vs)
            if len(sc_sub) >= 2:
                lr_sub = _localize_clauses(sv, sc_sub)
                rr_sub, op_s = eval_local_truth_table(k_raw - 1, lr_sub)
                ops += op_s
                if len(rr_sub) == 0:
                    return False, "non_minimal_unsat", ops
        return True, "independent_raw_minimal_unsat_verified", ops

    if relation_class == "TOTAL_FUNCTIONAL":
        if len(raw_rows) == 0:
            return False, "raw_is_unsat_not_functional", ops
        k_tgt = len(target_vars)
        if k_tgt < 2 or k_tgt > 6:
            return False, "target_arity_oob", ops
        pos_in_raw = {v: i for i, v in enumerate(raw_vars)}
        if any(v not in pos_in_raw for v in target_vars):
            return False, "target_not_subset_of_raw", ops
        idxs = [pos_in_raw[v] for v in target_vars]
        proj_set = {tuple(r[p] for p in idxs) for r in raw_rows}
        ops += len(raw_rows)
        if len(proj_set) != (1 << (k_tgt - 1)):
            return False, "projected_row_count_not_total_functional", ops
        der_rows, op_d = eval_local_truth_table(k_tgt, derived_clauses_on_target_local)
        ops += op_d
        if set(der_rows) != proj_set:
            return False, "raw_entailment_mismatch", ops
        if not extract_full_dep_functional_specs(k_tgt, der_rows):
            return False, "degenerate_functional_dependence", ops
        return True, "independent_raw_entailment_verified", ops

    return False, f"unsupported_relation_class:{relation_class}", ops


def find_signed_tt_isomorphism(
    k: int,
    rows_src: Sequence[Tuple[int, ...]],
    rows_dst: Sequence[Tuple[int, ...]],
) -> Tuple[Optional[Tuple[Tuple[int, ...], Tuple[int, ...]]], int]:
    """Find exact signed variable permutation (perm, flips) mapping truth-table `rows_src` onto `rows_dst`!

    `perm[i]` is the 1-based destination variable for source var `i+1`; `flips[i]` in {+1, -1} indicates polarity.
    Used for `N1` semantic matching of alternative CNF encodings (e.g., [3,3,3,3] AND3 -> [2,2,3] AND3!).
    """
    if len(rows_src) != len(rows_dst):
        return None, 1
    if len(rows_src) == 0:
        return (tuple(range(1, k + 1)), tuple([1] * k)), 1
    prof_s, _ = _tt_var_balance_and_sensitivity(k, rows_src)
    prof_d, _ = _tt_var_balance_and_sensitivity(k, rows_dst)
    ops = k * len(rows_src) * 2
    if sorted(prof_s) != sorted(prof_d):
        return None, ops

    n_rows = len(rows_src)
    ones_s = [sum(r[i] for r in rows_src) for i in range(k)]
    ones_d = [sum(r[i] for r in rows_dst) for i in range(k)]

    # Map dst position dj (0..k-1) <- (src index si, flip_bit in {0, 1})
    cand_for_dst: List[List[Tuple[int, int]]] = []
    for dj in range(k):
        opts: List[Tuple[int, int]] = []
        for si in range(k):
            if prof_s[si] != prof_d[dj]:
                continue
            if ones_s[si] == ones_d[dj]:
                opts.append((si, 0))
            if (n_rows - ones_s[si]) == ones_d[dj]:
                opts.append((si, 1))
        cand_for_dst.append(opts)

    dst_prefix_cnt: List[Dict[Tuple[int, ...], int]] = []
    for d in range(1, k + 1):
        cnt: Dict[Tuple[int, ...], int] = {}
        for r in rows_dst:
            p = r[:d]
            cnt[p] = cnt.get(p, 0) + 1
        dst_prefix_cnt.append(cnt)

    used_s = [False] * k
    chosen: List[Tuple[int, int]] = []

    def _bt(depth: int) -> bool:
        nonlocal ops
        if depth == k:
            return True
        target_cnt = dst_prefix_cnt[depth]
        for si, fl in cand_for_dst[depth]:
            if used_s[si]:
                continue
            chosen.append((si, fl))
            used_s[si] = True
            cur_cnt: Dict[Tuple[int, ...], int] = {}
            ok = True
            for r in rows_src:
                ops += 1
                pref = tuple(r[c_si] ^ c_fl for c_si, c_fl in chosen)
                nv = cur_cnt.get(pref, 0) + 1
                if nv > target_cnt.get(pref, 0):
                    ok = False
                    break
                cur_cnt[pref] = nv
            if ok and len(cur_cnt) == len(target_cnt) and _bt(depth + 1):
                return True
            used_s[si] = False
            chosen.pop()
        return False

    if not _bt(0):
        return None, ops
    perm = [0] * k
    flips = [1] * k
    for dj, (si, fl) in enumerate(chosen):
        perm[si] = dj + 1
        flips[si] = -1 if fl == 1 else 1
    return (tuple(perm), tuple(flips)), ops


# ---------------------------------------------------------------------------
# 2. Sprint 27 Verified Knowledge Artifact & Multi-Level Indexed DAG
# ---------------------------------------------------------------------------

@dataclass
class S27SchemaArtifact:
    artifact_id: str
    canonical_sha256: str
    novelty_class: str  # "N2_DERIVED_ABSTRACTION" | "N3_NEW_BASE_SCHEMA"
    arity_k: int
    relation_class: str  # "TOTAL_FUNCTIONAL" | "LOCAL_UNSAT"
    clause_lengths_signature: Tuple[int, ...]
    var_color_profile: Tuple[Any, ...]
    tt_profile_sorted: Tuple[Tuple[int, int, int], ...]
    canonical_clauses: Tuple[Tuple[int, ...], ...]
    sat_masks: Tuple[int, ...]
    sat_row_count: int
    eliminable_specs: List[Dict[str, Any]]
    required_premises: List[str]
    dag_depth: int
    acquisition_prim_ops: int
    mathematical_validity: str = "VERIFIED_EXACT"
    deployment_eligible: bool = True
    dependency_retention_required: bool = False
    runtime_uses: int = 0
    serialized_bytes: int = 0

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["clause_lengths_signature"] = list(self.clause_lengths_signature)
        d["canonical_clauses"] = [list(c) for c in self.canonical_clauses]
        d["sat_masks"] = list(self.sat_masks)
        d["tt_profile_sorted"] = [list(t) for t in self.tt_profile_sorted]
        return d


def build_s27_artifact_from_local_clauses(
    k: int,
    local_clauses: Sequence[Tuple[int, ...]],
    relation_class: str,
    required_premises: Sequence[str],
    acq_ops: int,
) -> Optional[S27SchemaArtifact]:
    """Build a canonical S27SchemaArtifact directly from local clauses (no generation tags!)."""
    if k < 2 or k > 6 or not local_clauses:
        return None
    if not _is_connected_local(k, local_clauses):
        return None
    canon_cls, _, _ = fast_canonicalize_clauses(k, local_clauses)
    sat_masks, _ = eval_clauses_bitmask(k, canon_cls)
    sat_rows = masks_to_rows(k, sat_masks)

    if relation_class == "LOCAL_UNSAT":
        if len(sat_rows) != 0:
            return None
        specs: List[Dict[str, Any]] = []
        tt_prof: Tuple[Tuple[int, int, int], ...] = ()
    elif relation_class == "TOTAL_FUNCTIONAL":
        if len(sat_rows) != (1 << (k - 1)):
            return None
        specs = extract_full_dep_functional_specs(k, sat_rows)
        if not specs:
            return None
        prof, _ = _tt_var_balance_and_sensitivity(k, sat_rows)
        tt_prof = tuple(sorted(prof))
    else:
        return None

    sha = schema_canonical_sha256(k, canon_cls, relation_class)
    aid = f"S27_K{k}_{relation_class[:4]}_{sha[:8]}"
    return S27SchemaArtifact(
        artifact_id=aid,
        canonical_sha256=sha,
        novelty_class="N2_DERIVED_ABSTRACTION" if required_premises else "N3_NEW_BASE_SCHEMA",
        arity_k=k,
        relation_class=relation_class,
        clause_lengths_signature=tuple(sorted(len(c) for c in canon_cls)),
        var_color_profile=clause_var_color_profile(k, canon_cls),
        tt_profile_sorted=tt_prof,
        canonical_clauses=canon_cls,
        sat_masks=tuple(sat_masks),
        sat_row_count=len(sat_masks),
        eliminable_specs=specs,
        required_premises=sorted(set(required_premises)),
        dag_depth=0,
        acquisition_prim_ops=acq_ops,
    )


class S27KnowledgeDAG:
    """Verified, cycle-free, multi-level indexed, semantic-deduplicated knowledge library."""

    def __init__(self) -> None:
        self.artifacts: Dict[str, S27SchemaArtifact] = {}
        self.by_canon_sha: Dict[str, str] = {}
        self.by_k_sig: Dict[Tuple[int, Tuple[int, ...]], List[str]] = {}
        self.by_k_sig_color: Dict[Tuple[int, Tuple[int, ...], Tuple[Any, ...]], List[str]] = {}
        self.by_k_tt_prof: Dict[Tuple[int, int, Tuple[Tuple[int, int, int], ...]], List[str]] = {}
        self.n0_syntactic_dupes_rejected: int = 0
        self.n1_semantic_dupes_rejected: int = 0
        self.invalid_or_poisoned_rejected: int = 0
        self.total_maintenance_prim_ops: int = 0

    def clone(self) -> "S27KnowledgeDAG":
        cp = S27KnowledgeDAG()
        for aid, art in self.artifacts.items():
            cp.artifacts[aid] = S27SchemaArtifact(
                artifact_id=art.artifact_id,
                canonical_sha256=art.canonical_sha256,
                novelty_class=art.novelty_class,
                arity_k=art.arity_k,
                relation_class=art.relation_class,
                clause_lengths_signature=tuple(art.clause_lengths_signature),
                var_color_profile=tuple(art.var_color_profile),
                tt_profile_sorted=tuple(art.tt_profile_sorted),
                canonical_clauses=tuple(tuple(c) for c in art.canonical_clauses),
                sat_masks=tuple(art.sat_masks),
                sat_row_count=art.sat_row_count,
                eliminable_specs=[dict(s) for s in art.eliminable_specs],
                required_premises=list(art.required_premises),
                dag_depth=art.dag_depth,
                acquisition_prim_ops=art.acquisition_prim_ops,
                mathematical_validity=art.mathematical_validity,
                deployment_eligible=art.deployment_eligible,
                dependency_retention_required=art.dependency_retention_required,
                runtime_uses=art.runtime_uses,
                serialized_bytes=art.serialized_bytes,
            )
        cp.by_canon_sha = dict(self.by_canon_sha)
        cp.by_k_sig = {k: list(v) for k, v in self.by_k_sig.items()}
        cp.by_k_sig_color = {k: list(v) for k, v in self.by_k_sig_color.items()}
        cp.by_k_tt_prof = {k: list(v) for k, v in self.by_k_tt_prof.items()}
        cp.n0_syntactic_dupes_rejected = self.n0_syntactic_dupes_rejected
        cp.n1_semantic_dupes_rejected = self.n1_semantic_dupes_rejected
        cp.invalid_or_poisoned_rejected = self.invalid_or_poisoned_rejected
        cp.total_maintenance_prim_ops = self.total_maintenance_prim_ops
        return cp

    def _creates_cycle(self, new_id: str, parents: Sequence[str]) -> bool:
        if new_id in parents:
            return True
        visited: Set[str] = set()
        stack = list(parents)
        while stack:
            cur = stack.pop()
            if cur == new_id:
                return True
            if cur in visited or cur not in self.artifacts:
                continue
            visited.add(cur)
            stack.extend(self.artifacts[cur].required_premises)
        return False

    def classify_and_register(self, art: S27SchemaArtifact) -> Tuple[str, Optional[str], int]:
        """Exact verification, cycle/poison rejection, and N0/N1/N2/N3 classification."""
        ops = 2
        for pid in art.required_premises:
            if pid not in self.artifacts or self.artifacts[pid].mathematical_validity != "VERIFIED_EXACT":
                self.invalid_or_poisoned_rejected += 1
                return "REJECTED_INVALID_PREMISE", None, ops
        if self._creates_cycle(art.artifact_id, art.required_premises):
            self.invalid_or_poisoned_rejected += 1
            return "REJECTED_CYCLE", None, ops

        # Independent internal truth-table check
        rows, op_v = eval_local_truth_table(art.arity_k, art.canonical_clauses)
        ops += op_v
        if len(rows) != art.sat_row_count:
            self.invalid_or_poisoned_rejected += 1
            return "REJECTED_UNSOUND", None, ops
        if art.relation_class == "LOCAL_UNSAT" and len(rows) != 0:
            self.invalid_or_poisoned_rejected += 1
            return "REJECTED_UNSOUND", None, ops
        if art.relation_class == "TOTAL_FUNCTIONAL":
            if len(rows) != (1 << (art.arity_k - 1)) or not extract_full_dep_functional_specs(art.arity_k, rows):
                self.invalid_or_poisoned_rejected += 1
                return "REJECTED_UNSOUND", None, ops

        # N0 exact SHA
        if art.canonical_sha256 in self.by_canon_sha:
            self.n0_syntactic_dupes_rejected += 1
            self.total_maintenance_prim_ops += ops
            return "N0_SYNTACTIC_DUPLICATE", self.by_canon_sha[art.canonical_sha256], ops

        # N0 clause isomorphism & N1 exact semantic truth-table equivalence
        bucket_tt = self.by_k_tt_prof.get((art.arity_k, art.sat_row_count, art.tt_profile_sorted), [])
        for ex_id in bucket_tt:
            ex = self.artifacts[ex_id]
            if find_signed_clause_isomorphism(art.arity_k, art.canonical_clauses, ex.canonical_clauses) is not None:
                self.n0_syntactic_dupes_rejected += 1
                self.total_maintenance_prim_ops += ops
                return "N0_SYNTACTIC_DUPLICATE", ex_id, ops
            sem_eq, op_eq = are_semantically_equivalent_signed(art.arity_k, art.canonical_clauses, ex.canonical_clauses)
            ops += op_eq
            if sem_eq:
                self.n1_semantic_dupes_rejected += 1
                self.total_maintenance_prim_ops += ops
                return "N1_SEMANTIC_DUPLICATE", ex_id, ops

        # Novel verified artifact (N2 derived vs N3 base)
        art.dag_depth = 0 if not art.required_premises else (1 + max(self.artifacts[p].dag_depth for p in art.required_premises))
        art.novelty_class = "N2_DERIVED_ABSTRACTION" if art.required_premises else "N3_NEW_BASE_SCHEMA"
        art.mathematical_validity = "VERIFIED_EXACT"
        art.serialized_bytes = len(json.dumps(art.to_dict(), sort_keys=True, separators=(",", ":")).encode())

        for pid in art.required_premises:
            self.artifacts[pid].dependency_retention_required = True

        self.artifacts[art.artifact_id] = art
        self.by_canon_sha[art.canonical_sha256] = art.artifact_id
        self.by_k_sig.setdefault((art.arity_k, art.clause_lengths_signature), []).append(art.artifact_id)
        col_key = (art.arity_k, art.clause_lengths_signature, tuple(sorted(art.var_color_profile)))
        self.by_k_sig_color.setdefault(col_key, []).append(art.artifact_id)
        self.by_k_tt_prof.setdefault((art.arity_k, art.sat_row_count, art.tt_profile_sorted), []).append(art.artifact_id)
        self.total_maintenance_prim_ops += ops
        return art.novelty_class, art.artifact_id, ops

    def total_serialized_bytes(self) -> int:
        return sum(a.serialized_bytes for a in self.artifacts.values())

    def digest(self) -> str:
        ids = sorted(self.artifacts.keys())
        return hashlib.sha256("|".join(ids).encode()).hexdigest()


# ---------------------------------------------------------------------------
# 3. Template-Free Library Matching (Syntactic + Semantic N1 Fallback!)
# ---------------------------------------------------------------------------

def _instantiate_match_sat_masks(art: S27SchemaArtifact, perm: Tuple[int, ...], flips: Tuple[int, ...]) -> Tuple[int, ...]:
    """Map canonical `art.sat_masks` back to local variable indices (0..k-1) of the matched tuple `vt`."""
    k = art.arity_k
    out: List[int] = []
    # perm[si] is 1-based canonical var; flips[si] in {+1, -1}
    for cm in art.sat_masks:
        lm = 0
        for si in range(k):
            c_idx = perm[si] - 1
            c_bit = (cm >> (k - 1 - c_idx)) & 1
            l_bit = c_bit if flips[si] == 1 else (1 - c_bit)
            lm = (lm << 1) | l_bit
        out.append(lm)
    return tuple(out)


def match_s27_dag_on_raw(
    raw: RawCNF,
    by_vs: Dict[Tuple[int, ...], List[Tuple[int, ...]]],
    dag: S27KnowledgeDAG,
    *,
    enable_semantic_n1_match: bool = True,
    allowed_ids: Optional[Set[str]] = None,
    use_color_index: bool = True,
) -> Tuple[List[Dict[str, Any]], int]:
    """Match all deployment-eligible schemas in `dag` on `RawCNF`, including N1 alternative encodings."""
    ops = len(raw.clauses)
    active_ids = [
        aid for aid, a in dag.artifacts.items()
        if a.deployment_eligible and (allowed_ids is None or aid in allowed_ids)
    ]
    if not active_ids:
        return [], ops
    active_set = set(active_ids)
    ks_present = sorted({dag.artifacts[aid].arity_k for aid in active_ids})

    # Collect candidate local tuples from incidence structure (exact clause varsets + connected pairs up to k=4)
    cand_by_k: Dict[int, Set[Tuple[int, ...]]] = {k: set() for k in ks_present}
    bin_adj: Dict[int, Set[int]] = {}
    vs_list = list(by_vs.keys())
    for vs in vs_list:
        lk = len(vs)
        if lk in cand_by_k:
            cand_by_k[lk].add(vs)
        if lk == 2:
            bin_adj.setdefault(vs[0], set()).add(vs[1])
            bin_adj.setdefault(vs[1], set()).add(vs[0])

    # Pairwise merges of 2-var and 3-var clause sets to surface multi-clause k=3 and k=4 blocks (e.g. MUX4, MAJ3, AND4!)
    if 3 in cand_by_k or 4 in cand_by_k:
        for u, nbs in bin_adj.items():
            if len(nbs) >= 2:
                nbl = sorted(nbs)
                for i in range(len(nbl)):
                    for j in range(i + 1, len(nbl)):
                        if 3 in cand_by_k:
                            cand_by_k[3].add(tuple(sorted((u, nbl[i], nbl[j]))))
        if 4 in cand_by_k:
            # 3-clause varsets sharing 2 vars -> 4-var gates like MUX4/MAJ3!
            v3_by_pair: Dict[Tuple[int, int], List[Tuple[int, ...]]] = {}
            for vs in vs_list:
                if len(vs) == 3:
                    for p in ((vs[0], vs[1]), (vs[0], vs[2]), (vs[1], vs[2])):
                        v3_by_pair.setdefault(p, []).append(vs)
            for grp in v3_by_pair.values():
                if len(grp) >= 2:
                    for i in range(len(grp)):
                        for j in range(i + 1, len(grp)):
                            u4 = tuple(sorted(set(grp[i]) | set(grp[j])))
                            if len(u4) == 4:
                                cand_by_k[4].add(u4)
            # Also binary-star 3-edges from one hub -> 4-var AND4/OR3!
            for u, nbs in bin_adj.items():
                if len(nbs) >= 3:
                    nbl = sorted(nbs)
                    if len(nbl) <= 8:
                        for comb in itertools.combinations(nbl, 3):
                            cand_by_k[4].add(tuple(sorted((u,) + comb)))

    matches: List[Dict[str, Any]] = []
    seen: Set[Tuple[Tuple[int, ...], str]] = set()

    for k in ks_present:
        for vt in sorted(cand_by_k[k]):
            sub_cls = _collect_local_clauses(vt, by_vs)
            if len(sub_cls) < 2:
                continue
            loc_cls = _localize_clauses(vt, sub_cls)
            if len({abs(l) for cl in loc_cls for l in cl}) != k:
                continue
            sig = tuple(sorted(len(c) for c in loc_cls))
            ops += len(loc_cls)
            matched_here = False

            # Fast Level-1 syntactic index (color-refined O(1) bucket!)
            if use_color_index:
                col_s = tuple(sorted(clause_var_color_profile(k, loc_cls)))
                bucket = dag.by_k_sig_color.get((k, sig, col_s), [])
            else:
                bucket = dag.by_k_sig.get((k, sig), [])

            for aid in bucket:
                if aid not in active_set or (vt, aid) in seen:
                    continue
                art = dag.artifacts[aid]
                iso = find_signed_clause_isomorphism(k, loc_cls, art.canonical_clauses)
                ops += k * len(loc_cls)
                if iso is not None:
                    perm, flips = iso
                    seen.add((vt, aid))
                    matches.append({
                        "aid": aid, "art": art, "k": k, "vt": vt,
                        "sub_cls": sub_cls, "perm": perm, "flips": flips,
                        "sat_masks_local": _instantiate_match_sat_masks(art, perm, flips),
                        "match_mode": "SYNTACTIC",
                    })
                    matched_here = True
                    break

            # Level-2 exact N1 semantic match for alternative encodings on compact k <= 4 blocks!
            if (not matched_here) and enable_semantic_n1_match and k <= 4 and len(sub_cls) >= 3:
                sat_m, op_tt = eval_clauses_bitmask(k, loc_cls)
                ops += op_tt
                if len(sat_m) in (0, 1 << (k - 1)):
                    rows_loc = masks_to_rows(k, sat_m)
                    prof_s = tuple(sorted(_tt_var_balance_and_sensitivity(k, rows_loc)[0])) if rows_loc else ()
                    tt_bucket = dag.by_k_tt_prof.get((k, len(sat_m), prof_s), [])
                    for aid in tt_bucket:
                        if aid not in active_set or (vt, aid) in seen:
                            continue
                        art = dag.artifacts[aid]
                        iso_tt, op_iso = find_signed_tt_isomorphism(k, rows_loc, masks_to_rows(k, art.sat_masks))
                        ops += op_iso
                        if iso_tt is not None:
                            perm, flips = iso_tt
                            seen.add((vt, aid))
                            matches.append({
                                "aid": aid, "art": art, "k": k, "vt": vt,
                                "sub_cls": sub_cls, "perm": perm, "flips": flips,
                                "sat_masks_local": tuple(sat_m),
                                "match_mode": "SEMANTIC_N1",
                            })
                            break

    return matches, ops


# ---------------------------------------------------------------------------
# 4. ONE Uniform Template-Free Relational-Join + Existential-Projection Composer
# ---------------------------------------------------------------------------

def uniform_relational_join_compose(
    m1: Dict[str, Any],
    m2: Dict[str, Any],
    all_matches: Sequence[Dict[str, Any]],
    by_vs: Dict[Tuple[int, ...], List[Tuple[int, ...]]],
) -> Tuple[Optional[S27SchemaArtifact], List[str], Tuple[int, ...], Tuple[int, ...], int]:
    """Single general mathematical composition operator (ZERO family/arity/case hardcoding!).

    Given two overlapping verified relations R1(V1) and R2(V2) with |V1 U V2| <= 6:
      1. Collects all matched relations M_i with V_i subset of U = V1 U V2 (induced subgraph closure).
      2. Computes the exact relational join R_U = intersection of lifted truth tables over U.
      3. If R_U is empty -> checks minimal LOCAL_UNSAT via independent raw-CNF entailment.
      4. Otherwise, for each shared variable z in V1 & V2, computes existential projection
         exists z. R_U -> if non-degenerate TOTAL_FUNCTIONAL of arity |U|-1, synthesizes exact
         prime-implicate clauses and verifies independently against raw CNF!
    """
    s1 = set(m1["vt"])
    s2 = set(m2["vt"])
    shared = sorted(s1 & s2)
    if not shared:
        return None, [], (), (), 0
    u_vars = tuple(sorted(s1 | s2))
    ku = len(u_vars)
    if ku < 3 or ku > 6:
        return None, [], (), (), 0

    # Gather all verified matches whose scope lies inside U (topological subgraph closure!)
    involved = [m1, m2]
    used_keys = {(m1["vt"], m1["aid"]), (m2["vt"], m2["aid"])}
    u_set = set(u_vars)
    for mx in all_matches:
        k_mx = (mx["vt"], mx["aid"])
        if k_mx not in used_keys and set(mx["vt"]).issubset(u_set):
            involved.append(mx)
            used_keys.add(k_mx)

    parents = sorted({mx["aid"] for mx in involved})
    pos_u = {v: i for i, v in enumerate(u_vars)}
    ops = 4

    # Exact relational join over 2^ku assignments using each verified relation's bitmask truth table!
    # Start with allowed assignments from m1 lifted onto U, then filter by every other involved match.
    allowed_sets = [set(mx["sat_masks_local"]) for mx in involved]
    proj_maps = [[pos_u[v] for v in mx["vt"]] for mx in involved]

    joined_masks: List[int] = []
    n_u = 1 << ku
    for um in range(n_u):
        ok = True
        for m_idx, pmap in enumerate(proj_maps):
            ops += 1
            sub_m = 0
            for p in pmap:
                sub_m = (sub_m << 1) | ((um >> (ku - 1 - p)) & 1)
            if sub_m not in allowed_sets[m_idx]:
                ok = False
                break
        if ok:
            joined_masks.append(um)

    raw_sub_cls = _collect_local_clauses(u_vars, by_vs)
    if not raw_sub_cls:
        return None, [], (), (), ops

    # Branch 1: Relational join is empty -> verify minimal LOCAL_UNSAT independently on raw CNF!
    if len(joined_masks) == 0:
        ok_raw, _, op_raw = verify_raw_cnf_entailment_independent(
            u_vars, raw_sub_cls, u_vars, (), "LOCAL_UNSAT"
        )
        ops += op_raw
        if ok_raw:
            loc_raw = _localize_clauses(u_vars, raw_sub_cls)
            art = build_s27_artifact_from_local_clauses(ku, loc_raw, "LOCAL_UNSAT", parents, ops)
            if art is not None:
                return art, parents, u_vars, u_vars, ops
        return None, [], (), (), ops

    # Branch 2: Existential projection over any single shared bridge variable z in V1 & V2!
    kp = ku - 1
    target_rows = 1 << (kp - 1)
    if kp >= 3:
        joined_rows = masks_to_rows(ku, joined_masks)
        for z_var in shared:
            z_pos = pos_u[z_var]
            tgt_vars = u_vars[:z_pos] + u_vars[z_pos + 1:]
            proj_set = {r[:z_pos] + r[z_pos + 1:] for r in joined_rows}
            ops += len(joined_rows)
            if len(proj_set) != target_rows:
                continue
            if not extract_full_dep_functional_specs(kp, list(proj_set)):
                continue
            forb = [b for b in itertools.product((0, 1), repeat=kp) if b not in proj_set]
            proj_cls = fast_prime_implicates_bitmask(kp, forb)
            ops += (1 << kp) * max(1, len(proj_cls))
            # INDEPENDENT raw-CNF entailment verification!
            ok_raw, _, op_raw = verify_raw_cnf_entailment_independent(
                u_vars, raw_sub_cls, tgt_vars, proj_cls, "TOTAL_FUNCTIONAL"
            )
            ops += op_raw
            if ok_raw:
                art = build_s27_artifact_from_local_clauses(kp, proj_cls, "TOTAL_FUNCTIONAL", parents, ops)
                if art is not None:
                    return art, parents, u_vars, tgt_vars, ops

    return None, [], (), (), ops


# ---------------------------------------------------------------------------
# 5. Expressivity-Matched Primitive Verification & Independent Symbolic Baselines
# ---------------------------------------------------------------------------

def verify_raw_varset_primitive(
    vt: Tuple[int, ...],
    by_vs: Dict[Tuple[int, ...], List[Tuple[int, ...]]],
    *,
    allow_projection: bool = True,
) -> Tuple[Optional[S27SchemaArtifact], int]:
    """Primitive verifier (ZERO library) checking raw subclauses on `vt` (k in 2..6) for minimal UNSAT,
    direct TOTAL_FUNCTIONAL, or 1-bridge existential projection — verified by the exact same independent verifier!"""
    k = len(vt)
    sub_cls = _collect_local_clauses(vt, by_vs)
    if len(sub_cls) < 2:
        return None, 1
    loc_cls = _localize_clauses(vt, sub_cls)
    if len({abs(l) for cl in loc_cls for l in cl}) != k or not _is_connected_local(k, loc_cls):
        return None, 2

    sat_masks, ops = eval_clauses_bitmask(k, loc_cls)

    # 1. Minimal Local UNSAT
    if len(sat_masks) == 0:
        ok_raw, _, op_r = verify_raw_cnf_entailment_independent(vt, sub_cls, vt, (), "LOCAL_UNSAT")
        ops += op_r
        if ok_raw:
            min_cls, op_m = extract_minimal_essential_clauses(k, loc_cls, "LOCAL_UNSAT") if k <= 3 else (loc_cls, 0)
            ops += op_m
            art = build_s27_artifact_from_local_clauses(k, min_cls, "LOCAL_UNSAT", [], ops)
            if art is not None:
                return art, ops
        return None, ops

    # 2. Direct TOTAL_FUNCTIONAL on `vt` (k in 2..4)
    if k <= 4 and len(sat_masks) == (1 << (k - 1)):
        rows = masks_to_rows(k, sat_masks)
        if extract_full_dep_functional_specs(k, rows):
            forb = [b for b in itertools.product((0, 1), repeat=k) if b not in set(rows)]
            prime_cls = fast_prime_implicates_bitmask(k, forb)
            ops += (1 << k) * max(1, len(prime_cls))
            ok_raw, _, op_r = verify_raw_cnf_entailment_independent(vt, sub_cls, vt, prime_cls, "TOTAL_FUNCTIONAL")
            ops += op_r
            if ok_raw:
                art = build_s27_artifact_from_local_clauses(k, prime_cls, "TOTAL_FUNCTIONAL", [], ops)
                if art is not None:
                    return art, ops

    # 3. 1-Bridge Existential Projection (k in 4..6 -> kp = k-1 in 3..5)
    if allow_projection and 4 <= k <= 6:
        sat_rows = masks_to_rows(k, sat_masks)
        kp = k - 1
        target_rows = 1 << (kp - 1)
        for z in range(k):
            proj_set = {r[:z] + r[z + 1:] for r in sat_rows}
            ops += len(sat_rows)
            if len(proj_set) != target_rows:
                continue
            if not extract_full_dep_functional_specs(kp, list(proj_set)):
                continue
            forb = [b for b in itertools.product((0, 1), repeat=kp) if b not in proj_set]
            proj_cls = fast_prime_implicates_bitmask(kp, forb)
            ops += (1 << kp) * max(1, len(proj_cls))
            tgt_vars = vt[:z] + vt[z + 1:]
            ok_raw, _, op_r = verify_raw_cnf_entailment_independent(vt, sub_cls, tgt_vars, proj_cls, "TOTAL_FUNCTIONAL")
            ops += op_r
            if ok_raw:
                art = build_s27_artifact_from_local_clauses(kp, proj_cls, "TOTAL_FUNCTIONAL", [], ops)
                if art is not None:
                    return art, ops

    return None, ops


def _enumerate_primitive_candidates(
    by_vs: Dict[Tuple[int, ...], List[Tuple[int, ...]]],
    *,
    binary_first: bool = False,
) -> List[Tuple[int, ...]]:
    """Deterministic connected-subgraph candidate enumeration over raw clause incidence graph (ZERO library)."""
    vs_list = sorted(by_vs.keys())
    vs_sets = [set(v) for v in vs_list]
    seen: Set[Tuple[int, ...]] = set()
    cands_small: List[Tuple[int, ...]] = []  # k in 2..4 direct blocks & binary merges
    cands_higher: List[Tuple[int, ...]] = []  # k in 4..6 bridge merges

    # 1. Exact clause varsets (k=2, 3) & binary-star triangles/quads
    bin_adj: Dict[int, Set[int]] = {}
    for vs in vs_list:
        if len(vs) == 2:
            bin_adj.setdefault(vs[0], set()).add(vs[1])
            bin_adj.setdefault(vs[1], set()).add(vs[0])
            if vs not in seen and len(by_vs[vs]) >= 2:
                seen.add(vs)
                cands_small.append(vs)
        elif len(vs) == 3 and vs not in seen and len(by_vs[vs]) >= 3:
            seen.add(vs)
            cands_small.append(vs)

    # Connected binary cycles / chains (k=3, 4)
    bin_cycles: List[Tuple[int, ...]] = []
    for u, nbs in sorted(bin_adj.items()):
        nbl = sorted(nbs)
        for i in range(len(nbl)):
            for j in range(i + 1, len(nbl)):
                t3 = tuple(sorted((u, nbl[i], nbl[j])))
                if t3 not in seen:
                    seen.add(t3)
                    bin_cycles.append(t3)
        if len(nbl) >= 3 and len(nbl) <= 8:
            for comb in itertools.combinations(nbl, 3):
                t4 = tuple(sorted((u,) + comb))
                if t4 not in seen:
                    seen.add(t4)
                    bin_cycles.append(t4)
        # 2-hop binary path u-v-w-x for 4-var binary cycles
        for v in nbl:
            for w in sorted(bin_adj.get(v, ())):
                if w == u:
                    continue
                for x in sorted(bin_adj.get(w, ())):
                    if x in (u, v):
                        continue
                    if u in bin_adj.get(x, ()):
                        t4 = tuple(sorted((u, v, w, x)))
                        if t4 not in seen:
                            seen.add(t4)
                            bin_cycles.append(t4)

    # 2. Connected pairs of clause variable sets sharing >= 1 var (surfaces MUX4, MAJ3, XOR_AND4, MUX_AND5, etc.)
    # First group varsets by shared variable for fast O(deg^2) merge!
    v_to_vs: Dict[int, List[int]] = {}
    for idx, vs in enumerate(vs_list):
        for v in vs:
            v_to_vs.setdefault(v, []).append(idx)

    # Collect multi-clause core blocks (vars appearing together in >=2 clauses or 2-step merges up to k=6)
    core_blocks: List[Tuple[int, ...]] = []
    core_seen: Set[Tuple[int, ...]] = set()
    # Add 3-var clause-pair merges sharing 2 vars (4-var MUX/MAJ blocks!)
    v3_by_pair: Dict[Tuple[int, int], List[Tuple[int, ...]]] = {}
    for vs in vs_list:
        if len(vs) == 3:
            for p in ((vs[0], vs[1]), (vs[0], vs[2]), (vs[1], vs[2])):
                v3_by_pair.setdefault(p, []).append(vs)
    for grp in v3_by_pair.values():
        if len(grp) >= 2:
            for i in range(len(grp)):
                for j in range(i + 1, len(grp)):
                    u4 = tuple(sorted(set(grp[i]) | set(grp[j])))
                    if len(u4) == 4 and u4 not in seen:
                        seen.add(u4)
                        cands_small.append(u4)
                        if u4 not in core_seen:
                            core_seen.add(u4)
                            core_blocks.append(u4)

    # Add dense base blocks (k=2..4) with >=2 clauses
    for vt in cands_small + bin_cycles:
        if len(_collect_local_clauses(vt, by_vs)) >= 2 and vt not in core_seen:
            core_seen.add(vt)
            core_blocks.append(vt)
    for vs in vs_list:
        if len(vs) in (2, 3, 4) and len(by_vs[vs]) >= 2 and vs not in core_seen:
            core_seen.add(vs)
            core_blocks.append(vs)

    # Pairwise merges of core blocks sharing >= 1 variable -> k in 4..6!
    for i in range(len(core_blocks)):
        si = set(core_blocks[i])
        for j in range(i + 1, len(core_blocks)):
            sj = set(core_blocks[j])
            if si & sj:
                u = tuple(sorted(si | sj))
                if 4 <= len(u) <= 6 and u not in seen:
                    if len(_collect_local_clauses(u, by_vs)) >= 5:
                        seen.add(u)
                        cands_higher.append(u)

    # Also general overlapping clause-varset pairs for completeness (covers missing-prereq 4-clause OR3 + XOR3!)
    for i in range(len(vs_list)):
        si = vs_sets[i]
        for j in range(i + 1, len(vs_list)):
            sj = vs_sets[j]
            if si & sj:
                u = tuple(sorted(si | sj))
                if 4 <= len(u) <= 6 and u not in seen:
                    if len(_collect_local_clauses(u, by_vs)) >= 5:
                        seen.add(u)
                        cands_higher.append(u)

    # Domain-neutral density ordering (higher clause-to-variable ratio first!) avoids wasting budget on sparse bg!
    cands_higher.sort(key=lambda u: (-len(_collect_local_clauses(u, by_vs)) / len(u), len(u), u))
    cands_small.sort(key=lambda u: (-len(_collect_local_clauses(u, by_vs)) / len(u), len(u), u))

    if binary_first:
        return bin_cycles + cands_small + cands_higher
    return cands_higher + cands_small + bin_cycles


def run_fixed_conv_preproc_baseline(raw: RawCNF, op_budget: int = S27_DEFAULT_OP_BUDGET) -> Dict[str, Any]:
    """Arm H: Independent textbook symbolic baseline — 2-SAT Tarjan SCC implication-cycle detector + unit prop + BVE!"""
    w0 = time.perf_counter()
    c0 = time.process_time()
    ops = len(raw.clauses)
    cands = 0

    # 1. Exact 2-SAT implication graph + Tarjan SCC (discovers all binary equivalences & 2-SAT UNSAT cycles!)
    adj: Dict[int, List[int]] = {}
    bin_cls = [c for c in raw.clauses if len(c) == 2]
    for a, b in bin_cls:
        adj.setdefault(-a, []).append(b)
        adj.setdefault(-b, []).append(a)
        ops += 2

    # Tarjan SCC on signed literals
    index_cnt = 0
    idx_map: Dict[int, int] = {}
    low_map: Dict[int, int] = {}
    on_stack: Set[int] = set()
    stack: List[int] = []
    sccs: List[List[int]] = []

    def _strong(v: int) -> None:
        nonlocal index_cnt, ops
        idx_map[v] = low_map[v] = index_cnt
        index_cnt += 1
        stack.append(v)
        on_stack.add(v)
        for nb in adj.get(v, ()):
            ops += 1
            if nb not in idx_map:
                _strong(nb)
                low_map[v] = min(low_map[v], low_map[nb])
            elif nb in on_stack:
                low_map[v] = min(low_map[v], idx_map[nb])
        if low_map[v] == idx_map[v]:
            comp: List[int] = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                comp.append(w)
                if w == v:
                    break
            sccs.append(comp)

    all_lits = sorted({l for c in bin_cls for l in (c[0], -c[0], c[1], -c[1])})
    for l in all_lits:
        if l not in idx_map:
            _strong(l)

    by_vs = _index_clauses_by_varset(raw.clauses)
    for comp in sccs:
        cset = set(comp)
        vars_in_comp = sorted({abs(l) for l in comp})
        # Contradiction SCC: contains both +v and -v!
        if any(-l in cset for l in comp) and 2 <= len(vars_in_comp) <= 6:
            cands += 1
            vt = tuple(vars_in_comp)
            art, op_v = verify_raw_varset_primitive(vt, by_vs, allow_projection=False)
            ops += op_v
            if art is not None:
                return {
                    "found": True, "outcome": "CONV_2SAT_SCC_UNSAT", "artifact": art,
                    "arity_k": art.arity_k, "relation_class": art.relation_class,
                    "candidates_checked": cands, "prim_ops": ops,
                    "cpu_sec": time.process_time() - c0, "wall_sec": time.perf_counter() - w0,
                }
        # Equivalence SCC: >= 2 distinct vars mutually imply each other!
        if len(vars_in_comp) >= 2:
            for u, v in itertools.combinations(vars_in_comp, 2):
                vt = (u, v)
                if len(_collect_local_clauses(vt, by_vs)) >= 2:
                    cands += 1
                    art, op_v = verify_raw_varset_primitive(vt, by_vs, allow_projection=False)
                    ops += op_v
                    if art is not None:
                        return {
                            "found": True, "outcome": "CONV_2SAT_SCC_EQUIV", "artifact": art,
                            "arity_k": art.arity_k, "relation_class": art.relation_class,
                            "candidates_checked": cands, "prim_ops": ops,
                            "cpu_sec": time.process_time() - c0, "wall_sec": time.perf_counter() - w0,
                        }

    # 2. Bounded Variable Elimination (BVE) check on variables appearing in 3..6 clauses (detects simple AND/XOR gates)
    var_cls: Dict[int, List[Tuple[int, ...]]] = {}
    for cl in raw.clauses:
        for l in cl:
            var_cls.setdefault(abs(l), []).append(cl)
    for v in sorted(var_cls.keys()):
        if ops >= op_budget:
            break
        vcl = var_cls[v]
        if 2 <= len(vcl) <= 6:
            nb_vars = tuple(sorted({abs(l) for cl in vcl for l in cl}))
            if 2 <= len(nb_vars) <= 4:
                cands += 1
                art, op_v = verify_raw_varset_primitive(nb_vars, by_vs, allow_projection=False)
                ops += op_v
                if art is not None:
                    return {
                        "found": True, "outcome": "CONV_BVE_GATE", "artifact": art,
                        "arity_k": art.arity_k, "relation_class": art.relation_class,
                        "candidates_checked": cands, "prim_ops": ops,
                        "cpu_sec": time.process_time() - c0, "wall_sec": time.perf_counter() - w0,
                    }

    return {
        "found": False, "outcome": "ABSTAINED_NO_LAW", "artifact": None,
        "arity_k": 0, "relation_class": "NONE",
        "candidates_checked": cands, "prim_ops": ops,
        "cpu_sec": time.process_time() - c0, "wall_sec": time.perf_counter() - w0,
    }


def run_strong_symbolic_projection_baseline(raw: RawCNF, op_budget: int = S27_DEFAULT_OP_BUDGET) -> Dict[str, Any]:
    """Arm I: Independent textbook Davis-Putnam lowest-degree bridge elimination (NO persistent library!).

    For each variable z sorted by compact clause-neighborhood size (3..6 total vars), collects z's exact
    incident clauses (which form the bridge neighborhood!) and runs the exact same independent verifier!
    """
    w0 = time.perf_counter()
    c0 = time.process_time()
    by_vs = _index_clauses_by_varset(raw.clauses)
    ops = len(raw.clauses)
    cands = 0

    var_cls: Dict[int, List[Tuple[int, ...]]] = {}
    for cl in raw.clauses:
        for l in cl:
            var_cls.setdefault(abs(l), []).append(cl)

    # Sort bridge variables: prioritize higher-order multi-clause bridges (len(vt)>=5) BEFORE base k<=4 blocks
    # so Davis-Putnam projection actually discovers composed laws instead of stopping on trivial sub-blocks!
    bridge_cands: List[Tuple[int, float, Tuple[int, ...]]] = []
    seen_vt: Set[Tuple[int, ...]] = set()
    for z, zcl in var_cls.items():
        if len(zcl) < 2:
            continue
        vt = tuple(sorted({abs(l) for cl in zcl for l in cl}))
        if 2 <= len(vt) <= 6 and vt not in seen_vt:
            seen_vt.add(vt)
            # Bridge-first priority (k>=5 bridge neighborhoods first, then clause density)
            prio_tier = 0 if len(vt) >= 5 else 1
            bridge_cands.append((prio_tier, -len(zcl) / len(vt), vt))
    bridge_cands.sort()

    for _, _, vt in bridge_cands:
        if ops >= op_budget:
            return {
                "found": False, "outcome": "BUDGET_EXHAUSTED", "artifact": None,
                "arity_k": 0, "relation_class": "NONE",
                "candidates_checked": cands, "prim_ops": ops,
                "cpu_sec": time.process_time() - c0, "wall_sec": time.perf_counter() - w0,
            }
        cands += 1
        art, op_v = verify_raw_varset_primitive(vt, by_vs, allow_projection=True)
        ops += op_v
        if art is not None:
            return {
                "found": True, "outcome": "SYMBOLIC_DP_BRIDGE", "artifact": art,
                "arity_k": art.arity_k, "relation_class": art.relation_class,
                "candidates_checked": cands, "prim_ops": ops,
                "cpu_sec": time.process_time() - c0, "wall_sec": time.perf_counter() - w0,
            }

    # Fallback: 2-SAT Tarjan SCC for binary cycles where each var has degree 2
    r_scc = run_fixed_conv_preproc_baseline(raw, op_budget=max(1, op_budget - ops))
    r_scc["prim_ops"] += ops
    r_scc["candidates_checked"] += cands
    r_scc["wall_sec"] = time.perf_counter() - w0
    r_scc["cpu_sec"] = time.process_time() - c0
    return r_scc


# ---------------------------------------------------------------------------
# 6. Unified Fixed-Budget Discovery Engine (Arms A-G & P4 Metacognition Modes!)
# ---------------------------------------------------------------------------

def discover_s27_task(
    raw: RawCNF,
    dag: S27KnowledgeDAG,
    *,
    enable_composition: bool = True,
    uniform_blind_lib_enum: bool = False,
    register_updates: bool = True,
    enable_semantic_n1_match: bool = True,
    op_budget: int = S27_DEFAULT_OP_BUDGET,
    allowed_ids: Optional[Set[str]] = None,
    strategy_mode: str = "DEFAULT",  # DEFAULT | BINARY_FIRST | LIB_FIRST_AGGRESSIVE | FAST_ABSTAIN | DP_BRIDGE
) -> Dict[str, Any]:
    """Unified, template-free, fixed-budget discovery engine strictly on `RawCNF` (ZERO metadata/labels!)."""
    w0 = time.perf_counter()
    c0 = time.process_time()
    by_vs = _index_clauses_by_varset(raw.clauses)
    ops = len(raw.clauses)
    cands = 0

    def _ret(
        found: bool,
        outcome: str,
        art: Optional[S27SchemaArtifact],
        method: str,
        parents: Sequence[str] = (),
    ) -> Dict[str, Any]:
        return {
            "found": found,
            "outcome": outcome,
            "method": method,
            "artifact_id": art.artifact_id if art is not None else None,
            "arity_k": art.arity_k if art is not None else 0,
            "relation_class": art.relation_class if art is not None else "NONE",
            "parents_used": list(parents),
            "dag_depth": art.dag_depth if art is not None else 0,
            "candidates_checked": cands,
            "prim_ops": ops,
            "cpu_sec": time.process_time() - c0,
            "wall_sec": time.perf_counter() - w0,
        }

    # Optional metacognitive mode: FAST_ABSTAIN (for sparse unstructured negative controls!)
    # Only checks library matches + quick binary/small check under tight early-stop budget!
    eff_budget = min(op_budget, 3500) if strategy_mode == "FAST_ABSTAIN" else op_budget

    # Optional metacognitive mode: BINARY_FIRST (runs O(m) 2-SAT Tarjan SCC contradiction cycle check first;
    # does NOT return trivial k=2/3 BVE sub-blocks before attempting multi-block relational composition!)
    if strategy_mode == "BINARY_FIRST":
        r_bin = run_fixed_conv_preproc_baseline(raw, op_budget=eff_budget)
        ops += r_bin["prim_ops"]
        cands += r_bin["candidates_checked"]
        if r_bin["found"] and r_bin["artifact"] is not None and r_bin["outcome"] == "CONV_2SAT_SCC_UNSAT":
            art_b: S27SchemaArtifact = r_bin["artifact"]
            out_lbl = "KNOWN_VERIFIED_MATCH"
            if register_updates:
                oc, aid_r, op_r = dag.classify_and_register(art_b)
                ops += op_r
                out_lbl = "NOVEL_VERIFIED_DISCOVERY" if oc in ("N2_DERIVED_ABSTRACTION", "N3_NEW_BASE_SCHEMA") else "KNOWN_VERIFIED_MATCH"
                if aid_r and aid_r in dag.artifacts:
                    art_b = dag.artifacts[aid_r]
            return _ret(True, out_lbl, art_b, "binary_scc_unsat_first")

    # Step 1: Match existing verified schemas in `dag` (syntactic + N1 semantic!)
    lib_matches: List[Dict[str, Any]] = []
    if dag.artifacts and strategy_mode != "DP_BRIDGE":
        lib_matches, op_m = match_s27_dag_on_raw(
            raw, by_vs, dag,
            enable_semantic_n1_match=enable_semantic_n1_match,
            allowed_ids=allowed_ids,
        )
        ops += op_m

    # Step 2: Uniform Relational-Join + Existential-Projection over overlapping matched library schemas!
    if enable_composition and len(lib_matches) >= 2 and ops < eff_budget:
        pair_cands: List[Tuple[int, Tuple[int, ...], Dict[str, Any], Dict[str, Any]]] = []
        seen_p: Set[Tuple[Tuple[int, ...], Tuple[int, ...]]] = set()
        for i in range(len(lib_matches)):
            m1 = lib_matches[i]
            s1 = set(m1["vt"])
            for j in range(i + 1, len(lib_matches)):
                m2 = lib_matches[j]
                s2 = set(m2["vt"])
                if not (s1 & s2):
                    continue
                uv = tuple(sorted(s1 | s2))
                pk = (m1["vt"], m2["vt"])
                if 3 <= len(uv) <= 6 and pk not in seen_p:
                    seen_p.add(pk)
                    # Arm G (blind uniform enum) uses prio=0; Arm E prioritizes higher-arity overlapping pairs!
                    prio = 0 if uniform_blind_lib_enum else -(m1["k"] + m2["k"])
                    pair_cands.append((prio, uv, m1, m2))
        if not uniform_blind_lib_enum:
            pair_cands.sort(key=lambda x: (x[0], x[1]))

        for _, _, m1, m2 in pair_cands:
            if ops >= eff_budget:
                break
            cands += 1
            art_c, parents, _, _, op_c = uniform_relational_join_compose(m1, m2, lib_matches, by_vs)
            ops += op_c
            if art_c is not None:
                out_lbl = "KNOWN_VERIFIED_MATCH"
                if register_updates:
                    oc, aid_r, op_r = dag.classify_and_register(art_c)
                    ops += op_r
                    out_lbl = "NOVEL_VERIFIED_DISCOVERY" if oc in ("N2_DERIVED_ABSTRACTION", "N3_NEW_BASE_SCHEMA") else "KNOWN_VERIFIED_MATCH"
                    if aid_r and aid_r in dag.artifacts:
                        art_c = dag.artifacts[aid_r]
                    for pid in parents:
                        if pid in dag.artifacts:
                            dag.artifacts[pid].runtime_uses += 1
                else:
                    if art_c.canonical_sha256 not in dag.by_canon_sha:
                        out_lbl = "NOVEL_VERIFIED_DISCOVERY"
                return _ret(
                    True, out_lbl, art_c,
                    "blind_enum_same_lib" if uniform_blind_lib_enum else "uniform_relational_join",
                    parents=parents,
                )

    # Optional metacognitive mode: LIB_FIRST_AGGRESSIVE tries DP bridge next before broad primitive search!
    if strategy_mode in ("DP_BRIDGE", "LIB_FIRST_AGGRESSIVE") and ops < eff_budget:
        r_dp = run_strong_symbolic_projection_baseline(raw, op_budget=max(1, eff_budget - ops))
        ops += r_dp["prim_ops"]
        cands += r_dp["candidates_checked"]
        if r_dp["found"] and r_dp["artifact"] is not None:
            art_d: S27SchemaArtifact = r_dp["artifact"]
            out_lbl = "KNOWN_VERIFIED_MATCH"
            if register_updates:
                oc, aid_r, op_r = dag.classify_and_register(art_d)
                ops += op_r
                out_lbl = "NOVEL_VERIFIED_DISCOVERY" if oc in ("N2_DERIVED_ABSTRACTION", "N3_NEW_BASE_SCHEMA") else "KNOWN_VERIFIED_MATCH"
                if aid_r and aid_r in dag.artifacts:
                    art_d = dag.artifacts[aid_r]
            return _ret(True, out_lbl, art_d, "dp_bridge_projection")

    # Step 3: Expressivity-matched primitive search (under strict fixed `eff_budget`!)
    if strategy_mode != "FAST_ABSTAIN":
        prim_vts = _enumerate_primitive_candidates(by_vs, binary_first=(strategy_mode == "BINARY_FIRST"))
        ops += len(prim_vts) * 2
        for vt in prim_vts:
            if ops >= eff_budget:
                # If we already had a verified library match on a base task, recognize it cleanly!
                if lib_matches:
                    return _ret(True, "KNOWN_VERIFIED_MATCH", lib_matches[0]["art"], "library_match_fallback")
                return _ret(False, "BUDGET_EXHAUSTED", None, "budget_exhausted")
            cands += 1
            art_p, op_p = verify_raw_varset_primitive(vt, by_vs, allow_projection=True)
            ops += op_p
            if art_p is not None:
                out_lbl = "KNOWN_VERIFIED_MATCH"
                if register_updates:
                    oc, aid_r, op_r = dag.classify_and_register(art_p)
                    ops += op_r
                    out_lbl = "NOVEL_VERIFIED_DISCOVERY" if oc in ("N2_DERIVED_ABSTRACTION", "N3_NEW_BASE_SCHEMA") else "KNOWN_VERIFIED_MATCH"
                    if aid_r and aid_r in dag.artifacts:
                        art_p = dag.artifacts[aid_r]
                else:
                    if art_p.canonical_sha256 not in dag.by_canon_sha:
                        out_lbl = "NOVEL_VERIFIED_DISCOVERY"
                return _ret(True, out_lbl, art_p, "primitive_raw_search")

    # Step 4: If a single-block base task already matched an existing verified library schema (fixing S26 Cat B!)
    # Under FAST_ABSTAIN (which skipped Step 3), only return a single-block match if there are <= 1 matches
    # (prevents sub-problem reward aliasing where skipping Step 3 echoes a trivial sub-block of a multi-block law!).
    if lib_matches and (strategy_mode != "FAST_ABSTAIN" or len(lib_matches) == 1):
        return _ret(True, "KNOWN_VERIFIED_MATCH", lib_matches[0]["art"], "existing_library_recognition")

    return _ret(False, "ABSTAINED_NO_LAW", None, "abstained_no_law")


def is_task_negative_control(family: str) -> bool:
    return family.startswith("NEG_CONTROL")


# Evaluator-only ground-truth target law spec (min_arity, expected_relation_class)
# Prevents ANY arm from claiming success on a composed k=4/5 task by returning a trivial k=2/3 sub-block!
_TARGET_LAW_SPEC: Dict[str, Tuple[int, str]] = {
    "BASE_EQUIV2": (2, "TOTAL_FUNCTIONAL"),
    "BASE_AND3": (3, "TOTAL_FUNCTIONAL"),
    "BASE_ALT_AND3": (3, "TOTAL_FUNCTIONAL"),
    "BASE_XOR3": (3, "TOTAL_FUNCTIONAL"),
    "BASE_MUX4": (4, "TOTAL_FUNCTIONAL"),
    "BASE_ALT_MUX4": (4, "TOTAL_FUNCTIONAL"),
    "BASE_MAJ3": (4, "TOTAL_FUNCTIONAL"),
    "BASE_2SAT_UNSAT3": (3, "LOCAL_UNSAT"),
    "COMP_AND_AND4": (4, "TOTAL_FUNCTIONAL"),
    "COMP_ALT_ENC_AND4": (4, "TOTAL_FUNCTIONAL"),
    "COMP_XOR_AND4": (4, "TOTAL_FUNCTIONAL"),
    "COMP_XOR_XOR4": (4, "TOTAL_FUNCTIONAL"),
    "DISTRACTOR_VALID_PLUS_XOR_AND4": (4, "TOTAL_FUNCTIONAL"),
    "COMP_HORN_CYCLE4_UNSAT": (4, "LOCAL_UNSAT"),
    "COMP_GATE_CONFLICT4_UNSAT": (4, "LOCAL_UNSAT"),
    "COMP_MUX_AND5": (5, "TOTAL_FUNCTIONAL"),
    "COMP_MAJ_AND5": (5, "TOTAL_FUNCTIONAL"),
    "COMP_MUX_XOR5": (5, "TOTAL_FUNCTIONAL"),
    "COMP_DEEP_AND_XOR5": (5, "TOTAL_FUNCTIONAL"),
    "COMP_DEEP_MUX_AND4_6": (5, "TOTAL_FUNCTIONAL"),
    "MISSING_PREREQ_OR3_XOR5": (5, "TOTAL_FUNCTIONAL"),
}


def evaluate_task_outcome_fair(
    inst_family: str,
    res: Dict[str, Any],
    op_budget: int = S27_DEFAULT_OP_BUDGET,
    wall_penalty: float = S27_WALL_FAIL_PENALTY_SEC,
) -> Dict[str, Any]:
    """Compute exact target-law success, false-positive flag, and preregistered failure-adjusted costs.

    Requires discovering a verified law matching the task's actual target arity and relation class
    (preventing any baseline or learner from gaming composed k=4/5 tasks with trivial k=2/3 sub-blocks!).
    """
    is_neg = is_task_negative_control(inst_family)
    found = bool(res["found"])
    if is_neg:
        correct = not found
        false_positive = found
    else:
        spec = _TARGET_LAW_SPEC.get(inst_family)
        if spec is None:
            correct = found
        else:
            req_k, req_cls = spec
            correct = bool(
                found
                and int(res.get("arity_k", 0)) >= req_k
                and str(res.get("relation_class", "")) == req_cls
            )
        false_positive = False
    fa_ops = float(res["prim_ops"]) + (0.0 if correct else float(op_budget))
    fa_wall = float(res["wall_sec"]) + (0.0 if correct else float(wall_penalty))
    return {
        "is_neg_control": is_neg,
        "correct": correct,
        "false_positive": false_positive,
        "fa_ops": fa_ops,
        "fa_wall": fa_wall,
    }
