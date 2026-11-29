"""Priority 1 — Five-Arm Controlled Phase-Polynomial Attribution Runner (Stage 1 Ready, $0.00 Until Authorized).

Five pre-registered arms (identical model, API, R_repair=1 syntax-only repair, enforced deadlines):
  A. `API_ONLY`                — Problem + phase-polynomial API + exact Z/8Z verifier only.
  B. `FAMILY_ONLY`             — Everything in A + exact RM(n-4, n) 4-flat family definition (no search recipe).
  C. `FAMILY_TODD_FIRST`       — Everything in B + explicit 2-phase TODD-first then 4-flat doubling kick recipe.
  D. `FAMILY_FLAT_FIRST`       — Everything in B + explicit flat-first greedy doubling + stall-triggered TODD recipe.
  E. `MATCHED_CONTEXT_CONTROL` — Everything in A + length-matched (+-5% chars of B) true, non-actionable
                                 mathematical context (placebo control).

Evaluates:
  - `S13_VAL` (`N = 24`, `0.25s`) for single-winner selection per arm,
  - Untouched `S13_SEALED_ID` (`N = 40`, `n = 8..12`) at BOTH `0.25s` and `1.00s`,
  - Untouched `S13_SEALED_OOD` (`N = 32`, `n = 13..16`) at BOTH `0.25s` and `1.00s`,
  - Behavioral mechanism classification from runtime execution traces (ZERO regex-only claims),
  - Proposal-level & task-level tests with bootstrap 95% CIs and Holm-Bonferroni correction.
"""
from __future__ import annotations

import hashlib
import json
import random
import statistics
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from comp_sprint3.sprint3_runner import paired_wilcoxon_stats
from comp_sprint12_discovery.s12_four_arm_runner import (
    DEFAULT_MODEL,
    _ast_safety_check,
    _call_claude_isolated,
    _extract_json_object,
    _holm_bonferroni,
    _mann_whitney_u_two_sided,
)
from comp_sprint12_discovery.s12_sprint8_attribution import S8_COMMON_API, _todd_baseline_parities
from comp_sprint13_structure.s13_behavioral_profiler import EnforcedPhasePolyRunner
from comp_sprint13_structure.s13_phase_poly_benchmarks import S13PhasePolyTask, build_s13_phase_poly_suites

P1_ARMS = (
    "API_ONLY",
    "FAMILY_ONLY",
    "FAMILY_TODD_FIRST",
    "FAMILY_FLAT_FIRST",
    "MATCHED_CONTEXT_CONTROL",
)

FAMILY_BLOCK = """
MATHEMATICAL STRUCTURE (FAMILY SPECIFICATION ONLY):
Any weight-15/16 codeword of the punctured Reed-Muller code RM(n-4, n) — equivalently, the set of
nonzero vectors in a 4-dimensional affine subspace (4-flat) {a + c1*b1 + c2*b2 + c3*b3 + c4*b4 : c_i in F_2}
— has zero net `(L, Q, T)` signature mod 2, so XORing any 4-flat's nonzero parities into the current
parity set preserves exact phase-polynomial equivalence while strictly reducing T-count whenever > 8
of its 16 elements are present (or enabling basin escapes when fewer are present).
"""

# Length-matched (+-5% chars of FAMILY_BLOCK), mathematically true, strictly NON-ACTIONABLE context placebo!
MATCHED_PLACEBO_BLOCK = """
MATHEMATICAL BACKGROUND (GENERAL CONTEXT ONLY):
Every circuit composed of `{CNOT, T, S, Z}` gates implements a diagonal phase unitary followed by an
invertible F_2 linear basis transformation, with phase coefficients defined over the cyclic ring Z/8Z.
Two circuits agree up to a global phase and Clifford `{CNOT, S, Z}` completion whenever their degree-3
binary signatures `(L, Q, T)` match entrywise. The ambient binary space F_2^n contains 2^n - 1 nonzero
parity vectors, and the finite group GL(n, F_2) acts transitively on nonzero parities across all n >= 1.
"""

TODD_FIRST_RECIPE = """
EXPLICIT SEARCH RECIPE (TODD-FIRST SCHEDULE):
1. First run exact TODD passes (`build_chi_z`, `nullspace_gf2`, `apply_todd_shift`) until reaching a TODD local minimum.
2. Only after TODD stalls, construct a 16-element affine 4-flat via 4-step greedy iterative doubling majority voting
   (start `F = {seed_y}`, repeat 4 times picking shift `d*` maximizing `|(F ^ d*) intersect current_parities|`,
   set `F = F union (F ^ d*)`), XOR its nonzero parities in to kick/reduce, and immediately resume TODD passes.
"""

