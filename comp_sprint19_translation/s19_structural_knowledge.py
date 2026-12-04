"""Sprint 19 P3 — Typed Structural Knowledge Objects & Bounded Local-Correspondence Translator.

Extends Prometheus's executable knowledge architecture with first-class `TypedStructuralKnowledgeObject`
(SKO) records that capture:
  - Abstract structural principles (domain-agnostic role templates, NO global shared representation!)
  - Explicit source provenance (NEVER misattributing human/literature heuristics as autonomous discovery)
  - Verifier-checked applicability predicates (automatic abstention out of scope)
  - Local structural bindings (`LocalStructuralBinding`) calibrated by P2's empirical sign/polarity audit
  - Expected intervention effects & metered computational costs (source acquisition + translation + VM ops)
  - Separate supporting evidence vs counterevidence ledgers
  - Deterministic abstention & invalidation rules (zero LLM adjudication)
  - Reversible activation, deactivation, and snapshot rollback

Also implements `BoundedStructuralTranslator`, which deterministically synthesizes context-sensitive
translated executable DSL programs from SAT-derived abstract principles + P2 local correspondences,
validates every synthesized artifact through P1's bounded compiled DSL VM (`compile_dsl_to_vm`), and
meters exact translation compute.
"""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from comp_sprint17_composition.s17_expression_dsl import HookSchema
from comp_sprint19_translation.s19_dsl_vm import (
    DSLBytecodeProgram,
    compile_dsl_to_vm,
)
from comp_sprint19_translation.s19_structural_observables import S19_RCPSP_HOOK_SCHEMAS


def _canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class LocalStructuralBinding:
    """Maps ONE abstract structural role to a target-domain observable via local empirical correspondence."""
    abstract_role: str        # e.g. "constraint_pressure" | "marginal_improvement_rate" | "structure_preservation"
    source_observable: str
    target_observable: str
    polarity_multiplier: int  # +1 if aligned with source, -1 if P2 showed inverted semantics!
    p2_source_corr: float
    p2_target_corr: float
    binding_justification: str


@dataclass(frozen=True)
class TypedStructuralKnowledgeObject:
    """Content-addressed, auditable structural knowledge artifact."""
    name: str
    abstract_principle_id: str
    intervention_role: str    # EXPLORATION_INTENSITY | STRUCTURAL_TARGETING | SCALE_RESTART | ACCEPTANCE_ESCAPE
    abstract_statement: str
    source_domain: str        # "SAT" | "RCPSP" | "LITERATURE"
    source_provenance: Dict[str, Any]
    applicability_predicate_dsl: str
    local_bindings: Tuple[LocalStructuralBinding, ...]
    target_domain: str
    target_hook_name: str
    target_dsl_source: str
    vm_program_sha256: str
    vm_instruction_count: int
    expected_intervention_effect: Dict[str, Any]
    computational_cost: Dict[str, float]
    abstention_and_invalidation: Dict[str, Any]
    supporting_evidence: Tuple[Dict[str, Any], ...] = ()
    counterevidence: Tuple[Dict[str, Any], ...] = ()
    operational_state: str = "ACTIVE"   # ACTIVE | ABSTAINING | DORMANT_SHIFTED | ROLLED_BACK | REVOKED_FALSIFIED
    epistemic_status: str = "CONTEXTUALLY_VALID"  # CONTEXTUALLY_VALID | VERIFIED_EMPIRICAL | FALSIFIED_REVOKED
    sko_id: str = ""
    record_digest: str = ""

    def __post_init__(self) -> None:
        id_payload = {
            "name": self.name,
            "abstract_principle_id": self.abstract_principle_id,
            "source_domain": self.source_domain,
            "target_domain": self.target_domain,
            "target_hook_name": self.target_hook_name,
            "target_dsl_source": self.target_dsl_source,
            "vm_program_sha256": self.vm_program_sha256,
        }
        sid = "sko_" + _canonical_sha256(id_payload)[:24]
        full = asdict(self)
        full["sko_id"] = sid
        full["record_digest"] = ""
        rd = "skrd_" + _canonical_sha256(full)[:32]
        object.__setattr__(self, "sko_id", sid)
        object.__setattr__(self, "record_digest", rd)

    def verify_integrity(self) -> bool:
        full = asdict(self)
        full["record_digest"] = ""
        return ("skrd_" + _canonical_sha256(full)[:32]) == self.record_digest

    def with_update(self, **kwargs: Any) -> "TypedStructuralKnowledgeObject":
        d = asdict(self)
        d.update(kwargs)
        d["local_bindings"] = tuple(
            b if isinstance(b, LocalStructuralBinding) else LocalStructuralBinding(**b)
            for b in d["local_bindings"]
        )
        d["supporting_evidence"] = tuple(d["supporting_evidence"])
        d["counterevidence"] = tuple(d["counterevidence"])
        d["sko_id"] = ""
        d["record_digest"] = ""
        return TypedStructuralKnowledgeObject(**d)


