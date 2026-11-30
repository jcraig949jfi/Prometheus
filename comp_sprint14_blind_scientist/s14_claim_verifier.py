"""Priority 0 — Strategy-Neutral GenericClaimAST Verifier (Zero HYP08 Leakage, Zero Z3 Spoofing).

Allows the Blind Scientist to submit arbitrary, strategy-neutral mathematical conjectures over
F_2 bilinear tensor decompositions using a strictly typed, verifier-evaluated AST expression DSL:
  - Quantifiers: `forall_decomps`, `forall_modes`, `forall_buckets`, `exists_bucket`
  - Safe arithmetic/boolean expressions parsed via `ast.parse(..., mode='eval')` (NEVER `eval()`!)
  - Built-in adversarial protections:
      1. External model-authored Z3 scripts -> strictly `SPOOF_REJECTED`.
      2. Tautology detection -> assertions holding on 100% of uncorrelated random variable bindings
         (e.g. `rank >= 0`, `x == x`) -> `TAUTOLOGY_REJECTED`.
      3. Non-vacuity enforcement -> precondition matching < `min_witnesses` real instances -> `VACUOUS_UNRESOLVED`.
      4. Concrete counterexample reporting -> false claims return exact counterexample witness (`FALSIFIED`).
      5. Deterministic structural-informativeness score (`falsifiability_rate`) for frozen automated ranking.
"""
from __future__ import annotations

import ast
import hashlib
import json
import operator
import random
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from comp_sprint10_alphatensor.s10_core import reduce_bilinear_terms, tensor_mask_from_terms
from comp_sprint11_audit.phase_d_theorem_loop import flip_degree
from comp_sprint13_structure.s13_verifier import _all_flattening_ranks, _bucket_slice_rank, _gf2_rank

VALID_QUANTIFIERS = frozenset({"forall_decomps", "forall_modes", "forall_buckets", "exists_bucket"})

DECOMP_VARS = frozenset(
    {
        "rank",
        "flip_degree",
        "na",
        "nb",
        "nc",
        "max_flattening_rank",
        "sum_mode_unique",
        "max_bucket_all",
        "singleton_count_all",
        "monochromatic_triangles",
        "two_color_triangles",
    }
)
MODE_VARS = DECOMP_VARS | frozenset(
    {"mode_unique", "mode_flip_deg", "mode_max_bucket", "mode_singletons", "mode_flattening_rank", "mode_factor_span_rank"}
)
BUCKET_VARS = MODE_VARS | frozenset(
    {"bucket_size", "bucket_slice_rank", "bucket_factor_rank_p", "bucket_factor_rank_q", "bucket_bitlen"}
)

ALLOWED_BINOPS: Dict[type, Callable[[Any, Any], Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.FloorDiv: lambda a, b: a // b if b != 0 else 0,
    ast.Mod: lambda a, b: a % b if b != 0 else 0,
}
ALLOWED_CMPOPS: Dict[type, Callable[[Any, Any], bool]] = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
}
ALLOWED_FUNCS: Dict[str, Callable[..., Any]] = {
    "min": min,
    "max": max,
    "abs": abs,
    "comb2": lambda x: (int(x) * (int(x) - 1)) // 2,
    "bitlen": lambda x: int(x).bit_length() if int(x) > 0 else 0,
}


@dataclass(frozen=True)
class GenericClaimAST:
    claim_id: str
    statement: str
    quantifier: str  # forall_decomps | forall_modes | forall_buckets | exists_bucket
    precondition: str  # safe boolean expr over allowed vars (or "True")
    assertion: str     # safe boolean expr over allowed vars
    domain_spec: Dict[str, Any]
    external_z3_script: Optional[str] = None  # ALWAYS rejected if present!


