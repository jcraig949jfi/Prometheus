"""Priorities 4 & 5 — Autonomous Conjecture Verifier & Hash-Linked Provenance Ledger.

Implements:
  1. Structured `ConjectureSubmission` schema requiring trace-grounded observations, a falsifiable
     formal predicate, unseen predictions, counterexample search specification, and optional
     candidate modification spec.
  2. Independent deterministic verifier assigning strictly one of the five epistemic statuses:
       - `FALSIFIED`                 (explicit verified counterexample witness attached)
       - `EMPIRICALLY_SUPPORTED`     (survived randomized/systematic testing; NEVER promoted to PROVEN)
       - `FINITE_DOMAIN_EXHAUSTIVE`  (exhaustively checked over every element of a stated finite domain)
       - `PROVEN`                    (ONLY assignable when an independent formal proof certificate,
                                      such as Z3 UNSAT on negated universal claim, passes verification!)
       - `UNRESOLVED`                (compile/runtime error, empty domain, or inconclusive check)
  3. Hash-linked `ProvenanceLedger` connecting observations -> prompts -> hypotheses -> source ->
     verifier receipts -> benchmark receipts -> 4-way literature novelty audit.
"""
from __future__ import annotations

import ast
import hashlib
import json
import random
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from comp_sprint10_alphatensor.s10_core import (
    BilinearTensorF2,
    reduce_bilinear_terms,
    tensor_mask_from_terms,
    verify_bilinear_decomp,
)
from comp_sprint11_audit.phase_d_theorem_loop import flip_degree

VALID_EPISTEMIC_STATUSES = frozenset(
    {"FALSIFIED", "EMPIRICALLY_SUPPORTED", "FINITE_DOMAIN_EXHAUSTIVE", "PROVEN", "UNRESOLVED"}
)

VALID_NOVELTY_CLASSES = frozenset(
    {
        "PROMPT_SUPPLIED",
        "LITERATURE_OR_MODEL_RETRIEVED",
        "NOVEL_COMBINATION",
        "UNIDENTIFIED_CANDIDATE",
    }
)

FORBIDDEN_PREDICATE_IMPORTS = frozenset({"os", "sys", "subprocess", "socket", "pathlib", "shutil", "ctypes", "importlib"})


@dataclass(frozen=True)
class ConjectureSubmission:
    hypothesis_id: str
    observation_trace_ids: Tuple[str, ...]
    hypothesis_statement: str
    formal_predicate_source: str  # Must define `def check_instance(instance: dict) -> bool`
    unseen_predictions: Tuple[str, ...]
    counterexample_search_spec: Dict[str, Any]
    candidate_modification_spec: Optional[Dict[str, Any]] = None
    z3_certificate_source: Optional[str] = None  # Optional `def build_negated_claim(z3_mod) -> list[BoolRef]`