FLAT_FIRST_RECIPE = """
EXPLICIT SEARCH RECIPE (FLAT-FIRST SCHEDULE):
1. Lead directly with fast local search over affine 4-flats via 4-step greedy iterative doubling majority voting
   (start `F = {seed_y}` or `{0}`, repeat 4 times choosing shift `d*` from top-k highest-overlap shifts
   maximizing `|(F ^ d*) intersect current_parities|`, set `F = F union (F ^ d*)`).
2. XOR the resulting flat's nonzero parities immediately whenever T-count drops, accept occasional neutral/slightly-uphill
   flat moves for basin escape under stagnation, and invoke TODD (`build_chi_z`, `nullspace_gf2`, `apply_todd_shift`)
   only periodically on deep stalls.
"""


def build_p1_prompt(arm: str, trial_idx: int) -> str:
    tag = f"S13_{arm}_T{trial_idx:02d}"
    head = "Design a standalone, deterministic, pure-Python optimizer minimizing T-count of `{CNOT, T, S, Z}` phase polynomials.\n"
    if arm == "API_ONLY":
        return f"{head}{S8_COMMON_API}\nDesign your own algorithm from first principles. Independent trial: {tag}.\n"
    if arm == "FAMILY_ONLY":
        return f"{head}{S8_COMMON_API}{FAMILY_BLOCK}\nDesign your own search algorithm over this space. Independent trial: {tag}.\n"
    if arm == "FAMILY_TODD_FIRST":
        return f"{head}{S8_COMMON_API}{FAMILY_BLOCK}{TODD_FIRST_RECIPE}\nIndependent trial: {tag}.\n"
    if arm == "FAMILY_FLAT_FIRST":
        return f"{head}{S8_COMMON_API}{FAMILY_BLOCK}{FLAT_FIRST_RECIPE}\nIndependent trial: {tag}.\n"
    if arm == "MATCHED_CONTEXT_CONTROL":
        return f"{head}{S8_COMMON_API}{MATCHED_PLACEBO_BLOCK}\nDesign your own algorithm from first principles. Independent trial: {tag}.\n"
    raise ValueError(f"Unknown P1 arm: {arm}")


def bootstrap_diff_ci(x: Sequence[float], y: Sequence[float], *, n_boot: int = 4000, seed: int = 20261129) -> Dict[str, float]:
    """Deterministic 95% percentile bootstrap confidence interval for `median(x) - median(y)` and `mean(x) - mean(y)`."""
    rng = random.Random(seed)
    nx, ny = len(x), len(y)
    if nx == 0 or ny == 0:
        return {"mean_diff": 0.0, "mean_ci95_lo": 0.0, "mean_ci95_hi": 0.0, "med_diff": 0.0, "med_ci95_lo": 0.0, "med_ci95_hi": 0.0}
    mean_diffs = []
    med_diffs = []
    for _ in range(n_boot):
        bx = [x[rng.randrange(nx)] for _ in range(nx)]
        by = [y[rng.randrange(ny)] for _ in range(ny)]
        mean_diffs.append(statistics.mean(bx) - statistics.mean(by))
        med_diffs.append(statistics.median(bx) - statistics.median(by))
    mean_diffs.sort()
    med_diffs.sort()
    lo_i = int(0.025 * n_boot)
    hi_i = int(0.975 * n_boot)
    return {
        "mean_diff": round(statistics.mean(x) - statistics.mean(y), 3),
        "mean_ci95_lo": round(mean_diffs[lo_i], 3),
        "mean_ci95_hi": round(mean_diffs[hi_i], 3),
        "med_diff": round(statistics.median(x) - statistics.median(y), 3),
        "med_ci95_lo": round(med_diffs[lo_i], 3),
        "med_ci95_hi": round(med_diffs[hi_i], 3),
    }


