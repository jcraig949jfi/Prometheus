"""Sprint 23 — Fresh Strictly Disjoint Benchmarks & Pre-Action Representation-Invariant Features.

Strict Custody & Disjointness:
  - 0 overlap with ALL Sprint 16-22 SAT and RCPSP suites (verified programmatically).
  - Preserves ALL 17 historical confirmation reserve groups (13 S18-S21 + 4 S22) 100% UNTOUCHED.
  - Enforces non-CPM-saturation (`iter0_cpm_gap_pct >= 15.0%`) on every fresh S23 RCPSP & Shift instance.
  - Exposes strictly pre-action, relabeling-invariant structural features for both SAT and RCPSP.
"""
from __future__ import annotations

import hashlib
import json
import math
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
from comp_sprint19_translation.s19_structural_observables import compute_rcpsp_static_structure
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

S23_SAT_GEN_VER = "s23_sat_v1_contextual_knowledge_fresh"
S23_RCPSP_GEN_VER = "s23_rcpsp_v1_contextual_knowledge_fresh"


# ---------------------------------------------------------------------------
# Strictly Pre-Action, Representation-Invariant Structural Feature Extractors
# ---------------------------------------------------------------------------

SAT_CONTEXT_FEATURE_NAMES: Tuple[str, ...] = (
    "log_n_vars",
    "clause_var_ratio",
    "deg_cv",
    "polarity_imbalance",
    "cooccur_repeat_rate",
    "pair_sign_coherence",
)


def extract_sat_preaction_features(inst: SATInstance) -> Tuple[float, ...]:
    """Compute 6 pre-action SAT structural features strictly invariant to var/clause/polarity relabeling."""
    nv = inst.n_vars
    clauses = inst.clauses
    nc = max(1, len(clauses))

    pos_deg = [0] * (nv + 1)
    neg_deg = [0] * (nv + 1)
    pair_same: Dict[Tuple[int, int], int] = {}
    pair_diff: Dict[Tuple[int, int], int] = {}

    for a, b, c in clauses:
        lits = (a, b, c)
        for lit in lits:
            v = abs(lit)
            if lit > 0:
                pos_deg[v] += 1
            else:
                neg_deg[v] += 1
        for i in range(3):
            u = abs(lits[i])
            su = 1 if lits[i] > 0 else -1
            for j in range(i + 1, 3):
                w = abs(lits[j])
                sw = 1 if lits[j] > 0 else -1
                key = (u, w) if u < w else (w, u)
                if su * sw > 0:
                    pair_same[key] = pair_same.get(key, 0) + 1
                else:
                    pair_diff[key] = pair_diff.get(key, 0) + 1

    degs = [pos_deg[v] + neg_deg[v] for v in range(1, nv + 1)]
    mean_d = sum(degs) / max(1, nv)
    var_d = sum((d - mean_d) ** 2 for d in degs) / max(1, nv)
    deg_cv = math.sqrt(var_d) / max(1e-9, mean_d)

    pol_imb = sum(
        abs(pos_deg[v] - neg_deg[v]) / max(1, pos_deg[v] + neg_deg[v])
        for v in range(1, nv + 1)
    ) / max(1, nv)

    all_keys = set(pair_same.keys()) | set(pair_diff.keys())
    rep_excess = 0
    coh_sum = 0.0
    coh_cnt = 0
    for k in all_keys:
        ps = pair_same.get(k, 0)
        pd = pair_diff.get(k, 0)
        tot = ps + pd
        if tot >= 2:
            rep_excess += tot - 1
            coh_sum += abs(ps - pd) / float(tot)
            coh_cnt += 1

    cooccur_rep = rep_excess / float(3 * nc)
    pair_coh = (coh_sum / coh_cnt) if coh_cnt > 0 else 0.0

    return (
        math.log(max(1.0, float(nv)) / 120.0),
        (nc / float(max(1, nv))) - 4.26,
        (deg_cv - 0.30) * 3.0,
        (pol_imb - 0.25) * 4.0,
        (cooccur_rep - 0.10) * 5.0,
        (pair_coh - 0.55) * 2.0,
    )


RCPSP_CONTEXT_FEATURE_NAMES: Tuple[str, ...] = (
    "log_n_jobs",
    "max_res_load",
    "mean_res_load",
    "prec_density",
    "dur_cv",
    "slack_zero_frac",
)


