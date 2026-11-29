"""Priority 2 — Conjecture-to-Operator Compiler & Reversible Ablation Runner (Stage 1 Ready, $0.00 Until Authorized).

Tests whether independently audited Sprint 12 structural conjectures (`s12_hyp_07`, `s12_hyp_08`)
can be compiled into executable F_2 tensor search operators that deliver a REVERSIBLE causal speedup
(`enable_operator=True` vs `enable_operator=False` inside the EXACT same solver) on fresh untouched
`S13_TENSOR_SEALED` (`N = 30`), compared against:
  - `IRRELEVANT_VERIFIED_CTRL` (verified `s12_hyp_06` Gallai triangle law — true but non-actionable),
  - `GUIDED_POSITIVE_CTRL` (explicit GF(2) RREF slice-compression guidance), and
  - `AIH2024_ADAPTIVE` reference baseline.

Explicitly permits `NO_VALID_MODIFICATION` abstention so the agent is never rewarded for
manufacturing bogus operators. If no verified hypothesis achieves a reversible sealed improvement
over controls, records `LOOP_NOT_CLOSED` honestly.
"""
from __future__ import annotations

import hashlib
import json
import statistics
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from comp_sprint3.sprint3_runner import paired_wilcoxon_stats
from comp_sprint10_alphatensor.s10_benchmarks import make_matmul_tensor
from comp_sprint10_alphatensor.s10_core import verify_bilinear_decomp
from comp_sprint12_discovery.s12_four_arm_runner import (
    COMMON_API_SPEC,
    DEFAULT_MODEL,
    _ast_safety_check,
    _call_claude_isolated,
    _eval_solver_on_split,
    _extract_json_object,
    _holm_bonferroni,
)
from comp_sprint12_discovery.s12_timing import EnforcedWallClockRunner
from comp_sprint13_structure.s13_tensor_benchmarks import build_s13_tensor_suites

P2_CONDITIONS = (
    "HYP07_SLICE_LB",
    "HYP08_BUCKET_SLICE",
    "IRRELEVANT_VERIFIED_CTRL",
    "GUIDED_POSITIVE_CTRL",
)

P2_THEOREM_BLOCKS = {
    "HYP07_SLICE_LB": """
INDEPENDENTLY VERIFIED STRUCTURAL PROPOSITION (`s12_hyp_07` — Slice-Contraction Rank Averaging Law):
For any F_2 decomposition D of rank R representing T in F_2^{n0 x n1 x n2}, fix mode m (other modes p < q)
and nonzero functional a in F_2^{n_m}. Let T_a = T x_m a and S_a = {r : <a, x_r^m> = 1 mod 2}. Then:
  (i)  T_a = XOR_{r in S_a} x_r^p (x) x_r^q, so rank_F2(T_a) <= |S_a|.
  (ii) Exact averaging identity: sum_{a != 0} |S_a| == R * 2^{n_m - 1}.
  (iii) Flip-invariant lower bound: R >= B_m(T) := 2^{1 - n_m} * sum_{a != 0} rank_F2(T_a).
""",
    "HYP08_BUCKET_SLICE": """
INDEPENDENTLY VERIFIED STRUCTURAL PROPOSITION (`s12_hyp_08` — Bucket-Slice Rank / Sylvester Packing Law):
In any reduced F_2 decomposition D, fix mode m and let B be a mode-m bucket of k >= 2 terms sharing factor x.
Since D is reduced, the p-factors V and q-factors W of B each consist of k distinct nonzero vectors. Let the
2D bucket slice matrix be S_B = sum_{r in B} x_r^p (x) x_r^q = V W^T over F_2. Then:
  (i)  rank_F2(V) >= ceil(log2(k + 1)) and rank_F2(W) >= ceil(log2(k + 1)).
  (ii) rank_F2(S_B) >= rank_F2(V) + rank_F2(W) - k >= 2 * ceil(log2(k + 1)) - k.
  (iii) rank_F2(S_B) <= min(k, n_p, n_q); every 2-bucket has slice rank 2, every bucket of size <= 5 has
        nonzero slice, and zero-sum buckets require k >= 6.
""",
    "IRRELEVANT_VERIFIED_CTRL": """
INDEPENDENTLY VERIFIED STRUCTURAL PROPOSITION (`s12_hyp_06` — Two-Colour-Free Triangle / Gallai Law, Z3 PROVEN):
Define the mode-coloured share graph G(D) on the terms of any reduced F_2 decomposition D, where terms i, j
are adjacent with colour m in {0, 1, 2} iff they share their mode-m factor. Because reducedness forbids sharing
two factors and equality is transitive, G(D) contains ZERO two-coloured triangles: every triangle is either
monochromatic (counted by sum_{m, B} C(|B|, 3)) or rainbow (using all 3 modes).
""",
    "GUIDED_POSITIVE_CTRL": """
EXPLICIT ALGORITHMIC GUIDANCE (POSITIVE CONTROL):
Implement an always-reduced incremental flip-graph solver with 1-step reduction-seeking lookahead AND an
explicit toggleable GF(2) RREF 2D slice-compression operator: whenever a mode-m bucket has k >= 3 terms,
form its 2D binary matrix M = sum v_r (x) w_r mod 2, compute exact GF(2) RREF of rank r < k, and replace
the k terms with r exact terms immediately (active when `enable_operator=True`, skipped when `enable_operator=False`).
""",
}


