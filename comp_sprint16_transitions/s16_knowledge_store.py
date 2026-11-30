"""Sprint 16 Priority 4 — Typed, Content-Addressed Verified Knowledge Store.

Stores verified algorithmic/explanatory discoveries as reusable, composable, machine-readable
artifacts (rather than isolated disposable plugins). Every `KnowledgeArtifact` records:
  - Content-addressed `artifact_id` (SHA-256 over canonical claim + preconditions + operator)
  - Claim, scope, formal preconditions, verification status & confidence
  - Evidence receipts & preserved counterexamples
  - Executable operator fragment / predicate + measured resource costs (wall/CPU/inspections)
  - Compatibility constraints & known failure regimes
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence


VALID_VERIFICATION_STATUSES = frozenset({
    "UNIVERSAL_IDENTITY",
    "EMPIRICAL_ASSOCIATION",
    "PROVEN_DOMAIN_CLAIM",
    "EXACT_MECHANISM_RECOVERED",
    "APPROXIMATE_MECHANISM_RECOVERED",
    "COMPOSED_VERIFIED",
})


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
    parent_artifact_ids: List[str] = field(default_factory=list)
    artifact_id: str = ""

    def __post_init__(self) -> None:
        if self.verification_status not in VALID_VERIFICATION_STATUSES:
            raise ValueError(f"Invalid verification_status: {self.verification_status!r}")
        canonical = json.dumps(
            {
                "name": self.name,
                "claim": self.claim,
                "scope": self.scope,
                "formal_preconditions": self.formal_preconditions,
                "predicate_expr": self.predicate_expr,
                "operator_source": self.operator_source,
                "parent_artifact_ids": sorted(self.parent_artifact_ids),
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        digest = "ka_" + hashlib.sha256(canonical).hexdigest()[:24]
        object.__setattr__(self, "artifact_id", digest)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "KnowledgeArtifact":
        d = dict(data)
        d.pop("artifact_id", None)
        return cls(**d)


class VerifiedKnowledgeStore:
    """Persistent content-addressed repository of independently verified knowledge artifacts."""

    def __init__(self) -> None:
        self._artifacts: Dict[str, KnowledgeArtifact] = {}

    def register(self, art: KnowledgeArtifact) -> str:
        self._artifacts[art.artifact_id] = art
        return art.artifact_id

    def get(self, artifact_id: str) -> KnowledgeArtifact:
        return self._artifacts[artifact_id]

    def list_all(self) -> List[KnowledgeArtifact]:
        return [self._artifacts[k] for k in sorted(self._artifacts.keys())]

    def find_compatible(self, scope: str) -> List[KnowledgeArtifact]:
        return [a for a in self.list_all() if a.scope == scope or a.scope == "universal_f2_tensor"]

    def check_compatibility(self, id_a: str, id_b: str) -> Tuple[bool, str]:
        a = self.get(id_a)
        b = self.get(id_b)
        if f"incompatible:{b.name}" in a.compatibility_constraints or f"incompatible:{a.name}" in b.compatibility_constraints:
            return False, f"Explicit incompatibility between {a.name} and {b.name}"
        if a.scope != b.scope and "universal_f2_tensor" not in (a.scope, b.scope):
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
        evidence_receipts: List[Dict[str, Any]],
        measured_costs: Dict[str, Any],
    ) -> KnowledgeArtifact:
        ok, reason = self.check_compatibility(id_a, id_b)
        if not ok:
            raise ValueError(f"Cannot compose artifacts: {reason}")
        a = self.get(id_a)
        b = self.get(id_b)
        comp = KnowledgeArtifact(
            name=composed_name,
            claim=composed_claim,
            scope=a.scope if a.scope != "universal_f2_tensor" else b.scope,
            formal_preconditions=sorted(set(a.formal_preconditions + b.formal_preconditions)),
            predicate_expr=a.predicate_expr or b.predicate_expr,
            operator_source=composed_operator_source,
            verification_status="COMPOSED_VERIFIED",
            confidence={"composed_from": [a.name, b.name]},
            evidence_receipts=evidence_receipts,
            counterexamples=a.counterexamples + b.counterexamples,
            measured_costs=measured_costs,
            compatibility_constraints=sorted(set(a.compatibility_constraints + b.compatibility_constraints)),
            known_failure_regimes=sorted(set(a.known_failure_regimes + b.known_failure_regimes)),
            parent_artifact_ids=[a.artifact_id, b.artifact_id],
        )
        self.register(comp)
        return comp

    def save(self, path: Path) -> str:
        payload = {
            "schema_version": "prometheus_vks_v1",
            "count": len(self._artifacts),
            "artifacts": [a.to_dict() for a in self.list_all()],
        }
        raw = json.dumps(payload, indent=2, sort_keys=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(raw, encoding="utf-8")
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    @classmethod
    def load(cls, path: Path) -> "VerifiedKnowledgeStore":
        data = json.loads(path.read_text(encoding="utf-8"))
        store = cls()
        for item in data.get("artifacts", []):
            store.register(KnowledgeArtifact.from_dict(item))
        return store


def build_seed_knowledge_store(p0_receipts: Optional[Dict[str, Any]] = None) -> VerifiedKnowledgeStore:
    """Initialize VerifiedKnowledgeStore with verified Sprint 13–15 foundational artifacts."""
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
            confidence={"heldout_bacc": 0.9328, "ci95": [0.921, 0.945], "exact_match": False},
            evidence_receipts=[{"sprint": "S15_P4", "p0_closure": bool(p0_receipts)}],
            counterexamples=[{"note": "Misses odd new_fac_wt >= 3 which actually succeeds under true parity law (new_fac_wt % 2 == 0 and shared_wt >= 3)."}],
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
            confidence={"op_budget_gain_strong": True, "wall_clock_sensitive": True},
            evidence_receipts=[{"sprint": "S15_P4_UNGUIDED"}],
            counterexamples=[{"note": "High per-step CPU cost; degrades under strict wall-clock budgets if pair-table rebuilt every step."}],
            measured_costs={"speculative_checks": "O(rank + len(candidates))_per_step"},
            compatibility_constraints=["composable_with:hw_regime_a_discovered_approx", "composable_with:hw_regime_b_discovered_exact"],
            known_failure_regimes=["strict_wall_clock_cpu_bound_regimes"],
        )
    )
    return store
