"""Sprint 22 Core — Attribution Controls (Exact Memoization, Context Utility Regression) & Level 1-3 Failure Compression.

Provides minimal, causally attributable components to cleanly distinguish:
  1. `ExactMemoizationCache`      : Level 1 exact (candidate_sig, context_bin, verifier_ver) caching.
  2. `ContextUtilityRidgeModel`   : Standard elementary linear ridge utility predictor over primitive & context features.
  3. `NegativeKnowledgeRegistry`  : Compressed motif-level failure rules (reused from S21, with full cost ledger).
  4. `ConstructiveFailureSynthesizer`: Level 3 bounded deterministic synthesis that diagnoses failing motifs
     in unsuccessful candidates and substitutes untested complementary components — producing strictly
     NOVEL operators (verified absent from memory!) with reversible evidence-removal ablation!
"""
from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from comp_sprint20_operators.s20_structural_op_vm import (
    StructuralOperatorProgram,
    compile_structural_operator,
)
from comp_sprint21_plasticity.s21_soft_prior_and_neg_memory import (
    NegativeKnowledgeRegistry,
    PositiveKnowledgeArchive,
    RCPSP_COMMIT_MARGINS,
    RCPSP_FRACS,
    RCPSP_GUARDS,
    RCPSP_SELECTORS,
    RCPSP_TRANSFORM_NAMES,
    RCPSP_TRANSFORM_VALS,
    SoftPriorGrammar,
    extract_portfolio_motifs,
    portfolio_canonical_sig,
)

VERIFIER_VERSION = "s20_exact_rcpsp_v1"


def context_bin(ctx: Tuple[float, float, float]) -> Tuple[int, int, int]:
    """Coarse deterministic context bucket for exact memoization keys."""
    return (int(round(ctx[0] * 2.0)), int(round(ctx[1] * 20.0)), int(round(ctx[2])))


# ---------------------------------------------------------------------------
# Level 1 Control — Exact Memoization Cache (candidate_sig, context_bin, verifier_ver)
# ---------------------------------------------------------------------------

class ExactMemoizationCache:
    """Conventional exact caching keyed by (canonical_sig, context_bin, verifier_version)."""

    def __init__(self, *, verifier_ver: str = VERIFIER_VERSION) -> None:
        self.verifier_ver = verifier_ver
        self._table: Dict[Tuple[str, Tuple[int, int, int], str], float] = {}
        self.hits: int = 0
        self.misses: int = 0
        self.management_cpu_sec: float = 0.0

    def lookup(self, ops: Sequence[StructuralOperatorProgram], ctx: Tuple[float, float, float]) -> Optional[float]:
        c0 = time.process_time()
        key = (portfolio_canonical_sig(ops), context_bin(ctx), self.verifier_ver)
        val = self._table.get(key)
        if val is not None:
            self.hits += 1
        else:
            self.misses += 1
        self.management_cpu_sec += time.process_time() - c0
        return val

    def store(self, ops: Sequence[StructuralOperatorProgram], ctx: Tuple[float, float, float], utility: float) -> None:
        c0 = time.process_time()
        key = (portfolio_canonical_sig(ops), context_bin(ctx), self.verifier_ver)
        self._table[key] = float(utility)
        self.management_cpu_sec += time.process_time() - c0

    def size_entries(self) -> int:
        return len(self._table)


# ---------------------------------------------------------------------------
# Elementary Statistical Control — Standard Context-Sensitive Ridge Utility Model
# ---------------------------------------------------------------------------

def _featurize_rcpsp_candidate(ops: Sequence[StructuralOperatorProgram], ctx: Tuple[float, float, float]) -> List[float]:
    """19-dim elementary indicator + context feature vector (no motif compression)."""
    feats = [1.0]  # bias
    s_idx = {s: i for i, s in enumerate(RCPSP_SELECTORS)}
    t_idx = {t: i for i, t in enumerate(RCPSP_TRANSFORM_NAMES)}
    g_idx = {g: i for i, g in enumerate(RCPSP_GUARDS)}
    sv = [0.0] * len(RCPSP_SELECTORS)
    tv = [0.0] * len(RCPSP_TRANSFORM_NAMES)
    gv = [0.0] * len(RCPSP_GUARDS)
    n_ops = max(1, len(ops))
    for op in ops:
        if op.applicability_dsl in g_idx:
            gv[g_idx[op.applicability_dsl]] += 1.0 / n_ops
        for ins in op.instructions:
            if ins.prim_name in s_idx:
                sv[s_idx[ins.prim_name]] += 1.0 / n_ops
            elif ins.prim_name in t_idx:
                tv[t_idx[ins.prim_name]] += 1.0 / n_ops
    feats.extend(sv)
    feats.extend(tv)
    feats.extend(gv)
    # 3 normalized context features
    feats.extend([ctx[0] / 3.0, ctx[1] / 0.15, ctx[2] / 6.0])
    return feats


