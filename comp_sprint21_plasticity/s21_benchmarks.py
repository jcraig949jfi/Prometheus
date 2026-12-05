"""Sprint 21 — Fresh Disjoint Benchmarks (RCPSP, Non-CPM-Saturated A->B->C->A Shift, S21-CDE-02, Native SAT).

Strict Custody & Disjointness:
  - Preserves ALL Sprint 16-20 suites and ALL 7 historical confirmation reserves 100% UNTOUCHED:
      S18_SAT_CONFIRM_ID, S18_SAT_CONFIRM_OOD,
      S20_RCPSP_CONFIRM_ID, S20_RCPSP_CONFIRM_OOD,
      S20_SHIFT_CONFIRM_A_TIGHT_BOT, S20_SHIFT_CONFIRM_B_DEEP_SPARSE, S20_SHIFT_CONFIRM_C_BIMODAL_COUPLED.
  - Enforces P0 Q8's pre-registered non-CPM-saturation headroom criterion (`iter0_cpm_gap_pct >= 12.0%`)
    on every prospective S21 shift instance so every regime has demonstrable optimization headroom.
  - Provides both DEV/EVAL suites and independently sequestered S21 CONFIRM suites.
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
from comp_sprint18_plasticity.s18_rcpsp_domain import decode_ssgs
from comp_sprint19_translation.s19_benchmarks import (
    build_s19_rcpsp_suites,
    build_s19_sat_suites,
    build_s19_shift_suites,
)
from comp_sprint19_translation.s19_structural_observables import (
    _build_topological_order,
    _fbi_with_list,
    compute_rcpsp_static_structure,
)
from comp_sprint20_operators.s20_benchmarks import (
    _generate_psplib_param_rcpsp,
    build_s20_cde_5gen_suites,
    build_s20_rcpsp_suites,
    build_s20_sat_suites,
    build_s20_shift_abca_suites,
)

S21_RCPSP_GEN_VER = "s21_rcpsp_v1_epistemic_plasticity_fresh"
S21_SAT_GEN_VER = "s21_sat_v1_native_cvm_cde_fresh"


def s21_rcpsp_manifest_sha256(instances: Sequence[RCPSPInstance]) -> str:
    payload = {
        "ver": S21_RCPSP_GEN_VER,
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


def s21_sat_manifest_sha256(instances: Sequence[SATInstance]) -> str:
    payload = {
        "ver": S21_SAT_GEN_VER,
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


def iter0_cpm_gap_pct(inst: RCPSPInstance) -> float:
    st = compute_rcpsp_static_structure(inst)
    init_l = _build_topological_order(inst, st["prio"]["lft"])
    s0, mk0 = decode_ssgs(inst, init_l)
    _, mk0_fbi, _ = _fbi_with_list(inst, s0, mk0)
    return 100.0 * (mk0_fbi - inst.critical_path_lb) / max(1.0, float(inst.critical_path_lb))


def _generate_non_saturated_rcpsp(
    task_id: str,
    split: str,
    family: str,
    n_real_jobs: int,
    *,
    min_gap_pct: float = 12.0,
    rng: random.Random,
    **kw: Any,
) -> RCPSPInstance:
    """Deterministic generator enforcing P0 Q8's pre-registered non-CPM-saturation headroom criterion."""
    for attempt in range(40):
        inst = _generate_psplib_param_rcpsp(task_id, split, family, n_real_jobs, rng=rng, **kw)
        if iter0_cpm_gap_pct(inst) >= min_gap_pct:
            return inst
    raise RuntimeError(f"Could not generate non-saturated instance {task_id} with min_gap_pct={min_gap_pct}")