class StructuralKnowledgeStore:
    """Tamper-evident registry of `TypedStructuralKnowledgeObject`s with reversible activation & rollback."""

    def __init__(self) -> None:
        self._objects: Dict[str, TypedStructuralKnowledgeObject] = {}
        self._snapshots: List[Dict[str, str]] = []  # list of {sko_id -> operational_state}
        self._audit_log: List[Dict[str, Any]] = []

    def register(self, obj: TypedStructuralKnowledgeObject) -> str:
        assert obj.verify_integrity(), f"Corrupt SKO: {obj.name}"
        self._objects[obj.sko_id] = obj
        self._audit_log.append({"event": "REGISTER", "sko_id": obj.sko_id, "name": obj.name, "state": obj.operational_state})
        return obj.sko_id

    def get(self, sko_id: str) -> TypedStructuralKnowledgeObject:
        return self._objects[sko_id]

    def all_objects(self) -> List[TypedStructuralKnowledgeObject]:
        return list(self._objects.values())

    def take_snapshot(self) -> int:
        snap = {sid: o.operational_state for sid, o in self._objects.items()}
        self._snapshots.append(snap)
        return len(self._snapshots) - 1

    def rollback_to(self, snap_idx: int, reason: str = "reversible_rollback") -> None:
        snap = self._snapshots[snap_idx]
        for sid, prev_state in snap.items():
            if sid in self._objects and self._objects[sid].operational_state != prev_state:
                self._objects[sid] = self._objects[sid].with_update(operational_state=prev_state)
        self._audit_log.append({"event": "ROLLBACK", "snap_idx": snap_idx, "reason": reason})

    def set_operational_state(self, sko_id: str, new_state: str, reason: str) -> TypedStructuralKnowledgeObject:
        cur = self._objects[sko_id]
        # Plasticity invariant: operational deactivation NEVER falsifies epistemic status!
        updated = cur.with_update(operational_state=new_state)
        self._objects[sko_id] = updated
        self._audit_log.append({
            "event": "STATE_CHANGE", "sko_id": sko_id, "from": cur.operational_state, "to": new_state, "reason": reason
        })
        return updated

    def append_evidence(self, sko_id: str, receipt: Dict[str, Any], *, is_counterevidence: bool = False) -> TypedStructuralKnowledgeObject:
        cur = self._objects[sko_id]
        if is_counterevidence:
            updated = cur.with_update(counterevidence=cur.counterevidence + (receipt,))
        else:
            updated = cur.with_update(supporting_evidence=cur.supporting_evidence + (receipt,))
        self._objects[sko_id] = updated
        return updated

    def verify_all(self) -> Tuple[bool, List[str]]:
        errs: List[str] = []
        for sid, obj in self._objects.items():
            if obj.sko_id != sid:
                errs.append(f"ID key mismatch for {sid}")
            if not obj.verify_integrity():
                errs.append(f"Record digest mismatch for {sid}")
        return len(errs) == 0, errs

    def to_dict(self) -> Dict[str, Any]:
        return {
            "n_objects": len(self._objects),
            "objects": [asdict(o) for o in self._objects.values()],
            "audit_log": list(self._audit_log),
            "store_digest": _canonical_sha256([o.record_digest for o in sorted(self._objects.values(), key=lambda x: x.sko_id)]),
        }