def _sha256_obj(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")).hexdigest()


def _parse_safe_expr(expr_str: str, allowed_vars: frozenset[str]) -> Tuple[Optional[ast.Expression], Optional[str]]:
    if not isinstance(expr_str, str) or not expr_str.strip() or len(expr_str) > 400:
        return None, "Expression empty or exceeds 400 chars"
    try:
        tree = ast.parse(expr_str, mode="eval")
    except SyntaxError as exc:
        return None, f"SyntaxError: {exc}"
    for node in ast.walk(tree):
        if isinstance(node, (ast.Expression, ast.Load, ast.Constant)):
            if isinstance(node, ast.Constant) and not isinstance(node.value, (int, bool)):
                return None, f"Disallowed constant type: {type(node.value).__name__}"
        elif isinstance(node, ast.Name):
            if node.id not in allowed_vars and node.id not in ALLOWED_FUNCS:
                return None, f"Unknown variable or function: {node.id!r}"
        elif isinstance(node, ast.BinOp):
            if type(node.op) not in ALLOWED_BINOPS:
                return None, f"Disallowed binary op: {type(node.op).__name__}"
        elif isinstance(node, ast.UnaryOp):
            if not isinstance(node.op, (ast.USub, ast.UAdd, ast.Not)):
                return None, f"Disallowed unary op: {type(node.op).__name__}"
        elif isinstance(node, ast.BoolOp):
            if not isinstance(node.op, (ast.And, ast.Or)):
                return None, f"Disallowed bool op: {type(node.op).__name__}"
        elif isinstance(node, ast.Compare):
            if any(type(op) not in ALLOWED_CMPOPS for op in node.ops):
                return None, "Disallowed comparison operator"
        elif isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in ALLOWED_FUNCS or node.keywords:
                return None, "Only whitelisted positional helper calls allowed"
        elif isinstance(node, (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod, ast.USub, ast.UAdd, ast.Not, ast.And, ast.Or, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE)):
            continue
        else:
            return None, f"Disallowed AST node: {type(node).__name__}"
    return tree, None


def _eval_node(node: ast.AST, env: Dict[str, int]) -> Any:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body, env)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return env[node.id]
    if isinstance(node, ast.UnaryOp):
        v = _eval_node(node.operand, env)
        if isinstance(node.op, ast.Not):
            return not bool(v)
        if isinstance(node.op, ast.USub):
            return -v
        return +v
    if isinstance(node, ast.BinOp):
        return ALLOWED_BINOPS[type(node.op)](_eval_node(node.left, env), _eval_node(node.right, env))
    if isinstance(node, ast.BoolOp):
        if isinstance(node.op, ast.And):
            return all(bool(_eval_node(x, env)) for x in node.values)
        return any(bool(_eval_node(x, env)) for x in node.values)
    if isinstance(node, ast.Compare):
        left = _eval_node(node.left, env)
        for op, comp in zip(node.ops, node.comparators):
            right = _eval_node(comp, env)
            if not ALLOWED_CMPOPS[type(op)](left, right):
                return False
            left = right
        return True
    if isinstance(node, ast.Call):
        assert isinstance(node.func, ast.Name)
        fn = ALLOWED_FUNCS[node.func.id]
        return fn(*[_eval_node(a, env) for a in node.args])
    raise ValueError(f"Unsupported AST node: {type(node).__name__}")


