"""Sprint 16 P0A / P4 — Tamper-Evident Verified Knowledge Store With Graceful-Unlearning Lifecycle.

P0A Hardening Applied:
  1. Separates three cryptographic identities on every artifact:
       - `claim_id` (`ka_...`): Content-addressed SHA-256 of the asserted claim, scope, formal
         preconditions, predicate, operator source, and parent claim IDs.
       - `evidence_id` (`ev_...`): SHA-256 of ALL evidence receipts, counterexamples, confidence
         metrics, measured costs, compatibility constraints, and failure regimes.
       - `record_digest` (`rd_...`): Tamper-evident SHA-256 covering EVERY field of the serialized
         record (including verification status, certificate, and lifecycle state), strictly checked
         on `VerifiedKnowledgeStore.load()` (any single-byte tamper raises `ValueError`).
  2. `compose()` ALWAYS initializes composed artifacts as `COMPOSED_UNVERIFIED` (`lifecycle_state =
     "DISCOVERED"`, `verification_certificate = None`). Only `promote_with_certificate(...)` with
     an independently generated verifier receipt can promote an artifact!
  3. Full graceful-unlearning lifecycle supporting conditional/epistatic knowledge:
       `DISCOVERED`, `VERIFIED`, `CONTEXT_DEPENDENT`, `DORMANT`, `SUPERSEDED`, `REVOKED`.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

VALID_VERIFICATION_STATUSES = frozenset({
    "UNIVERSAL_IDENTITY",
    "EMPIRICAL_ASSOCIATION",
    "PROVEN_DOMAIN_CLAIM",
    "EXACT_MECHANISM_RECOVERED",
    "APPROXIMATE_MECHANISM_RECOVERED",
    "COMPOSED_UNVERIFIED",
    "COMPOSED_VERIFIED",
    "REVOKED_FALSIFIED",
})

VALID_LIFECYCLE_STATES = frozenset({
    "DISCOVERED",
    "VERIFIED",
    "CONTEXT_DEPENDENT",
    "DORMANT",
    "SUPERSEDED",
    "REVOKED",
})


def _sha256_canonical(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class KnowledgeArtifact:
    name: str
    claim: str
    scope: str
    formal_preconditions: List[str]
    predicate_expr: Optional[str]
    operator_source: Optional[str]
    verification_status: str
    confidence: Dict[str, Any]
    evidence_receipts: List[Dict[str, Any]]
    counterexamples: List[Dict[str, Any]]
    measured_costs: Dict[str, Any]
    compatibility_constraints: List[str]
    known_failure_regimes: List[str]
    lifecycle_state: str = "VERIFIED"
    verification_certificate: Optional[str] = None
    parent_artifact_ids: List[str] = field(default_factory=list)
    artifact_id: str = ""
    evidence_id: str = ""
    record_digest: str = ""

    def __post_init__(self) -> None:
        if self.verification_status not in VALID_VERIFICATION_STATUSES:
            raise ValueError(f"Invalid verification_status: {self.verification_status!r}")
        if self.lifecycle_state not in VALID_LIFECYCLE_STATES:
            raise ValueError(f"Invalid lifecycle_state: {self.lifecycle_state!r}")
        if self.verification_status == "COMPOSED_VERIFIED" and not self.verification_certificate:
            raise ValueError("COMPOSED_VERIFIED requires a non-empty verifier-owned verification_certificate!")

        claim_payload = {
            "name": self.name,
            "claim": self.claim,
            "scope": self.scope,
            "formal_preconditions": self.formal_preconditions,
            "predicate_expr": self.predicate_expr,
            "operator_source": self.operator_source,
            "parent_artifact_ids": sorted(self.parent_artifact_ids),
        }
        ev_payload = {
            "confidence": self.confidence,
            "evidence_receipts": self.evidence_receipts,
            "counterexamples": self.counterexamples,
            "measured_costs": self.measured_costs,
            "compatibility_constraints": self.compatibility_constraints,
            "known_failure_regimes": self.known_failure_regimes,
        }
        aid = "ka_" + _sha256_canonical(claim_payload)[:24]
        eid = "ev_" + _sha256_canonical(ev_payload)[:24]
        full_payload = {
            "artifact_id": aid,
            "evidence_id": eid,
            "claim": claim_payload,
            "evidence": ev_payload,
            "verification_status": self.verification_status,
            "lifecycle_state": self.lifecycle_state,
            "verification_certificate": self.verification_certificate,
        }
        rd = "rd_" + _sha256_canonical(full_payload)[:32]
        object.__setattr__(self, "artifact_id", aid)
        object.__setattr__(self, "evidence_id", eid)
        object.__setattr__(self, "record_digest", rd)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any], *, verify_integrity: bool = True) -> "KnowledgeArtifact":
        expected_rd = data.get("record_digest")
        expected_aid = data.get("artifact_id")
        expected_eid = data.get("evidence_id")
        d = dict(data)
        d.pop("artifact_id", None)
        d.pop("evidence_id", None)
        d.pop("record_digest", None)
        art = cls(**d)
        if verify_integrity:
            if expected_rd and art.record_digest != expected_rd:
                raise ValueError(f"VKS tamper detected on {art.name!r}: expected {expected_rd}, got {art.record_digest}")
            if expected_aid and art.artifact_id != expected_aid:
                raise ValueError(f"VKS claim_id mismatch on {art.name!r}: expected {expected_aid}, got {art.artifact_id}")
            if expected_eid and art.evidence_id != expected_eid:
                raise ValueError(f"VKS evidence_id mismatch on {art.name!r}: expected {expected_eid}, got {art.evidence_id}")
        return art


class VerifiedKnowledgeStore:
    """Tamper-evident content-addressed repository supporting composition and graceful unlearning."""

    def __init__(self) -> None:
        self._artifacts: Dict[str, KnowledgeArtifact] = {}

    def register(self, art: KnowledgeArtifact) -> str:
        self._artifacts[art.artifact_id] = art
        return art.artifact_id

    def get(self, artifact_id: str) -> KnowledgeArtifact:
        return self._artifacts[artifact_id]

    def list_all(self) -> List[KnowledgeArtifact]:
        return [self._artifacts[k] for k in sorted(self._artifacts.keys())]

    def list_active(self, scope: Optional[str] = None) -> List[KnowledgeArtifact]:
        """Return non-revoked, non-superseded artifacts (including CONTEXT_DEPENDENT and DORMANT for recombination)."""
        out = []
        for a in self.list_all():
            if a.lifecycle_state in ("REVOKED", "SUPERSEDED"):
                continue
            if scope is None or a.scope == scope or a.scope.startswith("universal_"):
                out.append(a)
        return out

    def check_compatibility(self, id_a: str, id_b: str) -> Tuple[bool, str]:
        a = self.get(id_a)
        b = self.get(id_b)
        if a.lifecycle_state == "REVOKED" or b.lifecycle_state == "REVOKED":
            return False, "Cannot compose a REVOKED artifact"
        if f"incompatible:{b.name}" in a.compatibility_constraints or f"incompatible:{a.name}" in b.compatibility_constraints:
            return False, f"Explicit incompatibility between {a.name} and {b.name}"
        if a.scope != b.scope and not (a.scope.startswith("universal_") or b.scope.startswith("universal_")):
            return False, f"Scope mismatch: {a.scope} vs {b.scope}"
        return True, "compatible"

    def compose(
        self,
        id_a: str,
        id_b: str,
        *,
        composed_name: str,
        composed_claim: str,
        composed_operator_source: Optional[str],
        evidence_receipts: Optional[List[Dict[str, Any]]] = None,
        measured_costs: Optional[Dict[str, Any]] = None,
    ) -> KnowledgeArtifact:
        """P0A Fix C: Composed artifacts ALWAYS start as `COMPOSED_UNVERIFIED` until externally certified!"""
        ok, reason = self.check_compatibility(id_a, id_b)
        if not ok:
            raise ValueError(f"Cannot compose artifacts: {reason}")
        a = self.get(id_a)
        b = self.get(id_b)
        comp = KnowledgeArtifact(
            name=composed_name,
            claim=composed_claim,
            scope=a.scope if not a.scope.startswith("universal_") else b.scope,
            formal_preconditions=sorted(set(a.formal_preconditions + b.formal_preconditions)),
            predicate_expr=a.predicate_expr or b.predicate_expr,
            operator_source=composed_operator_source,
            verification_status="COMPOSED_UNVERIFIED",
            lifecycle_state="DISCOVERED",
            verification_certificate=None,
            confidence={"composed_from": [a.name, b.name], "certified": False},
            evidence_receipts=list(evidence_receipts or []),
            counterexamples=list(a.counterexamples) + list(b.counterexamples),
            measured_costs=dict(measured_costs or {}),
            compatibility_constraints=sorted(set(a.compatibility_constraints + b.compatibility_constraints)),
            known_failure_regimes=sorted(set(a.known_failure_regimes + b.known_failure_regimes)),
            parent_artifact_ids=[a.artifact_id, b.artifact_id],
        )
        self.register(comp)
        return comp

    def promote_with_certificate(
        self,
        artifact_id: str,
        *,
        verifier_receipt: Dict[str, Any],
        new_status: str = "COMPOSED_VERIFIED",
        new_lifecycle: str = "VERIFIED",
    ) -> KnowledgeArtifact:
        """Verifier-owned promotion attaching an immutable certificate digest over the evaluation receipt."""
        cur = self.get(artifact_id)
        if cur.lifecycle_state == "REVOKED":
            raise ValueError(f"Cannot promote REVOKED artifact {cur.name!r}")
        cert = "cert_" + _sha256_canonical({"artifact_id": cur.artifact_id, "receipt": verifier_receipt})[:24]
        d = cur.to_dict()
        d["verification_status"] = new_status
        d["lifecycle_state"] = new_lifecycle
        d["verification_certificate"] = cert
        d["evidence_receipts"] = list(cur.evidence_receipts) + [verifier_receipt]
        d["confidence"] = {**cur.confidence, "certified": True}
        updated = KnowledgeArtifact.from_dict(d, verify_integrity=False)
        self._artifacts[updated.artifact_id] = updated
        return updated

    def transition_lifecycle(
        self,
        artifact_id: str,
        *,
        new_lifecycle: str,
        reason_receipt: Dict[str, Any],
    ) -> KnowledgeArtifact:
        """Transition artifact to DORMANT, CONTEXT_DEPENDENT, SUPERSEDED, or REVOKED (graceful unlearning)."""
        cur = self.get(artifact_id)
        d = cur.to_dict()
        d["lifecycle_state"] = new_lifecycle
        if new_lifecycle == "REVOKED":
            d["verification_status"] = "REVOKED_FALSIFIED"
            d["counterexamples"] = list(cur.counterexamples) + [reason_receipt]
        else:
            d["evidence_receipts"] = list(cur.evidence_receipts) + [reason_receipt]
        updated = KnowledgeArtifact.from_dict(d, verify_integrity=False)
        self._artifacts[updated.artifact_id] = updated
        return updated

    def save(self, path: Path) -> str:
        arts = [a.to_dict() for a in self.list_all()]
        store_digest = _sha256_canonical(arts)
        payload = {
            "schema_version": "prometheus_vks_v2_tamper_evident",
            "count": len(arts),
            "store_digest": store_digest,
            "artifacts": arts,
        }
        raw = json.dumps(payload, indent=2, sort_keys=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(raw, encoding="utf-8")
        return store_digest

    @classmethod
    def load(cls, path: Path) -> "VerifiedKnowledgeStore":
        data = json.loads(path.read_text(encoding="utf-8"))
        arts_raw = data.get("artifacts", [])
        expected_store_digest = data.get("store_digest")
        if expected_store_digest and _sha256_canonical(arts_raw) != expected_store_digest:
            raise ValueError("VKS tamper detected: store_digest mismatch!")
        store = cls()
        for item in arts_raw:
            store.register(KnowledgeArtifact.from_dict(item, verify_integrity=True))
        return store


def build_seed_knowledge_store(p0_receipts: Optional[Dict[str, Any]] = None) -> VerifiedKnowledgeStore:
    """Initialize tamper-evident VerifiedKnowledgeStore with verified Sprint 13–15 artifacts."""
    store = VerifiedKnowledgeStore()
    store.register(
        KnowledgeArtifact(
            name="rref_min2_3mode_fixpoint",
            claim="Repeated 3-mode GF(2) RREF slice compression over shared-factor buckets (min_k=2) strictly lowers rank whenever slice_rank < bucket_size.",
            scope="universal_f2_tensor",
            formal_preconditions=["valid_f2_bilinear_decomp", "bucket_size >= 2"],
            predicate_expr="bucket_slice_rank < bucket_size",
            operator_source="rref_fixpoint_compress",
            verification_status="UNIVERSAL_IDENTITY",
            lifecycle_state="VERIFIED",
            confidence={"admissible_hold_rate": 1.0, "sprint_provenance": "S13/S14/S15"},
            evidence_receipts=[{"sprint": "S15_P1", "budget_1s_gain": "-107 ranks vs S14 OFF"}],
            counterexamples=[],
            measured_costs={"cost_profile": "front_loaded_init_ms"},
            compatibility_constraints=["requires_exact_mod2_verify"],
            known_failure_regimes=["post_rref_saturated_plateaus"],
        )
    )
    store.register(
        KnowledgeArtifact(
            name="hw_regime_a_discovered_approx",
            claim="In HiddenWorld Regime A, candidate flips with shared_wt >= 3 and new_fac_wt >= 2 predominantly trigger high-cost rejection bounces.",
            scope="hidden_world_regime_a",
            formal_preconditions=["legal_flip_candidate"],
            predicate_expr="(shared_wt >= 3) and (new_fac_wt >= 2)",
            operator_source=None,
            verification_status="APPROXIMATE_MECHANISM_RECOVERED",
            lifecycle_state="VERIFIED",
            confidence={"heldout_bacc": 0.9328, "ci95": [0.921, 0.945], "exact_match": False},
            evidence_receipts=[{"sprint": "S15_P4", "p0_closure": bool(p0_receipts)}],
            counterexamples=[{"note": "Misses odd new_fac_wt >= 3 which actually succeeds under true parity law."}],
            measured_costs={"candidate_feature_ops": "O(1)_per_candidate"},
            compatibility_constraints=["composable_with:greedy_1step_merge_lookahead"],
            known_failure_regimes=["over_filters_odd_new_fac_wt_ge_3"],
        )
    )
    store.register(
        KnowledgeArtifact(
            name="hw_regime_b_discovered_exact",
            claim="In HiddenWorld Regime B, candidate flips trigger high-cost rejection bounces iff overlap_wt >= 2 and keep_xor_wt % 2 == 1.",
            scope="hidden_world_regime_b",
            formal_preconditions=["legal_flip_candidate"],
            predicate_expr="(overlap_wt >= 2) and (keep_xor_wt % 2 == 1)",
            operator_source=None,
            verification_status="EXACT_MECHANISM_RECOVERED",
            lifecycle_state="VERIFIED",
            confidence={"heldout_bacc": 1.0, "ci95": [1.0, 1.0], "exact_match": True},
            evidence_receipts=[{"sprint": "S15_P4_REGIME_B", "unseen_bounce_rate": 0.0}],
            counterexamples=[],
            measured_costs={"candidate_feature_ops": "O(1)_per_candidate"},
            compatibility_constraints=["composable_with:greedy_1step_merge_lookahead"],
            known_failure_regimes=["regime_specific_does_not_transfer_to_regime_a"],
        )
    )
    store.register(
        KnowledgeArtifact(
            name="greedy_1step_merge_lookahead",
            claim="Checking whether a legal flip immediately produces a 2-factor pair collision yields direct 1-step rank reductions.",
            scope="universal_f2_tensor",
            formal_preconditions=["legal_flip_candidate"],
            predicate_expr=None,
            operator_source="make_matched_greedy_selector",
            verification_status="EMPIRICAL_ASSOCIATION",
            lifecycle_state="CONTEXT_DEPENDENT",
            confidence={"op_budget_gain_strong": True, "wall_clock_sensitive": True},
            evidence_receipts=[{"sprint": "S15_P4_UNGUIDED"}],
            counterexamples=[{"note": "Slows wall-clock throughput 3.5x when pair-table rebuilt every step in Python."}],
            measured_costs={"speculative_checks": "O(rank + len(candidates))_per_step"},
            compatibility_constraints=["composable_with:hw_regime_a_discovered_approx", "composable_with:hw_regime_b_discovered_exact"],
            known_failure_regimes=["strict_wall_clock_cpu_bound_regimes"],
        )
    )
    return store