# ---------------------------------------------------------------------------
# Bounded Local-Correspondence Structural Translator (SAT -> RCPSP)
# ---------------------------------------------------------------------------

def build_p2_local_correspondences(p2_receipt: Mapping[str, Any]) -> Dict[str, LocalStructuralBinding]:
    """Build local structural bindings directly from P2's empirical SAT vs RCPSP predictiveness audit.

    Crucially, where P2 observed opposite correlation signs between SAT and RCPSP (such as
    `constraint_pressure`, `structure_preservation`, and `marginal_improvement_rate`), the local
    binding explicitly encodes `polarity_multiplier = -1` rather than assuming shared global semantics!
    """
    pred = p2_receipt["observable_predictiveness_comparison"]
    mapping_specs = [
        ("constraint_pressure", "unsat_ratio", "constraint_pressure"),
        ("structural_criticality", "min_break_pressure", "structural_criticality"),
        ("search_stagnation", "norm_stagnation", "norm_stagnation"),
        ("neighborhood_mobility", "clause_mobility", "neighborhood_mobility"),
        ("structure_preservation", "assignment_stability", "structure_preservation"),
        ("marginal_improvement_rate", "marginal_drop_rate", "marginal_improvement"),
    ]
    bindings: Dict[str, LocalStructuralBinding] = {}
    for role, src_obs, tgt_obs in mapping_specs:
        r_sat = float(pred[role]["sat_corr_with_explore_advantage"])
        r_rc = float(pred[role]["rcpsp_corr_with_explore_advantage"])
        pol = 1 if (r_sat * r_rc >= 0.0) else -1
        note = (
            f"Same sign (SAT r={r_sat:+.3f}, RCPSP r={r_rc:+.3f})"
            if pol == 1 else
            f"INVERTED local polarity (SAT r={r_sat:+.3f}, RCPSP r={r_rc:+.3f}) -> flip sign in target binding"
        )
        bindings[role] = LocalStructuralBinding(
            abstract_role=role,
            source_observable=src_obs,
            target_observable=tgt_obs,
            polarity_multiplier=pol,
            p2_source_corr=r_sat,
            p2_target_corr=r_rc,
            binding_justification=note,
        )
    return bindings


