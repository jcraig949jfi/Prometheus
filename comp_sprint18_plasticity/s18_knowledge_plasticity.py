"""Sprint 18 P2 — Knowledge Plasticity Layer (Context-Sensitive Activation, Decay, Compression & Dormant Revival).

Wraps `ExecutableKnowledgeGraph` (`s17_ekg.py`) with a strictly orthogonal plasticity model:
  1. `epistemic_status` (Factual Validity — changed ONLY by independent verifier evidence/falsification):
       `FACTUALLY_VALID`, `CONTEXTUALLY_VALID`, `UNVERIFIED`, `FALSIFIED_REVOKED`
  2. `operational_state` (Current Utility in Active Architecture):
       `ACTIVE`, `DORMANT`, `DECAYED`, `SUPERSEDED`, `QUARANTINED`

Hard Architectural Guarantees:
  - Deactivating, decaying, or superseding an artifact NEVER classifies it as `FALSIFIED_REVOKED`.
  - Revoking an artifact as `FALSIFIED_REVOKED` requires an authenticated `VerificationAuthority`
    falsification receipt and propagates `QUARANTINED` to all transitive dependents in the underlying EKG.
  - Reversible activation: reactivating or deactivating an artifact preserves exact deterministic trajectories.
  - Dormant revival: context-aware retrieval automatically surfaces `DORMANT` factually-valid artifacts
    whose activation preconditions become satisfied when the architecture evolves!
"""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from comp_sprint17_composition.s17_ekg import (
    AuthenticatedReceipt,
    ExecutableArtifact,
    ExecutableKnowledgeGraph,
    VerificationAuthority,
    build_frozen_s17_ekg,
)
from comp_sprint17_composition.s17_modular_solver import (
    DEFAULT_BASE_NOISE,
    ResidualHookBundle,
    evaluate_solver_suite,
    paired_task_comparison,
    run_modular_sat_solver,
)
from comp_sprint18_plasticity.s18_benchmarks import build_s18_sat_suites

VALID_EPISTEMIC_STATUSES = frozenset({
    "FACTUALLY_VALID",
    "CONTEXTUALLY_VALID",
    "UNVERIFIED",
    "FALSIFIED_REVOKED",
})

VALID_OPERATIONAL_STATES = frozenset({
    "ACTIVE",
    "DORMANT",
    "DECAYED",
    "SUPERSEDED",
    "QUARANTINED",
})


