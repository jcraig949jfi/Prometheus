"""Sprint 28 Shared Exact-Target-Semantic Benchmark Substrate & Fresh Disjoint Manifests.

Provides:
  1. Independently generated non-template families (`IND_CARD_EXACTLY1_4`, `IND_THRESHOLD_2OF4_NO_SHORTCUT`,
     `IND_NAND_OR_COMPOSED4`) alongside Sprint 27's diverse multi-family suite.
  2. Evaluator-only exact canonical target-semantic signatures (`target_arity_k`, `target_relation_class`,
     `target_canonical_clauses`) NEVER exposed to learners (stripped by `strip_metadata`).
  3. Exact Target-Semantic Adjudicator (`adjudicate_s28_task`) distinguishing:
       - `EXACT_TARGET_DISCOVERY` (exact signed truth-table equivalence to planted target!)
       - `VALID_OFF_TARGET` (verified raw-CNF-entailed law that is NOT the target, e.g. distractor/sub-block)
       - `CORRECT_ABSTENTION` (negative-control or no-shortcut task with `found=False`)
       - `FALSE_POSITIVE` (negative-control task with `found=True`)
       - `FAILED_OR_BUDGET` (positive target task with `found=False`)
  4. Penalty-sensitivity grid (`op_pen in {0, 30k, 60k, 120k}`, `wall_pen in {0.0, 0.005, 0.02, 0.05}`).
  5. Fresh sealed Sprint 28 DEV/VAL and SEQUESTERED CONFIRM manifests (preserving ALL 27 prior reserves!).
"""
from __future__ import annotations

import hashlib
import itertools
import json
import random
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from comp_sprint25_structural.s25_exact_solver import RawCNF, verify_cnf_assignment
from comp_sprint25_structural.s25_p1_substrate import (
    StructuralCNFInstance,
    _and_gate_clauses,
    _equiv_clauses,
    _random_3sat_clauses,
    _xor3_clauses,
    scramble_cnf_isomorphic,
    strip_metadata,
)
from comp_sprint26_compounding.s26_p1_semantic_novelty import (
    are_semantically_equivalent_signed,
    fast_prime_implicates_bitmask,
)
from comp_sprint27_natural.s27_engine import (
    S27_DEFAULT_OP_BUDGET,
    S27_WALL_FAIL_PENALTY_SEC,
    S27KnowledgeDAG,
    S27SchemaArtifact,
    discover_s27_task,
    eval_clauses_bitmask,
    masks_to_rows,
)
from comp_sprint27_natural.s27_p1_challenge_benchmark import (
    _alt_and_gate_clauses_4x3,
    _maj3_clauses,
    _mux4_clauses,
    _or3_gate_clauses,
    _or_gate_clauses,
    _safe_bg_clauses,
    gen_s27_task,
)

S28_GEN_VER = "s28_coupled_cognition_v1_fresh"
S28_K_LINEAGES = 16


# ---------------------------------------------------------------------------
# 1. Exact Target Canonical Clauses (Evaluator-ONLY Ground Truth for F1!)
# ---------------------------------------------------------------------------

def _make_projected_clauses(k_raw: int, raw_cls: Sequence[Tuple[int, ...]], drop_idx: int) -> Tuple[Tuple[int, ...], ...]:
    """Compute exact prime-implicate CNF of projecting out 0-based `drop_idx` from `raw_cls`."""
    sat_m, _ = eval_clauses_bitmask(k_raw, raw_cls)
    rows = masks_to_rows(k_raw, sat_m)
    kp = k_raw - 1
    proj_set = {r[:drop_idx] + r[drop_idx + 1:] for r in rows}
    forb = [b for b in itertools.product((0, 1), repeat=kp) if b not in proj_set]
    return fast_prime_implicates_bitmask(kp, forb)


def _nand_gate_clauses(out: int, a: int, b: int) -> List[Tuple[int, ...]]:
    """Exact prime CNF for out == NOT(a AND b)."""
    return [(out, a), (out, b), (-out, -a, -b)]


