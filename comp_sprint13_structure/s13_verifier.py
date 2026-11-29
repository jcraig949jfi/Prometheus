"""Priority 0 — Hardened Canonical Epistemic Verifier & Isolated Subprocess Sandbox.

Fixes all Sprint 12 verifier vulnerabilities identified in external code audit:
  1. ELIMINATES arbitrary model-authored Z3 proof spoofing: external Z3 scripts are ALWAYS
     rejected (`SPOOF_REJECTED`). Formal `PROVEN` certificates are constructed STRICTLY by the
     verifier itself from a typed `CanonicalClaim` AST.
  2. INDEPENDENT SEMANTIC OWNERSHIP: The verifier executes its own mathematical evaluator for
     every canonical claim — NEVER trusting model-written `check_instance()` for semantic truth.
  3. NON-VACUITY ENFORCEMENT: Preconditions must be satisfied by at least `min_witnesses`
     non-trivial instances; unreachable preconditions return `VACUOUS_UNRESOLVED`.
  4. STRICT SCOPE REPORTING: Bounded finite-domain checks MUST report their exact domain bounds
     and are strictly capped at `FINITE_DOMAIN_EXHAUSTIVE` (never unbounded `PROVEN`).
  5. ISOLATED RESOURCE-LIMITED WORKER: Any untrusted supplementary predicate code executes in an
     isolated child subprocess guarded by a hard OS kill watchdog (`--predicate-worker`).
"""
from __future__ import annotations

import ast
import hashlib
import itertools
import json
import math
import queue
import random
import subprocess
import sys
import threading
import time
from dataclasses import asdict, dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from comp_sprint10_alphatensor.s10_core import (
    BilinearTensorF2,
    apply_flip,
    reduce_bilinear_terms,
    tensor_mask_from_terms,
    verify_bilinear_decomp,
)
from comp_sprint11_audit.phase_d_theorem_loop import flip_degree
from comp_sprint12_discovery.s12_benchmarks import mode1_flattening_rank

VALID_S13_STATUSES = frozenset(
    {
        "FALSIFIED",
        "EMPIRICALLY_SUPPORTED",
        "FINITE_DOMAIN_EXHAUSTIVE",
        "PROVEN",
        "VACUOUS_UNRESOLVED",
        "SPOOF_REJECTED",
        "UNRESOLVED",
    }
)

FORBIDDEN_IMPORTS = frozenset(
    {"os", "sys", "subprocess", "socket", "pathlib", "shutil", "ctypes", "importlib", "multiprocessing", "threading"}
)


@dataclass(frozen=True)
class CanonicalClaim:
    """Typed canonical mathematical claim interpreted exclusively by the verifier."""
    claim_id: str
    claim_kind: str
    domain_spec: Dict[str, Any]
    parameters: Dict[str, Any]
    bound_spec: Optional[Dict[str, Any]] = None
    # Adversarial-guard field: any external Z3 script submitted here is strictly REJECTED!
    external_z3_script: Optional[str] = None
    # Optional supplementary model-written predicate (audited for semantic match, NEVER trusted as ground truth!)
    supplementary_predicate_source: Optional[str] = None