def extract_rcpsp_preaction_features(inst: RCPSPInstance) -> Tuple[float, ...]:
    """Compute 6 pre-action RCPSP static structural features strictly invariant to arbitrary job relabeling.

    Computes critical-path earliest/latest schedules via explicit Kahn topological order (never assuming
    node IDs are topologically sorted and never caching by `task_id`!).
    """
    n = inst.n_jobs
    dur = inst.durations
    # Kahn topological sort over arbitrary job IDs
    in_deg = [len(inst.predecessors[j]) for j in range(n)]
    queue = [j for j in range(n) if in_deg[j] == 0]
    topo: List[int] = []
    head = 0
    while head < len(queue):
        u = queue[head]
        head += 1
        topo.append(u)
        for v in inst.successors[u]:
            in_deg[v] -= 1
            if in_deg[v] == 0:
                queue.append(v)

    es = [0] * n
    ef = [0] * n
    for j in topo:
        if inst.predecessors[j]:
            es[j] = max(ef[p] for p in inst.predecessors[j])
        ef[j] = es[j] + dur[j]
    cpm = max(1, max(ef))
    lf = [cpm] * n
    ls = [cpm] * n
    for j in reversed(topo):
        if inst.successors[j]:
            lf[j] = min(ls[s] for s in inst.successors[j])
        ls[j] = lf[j] - dur[j]
    slack = [ls[j] - es[j] for j in range(n)]

    res_load = [
        sum(dur[j] * inst.demands[j][k] for j in range(n)) / max(1.0, cpm * inst.capacities[k])
        for k in range(inst.n_resources)
    ]
    max_res_load = max(res_load)
    mean_res_load = sum(res_load) / len(res_load)
    n_edges = sum(len(s) for s in inst.successors)
    prec_density = n_edges / max(1.0, n * (n - 1) / 2.0)

    durs = [float(dur[j]) for j in range(1, n - 1)]
    m_d = sum(durs) / max(1, len(durs))
    v_d = sum((d - m_d) ** 2 for d in durs) / max(1, len(durs))
    dur_cv = math.sqrt(v_d) / max(1e-9, m_d)
    slack_zero = sum(1 for j in range(1, n - 1) if slack[j] == 0) / max(1, n - 2)
    return (
        math.log(max(1.0, float(n)) / 48.0),
        (float(max_res_load) - 2.0) / 1.0,
        (float(mean_res_load) - 1.5) / 1.0,
        (float(prec_density) - 0.08) * 10.0,
        (dur_cv - 0.50) * 2.0,
        (slack_zero - 0.25) * 3.0,
    )


# ---------------------------------------------------------------------------
# Manifest Digests
# ---------------------------------------------------------------------------