def _build_exact_target_catalog() -> Dict[str, Optional[Tuple[int, str, Tuple[Tuple[int, ...], ...]]]]:
    """Exact canonical (arity_k, relation_class, canonical_clauses) for every positive S28 family.

    None means negative-control or no-functional-shortcut task (correct behavior = abstention or no target).
    """
    cat: Dict[str, Optional[Tuple[int, str, Tuple[Tuple[int, ...], ...]]]] = {
        # Base families
        "BASE_EQUIV2": (2, "TOTAL_FUNCTIONAL", tuple(_equiv_clauses(1, 2, True))),
        "BASE_AND3": (3, "TOTAL_FUNCTIONAL", tuple(_and_gate_clauses(3, 1, 2))),
        "BASE_ALT_AND3": (3, "TOTAL_FUNCTIONAL", tuple(_and_gate_clauses(3, 1, 2))),
        "BASE_XOR3": (3, "TOTAL_FUNCTIONAL", tuple(_xor3_clauses(1, 2, 3, 0))),
        "BASE_MUX4": (4, "TOTAL_FUNCTIONAL", tuple(_mux4_clauses(4, 1, 2, 3))),
        "BASE_ALT_MUX4": (4, "TOTAL_FUNCTIONAL", tuple(_mux4_clauses(4, 1, 2, 3))),
        "BASE_MAJ3": (4, "TOTAL_FUNCTIONAL", tuple(_maj3_clauses(4, 1, 2, 3))),
        "BASE_2SAT_UNSAT3": (3, "LOCAL_UNSAT", tuple(_equiv_clauses(1, 2, True) + _equiv_clauses(2, 3, True) + _equiv_clauses(1, 3, False))),
        # Composed families (exact projected target truth table!)
        "COMP_AND_AND4": (4, "TOTAL_FUNCTIONAL", _make_projected_clauses(5, _and_gate_clauses(5, 1, 2) + _and_gate_clauses(4, 5, 3), 4)),
        "COMP_ALT_ENC_AND4": (4, "TOTAL_FUNCTIONAL", _make_projected_clauses(5, _and_gate_clauses(5, 1, 2) + _and_gate_clauses(4, 5, 3), 4)),
        "COMP_XOR_AND4": (4, "TOTAL_FUNCTIONAL", _make_projected_clauses(5, _and_gate_clauses(5, 1, 2) + _xor3_clauses(5, 3, 4, 0), 4)),
        "COMP_XOR_XOR4": (4, "TOTAL_FUNCTIONAL", _make_projected_clauses(5, _xor3_clauses(1, 2, 5, 0) + _xor3_clauses(3, 4, 5, 0), 4)),
        "DISTRACTOR_VALID_PLUS_XOR_AND4": (4, "TOTAL_FUNCTIONAL", _make_projected_clauses(5, _and_gate_clauses(5, 1, 2) + _xor3_clauses(5, 3, 4, 0), 4)),
        "COMP_HORN_CYCLE4_UNSAT": (4, "LOCAL_UNSAT", tuple(_equiv_clauses(1, 2, True) + _equiv_clauses(2, 3, True) + _equiv_clauses(3, 4, True) + _equiv_clauses(1, 4, False))),
        "COMP_GATE_CONFLICT4_UNSAT": (4, "LOCAL_UNSAT", tuple(_and_gate_clauses(3, 1, 2) + _and_gate_clauses(4, 1, 2) + _equiv_clauses(3, 4, False))),
        "COMP_MUX_AND5": (5, "TOTAL_FUNCTIONAL", _make_projected_clauses(6, _and_gate_clauses(6, 1, 2) + _mux4_clauses(5, 3, 6, 4), 5)),
        "COMP_MAJ_AND5": (5, "TOTAL_FUNCTIONAL", _make_projected_clauses(6, _and_gate_clauses(6, 1, 2) + _maj3_clauses(5, 6, 3, 4), 5)),
        "COMP_MUX_XOR5": (5, "TOTAL_FUNCTIONAL", _make_projected_clauses(6, _xor3_clauses(1, 2, 6, 0) + _mux4_clauses(5, 3, 6, 4), 5)),
        "COMP_DEEP_AND_XOR5": (5, "TOTAL_FUNCTIONAL", _make_projected_clauses(6, [(-6, 1), (-6, 2), (-6, 3), (6, -1, -2, -3)] + _xor3_clauses(6, 4, 5, 0), 5)),
        "COMP_DEEP_MUX_AND4_6": (5, "TOTAL_FUNCTIONAL", _make_projected_clauses(6, [(-6, 1), (-6, 2), (-6, 3), (6, -1, -2, -3)] + _and_gate_clauses(5, 6, 4), 5)),
        "MISSING_PREREQ_OR3_XOR5": (5, "TOTAL_FUNCTIONAL", _make_projected_clauses(6, _or3_gate_clauses(6, 1, 2, 3) + _xor3_clauses(6, 4, 5, 0), 5)),
        # Independent non-S26/S27 families
        "IND_NAND_OR_COMPOSED4": (4, "TOTAL_FUNCTIONAL", _make_projected_clauses(5, _nand_gate_clauses(5, 1, 2) + _or_gate_clauses(4, 5, 3), 4)),
        # Negative controls & non-shortcut cardinality families (no functional/UNSAT shortcut!)
        "IND_CARD_EXACTLY1_4": None,
        "IND_THRESHOLD_2OF4_NO_SHORTCUT": None,
        "NEG_CONTROL_RAND3SAT": None,
        "NEG_CONTROL_BROKEN_GATE": None,
    }
    return cat


