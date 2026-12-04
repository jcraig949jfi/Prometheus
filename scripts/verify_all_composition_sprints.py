"""Reproducible end-to-end verification script for Prometheus Verified Composition Sprints 1-5+.

Checks:
  1. Frozen `rso/` integrity (`git diff -- rso/` must be empty).
  2. Deterministic manifest SHA-256 reproducibility across all sprint benchmark suites.
  3. Full pytest suite across all `comp_sprint*` packages and frozen `rso/` adversarial/completeness tests.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def check_rso_unmodified() -> None:
    proc = subprocess.run(["git", "diff", "--stat", "--", "rso/"], cwd=ROOT, capture_output=True, text=True, check=True)
    if proc.stdout.strip():
        raise AssertionError(f"FROZEN rso/ WAS MODIFIED:\n{proc.stdout}")
    print("[PASS] Frozen rso/ integrity: 0 bytes modified")


def check_manifests() -> None:
    from comp_sprint2.s2a_benchmarks import build_s2a_benchmarks, s2a_manifest_sha256
    from comp_sprint2.s2b_benchmarks import build_s2b_benchmarks, s2b_manifest_sha256
    from comp_sprint2.s3a_benchmarks import build_s3a_benchmarks, s3a_manifest_sha256
    from comp_sprint2.s3b_benchmarks import build_s3b_benchmarks, s3b_manifest_sha256
    from comp_sprint3.s3_benchmarks import build_s3_benchmarks, s3_manifest_sha256
    from comp_sprint4.s4a_bv_benchmarks import build_s4a_bv_benchmarks, s4a_manifest_sha256
    from comp_sprint4.s4b_xag_benchmarks import build_s4b_xag_benchmarks, s4b_manifest_sha256
    from comp_sprint5_quantum.s5q_benchmarks import build_s5q_benchmarks, s5q_manifest_sha256
    from comp_sprint6_compound.s6_benchmarks import build_s6_benchmarks, s6_manifest_sha256
    from comp_sprint7_clifford_t.s7_benchmarks import build_s7_benchmarks, s7_manifest_sha256
    from comp_sprint8_science.s8_benchmarks import build_s8_benchmarks, s8_manifest_sha256
    from comp_sprint9_poly_scale.s9_benchmarks import build_s9_benchmarks, s9_manifest_sha256
    from comp_sprint10_alphatensor.s10_benchmarks import build_s10_benchmarks, s10_manifest_sha256
    from comp_sprint11_audit.phase_b_attribution import build_s11_attribution_suite, s11_attr_manifest_sha256
    from comp_sprint12_discovery.s12_benchmarks import build_s12_benchmarks
    from comp_sprint13_structure.s13_phase_poly_benchmarks import build_s13_phase_poly_suites
    from comp_sprint13_structure.s13_tensor_benchmarks import build_s13_tensor_suites
    from comp_sprint14_blind_scientist.s14_benchmarks import build_s14_benchmarks
    from comp_sprint15_causality.s15_benchmarks import build_s15_benchmarks
    from comp_sprint16_transitions.s16_benchmarks import build_s16_benchmarks
    from comp_sprint16_transitions.s16_sat_observatory import build_s16_sat_suites
    from comp_sprint17_composition.s17_benchmarks import build_s17_sat_suites
    from comp_sprint18_plasticity.s18_benchmarks import build_s18_rcpsp_suites, build_s18_sat_suites
    from comp_sprint19_translation.s19_benchmarks import (
        build_s19_rcpsp_suites,
        build_s19_sat_suites,
        build_s19_shift_suites,
    )
    from comp_sprint20_operators.s20_benchmarks import (
        build_s20_cde_5gen_suites,
        build_s20_rcpsp_suites,
        build_s20_sat_suites,
        build_s20_shift_abca_suites,
    )

    def _s12_hash(suites_and_manifests):
        import hashlib, json
        _, manifests = suites_and_manifests
        return hashlib.sha256(json.dumps(manifests, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()

    checks = [
        ("S2-A XAG", build_s2a_benchmarks, s2a_manifest_sha256),
        ("S2-B BV", build_s2b_benchmarks, s2b_manifest_sha256),
        ("S3-A XAG", build_s3a_benchmarks, s3a_manifest_sha256),
        ("S3-B BV", build_s3b_benchmarks, s3b_manifest_sha256),
        ("S3 Comp XAG", build_s3_benchmarks, s3_manifest_sha256),
        ("S4-A Det BV", build_s4a_bv_benchmarks, s4a_manifest_sha256),
        ("S4-B 9-11in XAG", build_s4b_xag_benchmarks, s4b_manifest_sha256),
        ("S5-Q Quantum CNOT", build_s5q_benchmarks, s5q_manifest_sha256),
        ("S6 Law4b XAG", build_s6_benchmarks, s6_manifest_sha256),
        ("S7 Clifford+T", build_s7_benchmarks, s7_manifest_sha256),
        ("S8 Science CT", build_s8_benchmarks, s8_manifest_sha256),
        ("S9 Poly Scale CT", build_s9_benchmarks, s9_manifest_sha256),
        ("S10 AlphaTensor", build_s10_benchmarks, s10_manifest_sha256),
        ("S11 Attribution", lambda: {"attr": build_s11_attribution_suite()}, lambda d: s11_attr_manifest_sha256(d["attr"])),
        ("S12 Discovery", lambda: build_s12_benchmarks()[0], lambda _: _s12_hash(build_s12_benchmarks())),
        ("S13 PhasePoly", lambda: build_s13_phase_poly_suites()[0], lambda _: _s12_hash(build_s13_phase_poly_suites())),
        ("S13 Tensor", lambda: build_s13_tensor_suites()[0], lambda _: _s12_hash(build_s13_tensor_suites())),
        ("S14 BlindSci", lambda: build_s14_benchmarks()[0], lambda _: _s12_hash(build_s14_benchmarks())),
        ("S15 Causality", lambda: build_s15_benchmarks()[0], lambda _: _s12_hash(build_s15_benchmarks())),
        ("S16 Transitions", lambda: build_s16_benchmarks()[0], lambda _: _s12_hash(build_s16_benchmarks())),
        ("S16 SAT Pilot", lambda: build_s16_sat_suites()[0], lambda _: _s12_hash(build_s16_sat_suites())),
        ("S17 SAT Fresh", lambda: build_s17_sat_suites()[0], lambda _: _s12_hash(build_s17_sat_suites())),
        ("S18 SAT Fresh", lambda: build_s18_sat_suites()[0], lambda _: _s12_hash(build_s18_sat_suites())),
        ("S18 RCPSP Fresh", lambda: build_s18_rcpsp_suites()[0], lambda _: _s12_hash(build_s18_rcpsp_suites())),
        ("S19 SAT Fresh", lambda: build_s19_sat_suites()[0], lambda _: _s12_hash(build_s19_sat_suites())),
        ("S19 RCPSP Fresh", lambda: build_s19_rcpsp_suites()[0], lambda _: _s12_hash(build_s19_rcpsp_suites())),
        ("S19 Shift Fresh", lambda: build_s19_shift_suites()[0], lambda _: _s12_hash(build_s19_shift_suites())),
        ("S20 SAT Fresh", lambda: build_s20_sat_suites()[0], lambda _: _s12_hash(build_s20_sat_suites())),
        ("S20 RCPSP Fresh", lambda: build_s20_rcpsp_suites()[0], lambda _: _s12_hash(build_s20_rcpsp_suites())),
        ("S20 Shift ABCA", lambda: build_s20_shift_abca_suites()[0], lambda _: _s12_hash(build_s20_shift_abca_suites())),
        ("S20 CDE 5-Gen", lambda: build_s20_cde_5gen_suites()[0], lambda _: _s12_hash(build_s20_cde_5gen_suites())),
    ]
    for label, builder, hasher in checks:
        s1 = builder()
        s2 = builder()
        h1, h2 = hasher(s1), hasher(s2)
        assert h1 == h2, f"Non-deterministic manifest in {label}!"
        n = sum(len(v) for v in s1.values())
        print(f"[PASS] Manifest {label:18s}: {n:3d} tasks, sha256={h1[:16]}...")


def check_pytest() -> None:
    test_dirs = [
        "comp_sprint/tests",
        "comp_sprint2/tests",
        "comp_sprint3/tests",
        "comp_sprint4/tests",
        "comp_sprint5_quantum/tests",
        "rso/adversary/tests/test_attacks.py",
        "rso/adversary/tests/test_mutants.py",
        "rso/completeness/tests",
    ]
    for opt in (
        "comp_sprint6_compound/tests",
        "comp_sprint7_clifford_t/tests",
        "comp_sprint8_science/tests",
        "comp_sprint9_poly_scale/tests",
        "comp_sprint10_alphatensor/tests",
        "comp_sprint11_audit/tests",
        "comp_sprint12_discovery/tests",
        "comp_sprint13_structure/tests",
        "comp_sprint14_blind_scientist/tests",
        "comp_sprint15_causality/tests",
        "comp_sprint16_transitions/tests",
        "comp_sprint17_composition/tests",
        "comp_sprint18_plasticity/tests",
        "comp_sprint19_translation/tests",
        "comp_sprint20_operators/tests",
    ):
        if (ROOT / opt).exists():
            test_dirs.append(opt)
    cmd = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-q"] + test_dirs
    proc = subprocess.run(cmd, cwd=ROOT, check=False)
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)
    print("[PASS] Full pytest verification passed!")


def main() -> None:
    check_rso_unmodified()
    check_manifests()
    check_pytest()
    print("\nALL PROMETHEUS VERIFIED COMPOSITION CHECKS PASSED.")


if __name__ == "__main__":
    main()