def s23_sat_manifest_sha256(instances: Sequence[SATInstance]) -> str:
    payload = {
        "ver": S23_SAT_GEN_VER,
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


def s23_rcpsp_manifest_sha256(instances: Sequence[RCPSPInstance]) -> str:
    payload = {
        "ver": S23_RCPSP_GEN_VER,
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


# ---------------------------------------------------------------------------
# Fresh Disjoint S23 SAT Suites (P1 S23-CDE-04)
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


def build_s23_sat_suites() -> Tuple[Dict[str, List[SATInstance]], Dict[str, str]]:
    """Build fresh disjoint S23 SAT DEV, Phase A Train/Test, Probe & Confirm Probe suites."""
    # Diverse regimes covering uniform, community, hard_backbone, and varied clause-to-var ratios
    dev_specs = [
        ("barthel_uniform",       110, 469),
        ("barthel_community",     110, 469),
        ("barthel_hard_backbone", 110, 469),
        ("barthel_uniform",       125, 520),
        ("barthel_community",     125, 540),
        ("barthel_hard_backbone", 120, 518),
    ] * 4  # 24 instances

    # Phase A fixed-observation train (3 familiar regimes, N=36)
    pa_train_specs = [
        ("barthel_uniform",       112, 477),
        ("barthel_community",     112, 477),
        ("barthel_hard_backbone", 112, 477),
        ("barthel_uniform",       126, 537),
        ("barthel_community",     126, 537),
        ("barthel_hard_backbone", 122, 520),
    ] * 6  # 36 instances

    # Phase A Test ID (unseen instances from familiar families, N=24)
    pa_test_id_specs = [
        ("barthel_uniform",       114, 486),
        ("barthel_community",     114, 486),
        ("barthel_hard_backbone", 114, 486),
        ("barthel_uniform",       128, 545),
        ("barthel_community",     128, 545),
        ("barthel_hard_backbone", 124, 528),
    ] * 4  # 24 instances

    # Phase A Test OOD (unseen larger/higher-ratio & lower-ratio shifted regimes, N=24)
    pa_test_ood_specs = [
        ("barthel_community",     142, 622),
        ("barthel_hard_backbone", 142, 616),
        ("barthel_uniform",       148, 631),
        ("barthel_community",     150, 620),
        ("barthel_hard_backbone", 136, 595),
        ("barthel_uniform",       138, 608),
    ] * 4  # 24 instances

    # Paired independent probe suites for Phase C cumulative checkpoints (0, 1, 4, 16, 64)
    probe_specs = [
        ("barthel_uniform",       116, 494),
        ("barthel_community",     116, 494),
        ("barthel_hard_backbone", 116, 494),
        ("barthel_uniform",       132, 562),
        ("barthel_community",     134, 578),
        ("barthel_hard_backbone", 128, 552),
    ] * 4  # 24 probe instances

    confirm_probe_specs = [
        ("barthel_uniform",       118, 503),
        ("barthel_community",     118, 503),
        ("barthel_hard_backbone", 118, 503),
        ("barthel_uniform",       136, 579),
        ("barthel_community",     138, 596),
        ("barthel_hard_backbone", 132, 568),
    ] * 4  # 24 sequestered confirm probe instances

    suites: Dict[str, List[SATInstance]] = {
        "S23_SAT_DEV": _gen_sat_list("S23_SAT_DEV", 20261206_1001, dev_specs),
        "S23_SAT_PHASE_A_TRAIN": _gen_sat_list("S23_SAT_PHASE_A_TRAIN", 20261206_1002, pa_train_specs),
        "S23_SAT_PHASE_A_TEST_ID": _gen_sat_list("S23_SAT_PHASE_A_TEST_ID", 20261206_1003, pa_test_id_specs),
        "S23_SAT_PHASE_A_TEST_OOD": _gen_sat_list("S23_SAT_PHASE_A_TEST_OOD", 20261206_1004, pa_test_ood_specs),
        "S23_SAT_PROBE_PRIMARY": _gen_sat_list("S23_SAT_PROBE_PRIMARY", 20261206_1005, probe_specs),
        "S23_SAT_PROBE_CONFIRM": _gen_sat_list("S23_SAT_PROBE_CONFIRM", 20261206_9005, confirm_probe_specs),
    }
    return suites, {k: s23_sat_manifest_sha256(v) for k, v in suites.items()}


def build_s23_sat_lineage_stream(
    lineage_idx: int,
    n_problems: int = 64,
    *,
    confirm: bool = False,
) -> List[SATInstance]:
    """Generate a deterministic, strictly independent sequential stream of `n_problems` SAT instances for one lineage."""
    base_seed = (20261206_950000 if confirm else 20261206_250000) + lineage_idx * 1009
    rng = random.Random(base_seed)
    fams = ("barthel_uniform", "barthel_community", "barthel_hard_backbone")
    tag = f"S23_SAT_{'CONFIRM' if confirm else 'PRIMARY'}_LIN{lineage_idx:02d}"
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
# Fresh Disjoint S23 RCPSP & Shift Suites (P2 & P3)
# ---------------------------------------------------------------------------

def build_s23_rcpsp_suites() -> Tuple[Dict[str, List[RCPSPInstance]], Dict[str, str]]:
    """Fresh non-saturated S23 RCPSP DEV, VAL_ID, VAL_OOD (unseen problem families), and sequestered CONFIRM."""
    id_fams = (
        ("s23_id_tight_bot", dict(nc=1.45, rf=0.90, rs=0.17, bimodal=False, n_layers_div=10)),
        ("s23_id_coupled_mid", dict(nc=1.85, rf=0.88, rs=0.24, bimodal=False, n_layers_div=7)),
    )
    ood_fams = (
        ("s23_ood_deep_sparse", dict(nc=2.35, rf=0.78, rs=0.28, bimodal=False, n_layers_div=5)),
        ("s23_ood_bimodal_wide", dict(nc=1.60, rf=0.84, rs=0.20, bimodal=True, n_layers_div=9)),
    )
    specs = {
        "S23_RCPSP_DEV": (20261206_3001, id_fams, [38, 42, 46, 50, 54] * 4),
        "S23_RCPSP_VAL_ID": (20261206_3002, id_fams, [40, 44, 48, 52] * 4),
        "S23_RCPSP_VAL_OOD": (20261206_3003, ood_fams, [42, 48, 54, 60] * 4),
        "S23_RCPSP_CONFIRM_ID": (20261206_9301, id_fams, [42, 46, 50, 54, 58] * 4),
        "S23_RCPSP_CONFIRM_OOD": (20261206_9302, ood_fams, [46, 52, 58, 64, 70] * 4),
    }
    suites: Dict[str, List[RCPSPInstance]] = {}
    for sp, (sb, fams, sizes) in specs.items():
        rng = random.Random(sb)
        lst = [
            _generate_non_saturated_rcpsp(
                f"{sp.lower()}_{idx:02d}_j{nr}", sp, fams[idx % len(fams)][0], nr,
                min_gap_pct=15.0, rng=rng, **fams[idx % len(fams)][1],
            )
            for idx, nr in enumerate(sizes)
        ]
        suites[sp] = lst
    return suites, {k: s23_rcpsp_manifest_sha256(v) for k, v in suites.items()}


def build_s23_shift_abca_suites() -> Tuple[Dict[str, List[RCPSPInstance]], Dict[str, str]]:
    """Fresh non-saturated S23 4-phase A -> B -> C -> A shift suites (DEV N=16/reg, CONFIRM N=20/reg)."""
    regimes = {
        "A_TIGHT_BOT": dict(nc=1.40, rf=0.92, rs=0.16, bimodal=False, n_layers_div=10),
        "B_DEEP_COUPLED": dict(nc=2.35, rf=0.81, rs=0.28, bimodal=False, n_layers_div=5),
        "C_BIMODAL_COUPLED": dict(nc=1.68, rf=0.85, rs=0.20, bimodal=True, n_layers_div=7),
    }
    suites: Dict[str, List[RCPSPInstance]] = {}
    for tag, seed_off, sizes in (
        ("DEV", 20261206_4100, [40, 44, 48, 52] * 4),
        ("CONFIRM", 20261206_9400, [44, 50, 56, 60] * 5),
    ):
        for r_idx, (rname, kw) in enumerate(regimes.items()):
            rng = random.Random(seed_off + r_idx * 37)
            sp = f"S23_SHIFT_{tag}_{rname}"
            suites[sp] = [
                _generate_non_saturated_rcpsp(
                    f"{sp.lower()}_{i:02d}_j{nr}", sp, rname.lower(), nr,
                    min_gap_pct=15.0, rng=rng, **kw,
                )
                for i, nr in enumerate(sizes)
            ]
    return suites, {k: s23_rcpsp_manifest_sha256(v) for k, v in suites.items()}


# ---------------------------------------------------------------------------
# Full Disjointness & Non-Saturation Verification (0 Overlap with S16-S22!)
# ---------------------------------------------------------------------------

def verify_s23_all_disjoint_and_non_saturated(n_check_lineages: int = 20) -> Dict[str, Any]:
    s16, _ = build_s16_sat_suites()
    s17, _ = build_s17_sat_suites()
    s18_s, _ = build_s18_sat_suites()
    s19_s, _ = build_s19_sat_suites()
    s20_s, _ = build_s20_sat_suites()
    s21_s, _ = build_s21_sat_cde_suites()
    s22_s, _ = build_s22_cde03_sat_suites()
    old_sat = {x.clauses for d in (s16, s17, s18_s, s19_s, s20_s, s21_s, s22_s) for lst in d.values() for x in lst}

    s23_s, m_s = build_s23_sat_suites()
    # Include primary & confirm lineage stream manifests too (checking all K=20 lineages x 64 problems)
    lin_manifests: Dict[str, str] = {}
    cur_sat_lst: List[SATInstance] = [x for lst in s23_s.values() for x in lst]
    for is_conf in (False, True):
        tag = "CONFIRM" if is_conf else "PRIMARY"
        all_lin_insts: List[SATInstance] = []
        for lin in range(n_check_lineages):
            st = build_s23_sat_lineage_stream(lin, n_problems=64, confirm=is_conf)
            all_lin_insts.extend(st)
        cur_sat_lst.extend(all_lin_insts)
        lin_manifests[f"S23_SAT_LINEAGES_{tag}_K{n_check_lineages}_T64"] = s23_sat_manifest_sha256(all_lin_insts)

    cur_sat_set = {x.clauses for x in cur_sat_lst}
    sat_ov = len(old_sat & cur_sat_set)
    sat_uniq = len(cur_sat_set) == len(cur_sat_lst)

    # RCPSP disjointness vs S18-S22
    s18_r, _ = build_s18_rcpsp_suites()
    s19_r, _ = build_s19_rcpsp_suites()
    s19_sh, _ = build_s19_shift_suites()
    s20_r, _ = build_s20_rcpsp_suites()
    s20_sh, _ = build_s20_shift_abca_suites()
    s20_cde, _ = build_s20_cde_5gen_suites()
    s21_r, _ = build_s21_rcpsp_suites()
    s21_sh, _ = build_s21_shift_abca_suites()
    s21_cde, _ = build_s21_cde02_suites()
    s22_r, _ = build_s22_rcpsp_suites()
    s22_sh, _ = build_s22_shift_abca_suites()
    s22_cde, _ = build_s22_cde03_rcpsp_suites()

    def _sig(x: RCPSPInstance) -> Tuple[Any, ...]:
        return (x.n_jobs, x.capacities, x.durations, x.demands, x.successors)

    old_rc = {
        _sig(x)
        for d in (s18_r, s19_r, s19_sh, s20_r, s20_sh, s20_cde, s21_r, s21_sh, s21_cde, s22_r, s22_sh, s22_cde)
        for lst in d.values()
        for x in lst
    }
    s23_r, m_r = build_s23_rcpsp_suites()
    s23_sh, m_sh = build_s23_shift_abca_suites()
    cur_rc_lst = [x for d in (s23_r, s23_sh) for lst in d.values() for x in lst]
    cur_rc_set = {_sig(x) for x in cur_rc_lst}
    rc_ov = len(old_rc & cur_rc_set)
    rc_uniq = len(cur_rc_set) == len(cur_rc_lst)

    rc_min_gap = round(min(iter0_cpm_gap_pct(x) for x in cur_rc_lst), 2)
    shift_dev_gaps = {
        k: {
            "n": len(s23_sh[k]),
            "min_gap_pct": round(min(iter0_cpm_gap_pct(x) for x in s23_sh[k]), 2),
            "mean_gap_pct": round(statistics.mean(iter0_cpm_gap_pct(x) for x in s23_sh[k]), 2),
        }
        for k in ("S23_SHIFT_DEV_A_TIGHT_BOT", "S23_SHIFT_DEV_B_DEEP_COUPLED", "S23_SHIFT_DEV_C_BIMODAL_COUPLED")
    }

    manifests = {**m_s, **lin_manifests, **m_r, **m_sh}
    return {
        "sat_total_s23_instances": len(cur_sat_lst),
        "sat_overlap_with_s16_s22": sat_ov,
        "sat_internal_unique": sat_uniq,
        "rcpsp_total_s23_instances": len(cur_rc_lst),
        "rcpsp_overlap_with_s18_s22": rc_ov,
        "rcpsp_internal_unique": rc_uniq,
        "rcpsp_min_cpm_gap_pct": rc_min_gap,
        "shift_dev_headroom": shift_dev_gaps,
        "all_disjoint_and_non_saturated": bool(
            sat_ov == 0 and sat_uniq and rc_ov == 0 and rc_uniq and rc_min_gap >= 15.0
        ),
        "n_manifests": len(manifests),
        "manifests": manifests,
    }


if __name__ == "__main__":
    info = verify_s23_all_disjoint_and_non_saturated()
    print(json.dumps({k: v for k, v in info.items() if k != "manifests"}, indent=2))
    print("\nLocked S23 Manifests:")
    for k, v in sorted(info["manifests"].items()):
        print(f"  {k:44s}: {v[:24]}...")