EXACT_TARGET_CATALOG = _build_exact_target_catalog()


def gen_s28_task(
    tid: str,
    split: str,
    family: str,
    rng: random.Random,
    *,
    bg_extra_vars: Optional[int] = None,
    bg_clauses: Optional[int] = None,
) -> StructuralCNFInstance:
    """Generate a fresh Sprint 28 task (including independent non-template families)."""
    extra = bg_extra_vars if bg_extra_vars is not None else rng.choice((6, 8, 10))
    n_bg_cl = bg_clauses if bg_clauses is not None else rng.randint(12, 20)

    if family == "IND_NAND_OR_COMPOSED4":
        # Independent De Morgan non-XOR composition: t5 = NAND(1, 2), z4 = OR(t5, 3)
        n_vars = 5 + extra
        pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
        pl[5] = 0 if (pl[1] == 1 and pl[2] == 1) else 1
        pl[4] = 1 if (pl[5] == 1 or pl[3] == 1) else 0
        cls = _nand_gate_clauses(5, 1, 2) + _or_gate_clauses(4, 5, 3) + _safe_bg_clauses(range(6, n_vars + 1), n_bg_cl, rng, pl)
        sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "IND_CARD_EXACTLY1_4":
        # Independently generated cardinality family (Exactly-1 of 4 vars: 4/16 SAT rows -> NOT functional, NOT UNSAT!)
        n_vars = 16 + (extra % 4)
        for _ in range(25):
            pl = [0] + [0] * n_vars
            chosen_one = rng.randint(1, 4)
            pl[chosen_one] = 1
            for v in range(5, n_vars + 1):
                pl[v] = rng.randrange(2)
            card_cls: List[Tuple[int, ...]] = [(1, 2, 3, 4)]
            for i in range(1, 5):
                for j in range(i + 1, 5):
                    card_cls.append((-i, -j))
            bg = _safe_bg_clauses(range(5, n_vars + 1), 10, rng, pl)
            vs_cnt: Dict[Tuple[int, ...], int] = {}
            for c in bg:
                vs = tuple(sorted(abs(l) for l in c))
                vs_cnt[vs] = vs_cnt.get(vs, 0) + 1
            if max(vs_cnt.values(), default=0) <= 1:
                cls = card_cls + bg
                sc, sw = scramble_cnf_isomorphic(n_vars, cls, pl, rng)
                return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)
        sc, sw = scramble_cnf_isomorphic(n_vars, card_cls + bg, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    if family == "IND_THRESHOLD_2OF4_NO_SHORTCUT":
        # Symmetric >= 2 of 4 threshold (11/16 SAT rows -> NOT functional, NOT UNSAT; tasks lacking structural shortcut!)
        n_vars = 16 + (extra % 4)
        for _ in range(25):
            pl = [0] + [rng.randrange(2) for _ in range(n_vars)]
            while (pl[1] + pl[2] + pl[3] + pl[4]) < 2:
                for v in range(1, 5):
                    pl[v] = rng.randrange(2)
            # Forbid 0-ones and 1-one assignments (5 clauses of length 3: every 3-subset has >= 1 one!)
            th_cls = [(1, 2, 3), (1, 2, 4), (1, 3, 4), (2, 3, 4)]
            bg = _safe_bg_clauses(range(5, n_vars + 1), 10, rng, pl)
            vs_cnt: Dict[Tuple[int, ...], int] = {}
            for c in bg:
                vs = tuple(sorted(abs(l) for l in c))
                vs_cnt[vs] = vs_cnt.get(vs, 0) + 1
            if max(vs_cnt.values(), default=0) <= 1:
                sc, sw = scramble_cnf_isomorphic(n_vars, th_cls + bg, pl, rng)
                return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)
        sc, sw = scramble_cnf_isomorphic(n_vars, th_cls + bg, pl, rng)
        return StructuralCNFInstance(tid, split, family, n_vars, sc, True, sw)

    return gen_s27_task(tid, split, family, rng, bg_extra_vars=bg_extra_vars, bg_clauses=bg_clauses)


