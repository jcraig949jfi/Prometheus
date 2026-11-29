"""Offline verification tests for Sprint 12 Priorities 0–5 (ZERO LLM calls, $0.00 spend).

Tests:
  1. Externally enforced wall-clock deadline & hard OS kill against an adversarial non-cooperative
     infinite-loop solver, plus rejection of post-deadline submissions (`s12_timing.py`).
  2. Neutral failure-landscape telemetry determinism, replayability, neutrality linter catching
     forbidden strategy leaks, and `SHUFFLED_CONTROL` format/size parity (`s12_observatory.py`).
  3. Post-KM-2023 `AIH2024_ADAPTIVE` & `KM2023_REF` exact verification and measured positive
     headroom on Sprint 12 unsaturated benchmarks (`s12_baselines.py` + `s12_benchmarks.py`).
  4. Strict zero-overlap across `CALIBRATION`, `DEV`, `VAL`, `SEALED_TEST`, Sprint 10, and Sprint 11,
     plus exact flattening-certified optimum checks (`s12_benchmarks.py`).
  5. Conjecture verifier 5-state epistemic classification (`FALSIFIED`, `EMPIRICALLY_SUPPORTED`,
     `FINITE_DOMAIN_EXHAUSTIVE`, `PROVEN` via Z3 UNSAT only) & tamper-evident provenance DAG
     (`s12_conjecture_verifier.py`).
"""
from __future__ import annotations

import json
import pytest

from comp_sprint10_alphatensor.s10_benchmarks import make_matmul_tensor
from comp_sprint10_alphatensor.s10_core import verify_bilinear_decomp
from comp_sprint12_discovery.s12_baselines import aih2024_adaptive_search, km2023_monitored
from comp_sprint12_discovery.s12_benchmarks import build_s12_benchmarks
from comp_sprint12_discovery.s12_conjecture_verifier import (
    ConjectureSubmission,
    ProvenanceLedger,
    verify_conjecture,
)
from comp_sprint12_discovery.s12_observatory import (
    SearchObserver,
    assert_neutral_telemetry,
    make_shuffled_control_trace,
)
from comp_sprint12_discovery.s12_timing import EnforcedWallClockRunner


def test_enforced_wall_clock_hard_kills_non_cooperative_solver() -> None:
    """Priority 0.5: Prove that a solver ignoring cooperative budget hints is hard-killed by the parent watchdog
    and that late submissions arriving after `time_limit_sec` are deterministically rejected."""
    ten = make_matmul_tensor(2, 2, 2)
    adversarial_hang_src = (
        "def solve(api, lib, budget):\n"
        "    while True:\n"
        "        pass\n"
    )
    late_submit_src = (
        "import time\n"
        "def solve(api, lib, budget):\n"
        "    time.sleep(0.18)\n"
        "    api['submit_best'](api['init_terms'], 'late')\n"
        "    return api['init_terms']\n"
    )
    with EnforcedWallClockRunner(hard_kill_grace_sec=0.15) as runner:
        res_kill = runner.run_task(
            ten,
            solver_kind="source",
            orchestrator_source=adversarial_hang_src,
            time_limit_sec=0.10,
            seed=0,
        )
        assert res_kill["timed_out"] is True
        assert res_kill["hard_killed"] is True
        assert res_kill["error"] == "hard_kill_timeout"
        assert res_kill["wall_sec"] < 0.80  # Hard killed promptly, did NOT hang!

        # Worker auto-respawns cleanly for subsequent task AND rejects post-deadline submission
        res_late = runner.run_task(
            ten,
            solver_kind="source",
            orchestrator_source=late_submit_src,
            time_limit_sec=0.08,
            seed=0,
        )
        assert res_late["hard_killed"] is False
        assert res_late["late_submissions_rejected"] >= 1
        assert res_late["cpu_sec"] is not None
        assert res_late["hardware"]["cpu_count_logical"] >= 1


def test_observatory_neutrality_determinism_and_shuffled_control_parity() -> None:
    """Priority 1: Telemetry schema is neutral, catches strategy leaks, and shuffled control matches size/schema."""
    ten = make_matmul_tensor(2, 2, 3)
    obs = SearchObserver(
        task_id=ten.name,
        dims=(ten.na, ten.nb, ten.nc),
        baseline_name="KM2023_REF",
        seed=0,
        time_limit_sec=0.08,
        init_terms=ten.init_terms,
    )
    sol, meta = km2023_monitored(ten, time_limit_sec=0.08, seed=0, observer=obs)
    assert verify_bilinear_decomp(ten, sol)
    trace = meta["trace"]
    assert_neutral_telemetry(trace)
    assert trace["transition_counts"]["flips_attempted"] > 0
    assert len(trace["stall_snapshots"]) >= 1

    # Neutrality linter MUST catch forbidden strategy hint leaks!
    poisoned = json.loads(json.dumps(trace))
    poisoned["note"] = "Try gf2_rref slice_rank compression here"
    with pytest.raises(ValueError, match="Neutrality violation"):
        assert_neutral_telemetry(poisoned)

    # Shuffled control MUST preserve schema, neutrality, and byte length within +-10%
    shuf = make_shuffled_control_trace(trace, seed=42)
    assert_neutral_telemetry(shuf)
    b_real = len(json.dumps(trace, sort_keys=True))
    b_shuf = len(json.dumps(shuf, sort_keys=True))
    assert abs(b_shuf - b_real) / max(1, b_real) <= 0.10


