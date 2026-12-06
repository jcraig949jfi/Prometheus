"""Sprint 24 — Fresh Strictly Disjoint Benchmarks (RCPSP Temporal Horizon & SAT Cumulative Confirmation).

Strict Custody & Disjointness:
  - 0 overlap with ALL Sprint 16-23 SAT and RCPSP suites (verified programmatically).
  - Preserves ALL 19 untouched historical confirmation reserves (17 S18-S22 + S23_SAT_CONFIRM + S23_RCPSP_CONFIRM).
  - Enforces non-CPM-saturation (`iter0_cpm_gap_pct >= 15.0%`) on every fresh S24 RCPSP instance.
"""
from __future__ import annotations

import hashlib
import json
import random
import statistics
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
from comp_sprint22_compression.s22_benchmarks import (
    build_s22_cde03_rcpsp_suites,
    build_s22_cde03_sat_suites,
    build_s22_rcpsp_suites,
    build_s22_shift_abca_suites,
)
from comp_sprint23_contextual.s23_benchmarks import (
    build_s23_rcpsp_suites,
    build_s23_sat_lineage_stream,
    build_s23_sat_suites,
    build_s23_shift_abca_suites,
)

S24_RCPSP_GEN_VER = "s24_rcpsp_v1_temporal_abstraction_fresh"
S24_SAT_GEN_VER = "s24_sat_v1_temporal_abstraction_fresh"