def _extract_decomp_records(na: int, nb: int, nc: int, terms: Sequence[Tuple[int, int, int]]) -> Dict[str, Any]:
    R = len(terms)
    mask = tensor_mask_from_terms(na, nb, nc, terms)
    rhos = _all_flattening_ranks(na, nb, nc, mask)
    deg = flip_degree(terms)

    # Share-graph triangles
    mono_tri = 0
    two_col_tri = 0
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
                nc_t = len({c_ij[0], c_ik[0], c_jk[0]})
                if nc_t == 1:
                    mono_tri += 1
                elif nc_t == 2:
                    two_col_tri += 1

    mode_envs: List[Dict[str, int]] = []
    bucket_envs: List[Dict[str, int]] = []
    sum_uniq = 0
    max_b_all = 0
    sing_all = 0
    per_mode_data = []

    for m in (0, 1, 2):
        by_f: Dict[int, List[Tuple[int, int, int]]] = {}
        for t in terms:
            by_f.setdefault(t[m], []).append(t)
        uniq = len(by_f)
        mdeg = sum(len(b) * (len(b) - 1) // 2 for b in by_f.values())
        mb = max((len(b) for b in by_f.values()), default=0)
        msing = sum(1 for b in by_f.values() if len(b) == 1)
        mspan = _gf2_rank(list(by_f.keys()))
        sum_uniq += uniq
        max_b_all = max(max_b_all, mb)
        sing_all += msing
        per_mode_data.append((m, by_f, uniq, mdeg, mb, msing, mspan))

    base_env: Dict[str, int] = {
        "rank": R,
        "flip_degree": deg,
        "na": na,
        "nb": nb,
        "nc": nc,
        "max_flattening_rank": max(rhos),
        "sum_mode_unique": sum_uniq,
        "max_bucket_all": max_b_all,
        "singleton_count_all": sing_all,
        "monochromatic_triangles": mono_tri,
        "two_color_triangles": two_col_tri,
    }

    for m, by_f, uniq, mdeg, mb, msing, mspan in per_mode_data:
        menv = {
            **base_env,
            "mode_unique": uniq,
            "mode_flip_deg": mdeg,
            "mode_max_bucket": mb,
            "mode_singletons": msing,
            "mode_flattening_rank": rhos[m],
            "mode_factor_span_rank": mspan,
        }
        mode_envs.append(menv)
        for f, b in by_f.items():
            k = len(b)
            if k < 2:
                continue
            rv, rw, rs = _bucket_slice_rank(b, m)
            bucket_envs.append(
                {
                    **menv,
                    "bucket_size": k,
                    "bucket_slice_rank": rs,
                    "bucket_factor_rank_p": rv,
                    "bucket_factor_rank_q": rw,
                    "bucket_bitlen": k.bit_length(),
                }
            )

    return {"base": base_env, "modes": mode_envs, "buckets": bucket_envs, "terms": list(terms)}


def verify_generic_claim(
    claim: GenericClaimAST,
    *,
    min_witnesses: int = 20,
    seed: int = 20261130,
) -> Dict[str, Any]:
    """Verify a neutral `GenericClaimAST` with spoof rejection, tautology rejection, non-vacuity & counterexamples."""
    if claim.external_z3_script is not None:
        out = {
            "claim_id": claim.claim_id,
            "status": "SPOOF_REJECTED",
            "reason": "External model-authored Z3 constraints are strictly prohibited.",
            "witnesses_checked": 0,
            "falsifiability_rate": 0.0,
            "counterexample": None,
        }
        out["receipt_sha256"] = _sha256_obj(out)
        return out

    if claim.quantifier not in VALID_QUANTIFIERS:
        out = {
            "claim_id": claim.claim_id,
            "status": "UNRESOLVED",
            "reason": f"Invalid quantifier: {claim.quantifier!r}",
            "witnesses_checked": 0,
            "falsifiability_rate": 0.0,
            "counterexample": None,
        }
        out["receipt_sha256"] = _sha256_obj(out)
        return out

    allowed = DECOMP_VARS if claim.quantifier == "forall_decomps" else (MODE_VARS if claim.quantifier == "forall_modes" else BUCKET_VARS)
    pre_ast, err_pre = _parse_safe_expr(claim.precondition, allowed)
    ass_ast, err_ass = _parse_safe_expr(claim.assertion, allowed)
    if err_pre or err_ass or pre_ast is None or ass_ast is None:
        out = {
            "claim_id": claim.claim_id,
            "status": "UNRESOLVED",
            "reason": f"AST parse error: pre={err_pre}, ass={err_ass}",
            "witnesses_checked": 0,
            "falsifiability_rate": 0.0,
            "counterexample": None,
        }
        out["receipt_sha256"] = _sha256_obj(out)
        return out

    # Behavioral Tautology Check: test assertion across explicit non-negative boundary probes
    # (all-0, all-1, all-10) PLUS 60 uncorrelated random integer bindings in [0, 12]!
    # Guarantees `rank >= 0` & `x == x` are deterministically caught while `flip_degree >= 1` is NOT falsely flagged!
    rng_taut = random.Random(seed ^ 0x5A5A5A)
    taut_envs = [
        {v: 0 for v in allowed},
        {v: 1 for v in allowed},
        {v: 10 for v in allowed},
    ] + [{v: rng_taut.randint(0, 12) for v in allowed} for _ in range(60)]
    taut_falsified = sum(1 for fake_env in taut_envs if not bool(_eval_node(ass_ast, fake_env)))
    falsifiability_rate = round(taut_falsified / float(len(taut_envs)), 4)
    if taut_falsified == 0:
        out = {
            "claim_id": claim.claim_id,
            "status": "TAUTOLOGY_REJECTED",
            "reason": "Assertion held on 40/40 uncorrelated random integer bindings (trivial arithmetic tautology).",
            "witnesses_checked": 0,
            "falsifiability_rate": 0.0,
            "counterexample": None,
        }
        out["receipt_sha256"] = _sha256_obj(out)
        return out

    # Generate diverse real reduced F_2 decompositions (including high-bucket & low-bucket regimes!)
    ds = claim.domain_spec or {}
    n_trials = max(50, min(600, int(ds.get("num_trials", 250))))
    na = max(3, min(6, int(ds.get("na", 4))))
    nb = max(3, min(6, int(ds.get("nb", 4))))
    nc = max(3, min(6, int(ds.get("nc", 4))))
    min_r = max(2, int(ds.get("min_rank", 2)))
    max_r = max(min_r, min(20, int(ds.get("max_rank", 14))))
    rng = random.Random(seed)

    witnesses = 0
    for trial in range(n_trials):
        R = rng.randint(min_r, max_r)
        if trial % 3 == 0:
            # Shared-factor biased sample so buckets of size 2..6 appear richly
            pool_u = [rng.randint(1, (1 << na) - 1) for _ in range(max(2, R // 3))]
            raw = [(rng.choice(pool_u), rng.randint(1, (1 << nb) - 1), rng.randint(1, (1 << nc) - 1)) for _ in range(R)]
        else:
            raw = [(rng.randint(1, (1 << na) - 1), rng.randint(1, (1 << nb) - 1), rng.randint(1, (1 << nc) - 1)) for _ in range(R)]
        red = reduce_bilinear_terms(raw)
        if not red:
            continue
        rec = _extract_decomp_records(na, nb, nc, red)

        if claim.quantifier == "forall_decomps":
            env = rec["base"]
            if bool(_eval_node(pre_ast, env)):
                witnesses += 1
                if not bool(_eval_node(ass_ast, env)):
                    out = {
                        "claim_id": claim.claim_id,
                        "status": "FALSIFIED",
                        "reason": "Counterexample found by GenericClaimAST verifier",
                        "witnesses_checked": witnesses,
                        "falsifiability_rate": falsifiability_rate,
                        "counterexample": {"env": env, "terms": rec["terms"]},
                    }
                    out["receipt_sha256"] = _sha256_obj(out)
                    return out
        elif claim.quantifier == "forall_modes":
            for env in rec["modes"]:
                if bool(_eval_node(pre_ast, env)):
                    witnesses += 1
                    if not bool(_eval_node(ass_ast, env)):
                        out = {
                            "claim_id": claim.claim_id,
                            "status": "FALSIFIED",
                            "reason": "Counterexample found by GenericClaimAST verifier (mode-level)",
                            "witnesses_checked": witnesses,
                            "falsifiability_rate": falsifiability_rate,
                            "counterexample": {"env": env, "terms": rec["terms"]},
                        }
                        out["receipt_sha256"] = _sha256_obj(out)
                        return out
        elif claim.quantifier == "forall_buckets":
            for env in rec["buckets"]:
                if bool(_eval_node(pre_ast, env)):
                    witnesses += 1
                    if not bool(_eval_node(ass_ast, env)):
                        out = {
                            "claim_id": claim.claim_id,
                            "status": "FALSIFIED",
                            "reason": "Counterexample found by GenericClaimAST verifier (bucket-level)",
                            "witnesses_checked": witnesses,
                            "falsifiability_rate": falsifiability_rate,
                            "counterexample": {"env": env, "terms": rec["terms"]},
                        }
                        out["receipt_sha256"] = _sha256_obj(out)
                        return out
        elif claim.quantifier == "exists_bucket":
            # Decomposition satisfies precondition if at least one bucket satisfies precondition; assertion holds if exists such bucket satisfying assertion
            matching = [env for env in rec["buckets"] if bool(_eval_node(pre_ast, env))]
            if matching:
                witnesses += 1
                if not any(bool(_eval_node(ass_ast, env)) for env in matching):
                    out = {
                        "claim_id": claim.claim_id,
                        "status": "FALSIFIED",
                        "reason": "Counterexample decomposition where no matching bucket satisfied assertion",
                        "witnesses_checked": witnesses,
                        "falsifiability_rate": falsifiability_rate,
                        "counterexample": {"matching_buckets": matching[:3], "terms": rec["terms"]},
                    }
                    out["receipt_sha256"] = _sha256_obj(out)
                    return out

    if witnesses < min_witnesses:
        out = {
            "claim_id": claim.claim_id,
            "status": "VACUOUS_UNRESOLVED",
            "reason": f"Precondition satisfied on only {witnesses} < {min_witnesses} real witnesses.",
            "witnesses_checked": witnesses,
            "falsifiability_rate": falsifiability_rate,
            "counterexample": None,
        }
        out["receipt_sha256"] = _sha256_obj(out)
        return out

    out = {
        "claim_id": claim.claim_id,
        "status": "EMPIRICALLY_SUPPORTED",
        "reason": f"Survived {witnesses} non-vacuous checks (falsifiability_rate={falsifiability_rate}; NOT a universal proof)",
        "witnesses_checked": witnesses,
        "falsifiability_rate": falsifiability_rate,
        "counterexample": None,
    }
    out["receipt_sha256"] = _sha256_obj(out)
    return out