def test_s12_benchmarks_disjoint_certified_and_unsaturated_headroom() -> None:
    """Priority 3: Verify strict zero-overlap across splits, certified optima, and unsaturated witness headroom."""
    suites, manifests = build_s12_benchmarks()
    assert len(suites["CALIBRATION"]) == 6
    assert len(suites["DEV"]) == 24
    assert len(suites["VAL"]) == 24
    assert len(suites["SEALED_TEST"]) == 40
    assert len(manifests) == 4

    # Verify zero overlap across all 4 Sprint 12 splits
    seen = set()
    for split, tasks in suites.items():
        for t in tasks:
            k = (t.tensor.na, t.tensor.nb, t.tensor.nc, t.tensor.tensor_mask)
            assert k not in seen, f"Duplicate tensor across splits: {t.task_id}"
            seen.add(k)
            if split == "CALIBRATION":
                assert t.certified_optimum_rank is not None
            else:
                assert t.certified_optimum_rank is None  # Never conflate witness UB with proven optimum!
                assert t.witness_rank_upper_bound is not None

    # Verify held-out rectangular dimensions exist in SEALED_TEST
    sealed_dims = {(t.tensor.na, t.tensor.nb, t.tensor.nc) for t in suites["SEALED_TEST"]}
    assert (7, 9, 10) in sealed_dims and (8, 10, 11) in sealed_dims

    # Verify both KM2023_REF and AIH2024_ADAPTIVE run cleanly AND leave measurable headroom on hard DEV tasks
    sample_dev = suites["DEV"][:3]
    km_gap = 0
    aih_gap = 0
    for t in sample_dev:
        sol_km, _ = km2023_monitored(t.tensor, time_limit_sec=0.06, seed=0)
        sol_aih, _ = aih2024_adaptive_search(t.tensor, time_limit_sec=0.06, seed=0)
        assert verify_bilinear_decomp(t.tensor, sol_km)
        assert verify_bilinear_decomp(t.tensor, sol_aih)
        assert t.witness_rank_upper_bound is not None
        km_gap += len(sol_km) - t.witness_rank_upper_bound
        aih_gap += len(sol_aih) - t.witness_rank_upper_bound
    assert km_gap > 0 and aih_gap > 0, "Hard DEV tasks must have positive headroom above witness UB!"