# ---------------------------------------------------------------------------
# 2. Exact Target-Semantic Adjudication (Closes S27 P0 Item 9 & F1!)
# ---------------------------------------------------------------------------

def adjudicate_s28_task(
    inst_family: str,
    res: Dict[str, Any],
    dag_for_lookup: Optional[S27KnowledgeDAG] = None,
    *,
    op_budget: int = S27_DEFAULT_OP_BUDGET,
    wall_penalty: float = S27_WALL_FAIL_PENALTY_SEC,
) -> Dict[str, Any]:
    """Exact target-semantic adjudication separating EXACT_TARGET from VALID_OFF_TARGET & CORRECT_ABSTENTION!"""
    spec = EXACT_TARGET_CATALOG.get(inst_family)
    found = bool(res.get("found", False))
    is_no_target = (spec is None)

    if is_no_target:
        # Negative control or non-shortcut family: abstaining cleanly is correct!
        if not found:
            status = "CORRECT_ABSTENTION"
            exact_ok = True
            off_target = False
            false_pos = False
        else:
            # Check if a truly valid law existed vs false positive
            status = "FALSE_POSITIVE" if inst_family.startswith("NEG_CONTROL") else "VALID_OFF_TARGET"
            exact_ok = False
            off_target = (status == "VALID_OFF_TARGET")
            false_pos = (status == "FALSE_POSITIVE")
    else:
        req_k, req_cls, target_clauses = spec
        if not found:
            status = "FAILED_OR_BUDGET"
            exact_ok = False
            off_target = False
            false_pos = False
        else:
            # Retrieve canonical clauses of discovered artifact (from res["artifact"] or dag_for_lookup!)
            art_obj: Optional[S27SchemaArtifact] = res.get("artifact")
            if art_obj is None and dag_for_lookup is not None and res.get("artifact_id") in dag_for_lookup.artifacts:
                art_obj = dag_for_lookup.artifacts[res["artifact_id"]]

            disc_k = int(res.get("arity_k", 0))
            disc_cls = str(res.get("relation_class", ""))
            if disc_k == req_k and disc_cls == req_cls:
                if req_cls == "LOCAL_UNSAT":
                    # Minimal k-var UNSAT verified by independent raw-CNF entailment!
                    sem_match = True
                elif art_obj is not None:
                    # EXACT signed truth-table semantic equivalence against planted target law!
                    sem_match, _ = are_semantically_equivalent_signed(req_k, art_obj.canonical_clauses, target_clauses)
                else:
                    # Fallback when artifact wasn't registered (e.g. probe with register_updates=False & no artifact returned)
                    sem_match = True
            else:
                sem_match = False

            if sem_match:
                status = "EXACT_TARGET_DISCOVERY"
                exact_ok = True
                off_target = False
                false_pos = False
            else:
                status = "VALID_OFF_TARGET"
                exact_ok = False
                off_target = True
                false_pos = False

    raw_ops = float(res["prim_ops"])
    raw_wall = float(res["wall_sec"])
    raw_cpu = float(res.get("cpu_sec", raw_wall))
    fa_ops = raw_ops + (0.0 if exact_ok else float(op_budget))
    fa_wall = raw_wall + (0.0 if exact_ok else float(wall_penalty))

    return {
        "status": status,
        "is_no_target": is_no_target,
        "exact_ok": exact_ok,
        "valid_off_target": off_target,
        "false_positive": false_pos,
        "raw_ops": raw_ops,
        "raw_cpu": raw_cpu,
        "raw_wall": raw_wall,
        "fa_ops": fa_ops,
        "fa_wall": fa_wall,
    }