def build_s21_rcpsp_suites() -> Tuple[Dict[str, List[RCPSPInstance]], Dict[str, str]]:
    """Fresh S21 RCPSP DEV, VAL, CONFIRM_ID (40..60 jobs) & CONFIRM_OOD (60..90 jobs)."""
    fams = (
        ("s21_tight_bot", dict(nc=1.5, rf=0.88, rs=0.18, bimodal=False, n_layers_div=10)),
        ("s21_deep_coupled", dict(nc=2.2, rf=0.78, rs=0.28, bimodal=False, n_layers_div=5)),
        ("s21_coupled_mid", dict(nc=1.8, rf=0.90, rs=0.26, bimodal=False, n_layers_div=7)),
        ("s21_bimodal_mix", dict(nc=1.7, rf=0.80, rs=0.22, bimodal=True, n_layers_div=7)),
    )
    specs = {
        "S21_RCPSP_DEV": (20261205_3001, [36, 42, 46, 52] * 6),
        "S21_RCPSP_VAL": (20261205_3002, [40, 46, 50, 56, 60] * 6),
        "S21_RCPSP_CONFIRM_ID": (20261205_3003, [40, 46, 52, 56, 60, 48] * 6),
        "S21_RCPSP_CONFIRM_OOD": (20261205_3004, [60, 68, 74, 80, 86, 90, 64, 76] * 4),
    }
    suites: Dict[str, List[RCPSPInstance]] = {}
    for sp, (sb, sizes) in specs.items():
        rng = random.Random(sb)
        lst: List[RCPSPInstance] = []
        for idx, nr in enumerate(sizes):
            fname, kw = fams[idx % len(fams)]
            tid = f"{sp.lower()}_{idx:02d}_j{nr}_{fname[4:10]}"
            lst.append(_generate_non_saturated_rcpsp(tid, sp, fname, nr, min_gap_pct=15.0, rng=rng, **kw))
        suites[sp] = lst
    return suites, {k: s21_rcpsp_manifest_sha256(v) for k, v in suites.items()}


def build_s21_shift_abca_suites() -> Tuple[Dict[str, List[RCPSPInstance]], Dict[str, str]]:
    """Fresh non-CPM-saturated 4-phase A -> B -> C -> A shift suites (DEV N=16/regime; CONFIRM N=20/regime).

    Specifically corrects S20's CPM-saturated Regime B (`RS=0.75`) by setting Regime B to deep chains
    with tight-moderate resource coupling (`NC=2.3, RF=0.80, RS=0.28`) and enforcing `iter0_cpm_gap >= 15%`.
    """
    regimes = {
        "A_TIGHT_BOT": dict(nc=1.4, rf=0.92, rs=0.16, bimodal=False, n_layers_div=10),
        "B_DEEP_COUPLED": dict(nc=2.3, rf=0.80, rs=0.28, bimodal=False, n_layers_div=5),
        "C_BIMODAL_COUPLED": dict(nc=1.7, rf=0.84, rs=0.22, bimodal=True, n_layers_div=7),
    }
    suites: Dict[str, List[RCPSPInstance]] = {}
    for tag, seed_off, sizes in (
        ("DEV", 20261205_3100, [40, 44, 48, 52] * 4),
        ("CONFIRM", 20261205_3200, [44, 50, 56, 60] * 5),
    ):
        for r_idx, (rname, kw) in enumerate(regimes.items()):
            rng = random.Random(seed_off + r_idx * 23)
            sp = f"S21_SHIFT_{tag}_{rname}"
            lst = [
                _generate_non_saturated_rcpsp(
                    f"{sp.lower()}_{i:02d}_j{nr}", sp, rname.lower(), nr,
                    min_gap_pct=15.0, rng=rng, **kw,
                )
                for i, nr in enumerate(sizes)
            ]
            suites[sp] = lst
    return suites, {k: s21_rcpsp_manifest_sha256(v) for k, v in suites.items()}


S21_CDE_GEN_NAMES = (
    "G1_LAYERED_BOTTLENECK",
    "G2_COUPLED_DENSE",
    "G3_BIMODAL_TIGHT",
    "G4_DEEP_COUPLED",
    "G5_WIDE_EXTREME_OOD",
)


