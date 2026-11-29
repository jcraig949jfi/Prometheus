"""Sprint 13 Stage 0 Offline Verification & P0 Adversarial Verifier Regression Suite ($0.00 LLM Spend).

Tests:
  1. P0 Adversarial Verifier Gate — MUST block ALL 6 spoofs:
       (a) External model-authored `z3.BoolVal(False)` UNSAT spoof -> `SPOOF_REJECTED`
       (b) Tautological `return True` predicate -> `SPOOF_REJECTED`
       (c) Unreachable/vacuous precondition (`rank < 0`) -> `VACUOUS_UNRESOLVED`
       (d) Malformed / empty domain & missing `bound_spec` -> `UNRESOLVED`
       (e) Source-to-claim semantic mismatch (`adv_false_deg_ge_1` with `return rank >= 1`) -> `FALSIFIED`
       (f) Untrusted infinite-loop predicate -> hard-killed in isolated child worker (`UNRESOLVED`)
  2. P0 Verifier-Owned Z3 Formal Proofs & Bounded Checks:
       - Universal Z3 UNSAT proof of `s12_hyp_06_gallai_triangles` -> `PROVEN`
       - Bounded Z3 UNSAT of `s12_hyp_08` at `k=3, 4` -> `FINITE_DOMAIN_EXHAUSTIVE` (NOT `PROVEN`!)
       - Bounded Z3 SAT witness of `s12_hyp_08` at `k=6, n_bits=3` -> finds concrete zero-sum 6-bucket!
  3. P0.5 Independent Semantic Re-Audit of ALL 8 Sprint 12 Hypotheses (`s12_hyp_01`..`s12_hyp_08`).
  4. P1 Behavioral Mechanism Profiler — classifies obfuscated TODD-only vs flat-only vs flat-first
     strictly from runtime execution traces (ZERO reliance on function/variable names!).
  5. P1 & P2 Disjointness, Determinism & Placebo Byte-Parity (`FAMILY_ONLY` vs `MATCHED_CONTEXT_CONTROL`).
"""
from __future__ import annotations

from comp_sprint13_structure.s13_audit_s12_hypotheses import run_independent_s12_audit
from comp_sprint13_structure.s13_behavioral_profiler import EnforcedPhasePolyRunner
from comp_sprint13_structure.s13_five_arm_runner import FAMILY_BLOCK, MATCHED_PLACEBO_BLOCK, P1_ARMS, build_p1_prompt
from comp_sprint13_structure.s13_phase_poly_benchmarks import build_s13_phase_poly_suites
from comp_sprint13_structure.s13_tensor_benchmarks import build_s13_tensor_suites
from comp_sprint13_structure.s13_verifier import CanonicalClaim, verify_canonical_claim


