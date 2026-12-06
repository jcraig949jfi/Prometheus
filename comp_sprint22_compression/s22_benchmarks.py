"""Sprint 22 — Fresh Strictly Disjoint Benchmarks (RCPSP, Shift A->B->C->A, S22-CDE-03 RCPSP & Native SAT).

Strict Custody & Disjointness:
  - 0 overlap with ALL Sprint 16-21 SAT and RCPSP suites (verified programmatically).
  - Preserves ALL 13 existing untouched historical confirmation reserves 100% UNTOUCHED.
  - Enforces non-CPM-saturation (`iter0_cpm_gap_pct >= 15.0%`) on every fresh S22 RCPSP & Shift instance.
  - Provides fresh S22 DEV/VAL and independently sequestered S22 CONFIRM datasets.
"""
from __future__ import annotations

import hashlib
import json
import random
from typing import Any, Dict, List, Sequence, Tuple

from comp_sprint16_transitions.s16_sat_observatory import (
    SATInstance,
    _generate_planted_3sat,
    build_s16_sat_suites,
    verify_sat_assignment,
)
from comp_sprint17_composition.s17_benchmarks import build_s17_sat_suites
from comp_sprint18_plasticity.s18_benchmarks import (
    RCPSPInstance,
    build_s18_rcpsp_suites,
    build_s18_sat_suites,
)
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
from comp_sprint21_plasticity.s21_benchmarks import (
    _generate_non_saturated_rcpsp,
    build_s21_cde02_suites,
    build_s21_rcpsp_suites,
    build_s21_sat_cde_suites,
    build_s21_shift_abca_suites,
    iter0_cpm_gap_pct,
)

S22_RCPSP_GEN_VER = "s22_rcpsp_v1_failure_compression_fresh"
S22_SAT_GEN_VER = "s22_sat_v1_failure_compression_fresh"