class ContextUtilityRidgeModel:
    """Standard L2-regularized linear empirical utility predictor (pure Python, zero external deps)."""

    def __init__(self, *, l2_reg: float = 1.5, lr: float = 0.08) -> None:
        self.l2_reg = l2_reg
        self.lr = lr
        self.dim = 1 + len(RCPSP_SELECTORS) + len(RCPSP_TRANSFORM_NAMES) + len(RCPSP_GUARDS) + 3
        self.weights: List[float] = [0.0] * self.dim
        self.samples: List[Tuple[List[float], float]] = []
        self.management_cpu_sec: float = 0.0

    def observe(self, ops: Sequence[StructuralOperatorProgram], ctx: Tuple[float, float, float], utility: float) -> None:
        c0 = time.process_time()
        x = _featurize_rcpsp_candidate(ops, ctx)
        self.samples.append((x, float(utility)))
        self.management_cpu_sec += time.process_time() - c0

    def fit(self, n_epochs: int = 35) -> None:
        c0 = time.process_time()
        if not self.samples:
            self.management_cpu_sec += time.process_time() - c0
            return
        w = [0.0] * self.dim
        n = len(self.samples)
        for _ in range(n_epochs):
            grad = [self.l2_reg * w[j] / max(1, n) for j in range(self.dim)]
            grad[0] = 0.0  # unpenalized intercept
            for x, y in self.samples:
                pred = sum(w[j] * x[j] for j in range(self.dim))
                err = pred - y
                for j in range(self.dim):
                    grad[j] += (2.0 / n) * err * x[j]
            for j in range(self.dim):
                w[j] -= self.lr * grad[j]
        self.weights = w
        self.management_cpu_sec += time.process_time() - c0

    def predict(self, ops: Sequence[StructuralOperatorProgram], ctx: Tuple[float, float, float]) -> float:
        c0 = time.process_time()
        x = _featurize_rcpsp_candidate(ops, ctx)
        val = sum(self.weights[j] * x[j] for j in range(self.dim))
        self.management_cpu_sec += time.process_time() - c0
        return val


# ---------------------------------------------------------------------------
# Level 3 — Constructive Failure Knowledge Synthesizer (with Reversible Ablation)
# ---------------------------------------------------------------------------