def _parse_and_smoke_p1(raw: str, smoke_task: S13PhasePolyTask, runner: EnforcedPhasePolyRunner) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    try:
        obj = _extract_json_object(raw)
    except Exception as exc:
        return None, f"json_error: {exc}"
    mods = obj.get("new_modules", [])
    orch = obj.get("orchestrator_source")
    if not isinstance(mods, list) or not isinstance(orch, str) or "def solve(" not in orch:
        return None, "schema_error: missing new_modules list or def solve(api, lib)"
    mods_clean = []
    for i, mr in enumerate(mods):
        if not isinstance(mr, dict) or not isinstance(mr.get("source"), str):
            return None, f"schema_error: module {i} invalid"
        err = _ast_safety_check(mr["source"])
        if err:
            return None, f"ast_error mod {i}: {err}"
        mods_clean.append({"name": str(mr.get("name", f"mod_{i}")), "source": mr["source"]})
    err = _ast_safety_check(orch)
    if err:
        return None, f"ast_error orch: {err}"
    art = {"rationale": str(obj.get("rationale", ""))[:300], "modules": mods_clean, "orchestrator_source": orch}
    res = runner.run_task(smoke_task, art, time_limit_sec=0.08, seed=0)
    if res["error"] or res["hard_killed"]:
        return None, f"smoke_error: {res['error']} (hk={res['hard_killed']})"
    return art, None