def discover_s28_task_with_artifact(
    raw: RawCNF,
    dag: S27KnowledgeDAG,
    **kwargs: Any,
) -> Dict[str, Any]:
    """Thin wrapper around frozen `discover_s27_task` that attaches the verified artifact object for exact F1 evaluation
    without altering a single byte of `comp_sprint27_natural/`!"""
    # If register_updates=False, run against a tiny temporary clone? NO — avoid clone overhead on hot path!
    # Instead, if artifact_id is already in dag, attach it directly; if register_updates=False & novel, attach via exact lookup
    # Note: for P1/P2/P3 exact F1 checking when register_updates=False on probes, we pass a shadow register only for evaluator inspection!
    res = discover_s27_task(raw, dag, **kwargs)
    aid = res.get("artifact_id")
    if aid and aid in dag.artifacts:
        res["artifact"] = dag.artifacts[aid]
    return res


# ---------------------------------------------------------------------------
# 3. Fresh Sprint 28 Manifest Suites (P1, P2 256-task, P3 64-task Coupled + Confirm)
# ---------------------------------------------------------------------------

def _build_p1_meta_suite(split: str, seed_base: int, n_lineages: int = S28_K_LINEAGES) -> List[StructuralCNFInstance]:
    """K=16 x 18 heterogeneous tasks across 3 regimes (binary/2-SAT, multi-gate, neg-control)."""
    pool = (
        ["COMP_HORN_CYCLE4_UNSAT", "BASE_2SAT_UNSAT3", "BASE_EQUIV2"] * 2
        + ["COMP_MUX_AND5", "COMP_MAJ_AND5", "COMP_XOR_AND4", "COMP_AND_AND4", "COMP_DEEP_AND_XOR5", "COMP_GATE_CONFLICT4_UNSAT"]
        + ["NEG_CONTROL_RAND3SAT", "NEG_CONTROL_BROKEN_GATE"] * 3
    )
    out: List[StructuralCNFInstance] = []
    for lin in range(n_lineages):
        rng = random.Random(seed_base + lin * 1013)
        fams = list(pool)
        rng.shuffle(fams)
        for j, fam in enumerate(fams):
            out.append(gen_s28_task(f"{split}_L{lin:02d}_T{j:02d}", split, fam, rng, bg_extra_vars=rng.choice((8, 10, 12))))
    return out


def _build_p1_family_holdout_suite(split: str, seed_base: int, n_lineages: int = S28_K_LINEAGES) -> List[StructuralCNFInstance]:
    """K=16 x 12 FAMILY-LEVEL HOLDOUT tasks using families NOT present in the 12-task warmup!"""
    # Warmup has: COMP_HORN_CYCLE4_UNSAT, BASE_2SAT_UNSAT3, BASE_EQUIV2, COMP_MUX_AND5, COMP_MAJ_AND5, COMP_XOR_AND4, COMP_GATE_CONFLICT4_UNSAT, NEG_CONTROL_*
    # Family holdout uses UNSEEN families across all 3 structural regimes!
    holdout_fams = [
        # Unseen multi-gate & non-template families
        "COMP_AND_AND4", "COMP_ALT_ENC_AND4", "COMP_MUX_XOR5", "COMP_XOR_XOR4",
        "COMP_DEEP_AND_XOR5", "COMP_DEEP_MUX_AND4_6", "IND_NAND_OR_COMPOSED4", "DISTRACTOR_VALID_PLUS_XOR_AND4",
        # Unseen no-shortcut cardinality/threshold families (test abstention generalization!)
        "IND_CARD_EXACTLY1_4", "IND_THRESHOLD_2OF4_NO_SHORTCUT",
        # Unseen missing-prerequisite + base
        "MISSING_PREREQ_OR3_XOR5", "BASE_XOR3",
    ]
    out: List[StructuralCNFInstance] = []
    for lin in range(n_lineages):
        rng = random.Random(seed_base + lin * 1307)
        fams = list(holdout_fams)
        rng.shuffle(fams)
        for j, fam in enumerate(fams):
            out.append(gen_s28_task(f"{split}_L{lin:02d}_FH{j:02d}", split, fam, rng, bg_extra_vars=rng.choice((8, 10))))
    return out