def s22_rcpsp_manifest_sha256(instances: Sequence[RCPSPInstance]) -> str:
    payload = {
        "ver": S22_RCPSP_GEN_VER,
        "count": len(instances),
        "instances": [
            {
                "id": x.task_id, "split": x.split, "family": x.family, "n_jobs": x.n_jobs,
                "caps": list(x.capacities), "durs": list(x.durations),
                "dems": [list(d) for d in x.demands], "succ": [list(s) for s in x.successors],
                "cpm": x.critical_path_lb,
            }
            for x in instances
        ],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def s22_sat_manifest_sha256(instances: Sequence[SATInstance]) -> str:
    payload = {
        "ver": S22_SAT_GEN_VER,
        "count": len(instances),
        "instances": [
            {
                "id": x.task_id, "split": x.split, "family": x.family,
                "n_vars": x.n_vars, "clauses": [list(c) for c in x.clauses],
                "witness_sha256": hashlib.sha256(",".join(str(b) for b in x.planted_assignment[1:]).encode()).hexdigest(),
            }
            for x in instances
        ],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def build_s22_rcpsp_suites() -> Tuple[Dict[str, List[RCPSPInstance]], Dict[str, str]]:
    """Fresh S22 RCPSP DEV, VAL, CONFIRM_ID (40..60 jobs) & CONFIRM_OOD (60..90 jobs)."""
    fams = (
        ("s22_tight_bot", dict(nc=1.5, rf=0.88, rs=0.17, bimodal=False, n_layers_div=10)),
        ("s22_deep_coupled", dict(nc=2.2, rf=0.80, rs=0.27, bimodal=False, n_layers_div=5)),
        ("s22_coupled_mid", dict(nc=1.8, rf=0.90, rs=0.25, bimodal=False, n_layers_div=7)),
        ("s22_bimodal_mix", dict(nc=1.7, rf=0.82, rs=0.21, bimodal=True, n_layers_div=7)),
    )
    specs = {
        "S22_RCPSP_DEV": (20261205_4001, [38, 42, 46, 52] * 5),
        "S22_RCPSP_VAL": (20261205_4002, [40, 46, 50, 56] * 6),
        "S22_RCPSP_CONFIRM_ID": (20261205_4003, [42, 48, 52, 56, 60] * 6),
        "S22_RCPSP_CONFIRM_OOD": (20261205_4004, [62, 68, 74, 80, 86, 90, 66] * 4),
    }
    suites: Dict[str, List[RCPSPInstance]] = {}
    for sp, (sb, sizes) in specs.items():
        rng = random.Random(sb)
        lst = [
            _generate_non_saturated_rcpsp(
                f"{sp.lower()}_{idx:02d}_j{nr}_{fams[idx % 4][0][4:10]}",
                sp, fams[idx % 4][0], nr, min_gap_pct=15.0, rng=rng, **fams[idx % 4][1],
            )
            for idx, nr in enumerate(sizes)
        ]
        suites[sp] = lst
    return suites, {k: s22_rcpsp_manifest_sha256(v) for k, v in suites.items()}


def build_s22_shift_abca_suites() -> Tuple[Dict[str, List[RCPSPInstance]], Dict[str, str]]:
    """Fresh non-CPM-saturated S22 4-phase A -> B -> C -> A shift suites (DEV N=16/reg, CONFIRM N=20/reg)."""
    regimes = {
        "A_TIGHT_BOT": dict(nc=1.4, rf=0.92, rs=0.16, bimodal=False, n_layers_div=10),
        "B_DEEP_COUPLED": dict(nc=2.3, rf=0.82, rs=0.27, bimodal=False, n_layers_div=5),
        "C_BIMODAL_COUPLED": dict(nc=1.7, rf=0.84, rs=0.21, bimodal=True, n_layers_div=7),
    }
    suites: Dict[str, List[RCPSPInstance]] = {}
    for tag, seed_off, sizes in (
        ("DEV", 20261205_4100, [40, 44, 48, 52] * 4),
        ("CONFIRM", 20261205_4200, [44, 50, 56, 60] * 5),
    ):
        for r_idx, (rname, kw) in enumerate(regimes.items()):
            rng = random.Random(seed_off + r_idx * 29)
            sp = f"S22_SHIFT_{tag}_{rname}"
            suites[sp] = [
                _generate_non_saturated_rcpsp(
                    f"{sp.lower()}_{i:02d}_j{nr}", sp, rname.lower(), nr,
                    min_gap_pct=15.0, rng=rng, **kw,
                )
                for i, nr in enumerate(sizes)
            ]
    return suites, {k: s22_rcpsp_manifest_sha256(v) for k, v in suites.items()}


S22_CDE_RCPSP_GENS = (
    "G1_LAYERED_BOT",
    "G2_COUPLED_DENSE",
    "G3_BIMODAL_TIGHT",
    "G4_DEEP_COUPLED",
    "G5_WIDE_OOD",
)


def build_s22_cde03_rcpsp_suites() -> Tuple[Dict[str, List[RCPSPInstance]], Dict[str, str]]:
    """Fresh 5-generation RCPSP suites for S22-CDE-03 (Primary + independently sequestered CONFIRM)."""
    gen_specs = [
        ("G1_LAYERED_BOT",   20261205_4301, dict(nc=1.5, rf=0.84, rs=0.20, bimodal=False, n_layers_div=8),  [42, 46, 50, 54] * 3),
        ("G2_COUPLED_DENSE", 20261205_4302, dict(nc=1.9, rf=0.92, rs=0.25, bimodal=False, n_layers_div=7),  [44, 48, 52, 56] * 3),
        ("G3_BIMODAL_TIGHT", 20261205_4303, dict(nc=1.7, rf=0.84, rs=0.20, bimodal=True,  n_layers_div=8),  [44, 48, 52, 56] * 3),
        ("G4_DEEP_COUPLED",  20261205_4304, dict(nc=2.2, rf=0.80, rs=0.27, bimodal=False, n_layers_div=5),  [46, 50, 54, 58] * 3),
        ("G5_WIDE_OOD",      20261205_4305, dict(nc=1.4, rf=0.88, rs=0.18, bimodal=True,  n_layers_div=10), [54, 58, 64, 68] * 3),
    ]
    suites: Dict[str, List[RCPSPInstance]] = {}
    for gname, sb, kw, sizes in gen_specs:
        for tag, off, n_dev, n_ev in (("", 0, 8, 12), ("CONFIRM_", 70000, 8, 12)):
            rng = random.Random(sb + off)
            kd = f"S22_CDE_RCPSP_{tag}{gname}_DEV"
            ke = f"S22_CDE_RCPSP_{tag}{gname}_EVAL"
            suites[kd] = [
                _generate_non_saturated_rcpsp(f"{kd.lower()}_{i:02d}_j{nr}", kd, gname.lower(), nr, min_gap_pct=15.0, rng=rng, **kw)
                for i, nr in enumerate(sizes[:n_dev])
            ]
            suites[ke] = [
                _generate_non_saturated_rcpsp(f"{ke.lower()}_{i:02d}_j{nr}", ke, gname.lower(), nr, min_gap_pct=15.0, rng=rng, **kw)
                for i, nr in enumerate(sizes[:n_ev])
            ]
    return suites, {k: s22_rcpsp_manifest_sha256(v) for k, v in suites.items()}


S22_CDE_SAT_GENS = (
    "SG1_UNIFORM",
    "SG2_COMMUNITY",
    "SG3_BACKBONE",
    "SG4_MIXED_HARD",
    "SG5_OOD_LARGE",
)


def build_s22_cde03_sat_suites() -> Tuple[Dict[str, List[SATInstance]], Dict[str, str]]:
    """Fresh 5-generation SAT suites for S22-CDE-03 (Primary + independently sequestered CONFIRM; 0 overlap S16-S21!)."""
    gen_specs = [
        ("SG1_UNIFORM",    20261205_8401, "barthel_uniform",       [(120, 512), (130, 554)] * 6),
        ("SG2_COMMUNITY",  20261205_8402, "barthel_community",     [(120, 512), (130, 554)] * 6),
        ("SG3_BACKBONE",   20261205_8403, "barthel_hard_backbone", [(115, 490), (125, 533)] * 6),
        ("SG4_MIXED_HARD", 20261205_8404, "mixed",                 [(125, 533), (135, 575)] * 6),
        ("SG5_OOD_LARGE",  20261205_8405, "mixed",                 [(140, 597), (150, 640)] * 6),
    ]
    fams = ("barthel_uniform", "barthel_community", "barthel_hard_backbone")
    suites: Dict[str, List[SATInstance]] = {}
    for gname, sb, fmode, dims in gen_specs:
        for tag, off, n_take in (("DEV", 0, 8), ("EVAL", 1000, 12), ("CONFIRM_DEV", 4000, 8), ("CONFIRM_EVAL", 5000, 12)):
            rng = random.Random(sb + off)
            sp = f"S22_CDE_SAT_{gname}_{tag}"
            lst = []
            for idx, (nv, nc) in enumerate(dims[:n_take]):
                fam = fams[idx % 3] if fmode == "mixed" else fmode
                clauses, assign = _generate_planted_3sat(nv, nc, fam, rng)
                inst = SATInstance(f"{sp.lower()}_{idx:02d}_n{nv}", sp, fam, nv, clauses, assign)
                assert verify_sat_assignment(inst, inst.planted_assignment)
                lst.append(inst)
            suites[sp] = lst
    return suites, {k: s22_sat_manifest_sha256(v) for k, v in suites.items()}


def verify_s22_all_disjoint_and_non_saturated() -> Dict[str, Any]:
    s16, _ = build_s16_sat_suites()
    s17, _ = build_s17_sat_suites()
    s18_s, _ = build_s18_sat_suites()
    s19_s, _ = build_s19_sat_suites()
    s20_s, _ = build_s20_sat_suites()
    s21_s, _ = build_s21_sat_cde_suites()
    s22_s, m_s = build_s22_cde03_sat_suites()

    old_sat = {x.clauses for d in (s16, s17, s18_s, s19_s, s20_s, s21_s) for lst in d.values() for x in lst}
    cur_sat_lst = [x for lst in s22_s.values() for x in lst]
    cur_sat_set = {x.clauses for x in cur_sat_lst}
    sat_ov = len(old_sat & cur_sat_set)
    sat_uniq = len(cur_sat_set) == len(cur_sat_lst)

    s18_r, _ = build_s18_rcpsp_suites()
    s19_r, _ = build_s19_rcpsp_suites()
    s19_sh, _ = build_s19_shift_suites()
    s20_r, _ = build_s20_rcpsp_suites()
    s20_sh, _ = build_s20_shift_abca_suites()
    s20_cde, _ = build_s20_cde_5gen_suites()
    s21_r, _ = build_s21_rcpsp_suites()
    s21_sh, _ = build_s21_shift_abca_suites()
    s21_cde, _ = build_s21_cde02_suites()

    s22_r, m_r = build_s22_rcpsp_suites()
    s22_sh, m_sh = build_s22_shift_abca_suites()
    s22_cde, m_cde = build_s22_cde03_rcpsp_suites()

    def _sig(x: RCPSPInstance) -> Tuple[Any, ...]:
        return (x.n_jobs, x.capacities, x.durations, x.demands, x.successors)

    old_rc = {_sig(x) for d in (s18_r, s19_r, s19_sh, s20_r, s20_sh, s20_cde, s21_r, s21_sh, s21_cde) for lst in d.values() for x in lst}
    cur_rc_lst = [x for d in (s22_r, s22_sh, s22_cde) for lst in d.values() for x in lst]
    cur_rc_set = {_sig(x) for x in cur_rc_lst}
    rc_ov = len(old_rc & cur_rc_set)
    rc_uniq = len(cur_rc_set) == len(cur_rc_lst)

    shift_gaps = {
        k: {
            "n": len(s22_sh[k]),
            "min_gap_pct": round(min(iter0_cpm_gap_pct(x) for x in s22_sh[k]), 2),
            "mean_gap_pct": round(sum(iter0_cpm_gap_pct(x) for x in s22_sh[k]) / len(s22_sh[k]), 2),
        }
        for k in ("S22_SHIFT_DEV_A_TIGHT_BOT", "S22_SHIFT_DEV_B_DEEP_COUPLED", "S22_SHIFT_DEV_C_BIMODAL_COUPLED")
    }
    return {
        "sat_overlap_with_s16_s21": sat_ov,
        "sat_internal_unique": sat_uniq,
        "rcpsp_overlap_with_s18_s21": rc_ov,
        "rcpsp_internal_unique": rc_uniq,
        "all_disjoint": bool(sat_ov == 0 and sat_uniq and rc_ov == 0 and rc_uniq),
        "shift_dev_headroom": shift_gaps,
        "n_manifests": len(m_s) + len(m_r) + len(m_sh) + len(m_cde),
        "manifests": {**m_r, **m_sh, **m_cde, **m_s},
    }


if __name__ == "__main__":
    info = verify_s22_all_disjoint_and_non_saturated()
    print(json.dumps({k: v for k, v in info.items() if k != "manifests"}, indent=2))
    print("\nKey S22 Manifest SHA-256 Locks:")
    for k in sorted(info["manifests"]):
        if any(t in k for t in ("RCPSP_", "SHIFT_", "G1_", "G5_", "SG1_", "SG5_")):
            print(f"  {k:46s}: {info['manifests'][k][:24]}...")