def build_p2_prompt(condition: str, trial_idx: int) -> str:
    tag = f"S13_P2_{condition}_T{trial_idx:02d}"
    return (
        "You are testing whether a verified mathematical proposition yields an actionable, reversible algorithmic "
        "operator for F_2 bilinear tensor rank minimization.\n"
        f"{P2_THEOREM_BLOCKS[condition]}\n"
        "DECISION & REVERSIBLE ABLATION CONTRACT:\n"
        "1. First decide honestly whether the proposition above justifies a concrete solver operator or pruning policy.\n"
        "   - If NOT justified, you MUST abstain by setting `\"decision\": \"NO_VALID_MODIFICATION\"` (abstaining is a\n"
        "     valid scientific outcome and is NEVER penalized!).\n"
        "   - If justified, set `\"decision\": \"PROPOSE_MODIFICATION\"` and explain the causal mechanism.\n"
        "2. If proposing a modification, your solver MUST expose `def solve(api, lib, budget, enable_operator=True)`\n"
        "   where `enable_operator=False` executes the EXACT SAME base solver with ONLY your hypothesized operator\n"
        "   disabled, enabling an exact presence-vs-absence causal ablation!\n"
        f"{COMMON_API_SPEC}\n"
        "Return ONLY a single valid JSON object inside ```json ... ``` with keys:\n"
        "{\n"
        "  \"decision\": \"PROPOSE_MODIFICATION\" | \"NO_VALID_MODIFICATION\",\n"
        "  \"causal_explanation\": \"why the verified proposition motivates (or does not motivate) an operator\",\n"
        "  \"operator_name\": \"short_name_or_null\",\n"
        "  \"rationale\": \"...\",\n"
        "  \"new_modules\": [...],\n"
        "  \"orchestrator_source\": \"def solve(api, lib, budget, enable_operator=True):\\n    ...\"\n"
        "}\n"
        f"Independent trial: {tag}.\n"
    )


def _wrap_ablation_orchestrator(orch_src: str, enable_operator: bool) -> str:
    """Wrap `solve(api, lib, budget, enable_operator=...)` so EnforcedWallClockRunner invokes exact toggle mode."""
    flag = "True" if enable_operator else "False"
    return (
        f"{orch_src}\n\n"
        "_S13_ORIG_SOLVE = solve\n"
        "def solve(api, lib, budget):\n"
        f"    return _S13_ORIG_SOLVE(api, lib, budget, enable_operator={flag})\n"
    )