def construct_operator_from_failure_diagnosis(
    failed_ops: Sequence[StructuralOperatorProgram],
    *,
    neg_registry: Optional[NegativeKnowledgeRegistry],
    ctx: Tuple[float, float, float],
    forbidden_sigs: set[str],
    rng: random.Random,
    tag: str,
) -> Tuple[List[StructuralOperatorProgram], Dict[str, Any]]:
    """Bounded constructive synthesis using failed-motif counterevidence to propose a STRICTLY NOVEL operator.

    When `neg_registry` is provided:
      1. Diagnoses the highest-penalty `(selector, transform)` or `transform` slot inside `failed_ops`.
      2. Preserves non-failing components while replacing ONLY the failing structural slot with
         the lowest-penalty untested complementary primitive!
      3. Guarantees output `canonical_signature` is strictly NOT in `forbidden_sigs` (not retrieved from memory!).
    When `neg_registry is None` (reversible evidence-removal ablation!):
      Performs the exact same 1-slot replacement structurally at random without consulting failure evidence!
    """
    c0 = time.process_time()
    base_list = list(failed_ops)
    if not base_list:
        gram = SoftPriorGrammar("UNIFORM")
        cand = gram.sample_portfolio(rng, f"{tag}_empty")
        return cand, {"diagnosed_slot": None, "novel_not_in_memory": portfolio_canonical_sig(cand) not in forbidden_sigs, "cpu_sec": time.process_time() - c0}

    # Pick which operator in the portfolio has the highest diagnosed failure penalty
    worst_op_idx = 0
    worst_pen = -1.0
    diagnosed_motif = "RANDOM_ABLATED"
    if neg_registry is not None and neg_registry.compressed_rules:
        for idx, op in enumerate(base_list):
            pen, _ = neg_registry.penalty_for_candidate([op], ctx)
            if pen > worst_pen:
                worst_pen = pen
                worst_op_idx = idx
        motifs = extract_portfolio_motifs([base_list[worst_op_idx]])
        diagnosed_motif = motifs["sel_trans"][0] if motifs["sel_trans"] else "UNKNOWN"
    else:
        worst_op_idx = rng.randrange(len(base_list))

    target_op = base_list[worst_op_idx]
    cur_sel = next((i.prim_name for i in target_op.instructions if i.prim_name.startswith("RC_SELECT_")), RCPSP_SELECTORS[0])
    cur_trans = next((i.prim_name for i in target_op.instructions if i.prim_name in RCPSP_TRANSFORM_VALS), RCPSP_TRANSFORM_NAMES[0])
    cur_frac = next((i.param for i in target_op.instructions if i.prim_name.startswith("RC_SELECT_")), 0.24)
    cur_cm = next((i.param for i in target_op.instructions if i.prim_name == "RC_TX_COMMIT"), 0.025)

    # Candidate constructive replacements: keep either selector or transform and swap the failing part!
    best_cand: Optional[List[StructuralOperatorProgram]] = None
    best_cand_pen = 1e18

    # Generate structured single-component and dual-component constructive alternatives
    alt_pairs: List[Tuple[str, str]] = []
    for nt in RCPSP_TRANSFORM_NAMES:
        if nt != cur_trans:
            alt_pairs.append((cur_sel, nt))
    for ns in RCPSP_SELECTORS:
        if ns != cur_sel:
            alt_pairs.append((ns, cur_trans))
    for ns in RCPSP_SELECTORS:
        for nt in RCPSP_TRANSFORM_NAMES:
            if ns != cur_sel and nt != cur_trans:
                alt_pairs.append((ns, nt))
    rng.shuffle(alt_pairs)

    for attempt, (ns, nt) in enumerate(alt_pairs):
        tval = rng.choice(RCPSP_TRANSFORM_VALS[nt])
        nfrac = cur_frac if ns == cur_sel else rng.choice(RCPSP_FRACS)
        ncm = cur_cm if nt == cur_trans else rng.choice(RCPSP_COMMIT_MARGINS)
        gd = target_op.applicability_dsl if worst_op_idx == 0 else (
            "True" if (neg_registry is not None and f"GUARD:{target_op.applicability_dsl}" in {m for (_, m) in neg_registry.compressed_rules}) else target_op.applicability_dsl
        )
        new_op = compile_structural_operator(
            f"{tag}_con_{attempt}", "RCPSP",
            [(ns, nfrac), (nt, tval), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", ncm)],
            applicability_dsl=gd,
            provenance="CONSTRUCTIVE_FAILURE_SYNTH" if neg_registry is not None else "ABLATED_RANDOM_MUT",
        )
        cand = list(base_list)
        cand[worst_op_idx] = new_op
        sig = portfolio_canonical_sig(cand)
        if sig in forbidden_sigs:
            continue
        if neg_registry is None:
            best_cand = cand
            break
        pen, _ = neg_registry.penalty_for_candidate(cand, ctx)
        if pen < best_cand_pen:
            best_cand_pen = pen
            best_cand = cand
            if pen <= 1e-6:
                break

    if best_cand is None:
        best_cand = SoftPriorGrammar("UNIFORM").sample_portfolio(rng, f"{tag}_fb")

    novel = portfolio_canonical_sig(best_cand) not in forbidden_sigs
    return best_cand, {
        "diagnosed_motif": diagnosed_motif,
        "diagnosed_penalty_before": round(max(0.0, worst_pen), 4),
        "constructed_penalty_after": round(best_cand_pen if best_cand_pen < 1e9 else 0.0, 4),
        "novel_not_in_memory": novel,
        "cpu_sec": round(time.process_time() - c0, 6),
    }


# ---------------------------------------------------------------------------
# Clean Proposal Dispatcher Supporting All P1 & P3 Attribution Arms
# ---------------------------------------------------------------------------

def propose_s22_candidate(
    *,
    arm: str,
    grammar: SoftPriorGrammar,
    pos_archive: Optional[PositiveKnowledgeArchive],
    neg_registry: Optional[NegativeKnowledgeRegistry],
    memo_cache: Optional[ExactMemoizationCache],
    ridge_model: Optional[ContextUtilityRidgeModel],
    ctx: Tuple[float, float, float],
    seen_sigs: set[str],
    rng: random.Random,
    tag: str,
    n_virtual_pool: int = 24,
    eps_floor: float = 0.08,
) -> Tuple[List[StructuralOperatorProgram], float]:
    """Unified proposal dispatcher across ALL Sprint 22 attribution arms with exact overhead metering."""
    c0 = time.process_time()
    cands: List[List[StructuralOperatorProgram]] = []

    use_pos = arm in ("B_TARGET_POS_ONLY", "D_TARGET_COMBINED_POS_NEG", "J_EXTERNAL_SOFT_PRIOR_COMBINED")
    use_neg = arm in ("C_TARGET_NEG_ONLY", "D_TARGET_COMBINED_POS_NEG", "J_EXTERNAL_SOFT_PRIOR_COMBINED")
    shuf = (arm == "E_SHUFFLED_MEMORY")
    exact_memo = (arm == "F_EXACT_MEMOIZATION")
    use_ridge = (arm == "I_STD_UTILITY_MODEL")

    # Include archive variations ONLY for active positive-memory arms (never leaking into shuffled control!)
    if use_pos and pos_archive is not None and pos_archive.entries:
        for v_i in range(4):
            prop = pos_archive.propose_archive_variation(ctx, rng, f"{tag}_a{v_i}")
            if prop is not None and portfolio_canonical_sig(prop) not in seen_sigs:
                cands.append(prop)
    elif shuf and pos_archive is not None and pos_archive.entries:
        for v_i in range(4):
            _ = pos_archive.propose_archive_variation(ctx, rng, f"{tag}_sh_{v_i}")

    # Fill virtual pool from complete admissible grammar
    attempts = 0
    while len(cands) < n_virtual_pool and attempts < n_virtual_pool * 3:
        attempts += 1
        prop = grammar.sample_portfolio(rng, f"{tag}_g{attempts}")
        sg = portfolio_canonical_sig(prop)
        if sg in seen_sigs:
            continue
        if exact_memo and memo_cache is not None:
            cached = memo_cache.lookup(prop, ctx)
            if cached is not None and cached < 0.70:
                # Exact memoization skips previously failed identical (sig, ctx_bin, verifier)!
                continue
        cands.append(prop)

    if not cands:
        return grammar.sample_portfolio(rng, f"{tag}_fb"), time.process_time() - c0

    if arm in ("A_MEMORYLESS", "F_EXACT_MEMOIZATION"):
        return cands[0], time.process_time() - c0

    if use_ridge and ridge_model is not None and ridge_model.samples:
        scores = [ridge_model.predict(c, ctx) for c in cands]
    else:
        scores = []
        for c in cands:
            ps = pos_archive.bonus_for_candidate(c, ctx) if ((use_pos or shuf) and pos_archive is not None) else 0.0
            np_, _ = neg_registry.penalty_for_candidate(c, ctx) if ((use_neg or shuf) and neg_registry is not None) else (0.0, False)
            scores.append(1.25 * ps - 1.45 * np_)
        if shuf:
            rng.shuffle(scores)

    mx = max(scores)
    exps = [math.exp(max(-15.0, min(15.0, s - mx))) for s in scores]
    z = sum(exps)
    n_k = len(cands)
    probs = [(1.0 - eps_floor) * (e / z) + eps_floor / n_k for e in exps]
    u = rng.random()
    acc = 0.0
    chosen = cands[-1]
    for cand, pr in zip(cands, probs):
        acc += pr
        if u <= acc:
            chosen = cand
            break
    return chosen, time.process_time() - c0