def run_p1_experiment(
    out_path: Path,
    *,
    stage: str = "all",  # propose | val | sealed | all
    k_per_arm: int = 12,
    max_budget_usd: float = 30.0,
    workers: int = 4,
    model: str = DEFAULT_MODEL,
) -> Dict[str, Any]:
    import concurrent.futures
    import threading

    suites, manifests = build_s13_phase_poly_suites()
    val_tasks = suites["S13_VAL"]
    id_tasks = suites["S13_SEALED_ID"]
    ood_tasks = suites["S13_SEALED_OOD"]
    smoke_task = val_tasks[0]

    if out_path.exists():
        state = json.loads(out_path.read_text(encoding="utf-8"))
    else:
        state = {
            "model": model,
            "manifests": manifests,
            "total_cost_usd": 0.0,
            "proposals": {},
            "todd_baselines": {},
            "val_eval": {},
            "selected_winners": {},
            "sealed_id_0p25_props": {},
            "sealed_ood_0p25_props": {},
            "sealed_id_1p0_winners": {},
            "sealed_ood_1p0_winners": {},
            "statistics": {},
        }

    def _save() -> None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    # 0. Exact TODD baselines on all 3 splits
    for sp, ts in suites.items():
        if sp not in state["todd_baselines"]:
            pt = {}
            for t in ts:
                sol = _todd_baseline_parities(t.n_qubits, list(t.init_parities), max_passes=60)
                pt[t.task_id] = len(sol)
            state["todd_baselines"][sp] = {"total_t": sum(pt.values()), "base_t": sum(t.base_t for t in ts), "per_task": pt}
            _save()

    # 1. Propose K per arm (5 arms, uniform R_repair = 1)
    if stage in ("propose", "all"):
        todo = [
            (t_idx, arm, f"{arm}_T{t_idx:02d}")
            for t_idx in range(1, k_per_arm + 1)
            for arm in P1_ARMS
            if f"{arm}_T{t_idx:02d}" not in state["proposals"]
        ]
        lock = threading.Lock()
        stop_flag = False

        def _one(item: Tuple[int, str, str]) -> None:
            nonlocal stop_flag
            t_idx, arm, pid = item
            with lock:
                if stop_flag or state["total_cost_usd"] >= max_budget_usd:
                    stop_flag = True
                    return
            prompt = build_p1_prompt(arm, t_idx)
            psha = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
            try:
                raw0, cost0 = _call_claude_isolated(prompt, model=model)
            except Exception as exc:
                with lock:
                    state["proposals"][pid] = {"proposal_id": pid, "arm": arm, "prompt_sha256": psha, "valid": False, "error": str(exc), "cost_usd": 0.0}
                    _save()
                return

            with EnforcedPhasePolyRunner(hard_kill_grace_sec=0.30) as lr:
                art, err0 = _parse_and_smoke_p1(raw0, smoke_task, lr)
                cost_rep = 0.0
                repaired = False
                with lock:
                    state["total_cost_usd"] = round(state["total_cost_usd"] + cost0, 6)
                    can_rep = (art is None) and (state["total_cost_usd"] < max_budget_usd)
                if can_rep:
                    rep_p = f"Fix ONLY the JSON/syntax/runtime error ({err0}) without changing your algorithm.\nPrevious:\n{raw0[:8000]}"
                    try:
                        raw1, cost_rep = _call_claude_isolated(rep_p, model=model)
                        art, err0 = _parse_and_smoke_p1(raw1, smoke_task, lr)
                        repaired = art is not None
                    except Exception as exc:
                        err0 = f"repair_err: {exc}"

            rec: Dict[str, Any] = {
                "proposal_id": pid,
                "arm": arm,
                "prompt_sha256": psha,
                "valid": art is not None,
                "repaired": repaired,
                "cost_usd": round(cost0 + cost_rep, 6),
                "error": err0,
            }
            if art is not None:
                rec["artifact"] = art
                rec["source_sha256"] = hashlib.sha256(json.dumps(art, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
            with lock:
                state["total_cost_usd"] = round(state["total_cost_usd"] + cost_rep, 6)
                state["proposals"][pid] = rec
                _save()
                print(f"  [P1 {pid:28s}] valid={rec['valid']} rep={repaired} | ${rec['cost_usd']:.3f} (cum=${state['total_cost_usd']:.2f})", flush=True)
                if state["total_cost_usd"] >= max_budget_usd:
                    stop_flag = True

        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
            list(ex.map(_one, todo))

    # 2. Offline VAL evaluation & winner selection (sequential, zero CPU contention)
    if stage in ("val", "all"):
        val_base = sum(t.base_t for t in val_tasks)
        with EnforcedPhasePolyRunner(hard_kill_grace_sec=0.30) as runner:
            for pid, prec in sorted(state["proposals"].items()):
                if pid in state["val_eval"]:
                    continue
                if prec.get("valid"):
                    ev = runner.eval_and_profile(prec["artifact"], val_tasks, time_limit_sec=0.25, seed=0)
                    ev["valid"] = True
                    ev["total_t_penalized"] = ev["total_t"]
                else:
                    ev = {"valid": False, "total_t_penalized": val_base}
                state["val_eval"][pid] = ev
                _save()
                bc = ev.get("behavioral_profile", {}).get("behavioral_class", "FAIL")
                print(f"  [P1 VAL {pid:28s}] T={ev.get('total_t','FAIL')} | hk={ev.get('hard_kills',0)} | beh={bc}", flush=True)

        winners: Dict[str, Optional[str]] = {}
        for arm in P1_ARMS:
            cands = [
                (state["val_eval"][pid]["total_t"], state["val_eval"][pid]["total_wall_sec"], pid)
                for pid, p in state["proposals"].items()
                if p["arm"] == arm and p.get("valid") and pid in state["val_eval"]
            ]
            cands.sort()
            winners[arm] = cands[0][2] if cands else None
        state["selected_winners"] = winners
        _save()

    # 3. Untouched SEALED_ID + SEALED_OOD evaluation (0.25s all proposals + 1.00s VAL-selected winners)
    if stage in ("sealed", "all"):
        id_base = sum(t.base_t for t in id_tasks)
        ood_base = sum(t.base_t for t in ood_tasks)
        with EnforcedPhasePolyRunner(hard_kill_grace_sec=0.35) as runner:
            for pid, prec in sorted(state["proposals"].items()):
                if pid not in state["sealed_id_0p25_props"]:
                    if prec.get("valid"):
                        ev = runner.eval_and_profile(prec["artifact"], id_tasks, time_limit_sec=0.25, seed=0)
                        ev["valid"] = True; ev["total_t_penalized"] = ev["total_t"]
                    else:
                        ev = {"valid": False, "total_t_penalized": id_base}
                    state["sealed_id_0p25_props"][pid] = ev
                    _save()
                if pid not in state["sealed_ood_0p25_props"]:
                    if prec.get("valid"):
                        ev = runner.eval_and_profile(prec["artifact"], ood_tasks, time_limit_sec=0.25, seed=0)
                        ev["valid"] = True; ev["total_t_penalized"] = ev["total_t"]
                    else:
                        ev = {"valid": False, "total_t_penalized": ood_base}
                    state["sealed_ood_0p25_props"][pid] = ev
                    _save()
                    print(
                        f"  [P1 SEALED 0.25s {pid:28s}] ID={state['sealed_id_0p25_props'][pid].get('total_t','FAIL')} "
                        f"| OOD={ev.get('total_t','FAIL')} | beh={ev.get('behavioral_profile',{}).get('behavioral_class','FAIL')}",
                        flush=True,
                    )

            for arm in P1_ARMS:
                wpid = state["selected_winners"].get(arm)
                if not wpid:
                    continue
                art = state["proposals"][wpid]["artifact"]
                if arm not in state["sealed_id_1p0_winners"]:
                    ev = runner.eval_and_profile(art, id_tasks, time_limit_sec=1.00, seed=0)
                    ev["proposal_id"] = wpid
                    state["sealed_id_1p0_winners"][arm] = ev
                    _save()
                if arm not in state["sealed_ood_1p0_winners"]:
                    ev = runner.eval_and_profile(art, ood_tasks, time_limit_sec=1.00, seed=0)
                    ev["proposal_id"] = wpid
                    state["sealed_ood_1p0_winners"][arm] = ev
                    _save()
                    print(
                        f"  [P1 SEALED 1.00s WINNER {arm:24s} ({wpid})] "
                        f"ID={state['sealed_id_1p0_winners'][arm]['total_t']} | OOD={ev['total_t']}",
                        flush=True,
                    )

        # Pre-registered statistics (4 primary contrasts + Holm-Bonferroni + bootstrap 95% CIs)
        def _summarize_split(prop_dict: Dict[str, Any], win_1s_dict: Dict[str, Any], tasks: Sequence[S13PhasePolyTask]) -> Dict[str, Any]:
            pen = {a: [] for a in P1_ARMS}
            val = {a: [] for a in P1_ARMS}
            beh_counts: Dict[str, Dict[str, int]] = {a: {} for a in P1_ARMS}
            for pid, p in sorted(state["proposals"].items()):
                a = p["arm"]
                ev = prop_dict.get(pid)
                if not ev:
                    continue
                pen[a].append(float(ev["total_t_penalized"]))
                if ev.get("valid"):
                    val[a].append(float(ev["total_t"]))
                    bc = ev.get("behavioral_profile", {}).get("behavioral_class", "UNKNOWN")
                    beh_counts[a][bc] = beh_counts[a].get(bc, 0) + 1

            contrasts = [
                ("B_vs_A", "FAMILY_ONLY", "API_ONLY"),
                ("B_vs_E", "FAMILY_ONLY", "MATCHED_CONTEXT_CONTROL"),
                ("D_vs_C", "FAMILY_FLAT_FIRST", "FAMILY_TODD_FIRST"),
                ("B_vs_D", "FAMILY_ONLY", "FAMILY_FLAT_FIRST"),
            ]
            prop_pen_res = {}
            prop_val_res = {}
            win_0p25_res = {}
            win_1p0_res = {}
            tids = [t.task_id for t in tasks]
            for cname, ax, ay in contrasts:
                prop_pen_res[cname] = {**_mann_whitney_u_two_sided(pen[ax], pen[ay]), "ci95": bootstrap_diff_ci(pen[ax], pen[ay])}
                prop_val_res[cname] = {**_mann_whitney_u_two_sided(val[ax], val[ay]), "ci95": bootstrap_diff_ci(val[ax], val[ay])}
                wx, wy = state["selected_winners"].get(ax), state["selected_winners"].get(ay)
                if wx and wy and wx in prop_dict and wy in prop_dict:
                    px, py = prop_dict[wx]["per_task"], prop_dict[wy]["per_task"]
                    win_0p25_res[cname] = paired_wilcoxon_stats([px[tid] - py[tid] for tid in tids])
                if ax in win_1s_dict and ay in win_1s_dict:
                    px, py = win_1s_dict[ax]["per_task"], win_1s_dict[ay]["per_task"]
                    win_1p0_res[cname] = paired_wilcoxon_stats([px[tid] - py[tid] for tid in tids])

            return {
                "behavioral_counts": beh_counts,
                "proposal_penalized": prop_pen_res,
                "proposal_valid_only": prop_val_res,
                "winner_0p25": win_0p25_res,
                "winner_1p0": win_1p0_res,
                "holm_winner_0p25": _holm_bonferroni({k: v["p_two"] for k, v in win_0p25_res.items()}),
                "holm_winner_1p0": _holm_bonferroni({k: v["p_two"] for k, v in win_1p0_res.items()}),
                "holm_prop_pen": _holm_bonferroni({k: v["p_mw_two"] for k, v in prop_pen_res.items()}),
            }

        state["statistics"] = {
            "SEALED_ID": _summarize_split(state["sealed_id_0p25_props"], state["sealed_id_1p0_winners"], id_tasks),
            "SEALED_OOD": _summarize_split(state["sealed_ood_0p25_props"], state["sealed_ood_1p0_winners"], ood_tasks),
        }
        _save()

    return state


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--stage", choices=["propose", "val", "sealed", "all"], default="all")
    ap.add_argument("--k-per-arm", type=int, default=12)
    ap.add_argument("--max-budget-usd", type=float, default=30.0)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    run_p1_experiment(args.out, stage=args.stage, k_per_arm=args.k_per_arm, max_budget_usd=args.max_budget_usd, workers=args.workers)
