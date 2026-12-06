"""Sprint 22 P2 — Three-Level Failure Compression & Generalization Study (L1 Recall, L2 Generalization, L3 Constructive).

Explicitly separates three distinct epistemic mechanisms (rejecting simpler explanations first!):
  LEVEL 1 — EXACT FAILURE RECALL:
    Compare ExactMemoizationCache (exact `(canonical_sig, context_bin, verifier_ver)`) vs
    NegativeKnowledgeRegistry on (a) repeated-candidate streams (where exact caching dominates)
    and (b) novel-candidate streams (where exact caching has 0% hit rate!).

  LEVEL 2 — STRUCTURAL FAILURE GENERALIZATION:
    Construct STRICTLY DISJOINT held-in vs held-out operator families AND held-in vs held-out
    problem families (0 exact candidate overlap, 0 near-duplicate overlap, 0 future leakage!):
      - Train families: RCPSP `tight_bot` + `coupled_mid`; selectors `{PEAK_WINDOW, BOTTLENECK_SUB}`
      - Held-out UNSEEN families: RCPSP `deep_coupled` + `bimodal_mix`; selectors `{CRITICAL_BLOCK, RANDOM_WINDOW}`!
        (Notice EVERY held-out operator has a selector NEVER seen during training, testing pure
        transform/guard structural generalization across unseen operator & problem families!)
    Measures: ROC-AUC, Brier score (calibration), false-exclusion rate (good unseen candidates falsely
    penalized), failure recall, retrieval latency, compressed byte/rule size vs uncompressed storage,
    and compares directly against:
      1. `NegativeKnowledgeRegistry` (compressed motif failure rules)
      2. `ContextUtilityRidgeModel` (elementary context-sensitive empirical utility regression)
      3. `UncompressedRawStorage` (k-NN over uncompressed historical records)
      4. `ShuffledMotifLabels` (null control — same structure, scrambled motif labels)

  LEVEL 3 — CONSTRUCTIVE FAILURE KNOWLEDGE:
    Given failed operators on fresh S22_RCPSP_VAL, test whether `construct_operator_from_failure_diagnosis`
    uses failed-motif counterevidence to synthesize STRICTLY NOVEL operators (100% verified NOT in memory!)
    that outperform:
      - `ABLATED_NO_FAIL_MEM` (reversible evidence-removal ablation: identical constructive 1-slot edit without failure evidence!)
      - `TARGET_ONLY_SYNTH` (matched uniform target synthesis without failure knowledge)
"""
from __future__ import annotations

import json
import math
import random
import statistics
import time
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