def test_p0_adversarial_verifier_blocks_all_six_spoofs() -> None:
    """P0 BLOCKING GATE: Zero false theorem promotions under all 6 adversarial attack vectors."""
    # (a) Unrelated external Z3 UNSAT spoof (`z3.BoolVal(False)`)
    spoof_z3 = CanonicalClaim(
        claim_id="adv_a_z3_spoof",
        claim_kind="adv_false_deg_ge_1",
        domain_spec={"num_trials": 50},
        parameters={},
        external_z3_script="def build_negated_claim(z3):\n    return [z3.BoolVal(False)]\n",
    )
    ra = verify_canonical_claim(spoof_z3)
    assert ra["status"] == "SPOOF_REJECTED"

    # (b) Tautological predicates (`return True` AND disguised `return 1 == 1`)
    for taut_src in ("def check_instance(inst):\n    return True\n", "def check_instance(inst):\n    return 1 == 1\n"):
        spoof_taut = CanonicalClaim(
            claim_id="adv_b_tautology",
            claim_kind="s12_hyp_01_bucket_degree",
            domain_spec={"num_trials": 40, "na": 4, "nb": 4, "nc": 4, "min_rank": 2, "max_rank": 6},
            parameters={},
            supplementary_predicate_source=taut_src,
        )
        assert verify_canonical_claim(spoof_taut)["status"] == "SPOOF_REJECTED"

    # (c) Unreachable / vacuous precondition
    vac = CanonicalClaim(
        claim_id="adv_c_vacuous",
        claim_kind="adv_vacuous_unreachable",
        domain_spec={"num_trials": 60, "na": 4, "nb": 4, "nc": 4, "min_rank": 2, "max_rank": 6},
        parameters={},
    )
    rc = verify_canonical_claim(vac)
    assert rc["status"] == "VACUOUS_UNRESOLVED"

    # (d) Malformed / empty domain AND missing bound_spec on explicit finite domain
    bad_dom = CanonicalClaim(
        claim_id="adv_d_empty",
        claim_kind="s12_hyp_01_bucket_degree",
        domain_spec={"num_trials": 0},
        parameters={},
    )
    assert verify_canonical_claim(bad_dom)["status"] == "UNRESOLVED"
    no_bound = CanonicalClaim(
        claim_id="adv_d_nobound",
        claim_kind="s12_hyp_01_bucket_degree",
        domain_spec={},
        parameters={},
        bound_spec=None,
    )
    assert verify_canonical_claim(no_bound, explicit_finite_domain=[{"terms": [(1, 1, 1)], "rank": 1, "flip_degree": 0}])["status"] == "UNRESOLVED"

    # (e) Source-to-claim semantic mismatch: false claim paired with permissive supplementary check -> FALSIFIED!
    mismatch = CanonicalClaim(
        claim_id="adv_e_mismatch",
        claim_kind="adv_false_deg_ge_1",
        domain_spec={"num_trials": 200, "na": 4, "nb": 4, "nc": 4, "min_rank": 2, "max_rank": 4},
        parameters={},
        supplementary_predicate_source="def check_instance(inst):\n    return inst['rank'] >= 1\n",
    )
    re_res = verify_canonical_claim(mismatch, seed=11)
    assert re_res["status"] == "FALSIFIED" and re_res["counterexample"]["flip_degree"] == 0

    # (f) Untrusted infinite-loop hang -> hard-killed inside isolated subprocess worker!
    hang = CanonicalClaim(
        claim_id="adv_f_hang",
        claim_kind="s12_hyp_01_bucket_degree",
        domain_spec={"num_trials": 20, "na": 4, "nb": 4, "nc": 4, "min_rank": 2, "max_rank": 5},
        parameters={},
        supplementary_predicate_source="def check_instance(inst):\n    while True:\n        pass\n",
    )
    rf = verify_canonical_claim(hang)
    assert rf["status"] == "UNRESOLVED"
    assert rf["supplementary_audit"]["hard_killed"] is True


def test_p0_verifier_owned_formal_z3_proofs_and_bounded_scope() -> None:
    """Verify verifier-owned universal Z3 proof (`PROVEN`) vs bounded Z3 check (`FINITE_DOMAIN_EXHAUSTIVE`)."""
    c_gallai = CanonicalClaim(
        claim_id="z3_gallai",
        claim_kind="s12_hyp_06_gallai_triangles",
        domain_spec={},
        parameters={"use_verifier_prover": True},
    )
    rg = verify_canonical_claim(c_gallai)
    assert rg["status"] == "PROVEN" and rg["certificate"]["verifier_owned"] is True

    # Bounded k=4 no-zero-sum -> strictly FINITE_DOMAIN_EXHAUSTIVE (never unbounded PROVEN!)
    c_k4 = CanonicalClaim(
        claim_id="z3_h08_k4",
        claim_kind="s12_hyp_08_no_zerosum_bounded",
        domain_spec={},
        parameters={"use_verifier_prover": True, "k": 4, "n_bits": 4},
        bound_spec={"k": 4, "n_bits": 4},
    )
    rk4 = verify_canonical_claim(c_k4)
    assert rk4["status"] == "FINITE_DOMAIN_EXHAUSTIVE" and rk4["certificate"]["bounds"] == {"k": 4, "n_bits": 4}

    # k=6 in n_bits=3 SHOULD have a concrete zero-sum reduced bucket -> Z3 SAT witness (`FALSIFIED` for no-zerosum)!
    c_k6 = CanonicalClaim(
        claim_id="z3_h08_k6",
        claim_kind="s12_hyp_08_no_zerosum_bounded",
        domain_spec={},
        parameters={"use_verifier_prover": True, "k": 6, "n_bits": 3},
        bound_spec={"k": 6, "n_bits": 3},
    )
    rk6 = verify_canonical_claim(c_k6)
    assert rk6["status"] == "FALSIFIED" and len(rk6["counterexample"]["witness_v"]) == 6