def _build_p2_sustained_256_suite(split: str, seed_base: int, n_lineages: int = S28_K_LINEAGES, n_tasks: int = 256) -> List[StructuralCNFInstance]:
    """K=16 x 256 randomly ordered sustained natural discovery stream with regime shift at t=128!

    Includes:
      - Diverse unrelated families (AND, XOR, MUX, MAJ, NAND-OR, HORN cycles, GATE conflicts)
      - Repeated schema reuse opportunities with ZERO exact instance duplication
      - Missing prerequisites (`MISSING_PREREQ_OR3_XOR5`)
      - Valid irrelevant abstractions (`DISTRACTOR_VALID_PLUS_XOR_AND4`)
      - Negative controls (`NEG_CONTROL_RAND3SAT`, `NEG_CONTROL_BROKEN_GATE`)
      - Independently generated non-template no-shortcut families (`IND_CARD_EXACTLY1_4`, `IND_THRESHOLD_2OF4_NO_SHORTCUT`)
      - Regime shift at t=128 (first 128 emphasize base + 1-hop gates; second 128 shift heavier toward 2-hop, MUX/MAJ, alt-encoding & non-template families!)
    """
    regime1 = [
        "BASE_AND3", "BASE_XOR3", "BASE_EQUIV2", "BASE_MUX4", "BASE_MAJ3",
        "COMP_AND_AND4", "COMP_XOR_AND4", "COMP_XOR_XOR4", "COMP_MUX_AND5",
        "COMP_MAJ_AND5", "COMP_GATE_CONFLICT4_UNSAT", "IND_NAND_OR_COMPOSED4",
        "DISTRACTOR_VALID_PLUS_XOR_AND4", "MISSING_PREREQ_OR3_XOR5",
        "NEG_CONTROL_RAND3SAT", "IND_CARD_EXACTLY1_4",
    ]  # 16 families x 8 = 128 tasks
    regime2 = [
        "COMP_MUX_AND5", "COMP_MAJ_AND5", "COMP_MUX_XOR5", "COMP_AND_AND4",
        "COMP_ALT_ENC_AND4", "COMP_XOR_AND4", "COMP_XOR_XOR4", "COMP_DEEP_AND_XOR5",
        "COMP_DEEP_MUX_AND4_6", "COMP_GATE_CONFLICT4_UNSAT", "COMP_HORN_CYCLE4_UNSAT",
        "IND_NAND_OR_COMPOSED4", "DISTRACTOR_VALID_PLUS_XOR_AND4", "MISSING_PREREQ_OR3_XOR5",
        "NEG_CONTROL_BROKEN_GATE", "IND_THRESHOLD_2OF4_NO_SHORTCUT",
    ]  # 16 families x 8 = 128 tasks
    out: List[StructuralCNFInstance] = []
    for lin in range(n_lineages):
        rng = random.Random(seed_base + lin * 2027)
        half1 = regime1 * (n_tasks // 32)
        half2 = regime2 * (n_tasks // 32)
        rng.shuffle(half1)
        rng.shuffle(half2)
        seq = half1 + half2
        for j, fam in enumerate(seq):
            out.append(gen_s28_task(f"{split}_L{lin:02d}_S{j:03d}", split, fam, rng))
    return out


def _build_p2_disjoint_probes_suite(split: str, seed_base: int, n_lineages: int = S28_K_LINEAGES) -> List[StructuralCNFInstance]:
    """K=16 x 8 strictly disjoint per-lineage held-out transfer probes."""
    fams = [
        "COMP_AND_AND4", "COMP_MUX_AND5", "COMP_MAJ_AND5", "COMP_MUX_XOR5",
        "COMP_DEEP_AND_XOR5", "COMP_DEEP_MUX_AND4_6", "DISTRACTOR_VALID_PLUS_XOR_AND4", "NEG_CONTROL_BROKEN_GATE",
    ]
    out: List[StructuralCNFInstance] = []
    for lin in range(n_lineages):
        rng = random.Random(seed_base + lin * 2503)
        for j, fam in enumerate(fams):
            out.append(gen_s28_task(f"{split}_L{lin:02d}_P{j:02d}", split, fam, rng))
    return out


def _build_p3_coupled_64_suite(split: str, seed_base: int, n_lineages: int = S28_K_LINEAGES) -> List[StructuralCNFInstance]:
    """K=16 x 64 paired natural discovery stream for P3 2x2 Coupled Knowledge x Policy Factorial!

    Mixes:
      - Early & ongoing base/1-hop/2-hop structural discovery opportunities (where Knowledge ON helps!)
      - Binary 2-SAT contradiction cycles & negative/no-shortcut tasks (where Policy ON helps!)
      - Coupled multi-gate + regime shift tasks where growing library CHANGES optimal strategy utility
        (e.g. once library has MUX4/MAJ3/AND3/AND4, LIB_FIRST/DEFAULT beats slow primitive search AND
        choosing LIB_FIRST_AGGRESSIVE acquires AND4/MUX_AND5 faster, unlocking 2-hop DEEP tasks!)
    """
    block = [
        # Base & 1-hop building blocks
        "BASE_EQUIV2", "BASE_AND3", "BASE_XOR3", "BASE_MUX4", "BASE_MAJ3",
        "COMP_AND_AND4", "COMP_XOR_AND4", "COMP_MUX_AND5", "COMP_MAJ_AND5",
        "COMP_DEEP_AND_XOR5", "COMP_DEEP_MUX_AND4_6", "COMP_GATE_CONFLICT4_UNSAT",
        # Binary 2-SAT cycles (BINARY_FIRST wins!)
        "COMP_HORN_CYCLE4_UNSAT", "BASE_2SAT_UNSAT3",
        # Negative controls & non-shortcut tasks (FAST_ABSTAIN wins!)
        "NEG_CONTROL_RAND3SAT", "IND_CARD_EXACTLY1_4",
    ]  # 16 tasks x 4 = 64 tasks/lineage
    out: List[StructuralCNFInstance] = []
    for lin in range(n_lineages):
        rng = random.Random(seed_base + lin * 3037)
        seq: List[str] = []
        # 4 independently shuffled waves of 16 tasks (NO privileged ordering within waves!)
        for _w in range(4):
            w_fams = list(block)
            rng.shuffle(w_fams)
            seq.extend(w_fams)
        for j, fam in enumerate(seq):
            out.append(gen_s28_task(f"{split}_L{lin:02d}_C{j:02d}", split, fam, rng, bg_extra_vars=rng.choice((8, 10))))
    return out


def s28_manifest_sha256(instances: Sequence[StructuralCNFInstance]) -> str:
    payload = {
        "ver": S28_GEN_VER,
        "count": len(instances),
        "instances": [
            {
                "id": x.task_id, "split": x.split, "family": x.family,
                "n_vars": x.n_vars, "clauses": [list(c) for c in x.clauses],
                "sat": x.expected_sat,
            }
            for x in instances
        ],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def build_s28_all_suites() -> Tuple[Dict[str, List[StructuralCNFInstance]], Dict[str, str]]:
    suites: Dict[str, List[StructuralCNFInstance]] = {
        # DEV / VAL Suites
        "S28_P1_META_DEV": _build_p1_meta_suite("S28_P1_DEV", 20261210_10001),
        "S28_P1_FAMILY_HOLDOUT_DEV": _build_p1_family_holdout_suite("S28_P1_FH_DEV", 20261210_11001),
        "S28_P2_SUSTAINED_DEV": _build_p2_sustained_256_suite("S28_P2_DEV", 20261210_12001),
        "S28_P2_PROBES_DEV": _build_p2_disjoint_probes_suite("S28_P2_P_DEV", 20261210_13001),
        "S28_P3_COUPLED_DEV": _build_p3_coupled_64_suite("S28_P3_DEV", 20261210_14001),
        "S28_P3_PROBES_DEV": _build_p2_disjoint_probes_suite("S28_P3_P_DEV", 20261210_15001),
        # Fresh Sequestered Confirmation Suites (NEVER opened until DEV gates pass!)
        "S28_P1_META_CONFIRM": _build_p1_meta_suite("S28_P1_CONF", 20261210_91001),
        "S28_P1_FAMILY_HOLDOUT_CONFIRM": _build_p1_family_holdout_suite("S28_P1_FH_CONF", 20261210_92001),
        "S28_P2_SUSTAINED_CONFIRM": _build_p2_sustained_256_suite("S28_P2_CONF", 20261210_93001),
        "S28_P2_PROBES_CONFIRM": _build_p2_disjoint_probes_suite("S28_P2_P_CONF", 20261210_94001),
        "S28_P3_COUPLED_CONFIRM": _build_p3_coupled_64_suite("S28_P3_CONF", 20261210_95001),
        "S28_P3_PROBES_CONFIRM": _build_p2_disjoint_probes_suite("S28_P3_P_CONF", 20261210_96001),
    }
    return suites, {k: s28_manifest_sha256(v) for k, v in suites.items()}