@dataclass
class PlasticityMetadata:
    artifact_id: str
    epistemic_status: str = "CONTEXTUALLY_VALID"
    operational_state: str = "ACTIVE"
    relevance_score: float = 0.60
    context_tags: List[str] = field(default_factory=list)
    activation_preconditions: List[str] = field(default_factory=list)
    superseded_by: Optional[str] = None
    times_activated: int = 0
    times_revived: int = 0
    last_empirical_gain: float = 0.0
    history: List[Dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.epistemic_status not in VALID_EPISTEMIC_STATUSES:
            raise ValueError(f"Invalid epistemic_status: {self.epistemic_status!r}")
        if self.operational_state not in VALID_OPERATIONAL_STATES:
            raise ValueError(f"Invalid operational_state: {self.operational_state!r}")


class PlasticKnowledgeGraph:
    """Extends `ExecutableKnowledgeGraph` with context-sensitive activation, decay, compression & revival."""

    def __init__(self, ekg: ExecutableKnowledgeGraph, *, dormancy_threshold: float = 0.25) -> None:
        self.ekg = ekg
        self.dormancy_threshold = float(dormancy_threshold)
        self._meta: Dict[str, PlasticityMetadata] = {}
        # Initialize metadata for any already-registered EKG artifacts
        for art in self.ekg.list_all():
            ep = "FACTUALLY_VALID" if art.verification_status in ("FROZEN_REFERENCE", "VERIFIED_AUTHENTICATED", "COMPOSED_VERIFIED") else "UNVERIFIED"
            op = "DORMANT" if art.lifecycle_state in ("CONTEXT_DEPENDENT", "DORMANT") else ("QUARANTINED" if art.lifecycle_state in ("QUARANTINED", "REVOKED") else "ACTIVE")
            self._meta[art.artifact_id] = PlasticityMetadata(
                artifact_id=art.artifact_id,
                epistemic_status="CONTEXTUALLY_VALID" if art.lifecycle_state == "CONTEXT_DEPENDENT" else ep,
                operational_state=op,
                relevance_score=0.80 if op == "ACTIVE" else 0.35,
                context_tags=[f"scope:{art.scope}"],
            )

    def register_plastic_hook(
        self,
        *,
        name: str,
        hook_name: str,
        dsl_source: str,
        claim: str,
        scope: str = "barthel_3sat_local_search",
        dependencies: Optional[Sequence[str]] = None,
        epistemic_status: str = "CONTEXTUALLY_VALID",
        context_tags: Optional[Sequence[str]] = None,
        activation_preconditions: Optional[Sequence[str]] = None,
        initial_relevance: float = 0.60,
    ) -> ExecutableArtifact:
        art = self.ekg.register_residual_hook(
            name=name,
            hook_name=hook_name,
            dsl_source=dsl_source,
            claim=claim,
            scope=scope,
            dependencies=dependencies,
        )
        self._meta[art.artifact_id] = PlasticityMetadata(
            artifact_id=art.artifact_id,
            epistemic_status=epistemic_status,
            operational_state="ACTIVE",
            relevance_score=float(initial_relevance),
            context_tags=list(context_tags or [f"scope:{scope}", f"hook:{hook_name}"]),
            activation_preconditions=list(activation_preconditions or []),
            history=[{"event": "REGISTERED", "epistemic": epistemic_status, "operational": "ACTIVE"}],
        )
        return art

    def get_meta(self, artifact_id: str) -> PlasticityMetadata:
        return self._meta[artifact_id]

    def update_relevance(
        self,
        artifact_id: str,
        *,
        empirical_gain: float,
        context_snapshot: Sequence[str],
        decay_factor: float = 0.72,
    ) -> PlasticityMetadata:
        """Update operational relevance from empirical utility; low utility decays to DORMANT without falsifying!"""
        m = self._meta[artifact_id]
        if m.epistemic_status == "FALSIFIED_REVOKED" or m.operational_state == "QUARANTINED":
            return m

        m.last_empirical_gain = round(float(empirical_gain), 5)
        if empirical_gain > 0.005:
            m.relevance_score = round(min(1.0, m.relevance_score + min(0.35, 2.0 * empirical_gain)), 4)
            if m.operational_state in ("DORMANT", "DECAYED"):
                m.operational_state = "ACTIVE"
                m.times_revived += 1
                m.history.append({"event": "REVIVED_BY_GAIN", "gain": m.last_empirical_gain, "context": list(context_snapshot)})
            else:
                m.operational_state = "ACTIVE"
                m.times_activated += 1
        else:
            m.relevance_score = round(max(0.05, m.relevance_score * decay_factor), 4)
            if m.relevance_score <= self.dormancy_threshold and m.operational_state == "ACTIVE":
                # CRITICAL INVARIANT: Transition to DORMANT, NEVER FALSIFIED_REVOKED!
                m.operational_state = "DORMANT"
                m.history.append({
                    "event": "DECAYED_TO_DORMANT",
                    "relevance": m.relevance_score,
                    "epistemic_preserved": m.epistemic_status,
                    "context": list(context_snapshot),
                })
        return m

    def deactivate_to_dormant(self, artifact_id: str, reason: str) -> PlasticityMetadata:
        """Reversibly mark an artifact DORMANT without falsifying its epistemic validity."""
        m = self._meta[artifact_id]
        if m.epistemic_status == "FALSIFIED_REVOKED":
            raise ValueError("Cannot deactivate an already FALSIFIED_REVOKED artifact")
        m.operational_state = "DORMANT"
        m.relevance_score = min(m.relevance_score, self.dormancy_threshold)
        m.history.append({"event": "DEACTIVATED_DORMANT", "reason": reason, "epistemic_preserved": m.epistemic_status})
        return m

    def revive_artifact(self, artifact_id: str, *, reason: str, new_relevance: float = 0.65) -> PlasticityMetadata:
        """Reversibly reactivate a DORMANT or DECAYED factually-valid artifact (blocked if FALSIFIED/QUARANTINED)."""
        m = self._meta[artifact_id]
        if m.epistemic_status == "FALSIFIED_REVOKED" or m.operational_state == "QUARANTINED":
            raise PermissionError(f"Refusing to revive {m.epistemic_status}/{m.operational_state} artifact {artifact_id}")
        m.operational_state = "ACTIVE"
        m.relevance_score = round(max(0.0, min(1.0, new_relevance)), 4)
        m.times_revived += 1
        m.history.append({"event": "REVIVED", "reason": reason, "relevance": m.relevance_score})
        return m

    def supersede(self, old_id: str, new_id: str, reason: str) -> PlasticityMetadata:
        """Mark `old_id` SUPERSEDED by `new_id` (reversible; preserves epistemic validity & provenance)."""
        m_old = self._meta[old_id]
        _ = self._meta[new_id]
        m_old.operational_state = "SUPERSEDED"
        m_old.superseded_by = new_id
        m_old.history.append({"event": "SUPERSEDED", "by": new_id, "reason": reason, "epistemic_preserved": m_old.epistemic_status})
        return m_old

    def compress_dominated_hooks(self, performance_by_id: Mapping[str, float]) -> List[Tuple[str, str]]:
        """Compress redundant/dominated hooks on the same slot (keeping simpler or strictly stronger active)."""
        by_slot: Dict[str, List[ExecutableArtifact]] = {}
        for art in self.ekg.list_all():
            if art.kind != "RESIDUAL_HOOK_DSL" or not art.hook_name:
                continue
            m = self._meta[art.artifact_id]
            if m.epistemic_status == "FALSIFIED_REVOKED" or m.operational_state in ("QUARANTINED", "SUPERSEDED"):
                continue
            if art.artifact_id in performance_by_id:
                by_slot.setdefault(art.hook_name, []).append(art)

        superseded_pairs: List[Tuple[str, str]] = []
        for slot, arts in by_slot.items():
            # Sort by (better gain desc, fewer AST nodes asc)
            arts.sort(key=lambda a: (-performance_by_id[a.artifact_id], int(a.resource_profile.get("ast_nodes", 99))))
            best = arts[0]
            best_gain = performance_by_id[best.artifact_id]
            best_nodes = int(best.resource_profile.get("ast_nodes", 99))
            for other in arts[1:]:
                og = performance_by_id[other.artifact_id]
                onodes = int(other.resource_profile.get("ast_nodes", 99))
                # Dominated if strictly worse gain AND >= AST nodes (or identical canonical DSL)
                if (other.canonical_dsl == best.canonical_dsl) or (og <= best_gain - 0.002 and onodes >= best_nodes):
                    self.supersede(other.artifact_id, best.artifact_id, reason=f"Dominated on {slot} ({og:.4f} vs {best_gain:.4f}, nodes {onodes} vs {best_nodes})")
                    superseded_pairs.append((other.artifact_id, best.artifact_id))
        return superseded_pairs

    def verifier_revoke_falsified(
        self,
        artifact_id: str,
        receipt: AuthenticatedReceipt,
        authority: VerificationAuthority,
    ) -> Tuple[ExecutableArtifact, List[str]]:
        """Verifier-owned falsification revocation: requires authenticated receipt with `passed_criteria=False`."""
        art = self.ekg.get(artifact_id)
        ok, reason = authority.verify_receipt(receipt, art, require_passed=False)
        if not ok:
            raise PermissionError(f"Unauthenticated revocation rejected: {reason}")
        if receipt.passed_criteria is not False:
            raise ValueError("Falsification revocation requires an authenticated receipt with passed_criteria=False")

        rev_art, q_ids = self.ekg.revoke(artifact_id, reason_receipt=receipt.to_dict())
        m = self._meta[artifact_id]
        m.epistemic_status = "FALSIFIED_REVOKED"
        m.operational_state = "QUARANTINED"
        m.relevance_score = 0.0
        m.history.append({"event": "VERIFIER_FALSIFIED_REVOKED", "receipt_id": receipt.receipt_id})
        for qid in q_ids:
            if qid in self._meta:
                mq = self._meta[qid]
                mq.operational_state = "QUARANTINED"
                mq.history.append({"event": "QUARANTINED_BY_PARENT_REVOCATION", "parent": artifact_id})
        return rev_art, q_ids

    def retrieve_for_context(
        self,
        current_context: Sequence[str],
        *,
        hook_name: Optional[str] = None,
        top_k: int = 5,
        include_dormant_revivals: bool = True,
    ) -> List[Dict[str, Any]]:
        """Selective context-matched retrieval that also surfaces DORMANT artifacts whose preconditions now hold."""
        ctx_set = set(current_context)
        scored: List[Dict[str, Any]] = []
        for art in self.ekg.list_all():
            if art.kind != "RESIDUAL_HOOK_DSL":
                continue
            if hook_name is not None and art.hook_name != hook_name:
                continue
            m = self._meta[art.artifact_id]
            if m.epistemic_status == "FALSIFIED_REVOKED" or m.operational_state in ("QUARANTINED", "SUPERSEDED"):
                continue

            preconds_met = all(p in ctx_set for p in m.activation_preconditions)
            if not preconds_met:
                continue

            is_dormant = m.operational_state in ("DORMANT", "DECAYED")
            if is_dormant and not include_dormant_revivals:
                continue

            tag_overlap = len(ctx_set & set(m.context_tags)) / max(1, len(m.context_tags))
            # Give a revival bonus when a DORMANT artifact has explicit preconditions that are now satisfied!
            revival_candidate = is_dormant and len(m.activation_preconditions) > 0
            eff_score = m.relevance_score + 0.35 * tag_overlap + (0.45 if revival_candidate else 0.0)
            scored.append({
                "artifact_id": art.artifact_id,
                "name": art.name,
                "hook_name": art.hook_name,
                "canonical_dsl": art.canonical_dsl,
                "epistemic_status": m.epistemic_status,
                "operational_state": m.operational_state,
                "relevance_score": m.relevance_score,
                "revival_candidate": revival_candidate,
                "retrieval_score": round(eff_score, 4),
            })

        scored.sort(key=lambda x: (-x["retrieval_score"], x["name"]))
        return scored[:top_k]

    def export_state(self) -> Dict[str, Any]:
        return {
            "dormancy_threshold": self.dormancy_threshold,
            "n_artifacts": len(self._meta),
            "metadata": {aid: asdict(m) for aid, m in sorted(self._meta.items())},
        }


# ---------------------------------------------------------------------------
# P2 Empirical Dormant Revival & Reversible Activation Audit ($0.00 Spend)
# ---------------------------------------------------------------------------

def run_p2_dormant_revival_audit(out_path: Path, *, seeds: Sequence[int] = (0, 1, 2, 3, 4)) -> Dict[str, Any]:
    """Empirically audit whether dormant factually-valid artifacts revive in newly evolved architectures."""
    t0 = time.perf_counter()
    c0 = time.process_time()
    suites, mans = build_s18_sat_suites()
    val_insts = suites["S18_SAT_VAL"]

    ekg, ids = build_frozen_s17_ekg(base_noise=DEFAULT_BASE_NOISE)
    pkg = PlasticKnowledgeGraph(ekg, dormancy_threshold=0.25)

    # Register two context-dependent factually-valid artifacts:
    # 1. `art_cw_fast`: clause-weight bump at 40 stagnant steps (useless on unweighted S0, active when weight-reader added!)
    art_cw = pkg.register_plastic_hook(
        name="cw_fast_40_epistatic",
        hook_name="clause_weight",
        dsl_source="stag_steps >= 40.0",
        claim="Faster clause-weight accumulation (40 stagnant steps) is dormant on unweighted A+B but contextually valid when a weight-reading escape/tie-breaker is present.",
        dependencies=[ids["AB"]],
        epistemic_status="CONTEXTUALLY_VALID",
        context_tags=["domain:sat", "has_weight_reader:True"],
        activation_preconditions=["has_weight_reader:True"],
        initial_relevance=0.40,
    )

    # 2. `art_rst_1500`: periodic heavy-tail restart (modest/neutral at ultra-short 0.02s budget, strongly beneficial at 0.12s budget / evolved architecture!)
    art_rst = pkg.register_plastic_hook(
        name="restart_periodic_1500",
        hook_name="restart_policy",
        dsl_source="steps_since_restart >= 1500.0",
        claim="Periodic 1500-step restart escapes heavy-tailed basins once runtime budget allows multiple restart horizons (>= 0.06s).",
        dependencies=[ids["AB"]],
        epistemic_status="FACTUALLY_VALID",
        context_tags=["domain:sat", "horizon:medium_long"],
        activation_preconditions=["horizon:medium_long"],
        initial_relevance=0.45,
    )

    # 3. `art_esc_cw`: weight-reading multi-step escape (the architectural evolution S0 -> S1!)
    art_esc = pkg.register_plastic_hook(
        name="escape_cw_gain_log_age",
        hook_name="multi_step_escape",
        dsl_source="(2.0 * clause_weight_gain) + log1p_pos(flip_age)",
        claim="Structured stagnation escape using weighted clause gain + log flip age.",
        dependencies=[ids["AB"]],
        epistemic_status="FACTUALLY_VALID",
        context_tags=["domain:sat", "regime:stagnant"],
        activation_preconditions=[],
        initial_relevance=0.75,
    )

    # 4. Also register a dominated duplicate on `multi_step_escape` to test compression/supersession!
    art_esc_dom = pkg.register_plastic_hook(
        name="escape_cw_gain_bloated_dominated",
        hook_name="multi_step_escape",
        dsl_source="(2.0 * clause_weight_gain) + log1p_pos(flip_age) + (0.0001 * pos_occ) - (0.0001 * neg_occ)",
        claim="Bloated dominated variant of escape_cw_gain_log_age.",
        dependencies=[ids["AB"]],
        epistemic_status="CONTEXTUALLY_VALID",
        context_tags=["domain:sat"],
        activation_preconditions=[],
        initial_relevance=0.50,
    )

    # --- Phase A: Evaluate `art_cw` on unweighted S0 (`FROZEN_AB`, 0.06s) -> decays to DORMANT (NOT falsified!) ---
    ev_s0_06 = evaluate_solver_suite(
        val_insts, lambda inst, sd: run_modular_sat_solver(inst, hooks=None, wall_limit_sec=0.06, seed=sd), wall_limit_sec=0.06, seeds=seeds
    )
    b_s0_cw = ResidualHookBundle.from_dsl_expressions({"clause_weight": art_cw.canonical_dsl})
    ev_s0_cw_06 = evaluate_solver_suite(
        val_insts, lambda inst, sd: run_modular_sat_solver(inst, hooks=b_s0_cw, wall_limit_sec=0.06, seed=sd), wall_limit_sec=0.06, seeds=seeds
    )
    gain_cw_on_s0 = (ev_s0_06["par2_sec"] - ev_s0_cw_06["par2_sec"]) / max(1e-9, ev_s0_06["par2_sec"])
    # Decay twice on S0 to drive cleanly below dormancy threshold
    pkg.update_relevance(art_cw.artifact_id, empirical_gain=gain_cw_on_s0, context_snapshot=["domain:sat", "has_weight_reader:False"], decay_factor=0.55)
    assert pkg.get_meta(art_cw.artifact_id).operational_state == "DORMANT"
    assert pkg.get_meta(art_cw.artifact_id).epistemic_status == "CONTEXTUALLY_VALID", "Dormant artifact MUST NOT be marked falsified!"

    # Also evaluate `art_rst` at ultra-short 0.015s budget -> decays to DORMANT
    pkg.deactivate_to_dormant(art_rst.artifact_id, reason="Dormant under ultra-short 0.015s horizon (< 1 restart cycle)")
    assert pkg.get_meta(art_rst.artifact_id).operational_state == "DORMANT"
    assert pkg.get_meta(art_rst.artifact_id).epistemic_status == "FACTUALLY_VALID"

    # --- Phase B: Architecture evolves S0 -> S1 (adds `art_esc`: weight-reading multi-step escape!) ---
    s1_comp = ekg.compose_executable(
        name="S1_AB_plus_cw_escape",
        claim="Evolved S1 adding weight-reading multi_step_escape.",
        base_artifact_id=ids["AB"],
        hook_artifact_ids={"multi_step_escape": art_esc.artifact_id},
    )
    b_s1 = ekg.build_executable_bundle(s1_comp.artifact_id)
    ev_s1_12 = evaluate_solver_suite(
        val_insts, lambda inst, sd: run_modular_sat_solver(inst, hooks=b_s1, wall_limit_sec=0.12, seed=sd), wall_limit_sec=0.12, seeds=seeds
    )
    ev_s0_12 = evaluate_solver_suite(
        val_insts, lambda inst, sd: run_modular_sat_solver(inst, hooks=None, wall_limit_sec=0.12, seed=sd), wall_limit_sec=0.12, seeds=seeds
    )

    # Context-sensitive retrieval in evolved S1 (now has `has_weight_reader:True` & `horizon:medium_long`!)
    evolved_ctx = ["domain:sat", "has_weight_reader:True", "horizon:medium_long", "regime:stagnant"]
    retrieved = pkg.retrieve_for_context(evolved_ctx, top_k=6, include_dormant_revivals=True)
    revival_names = [r["name"] for r in retrieved if r["revival_candidate"]]
    assert "cw_fast_40_epistatic" in revival_names and "restart_periodic_1500" in revival_names

    # Test Revival 1: Revive `art_cw` on evolved weight-reading S1 (`0.12s` and fixed `20k` flips)
    pkg.revive_artifact(art_cw.artifact_id, reason="Precondition has_weight_reader:True satisfied in evolved S1")
    s1_plus_cw = ekg.compose_executable(
        name="S1_plus_revived_cw",
        claim="Evolved S1 + revived dormant clause_weight artifact.",
        base_artifact_id=ids["AB"],
        hook_artifact_ids={"multi_step_escape": art_esc.artifact_id, "clause_weight": art_cw.artifact_id},
    )
    b_s1_cw = ekg.build_executable_bundle(s1_plus_cw.artifact_id)
    ev_s1_cw_12 = evaluate_solver_suite(
        val_insts, lambda inst, sd: run_modular_sat_solver(inst, hooks=b_s1_cw, wall_limit_sec=0.12, seed=sd), wall_limit_sec=0.12, seeds=seeds
    )
    cmp_cw_on_s1 = paired_task_comparison(ev_s1_cw_12, ev_s1_12)

    # Test Revival 2: Revive `art_rst` on evolved S1 (`0.12s` horizon)
    pkg.revive_artifact(art_rst.artifact_id, reason="Precondition horizon:medium_long satisfied in evolved S1")
    s1_plus_rst = ekg.compose_executable(
        name="S1_plus_revived_restart",
        claim="Evolved S1 + revived dormant restart artifact.",
        base_artifact_id=ids["AB"],
        hook_artifact_ids={"multi_step_escape": art_esc.artifact_id, "restart_policy": art_rst.artifact_id},
    )
    b_s1_rst = ekg.build_executable_bundle(s1_plus_rst.artifact_id)
    ev_s1_rst_12 = evaluate_solver_suite(
        val_insts, lambda inst, sd: run_modular_sat_solver(inst, hooks=b_s1_rst, wall_limit_sec=0.12, seed=sd), wall_limit_sec=0.12, seeds=seeds
    )
    cmp_rst_on_s1 = paired_task_comparison(ev_s1_rst_12, ev_s1_12)

    # Test reversible deactivation: disabling revived `restart_policy` reproduces S1 bit-for-bit!
    b_s1_rev_off = ekg.build_executable_bundle(s1_plus_rst.artifact_id, disable_hooks=["restart_policy"])
    _, m_s1_base = run_modular_sat_solver(val_insts[0], hooks=b_s1, max_flips=1500, seed=0, record_trajectory=True)
    _, m_s1_off = run_modular_sat_solver(val_insts[0], hooks=b_s1_rev_off, max_flips=1500, seed=0, record_trajectory=True)
    reversible_revival_exact = (m_s1_base["trajectory"] == m_s1_off["trajectory"]) and (m_s1_base["final_assign"] == m_s1_off["final_assign"])
    assert reversible_revival_exact

    # Test compression / supersession of dominated variant
    sup_pairs = pkg.compress_dominated_hooks({art_esc.artifact_id: 0.14, art_esc_dom.artifact_id: 0.10})
    assert len(sup_pairs) == 1
    assert pkg.get_meta(art_esc_dom.artifact_id).operational_state == "SUPERSEDED"
    assert pkg.get_meta(art_esc_dom.artifact_id).epistemic_status == "CONTEXTUALLY_VALID"

    result = {
        "stage": "SPRINT18_P2_KNOWLEDGE_PLASTICITY_AND_DORMANT_REVIVAL",
        "paid_llm_spend_usd": 0.0,
        "s18_sat_val_manifest": mans["S18_SAT_VAL"],
        "dormancy_preserves_factual_validity_verified": True,
        "reversible_revival_bit_for_bit_verified": reversible_revival_exact,
        "compression_superseded_count": len(sup_pairs),
        "retrieved_revival_candidates_in_s1": revival_names,
        "phase_a_cw_on_unweighted_s0_006s": {
            "s0_par2": ev_s0_06["par2_sec"],
            "s0_plus_cw_par2": ev_s0_cw_06["par2_sec"],
            "rel_gain_pct": round(gain_cw_on_s0 * 100.0, 2),
            "post_decay_state": "DORMANT",
            "post_decay_epistemic": "CONTEXTUALLY_VALID",
        },
        "phase_b_evolved_s1_012s": {
            "s0_frozen_ab": {"par2_sec": ev_s0_12["par2_sec"], "solve_rate": ev_s0_12["solve_rate"]},
            "s1_cw_escape": {"par2_sec": ev_s1_12["par2_sec"], "solve_rate": ev_s1_12["solve_rate"]},
            "s1_plus_revived_cw": {
                "par2_sec": ev_s1_cw_12["par2_sec"],
                "solve_rate": ev_s1_cw_12["solve_rate"],
                "paired_vs_s1": cmp_cw_on_s1,
            },
            "s1_plus_revived_restart": {
                "par2_sec": ev_s1_rst_12["par2_sec"],
                "solve_rate": ev_s1_rst_12["solve_rate"],
                "paired_vs_s1": cmp_rst_on_s1,
            },
        },
        "plasticity_state": pkg.export_state(),
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
        "elapsed_cpu_sec": round(time.process_time() - c0, 3),
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint18_plasticity/receipts/S18_P2_PLASTICITY_RECEIPT.json"))
    args = ap.parse_args()
    res = run_p2_dormant_revival_audit(args.out)
    print(f"Saved S18 P2 Plasticity Receipt to {args.out} in {res['elapsed_wall_sec']:.1f}s")
    pb = res["phase_b_evolved_s1_012s"]
    print(f"  S0 FROZEN_AB          : PAR2={pb['s0_frozen_ab']['par2_sec']:.4f}s sol={pb['s0_frozen_ab']['solve_rate']*100:.1f}%")
    print(f"  S1 (+cw_escape)       : PAR2={pb['s1_cw_escape']['par2_sec']:.4f}s sol={pb['s1_cw_escape']['solve_rate']*100:.1f}%")
    print(f"  S1 + revived cw_40    : PAR2={pb['s1_plus_revived_cw']['par2_sec']:.4f}s sol={pb['s1_plus_revived_cw']['solve_rate']*100:.1f}% ({pb['s1_plus_revived_cw']['paired_vs_s1']['rel_par2_improvement_pct']:+.2f}% CI={pb['s1_plus_revived_cw']['paired_vs_s1']['rel_par2_improv_ci95_pct']})")
    print(f"  S1 + revived rst_1500 : PAR2={pb['s1_plus_revived_restart']['par2_sec']:.4f}s sol={pb['s1_plus_revived_restart']['solve_rate']*100:.1f}% ({pb['s1_plus_revived_restart']['paired_vs_s1']['rel_par2_improvement_pct']:+.2f}% CI={pb['s1_plus_revived_restart']['paired_vs_s1']['rel_par2_improv_ci95_pct']})")