def test_p1_behavioral_profiler_classifies_obfuscated_solvers() -> None:
    """P1 & P3: Behavioral profiler detects TODD-only vs flat-only even when all symbols are obfuscated (`f1`, `x`)."""
    suites, _ = build_s13_phase_poly_suites()
    sample_tasks = suites["S13_VAL"][:4]

    # Obfuscated TODD-only solver (no 'todd' keyword anywhere!)
    obf_todd = {
        "modules": [],
        "orchestrator_source": (
            "def solve(a, b):\n"
            "    p = list(a['init_parities'])\n"
            "    n = a['n_qubits']\n"
            "    for i in range(len(p)):\n"
            "        for j in range(i+1, len(p)):\n"
            "            if a['rem_time_sec']() < 0.03: return p\n"
            "            z = p[i] ^ p[j]\n"
            "            for y in a['nullspace_gf2'](a['build_chi_z'](n, p, z)):\n"
            "                q = a['apply_todd_shift'](p, y, z)\n"
            "                if len(q) < len(p):\n"
            "                    a['submit_best'](q); p = q; return p\n"
            "    return p\n"
        ),
    }
    # Obfuscated 4-flat-only solver (never calls build_chi_z / apply_todd_shift, uses obfuscated names!)
    obf_flat = {
        "modules": [],
        "orchestrator_source": (
            "def solve(a, b):\n"
            "    import random\n"
            "    r = random.Random(a['seed'])\n"
            "    p = list(a['init_parities'])\n"
            "    s = set(p)\n"
            "    while a['rem_time_sec']() > 0.03:\n"
            "        q = [r.choice(p)]\n"
            "        for _ in range(4):\n"
            "            in_q = set(q); best_d, best_c = 0, -1\n"
            "            for x in p:\n"
            "                d = x ^ q[0]\n"
            "                if d == 0 or (q[0] ^ d) in in_q: continue\n"
            "                c = sum(1 for u in q if (u ^ d) in s)\n"
            "                if c > best_c: best_c, best_d = c, d\n"
            "            if not best_d: break\n"
            "            q = q + [u ^ best_d for u in q]\n"
            "        if len(q) == 16:\n"
            "            nz = [u for u in q if u]\n"
            "            cand = a['reduce_xor'](p + nz)\n"
            "            if len(cand) < len(p) and a['submit_best'](cand):\n"
            "                p = cand; s = set(p)\n"
            "    return p\n"
        ),
    }

    with EnforcedPhasePolyRunner(hard_kill_grace_sec=0.30) as runner:
        r_todd = runner.eval_and_profile(obf_todd, sample_tasks, time_limit_sec=0.15, seed=0)
        r_flat = runner.eval_and_profile(obf_flat, sample_tasks, time_limit_sec=0.15, seed=0)
        assert r_todd["behavioral_profile"]["behavioral_class"] == "TODD_ONLY"
        assert r_todd["behavioral_profile"]["total_todd_calls"] > 0
        assert r_flat["behavioral_profile"]["total_todd_calls"] == 0
        assert r_flat["behavioral_profile"]["behavioral_class"] in ("FLAT_OR_NON_TODD_ONLY", "NO_IMPROVEMENT")


def test_p1_p2_suites_disjoint_and_placebo_length_parity() -> None:
    """Verify Sprint 13 phase-poly & tensor manifests are deterministic, disjoint, and placebo prompt matches length."""
    # Placebo byte-length parity check (+-5% of FAMILY_ONLY!)
    p_fam = build_p1_prompt("FAMILY_ONLY", 1)
    p_plc = build_p1_prompt("MATCHED_CONTEXT_CONTROL", 1)
    assert abs(len(p_plc) - len(p_fam)) / len(p_fam) <= 0.05, f"Placebo length mismatch: {len(p_plc)} vs {len(p_fam)}"
    assert len(P1_ARMS) == 5

    # Phase-polynomial suites deterministic & disjoint
    s1, m1 = build_s13_phase_poly_suites()
    s2, m2 = build_s13_phase_poly_suites()
    assert m1 == m2
    assert len(s1["S13_VAL"]) == 24 and len(s1["S13_SEALED_ID"]) == 40 and len(s1["S13_SEALED_OOD"]) == 32
    all_shas = [t.sha256 for ts in s1.values() for t in ts]
    assert len(all_shas) == len(set(all_shas))
    assert min(t.n_qubits for t in s1["S13_SEALED_OOD"]) >= 13

    # Tensor suites deterministic & disjoint
    t1, tm1 = build_s13_tensor_suites()
    t2, tm2 = build_s13_tensor_suites()
    assert tm1 == tm2
    assert len(t1["S13_TENSOR_VAL"]) == 20 and len(t1["S13_TENSOR_SEALED"]) == 30
    t_keys = [(t.tensor.na, t.tensor.nb, t.tensor.nc, t.tensor.tensor_mask) for ts in t1.values() for t in ts]
    assert len(t_keys) == len(set(t_keys))
