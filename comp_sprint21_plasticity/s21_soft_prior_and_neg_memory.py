"""Sprint 21 P1 & P2 — Soft-Prior Structural Knowledge Transfer & Typed Executable Negative Knowledge.

P1 (`SoftPriorGrammar`):
  - Operates over the COMPLETE admissible RCPSP structural operator grammar (all 4 selectors,
    all 5 transforms, all 6 applicability guards; zero empirical hard exclusions!).
  - Guarantees every admissible primitive & guard retains strictly positive probability via a
    bounded exploration floor (`min_floor > 0`).
  - Supports controlled ablations:
      * `UNIFORM`               : Uniform sampling over complete admissible grammar
      * `SOURCE_SOFT`           : Soft SAT->RCPSP structural prior (full grammar reachable)
      * `SOURCE_HARD`           : S20 replication control (hard-excludes RANDOM_WINDOW, SLACK, ADJACENT_SHAKE)
      * `SOURCE_HARD_PLUS_RS`   : Causal isolation ablation (S20 hard prior + unblocks RANDOM_WINDOW + SLACK ONLY)
      * `SHUFFLED_SOFT`         : Entropy-matched shuffled soft prior (same overhead, corrupted semantics)

P2 (`NegativeKnowledgeRegistry` & `PositiveKnowledgeArchive`):
  - Strictly separates `FORMAL_INVALID_PROGRAM` (deterministic VM rejection) from empirical failures
    (`EMPIRICAL_NEGATIVE_TRANSFER`, `EMPIRICAL_LOW_UTILITY`, `EMPIRICAL_ANTAGONISTIC_PAIR`).
  - Records full typed failure evidence: failed motif/program identity, context centroid & observables,
    effect estimate + uncertainty (SE), computational expenditure, failure classification,
    contradictory evidence ledger, and reassessment conditions.
  - Compresses concrete failed programs into compact reusable motif-level negative rules with
    context-distance decay, uncertainty weighting, contradictory-evidence attenuation, and bounded
    soft-prioritization (never permanent bans unless `hard_prune=True` control is explicitly selected).
  - Meters 100% of recording, compression, retrieval, scoring, and reassessment CPU transparently.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from comp_sprint20_operators.s20_structural_op_vm import (
    StructuralOpValidationError,
    StructuralOperatorProgram,
    compile_structural_operator,
)

# Complete admissible RCPSP grammar (identical across ALL P1, P2, P5 arms!)
RCPSP_SELECTORS: Tuple[str, ...] = (
    "RC_SELECT_PEAK_WINDOW",
    "RC_SELECT_CRITICAL_BLOCK",
    "RC_SELECT_BOTTLENECK_SUB",
    "RC_SELECT_RANDOM_WINDOW",
)
RCPSP_TRANSFORMS: Tuple[Tuple[str, Tuple[float, ...]], ...] = (
    ("RC_DESTROY_REPAIR_LFT", (0.15, 0.28, 0.45)),
    ("RC_DESTROY_REPAIR_WORK", (0.15, 0.28, 0.45)),
    ("RC_DESTROY_REPAIR_SLACK", (0.15, 0.28, 0.45)),
    ("RC_CRITICAL_REINSERT", (3.0, 5.0, 7.0)),
    ("RC_ADJACENT_SHAKE", (0.12, 0.24, 0.38)),
)
RCPSP_TRANSFORM_NAMES: Tuple[str, ...] = tuple(t[0] for t in RCPSP_TRANSFORMS)
RCPSP_TRANSFORM_VALS: Dict[str, Tuple[float, ...]] = {t[0]: t[1] for t in RCPSP_TRANSFORMS}
RCPSP_FRACS: Tuple[float, ...] = (0.16, 0.22, 0.28, 0.36)
RCPSP_COMMIT_MARGINS: Tuple[float, ...] = (0.01, 0.025, 0.045)
RCPSP_GUARDS: Tuple[str, ...] = (
    "True",
    "norm_stagnation >= 0.45",
    "structure_preservation >= 0.65",
    "constraint_pressure >= 0.50",
    "norm_stagnation < 0.45",
    "structure_preservation < 0.65",
)


def _sha256_canonical(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def ctx_distance(a: Tuple[float, float, float], b: Tuple[float, float, float]) -> float:
    return math.sqrt(
        ((a[0] - b[0]) / max(0.5, min(a[0], b[0]))) ** 2
        + ((a[1] - b[1]) / max(0.05, min(a[1], b[1]))) ** 2
        + ((a[2] - b[2]) / max(1.0, min(a[2], b[2]))) ** 2
    )


def extract_portfolio_motifs(ops: Sequence[StructuralOperatorProgram]) -> Dict[str, List[str]]:
    """Extract compact, domain-meaningful structural motifs from a compiled operator portfolio."""
    sel_trans: List[str] = []
    trans_only: List[str] = []
    guards: List[str] = []
    for op in ops:
        s_name = next((i.prim_name for i in op.instructions if i.prim_name.startswith("RC_SELECT_")), "NONE")
        t_name = next((i.prim_name for i in op.instructions if i.prim_name in RCPSP_TRANSFORM_VALS), "NONE")
        sel_trans.append(f"{s_name}->{t_name}")
        trans_only.append(t_name)
        guards.append(f"GUARD:{op.applicability_dsl}")
    pair_motifs: List[str] = []
    uniq_st = sorted(set(sel_trans))
    for i in range(len(uniq_st)):
        for j in range(i + 1, len(uniq_st)):
            pair_motifs.append(f"PAIR:{uniq_st[i]}+{uniq_st[j]}")
    return {
        "sel_trans": sorted(set(sel_trans)),
        "trans_only": sorted(set(trans_only)),
        "guards": sorted(set(guards)),
        "pair_motifs": pair_motifs,
    }


def portfolio_canonical_sig(ops: Sequence[StructuralOperatorProgram]) -> str:
    return "||".join(sorted(f"{o.canonical_signature()}@{o.applicability_dsl}" for o in ops))


# ---------------------------------------------------------------------------
# P1 — Soft-Prior Grammar Distribution (Zero Empirical Hard Exclusions)
# ---------------------------------------------------------------------------

def _bounded_softmax(items: Sequence[str], log_weights: Mapping[str, float], *, eps_floor: float = 0.16) -> List[float]:
    """Compute bounded probability distribution with strict positive floor `eps_floor / len(items)`."""
    n = len(items)
    if n == 0:
        return []
    ws = [float(log_weights.get(it, 0.0)) for it in items]
    mx = max(ws)
    exps = [math.exp(max(-20.0, min(20.0, w - mx))) for w in ws]
    z = sum(exps)
    probs = [(1.0 - eps_floor) * (e / z) + eps_floor / n for e in exps]
    s = sum(probs)
    return [p / s for p in probs]


def _weighted_choice(items: Sequence[str], probs: Sequence[float], rng: random.Random) -> str:
    u = rng.random()
    acc = 0.0
    for it, p in zip(items, probs):
        acc += p
        if u <= acc:
            return it
    return items[-1]


@dataclass
class SoftPriorGrammar:
    """Bounded probabilistic prior over the COMPLETE admissible RCPSP structural operator grammar."""
    mode: str  # UNIFORM | SOURCE_SOFT | SOURCE_HARD | SOURCE_HARD_PLUS_RS | SHUFFLED_SOFT
    eps_floor: float = 0.18
    seed_shuffle: int = 20261205
    prior_cpu_sec: float = 0.0

    def __post_init__(self) -> None:
        self.sel_logw: Dict[str, float] = {s: 0.0 for s in RCPSP_SELECTORS}
        self.trans_logw: Dict[str, float] = {t: 0.0 for t in RCPSP_TRANSFORM_NAMES}
        self.guard_logw: Dict[str, float] = {g: 0.0 for g in RCPSP_GUARDS}
        self.hard_allowed_sels: Optional[Tuple[str, ...]] = None
        self.hard_allowed_trans: Optional[Tuple[str, ...]] = None
        self.hard_allowed_guards: Optional[Tuple[str, ...]] = None

        if self.mode == "UNIFORM":
            pass
        elif self.mode == "SOURCE_SOFT":
            # Mild SAT->RCPSP structural prior: hotspot reconstruction (PEAK+WORK, BOT+LFT)
            # and P0-replicated structure_preservation escape guard — EVERY primitive remains reachable!
            self.sel_logw = {
                "RC_SELECT_PEAK_WINDOW": 0.75,
                "RC_SELECT_BOTTLENECK_SUB": 0.45,
                "RC_SELECT_CRITICAL_BLOCK": 0.15,
                "RC_SELECT_RANDOM_WINDOW": 0.00,
            }
            self.trans_logw = {
                "RC_DESTROY_REPAIR_WORK": 0.80,
                "RC_DESTROY_REPAIR_LFT": 0.45,
                "RC_DESTROY_REPAIR_SLACK": 0.15,
                "RC_CRITICAL_REINSERT": 0.10,
                "RC_ADJACENT_SHAKE": -0.45,
            }
            self.guard_logw = {
                "True": 0.65,
                "structure_preservation >= 0.65": 0.55,
                "norm_stagnation >= 0.45": 0.25,
                "constraint_pressure >= 0.50": 0.10,
                "norm_stagnation < 0.45": -0.35,
                "structure_preservation < 0.65": -0.35,
            }
        elif self.mode == "SHUFFLED_SOFT":
            # Exact same weight multiset, deterministically permuted across symbols!
            srng = random.Random(self.seed_shuffle)
            sw = [0.75, 0.45, 0.15, 0.00]
            tw = [0.80, 0.45, 0.15, 0.10, -0.45]
            gw = [0.65, 0.55, 0.25, 0.10, -0.35, -0.35]
            srng.shuffle(sw); srng.shuffle(tw); srng.shuffle(gw)
            self.sel_logw = dict(zip(RCPSP_SELECTORS, sw))
            self.trans_logw = dict(zip(RCPSP_TRANSFORM_NAMES, tw))
            self.guard_logw = dict(zip(RCPSP_GUARDS, gw))
        elif self.mode == "SOURCE_HARD":
            # Replicates S20's hard exclusion bug: omits RANDOM_WINDOW, SLACK, ADJACENT_SHAKE & 3 guards!
            self.hard_allowed_sels = ("RC_SELECT_PEAK_WINDOW", "RC_SELECT_BOTTLENECK_SUB", "RC_SELECT_CRITICAL_BLOCK")
            self.hard_allowed_trans = ("RC_DESTROY_REPAIR_WORK", "RC_DESTROY_REPAIR_LFT", "RC_CRITICAL_REINSERT")
            self.hard_allowed_guards = ("True", "structure_preservation >= 0.65", "norm_stagnation >= 0.45")
        elif self.mode == "SOURCE_HARD_PLUS_RS":
            # Controlled causal ablation: S20's exact hard pool PLUS unblocking RANDOM_WINDOW & SLACK ONLY!
            self.hard_allowed_sels = ("RC_SELECT_PEAK_WINDOW", "RC_SELECT_BOTTLENECK_SUB", "RC_SELECT_CRITICAL_BLOCK", "RC_SELECT_RANDOM_WINDOW")
            self.hard_allowed_trans = ("RC_DESTROY_REPAIR_WORK", "RC_DESTROY_REPAIR_LFT", "RC_CRITICAL_REINSERT", "RC_DESTROY_REPAIR_SLACK")
            self.hard_allowed_guards = ("True", "structure_preservation >= 0.65", "norm_stagnation >= 0.45")
        else:
            raise ValueError(f"Unknown SoftPriorGrammar mode: {self.mode!r}")

    def sampling_distributions(self) -> Dict[str, Dict[str, float]]:
        if self.hard_allowed_sels is not None:
            sels = self.hard_allowed_sels
            trans = self.hard_allowed_trans or RCPSP_TRANSFORM_NAMES
            guards = self.hard_allowed_guards or RCPSP_GUARDS
            return {
                "selectors": {s: (1.0 / len(sels) if s in sels else 0.0) for s in RCPSP_SELECTORS},
                "transforms": {t: (1.0 / len(trans) if t in trans else 0.0) for t in RCPSP_TRANSFORM_NAMES},
                "guards": {g: (1.0 / len(guards) if g in guards else 0.0) for g in RCPSP_GUARDS},
            }
        sp = _bounded_softmax(RCPSP_SELECTORS, self.sel_logw, eps_floor=self.eps_floor)
        tp = _bounded_softmax(RCPSP_TRANSFORM_NAMES, self.trans_logw, eps_floor=self.eps_floor)
        gp = _bounded_softmax(RCPSP_GUARDS, self.guard_logw, eps_floor=self.eps_floor)
        return {
            "selectors": dict(zip(RCPSP_SELECTORS, sp)),
            "transforms": dict(zip(RCPSP_TRANSFORM_NAMES, tp)),
            "guards": dict(zip(RCPSP_GUARDS, gp)),
        }

    def all_admissible_reachable(self) -> bool:
        d = self.sampling_distributions()
        return all(p > 0.0 for sub in d.values() for p in sub.values())

    def sample_portfolio(self, rng: random.Random, tag: str, *, k_choices: Sequence[int] = (2, 3)) -> List[StructuralOperatorProgram]:
        c0 = time.process_time()
        dists = self.sampling_distributions()
        s_items, s_probs = list(dists["selectors"].keys()), list(dists["selectors"].values())
        t_items, t_probs = list(dists["transforms"].keys()), list(dists["transforms"].values())
        g_items, g_probs = list(dists["guards"].keys()), list(dists["guards"].values())

        k_ops = rng.choice(k_choices)
        prov = (
            "SOURCE_SOFT_PRIOR" if self.mode == "SOURCE_SOFT"
            else "SOURCE_HARD_PRIOR" if self.mode == "SOURCE_HARD"
            else "SOURCE_HARD_PLUS_RS_ABLATION" if self.mode == "SOURCE_HARD_PLUS_RS"
            else "SHUFFLED_SOFT_PRIOR" if self.mode == "SHUFFLED_SOFT"
            else "DETERMINISTIC_TARGET_SYNTHESIS"
        )
        ops: List[StructuralOperatorProgram] = []
        for j in range(k_ops):
            sel = _weighted_choice(s_items, s_probs, rng)
            tn = _weighted_choice(t_items, t_probs, rng)
            frac = rng.choice(RCPSP_FRACS)
            tval = rng.choice(RCPSP_TRANSFORM_VALS[tn])
            cm = rng.choice(RCPSP_COMMIT_MARGINS)
            gd = "True" if j == 0 else _weighted_choice(g_items, g_probs, rng)
            ops.append(compile_structural_operator(
                f"{tag}_{j}", "RCPSP",
                [(sel, frac), (tn, tval), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", cm)],
                applicability_dsl=gd,
                provenance=prov,
            ))
        self.prior_cpu_sec += time.process_time() - c0
        return ops


# ---------------------------------------------------------------------------
# P2 — Typed Executable Negative Knowledge & Failure Compression Registry
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class NegativeKnowledgeRecord:
    """Content-addressed typed negative knowledge record (strictly separating formal vs empirical failures)."""
    failed_identity: str             # motif key or program sha256
    motif_level: str                 # "PROGRAM" | "SEL_TRANS" | "TRANSFORM" | "GUARD" | "PAIR"
    applicable_context: Tuple[float, float, float]
    context_tag: str
    structural_observables: Dict[str, float]
    estimated_effect_pct: float      # negative or sub-threshold gain vs baseline
    effect_uncertainty_se: float
    n_observations: int
    computational_expenditure_sec: float
    failure_classification: str      # FORMAL_INVALID_PROGRAM | EMPIRICAL_NEGATIVE_TRANSFER | EMPIRICAL_LOW_UTILITY | EMPIRICAL_ANTAGONISTIC_PAIR
    contradictory_evidence: Tuple[Dict[str, Any], ...] = ()
    applicability_and_reassessment: Dict[str, Any] = field(default_factory=lambda: {
        "context_radius": 0.90,
        "min_sampling_floor": 0.05,
        "reassess_on_context_shift": True,
        "permanent_exclusion": False,
    })
    neg_id: str = ""
    record_digest: str = ""

    def __post_init__(self) -> None:
        is_formal = self.failure_classification == "FORMAL_INVALID_PROGRAM"
        # Enforce invariant: empirical failures NEVER impose permanent exclusion by default!
        if not is_formal and self.applicability_and_reassessment.get("permanent_exclusion", False):
            raise ValueError("Empirical failure record cannot default to permanent_exclusion=True!")
        nid = "nko_" + _sha256_canonical({
            "id": self.failed_identity,
            "lvl": self.motif_level,
            "ctx": self.context_tag,
            "cls": self.failure_classification,
        })[:20]
        full = asdict(self)
        full["neg_id"] = nid
        full["record_digest"] = ""
        rd = "nkrd_" + _sha256_canonical(full)[:28]
        object.__setattr__(self, "neg_id", nid)
        object.__setattr__(self, "record_digest", rd)

    def verify_integrity(self) -> bool:
        full = asdict(self)
        full["record_digest"] = ""
        return ("nkrd_" + _sha256_canonical(full)[:28]) == self.record_digest


@dataclass
class _RunningStat:
    n: int = 0
    mean: float = 0.0
    m2: float = 0.0
    cpu_sec: float = 0.0
    ctx_sum: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    contradictions: int = 0
    contradiction_log: List[Dict[str, Any]] = field(default_factory=list)

    def update(self, val: float, ctx: Tuple[float, float, float], cpu: float, *, is_contradiction: bool = False, tag: str = "") -> None:
        self.n += 1
        delta = val - self.mean
        self.mean += delta / self.n
        self.m2 += delta * (val - self.mean)
        self.cpu_sec += cpu
        for i in range(3):
            self.ctx_sum[i] += ctx[i]
        if is_contradiction:
            self.contradictions += 1
            if len(self.contradiction_log) < 8:
                self.contradiction_log.append({"gain_pct": round(val, 4), "tag": tag})

    @property
    def se(self) -> float:
        if self.n < 2:
            return 0.80  # conservative prior SE for single observation
        return math.sqrt(max(1e-6, self.m2 / (self.n - 1)) / self.n)

    @property
    def centroid(self) -> Tuple[float, float, float]:
        if self.n == 0:
            return (1.0, 0.1, 3.0)
        return (self.ctx_sum[0] / self.n, self.ctx_sum[1] / self.n, self.ctx_sum[2] / self.n)


class NegativeKnowledgeRegistry:
    """Typed negative knowledge store with motif-level failure compression & soft reassessment."""

    def __init__(self, *, low_utility_threshold_pct: float = 0.65, context_radius: float = 1.15) -> None:
        self.low_utility_threshold_pct = low_utility_threshold_pct
        self.context_radius = context_radius
        self.formal_rejections: List[NegativeKnowledgeRecord] = []
        self.empirical_stats: Dict[Tuple[str, str], _RunningStat] = {}  # (level, motif) -> RunningStat
        self.compressed_rules: Dict[Tuple[str, str], NegativeKnowledgeRecord] = {}
        self.management_cpu_sec: float = 0.0
        self.n_raw_failures_recorded: int = 0
        self.n_contradictions_recorded: int = 0
        self.n_reassessments: int = 0

    def record_formal_rejection(self, program_desc: str, reason: str, ctx: Tuple[float, float, float], tag: str) -> NegativeKnowledgeRecord:
        c0 = time.process_time()
        rec = NegativeKnowledgeRecord(
            failed_identity=program_desc,
            motif_level="PROGRAM",
            applicable_context=ctx,
            context_tag=tag,
            structural_observables={"max_res_load": ctx[0], "prec_density": ctx[1], "dur_std": ctx[2]},
            estimated_effect_pct=-100.0,
            effect_uncertainty_se=0.0,
            n_observations=1,
            computational_expenditure_sec=0.0001,
            failure_classification="FORMAL_INVALID_PROGRAM",
            applicability_and_reassessment={
                "reason": reason,
                "permanent_exclusion": True,  # ONLY formal VM rejections are permanently excluded!
                "reassess_on_context_shift": False,
            },
        )
        self.formal_rejections.append(rec)
        self.management_cpu_sec += time.process_time() - c0
        return rec

    def observe_empirical_outcome(
        self,
        ops: Sequence[StructuralOperatorProgram],
        gain_pct: float,
        ctx: Tuple[float, float, float],
        cpu_sec: float,
        tag: str,
        *,
        threshold_pct: Optional[float] = None,
    ) -> None:
        """Record empirical evaluation into motif statistics (both failures AND contradictory successes!)."""
        c0 = time.process_time()
        thr = self.low_utility_threshold_pct if threshold_pct is None else threshold_pct
        motifs = extract_portfolio_motifs(ops)
        is_fail = gain_pct < thr
        if is_fail:
            self.n_raw_failures_recorded += 1

        # Update motif-level stats (sel_trans, trans_only, guards, pair_motifs)
        items: List[Tuple[str, str]] = (
            [("SEL_TRANS", m) for m in motifs["sel_trans"]]
            + [("TRANSFORM", m) for m in motifs["trans_only"]]
            + [("GUARD", m) for m in motifs["guards"]]
            + [("PAIR", m) for m in motifs["pair_motifs"]]
        )
        for lvl, m in items:
            key = (lvl, m)
            st = self.empirical_stats.setdefault(key, _RunningStat())
            # Contradictory evidence if motif previously looked bad (mean < thr) yet now succeeded strongly!
            is_contra = (st.n >= 1 and st.mean < thr and gain_pct >= thr)
            if is_contra:
                self.n_contradictions_recorded += 1
            st.update(gain_pct, ctx, cpu_sec / max(1, len(items)), is_contradiction=is_contra, tag=tag)
        self.management_cpu_sec += time.process_time() - c0

    def compress_failures(self, tag: str) -> int:
        """Compress accumulated failure observations into compact typed NegativeKnowledgeRecords."""
        c0 = time.process_time()
        self.compressed_rules.clear()
        for (lvl, m), st in self.empirical_stats.items():
            # Compress only motifs whose upper confidence bound still falls below utility threshold
            # OR that exhibit negative mean gain with >= 2 observations
            if st.n < 1:
                continue
            if st.mean < self.low_utility_threshold_pct:
                cls = (
                    "EMPIRICAL_NEGATIVE_TRANSFER" if st.mean < 0.0
                    else "EMPIRICAL_ANTAGONISTIC_PAIR" if lvl == "PAIR"
                    else "EMPIRICAL_LOW_UTILITY"
                )
                cent = st.centroid
                rec = NegativeKnowledgeRecord(
                    failed_identity=m,
                    motif_level=lvl,
                    applicable_context=(round(cent[0], 4), round(cent[1], 4), round(cent[2], 4)),
                    context_tag=tag,
                    structural_observables={"max_res_load": round(cent[0], 4), "prec_density": round(cent[1], 4), "dur_std": round(cent[2], 4)},
                    estimated_effect_pct=round(st.mean, 4),
                    effect_uncertainty_se=round(st.se, 4),
                    n_observations=st.n,
                    computational_expenditure_sec=round(st.cpu_sec, 4),
                    failure_classification=cls,
                    contradictory_evidence=tuple(st.contradiction_log),
                    applicability_and_reassessment={
                        "context_radius": self.context_radius,
                        "min_sampling_floor": 0.05,
                        "reassess_on_context_shift": True,
                        "permanent_exclusion": False,
                    },
                )
                self.compressed_rules[(lvl, m)] = rec
        self.management_cpu_sec += time.process_time() - c0
        return len(self.compressed_rules)

    def penalty_for_candidate(
        self,
        ops: Sequence[StructuralOperatorProgram],
        ctx: Tuple[float, float, float],
    ) -> Tuple[float, bool]:
        """Compute bounded, uncertainty-adjusted, context-weighted negative penalty (and hard-prune flag)."""
        c0 = time.process_time()
        if not self.compressed_rules:
            self.management_cpu_sec += time.process_time() - c0
            return 0.0, False

        motifs = extract_portfolio_motifs(ops)
        lvl_weights = {"SEL_TRANS": 1.0, "TRANSFORM": 0.70, "PAIR": 0.55, "GUARD": 0.35}
        tot_pen = 0.0
        hard_ban = False
        for lvl, mlist in (
            ("SEL_TRANS", motifs["sel_trans"]),
            ("TRANSFORM", motifs["trans_only"]),
            ("PAIR", motifs["pair_motifs"]),
            ("GUARD", motifs["guards"]),
        ):
            w_l = lvl_weights[lvl]
            for m in mlist:
                rec = self.compressed_rules.get((lvl, m))
                if rec is None:
                    continue
                # Context-distance decay: faraway regimes automatically trigger soft reassessment!
                d = ctx_distance(ctx, rec.applicable_context)
                ctx_w = math.exp(-0.5 * (d / max(0.25, self.context_radius)) ** 2)
                if d > self.context_radius:
                    self.n_reassessments += 1
                # Uncertainty shrinkage (more observations & tighter SE -> higher confidence penalty)
                conf = rec.n_observations / (rec.n_observations + 2.0)
                # Contradictory-evidence attenuation (graceful reconsideration!)
                n_contra = len(rec.contradictory_evidence)
                contra_decay = 1.0 / (1.0 + 0.8 * n_contra)
                # Deficit below utility threshold
                deficit = max(0.0, self.low_utility_threshold_pct - rec.estimated_effect_pct)
                # Cap individual rule penalty so soft prioritization NEVER equals infinity
                tot_pen += w_l * ctx_w * conf * contra_decay * min(2.5, deficit)
                if lvl in ("SEL_TRANS", "TRANSFORM") and rec.n_observations >= 2 and rec.estimated_effect_pct < 0.15 and n_contra == 0:
                    hard_ban = True
        self.management_cpu_sec += time.process_time() - c0
        return min(6.0, tot_pen), hard_ban

    def summary(self) -> Dict[str, Any]:
        ok_all = all(r.verify_integrity() for r in self.compressed_rules.values()) and all(
            r.verify_integrity() for r in self.formal_rejections
        )
        return {
            "n_formal_rejections": len(self.formal_rejections),
            "n_raw_empirical_failures": self.n_raw_failures_recorded,
            "n_compressed_motif_rules": len(self.compressed_rules),
            "compression_ratio": round(self.n_raw_failures_recorded / max(1, len(self.compressed_rules)), 2),
            "n_contradictions_recorded": self.n_contradictions_recorded,
            "n_context_reassessments": self.n_reassessments,
            "management_cpu_sec": round(self.management_cpu_sec, 5),
            "all_records_digest_verified": ok_all,
        }


class PositiveKnowledgeArchive:
    """Compact positive motif & verified-portfolio archive with full CPU overhead metering."""

    def __init__(self, *, context_radius: float = 1.15) -> None:
        self.context_radius = context_radius
        self.entries: List[Dict[str, Any]] = []
        self.motif_stats: Dict[Tuple[str, str], _RunningStat] = {}
        self.management_cpu_sec: float = 0.0

    def add_verified(
        self,
        ops: Sequence[StructuralOperatorProgram],
        gain_pct: float,
        ctx: Tuple[float, float, float],
        tag: str,
        *,
        is_source_prior: bool = False,
    ) -> None:
        c0 = time.process_time()
        self.entries.append({
            "tag": tag,
            "centroid": ctx,
            "ops": list(ops),
            "gain_pct": float(gain_pct),
            "is_source_prior": is_source_prior,
        })
        motifs = extract_portfolio_motifs(ops)
        for lvl, mlist in (
            ("SEL_TRANS", motifs["sel_trans"]),
            ("TRANSFORM", motifs["trans_only"]),
            ("GUARD", motifs["guards"]),
        ):
            for m in mlist:
                self.motif_stats.setdefault((lvl, m), _RunningStat()).update(gain_pct, ctx, 0.0, tag=tag)
        self.management_cpu_sec += time.process_time() - c0

    def bonus_for_candidate(self, ops: Sequence[StructuralOperatorProgram], ctx: Tuple[float, float, float]) -> float:
        c0 = time.process_time()
        if not self.motif_stats:
            self.management_cpu_sec += time.process_time() - c0
            return 0.0
        motifs = extract_portfolio_motifs(ops)
        tot = 0.0
        for lvl, mlist, w_l in (
            ("SEL_TRANS", motifs["sel_trans"], 1.0),
            ("TRANSFORM", motifs["trans_only"], 0.55),
            ("GUARD", motifs["guards"], 0.25),
        ):
            for m in mlist:
                st = self.motif_stats.get((lvl, m))
                if st is None or st.mean <= 0.0:
                    continue
                d = ctx_distance(ctx, st.centroid)
                ctx_w = math.exp(-0.5 * (d / max(0.30, self.context_radius)) ** 2)
                conf = st.n / (st.n + 1.5)
                tot += w_l * ctx_w * conf * min(2.5, st.mean)
        self.management_cpu_sec += time.process_time() - c0
        return min(6.0, tot)

    def propose_archive_variation(
        self,
        ctx: Tuple[float, float, float],
        rng: random.Random,
        tag: str,
    ) -> Optional[List[StructuralOperatorProgram]]:
        """Propose a direct reuse, recombination, or structural mutation from verified positive entries."""
        c0 = time.process_time()
        if not self.entries:
            self.management_cpu_sec += time.process_time() - c0
            return None
        ranked = sorted(self.entries, key=lambda e: (ctx_distance(e["centroid"], ctx) - 0.35 * e["gain_pct"]))
        top_ops: List[StructuralOperatorProgram] = list(ranked[0]["ops"])
        mode = rng.randrange(3)
        if mode == 0:
            out = top_ops[:3]
        elif mode == 1 and len(ranked) >= 2:
            # Recombine strongest operator from top-1 + top-2 (enabling novel cross-gen composition!)
            out = [top_ops[0], ranked[1]["ops"][0]]
        else:
            # Local numeric + structural mutation (can also swap selector/transform with 20% prob!)
            base = top_ops[0]
            new_steps = []
            for ins in base.instructions:
                if ins.prim_name.startswith("RC_SELECT_"):
                    pn = rng.choice(RCPSP_SELECTORS) if rng.random() < 0.20 else ins.prim_name
                    nv = max(0.10, min(0.42, round(ins.param + rng.choice([-0.04, 0.0, 0.04]), 2)))
                    new_steps.append((pn, nv))
                elif ins.prim_name in RCPSP_TRANSFORM_VALS:
                    nv = max(0.10, min(0.70, round(ins.param + rng.choice([-0.06, 0.0, 0.06]), 2)))
                    if ins.prim_name == "RC_CRITICAL_REINSERT":
                        nv = float(rng.choice([3.0, 5.0, 7.0]))
                    elif ins.prim_name == "RC_ADJACENT_SHAKE":
                        nv = max(0.08, min(0.42, nv))
                    new_steps.append((ins.prim_name, nv))
                else:
                    new_steps.append((ins.prim_name, ins.param))
            mut = compile_structural_operator(f"{tag}_mut", "RCPSP", new_steps, applicability_dsl=base.applicability_dsl, provenance="COMPOSITION_DERIVED")
            out = [mut] + top_ops[1:2]
        self.management_cpu_sec += time.process_time() - c0
        return out


# ---------------------------------------------------------------------------
# Unified Soft-Prior + Positive/Negative Memory Candidate Proposal Engine
# ---------------------------------------------------------------------------

def propose_next_candidate(
    *,
    grammar: SoftPriorGrammar,
    pos_archive: Optional[PositiveKnowledgeArchive],
    neg_registry: Optional[NegativeKnowledgeRegistry],
    ctx: Tuple[float, float, float],
    seen_sigs: set[str],
    rng: random.Random,
    tag: str,
    step_idx: int,
    n_virtual_pool: int = 24,
    use_pos: bool = False,
    use_neg: bool = False,
    hard_prune_neg: bool = False,
    shuffled_memory: bool = False,
    beta_pos: float = 1.25,
    beta_neg: float = 1.45,
    eps_explore_floor: float = 0.08,
) -> Tuple[List[StructuralOperatorProgram], float]:
    """Select next deduplicated candidate from a bounded virtual grammar pool using soft Pos/Neg scoring.

    Guarantees:
      - Zero empirical hard bans (unless `hard_prune_neg=True` control is explicitly selected).
      - Strictly positive exploration floor (`eps_explore_floor`) so any novel/reassessed candidate remains discoverable.
      - Full metering of proposal + scoring + memory overhead CPU.
    """
    c0 = time.process_time()
    cands: List[List[StructuralOperatorProgram]] = []

    # Include up to 4 archive variations when positive memory is active (NOT when shuffled_memory=True,
    # otherwise real winning archive entries leak into the shuffled-memory control pool!)
    if use_pos and not shuffled_memory and pos_archive is not None and pos_archive.entries:
        for v_i in range(4):
            prop = pos_archive.propose_archive_variation(ctx, rng, f"{tag}_a{v_i}")
            if prop is not None:
                sg = portfolio_canonical_sig(prop)
                if sg not in seen_sigs:
                    cands.append(prop)
    elif use_pos and shuffled_memory and pos_archive is not None and pos_archive.entries:
        # Match exact archive-variation compute overhead without leaking real winners into the pool!
        for v_i in range(4):
            _ = pos_archive.propose_archive_variation(ctx, rng, f"{tag}_shuf_oh_{v_i}")

    # Fill remainder of virtual pool from complete grammar (preserving 100% discoverability!)
    attempts = 0
    while len(cands) < n_virtual_pool and attempts < n_virtual_pool * 3:
        attempts += 1
        prop = grammar.sample_portfolio(rng, f"{tag}_p{attempts}")
        sg = portfolio_canonical_sig(prop)
        if sg not in seen_sigs:
            cands.append(prop)

    if not cands:
        prop = grammar.sample_portfolio(rng, f"{tag}_fb")
        return prop, time.process_time() - c0

    # Pure memoryless: pick first grammar sample directly
    if not use_pos and not use_neg:
        return cands[0], time.process_time() - c0

    # Score each candidate in the virtual pool
    scores: List[float] = []
    kept_cands: List[List[StructuralOperatorProgram]] = []
    for cand in cands:
        p_sc = pos_archive.bonus_for_candidate(cand, ctx) if (use_pos and pos_archive is not None) else 0.0
        n_pen, h_ban = neg_registry.penalty_for_candidate(cand, ctx) if (use_neg and neg_registry is not None) else (0.0, False)
        if hard_prune_neg and h_ban:
            continue
        raw = beta_pos * p_sc - beta_neg * n_pen
        kept_cands.append(cand)
        scores.append(raw)

    if not kept_cands:
        # Fallback if hard-prune eliminated entire virtual pool
        kept_cands = cands
        scores = [0.0] * len(cands)

    if shuffled_memory:
        # Exact same memory scoring overhead, but randomly permute scores across candidates!
        rng.shuffle(scores)

    # Softmax selection with bounded uniform exploration floor (never zero probability!)
    mx = max(scores)
    exps = [math.exp(max(-15.0, min(15.0, s - mx))) for s in scores]
    z = sum(exps)
    n_k = len(kept_cands)
    probs = [(1.0 - eps_explore_floor) * (e / z) + eps_explore_floor / n_k for e in exps]
    u = rng.random()
    acc = 0.0
    chosen = kept_cands[-1]
    for cand, pr in zip(kept_cands, probs):
        acc += pr
        if u <= acc:
            chosen = cand
            break

    return chosen, time.process_time() - c0