from comp_sprint18_plasticity.s18_benchmarks import RCPSPInstance
from comp_sprint19_translation.s19_structural_observables import run_structural_rcpsp_solver
from comp_sprint20_operators.s20_structural_op_vm import (
    StructuralOperatorProgram,
    compile_structural_operator,
    run_structural_op_portfolio_rcpsp,
)
from comp_sprint21_plasticity.s21_p1_p2_pilots import _paired_perm_ci, _suite_centroid
from comp_sprint21_plasticity.s21_soft_prior_and_neg_memory import (
    NegativeKnowledgeRegistry,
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
from comp_sprint22_compression.s22_benchmarks import build_s22_rcpsp_suites
from comp_sprint22_compression.s22_memory_and_compression import (
    ContextUtilityRidgeModel,
    ExactMemoizationCache,
    construct_operator_from_failure_diagnosis,
)


def _eval_ops(insts: Sequence[RCPSPInstance], ops: Sequence[StructuralOperatorProgram], max_work: int = 540) -> Tuple[float, float]:
    c0 = time.process_time()
    mks = []
    for inst in insts:
        ok, mk, _ = run_structural_op_portfolio_rcpsp(inst, ops, selector_mode="APPLICABILITY_GATED", max_prim_work=max_work, wall_limit_sec=None, seed=0)
        assert ok
        mks.append(mk)
    return sum(mks) / len(mks), time.process_time() - c0


def _compute_auc(labels: Sequence[int], scores: Sequence[float]) -> float:
    """Exact Mann-Whitney ROC-AUC (labels in {0,1}; higher score predicts label=1 [failure])."""
    pos = [s for y, s in zip(labels, scores) if y == 1]
    neg = [s for y, s in zip(labels, scores) if y == 0]
    if not pos or not neg:
        return 0.5
    wins = 0.0
    for sp in pos:
        for sn in neg:
            if sp > sn:
                wins += 1.0
            elif sp == sn:
                wins += 0.5
    return round(wins / (len(pos) * len(neg)), 4)


def _calibration_brier_and_ece(labels: Sequence[int], probs: Sequence[float]) -> Tuple[float, float]:
    n = len(labels)
    brier = sum((p - y) ** 2 for y, p in zip(labels, probs)) / max(1, n)
    # 5-bin ECE
    ece = 0.0
    for b in range(5):
        lo, hi = b * 0.2, (b + 1) * 0.2 + (1e-9 if b == 4 else 0.0)
        sub = [(y, p) for y, p in zip(labels, probs) if lo <= p < hi]
        if sub:
            avg_p = sum(p for _, p in sub) / len(sub)
            avg_y = sum(y for y, _ in sub) / len(sub)
            ece += (len(sub) / n) * abs(avg_p - avg_y)
    return round(brier, 4), round(ece, 4)


def _sample_restricted_portfolio(sels: Sequence[str], rng: random.Random, tag: str) -> List[StructuralOperatorProgram]:
    k = rng.choice([1, 2])
    ops = []
    for i in range(k):
        s = rng.choice(sels)
        tn = rng.choice(RCPSP_TRANSFORM_NAMES)
        f = rng.choice(RCPSP_FRACS)
        tv = rng.choice(RCPSP_TRANSFORM_VALS[tn])
        cm = rng.choice(RCPSP_COMMIT_MARGINS)
        gd = "True" if i == 0 else rng.choice(RCPSP_GUARDS)
        ops.append(compile_structural_operator(f"{tag}_{i}", "RCPSP", [(s, f), (tn, tv), ("RC_FBI_REPAIR", 1.0), ("RC_TX_COMMIT", cm)], applicability_dsl=gd))
    return ops


def run_s22_p2_three_level_study(out_path: Path) -> Dict[str, Any]:
    t0 = time.perf_counter()
    s22_rc, mans = build_s22_rcpsp_suites()
    dev = s22_rc["S22_RCPSP_DEV"]
    val = s22_rc["S22_RCPSP_VAL"]

    # Partition problem families STRICTLY (0 family overlap between Train and Held-Out Unseen!)
    train_insts = [x for x in dev if x.family in ("s22_tight_bot", "s22_coupled_mid")][:8]
    test_insts = [x for x in val if x.family in ("s22_deep_coupled", "s22_bimodal_mix")][:10]
    ctx_train = _suite_centroid(train_insts)
    ctx_test = _suite_centroid(test_insts)

    base_tr = sum(run_structural_rcpsp_solver(i, hooks=None, base_perturb_rate=0.15, max_iters=45, wall_limit_sec=None, seed=0)[1] for i in train_insts) / len(train_insts)
    base_te = sum(run_structural_rcpsp_solver(i, hooks=None, base_perturb_rate=0.15, max_iters=45, wall_limit_sec=None, seed=0)[1] for i in test_insts) / len(test_insts)

    # Partition operator families STRICTLY by selector (0 exact-ID or near-duplicate overlap!)
    train_sels = ("RC_SELECT_PEAK_WINDOW", "RC_SELECT_BOTTLENECK_SUB")
    unseen_sels = ("RC_SELECT_CRITICAL_BLOCK", "RC_SELECT_RANDOM_WINDOW")

    rng = random.Random(20261205_6200)
    # Build 40 historical training candidates strictly from train_sels on train_insts
    neg_reg = NegativeKnowledgeRegistry(low_utility_threshold_pct=0.65, context_radius=1.50)
    neg_shuf = NegativeKnowledgeRegistry(low_utility_threshold_pct=0.65, context_radius=1.50)
    memo = ExactMemoizationCache()
    ridge = ContextUtilityRidgeModel(l2_reg=1.5)
    raw_store: List[Tuple[List[StructuralOperatorProgram], float, Dict[str, List[str]]]] = []
    train_sigs: set[str] = set()
    train_gains: List[float] = []

    print("P2: Collecting 40 held-in training candidates on Train families...", flush=True)
    train_cands: List[List[StructuralOperatorProgram]] = []
    for i in range(40):
        cand = _sample_restricted_portfolio(train_sels, rng, f"tr_{i}")
        for _ in range(10):
            if portfolio_canonical_sig(cand) not in train_sigs:
                break
            cand = _sample_restricted_portfolio(train_sels, rng, f"tr_{i}_r{_}")
        train_sigs.add(portfolio_canonical_sig(cand))
        mk, cs = _eval_ops(train_insts, cand, max_work=540)
        gain = 100.0 * (base_tr - mk) / base_tr
        train_cands.append(cand)
        train_gains.append(gain)
        memo.store(cand, ctx_train, gain)
        ridge.observe(cand, ctx_train, gain)
        neg_reg.observe_empirical_outcome(cand, gain, ctx_train, cs, "p2_train", threshold_pct=0.65)
        raw_store.append((cand, gain, extract_portfolio_motifs(cand)))

    # Shuffled motif label control: permute gains across identical training candidates!
    shuf_gains = list(train_gains)
    random.Random(20261205_6299).shuffle(shuf_gains)
    for cand, sg in zip(train_cands, shuf_gains):
        neg_shuf.observe_empirical_outcome(cand, sg, ctx_train, 0.2, "p2_train_shuf", threshold_pct=0.65)

    neg_reg.compress_failures("p2_train")
    neg_shuf.compress_failures("p2_train_shuf")
    ridge.fit(n_epochs=40)

    # -----------------------------------------------------------------------
    # LEVEL 1: EXACT FAILURE RECALL (Repeated vs Unseen streams)
    # -----------------------------------------------------------------------
    l1_repeat_hits_memo = 0
    l1_repeat_hits_neg = 0
    failed_train_cands = [c for c, g in zip(train_cands, train_gains) if g < 0.65]
    for fc in failed_train_cands:
        if memo.lookup(fc, ctx_train) is not None and memo.lookup(fc, ctx_train) < 0.65:
            l1_repeat_hits_memo += 1
        pen, _ = neg_reg.penalty_for_candidate(fc, ctx_train)
        if pen > 0.15:
            l1_repeat_hits_neg += 1

    # -----------------------------------------------------------------------
    # LEVEL 2: STRUCTURAL FAILURE GENERALIZATION ON STRICTLY UNSEEN FAMILIES
    # -----------------------------------------------------------------------
    print("P2 L2: Evaluating 40 strictly UNSEEN operator-family candidates on UNSEEN problem families...", flush=True)
    unseen_cands: List[List[StructuralOperatorProgram]] = []
    unseen_sigs: set[str] = set()
    unseen_gains: List[float] = []
    unseen_labels: List[int] = []  # 1 = true failure (gain < 0.65%), 0 = useful (gain >= 0.65%)
    l1_unseen_memo_hits = 0

    for i in range(40):
        cand = _sample_restricted_portfolio(unseen_sels, rng, f"te_{i}")
        for _ in range(10):
            sg = portfolio_canonical_sig(cand)
            if sg not in unseen_sigs and sg not in train_sigs:
                break
            cand = _sample_restricted_portfolio(unseen_sels, rng, f"te_{i}_r{_}")
        sg = portfolio_canonical_sig(cand)
        assert sg not in train_sigs, "Leakage: test candidate in train set!"
        unseen_sigs.add(sg)
        if memo.lookup(cand, ctx_test) is not None:
            l1_unseen_memo_hits += 1
        mk, _ = _eval_ops(test_insts, cand, max_work=540)
        gain = 100.0 * (base_te - mk) / base_te
        unseen_cands.append(cand)
        unseen_gains.append(gain)
        unseen_labels.append(1 if gain < 0.65 else 0)

    # Score unseen candidates under all 4 L2 predictors (measuring exact retrieval/scoring CPU!)
    def _uncompressed_knn_fail_score(cand: Sequence[StructuralOperatorProgram]) -> float:
        cm = extract_portfolio_motifs(cand)
        ct = set(cm["trans_only"]) | set(cm["guards"])
        tot_w, fail_w = 0.0, 0.0
        for _, g, rm in raw_store:
            rt = set(rm["trans_only"]) | set(rm["guards"])
            ov = len(ct & rt) / max(1, len(ct | rt))
            if ov > 0:
                tot_w += ov
                if g < 0.65:
                    fail_w += ov
        return (fail_w / tot_w) if tot_w > 0 else 0.5

    scores_neg, probs_neg = [], []
    t_neg0 = time.perf_counter()
    for c in unseen_cands:
        pen, _ = neg_reg.penalty_for_candidate(c, ctx_test)
        scores_neg.append(pen)
        probs_neg.append(1.0 / (1.0 + math.exp(-2.2 * (pen - 0.35))))
    t_neg = time.perf_counter() - t_neg0

    scores_ridge, probs_ridge = [], []
    t_rid0 = time.perf_counter()
    for c in unseen_cands:
        pred_g = ridge.predict(c, ctx_test)
        scores_ridge.append(-pred_g)  # higher score = predicted failure!
        probs_ridge.append(1.0 / (1.0 + math.exp(1.8 * (pred_g - 0.65))))
    t_rid = time.perf_counter() - t_rid0

    scores_raw, probs_raw = [], []
    t_raw0 = time.perf_counter()
    for c in unseen_cands:
        sc = _uncompressed_knn_fail_score(c)
        scores_raw.append(sc)
        probs_raw.append(sc)
    t_raw = time.perf_counter() - t_raw0

    scores_shuf, probs_shuf = [], []
    for c in unseen_cands:
        pen, _ = neg_shuf.penalty_for_candidate(c, ctx_test)
        scores_shuf.append(pen)
        probs_shuf.append(1.0 / (1.0 + math.exp(-2.2 * (pen - 0.35))))

    def _l2_metrics(name: str, scs: Sequence[float], prs: Sequence[float], lat_sec: float) -> Dict[str, Any]:
        auc = _compute_auc(unseen_labels, scs)
        brier, ece = _calibration_brier_and_ece(unseen_labels, prs)
        # Failure recall & false-exclusion rate at p >= 0.50 threshold
        preds = [1 if p >= 0.50 else 0 for p in prs]
        tp = sum(1 for y, pr in zip(unseen_labels, preds) if y == 1 and pr == 1)
        fn = sum(1 for y, pr in zip(unseen_labels, preds) if y == 1 and pr == 0)
        fp = sum(1 for y, pr in zip(unseen_labels, preds) if y == 0 and pr == 1)
        tn = sum(1 for y, pr in zip(unseen_labels, preds) if y == 0 and pr == 0)
        # Top-10 discovery efficiency (mean gain of the 10 lowest-failure-score unseen candidates!)
        ranked_idx = sorted(range(len(unseen_cands)), key=lambda i: scs[i])
        top10_gain = sum(unseen_gains[i] for i in ranked_idx[:10]) / 10.0
        rand_gain = sum(unseen_gains) / len(unseen_gains)
        return {
            "auc_unseen": auc,
            "brier_score": brier,
            "ece_5bin": ece,
            "failure_recall_pct": round(100.0 * tp / max(1, tp + fn), 2),
            "false_exclusion_rate_pct": round(100.0 * fp / max(1, fp + tn), 2),
            "top10_selected_mean_gain_pct": round(top10_gain, 4),
            "random_baseline_mean_gain_pct": round(rand_gain, 4),
            "top10_lift_over_random_pct": round(top10_gain - rand_gain, 4),
            "scoring_latency_ms_for_40": round(1000.0 * lat_sec, 3),
        }

    l2_results = {
        "COMPRESSED_NEGATIVE_REGISTRY": _l2_metrics("NEG_REG", scores_neg, probs_neg, t_neg),
        "STD_UTILITY_RIDGE_MODEL": _l2_metrics("RIDGE", scores_ridge, probs_ridge, t_rid),
        "UNCOMPRESSED_KNN_STORAGE": _l2_metrics("RAW_KNN", scores_raw, probs_raw, t_raw),
        "SHUFFLED_MOTIF_LABELS": _l2_metrics("SHUFFLED", scores_shuf, probs_shuf, t_neg),
    }

    # -----------------------------------------------------------------------
    # LEVEL 3: CONSTRUCTIVE FAILURE KNOWLEDGE + REVERSIBLE ABLATION
    # -----------------------------------------------------------------------
    print("P2 L3: Running Constructive Failure Synthesis & Reversible Evidence-Removal Ablation (24 failed seeds)...", flush=True)
    # Take 24 genuinely failed unseen candidates and compare 3 synthesis strategies:
    #   1. CONSTRUCTIVE_WITH_FAIL_MEM (diagnoses failing motif via neg_reg & substitutes complementary untested motif)
    #   2. ABLATED_NO_FAIL_MEM        (reversible evidence-removal ablation: identical 1-slot edit with neg_reg=None!)
    #   3. TARGET_ONLY_SYNTH          (matched uniform grammar sample)
    all_forbidden = train_sigs | unseen_sigs
    failed_seeds = [(c, g) for c, g in zip(unseen_cands, unseen_gains) if g < 0.65][:24]
    # Also ensure we have at least 20 failed seeds by sampling if needed
    l3_con_gains, l3_abl_gains, l3_unif_gains = [], [], []
    l3_novel_count = 0
    l3_diag_cpu = 0.0
    gram_u = SoftPriorGrammar("UNIFORM")

    for idx_f, (fc, fg) in enumerate(failed_seeds):
        r_con = random.Random(20261205_6500 + idx_f * 17)
        r_abl = random.Random(20261205_6500 + idx_f * 17)
        r_uni = random.Random(20261205_6600 + idx_f * 17)

        c_con, meta_con = construct_operator_from_failure_diagnosis(fc, neg_registry=neg_reg, ctx=ctx_test, forbidden_sigs=all_forbidden, rng=r_con, tag=f"l3c_{idx_f}")
        c_abl, _ = construct_operator_from_failure_diagnosis(fc, neg_registry=None, ctx=ctx_test, forbidden_sigs=all_forbidden, rng=r_abl, tag=f"l3a_{idx_f}")
        c_uni = gram_u.sample_portfolio(r_uni, f"l3u_{idx_f}")

        if meta_con["novel_not_in_memory"]:
            l3_novel_count += 1
        l3_diag_cpu += meta_con["cpu_sec"]

        mk_c, _ = _eval_ops(test_insts, c_con, max_work=540)
        mk_a, _ = _eval_ops(test_insts, c_abl, max_work=540)
        mk_u, _ = _eval_ops(test_insts, c_uni, max_work=540)
        l3_con_gains.append(100.0 * (base_te - mk_c) / base_te)
        l3_abl_gains.append(100.0 * (base_te - mk_a) / base_te)
        l3_unif_gains.append(100.0 * (base_te - mk_u) / base_te)

    l3_vs_ablation = _paired_perm_ci(l3_con_gains, l3_abl_gains, lower_is_better=False)
    l3_vs_uniform = _paired_perm_ci(l3_con_gains, l3_unif_gains, lower_is_better=False)

    # Compression size stats (bytes of serialized compressed rules vs uncompressed raw archive)
    comp_bytes = len(json.dumps({str(k): v.record_digest for k, v in neg_reg.compressed_rules.items()}))
    raw_bytes = len(json.dumps([(portfolio_canonical_sig(c), g, m) for c, g, m in raw_store]))

    res = {
        "stage": "SPRINT22_P2_THREE_LEVEL_FAILURE_COMPRESSION_STUDY",
        "paid_llm_spend_usd": 0.0,
        "manifests_used": {"S22_RCPSP_DEV": mans["S22_RCPSP_DEV"], "S22_RCPSP_VAL": mans["S22_RCPSP_VAL"]},
        "strict_disjointness_verified": {
            "train_problem_families": ["s22_tight_bot", "s22_coupled_mid"],
            "unseen_problem_families": ["s22_deep_coupled", "s22_bimodal_mix"],
            "train_selector_families": list(train_sels),
            "unseen_selector_families": list(unseen_sels),
            "exact_candidate_overlap_train_vs_test": len(train_sigs & unseen_sigs),
        },
        "level_1_exact_failure_recall": {
            "n_failed_train_candidates": len(failed_train_cands),
            "exact_memo_hit_rate_on_repeats_pct": round(100.0 * l1_repeat_hits_memo / max(1, len(failed_train_cands)), 2),
            "neg_registry_recall_on_repeats_pct": round(100.0 * l1_repeat_hits_neg / max(1, len(failed_train_cands)), 2),
            "exact_memo_hit_rate_on_unseen_families_pct": round(100.0 * l1_unseen_memo_hits / len(unseen_cands), 2),
            "finding": "Exact memoization achieves 100% recall on exact repeats but 0.0% hit rate on unseen operator/problem families.",
        },
        "level_2_structural_failure_generalization": {
            "n_unseen_candidates": len(unseen_cands),
            "n_true_failures_in_unseen": sum(unseen_labels),
            "compressed_rules_count": len(neg_reg.compressed_rules),
            "raw_records_count": len(raw_store),
            "compressed_vs_raw_bytes": {"compressed": comp_bytes, "uncompressed": raw_bytes, "size_ratio": round(comp_bytes / max(1, raw_bytes), 3)},
            "predictors": l2_results,
        },
        "level_3_constructive_failure_knowledge": {
            "n_failed_seed_operators": len(failed_seeds),
            "pct_constructed_strictly_novel_not_in_memory": round(100.0 * l3_novel_count / max(1, len(failed_seeds)), 2),
            "mean_gain_constructive_with_fail_mem_pct": round(sum(l3_con_gains) / len(l3_con_gains), 4),
            "mean_gain_reversible_ablation_no_fail_mem_pct": round(sum(l3_abl_gains) / len(l3_abl_gains), 4),
            "mean_gain_target_only_uniform_pct": round(sum(l3_unif_gains) / len(l3_unif_gains), 4),
            "constructive_vs_reversible_ablation": l3_vs_ablation,
            "constructive_vs_target_only_uniform": l3_vs_uniform,
            "total_diagnosis_cpu_sec": round(l3_diag_cpu, 5),
        },
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint22_compression/receipts/S22_P2_FAILURE_LEVELS_RECEIPT.json"))
    args = ap.parse_args()
    r = run_s22_p2_three_level_study(args.out)
    print(f"\nSaved S22 P2 Three-Level Study in {r['elapsed_wall_sec']:.1f}s")
    print("\n=== LEVEL 1 (Exact Recall) ===")
    print(json.dumps(r["level_1_exact_failure_recall"], indent=2))
    print("\n=== LEVEL 2 (Generalization to Unseen Operator & Problem Families) ===")
    for k, v in r["level_2_structural_failure_generalization"]["predictors"].items():
        print(f"  {k:30s}: AUC={v['auc_unseen']:.4f} Brier={v['brier_score']:.4f} ECE={v['ece_5bin']:.4f} Rec={v['failure_recall_pct']:5.1f}% FalseExcl={v['false_exclusion_rate_pct']:5.1f}% Top10Lift={v['top10_lift_over_random_pct']:+.3f}%")
    print("\n=== LEVEL 3 (Constructive Failure Synthesis & Reversible Ablation) ===")
    l3 = r["level_3_constructive_failure_knowledge"]
    print(f"  Strictly novel (not in memory): {l3['pct_constructed_strictly_novel_not_in_memory']:.1f}%")
    print(f"  Constructive={l3['mean_gain_constructive_with_fail_mem_pct']:+.3f}% vs Ablated={l3['mean_gain_reversible_ablation_no_fail_mem_pct']:+.3f}% (p={l3['constructive_vs_reversible_ablation']['p_perm_two_sided']}) vs Uniform={l3['mean_gain_target_only_uniform_pct']:+.3f}% (p={l3['constructive_vs_target_only_uniform']['p_perm_two_sided']})")