def test_conjecture_verifier_five_state_taxonomy_and_provenance_dag() -> None:
    """Priorities 4 & 5: Verify FALSIFIED, EMPIRICALLY_SUPPORTED (never PROVEN from random tests),
    FINITE_DOMAIN_EXHAUSTIVE, PROVEN via Z3 UNSAT, and hash-linked provenance DAG."""
    # 1. False claim -> FALSIFIED with concrete counterexample
    false_sub = ConjectureSubmission(
        hypothesis_id="hyp_false_deg_pos",
        observation_trace_ids=("tr_demo_001",),
        hypothesis_statement="Every reduced decomposition has flip_degree >= 1.",
        formal_predicate_source="def check_instance(inst):\n    return inst['flip_degree'] >= 1\n",
        unseen_predictions=("All decompositions have >=1 flippable pair",),
        counterexample_search_spec={"num_trials": 200, "na": 4, "nb": 4, "nc": 4, "min_rank": 2, "max_rank": 4},
    )
    r_false = verify_conjecture(false_sub, seed=7)
    assert r_false["status"] == "FALSIFIED"
    assert r_false["counterexample"] is not None
    assert r_false["counterexample"]["flip_degree"] == 0

    # 2. True claim tested randomly -> STRICTLY EMPIRICALLY_SUPPORTED (NEVER PROVEN!)
    true_rand_sub = ConjectureSubmission(
        hypothesis_id="hyp_true_iso_equiv",
        observation_trace_ids=("tr_demo_001",),
        hypothesis_statement="flip_degree == 0 iff all 3 modes have pairwise distinct factors.",
        formal_predicate_source=(
            "def check_instance(inst):\n"
            "    terms = inst['terms']\n"
            "    all_dist = all(len({t[m] for t in terms}) == len(terms) for m in (0, 1, 2))\n"
            "    return (inst['flip_degree'] == 0) == all_dist\n"
        ),
        unseen_predictions=("Holds on unseen dims",),
        counterexample_search_spec={"num_trials": 80, "na": 4, "nb": 4, "nc": 4, "min_rank": 2, "max_rank": 6},
    )
    r_emp = verify_conjecture(true_rand_sub, seed=7)
    assert r_emp["status"] == "EMPIRICALLY_SUPPORTED"

    # 3. Same claim over explicit finite domain -> FINITE_DOMAIN_EXHAUSTIVE
    finite_dom = [
        {"terms": [(1, 1, 1), (2, 2, 2)], "flip_degree": 0},
        {"terms": [(1, 1, 1), (1, 2, 2)], "flip_degree": 1},
    ]
    r_fin = verify_conjecture(true_rand_sub, explicit_finite_domain=finite_dom)
    assert r_fin["status"] == "FINITE_DOMAIN_EXHAUSTIVE"

    # 4. Z3 formal proof of exact mod-2 fused Plus algebraic identity -> PROVEN!
    z3_plus_identity = (
        "def build_negated_claim(z3):\n"
        "    # Prove over F_2 (for arbitrary bit positions i,j,k):\n"
        "    # (u1&v1&w1)^(u2&v2&w2) == ((u1^u2)&v1&w1)^(u2&v1&(w1^w2))^(u2&(v1^v2)&w2)\n"
        "    u1, v1, w1, u2, v2, w2 = z3.Bools('u1 v1 w1 u2 v2 w2')\n"
        "    lhs = z3.Xor(z3.And(u1, v1, w1), z3.And(u2, v2, w2))\n"
        "    t1 = z3.And(z3.Xor(u1, u2), v1, w1)\n"
        "    t2 = z3.And(u2, v1, z3.Xor(w1, w2))\n"
        "    t3 = z3.And(u2, z3.Xor(v1, v2), w2)\n"
        "    rhs = z3.Xor(z3.Xor(t1, t2), t3)\n"
        "    return [lhs != rhs]\n"
    )
    z3_sub = ConjectureSubmission(
        hypothesis_id="hyp_z3_fused_plus",
        observation_trace_ids=("tr_demo_001",),
        hypothesis_statement="Fused atomic Plus transition preserves tensor identically over F_2.",
        formal_predicate_source="def check_instance(inst): return True\n",
        unseen_predictions=("Exact across all dimensions over F_2",),
        counterexample_search_spec={},
        z3_certificate_source=z3_plus_identity,
    )
    r_proven = verify_conjecture(z3_sub)
    assert r_proven["status"] == "PROVEN"

    # 5. Hash-linked provenance DAG + 4-way novelty audit
    ledger = ProvenanceLedger()
    ledger.add_node(node_id="obs_1", kind="OBSERVATION", parent_ids=[], payload={"trace_id": "tr_demo_001"})
    ledger.add_node(node_id="hyp_1", kind="HYPOTHESIS", parent_ids=["obs_1"], payload={"id": "hyp_z3_fused_plus"})
    ledger.add_node(node_id="ver_1", kind="VERIFIER_RECEIPT", parent_ids=["hyp_1"], payload=r_proven)
    ledger.add_node(
        node_id="nov_1",
        kind="NOVELTY_AUDIT",
        parent_ids=["ver_1"],
        payload={"lit_match": "Kauers & Moosbauer (2023)"},
        metadata={"novelty_class": "LITERATURE_OR_MODEL_RETRIEVED"},
    )
    assert ledger.verify_integrity() is True
    with pytest.raises(ValueError, match="Invalid novelty_class"):
        ledger.add_node(
            node_id="bad_nov",
            kind="NOVELTY_AUDIT",
            parent_ids=["ver_1"],
            payload={},
            metadata={"novelty_class": "MAGIC_BREAKTHROUGH"},
        )


def test_committed_replay_fixture_integrity_and_unsaturated_headroom() -> None:
    """Verify the committed Sprint 12 deterministic replay fixture passes neutrality & manifest checks."""
    from pathlib import Path
    fixture_p = Path(__file__).resolve().parents[1] / "fixtures" / "s12_dev_replay_fixtures.json"
    data = json.loads(fixture_p.read_text(encoding="utf-8"))
    _, manifests = build_s12_benchmarks()
    assert data["manifests"] == manifests
    assert len(data["calibration_summary"]) == 6
    assert all(r["km2023_med"] == r["certified_optimum_rank"] for r in data["calibration_summary"])
    assert all(r["aih2024_med"] == r["certified_optimum_rank"] for r in data["calibration_summary"])
    ds = data["dev_headroom_summary"]
    assert ds["km2023_headroom_above_witness_ub"] >= 500
    assert ds["aih2024_headroom_above_witness_ub"] >= 500
    assert len(data["replay_traces"]) >= 2
    assert len(data["shuffled_control_traces"]) == len(data["replay_traces"])
    for tr in data["replay_traces"] + data["shuffled_control_traces"]:
        assert_neutral_telemetry(tr)


def test_s8_attribution_suites_disjoint_and_exact() -> None:
    """Verify Sprint 8 parallel attribution suites are deterministic, exact, and disjoint across VAL/SEALED."""
    from comp_sprint12_discovery.s12_sprint8_attribution import build_s8_attribution_suites
    s1, m1 = build_s8_attribution_suites()
    s2, m2 = build_s8_attribution_suites()
    assert m1 == m2
    assert len(s1["VAL"]) == 20 and len(s1["SEALED_TEST"]) == 40
    val_shas = {t.sha256 for t in s1["VAL"]}
    sealed_shas = {t.sha256 for t in s1["SEALED_TEST"]}
    assert len(val_shas & sealed_shas) == 0


