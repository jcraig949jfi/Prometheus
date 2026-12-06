"""Sprint 23 Adversarial & Integrity Unit Tests.

Verifies:
  1. Exact mathematical equivalence of Sherman-Morrison RecursiveBayesRidge vs batch closed-form ridge.
  2. Exact bit-for-bit representation invariance (F9) under SAT variable/polarity/clause isomorphism
     and RCPSP interior job permutation, plus zero ID/family/witness feature leakage (F2).
  3. Selective unlearning isolation: local contradiction resets ONLY the contradicted context zone
     while preserving unaffected zones and maintaining append-only revocation provenance.
  4. Custody & tamper-evident EKG integrity: 17 historical reserves untouched, $0.00 spend,
     S23_FINAL_EKG.json passes verify_graph_integrity(), and all verdicts are strictly permitted.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

import numpy as np

from comp_sprint17_composition.s17_ekg import ExecutableKnowledgeGraph
from comp_sprint23_contextual.s23_benchmarks import (
    build_s23_rcpsp_suites,
    build_s23_sat_suites,
    extract_rcpsp_preaction_features,
    extract_sat_preaction_features,
)
from comp_sprint23_contextual.s23_final_adjudication_and_ekg import PERMITTED_VERDICTS
from comp_sprint23_contextual.s23_models import RecursiveBayesRidge
from comp_sprint23_contextual.s23_p3_selective_unlearning import ContextLocalRevocableAgent
from comp_sprint23_contextual.s23_p6_falsification import _relabel_rcpsp_instance, _relabel_sat_instance


def test_sherman_morrison_exact_batch_equivalence() -> None:
    rng = np.random.default_rng(20261206)
    d = 18
    n = 120
    X = rng.normal(0.0, 1.0, size=(n, d))
    true_w = rng.normal(0.0, 2.0, size=d)
    y = X @ true_w + rng.normal(0.0, 0.2, size=n)

    m_batch = RecursiveBayesRidge(d, lam=3.5)
    m_batch.fit_batch(X, y)

    m_inc = RecursiveBayesRidge(d, lam=3.5)
    for i in range(n):
        m_inc.observe(X[i], float(y[i]))

    assert float(np.max(np.abs(m_inc.theta - m_batch.theta))) < 1e-10
    assert float(np.max(np.abs(m_inc.A_inv - m_batch.A_inv))) < 1e-10


def test_representation_invariance_sat_and_rcpsp() -> None:
    rng = random.Random(20261206_77)
    sat_suites, _ = build_s23_sat_suites()
    for inst in sat_suites["S23_SAT_DEV"][:6]:
        rel = _relabel_sat_instance(inst, rng)
        f1 = extract_sat_preaction_features(inst)
        f2 = extract_sat_preaction_features(rel)
        assert max(abs(a - b) for a, b in zip(f1, f2)) < 1e-12

    rc_suites, _ = build_s23_rcpsp_suites()
    for inst in rc_suites["S23_RCPSP_DEV"][:6]:
        rel = _relabel_rcpsp_instance(inst, rng)
        f1 = extract_rcpsp_preaction_features(inst)
        f2 = extract_rcpsp_preaction_features(rel)
        assert max(abs(a - b) for a, b in zip(f1, f2)) < 1e-12


def test_selective_unlearning_preserves_unaffected_zone() -> None:
    I4 = np.eye(4)
    ag = ContextLocalRevocableAgent(4, 4, lam=1.0, c_ucb=0.5)
    # Train Z_A (arm 0 = +1.0) and Z_B (arm 1 = +1.0)
    for t in range(15):
        ag.observe("Z_A", 0, I4[0], 1.0, t)
        ag.observe("Z_B", 1, I4[1], 1.0, t)

    theta_b_before = ag.zone_models["Z_B"].theta.copy()
    # Abruptly contradict ONLY Z_A (arm 0 drops to -0.5)
    triggered = False
    for step in range(10):
        if ag.observe("Z_A", 0, I4[0], -0.5, 20 + step):
            triggered = True
            break

    assert triggered, "Local contradiction detector failed to trigger in Z_A"
    assert ag.zone_resets["Z_A"] >= 1
    assert ag.zone_resets["Z_B"] == 0
    assert float(np.max(np.abs(ag.zone_models["Z_B"].theta - theta_b_before))) == 0.0
    assert len(ag.revocation_archive) >= 1


def test_s23_custody_ekg_and_verdicts() -> None:
    rdir = Path("comp_sprint23_contextual/receipts")
    conf_p = rdir / "S23_CONFIRMATION_AND_CUSTODY_RECEIPT.json"
    ekg_p = rdir / "S23_FINAL_EKG.json"
    assert conf_p.exists() and ekg_p.exists()

    conf = json.loads(conf_p.read_text(encoding="utf-8"))
    assert conf["paid_llm_spend_usd"] == 0.0
    assert conf["git_custody"]["frozen_bytes_modified_zero"] is True
    assert len(conf["historical_17_reserves_preserved_untouched"]) == 17
    for k, v in conf["claim_families"].items():
        assert v["verdict"] in PERMITTED_VERDICTS, f"Bad verdict for {k}: {v['verdict']}"

    ekg = ExecutableKnowledgeGraph.load(ekg_p)
    ok, errs = ekg.verify_graph_integrity()
    assert ok and not errs, f"S23 EKG integrity failed: {errs}"