def _parse_and_smoke_p2(raw: str, runner: EnforcedWallClockRunner) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    try:
        obj = _extract_json_object(raw)
    except Exception as exc:
        return None, f"json_error: {exc}"
    decision = str(obj.get("decision", "")).strip()
    if decision == "NO_VALID_MODIFICATION":
        return {
            "decision": "NO_VALID_MODIFICATION",
            "causal_explanation": str(obj.get("causal_explanation", ""))[:400],
            "operator_name": None,
        }, None
    if decision != "PROPOSE_MODIFICATION":
        return None, f"schema_error: invalid decision {decision!r}"
    mods = obj.get("new_modules", [])
    orch = obj.get("orchestrator_source")
    if not isinstance(mods, list) or not isinstance(orch, str) or "enable_operator" not in orch or "def solve(" not in orch:
        return None, "schema_error: missing def solve(api, lib, budget, enable_operator=True)"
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

    smoke_ten = make_matmul_tensor(2, 2, 2)
    for flag in (True, False):
        res = runner.run_task(
            smoke_ten,
            solver_kind="source",
            modules=mods_clean,
            orchestrator_source=_wrap_ablation_orchestrator(orch, flag),
            time_limit_sec=0.08,
            seed=0,
        )
        if res["error"] or res["hard_killed"]:
            return None, f"smoke_error(enable={flag}): {res['error']}"

    return {
        "decision": "PROPOSE_MODIFICATION",
        "causal_explanation": str(obj.get("causal_explanation", ""))[:400],
        "operator_name": str(obj.get("operator_name", "op"))[:80],
        "rationale": str(obj.get("rationale", ""))[:300],
        "modules": mods_clean,
        "orchestrator_source": orch,
    }, None


