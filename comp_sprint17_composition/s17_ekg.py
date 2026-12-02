"""Sprint 17 P0/P1 — Immutable Content-Addressed Executable Knowledge Graph (EKG).

Closes Sprint 16 Architectural Defects:
  1. Replaces reconstructive text-based composition with EXECUTABLE MODULAR COMPOSITION:
     existing verified artifacts (e.g., frozen `SCORE_AND_AGE_AB`) are referenced by immutable
     content digest, NEVER regenerated from text.
  2. Replaces arbitrary caller-supplied promotion dicts with `VerificationAuthority` HMAC-SHA256
     authenticated evaluation receipts bound to `(artifact_id, implementation_digest,
     harness_seal_sha256, benchmark_manifest_sha256, metrics, passed_criteria)`.
  3. Automatic reverse-dependency revocation & quarantine: revoking artifact `A` transitions ALL
     transitive dependents (`A+B`, `A+B+C`, ...) to `QUARANTINED` with full `revocation_lineage`,
     blocking execution and further composition until independently re-evaluated and re-certified.
  4. Full tamper-evident serialization (`artifact_id`, `implementation_digest`, `record_digest`,
     `graph_digest`) checked strictly on `load()` and `verify_graph_integrity()`.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from comp_sprint17_composition.s17_expression_dsl import (
    CompiledExpression,
    compile_dsl_expression,
)
from comp_sprint17_composition.s17_modular_solver import (
    DEFAULT_BASE_NOISE,
    HOOK_SCHEMAS,
    S17_HARNESS_SEAL_SHA256,
    ResidualHookBundle,
)

VALID_ARTIFACT_KINDS = frozenset({
    "FROZEN_PRIMITIVE",
    "FROZEN_BASELINE_SOLVER",
    "RESIDUAL_HOOK_DSL",
    "COMPOSED_EXECUTABLE",
})

VALID_EKG_STATUSES = frozenset({
    "FROZEN_REFERENCE",
    "UNVERIFIED_CANDIDATE",
    "COMPOSED_UNVERIFIED",
    "VERIFIED_AUTHENTICATED",
    "COMPOSED_VERIFIED",
    "QUARANTINED_DEPENDENCY",
    "REVOKED_FALSIFIED",
})

VALID_EKG_LIFECYCLE = frozenset({
    "DISCOVERED",
    "VERIFIED",
    "CONTEXT_DEPENDENT",
    "DORMANT",
    "QUARANTINED",
    "SUPERSEDED",
    "REVOKED",
})


def _sha256_canonical(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Independent Harness-Owned Verification Authority (HMAC-SHA256 Receipts)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class AuthenticatedReceipt:
    receipt_id: str
    authority_id: str
    artifact_id: str
    implementation_digest: str
    harness_seal_sha256: str
    benchmark_split: str
    benchmark_manifest_sha256: str
    metrics: Dict[str, Any]
    passed_criteria: bool
    issued_utc: float
    hmac_signature: str

    def payload_dict(self) -> Dict[str, Any]:
        return {
            "receipt_id": self.receipt_id,
            "authority_id": self.authority_id,
            "artifact_id": self.artifact_id,
            "implementation_digest": self.implementation_digest,
            "harness_seal_sha256": self.harness_seal_sha256,
            "benchmark_split": self.benchmark_split,
            "benchmark_manifest_sha256": self.benchmark_manifest_sha256,
            "metrics": self.metrics,
            "passed_criteria": self.passed_criteria,
            "issued_utc": self.issued_utc,
        }

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "AuthenticatedReceipt":
        required = (
            "receipt_id",
            "authority_id",
            "artifact_id",
            "implementation_digest",
            "harness_seal_sha256",
            "benchmark_split",
            "benchmark_manifest_sha256",
            "metrics",
            "passed_criteria",
            "issued_utc",
            "hmac_signature",
        )
        missing = [k for k in required if k not in data]
        if missing:
            raise ValueError(f"Incomplete evaluation receipt; missing fields: {missing}")
        return cls(**{k: data[k] for k in required})


class VerificationAuthority:
    """Independent verifier-harness authority that signs and authenticates evaluation receipts.

    Callers / discovery agents do NOT have access to `_secret_key` and cannot forge a valid receipt.
    """

    def __init__(self, authority_id: str = "prometheus_s17_independent_harness", secret_key: Optional[bytes] = None) -> None:
        self.authority_id = authority_id
        self._secret_key = secret_key if secret_key is not None else os.urandom(32)

    def _sign_payload(self, payload: Dict[str, Any]) -> str:
        msg = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hmac.new(self._secret_key, msg, hashlib.sha256).hexdigest()

    def issue_receipt(
        self,
        artifact: "ExecutableArtifact",
        *,
        benchmark_split: str,
        benchmark_manifest_sha256: str,
        metrics: Dict[str, Any],
        passed_criteria: bool,
        harness_seal_sha256: str = S17_HARNESS_SEAL_SHA256,
    ) -> AuthenticatedReceipt:
        if not benchmark_split or not benchmark_manifest_sha256:
            raise ValueError("benchmark_split and benchmark_manifest_sha256 are required")
        if not isinstance(metrics, dict) or not metrics:
            raise ValueError("metrics must be a non-empty dict")
        issued = round(time.time(), 3)
        rid = "rcpt_" + _sha256_canonical({
            "artifact_id": artifact.artifact_id,
            "impl": artifact.implementation_digest,
            "split": benchmark_split,
            "manifest": benchmark_manifest_sha256,
            "metrics": metrics,
            "issued": issued,
        })[:24]
        payload = {
            "receipt_id": rid,
            "authority_id": self.authority_id,
            "artifact_id": artifact.artifact_id,
            "implementation_digest": artifact.implementation_digest,
            "harness_seal_sha256": harness_seal_sha256,
            "benchmark_split": benchmark_split,
            "benchmark_manifest_sha256": benchmark_manifest_sha256,
            "metrics": metrics,
            "passed_criteria": bool(passed_criteria),
            "issued_utc": issued,
        }
        sig = self._sign_payload(payload)
        return AuthenticatedReceipt(**payload, hmac_signature=sig)

    def verify_receipt(
        self,
        receipt: AuthenticatedReceipt,
        artifact: "ExecutableArtifact",
        *,
        expected_harness_seal: str = S17_HARNESS_SEAL_SHA256,
        require_passed: bool = True,
    ) -> Tuple[bool, str]:
        if receipt.authority_id != self.authority_id:
            return False, f"Authority mismatch: {receipt.authority_id!r} != {self.authority_id!r}"
        if receipt.artifact_id != artifact.artifact_id:
            return False, f"Receipt artifact_id mismatch: {receipt.artifact_id!r} != {artifact.artifact_id!r}"
        if receipt.implementation_digest != artifact.implementation_digest:
            return False, "Receipt implementation_digest mismatch"
        if receipt.harness_seal_sha256 != expected_harness_seal:
            return False, "Receipt harness_seal_sha256 mismatch"
        if not receipt.benchmark_manifest_sha256 or not receipt.metrics:
            return False, "Receipt missing benchmark manifest or metrics"
        if require_passed and not receipt.passed_criteria:
            return False, "Receipt did not pass pre-registered criteria"
        expected_sig = self._sign_payload(receipt.payload_dict())
        if not hmac.compare_digest(receipt.hmac_signature, expected_sig):
            return False, "FORGED OR TAMPERED RECEIPT: HMAC-SHA256 signature verification failed"
        return True, "authenticated"


# ---------------------------------------------------------------------------
# Content-Addressed Executable Artifact
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ExecutableArtifact:
    name: str
    kind: str  # FROZEN_PRIMITIVE | FROZEN_BASELINE_SOLVER | RESIDUAL_HOOK_DSL | COMPOSED_EXECUTABLE
    claim: str
    scope: str
    typed_interface: Dict[str, Any]
    formal_preconditions: List[str]
    invariants: List[str]
    compatibility_constraints: List[str]
    known_failure_regimes: List[str]
    resource_profile: Dict[str, Any]
    dependencies: List[str] = field(default_factory=list)
    # Implementation payload (mutually scoped by `kind`):
    hook_name: Optional[str] = None
    dsl_source: Optional[str] = None
    canonical_dsl: Optional[str] = None
    builtin_ref: Optional[str] = None
    composed_base_id: Optional[str] = None
    composed_hooks: Dict[str, str] = field(default_factory=dict)  # hook_name -> residual artifact_id
    # Governance & verification:
    verification_status: str = "UNVERIFIED_CANDIDATE"
    lifecycle_state: str = "DISCOVERED"
    verification_certificate: Optional[Dict[str, Any]] = None
    evidence_receipts: List[Dict[str, Any]] = field(default_factory=list)
    revocation_lineage: List[Dict[str, Any]] = field(default_factory=list)
    # Content-addressed digests (computed in __post_init__):
    implementation_digest: str = ""
    artifact_id: str = ""
    record_digest: str = ""

    def __post_init__(self) -> None:
        if self.kind not in VALID_ARTIFACT_KINDS:
            raise ValueError(f"Invalid artifact kind: {self.kind!r}")
        if self.verification_status not in VALID_EKG_STATUSES:
            raise ValueError(f"Invalid verification_status: {self.verification_status!r}")
        if self.lifecycle_state not in VALID_EKG_LIFECYCLE:
            raise ValueError(f"Invalid lifecycle_state: {self.lifecycle_state!r}")
        if self.verification_status in ("VERIFIED_AUTHENTICATED", "COMPOSED_VERIFIED") and not self.verification_certificate:
            raise ValueError(f"{self.verification_status} requires an authenticated verification_certificate")

        impl_payload = {
            "kind": self.kind,
            "hook_name": self.hook_name,
            "canonical_dsl": self.canonical_dsl,
            "builtin_ref": self.builtin_ref,
            "composed_base_id": self.composed_base_id,
            "composed_hooks": {k: self.composed_hooks[k] for k in sorted(self.composed_hooks)},
            "typed_interface": self.typed_interface,
        }
        impl_d = "impl_" + _sha256_canonical(impl_payload)[:24]

        id_payload = {
            "name": self.name,
            "kind": self.kind,
            "scope": self.scope,
            "implementation_digest": impl_d,
            "dependencies": sorted(self.dependencies),
            "formal_preconditions": sorted(self.formal_preconditions),
            "invariants": sorted(self.invariants),
        }
        aid = "eka_" + _sha256_canonical(id_payload)[:24]

        full_payload = {
            "artifact_id": aid,
            "implementation_digest": impl_d,
            "name": self.name,
            "kind": self.kind,
            "claim": self.claim,
            "scope": self.scope,
            "typed_interface": self.typed_interface,
            "formal_preconditions": self.formal_preconditions,
            "invariants": self.invariants,
            "compatibility_constraints": self.compatibility_constraints,
            "known_failure_regimes": self.known_failure_regimes,
            "resource_profile": self.resource_profile,
            "dependencies": self.dependencies,
            "hook_name": self.hook_name,
            "dsl_source": self.dsl_source,
            "canonical_dsl": self.canonical_dsl,
            "builtin_ref": self.builtin_ref,
            "composed_base_id": self.composed_base_id,
            "composed_hooks": self.composed_hooks,
            "verification_status": self.verification_status,
            "lifecycle_state": self.lifecycle_state,
            "verification_certificate": self.verification_certificate,
            "evidence_receipts": self.evidence_receipts,
            "revocation_lineage": self.revocation_lineage,
        }
        rd = "rd_" + _sha256_canonical(full_payload)[:32]
        object.__setattr__(self, "implementation_digest", impl_d)
        object.__setattr__(self, "artifact_id", aid)
        object.__setattr__(self, "record_digest", rd)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], *, verify_integrity: bool = True) -> "ExecutableArtifact":
        expected_rd = data.get("record_digest")
        expected_aid = data.get("artifact_id")
        expected_impl = data.get("implementation_digest")
        d = dict(data)
        d.pop("record_digest", None)
        d.pop("artifact_id", None)
        d.pop("implementation_digest", None)
        art = cls(**d)
        if verify_integrity:
            if expected_rd and art.record_digest != expected_rd:
                raise ValueError(f"EKG tamper detected on {art.name!r}: record_digest mismatch")
            if expected_aid and art.artifact_id != expected_aid:
                raise ValueError(f"EKG tamper detected on {art.name!r}: artifact_id mismatch")
            if expected_impl and art.implementation_digest != expected_impl:
                raise ValueError(f"EKG tamper detected on {art.name!r}: implementation_digest mismatch")
        return art


# ---------------------------------------------------------------------------
# Executable Knowledge Graph (DAG + Execution Compiler + Quarantine)
# ---------------------------------------------------------------------------

class ExecutableKnowledgeGraph:
    """Tamper-evident executable DAG with authenticated promotion and revocation quarantine."""

    def __init__(self) -> None:
        self._artifacts: Dict[str, ExecutableArtifact] = {}
        self._compiled_cache: Dict[str, CompiledExpression] = {}

    def register(self, art: ExecutableArtifact) -> str:
        for dep_id in art.dependencies:
            if dep_id not in self._artifacts:
                raise ValueError(f"Missing dependency {dep_id!r} for artifact {art.name!r}")
        if art.kind == "RESIDUAL_HOOK_DSL":
            if not art.hook_name or art.hook_name not in HOOK_SCHEMAS:
                raise ValueError(f"Invalid hook_name: {art.hook_name!r}")
            if not art.dsl_source:
                raise ValueError("RESIDUAL_HOOK_DSL requires dsl_source")
            ce = compile_dsl_expression(art.dsl_source, HOOK_SCHEMAS[art.hook_name])
            if art.canonical_dsl and art.canonical_dsl != ce.canonical_source:
                raise ValueError("Canonical DSL mismatch with compiled source")
            self._compiled_cache[art.artifact_id] = ce
        self._artifacts[art.artifact_id] = art
        return art.artifact_id

    def register_residual_hook(
        self,
        *,
        name: str,
        hook_name: str,
        dsl_source: str,
        claim: str,
        scope: str = "barthel_3sat_local_search",
        dependencies: Optional[Sequence[str]] = None,
        compatibility_constraints: Optional[Sequence[str]] = None,
        known_failure_regimes: Optional[Sequence[str]] = None,
        lifecycle_state: str = "DISCOVERED",
    ) -> ExecutableArtifact:
        if hook_name not in HOOK_SCHEMAS:
            raise ValueError(f"Unknown residual hook: {hook_name!r}")
        schema = HOOK_SCHEMAS[hook_name]
        ce = compile_dsl_expression(dsl_source, schema)
        art = ExecutableArtifact(
            name=name,
            kind="RESIDUAL_HOOK_DSL",
            claim=claim,
            scope=scope,
            typed_interface=schema.canonical_dict(),
            formal_preconditions=[f"hook_scope:{hook_name}", "protected_invariants:I1,I2"],
            invariants=[
                "zero_break_freebie_protected",
                f"output_bounds:{list(schema.output_bounds)}",
                f"return_type:{schema.return_type}",
            ],
            compatibility_constraints=list(compatibility_constraints or [f"hook_slot:{hook_name}"]),
            known_failure_regimes=list(known_failure_regimes or []),
            resource_profile={
                "ast_nodes": ce.ast_nodes,
                "ast_depth": ce.ast_depth,
                "used_vars": list(ce.used_vars),
                "expr_sha256": ce.expr_sha256,
            },
            dependencies=list(dependencies or []),
            hook_name=hook_name,
            dsl_source=dsl_source.strip(),
            canonical_dsl=ce.canonical_source,
            verification_status="UNVERIFIED_CANDIDATE",
            lifecycle_state=lifecycle_state,
        )
        self.register(art)
        return art

    def get(self, artifact_id: str) -> ExecutableArtifact:
        return self._artifacts[artifact_id]

    def get_by_name(self, name: str) -> ExecutableArtifact:
        matches = [a for a in self._artifacts.values() if a.name == name]
        if not matches:
            raise KeyError(f"Artifact not found by name: {name!r}")
        return matches[-1]

    def list_all(self) -> List[ExecutableArtifact]:
        return [self._artifacts[k] for k in sorted(self._artifacts.keys())]

    def dependents_of(self, artifact_id: str) -> Set[str]:
        """Compute all transitive dependents of `artifact_id` in the DAG."""
        rev: Dict[str, List[str]] = {}
        for aid, art in self._artifacts.items():
            for dep in art.dependencies:
                rev.setdefault(dep, []).append(aid)
        visited: Set[str] = set()
        stack = list(rev.get(artifact_id, ()))
        while stack:
            cur = stack.pop()
            if cur not in visited:
                visited.add(cur)
                stack.extend(rev.get(cur, ()))
        return visited

    def compose_executable(
        self,
        *,
        name: str,
        claim: str,
        base_artifact_id: str,
        hook_artifact_ids: Mapping[str, str],
        scope: Optional[str] = None,
    ) -> ExecutableArtifact:
        """Create an executable modular composition referencing immutable base + hook artifacts."""
        base = self.get(base_artifact_id)
        if base.kind != "FROZEN_BASELINE_SOLVER":
            raise ValueError(f"Base artifact must be FROZEN_BASELINE_SOLVER, got {base.kind!r}")
        if base.lifecycle_state in ("REVOKED", "QUARANTINED"):
            raise ValueError(f"Cannot compose on {base.lifecycle_state} base artifact {base.name!r}")

        deps = [base_artifact_id]
        hook_map: Dict[str, str] = {}
        invariants = list(base.invariants)
        preconds = list(base.formal_preconditions)
        total_nodes = 0

        for hname, hid in sorted(hook_artifact_ids.items()):
            if hname not in HOOK_SCHEMAS:
                raise ValueError(f"Unknown residual hook slot: {hname!r}")
            hart = self.get(hid)
            if hart.kind != "RESIDUAL_HOOK_DSL" or hart.hook_name != hname:
                raise ValueError(f"Artifact {hart.name!r} is not a RESIDUAL_HOOK_DSL for slot {hname!r}")
            if hart.lifecycle_state in ("REVOKED", "QUARANTINED"):
                raise ValueError(f"Cannot compose {hart.lifecycle_state} hook artifact {hart.name!r}")
            deps.append(hid)
            hook_map[hname] = hid
            invariants.extend(hart.invariants)
            preconds.extend(hart.formal_preconditions)
            total_nodes += int(hart.resource_profile.get("ast_nodes", 0))

        comp = ExecutableArtifact(
            name=name,
            kind="COMPOSED_EXECUTABLE",
            claim=claim,
            scope=scope or base.scope,
            typed_interface={
                "base_solver": base.builtin_ref,
                "active_hooks": sorted(hook_map.keys()),
                "protected_invariants": ["I1_zero_break_freebie", "I2_authorized_hook_scope"],
            },
            formal_preconditions=sorted(set(preconds)),
            invariants=sorted(set(invariants)),
            compatibility_constraints=["modular_reference_composition_only"],
            known_failure_regimes=list(base.known_failure_regimes),
            resource_profile={"total_hook_ast_nodes": total_nodes, "n_active_hooks": len(hook_map)},
            dependencies=sorted(set(deps)),
            composed_base_id=base_artifact_id,
            composed_hooks=hook_map,
            verification_status="COMPOSED_UNVERIFIED",
            lifecycle_state="DISCOVERED",
            verification_certificate=None,
        )
        self.register(comp)
        return comp

    def build_executable_bundle(
        self,
        artifact_id: str,
        *,
        disable_hooks: Optional[Sequence[str]] = None,
        allow_unverified: bool = True,
    ) -> ResidualHookBundle:
        """Compile an EKG artifact into a verifier-owned executable `ResidualHookBundle`."""
        art = self.get(artifact_id)
        if art.lifecycle_state in ("REVOKED", "QUARANTINED"):
            raise PermissionError(f"Refusing to execute {art.lifecycle_state} artifact {art.name!r}")
        for dep_id in self._transitive_deps(artifact_id):
            dep = self.get(dep_id)
            if dep.lifecycle_state in ("REVOKED", "QUARANTINED"):
                raise PermissionError(
                    f"Refusing to execute {art.name!r}: dependency {dep.name!r} is {dep.lifecycle_state}"
                )
        if not allow_unverified and art.verification_status not in ("FROZEN_REFERENCE", "VERIFIED_AUTHENTICATED", "COMPOSED_VERIFIED"):
            raise PermissionError(f"Artifact {art.name!r} is not verified ({art.verification_status})")

        disabled = set(disable_hooks or ())
        if art.kind == "FROZEN_BASELINE_SOLVER":
            noise = float(art.typed_interface.get("base_noise", DEFAULT_BASE_NOISE))
            return ResidualHookBundle(base_noise=noise)

        if art.kind == "COMPOSED_EXECUTABLE":
            assert art.composed_base_id is not None
            base = self.get(art.composed_base_id)
            noise = float(base.typed_interface.get("base_noise", DEFAULT_BASE_NOISE))
            compiled: Dict[str, Optional[CompiledExpression]] = {}
            for hname, hid in art.composed_hooks.items():
                if hname in disabled:
                    continue
                hart = self.get(hid)
                if hid not in self._compiled_cache:
                    assert hart.dsl_source is not None and hart.hook_name is not None
                    self._compiled_cache[hid] = compile_dsl_expression(hart.dsl_source, HOOK_SCHEMAS[hart.hook_name])
                compiled[hname] = self._compiled_cache[hid]
            return ResidualHookBundle.from_compiled(compiled, base_noise=noise)

        raise ValueError(f"Artifact kind {art.kind!r} is not directly executable as a solver bundle")

    def _transitive_deps(self, artifact_id: str) -> Set[str]:
        visited: Set[str] = set()
        stack = list(self.get(artifact_id).dependencies)
        while stack:
            cur = stack.pop()
            if cur not in visited:
                visited.add(cur)
                stack.extend(self.get(cur).dependencies)
        return visited

    def promote_with_authenticated_receipt(
        self,
        artifact_id: str,
        receipt: AuthenticatedReceipt,
        authority: VerificationAuthority,
    ) -> ExecutableArtifact:
        """Promote an artifact ONLY if `receipt` is cryptographically authenticated by `authority`."""
        cur = self.get(artifact_id)
        if cur.lifecycle_state in ("REVOKED", "QUARANTINED"):
            raise PermissionError(f"Cannot promote {cur.lifecycle_state} artifact {cur.name!r}")
        for dep_id in self._transitive_deps(artifact_id):
            dep = self.get(dep_id)
            if dep.lifecycle_state in ("REVOKED", "QUARANTINED"):
                raise PermissionError(f"Cannot promote {cur.name!r}: dependency {dep.name!r} is {dep.lifecycle_state}")

        ok, reason = authority.verify_receipt(receipt, cur, require_passed=True)
        if not ok:
            raise PermissionError(f"Promotion rejected for {cur.name!r}: {reason}")

        new_status = "COMPOSED_VERIFIED" if cur.kind == "COMPOSED_EXECUTABLE" else "VERIFIED_AUTHENTICATED"
        d = cur.to_dict()
        d["verification_status"] = new_status
        d["lifecycle_state"] = "VERIFIED"
        d["verification_certificate"] = receipt.to_dict()
        d["evidence_receipts"] = list(cur.evidence_receipts) + [receipt.to_dict()]
        d["resource_profile"] = {
            **cur.resource_profile,
            "verified_metrics": receipt.metrics,
        }
        updated = ExecutableArtifact.from_dict(d, verify_integrity=False)
        self._artifacts[updated.artifact_id] = updated
        return updated

    def revoke(
        self,
        artifact_id: str,
        *,
        reason_receipt: Dict[str, Any],
    ) -> Tuple[ExecutableArtifact, List[str]]:
        """Revoke `artifact_id` and automatically QUARANTINE all transitive dependent compositions."""
        cur = self.get(artifact_id)
        now = round(time.time(), 3)
        ev = {"event": "REVOKED", "timestamp_utc": now, "root_artifact_id": artifact_id, "reason": reason_receipt}
        d = cur.to_dict()
        d["lifecycle_state"] = "REVOKED"
        d["verification_status"] = "REVOKED_FALSIFIED"
        d["revocation_lineage"] = list(cur.revocation_lineage) + [ev]
        revoked_art = ExecutableArtifact.from_dict(d, verify_integrity=False)
        self._artifacts[revoked_art.artifact_id] = revoked_art

        quarantined_ids: List[str] = []
        for dep_id in sorted(self.dependents_of(artifact_id)):
            dep = self.get(dep_id)
            if dep.lifecycle_state == "REVOKED":
                continue
            q_ev = {
                "event": "QUARANTINED_BY_DEPENDENCY_REVOCATION",
                "timestamp_utc": now,
                "revoked_ancestor_id": artifact_id,
                "revoked_ancestor_name": cur.name,
                "reason": reason_receipt,
            }
            dd = dep.to_dict()
            dd["lifecycle_state"] = "QUARANTINED"
            dd["verification_status"] = "QUARANTINED_DEPENDENCY"
            dd["revocation_lineage"] = list(dep.revocation_lineage) + [q_ev]
            q_art = ExecutableArtifact.from_dict(dd, verify_integrity=False)
            self._artifacts[q_art.artifact_id] = q_art
            quarantined_ids.append(q_art.artifact_id)

        return revoked_art, quarantined_ids

    def verify_graph_integrity(self) -> Tuple[bool, List[str]]:
        """Verify record digests, implementation digests, dependency existence, and DAG acyclicity."""
        errors: List[str] = []
        for aid, art in self._artifacts.items():
            if art.artifact_id != aid:
                errors.append(f"Key mismatch for {aid}")
            try:
                ExecutableArtifact.from_dict(art.to_dict(), verify_integrity=True)
            except ValueError as exc:
                errors.append(str(exc))
            for dep in art.dependencies:
                if dep not in self._artifacts:
                    errors.append(f"Dangling dependency {dep} in {aid}")
                elif self._artifacts[dep].lifecycle_state == "REVOKED" and art.lifecycle_state not in ("QUARANTINED", "REVOKED"):
                    errors.append(f"Active artifact {aid} depends on REVOKED {dep}")
            if art.kind == "RESIDUAL_HOOK_DSL" and art.dsl_source and art.hook_name:
                try:
                    ce = compile_dsl_expression(art.dsl_source, HOOK_SCHEMAS[art.hook_name])
                    if ce.canonical_source != art.canonical_dsl:
                        errors.append(f"DSL canonical tamper in {aid}")
                except Exception as exc:
                    errors.append(f"DSL recompile failed in {aid}: {exc}")

        # Cycle detection (Kahn / DFS)
        state: Dict[str, int] = {}

        def _dfs(u: str) -> bool:
            state[u] = 1
            for v in self._artifacts[u].dependencies:
                if v not in self._artifacts:
                    continue
                if state.get(v, 0) == 1:
                    return True
                if state.get(v, 0) == 0 and _dfs(v):
                    return True
            state[u] = 2
            return False

        for aid in self._artifacts:
            if state.get(aid, 0) == 0 and _dfs(aid):
                errors.append(f"Dependency cycle involving {aid}")
                break

        return len(errors) == 0, errors

    def save(self, path: Path) -> str:
        arts = [a.to_dict() for a in self.list_all()]
        graph_digest = _sha256_canonical(arts)
        payload = {
            "schema_version": "prometheus_ekg_v1_executable",
            "harness_seal_sha256": S17_HARNESS_SEAL_SHA256,
            "count": len(arts),
            "graph_digest": graph_digest,
            "artifacts": arts,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        return graph_digest

    @classmethod
    def load(cls, path: Path) -> "ExecutableKnowledgeGraph":
        data = json.loads(path.read_text(encoding="utf-8"))
        arts_raw = data.get("artifacts", [])
        expected_gd = data.get("graph_digest")
        if not expected_gd or _sha256_canonical(arts_raw) != expected_gd:
            raise ValueError("EKG tamper detected: graph_digest mismatch!")
        ekg = cls()
        # Register in topological order (parents before dependents)
        pending = [ExecutableArtifact.from_dict(item, verify_integrity=True) for item in arts_raw]
        by_id = {a.artifact_id: a for a in pending}
        placed: Set[str] = set()
        while len(placed) < len(pending):
            progressed = False
            for a in pending:
                if a.artifact_id in placed:
                    continue
                if all(d in placed for d in a.dependencies):
                    ekg.register(a)
                    placed.add(a.artifact_id)
                    progressed = True
            if not progressed:
                missing = [a.artifact_id for a in pending if a.artifact_id not in placed]
                raise ValueError(f"EKG tamper/cycle detected: unresolvable dependencies for {missing}")
        ok, errs = ekg.verify_graph_integrity()
        if not ok:
            raise ValueError(f"EKG integrity failure on load: {errs}")
        return ekg


def build_frozen_s17_ekg(base_noise: float = DEFAULT_BASE_NOISE) -> Tuple[ExecutableKnowledgeGraph, Dict[str, str]]:
    """Initialize the Sprint 17 EKG with frozen immutable `A`, `B`, and `SCORE_AND_AGE_AB`."""
    ekg = ExecutableKnowledgeGraph()
    art_a = ExecutableArtifact(
        name="sat_primitive_a_min_break",
        kind="FROZEN_PRIMITIVE",
        claim="Take break_cnt == 0 freebies unconditionally; else minimize break_cnt under matched exploration noise.",
        scope="barthel_3sat_local_search",
        typed_interface={"primitive": "min_break_with_zero_freebie", "base_noise": base_noise},
        formal_preconditions=["valid_3sat_unsat_clause"],
        invariants=["I1_zero_break_freebie"],
        compatibility_constraints=["composable_with:sat_primitive_b_max_flip_age"],
        known_failure_regimes=["tie_cycling_on_equal_break_moves"],
        resource_profile={"per_step_inspections": 3},
        builtin_ref="s17_modular_solver:WALKSAT_SKC",
        verification_status="FROZEN_REFERENCE",
        lifecycle_state="VERIFIED",
    )
    id_a = ekg.register(art_a)

    art_b = ExecutableArtifact(
        name="sat_primitive_b_max_flip_age",
        kind="FROZEN_PRIMITIVE",
        claim="Maximizing flip_age fails standalone (CONTEXT_DEPENDENT) but breaks equal-break ties epistatically when composed with A.",
        scope="barthel_3sat_local_search",
        typed_interface={"primitive": "max_flip_age_tiebreak"},
        formal_preconditions=["requires_context:sat_primitive_a_min_break"],
        invariants=["strictly_breaks_ties_within_equal_break_set"],
        compatibility_constraints=["requires_context:sat_primitive_a_min_break"],
        known_failure_regimes=["fails_standalone_without_break_filter"],
        resource_profile={"per_step_extra_ops": "O(1)_array_lookup"},
        builtin_ref="s17_modular_solver:AGE_TIEBREAK",
        verification_status="FROZEN_REFERENCE",
        lifecycle_state="CONTEXT_DEPENDENT",
    )
    id_b = ekg.register(art_b)

    art_ab = ExecutableArtifact(
        name="SCORE_AND_AGE_AB",
        kind="FROZEN_BASELINE_SOLVER",
        claim=f"Immutable frozen A+B baseline: zero-break freebie -> noise {base_noise} -> min(break_cnt) tie-broken by max(flip_age), unified 200-step weight bump.",
        scope="barthel_3sat_local_search",
        typed_interface={"solver": "SCORE_AND_AGE_AB", "base_noise": base_noise, "harness_seal": S17_HARNESS_SEAL_SHA256},
        formal_preconditions=["valid_3sat_instance", "strict_binary_verifier"],
        invariants=["I1_zero_break_freebie", "I2_authorized_hook_scope"],
        compatibility_constraints=["accepts_verifier_owned_residual_hooks"],
        known_failure_regimes=["community_and_backbone_stagnation_plateaus"],
        resource_profile={"per_step_inspections": 3, "harness_seal": S17_HARNESS_SEAL_SHA256},
        dependencies=[id_a, id_b],
        builtin_ref=f"s17_modular_solver:SCORE_AND_AGE_AB@p={base_noise}",
        verification_status="FROZEN_REFERENCE",
        lifecycle_state="VERIFIED",
    )
    id_ab = ekg.register(art_ab)
    return ekg, {"A": id_a, "B": id_b, "AB": id_ab}