def build_s21_cde02_suites() -> Tuple[Dict[str, List[RCPSPInstance]], Dict[str, str]]:
    """Build S21-CDE-02 primary 5-generation RCPSP suites + sequestered CONFIRM 5-generation suites."""
    gen_specs = [
        ("G1_LAYERED_BOTTLENECK", 20261205_3301, dict(nc=1.5, rf=0.84, rs=0.20, bimodal=False, n_layers_div=8),  [42, 46, 50, 54] * 4),
        ("G2_COUPLED_DENSE",      20261205_3302, dict(nc=1.9, rf=0.92, rs=0.26, bimodal=False, n_layers_div=7),  [44, 48, 52, 56] * 4),
        ("G3_BIMODAL_TIGHT",      20261205_3303, dict(nc=1.7, rf=0.84, rs=0.20, bimodal=True,  n_layers_div=8),  [44, 48, 52, 56] * 4),
        ("G4_DEEP_COUPLED",       20261205_3304, dict(nc=2.2, rf=0.78, rs=0.28, bimodal=False, n_layers_div=5),  [46, 50, 54, 58] * 4),
        ("G5_WIDE_EXTREME_OOD",   20261205_3305, dict(nc=1.4, rf=0.88, rs=0.18, bimodal=True,  n_layers_div=10), [54, 58, 64, 68] * 4),
    ]
    suites: Dict[str, List[RCPSPInstance]] = {}
    for gname, sb, kw, sizes in gen_specs:
        # Primary experiment splits
        rng = random.Random(sb)
        suites[f"S21_CDE_{gname}_DEV"] = [
            _generate_non_saturated_rcpsp(f"s21_cde_{gname.lower()}_dev_{i:02d}_j{nr}", f"S21_CDE_{gname}_DEV", gname.lower(), nr, min_gap_pct=15.0, rng=rng, **kw)
            for i, nr in enumerate(sizes[:10])
        ]
        suites[f"S21_CDE_{gname}_EVAL"] = [
            _generate_non_saturated_rcpsp(f"s21_cde_{gname.lower()}_eval_{i:02d}_j{nr}", f"S21_CDE_{gname}_EVAL", gname.lower(), nr, min_gap_pct=15.0, rng=rng, **kw)
            for i, nr in enumerate(sizes[:12])
        ]
        # Independent sequestered CONFIRM splits (different seed offset & fresh instances!)
        rng_c = random.Random(sb + 50000)
        suites[f"S21_CDE_CONFIRM_{gname}_DEV"] = [
            _generate_non_saturated_rcpsp(f"s21_cdec_{gname.lower()}_dev_{i:02d}_j{nr}", f"S21_CDE_CONFIRM_{gname}_DEV", gname.lower(), nr, min_gap_pct=15.0, rng=rng_c, **kw)
            for i, nr in enumerate(sizes[:10])
        ]
        suites[f"S21_CDE_CONFIRM_{gname}_EVAL"] = [
            _generate_non_saturated_rcpsp(f"s21_cdec_{gname.lower()}_eval_{i:02d}_j{nr}", f"S21_CDE_CONFIRM_{gname}_EVAL", gname.lower(), nr, min_gap_pct=15.0, rng=rng_c, **kw)
            for i, nr in enumerate(sizes[:12])
        ]
    return suites, {k: s21_rcpsp_manifest_sha256(v) for k, v in suites.items()}


S21_SAT_CDE_GEN_NAMES = (
    "SG1_UNIFORM_MED",
    "SG2_COMMUNITY_STRUCT",
    "SG3_BACKBONE_CHAIN",
    "SG4_MIXED_HARD",
    "SG5_OOD_LARGE",
)


def build_s21_sat_cde_suites() -> Tuple[Dict[str, List[SATInstance]], Dict[str, str]]:
    """Fresh 5-generation SAT suites for P6 native C-VM replication (0 overlap with S16-S20; S18_SAT_CONFIRM untouched!)."""
    gen_specs = [
        ("SG1_UNIFORM_MED",      20261205_3401, "barthel_uniform",       [(120, 512), (130, 554)] * 6),
        ("SG2_COMMUNITY_STRUCT", 20261205_3402, "barthel_community",     [(120, 512), (130, 554)] * 6),
        ("SG3_BACKBONE_CHAIN",   20261205_3403, "barthel_hard_backbone", [(115, 490), (125, 533)] * 6),
        ("SG4_MIXED_HARD",       20261205_3404, "mixed",                 [(125, 533), (135, 575)] * 6),
        ("SG5_OOD_LARGE",        20261205_3405, "mixed",                 [(140, 597), (150, 640)] * 6),
    ]
    fams = ("barthel_uniform", "barthel_community", "barthel_hard_backbone")
    suites: Dict[str, List[SATInstance]] = {}
    for gname, sb, fam_mode, dims in gen_specs:
        for tag, off, n_take in (("DEV", 0, 8), ("EVAL", 1000, 12), ("CONFIRM_DEV", 2000, 8), ("CONFIRM_EVAL", 3000, 12)):
            rng = random.Random(sb + off)
            sp = f"S21_SAT_CDE_{gname}_{tag}"
            lst: List[SATInstance] = []
            for idx, (nv, nc) in enumerate(dims[:n_take]):
                fam = fams[idx % len(fams)] if fam_mode == "mixed" else fam_mode
                clauses, assign = _generate_planted_3sat(nv, nc, fam, rng)
                inst = SATInstance(f"{sp.lower()}_{idx:02d}_n{nv}", sp, fam, nv, clauses, assign)
                assert verify_sat_assignment(inst, inst.planted_assignment)
                lst.append(inst)
            suites[sp] = lst
    return suites, {k: s21_sat_manifest_sha256(v) for k, v in suites.items()}