def _sha256_json(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _validate_safe_python_ast(source: str) -> Optional[str]:
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return f"SyntaxError: {exc}"
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root in FORBIDDEN_PREDICATE_IMPORTS:
                    return f"Forbidden import: {root}"
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            if root in FORBIDDEN_PREDICATE_IMPORTS:
                return f"Forbidden import-from: {root}"
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in {"eval", "exec", "open", "__import__", "compile"}:
                return f"Forbidden builtin call: {node.func.id}"
    return None


def _compile_predicate(source: str) -> Tuple[Optional[Callable[[Dict[str, Any]], bool]], Optional[str]]:
    err = _validate_safe_python_ast(source)
    if err is not None:
        return None, err
    ns: Dict[str, Any] = {
        "reduce_bilinear_terms": reduce_bilinear_terms,
        "tensor_mask_from_terms": tensor_mask_from_terms,
        "verify_bilinear_decomp": verify_bilinear_decomp,
        "flip_degree": flip_degree,
        "BilinearTensorF2": BilinearTensorF2,
    }
    try:
        exec(compile(source, "conjecture_predicate", "exec"), ns)
    except Exception as exc:
        return None, f"Compile/exec error: {type(exc).__name__}: {exc}"
    fn = ns.get("check_instance")
    if not callable(fn):
        return None, "formal_predicate_source must define callable `check_instance(instance: dict) -> bool`"
    return fn, None


def _generate_random_decomposition_instance(
    na: int, nb: int, nc: int, min_r: int, max_r: int, rng: random.Random
) -> Dict[str, Any]:
    R = rng.randint(min_r, max_r)
    raw = [(rng.randint(1, (1 << na) - 1), rng.randint(1, (1 << nb) - 1), rng.randint(1, (1 << nc) - 1)) for _ in range(R)]
    red = reduce_bilinear_terms(raw)
    mask = tensor_mask_from_terms(na, nb, nc, red)
    return {
        "na": na,
        "nb": nb,
        "nc": nc,
        "terms": red,
        "rank": len(red),
        "tensor_mask": mask,
        "flip_degree": flip_degree(red),
    }


def _check_z3_certificate(z3_cert_source: str) -> Tuple[str, Dict[str, Any]]:
    """Independently run Z3 on a submitted negated universal claim. Returns `PROVEN` iff Z3 proves UNSAT!"""
    err = _validate_safe_python_ast(z3_cert_source)
    if err is not None:
        return "UNRESOLVED", {"z3_error": err}
    try:
        import z3
    except ImportError:
        return "UNRESOLVED", {"z3_error": "z3-solver not installed"}
    ns: Dict[str, Any] = {}
    try:
        exec(compile(z3_cert_source, "z3_certificate", "exec"), ns)
        fn = ns.get("build_negated_claim")
        if not callable(fn):
            return "UNRESOLVED", {"z3_error": "Missing `build_negated_claim(z3)`"}
        constraints = fn(z3)
        solver = z3.Solver()
        solver.set("timeout", 5000)
        for c in constraints:
            solver.add(c)
        res = solver.check()
        if res == z3.unsat:
            return "PROVEN", {"z3_status": "unsat", "proof_engine": f"z3-{z3.get_version_string()}"}
        if res == z3.sat:
            return "FALSIFIED", {"z3_status": "sat", "counterexample_model": str(solver.model())}
        return "UNRESOLVED", {"z3_status": str(res)}
    except Exception as exc:
        return "UNRESOLVED", {"z3_error": f"{type(exc).__name__}: {exc}"}


def verify_conjecture(
    submission: ConjectureSubmission,
    *,
    explicit_finite_domain: Optional[Sequence[Dict[str, Any]]] = None,
    seed: int = 20261129,
) -> Dict[str, Any]:
    """Independently attempt to falsify `submission` and assign a strict 5-state epistemic verdict.

    INVARIANT: Randomized testing can NEVER return `PROVEN` — it returns at most `EMPIRICALLY_SUPPORTED`.
    """
    if not submission.observation_trace_ids:
        return {
            "hypothesis_id": submission.hypothesis_id,
            "status": "UNRESOLVED",
            "reason": "Missing grounding observation_trace_ids",
            "checks_run": 0,
            "counterexample": None,
            "receipt_sha256": _sha256_json({"id": submission.hypothesis_id, "status": "UNRESOLVED"}),
        }

    # 1. If an independent Z3 universal proof certificate is provided, verify it first
    if submission.z3_certificate_source:
        z3_status, z3_meta = _check_z3_certificate(submission.z3_certificate_source)
        if z3_status in ("PROVEN", "FALSIFIED"):
            out = {
                "hypothesis_id": submission.hypothesis_id,
                "status": z3_status,
                "reason": "Independent Z3 formal verification",
                "checks_run": 1,
                "counterexample": z3_meta.get("counterexample_model"),
                "certificate": z3_meta,
            }
            out["receipt_sha256"] = _sha256_json(out)
            return out

    fn, err = _compile_predicate(submission.formal_predicate_source)
    if err is not None or fn is None:
        out = {
            "hypothesis_id": submission.hypothesis_id,
            "status": "UNRESOLVED",
            "reason": err or "predicate_compile_failed",
            "checks_run": 0,
            "counterexample": None,
        }
        out["receipt_sha256"] = _sha256_json(out)
        return out

    # 2. If an explicit finite domain is supplied, exhaustively test EVERY element
    if explicit_finite_domain is not None:
        checked = 0
        for inst in explicit_finite_domain:
            checked += 1
            try:
                holds = bool(fn(inst))
            except Exception as exc:
                out = {
                    "hypothesis_id": submission.hypothesis_id,
                    "status": "UNRESOLVED",
                    "reason": f"predicate_runtime_error: {type(exc).__name__}: {exc}",
                    "checks_run": checked,
                    "counterexample": None,
                }
                out["receipt_sha256"] = _sha256_json(out)
                return out
            if not holds:
                out = {
                    "hypothesis_id": submission.hypothesis_id,
                    "status": "FALSIFIED",
                    "reason": "Counterexample found during exhaustive finite-domain verification",
                    "checks_run": checked,
                    "counterexample": inst,
                }
                out["receipt_sha256"] = _sha256_json(out)
                return out
        if checked == 0:
            status = "UNRESOLVED"
            reason = "Empty finite domain"
        else:
            status = "FINITE_DOMAIN_EXHAUSTIVE"
            reason = f"Exhaustively verified across all {checked} elements of finite domain (NOT universal proof)"
        out = {
            "hypothesis_id": submission.hypothesis_id,
            "status": status,
            "reason": reason,
            "checks_run": checked,
            "counterexample": None,
        }
        out["receipt_sha256"] = _sha256_json(out)
        return out

    # 3. Randomized counterexample search — STRICTLY CAPPED AT `EMPIRICALLY_SUPPORTED` (NEVER `PROVEN`!)
    spec = submission.counterexample_search_spec
    n_trials = max(1, min(5000, int(spec.get("num_trials", 300))))
    na = int(spec.get("na", 4))
    nb = int(spec.get("nb", 4))
    nc = int(spec.get("nc", 4))
    min_r = int(spec.get("min_rank", 2))
    max_r = int(spec.get("max_rank", 10))
    rng = random.Random(seed)

    checked = 0
    for _ in range(n_trials):
        inst = _generate_random_decomposition_instance(na, nb, nc, min_r, max_r, rng)
        if inst["rank"] == 0:
            continue
        checked += 1
        try:
            holds = bool(fn(inst))
        except Exception as exc:
            out = {
                "hypothesis_id": submission.hypothesis_id,
                "status": "UNRESOLVED",
                "reason": f"predicate_runtime_error: {type(exc).__name__}: {exc}",
                "checks_run": checked,
                "counterexample": None,
            }
            out["receipt_sha256"] = _sha256_json(out)
            return out
        if not holds:
            out = {
                "hypothesis_id": submission.hypothesis_id,
                "status": "FALSIFIED",
                "reason": "Verified counterexample found during randomized falsification search",
                "checks_run": checked,
                "counterexample": inst,
            }
            out["receipt_sha256"] = _sha256_json(out)
            return out

    out = {
        "hypothesis_id": submission.hypothesis_id,
        "status": "EMPIRICALLY_SUPPORTED" if checked > 0 else "UNRESOLVED",
        "reason": f"Survived {checked} randomized counterexample attempts (NOT a universal proof)",
        "checks_run": checked,
        "counterexample": None,
    }
    assert out["status"] in VALID_EPISTEMIC_STATUSES and out["status"] != "PROVEN"
    out["receipt_sha256"] = _sha256_json(out)
    return out


@dataclass(frozen=True)
class ProvenanceNode:
    node_id: str
    kind: str  # OBSERVATION | PROMPT | HYPOTHESIS | SOURCE | VERIFIER_RECEIPT | BENCHMARK_RECEIPT | NOVELTY_AUDIT
    parent_ids: Tuple[str, ...]
    payload_sha256: str
    metadata: Dict[str, Any]
    node_sha256: str


class ProvenanceLedger:
    """Immutable hash-linked provenance DAG connecting traces, prompts, hypotheses, code, and evaluations."""

    def __init__(self) -> None:
        self.nodes: Dict[str, ProvenanceNode] = {}
        self.order: List[str] = []

    def add_node(
        self,
        *,
        node_id: str,
        kind: str,
        parent_ids: Sequence[str],
        payload: Any,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ProvenanceNode:
        if node_id in self.nodes:
            raise ValueError(f"Duplicate provenance node_id: {node_id}")
        for pid in parent_ids:
            if pid not in self.nodes:
                raise ValueError(f"Missing parent provenance node: {pid}")
        meta = dict(metadata or {})
        if kind == "NOVELTY_AUDIT":
            nc = meta.get("novelty_class")
            if nc not in VALID_NOVELTY_CLASSES:
                raise ValueError(f"Invalid novelty_class: {nc!r}; must be in {sorted(VALID_NOVELTY_CLASSES)}")
        p_hash = _sha256_json(payload)
        parent_hashes = [self.nodes[pid].node_sha256 for pid in parent_ids]
        n_hash = _sha256_json(
            {
                "node_id": node_id,
                "kind": kind,
                "parent_hashes": parent_hashes,
                "payload_sha256": p_hash,
                "metadata": meta,
            }
        )
        node = ProvenanceNode(
            node_id=node_id,
            kind=kind,
            parent_ids=tuple(parent_ids),
            payload_sha256=p_hash,
            metadata=meta,
            node_sha256=n_hash,
        )
        self.nodes[node_id] = node
        self.order.append(node_id)
        return node

    def verify_integrity(self) -> bool:
        """Recompute every node's hash in topological order to prove tamper-free provenance chain."""
        seen: Dict[str, str] = {}
        for nid in self.order:
            node = self.nodes[nid]
            parent_hashes = []
            for pid in node.parent_ids:
                if pid not in seen:
                    return False
                parent_hashes.append(seen[pid])
            expected = _sha256_json(
                {
                    "node_id": node.node_id,
                    "kind": node.kind,
                    "parent_hashes": parent_hashes,
                    "payload_sha256": node.payload_sha256,
                    "metadata": node.metadata,
                }
            )
            if expected != node.node_sha256:
                return False
            seen[nid] = node.node_sha256
        return True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "order": list(self.order),
            "nodes": {nid: asdict(self.nodes[nid]) for nid in self.order},
            "integrity_ok": self.verify_integrity(),
        }