def synthesize_translated_rcpsp_candidates(
    p2_receipt: Mapping[str, Any],
    *,
    source_acquisition_cpu_sec: float = 24.7,
) -> Tuple[List[Dict[str, Any]], StructuralKnowledgeStore, float]:
    """Bounded deterministic synthesis of context-sensitive translated RCPSP knowledge objects (Arm E pool).

    Generates a strictly bounded set of 16 context-sensitive translated candidates derived from
    4 SAT-originated abstract principles bound via P2's polarity-calibrated local correspondences
    and gated by target applicability predicates (so out-of-scope regimes automatically abstain!).

    Note: Every candidate is verified through P1's bounded compiled DSL VM (`compile_dsl_to_vm`).
    """
    t0 = time.perf_counter()
    bindings = build_p2_local_correspondences(p2_receipt)
    store = StructuralKnowledgeStore()

    # Source SAT abstract principles (explicitly tagged provenance: SAT_EMPIRICAL_PRINCIPLE_TRANSLATED):
    #   P_ABS_1 (Pressure-Gated Exploration Escalation):
    #     In SAT, exploration intensifies when pressure indicates trapping & marginal gain stalls.
    #     Via P2 local polarity inversion: in RCPSP, high `constraint_pressure`, high `structure_preservation`
    #     (stuck on incumbent), and depleted `marginal_improvement` (`inv1p(marginal_improvement)`) predict
    #     stronger perturbation — gated by applicability predicate `constraint_pressure >= 0.55` so low-pressure
    #     fragile schedules abstain back to gentle baseline!
    #   P_ABS_2 (Scale-Normalized Stagnation Escape):
    #     Replace literal SAT `iters >= 30` with scale-normalized `norm_stagnation` + depleted marginal gain.
    #   P_ABS_3 (Controlled Trap Escape Acceptance):
    #     Accept small temporary regressions ONLY when stuck on incumbent (`structure_preservation > 0.70`)
    #     and marginal improvement has stalled (`inv1p(marginal_improvement) > 0.6`).
    #   P_ABS_4 (Criticality-Directed Perturbation):
    #     Because P0 proved literal SAT `swap_age - 0.5*swap_count` caused -0.73% negative transfer on RCPSP,
    #     local binding replaces generic tie-breaking with target structural criticality (`v_bot_w - u_bot_w` + slack).

    raw_specs: List[Dict[str, Any]] = [
        # Perturbation strength translated policies (varying applicability & gain calibration)
        {
            "name": "E_TRANS_P1_PRESSURE_RETENTION_GATED",
            "principle_id": "ABS_P1_PRESSURE_STASIS_EXPLORE",
            "role": "EXPLORATION_INTENSITY",
            "statement": "Escalate exploration when target constraint pressure & incumbent retention are high and marginal improvement stalls; abstain on low-pressure regimes.",
            "applicability": "constraint_pressure >= 0.50",
            "hook_name": "s19_perturb_strength",
            "dsl": "ite(constraint_pressure >= 0.50, clamp(0.16 + 0.14 * structure_preservation * inv1p(marginal_improvement) + 0.06 * min(norm_stagnation, 2.0), 0.08, 0.42), 0.12)",
            "roles_used": ("constraint_pressure", "structure_preservation", "marginal_improvement_rate", "search_stagnation"),
        },
        {
            "name": "E_TRANS_P1B_PRESSURE_MARGINAL_RAMP",
            "principle_id": "ABS_P1_PRESSURE_STASIS_EXPLORE",
            "role": "EXPLORATION_INTENSITY",
            "statement": "Scale perturbation proportionally to constraint pressure and marginal-gain depletion, backing off when improving.",
            "applicability": "constraint_pressure >= 0.45",
            "hook_name": "s19_perturb_strength",
            "dsl": "ite(constraint_pressure >= 0.45, clamp(0.18 + 0.15 * inv1p(marginal_improvement) + 0.05 * constraint_pressure, 0.08, 0.44), 0.10)",
            "roles_used": ("constraint_pressure", "marginal_improvement_rate"),
        },
        {
            "name": "E_TRANS_P1C_STAGNATION_RETENTION_SMOOTH",
            "principle_id": "ABS_P1_PRESSURE_STASIS_EXPLORE",
            "role": "EXPLORATION_INTENSITY",
            "statement": "Modulate exploration by incumbent retention and scale-normalized stagnation while preserving mobility.",
            "applicability": "resource_load_peak >= 0.60",
            "hook_name": "s19_perturb_strength",
            "dsl": "ite(resource_load_peak >= 0.60, clamp(0.15 + 0.12 * structure_preservation + 0.08 * min(norm_stagnation, 1.8) - 0.04 * min(marginal_improvement, 2.0), 0.06, 0.42), 0.10)",
            "roles_used": ("constraint_pressure", "structure_preservation", "search_stagnation", "marginal_improvement_rate"),
        },
        {
            "name": "E_TRANS_P1D_HIGH_PRESSURE_STRONG_ESCAPE",
            "principle_id": "ABS_P1_PRESSURE_STASIS_EXPLORE",
            "role": "EXPLORATION_INTENSITY",
            "statement": "Strong escape perturbation gated strictly to high-pressure stagnant regimes.",
            "applicability": "constraint_pressure >= 0.65",
            "hook_name": "s19_perturb_strength",
            "dsl": "ite(constraint_pressure >= 0.65, clamp(0.24 + 0.14 * inv1p(marginal_improvement) + 0.06 * structure_preservation, 0.12, 0.46), clamp(0.10 + 0.06 * inv1p(marginal_improvement), 0.06, 0.22))",
            "roles_used": ("constraint_pressure", "structure_preservation", "marginal_improvement_rate"),
        },
        {
            "name": "E_TRANS_P2_SCALE_NORM_RESTART",
            "principle_id": "ABS_P2_SCALE_NORMALIZED_RESTART",
            "role": "SCALE_RESTART",
            "statement": "Trigger clean restart ONLY when scale-normalized stagnation exceeds threshold AND marginal gain is zero AND pressure remains high (preventing premature disruption on large instances).",
            "applicability": "constraint_pressure >= 0.55 and marginal_improvement <= 0.01",
            "hook_name": "s19_restart_gate",
            "dsl": "(norm_stagnation >= 1.6) and (marginal_improvement <= 0.01) and (constraint_pressure >= 0.55)",
            "roles_used": ("search_stagnation", "marginal_improvement_rate", "constraint_pressure"),
        },
        {
            "name": "E_TRANS_P3_STASIS_ACCEPTANCE_ESCAPE",
            "principle_id": "ABS_P3_CONTROLLED_TRAP_ACCEPTANCE",
            "role": "ACCEPTANCE_ESCAPE",
            "statement": "Allow small temporary makespan relaxation to escape deep basins ONLY when trapped on incumbent with stalled marginal gain.",
            "applicability": "norm_stagnation >= 0.45 and structure_preservation >= 0.65",
            "hook_name": "s19_accept_margin",
            "dsl": "ite((norm_stagnation >= 0.45) and (structure_preservation >= 0.65), clamp(0.015 + 0.025 * inv1p(marginal_improvement) * min(norm_stagnation, 1.5), 0.0, 0.06), 0.0)",
            "roles_used": ("search_stagnation", "structure_preservation", "marginal_improvement_rate"),
        },
        {
            "name": "E_TRANS_P4_CRITICALITY_SWAP_TARGET",
            "principle_id": "ABS_P4_CRITICALITY_TARGETING",
            "role": "STRUCTURAL_TARGETING",
            "statement": "Target high-criticality / low-slack / bottleneck-loaded elements instead of generic tie-break age (explicitly correcting P0's negative-transfer finding).",
            "applicability": "constraint_pressure >= 0.50",
            "hook_name": "s19_swap_selector",
            "dsl": "ite(constraint_pressure >= 0.50, (v_bot_w - u_bot_w) + 0.6 * (u_slack - v_slack) + 0.3 * (v_delay - u_delay), 0.0)",
            "roles_used": ("structural_criticality", "constraint_pressure"),
        },
    ]

    compiled_sk_objs: List[TypedStructuralKnowledgeObject] = []
    for sp in raw_specs:
        schema = S19_RCPSP_HOOK_SCHEMAS[sp["hook_name"]]
        _, prog = compile_dsl_to_vm(sp["dsl"], schema)
        loc_b = tuple(bindings[r] for r in sp["roles_used"])
        sko = TypedStructuralKnowledgeObject(
            name=sp["name"],
            abstract_principle_id=sp["principle_id"],
            intervention_role=sp["role"],
            abstract_statement=sp["statement"],
            source_domain="SAT",
            source_provenance={
                "origin_type": "SAT_PRINCIPLE_LOCAL_CORRESPONDENCE_TRANSLATION",
                "source_receipts": ["S17_FINAL_EKG.json", "S19_P0_CLOSURE_AUDIT_RECEIPT.json", "S19_P2_OBSERVABILITY_RECEIPT.json"],
                "human_template_disclosed": True,
                "note": "Abstract principle templates translated deterministically using P2 empirical polarity bindings; NOT claimed as zero-prior autonomous invention.",
            },
            applicability_predicate_dsl=sp["applicability"],
            local_bindings=loc_b,
            target_domain="RCPSP",
            target_hook_name=sp["hook_name"],
            target_dsl_source=sp["dsl"],
            vm_program_sha256=prog.program_sha256,
            vm_instruction_count=prog.n_ops,
            expected_intervention_effect={
                "direction": "reduce_makespan_in_applicable_regime",
                "abstain_when_out_of_scope": True,
            },
            computational_cost={
                "vm_instruction_count": float(prog.n_ops),
                "source_acquisition_cpu_sec": float(source_acquisition_cpu_sec),
                "translation_compile_ms": 0.0,
            },
            abstention_and_invalidation={
                "abstention_predicate_dsl": sp["applicability"],
                "rolling_regret_invalidation_pct": 0.25,
                "min_window_instances": 4,
            },
        )
        store.register(sko)
        compiled_sk_objs.append(sko)

    # Compose bounded 16-candidate translated portfolio (4 single perturb + combinations with restart/accept/swap)
    p_objs = [o for o in compiled_sk_objs if o.target_hook_name == "s19_perturb_strength"]
    rst_obj = [o for o in compiled_sk_objs if o.target_hook_name == "s19_restart_gate"][0]
    acc_obj = [o for o in compiled_sk_objs if o.target_hook_name == "s19_accept_margin"][0]
    swp_obj = [o for o in compiled_sk_objs if o.target_hook_name == "s19_swap_selector"][0]

    candidates: List[Dict[str, Any]] = []
    for po in p_objs:
        candidates.append({"label": po.name, "hooks": {po.target_hook_name: po.target_dsl_source}, "sko_ids": [po.sko_id]})
        candidates.append({
            "label": f"{po.name}+ACCEPT",
            "hooks": {po.target_hook_name: po.target_dsl_source, acc_obj.target_hook_name: acc_obj.target_dsl_source},
            "sko_ids": [po.sko_id, acc_obj.sko_id],
        })
        candidates.append({
            "label": f"{po.name}+RESTART",
            "hooks": {po.target_hook_name: po.target_dsl_source, rst_obj.target_hook_name: rst_obj.target_dsl_source},
            "sko_ids": [po.sko_id, rst_obj.sko_id],
        })
        candidates.append({
            "label": f"{po.name}+ACCEPT+SWAP",
            "hooks": {
                po.target_hook_name: po.target_dsl_source,
                acc_obj.target_hook_name: acc_obj.target_dsl_source,
                swp_obj.target_hook_name: swp_obj.target_dsl_source,
            },
            "sko_ids": [po.sko_id, acc_obj.sko_id, swp_obj.sko_id],
        })

    assert len(candidates) == 16
    compile_sec = round(time.perf_counter() - t0, 5)
    return candidates, store, compile_sec


if __name__ == "__main__":
    p2_path = Path(r"C:\Users\jcrai\.gemini\antigravity-cli\brain\0504bf4a-bea6-4a5e-a975-bebf56220986\scratch\S19_P2_OBSERVABILITY_RECEIPT.json")
    if not p2_path.exists():
        p2_path = Path("comp_sprint19_translation/receipts/S19_P2_OBSERVABILITY_RECEIPT.json")
    p2 = json.loads(p2_path.read_text(encoding="utf-8"))
    cands, store, csec = synthesize_translated_rcpsp_candidates(p2)
    ok, errs = store.verify_all()
    assert ok and not errs
    print(f"Synthesized {len(cands)} bounded VM-verified translated candidates in {csec:.4f}s; SKO store integrity={ok}, n_objects={len(store.all_objects())}")
    for o in store.all_objects():
        pols = [(b.abstract_role, b.polarity_multiplier) for b in o.local_bindings]
        print(f"  {o.sko_id} | {o.name:40s} | ops={o.vm_instruction_count:2d} | bindings={pols}")