def verify_s21_all_disjoint_and_non_saturated() -> Dict[str, Any]:
    """Verify 0 overlap with all S16-S20 suites, internal uniqueness, and 0% CPM saturation on S21 shift/CDE."""
    s16, _ = build_s16_sat_suites()
    s17, _ = build_s17_sat_suites()
    s18_s, _ = build_s18_sat_suites()
    s19_s, _ = build_s19_sat_suites()
    s20_s, _ = build_s20_sat_suites()
    s21_s, m_s = build_s21_sat_cde_suites()

    old_sat = {x.clauses for d in (s16, s17, s18_s, s19_s, s20_s) for lst in d.values() for x in lst}
    all_cur_sat = [x for lst in s21_s.values() for x in lst]
    cur_sat_set = {x.clauses for x in all_cur_sat}
    sat_ov = len(old_sat & cur_sat_set)
    sat_internal_unique = len(cur_sat_set) == len(all_cur_sat)

    s18_r, _ = build_s18_rcpsp_suites()
    s19_r, _ = build_s19_rcpsp_suites()
    s19_sh, _ = build_s19_shift_suites()
    s20_r, _ = build_s20_rcpsp_suites()
    s20_sh, _ = build_s20_shift_abca_suites()
    s20_cde, _ = build_s20_cde_5gen_suites()

    s21_r, m_r = build_s21_rcpsp_suites()
    s21_sh, m_sh = build_s21_shift_abca_suites()
    s21_cde, m_cde = build_s21_cde02_suites()

    def _sig(x: RCPSPInstance) -> Tuple[Any, ...]:
        return (x.n_jobs, x.capacities, x.durations, x.demands, x.successors)

    old_rc = {_sig(x) for d in (s18_r, s19_r, s19_sh, s20_r, s20_sh, s20_cde) for lst in d.values() for x in lst}
    all_cur_rc = [x for d in (s21_r, s21_sh, s21_cde) for lst in d.values() for x in lst]
    cur_rc_set = {_sig(x) for x in all_cur_rc}
    rc_ov = len(old_rc & cur_rc_set)
    rc_internal_unique = len(cur_rc_set) == len(all_cur_rc)

    # Check non-saturation across S21 shift DEV splits (NEVER touching CONFIRM metrics beyond generation invariant!)
    shift_dev_gaps = {
        k: {
            "n": len(s21_sh[k]),
            "min_iter0_cpm_gap_pct": round(min(iter0_cpm_gap_pct(x) for x in s21_sh[k]), 2),
            "mean_iter0_cpm_gap_pct": round(sum(iter0_cpm_gap_pct(x) for x in s21_sh[k]) / len(s21_sh[k]), 2),
        }
        for k in ("S21_SHIFT_DEV_A_TIGHT_BOT", "S21_SHIFT_DEV_B_DEEP_COUPLED", "S21_SHIFT_DEV_C_BIMODAL_COUPLED")
    }

    return {
        "sat_overlap_with_s16_s20": sat_ov,
        "sat_internal_unique": sat_internal_unique,
        "rcpsp_overlap_with_s18_s20": rc_ov,
        "rcpsp_internal_unique": rc_internal_unique,
        "all_disjoint": bool(sat_ov == 0 and sat_internal_unique and rc_ov == 0 and rc_internal_unique),
        "shift_dev_headroom_summary": shift_dev_gaps,
        "n_manifests": len(m_s) + len(m_r) + len(m_sh) + len(m_cde),
        "manifests": {**m_r, **m_sh, **m_cde, **m_s},
    }


if __name__ == "__main__":
    info = verify_s21_all_disjoint_and_non_saturated()
    print(json.dumps({k: v for k, v in info.items() if k != "manifests"}, indent=2))
    print("\nKey S21 Manifest SHA-256 Locks:")
    for k in sorted(info["manifests"]):
        if any(t in k for t in ("RCPSP_", "SHIFT_", "G1_", "G5_", "SG1_", "SG5_")):
            print(f"  {k:44s}: {info['manifests'][k][:24]}...")