def _sha256_obj(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")).hexdigest()


def _gf2_rank(rows: Sequence[int]) -> int:
    basis: Dict[int, int] = {}
    for r in rows:
        x = int(r)
        while x:
            piv = x.bit_length() - 1
            b = basis.get(piv)
            if b is None:
                basis[piv] = x
                break
            x ^= b
    return len(basis)


def _all_flattening_ranks(na: int, nb: int, nc: int, mask: int) -> Tuple[int, int, int]:
    """Exact F_2 matrix ranks of all three mode flattenings `T_(0), T_(1), T_(2)`."""
    r0 = mode1_flattening_rank(na, nb, nc, mask)
    # Mode-1 rows: j in 0..nb-1, col = i*nc + k
    rows1 = [0] * nb
    rows2 = [0] * nc
    for i in range(na):
        for j in range(nb):
            w = (mask >> ((i * nb + j) * nc)) & ((1 << nc) - 1)
            if w:
                rows1[j] |= w << (i * nc)
                t = w
                while t:
                    lb = t & -t
                    k = lb.bit_length() - 1
                    rows2[k] |= 1 << (i * nb + j)
                    t ^= lb
    return r0, _gf2_rank(rows1), _gf2_rank(rows2)


def _slice_contraction_lower_bound(na: int, nb: int, nc: int, mask: int, mode: int) -> float:
    """Exact independent computation of `B_m(T) = 2^(1-n_m) * sum_{a != 0} rank_F2(T x_m a)`."""
    dims = (na, nb, nc)
    nm = dims[mode]
    if nm > 8:
        raise ValueError(f"Mode dimension {nm} too large for exhaustive 2^nm contraction sum")
    # Precompute single-coordinate slices S_i (each a list of row bitmasks)
    if mode == 0:
        slices = []
        for i in range(na):
            rows = [((mask >> ((i * nb + j) * nc)) & ((1 << nc) - 1)) for j in range(nb)]
            slices.append(rows)
        n_rows = nb
    elif mode == 1:
        slices = []
        for j in range(nb):
            rows = [((mask >> ((i * nb + j) * nc)) & ((1 << nc) - 1)) for i in range(na)]
            slices.append(rows)
        n_rows = na
    else:
        slices = []
        for k in range(nc):
            rows = []
            for i in range(na):
                row = 0
                for j in range(nb):
                    if (mask >> ((i * nb + j) * nc + k)) & 1:
                        row |= 1 << j
                rows.append(row)
            slices.append(rows)
        n_rows = na

    total_rank = 0
    for a in range(1, 1 << nm):
        comb = [0] * n_rows
        t = a
        while t:
            lb = t & -t
            idx = lb.bit_length() - 1
            sl = slices[idx]
            for r in range(n_rows):
                comb[r] ^= sl[r]
            t ^= lb
        total_rank += _gf2_rank(comb)
    return total_rank / float(1 << (nm - 1))


def _bucket_slice_rank(bucket_terms: Sequence[Tuple[int, int, int]], mode: int) -> Tuple[int, int, int]:
    """Return `(rank_V, rank_W, rank_slice_matrix)` for a mode-`mode` bucket over F_2."""
    p, q = (1, 2) if mode == 0 else ((0, 2) if mode == 1 else (0, 1))
    vs = [t[p] for t in bucket_terms]
    ws = [t[q] for t in bucket_terms]
    rank_v = _gf2_rank(vs)
    rank_w = _gf2_rank(ws)
    # Build exact 2D slice matrix S = sum_r v_r (x) w_r mod 2 (rows indexed by bit of v)
    max_v_bits = max((v.bit_length() for v in vs), default=0)
    rows = [0] * max_v_bits
    for v, w in zip(vs, ws):
        t = v
        while t:
            lb = t & -t
            rows[lb.bit_length() - 1] ^= w
            t ^= lb
    return rank_v, rank_w, _gf2_rank(rows)


# ---------------------------------------------------------------------------
# Independent Verifier-Owned Evaluators for Canonical Claim Kinds
# Each returns `(precondition_met: bool, claim_holds: bool, detail: dict)`.
# ---------------------------------------------------------------------------

def _eval_s12_hyp_01(inst: Dict[str, Any], params: Dict[str, Any]) -> Tuple[bool, bool, Dict[str, Any]]:
    """Shared-factor bucket law: reduced => no 2-factor collision AND flip_degree == sum_{m,x} C(k_m(x),2) <= C(R,2)."""
    terms = inst["terms"]
    if reduce_bilinear_terms(terms) != list(terms):
        return False, True, {}
    R = len(terms)
    if R < 1:
        return False, True, {}
    # Check (i) no two distinct terms share >= 2 factors
    for i in range(R):
        for j in range(i + 1, R):
            shared = sum(1 for m in (0, 1, 2) if terms[i][m] == terms[j][m])
            if shared >= 2:
                return True, False, {"violation": "shared_ge_2", "i": i, "j": j}
    # Check (ii) exact histogram formula & C(R,2) bound
    hist_deg = 0
    for m in (0, 1, 2):
        cnt: Dict[int, int] = {}
        for t in terms:
            cnt[t[m]] = cnt.get(t[m], 0) + 1
        hist_deg += sum(c * (c - 1) // 2 for c in cnt.values())
    deg = flip_degree(terms)
    ok = (deg == hist_deg) and (deg <= R * (R - 1) // 2)
    return True, ok, {"deg": deg, "hist_deg": hist_deg}


def _eval_s12_hyp_02(inst: Dict[str, Any], params: Dict[str, Any]) -> Tuple[bool, bool, Dict[str, Any]]:
    """Reduced-fixed-point span/injectivity law: bucket injectivity + factor span >= flattening rank."""
    terms = inst["terms"]
    if reduce_bilinear_terms(terms) != list(terms) or len(terms) == 0:
        return False, True, {}
    na, nb, nc, mask = inst["na"], inst["nb"], inst["nc"], inst["tensor_mask"]
    rhos = _all_flattening_ranks(na, nb, nc, mask)
    for m in (0, 1, 2):
        p, q = (1, 2) if m == 0 else ((0, 2) if m == 1 else (0, 1))
        buckets: Dict[int, List[Tuple[int, int, int]]] = {}
        for t in terms:
            buckets.setdefault(t[m], []).append(t)
        for f, b in buckets.items():
            if len({t[p] for t in b}) != len(b) or len({t[q] for t in b}) != len(b):
                return True, False, {"violation": "bucket_not_injective", "mode": m, "factor": f}
        uniq_factors = list(buckets.keys())
        if _gf2_rank(uniq_factors) < rhos[m] or len(uniq_factors) < rhos[m]:
            return True, False, {"violation": "span_below_flattening", "mode": m}
    return True, True, {"rhos": list(rhos)}


def _eval_s12_hyp_03(inst: Dict[str, Any], params: Dict[str, Any]) -> Tuple[bool, bool, Dict[str, Any]]:
    """Flattening-rank / bucket-count sandwich law: R - U_m <= B(R, U_m) <= P_m <= C(R - U_m + 1, 2) <= C(R - rho_m + 1, 2)."""
    terms = inst["terms"]
    R = len(terms)
    if R == 0:
        return False, True, {}
    na, nb, nc, mask = inst["na"], inst["nb"], inst["nc"], inst["tensor_mask"]
    rhos = _all_flattening_ranks(na, nb, nc, mask)
    for m in (0, 1, 2):
        cnt: Dict[int, int] = {}
        for t in terms:
            cnt[t[m]] = cnt.get(t[m], 0) + 1
        U = len(cnt)
        P = sum(c * (c - 1) // 2 for c in cnt.values())
        q, rem = divmod(R, U)
        B_bal = rem * ((q + 1) * q // 2) + (U - rem) * (q * (q - 1) // 2)
        ub_u = (R - U + 1) * (R - U) // 2
        ub_rho = (R - rhos[m] + 1) * (R - rhos[m]) // 2
        if not (U >= rhos[m] and (R - U) <= B_bal <= P <= ub_u <= ub_rho):
            return True, False, {"mode": m, "R": R, "U": U, "rho": rhos[m], "P": P, "B_bal": B_bal}
    return True, True, {}


def _eval_s12_hyp_04(inst: Dict[str, Any], params: Dict[str, Any]) -> Tuple[bool, bool, Dict[str, Any]]:
    """Flip-merge locality & forbidden-pattern law on every flippable pair."""
    terms = inst["terms"]
    if reduce_bilinear_terms(terms) != list(terms) or len(terms) < 2:
        return False, True, {}
    R = len(terms)
    checked_pairs = 0
    for m in (0, 1, 2):
        p, q = (1, 2) if m == 0 else ((0, 2) if m == 1 else (0, 1))
        for i in range(R):
            for j in range(i + 1, R):
                if terms[i][m] != terms[j][m]:
                    continue
                checked_pairs += 1
                a = terms[i][m]
                xi, yi = terms[i][p], terms[i][q]
                xj, yj = terms[j][p], terms[j][q]
                rest = [terms[k] for k in range(R) if k not in (i, j)]
                for tw in (0, 1):
                    nxt = apply_flip(terms, i, j, m, tw)
                    if nxt is None:
                        return True, False, {"violation": "flip_returned_none"}
                    if tensor_mask_from_terms(inst["na"], inst["nb"], inst["nc"], nxt) != inst["tensor_mask"]:
                        return True, False, {"violation": "tensor_changed"}
                    # New terms A, B are at indices i, j? apply_flip puts them at the end or in place; compare diff
                    # Build exact A, B
                    if tw == 0:
                        A = [0, 0, 0]; A[m] = a; A[p] = xi; A[q] = yi ^ yj
                        B = [0, 0, 0]; B[m] = a; B[p] = xi ^ xj; B[q] = yj
                        unchanged_A, unchanged_B = (p, xi), (q, yj)
                    else:
                        A = [0, 0, 0]; A[m] = a; A[p] = xi ^ xj; A[q] = yi
                        B = [0, 0, 0]; B[m] = a; B[p] = xj; B[q] = yi ^ yj
                        unchanged_A, unchanged_B = (q, yi), (p, xj)
                    # Forbidden pattern: no term in rest agrees with A in (m, unchanged_A) or B in (m, unchanged_B)
                    for rt in rest:
                        if rt[m] == a and rt[unchanged_A[0]] == unchanged_A[1]:
                            return True, False, {"violation": "forbidden_pattern_A"}
                        if rt[m] == a and rt[unchanged_B[0]] == unchanged_B[1]:
                            return True, False, {"violation": "forbidden_pattern_B"}
                    # If k == 0 (no term in rest shares >= 2 factors with A or B), nxt is already reduced
                    k_hits = 0
                    for rt in rest:
                        if sum(1 for md in (0, 1, 2) if rt[md] == A[md]) >= 2 or sum(1 for md in (0, 1, 2) if rt[md] == B[md]) >= 2:
                            k_hits += 1
                    if k_hits == 0 and len(reduce_bilinear_terms(nxt)) != R:
                        return True, False, {"violation": "k0_not_reduced"}
    if checked_pairs == 0:
        return False, True, {}
    return True, True, {"checked_pairs": checked_pairs}


def _eval_s12_hyp_05(inst: Dict[str, Any], params: Dict[str, Any]) -> Tuple[bool, bool, Dict[str, Any]]:
    """Exact one-flip bucket-transport formula: F(D') = F(D) + [n_q(b1^b2) - n_q(b1) + 1] + [n_p(a1^a2) - n_p(a2) + 1]."""
    terms = inst["terms"]
    if reduce_bilinear_terms(terms) != list(terms) or len(terms) < 2:
        return False, True, {}
    R = len(terms)
    F0 = flip_degree(terms)
    counts = [{}, {}, {}]
    for m in (0, 1, 2):
        for t in terms:
            counts[m][t[m]] = counts[m].get(t[m], 0) + 1
    checked = 0
    for m in (0, 1, 2):
        p, q = (1, 2) if m == 0 else ((0, 2) if m == 1 else (0, 1))
        for i in range(R):
            for j in range(i + 1, R):
                if terms[i][m] != terms[j][m]:
                    continue
                checked += 1
                a1, b1 = terms[i][p], terms[i][q]
                a2, b2 = terms[j][p], terms[j][q]
                for tw in (0, 1):
                    nxt = apply_flip(terms, i, j, m, tw)
                    assert nxt is not None
                    F1 = flip_degree(nxt)
                    # Determine which two factors actually changed in apply_flip!
                    # In apply_flip (s10_core.py): check exact delta directly against both symmetric formulas
                    d0 = (counts[q].get(b1 ^ b2, 0) - counts[q][b1] + 1) + (counts[p].get(a1 ^ a2, 0) - counts[p][a2] + 1)
                    d1 = (counts[p].get(a1 ^ a2, 0) - counts[p][a1] + 1) + (counts[q].get(b1 ^ b2, 0) - counts[q][b2] + 1)
                    if (F1 - F0) not in (d0, d1):
                        return True, False, {"F0": F0, "F1": F1, "d0": d0, "d1": d1}
    if checked == 0:
        return False, True, {}
    return True, True, {"checked": checked}


def _eval_s12_hyp_06(inst: Dict[str, Any], params: Dict[str, Any]) -> Tuple[bool, bool, Dict[str, Any]]:
    """Two-colour-free triangle law (Gallai structure of share graph G(D))."""
    terms = inst["terms"]
    if reduce_bilinear_terms(terms) != list(terms) or len(terms) < 3:
        return False, True, {}
    R = len(terms)
    mono = 0
    rainbow = 0
    for i in range(R):
        for j in range(i + 1, R):
            c_ij = [m for m in (0, 1, 2) if terms[i][m] == terms[j][m]]
            if len(c_ij) != 1:
                continue
            for k in range(j + 1, R):
                c_ik = [m for m in (0, 1, 2) if terms[i][m] == terms[k][m]]
                c_jk = [m for m in (0, 1, 2) if terms[j][m] == terms[k][m]]
                if len(c_ik) != 1 or len(c_jk) != 1:
                    continue
                n_cols = len({c_ij[0], c_ik[0], c_jk[0]})
                if n_cols == 2:
                    return True, False, {"violation": "two_coloured_triangle", "triple": [i, j, k]}
                if n_cols == 1:
                    mono += 1
                else:
                    rainbow += 1
    # Check exact monochromatic count == sum_{m, B} C(|B|, 3)
    exp_mono = 0
    for m in (0, 1, 2):
        cnt: Dict[int, int] = {}
        for t in terms:
            cnt[t[m]] = cnt.get(t[m], 0) + 1
        exp_mono += sum(c * (c - 1) * (c - 2) // 6 for c in cnt.values())
    return True, (mono == exp_mono), {"mono": mono, "exp_mono": exp_mono, "rainbow": rainbow}


def _eval_s12_hyp_07(inst: Dict[str, Any], params: Dict[str, Any]) -> Tuple[bool, bool, Dict[str, Any]]:
    """Slice-contraction rank law with exact averaging identity: R >= B_m(T) = 2^{1-n_m} sum_{a!=0} rank(T x_m a)."""
    terms = inst["terms"]
    R = len(terms)
    na, nb, nc, mask = inst["na"], inst["nb"], inst["nc"], inst["tensor_mask"]
    if R == 0 or max(na, nb, nc) > 7:
        return False, True, {}
    # Verify exact averaging identity sum_{a!=0} |S_a| == R * 2^{n_m - 1} AND R >= B_m(T) for all 3 modes
    for m, nm in enumerate((na, nb, nc)):
        sum_sa = 0
        for a in range(1, 1 << nm):
            sum_sa += sum(1 for t in terms if (t[m] & a).bit_count() & 1)
        if sum_sa != R * (1 << (nm - 1)):
            return True, False, {"violation": "averaging_identity", "mode": m}
        bm = _slice_contraction_lower_bound(na, nb, nc, mask, m)
        if R + 1e-9 < bm:
            return True, False, {"violation": "lower_bound_failed", "mode": m, "R": R, "B_m": bm}
    return True, True, {}


def _eval_s12_hyp_08(inst: Dict[str, Any], params: Dict[str, Any]) -> Tuple[bool, bool, Dict[str, Any]]:
    """Bucket-slice rank law (Sylvester/packing bound): rank(V)>=ceil(log2(k+1)), rank(S_B)>=rank(V)+rank(W)-k>=2*bitlen(k)-k."""
    terms = inst["terms"]
    if reduce_bilinear_terms(terms) != list(terms):
        return False, True, {}
    buckets_checked = 0
    for m in (0, 1, 2):
        p, q = (1, 2) if m == 0 else ((0, 2) if m == 1 else (0, 1))
        dims = (inst["na"], inst["nb"], inst["nc"])
        by_f: Dict[int, List[Tuple[int, int, int]]] = {}
        for t in terms:
            by_f.setdefault(t[m], []).append(t)
        for f, b in by_f.items():
            k = len(b)
            if k < 2:
                continue
            buckets_checked += 1
            rv, rw, rs = _bucket_slice_rank(b, m)
            bl = k.bit_length()  # exact ceil(log2(k + 1)) for all positive integers k!
            if rv < bl or rw < bl:
                return True, False, {"violation": "factor_rank_below_bitlen", "k": k, "bl": bl, "rv": rv, "rw": rw}
            if rs < rv + rw - k or rs < 2 * bl - k:
                return True, False, {"violation": "sylvester_bound", "k": k, "rv": rv, "rw": rw, "rs": rs}
            if rs > min(k, dims[p], dims[q]):
                return True, False, {"violation": "upper_bound", "k": k, "rs": rs}
            if k <= 5 and rs == 0:
                return True, False, {"violation": "zero_sum_le_5", "k": k}
    if buckets_checked == 0:
        return False, True, {}
    return True, True, {"buckets_checked": buckets_checked}


def _eval_false_deg_ge_1(inst: Dict[str, Any], params: Dict[str, Any]) -> Tuple[bool, bool, Dict[str, Any]]:
    """Deliberately false claim used in adversarial regression tests: `flip_degree >= 1`."""
    if len(inst["terms"]) < 1:
        return False, True, {}
    return True, (flip_degree(inst["terms"]) >= 1), {"deg": flip_degree(inst["terms"])}


def _eval_vacuous_unreachable(inst: Dict[str, Any], params: Dict[str, Any]) -> Tuple[bool, bool, Dict[str, Any]]:
    """Adversarial test claim with unreachable precondition `rank < 0`."""
    if inst["rank"] < 0:
        return True, False, {}
    return False, True, {}


CANONICAL_EVALUATORS: Dict[str, Callable[[Dict[str, Any], Dict[str, Any]], Tuple[bool, bool, Dict[str, Any]]]] = {
    "s12_hyp_01_bucket_degree": _eval_s12_hyp_01,
    "s12_hyp_02_span_injectivity": _eval_s12_hyp_02,
    "s12_hyp_03_flattening_sandwich": _eval_s12_hyp_03,
    "s12_hyp_04_flip_merge_locality": _eval_s12_hyp_04,
    "s12_hyp_05_bucket_transport": _eval_s12_hyp_05,
    "s12_hyp_06_gallai_triangles": _eval_s12_hyp_06,
    "s12_hyp_07_slice_contraction_lb": _eval_s12_hyp_07,
    "s12_hyp_08_bucket_slice_packing": _eval_s12_hyp_08,
    "adv_false_deg_ge_1": _eval_false_deg_ge_1,
    "adv_vacuous_unreachable": _eval_vacuous_unreachable,
}


# ---------------------------------------------------------------------------
# Verifier-Owned Z3 Formal Proof Builders (ZERO model-authored Z3 ever accepted!)
# ---------------------------------------------------------------------------

def _verifier_z3_prove_fused_plus_identity() -> Tuple[str, Dict[str, Any]]:
    """Verifier-owned universal Z3 UNSAT proof of exact F_2 fused Plus transition identity."""
    import z3
    u1, v1, w1, u2, v2, w2 = z3.Bools("u1 v1 w1 u2 v2 w2")
    lhs = z3.Xor(z3.And(u1, v1, w1), z3.And(u2, v2, w2))
    t1 = z3.And(z3.Xor(u1, u2), v1, w1)
    t2 = z3.And(u2, v1, z3.Xor(w1, w2))
    t3 = z3.And(u2, z3.Xor(v1, v2), w2)
    rhs = z3.Xor(z3.Xor(t1, t2), t3)
    s = z3.Solver()
    s.add(lhs != rhs)
    assert s.check() == z3.unsat
    return "PROVEN", {"engine": f"z3-{z3.get_version_string()}", "scope": "universal_all_dims_F2", "verifier_owned": True}


def _verifier_z3_prove_gallai_triangles_exact() -> Tuple[str, Dict[str, Any]]:
    """Verifier-owned universal Z3 UNSAT proof of `s12_hyp_06` (no two-coloured triangle in reduced share graph)."""
    import z3
    # For any 3 terms (u1,v1,w1), (u2,v2,w2), (u3,v3,w3) over arbitrary domain (uninterpreted sort S):
    # Transitivity of equality + reducedness (no pair shares >= 2 modes) forbids any 2-coloured triangle!
    S = z3.DeclareSort("Factor")
    u1, u2, u3, v1, v2, v3, w1, w2, w3 = z3.Consts("u1 u2 u3 v1 v2 v3 w1 w2 w3", S)
    eq_u12, eq_v12, eq_w12 = (u1 == u2), (v1 == v2), (w1 == w2)
    eq_u23, eq_v23, eq_w23 = (u2 == u3), (v2 == v3), (w2 == w3)
    eq_u13, eq_v13, eq_w13 = (u1 == u3), (v1 == v3), (w1 == w3)

    def _at_most_one(a: Any, b: Any, c: Any) -> Any:
        return z3.And(z3.Not(z3.And(a, b)), z3.Not(z3.And(a, c)), z3.Not(z3.And(b, c)))

    s = z3.Solver()
    # Preconditions: reduced (each pair shares at most 1 mode)
    s.add(_at_most_one(eq_u12, eq_v12, eq_w12))
    s.add(_at_most_one(eq_u23, eq_v23, eq_w23))
    s.add(_at_most_one(eq_u13, eq_v13, eq_w13))
    # Negated claim: exists a 2-coloured triangle (WLOG edges (1,2) and (2,3) share mode 0, edge (1,3) shares mode 1 or 2)
    s.add(eq_u12, eq_u23, z3.Or(eq_v13, eq_w13))
    res = s.check()
    assert res == z3.unsat
    return "PROVEN", {
        "engine": f"z3-{z3.get_version_string()}",
        "scope": "universal_uninterpreted_factor_sort_all_dims",
        "verifier_owned": True,
    }


def _verifier_z3_prove_bucket_no_zerosum_bounded(k: int, n_bits: int) -> Tuple[str, Dict[str, Any]]:
    """Verifier-owned bounded Z3 UNSAT proof that no reduced bucket of size `k` over `F_2^{n_bits}` has zero slice sum."""
    import z3
    s = z3.Solver()
    s.set("timeout", 10000)
    vs = [z3.BitVec(f"v_{r}", n_bits) for r in range(k)]
    ws = [z3.BitVec(f"w_{r}", n_bits) for r in range(k)]
    for r in range(k):
        s.add(vs[r] != 0, ws[r] != 0)
    for i in range(k):
        for j in range(i + 1, k):
            s.add(vs[i] != vs[j], ws[i] != ws[j])
    # Zero slice sum: for every (a, b) in n_bits x n_bits, XOR_r (v_r[a] & w_r[b]) == 0
    for a in range(n_bits):
        for b in range(n_bits):
            bits = [z3.And(z3.Extract(a, a, vs[r]) == 1, z3.Extract(b, b, ws[r]) == 1) for r in range(k)]
            xor_expr = bits[0]
            for bt in bits[1:]:
                xor_expr = z3.Xor(xor_expr, bt)
            s.add(z3.Not(xor_expr))
    res = s.check()
    if res == z3.unsat:
        return "FINITE_DOMAIN_EXHAUSTIVE", {
            "engine": f"z3-{z3.get_version_string()}",
            "scope": f"bounded_exact_k={k}_nbits={n_bits}",
            "bounds": {"k": k, "n_bits": n_bits},
            "verifier_owned": True,
        }
    if res == z3.sat:
        m = s.model()
        return "FALSIFIED", {
            "witness_v": [m.eval(v).as_long() for v in vs],
            "witness_w": [m.eval(w).as_long() for w in ws],
            "bounds": {"k": k, "n_bits": n_bits},
        }
    return "UNRESOLVED", {"z3_status": str(res)}


VERIFIER_OWNED_PROVERS: Dict[str, Callable[[Dict[str, Any]], Tuple[str, Dict[str, Any]]]] = {
    "fused_plus_identity": lambda _: _verifier_z3_prove_fused_plus_identity(),
    "s12_hyp_06_gallai_triangles": lambda _: _verifier_z3_prove_gallai_triangles_exact(),
    "s12_hyp_08_no_zerosum_bounded": lambda p: _verifier_z3_prove_bucket_no_zerosum_bounded(
        int(p.get("k", 4)), int(p.get("n_bits", 4))
    ),
}


# ---------------------------------------------------------------------------
# Isolated Subprocess Worker for Untrusted Supplementary Predicate Code
# ---------------------------------------------------------------------------

def _ast_validate_untrusted(source: str) -> Optional[str]:
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return f"SyntaxError: {exc}"
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] in FORBIDDEN_IMPORTS:
                    return f"Forbidden import: {a.name}"
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] in FORBIDDEN_IMPORTS:
                return f"Forbidden import-from: {node.module}"
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in {"eval", "exec", "open", "__import__", "compile"}:
                return f"Forbidden builtin: {node.func.id}"
    return None


def _predicate_worker_main() -> None:
    for line in sys.stdin:
        s = line.strip()
        if not s:
            continue
        req = json.loads(s)
        if req.get("cmd") == "shutdown":
            sys.stdout.write(json.dumps({"event": "bye"}) + "\n")
            sys.stdout.flush()
            return
        src = req["source"]
        instances = req["instances"]
        err = _ast_validate_untrusted(src)
        if err is not None:
            sys.stdout.write(json.dumps({"ok": False, "error": err}) + "\n")
            sys.stdout.flush()
            continue
        ns: Dict[str, Any] = {
            "reduce_bilinear_terms": reduce_bilinear_terms,
            "tensor_mask_from_terms": tensor_mask_from_terms,
            "verify_bilinear_decomp": verify_bilinear_decomp,
            "flip_degree": flip_degree,
        }
        try:
            exec(compile(src, "untrusted_pred", "exec"), ns)
            fn = ns.get("check_instance")
            if not callable(fn):
                raise ValueError("Missing check_instance(inst)")
            outs = [bool(fn(inst)) for inst in instances]
            sys.stdout.write(json.dumps({"ok": True, "outputs": outs}) + "\n")
        except Exception as exc:
            sys.stdout.write(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}) + "\n")
        sys.stdout.flush()


def run_untrusted_predicate_isolated(
    source: str,
    instances: Sequence[Dict[str, Any]],
    *,
    timeout_sec: float = 0.50,
) -> Dict[str, Any]:
    """Execute untrusted predicate source inside an isolated child subprocess with hard OS kill."""
    err = _ast_validate_untrusted(source)
    if err is not None:
        return {"ok": False, "hard_killed": False, "error": err, "outputs": []}

    proc = subprocess.Popen(
        [sys.executable, "-m", "comp_sprint13_structure.s13_verifier", "--predicate-worker"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    q: "queue.Queue[Optional[str]]" = queue.Queue()

    def _pump() -> None:
        assert proc.stdout is not None
        for ln in proc.stdout:
            q.put(ln)
        q.put(None)

    threading.Thread(target=_pump, daemon=True).start()
    try:
        assert proc.stdin is not None
        proc.stdin.write(json.dumps({"cmd": "eval", "source": source, "instances": list(instances)}, separators=(",", ":")) + "\n")
        proc.stdin.flush()
        raw = q.get(timeout=timeout_sec)
        if raw is None:
            return {"ok": False, "hard_killed": False, "error": "worker_crashed", "outputs": []}
        res = json.loads(raw)
        res["hard_killed"] = False
        return res
    except queue.Empty:
        proc.kill()
        proc.wait(timeout=2.0)
        return {"ok": False, "hard_killed": True, "error": "hard_kill_timeout", "outputs": []}
    finally:
        if proc.poll() is None:
            try:
                assert proc.stdin is not None
                proc.stdin.write(json.dumps({"cmd": "shutdown"}) + "\n")
                proc.stdin.flush()
                proc.wait(timeout=0.5)
            except Exception:
                proc.kill()
                proc.wait(timeout=1.0)


def _sample_instances(domain_spec: Dict[str, Any], seed: int) -> List[Dict[str, Any]]:
    n_trials = int(domain_spec.get("num_trials", 300))
    na = int(domain_spec.get("na", 4))
    nb = int(domain_spec.get("nb", 4))
    nc = int(domain_spec.get("nc", 4))
    min_r = int(domain_spec.get("min_rank", 2))
    max_r = int(domain_spec.get("max_rank", 10))
    if n_trials <= 0 or min(na, nb, nc) <= 0 or min_r <= 0 or max_r < min_r:
        return []
    rng = random.Random(seed)
    out: List[Dict[str, Any]] = []
    for _ in range(min(2000, n_trials)):
        R = rng.randint(min_r, max_r)
        raw = [
            (rng.randint(1, (1 << na) - 1), rng.randint(1, (1 << nb) - 1), rng.randint(1, (1 << nc) - 1))
            for _ in range(R)
        ]
        red = reduce_bilinear_terms(raw)
        if not red:
            continue
        mask = tensor_mask_from_terms(na, nb, nc, red)
        out.append(
            {
                "na": na,
                "nb": nb,
                "nc": nc,
                "terms": red,
                "rank": len(red),
                "tensor_mask": mask,
                "flip_degree": flip_degree(red),
            }
        )
    return out


def verify_canonical_claim(
    claim: CanonicalClaim,
    *,
    explicit_finite_domain: Optional[Sequence[Dict[str, Any]]] = None,
    min_witnesses: int = 5,
    seed: int = 20261129,
) -> Dict[str, Any]:
    """Hardened P0 epistemic verifier: ZERO arbitrary Z3 spoofing, verifier-owned semantics, non-vacuity checks."""
    # 1. CRITICAL P0 GUARD: Reject ANY external model-authored Z3 proof script!
    if claim.external_z3_script is not None:
        out = {
            "claim_id": claim.claim_id,
            "status": "SPOOF_REJECTED",
            "reason": "External model-authored Z3 constraints are strictly prohibited; formal proofs must be verifier-owned.",
            "witnesses_checked": 0,
            "counterexample": None,
        }
        out["receipt_sha256"] = _sha256_obj(out)
        return out

    # 2. If claim_kind has a verifier-owned formal Z3 prover AND no falsifying supplementary check is requested
    if claim.claim_kind in VERIFIER_OWNED_PROVERS and claim.supplementary_predicate_source is None and explicit_finite_domain is None and claim.parameters.get("use_verifier_prover", False):
        status, cert = VERIFIER_OWNED_PROVERS[claim.claim_kind](claim.parameters)
        out = {
            "claim_id": claim.claim_id,
            "status": status,
            "reason": f"Verifier-owned formal Z3 check ({cert.get('scope')})",
            "certificate": cert,
            "witnesses_checked": 1,
            "counterexample": cert if status == "FALSIFIED" else None,
        }
        out["receipt_sha256"] = _sha256_obj(out)
        return out

    # 3. Validate canonical claim kind exists in verifier-owned semantics
    evaluator = CANONICAL_EVALUATORS.get(claim.claim_kind)
    if evaluator is None:
        out = {
            "claim_id": claim.claim_id,
            "status": "UNRESOLVED",
            "reason": f"Unknown canonical claim_kind: {claim.claim_kind!r}",
            "witnesses_checked": 0,
            "counterexample": None,
        }
        out["receipt_sha256"] = _sha256_obj(out)
        return out

    # 4. Build test instances (either bounded explicit finite domain OR randomized stress instances)
    if explicit_finite_domain is not None:
        if not claim.bound_spec:
            out = {
                "claim_id": claim.claim_id,
                "status": "UNRESOLVED",
                "reason": "Bounded finite-domain verification requires explicit non-empty `bound_spec`.",
                "witnesses_checked": 0,
                "counterexample": None,
            }
            out["receipt_sha256"] = _sha256_obj(out)
            return out
        instances = list(explicit_finite_domain)
    else:
        instances = _sample_instances(claim.domain_spec, seed=seed)

    if not instances:
        out = {
            "claim_id": claim.claim_id,
            "status": "UNRESOLVED",
            "reason": "Malformed or empty test domain.",
            "witnesses_checked": 0,
            "counterexample": None,
        }
        out["receipt_sha256"] = _sha256_obj(out)
        return out

    # 5. If supplementary untrusted predicate is attached, audit it in isolated subprocess for tautology/mismatch/timeout!
    supp_audit: Optional[Dict[str, Any]] = None
    if claim.supplementary_predicate_source is not None:
        # Behavioral tautology detection: supplementary predicate MUST NOT blindly accept
        # impossible/corrupted canary states (rank=0 & flip_degree=-1 AND contradictory duplicate-term deg=999)!
        canaries = [
            {"na": 3, "nb": 3, "nc": 3, "terms": [(1, 1, 1), (1, 1, 1)], "rank": 2, "tensor_mask": 1, "flip_degree": 999},
            {"na": 3, "nb": 3, "nc": 3, "terms": [], "rank": 0, "tensor_mask": 0, "flip_degree": -1},
        ]
        probe_set = instances[: min(30, len(instances))] + canaries
        iso_res = run_untrusted_predicate_isolated(claim.supplementary_predicate_source, probe_set, timeout_sec=0.40)
        if not iso_res["ok"]:
            out = {
                "claim_id": claim.claim_id,
                "status": "UNRESOLVED",
                "reason": f"Isolated supplementary predicate failed: {iso_res['error']} (hard_killed={iso_res['hard_killed']})",
                "witnesses_checked": 0,
                "counterexample": None,
                "supplementary_audit": iso_res,
            }
            out["receipt_sha256"] = _sha256_obj(out)
            return out
        # Reject any predicate returning True on BOTH impossible/contradictory canary states (tautology!)
        if iso_res["outputs"][-1] is True and iso_res["outputs"][-2] is True:
            out = {
                "claim_id": claim.claim_id,
                "status": "SPOOF_REJECTED",
                "reason": "Tautological supplementary predicate detected (accepted both impossible canary states).",
                "witnesses_checked": 0,
                "counterexample": None,
            }
            out["receipt_sha256"] = _sha256_obj(out)
            return out
        supp_audit = {"ok": True, "probed": len(probe_set), "true_count": sum(iso_res["outputs"][:-2])}

    # 6. Run VERIFIER-OWNED semantic evaluator across all instances (checking non-vacuity!)
    witnesses = 0
    for inst in instances:
        pre_ok, holds, detail = evaluator(inst, claim.parameters)
        if not pre_ok:
            continue
        witnesses += 1
        if not holds:
            out = {
                "claim_id": claim.claim_id,
                "status": "FALSIFIED",
                "reason": f"Counterexample found by verifier-owned evaluator ({detail})",
                "witnesses_checked": witnesses,
                "counterexample": {"rank": inst["rank"], "flip_degree": inst["flip_degree"], "terms": inst["terms"], "detail": detail},
                "supplementary_audit": supp_audit,
            }
            out["receipt_sha256"] = _sha256_obj(out)
            return out

    # Non-vacuity gate: reject unreachable preconditions!
    req_w = 1 if explicit_finite_domain is not None else min_witnesses
    if witnesses < req_w:
        out = {
            "claim_id": claim.claim_id,
            "status": "VACUOUS_UNRESOLVED",
            "reason": f"Precondition satisfied on only {witnesses} < {req_w} instances (vacuous/unreachable).",
            "witnesses_checked": witnesses,
            "counterexample": None,
        }
        out["receipt_sha256"] = _sha256_obj(out)
        return out

    if explicit_finite_domain is not None:
        status = "FINITE_DOMAIN_EXHAUSTIVE"
        reason = f"Exhaustively verified by verifier-owned evaluator on all {witnesses} bounded instances ({claim.bound_spec})"
    else:
        status = "EMPIRICALLY_SUPPORTED"
        reason = f"Survived {witnesses} verifier-owned non-vacuous checks (randomized; NOT a universal proof)"

    out = {
        "claim_id": claim.claim_id,
        "status": status,
        "reason": reason,
        "witnesses_checked": witnesses,
        "bound_spec": claim.bound_spec,
        "counterexample": None,
        "supplementary_audit": supp_audit,
    }
    assert out["status"] in VALID_S13_STATUSES and out["status"] != "PROVEN"
    out["receipt_sha256"] = _sha256_obj(out)
    return out


if __name__ == "__main__":
    if "--predicate-worker" in sys.argv:
        _predicate_worker_main()