def s24_rcpsp_manifest_sha256(instances: Sequence[RCPSPInstance]) -> str:
    payload = {
        "ver": S24_RCPSP_GEN_VER,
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


def s24_sat_manifest_sha256(instances: Sequence[SATInstance]) -> str:
    payload = {
        "ver": S24_SAT_GEN_VER,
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


# ---------------------------------------------------------------------------
# Fresh S24 RCPSP Suites (P1 Temporal Horizon Audit + Gated P3-P5)
# ---------------------------------------------------------------------------

def build_s24_rcpsp_suites() -> Tuple[Dict[str, List[RCPSPInstance]], Dict[str, str]]:
    id_fams = (
        ("s24_id_tight_bot",   dict(nc=1.45, rf=0.90, rs=0.16, bimodal=False, n_layers_div=10)),
        ("s24_id_coupled_mid", dict(nc=1.90, rf=0.88, rs=0.24, bimodal=False, n_layers_div=7)),
        ("s24_id_bimodal_mid", dict(nc=1.65, rf=0.84, rs=0.21, bimodal=True,  n_layers_div=8)),
        ("s24_id_deep_mod",    dict(nc=2.15, rf=0.82, rs=0.26, bimodal=False, n_layers_div=6)),
    )
    ood_fams = (
        ("s24_ood_deep_sparse",  dict(nc=2.45, rf=0.76, rs=0.29, bimodal=False, n_layers_div=5)),
        ("s24_ood_wide_bimodal", dict(nc=1.55, rf=0.86, rs=0.19, bimodal=True,  n_layers_div=10)),
    )
    specs = {
        "S24_RCPSP_DEV":         (20261206_51001, id_fams,  [38, 42, 46, 50, 54] * 4),
        "S24_RCPSP_VAL_ID":      (20261206_51002, id_fams,  [40, 44, 48, 52, 56] * 4),
        "S24_RCPSP_VAL_OOD":     (20261206_51003, ood_fams, [46, 52, 58, 64, 70] * 4),
        "S24_RCPSP_CONFIRM_ID":  (20261206_98001, id_fams,  [42, 46, 50, 54, 58, 62] * 4),
        "S24_RCPSP_CONFIRM_OOD": (20261206_98002, ood_fams, [50, 56, 62, 68, 74, 80] * 4),
    }
    suites: Dict[str, List[RCPSPInstance]] = {}
    for sp, (sb, fams, sizes) in specs.items():
        rng = random.Random(sb)
        suites[sp] = [
            _generate_non_saturated_rcpsp(
                f"{sp.lower()}_{idx:02d}_j{nr}", sp, fams[idx % len(fams)][0], nr,
                min_gap_pct=15.0, rng=rng, **fams[idx % len(fams)][1],
            )
            for idx, nr in enumerate(sizes)
        ]
    return suites, {k: s24_rcpsp_manifest_sha256(v) for k, v in suites.items()}


# ---------------------------------------------------------------------------
# Fresh S24 SAT Suites (P2 Independent Cumulative Learning Confirmation)
# ---------------------------------------------------------------------------

def _gen_sat_list(split: str, seed: int, specs: Sequence[Tuple[str, int, int]]) -> List[SATInstance]:
    rng = random.Random(seed)
    out: List[SATInstance] = []
    for idx, (fam, nv, nc) in enumerate(specs):
        clauses, assign = _generate_planted_3sat(nv, nc, fam, rng)
        inst = SATInstance(f"{split.lower()}_{idx:03d}_n{nv}", split, fam, nv, clauses, assign)
        assert verify_sat_assignment(inst, inst.planted_assignment)
        out.append(inst)
    return out


def build_s24_sat_suites() -> Tuple[Dict[str, List[SATInstance]], Dict[str, str]]:
    """Fresh S24 SAT DEV + Independent Confirmation Probes (ID & Shifted-Family) — preserves S23_SAT_CONFIRM!"""
    dev_specs = [
        ("barthel_uniform",       112, 477),
        ("barthel_community",     112, 477),
        ("barthel_hard_backbone", 112, 477),
        ("barthel_uniform",       128, 545),
        ("barthel_community",     128, 545),
        ("barthel_hard_backbone", 124, 528),
    ] * 4  # 24

    probe_id_specs = [
        ("barthel_uniform",       115, 490),
        ("barthel_community",     115, 490),
        ("barthel_hard_backbone", 115, 490),
        ("barthel_uniform",       131, 558),
        ("barthel_community",     131, 558),
        ("barthel_hard_backbone", 127, 541),
    ] * 4  # 24

    probe_shift_specs = [
        ("barthel_community",     144, 628),
        ("barthel_hard_backbone", 144, 622),
        ("barthel_uniform",       152, 648),
        ("barthel_community",     152, 636),
        ("barthel_hard_backbone", 138, 604),
        ("barthel_uniform",       140, 616),
    ] * 4  # 24 shifted larger/denser probes

    suites: Dict[str, List[SATInstance]] = {
        "S24_SAT_DEV": _gen_sat_list("S24_SAT_DEV", 20261206_52001, dev_specs),
        "S24_SAT_CONFIRM_PROBE_ID": _gen_sat_list("S24_SAT_CONFIRM_PROBE_ID", 20261206_52002, probe_id_specs),
        "S24_SAT_CONFIRM_PROBE_SHIFT": _gen_sat_list("S24_SAT_CONFIRM_PROBE_SHIFT", 20261206_52003, probe_shift_specs),
    }
    return suites, {k: s24_sat_manifest_sha256(v) for k, v in suites.items()}


def build_s24_sat_lineage_stream(lineage_idx: int, n_problems: int = 256) -> List[SATInstance]:
    """Generate a deterministic, strictly independent stream of `n_problems` SAT instances for P2 confirmation."""
    rng = random.Random(20261206_640000 + lineage_idx * 2027)
    fams = ("barthel_uniform", "barthel_community", "barthel_hard_backbone")
    tag = f"S24_SAT_CONFIRM_LIN{lineage_idx:02d}"
    out: List[SATInstance] = []
    for t in range(n_problems):
        fam = fams[(t + lineage_idx) % 3]
        nv = rng.choice((110, 118, 126, 134))
        ratio = rng.choice((4.20, 4.26, 4.32))
        nc = int(round(nv * ratio))
        clauses, assign = _generate_planted_3sat(nv, nc, fam, rng)
        inst = SATInstance(f"{tag.lower()}_p{t:03d}_n{nv}", tag, fam, nv, clauses, assign)
        assert verify_sat_assignment(inst, inst.planted_assignment)
        out.append(inst)
    return out


# ---------------------------------------------------------------------------
# Full Disjointness Verification Against ALL S16-S23 Suites
# ---------------------------------------------------------------------------

def verify_s24_all_disjoint_and_non_saturated(n_sat_lineages: int = 24, n_sat_probs: int = 256) -> Dict[str, Any]:
    # Collect ALL S16-S23 SAT clauses
    old_sat_dicts = (
        build_s16_sat_suites()[0],
        build_s17_sat_suites()[0],
        build_s18_sat_suites()[0],
        build_s19_sat_suites()[0],
        build_s20_sat_suites()[0],
        build_s21_sat_cde_suites()[0],
        build_s22_cde03_sat_suites()[0],
        build_s23_sat_suites()[0],
    )
    old_sat = {x.clauses for d in old_sat_dicts for lst in d.values() for x in lst}
    for is_conf in (False, True):
        for lin in range(20):
            for x in build_s23_sat_lineage_stream(lin, 64, confirm=is_conf):
                old_sat.add(x.clauses)

    s24_s, m_s = build_s24_sat_suites()
    cur_sat_lst: List[SATInstance] = [x for lst in s24_s.values() for x in lst]
    lin_all: List[SATInstance] = []
    for lin in range(n_sat_lineages):
        lin_all.extend(build_s24_sat_lineage_stream(lin, n_sat_probs))
    cur_sat_lst.extend(lin_all)
    m_s[f"S24_SAT_CONFIRM_LINEAGES_K{n_sat_lineages}_T{n_sat_probs}"] = s24_sat_manifest_sha256(lin_all)

    cur_sat_set = {x.clauses for x in cur_sat_lst}
    sat_ov = len(old_sat & cur_sat_set)
    sat_uniq = len(cur_sat_set) == len(cur_sat_lst)

    # Collect ALL S18-S23 RCPSP instances
    def _sig(x: RCPSPInstance) -> Tuple[Any, ...]:
        return (x.n_jobs, x.capacities, x.durations, x.demands, x.successors)

    old_rc_dicts = (
        build_s18_rcpsp_suites()[0],
        build_s19_rcpsp_suites()[0],
        build_s19_shift_suites()[0],
        build_s20_rcpsp_suites()[0],
        build_s20_shift_abca_suites()[0],
        build_s20_cde_5gen_suites()[0],
        build_s21_rcpsp_suites()[0],
        build_s21_shift_abca_suites()[0],
        build_s21_cde02_suites()[0],
        build_s22_rcpsp_suites()[0],
        build_s22_shift_abca_suites()[0],
        build_s22_cde03_rcpsp_suites()[0],
        build_s23_rcpsp_suites()[0],
        build_s23_shift_abca_suites()[0],
    )
    old_rc = {_sig(x) for d in old_rc_dicts for lst in d.values() for x in lst}

    s24_r, m_r = build_s24_rcpsp_suites()
    cur_rc_lst = [x for lst in s24_r.values() for x in lst]
    cur_rc_set = {_sig(x) for x in cur_rc_lst}
    rc_ov = len(old_rc & cur_rc_set)
    rc_uniq = len(cur_rc_set) == len(cur_rc_lst)
    rc_min_gap = round(min(iter0_cpm_gap_pct(x) for x in cur_rc_lst), 2)

    manifests = {**m_r, **m_s}
    return {
        "sat_total_s24_instances": len(cur_sat_lst),
        "sat_overlap_with_s16_s23": sat_ov,
        "sat_internal_unique": sat_uniq,
        "rcpsp_total_s24_instances": len(cur_rc_lst),
        "rcpsp_overlap_with_s18_s23": rc_ov,
        "rcpsp_internal_unique": rc_uniq,
        "rcpsp_min_cpm_gap_pct": rc_min_gap,
        "all_disjoint_and_non_saturated": bool(
            sat_ov == 0 and sat_uniq and rc_ov == 0 and rc_uniq and rc_min_gap >= 15.0
        ),
        "n_manifests": len(manifests),
        "manifests": manifests,
    }


if __name__ == "__main__":
    info = verify_s24_all_disjoint_and_non_saturated()
    print(json.dumps({k: v for k, v in info.items() if k != "manifests"}, indent=2))
    for k, v in sorted(info["manifests"].items()):
        print(f"  {k:44s}: {v[:24]}...")