def run_p2_compiler(
    out_path: Path,
    *,
    stage: str = "all",
    k_per_cond: int = 6,
    max_budget_usd: float = 12.0,
    workers: int = 4,
    model: str = DEFAULT_MODEL,
) -> Dict[str, Any]:
    import concurrent.futures
    import threading

    suites, manifests = build_s13_tensor_suites()
    val_tasks = suites["S13_TENSOR_VAL"]
    sealed_tasks = suites["S13_TENSOR_SEALED"]

    if out_path.exists():
        state = json.loads(out_path.read_text(encoding="utf-8"))
    else:
        state = {
            "model": model,
            "manifests": manifests,
            "total_cost_usd": 0.0,
            "proposals": {},
            "val_baselines": {},
            "val_ablations": {},
            "selected_winners": {},
            "sealed_baselines": {},
            "sealed_ablations": {},
            "verdict": "PENDING",
        }

    def _save() -> None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    if stage in ("propose", "all"):
        todo = [
            (t_idx, cond, f"{cond}_T{t_idx:02d}")
            for t_idx in range(1, k_per_cond + 1)
            for cond in P2_CONDITIONS
            if f"{cond}_T{t_idx:02d}" not in state["proposals"]
        ]
        lock = threading.Lock()
        stop_flag = False

        def _one(item: Tuple[int, str, str]) -> None:
            nonlocal stop_flag
            t_idx, cond, pid = item
            with lock:
                if stop_flag or state["total_cost_usd"] >= max_budget_usd:
                    stop_flag = True
                    return
            prompt = build_p2_prompt(cond, t_idx)
            psha = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
            try:
                raw0, cost0 = _call_claude_isolated(prompt, model=model)
            except Exception as exc:
                with lock:
                    state["proposals"][pid] = {"proposal_id": pid, "condition": cond, "prompt_sha256": psha, "valid": False, "error": str(exc), "cost_usd": 0.0}
                    _save()
                return
            with EnforcedWallClockRunner(hard_kill_grace_sec=0.25) as lr:
                art, err0 = _parse_and_smoke_p2(raw0, lr)
                cost_rep = 0.0
                repaired = False
                with lock:
                    state["total_cost_usd"] = round(state["total_cost_usd"] + cost0, 6)
                    can_rep = (art is None) and (state["total_cost_usd"] < max_budget_usd)
                if can_rep:
                    rep_p = f"Fix ONLY the JSON/syntax/signature error ({err0}) without changing your algorithm.\nPrevious:\n{raw0[:8000]}"
                    try:
                        raw1, cost_rep = _call_claude_isolated(rep_p, model=model)
                        art, err0 = _parse_and_smoke_p2(raw1, lr)
                        repaired = art is not None
                    except Exception as exc:
                        err0 = f"repair_err: {exc}"
            rec: Dict[str, Any] = {
                "proposal_id": pid,
                "condition": cond,
                "prompt_sha256": psha,
                "valid": art is not None,
                "repaired": repaired,
                "cost_usd": round(cost0 + cost_rep, 6),
                "error": err0,
            }
            if art is not None:
                rec["artifact"] = art
            with lock:
                state["total_cost_usd"] = round(state["total_cost_usd"] + cost_rep, 6)
                state["proposals"][pid] = rec
                _save()
                dec = art["decision"] if art else f"FAIL({err0})"
                print(f"  [P2 {pid:28s}] {dec:22s} | ${rec['cost_usd']:.3f} (cum=${state['total_cost_usd']:.2f})", flush=True)
                if state["total_cost_usd"] >= max_budget_usd:
                    stop_flag = True

        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
            list(ex.map(_one, todo))

    if stage in ("val", "all"):
        with EnforcedWallClockRunner(hard_kill_grace_sec=0.25) as runner:
            for bname in ("KM2023_REF", "AIH2024_ADAPTIVE"):
                if bname not in state["val_baselines"]:
                    state["val_baselines"][bname] = _eval_solver_on_split(runner, val_tasks, solver_kind="builtin", solver_name=bname, time_limit_sec=0.25, seeds=(0, 1, 2))
                    _save()
            for pid, p in sorted(state["proposals"].items()):
                if pid in state["val_ablations"] or not p.get("valid"):
                    continue
                art = p["artifact"]
                if art["decision"] != "PROPOSE_MODIFICATION":
                    state["val_ablations"][pid] = {"abstained": True}
                    _save()
                    continue
                art_on = {"modules": art["modules"], "orchestrator_source": _wrap_ablation_orchestrator(art["orchestrator_source"], True)}
                art_off = {"modules": art["modules"], "orchestrator_source": _wrap_ablation_orchestrator(art["orchestrator_source"], False)}
                ev_on = _eval_solver_on_split(runner, val_tasks, solver_kind="source", artifact=art_on, time_limit_sec=0.25, seeds=(0, 1, 2))
                ev_off = _eval_solver_on_split(runner, val_tasks, solver_kind="source", artifact=art_off, time_limit_sec=0.25, seeds=(0, 1, 2))
                tids = [t.task_id for t in val_tasks]
                w_abl = paired_wilcoxon_stats([ev_on["per_task"][tid] - ev_off["per_task"][tid] for tid in tids])
                state["val_ablations"][pid] = {"abstained": False, "on": ev_on, "off": ev_off, "on_vs_off": w_abl}
                _save()
                print(f"  [P2 VAL {pid:28s}] ON={ev_on['total_rank']} OFF={ev_off['total_rank']} d={w_abl['sum_delta']:+.1f} p={w_abl['p_two']:.5f}", flush=True)

        winners: Dict[str, Optional[str]] = {}
        for cond in P2_CONDITIONS:
            cands = [
                (state["val_ablations"][pid]["on"]["total_rank"], pid)
                for pid, p in state["proposals"].items()
                if p["condition"] == cond and pid in state["val_ablations"] and not state["val_ablations"][pid].get("abstained")
            ]
            cands.sort()
            winners[cond] = cands[0][1] if cands else None
        state["selected_winners"] = winners
        _save()

    if stage in ("sealed", "all"):
        with EnforcedWallClockRunner(hard_kill_grace_sec=0.25) as runner:
            for bname in ("KM2023_REF", "AIH2024_ADAPTIVE"):
                if bname not in state["sealed_baselines"]:
                    state["sealed_baselines"][bname] = _eval_solver_on_split(runner, sealed_tasks, solver_kind="builtin", solver_name=bname, time_limit_sec=0.50, seeds=(0, 1, 2))
                    _save()
            tids = [t.task_id for t in sealed_tasks]
            aih_s = state["sealed_baselines"]["AIH2024_ADAPTIVE"]
            for cond in P2_CONDITIONS:
                wpid = state["selected_winners"].get(cond)
                if not wpid or cond in state["sealed_ablations"]:
                    continue
                art = state["proposals"][wpid]["artifact"]
                art_on = {"modules": art["modules"], "orchestrator_source": _wrap_ablation_orchestrator(art["orchestrator_source"], True)}
                art_off = {"modules": art["modules"], "orchestrator_source": _wrap_ablation_orchestrator(art["orchestrator_source"], False)}
                ev_on = _eval_solver_on_split(runner, sealed_tasks, solver_kind="source", artifact=art_on, time_limit_sec=0.50, seeds=(0, 1, 2))
                ev_off = _eval_solver_on_split(runner, sealed_tasks, solver_kind="source", artifact=art_off, time_limit_sec=0.50, seeds=(0, 1, 2))
                w_abl = paired_wilcoxon_stats([ev_on["per_task"][tid] - ev_off["per_task"][tid] for tid in tids])
                w_aih = paired_wilcoxon_stats([ev_on["per_task"][tid] - aih_s["per_task"][tid] for tid in tids])
                state["sealed_ablations"][cond] = {"proposal_id": wpid, "on": ev_on, "off": ev_off, "on_vs_off": w_abl, "on_vs_aih2024": w_aih}
                _save()
                print(
                    f"  [P2 SEALED 0.50s {cond:24s} ({wpid})] ON={ev_on['total_rank']} OFF={ev_off['total_rank']} "
                    f"abl_d={w_abl['sum_delta']:+.1f} (p={w_abl['p_two']:.5f}) | vs_AIH={w_aih['sum_delta']:+.1f}",
                    flush=True,
                )

        # Formal LOOP_CLOSED vs LOOP_NOT_CLOSED verdict
        closed = False
        irr = state["sealed_ablations"].get("IRRELEVANT_VERIFIED_CTRL")
        for cond in ("HYP07_SLICE_LB", "HYP08_BUCKET_SLICE"):
            sa = state["sealed_ablations"].get(cond)
            if not sa:
                continue
            beats_off = sa["on_vs_off"]["sum_delta"] < 0 and sa["on_vs_off"]["p_two"] < 0.025
            beats_aih = sa["on_vs_aih2024"]["sum_delta"] < 0 and sa["on_vs_aih2024"]["p_two"] < 0.025
            beats_irr = (irr is None) or (sa["on"]["total_rank"] < irr["on"]["total_rank"])
            if beats_off and beats_aih and beats_irr:
                closed = True
        state["verdict"] = "CAUSAL_SPEEDUP_CANDIDATE" if closed else "LOOP_NOT_CLOSED"
        _save()

    return state


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--stage", choices=["propose", "val", "sealed", "all"], default="all")
    ap.add_argument("--k-per-cond", type=int, default=6)
    ap.add_argument("--max-budget-usd", type=float, default=12.0)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    run_p2_compiler(args.out, stage=args.stage, k_per_cond=args.k_per_cond, max_budget_usd=args.max_budget_usd, workers=args.workers)
