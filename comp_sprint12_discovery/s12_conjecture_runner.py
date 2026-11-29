"""Sprint 12 — Autonomous Trace-Grounded Conjecture & Ablation Runner (Priorities 4 & 5).

Feeds ONLY neutral `DEV` failure-landscape traces (`s12_failure_trace_v1`) to the model (zero named
algorithms or textbook hints). For each autonomous cycle, the model must output:
  1. `observation_trace_ids` (grounded in actual DEV trace IDs),
  2. `hypothesis_statement` (falsifiable structural proposition),
  3. `formal_predicate_source` (`def check_instance(inst) -> bool`) + optional `z3_certificate_source`,
  4. `unseen_predictions`,
  5. `counterexample_search_spec` + optional `candidate_modification_spec` (presence-vs-absence
     modified solver source to ablate under equalized externally enforced wall-clock deadlines!).

Every hypothesis is independently adjudicated by `verify_conjecture` (strict 5-state epistemic
taxonomy: `FALSIFIED`, `EMPIRICALLY_SUPPORTED`, `FINITE_DOMAIN_EXHAUSTIVE`, `PROVEN`, `UNRESOLVED`),
recorded in an immutable SHA-256 `ProvenanceLedger`, and any candidate modification is ablated
against unmodified `AIH2024_ADAPTIVE` / `KM2023_REF` on `VAL` (and confirmed on `SEALED_TEST` only
if it passes `VAL`).
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from comp_sprint3.sprint3_runner import paired_wilcoxon_stats
from comp_sprint12_discovery.s12_benchmarks import build_s12_benchmarks
from comp_sprint12_discovery.s12_conjecture_verifier import (
    ConjectureSubmission,
    ProvenanceLedger,
    verify_conjecture,
)
from comp_sprint12_discovery.s12_four_arm_runner import (
    COMMON_API_SPEC,
    DEFAULT_MODEL,
    _call_claude_isolated,
    _eval_solver_on_split,
    _extract_json_object,
    _load_dev_trace_bundles,
    _parse_and_smoke_validate,
)
from comp_sprint12_discovery.s12_timing import EnforcedWallClockRunner


def build_conjecture_prompt(trace_blob: str, trace_ids: List[str], cycle_idx: int, prior_verdicts: List[Dict[str, Any]]) -> str:
    history_block = ""
    if prior_verdicts:
        compact_hist = [
            {
                "hypothesis_id": v["hypothesis_id"],
                "statement": v["hypothesis_statement"][:160],
                "verdict": v["verifier_receipt"]["status"],
                "reason": v["verifier_receipt"]["reason"][:140],
            }
            for v in prior_verdicts[-6:]
        ]
        history_block = (
            "\nPRIOR TESTED HYPOTHESES & MACHINE VERDICTS (do NOT repeat falsified or identical claims; refine or explore a new structural phenomenon):\n"
            f"```json\n{json.dumps(compact_hist, indent=2)}\n```\n"
        )

    return (
        "You are participating in an autonomous, verifier-checked mathematical investigation of search failures "
        "on F_2 bilinear 3-tensor decompositions.\n\n"
        "NEUTRAL EMPIRICAL FAILURE TRACES FROM STALLED SEARCHES (DEV split):\n"
        f"```json\n{trace_blob}\n```\n"
        f"{history_block}\n"
        "YOUR TASK (Cycle " + f"{cycle_idx:02d}" + "):\n"
        "Examine the raw observables in the traces above (rank decay, flip_degree collapse, mode_singleton_frac, "
        "mode_entropy, stagnation_steps, restarts, escape events) and propose ONE concrete, falsifiable structural "
        "hypothesis about F_2 tensor decompositions or their transition graph, PLUS an optional solver modification "
        "if justified by your hypothesis.\n\n"
        "AVAILABLE VARIABLES INSIDE `check_instance(inst: dict) -> bool`:\n"
        "  - `inst['na']`, `inst['nb']`, `inst['nc']`: int dims\n"
        "  - `inst['terms']`: list[tuple[int, int, int]] reduced decomposition\n"
        "  - `inst['rank']`: int = len(terms)\n"
        "  - `inst['tensor_mask']`: int exact tensor bitmask\n"
        "  - `inst['flip_degree']`: int exact count of flippable pairs\n"
        "  - Helpers in scope: `reduce_bilinear_terms`, `tensor_mask_from_terms`, `verify_bilinear_decomp`, `flip_degree`, `BilinearTensorF2`.\n\n"
        "OPTIONAL Z3 FORMAL PROOF CERTIFICATE:\n"
        "  - If your hypothesis is a universally quantified Boolean/F_2 algebraic identity provable by Z3, you may supply\n"
        "    `z3_certificate_source` defining `def build_negated_claim(z3): return [...]` where UNSAT proves the claim.\n"
        "    Otherwise set `z3_certificate_source` to null.\n\n"
        "OPTIONAL CANDIDATE SOLVER MODIFICATION (`candidate_modification_spec`):\n"
        "  - If your hypothesis suggests a concrete algorithmic modification, supply an object with keys:\n"
        "    `description`, `new_modules` (list of `{name, rationale, source}`), and `orchestrator_source` (`def solve(api, lib, budget)`).\n"
        "  - Otherwise set `candidate_modification_spec` to null.\n"
        f"{COMMON_API_SPEC}\n"
        "OUTPUT FORMAT — Return ONLY a single valid JSON object inside ```json ... ``` with exact keys:\n"
        "{\n"
        f"  \"observation_trace_ids\": {json.dumps(trace_ids)},\n"
        "  \"hypothesis_statement\": \"clear falsifiable mathematical/structural claim\",\n"
        "  \"formal_predicate_source\": \"def check_instance(inst):\\n    ...\\n    return True\",\n"
        "  \"unseen_predictions\": [\"prediction 1\", \"prediction 2\"],\n"
        "  \"counterexample_search_spec\": {\"num_trials\": 400, \"na\": 5, \"nb\": 5, \"nc\": 5, \"min_rank\": 3, \"max_rank\": 14},\n"
        "  \"z3_certificate_source\": null,\n"
        "  \"candidate_modification_spec\": null\n"
        "}\n"
    )


def run_autonomous_conjecture_loop(
    out_path: Path,
    *,
    num_cycles: int = 8,
    max_budget_usd: float = 5.0,
    val_time_sec: float = 0.25,
    model: str = DEFAULT_MODEL,
) -> Dict[str, Any]:
    real_blob, _, real_ids, _ = _load_dev_trace_bundles()
    suites, _ = build_s12_benchmarks()
    val_tasks = suites["VAL"]

    if out_path.exists():
        state = json.loads(out_path.read_text(encoding="utf-8"))
    else:
        state = {"model": model, "total_cost_usd": 0.0, "cycles": [], "val_baselines": {}, "provenance": {}}

    ledger = ProvenanceLedger()
    obs_node = ledger.add_node(
        node_id="obs_dev_traces",
        kind="OBSERVATION",
        parent_ids=[],
        payload={"trace_ids": real_ids},
        metadata={"schema": "s12_failure_trace_v1"},
    )

    with EnforcedWallClockRunner(hard_kill_grace_sec=0.25) as runner:
        for bname in ("KM2023_REF", "AIH2024_ADAPTIVE"):
            if bname not in state["val_baselines"]:
                state["val_baselines"][bname] = _eval_solver_on_split(
                    runner, val_tasks, solver_kind="builtin", solver_name=bname, time_limit_sec=val_time_sec, seeds=(0, 1, 2)
                )
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

        for c_idx in range(len(state["cycles"]) + 1, num_cycles + 1):
            if state["total_cost_usd"] >= max_budget_usd:
                print(f"[CONJECTURE BUDGET CAP: ${state['total_cost_usd']:.2f} >= ${max_budget_usd:.2f}] Stopping.", flush=True)
                break
            hid = f"s12_hyp_{c_idx:02d}"
            prompt = build_conjecture_prompt(real_blob, real_ids, c_idx, state["cycles"])
            t0 = time.perf_counter()
            try:
                raw, cost = _call_claude_isolated(prompt, model=model)
                state["total_cost_usd"] = round(state["total_cost_usd"] + cost, 6)
                obj = _extract_json_object(raw)
            except Exception as exc:
                state["cycles"].append(
                    {
                        "hypothesis_id": hid,
                        "hypothesis_statement": "(parse_or_cli_error)",
                        "cost_usd": 0.0,
                        "verifier_receipt": {"hypothesis_id": hid, "status": "UNRESOLVED", "reason": str(exc)},
                    }
                )
                out_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
                print(f"  [{hid}] ERROR: {exc}", flush=True)
                continue

            obs_ids = tuple(str(x) for x in obj.get("observation_trace_ids", []) if str(x) in real_ids)
            sub = ConjectureSubmission(
                hypothesis_id=hid,
                observation_trace_ids=obs_ids,
                hypothesis_statement=str(obj.get("hypothesis_statement", "")),
                formal_predicate_source=str(obj.get("formal_predicate_source", "")),
                unseen_predictions=tuple(str(x) for x in obj.get("unseen_predictions", [])),
                counterexample_search_spec=dict(obj.get("counterexample_search_spec") or {}),
                candidate_modification_spec=obj.get("candidate_modification_spec"),
                z3_certificate_source=obj.get("z3_certificate_source"),
            )
            receipt = verify_conjecture(sub, seed=20261129 + c_idx)

            # Optional ablation on VAL if hypothesis was NOT falsified/unresolved AND includes a candidate solver
            ablation: Optional[Dict[str, Any]] = None
            mod_spec = obj.get("candidate_modification_spec")
            if receipt["status"] in ("EMPIRICALLY_SUPPORTED", "FINITE_DOMAIN_EXHAUSTIVE", "PROVEN") and isinstance(mod_spec, dict):
                fake_raw = "```json\n" + json.dumps(
                    {
                        "rationale": mod_spec.get("description", ""),
                        "new_modules": mod_spec.get("new_modules", []),
                        "orchestrator_source": mod_spec.get("orchestrator_source", ""),
                    }
                ) + "\n```"
                art, err = _parse_and_smoke_validate(fake_raw, runner)
                if art is not None:
                    ev = _eval_solver_on_split(runner, val_tasks, solver_kind="source", artifact=art, time_limit_sec=val_time_sec, seeds=(0, 1, 2))
                    tids = [t.task_id for t in val_tasks]
                    aih_val = state["val_baselines"]["AIH2024_ADAPTIVE"]
                    w_aih = paired_wilcoxon_stats([ev["per_task"][tid] - aih_val["per_task"][tid] for tid in tids])
                    ablation = {"valid": True, "val_total_rank": ev["total_rank"], "aih2024_val_total": aih_val["total_rank"], "vs_aih2024": w_aih, "wall_sec": ev["total_wall_sec"]}
                else:
                    ablation = {"valid": False, "error": err}

            cycle_rec = {
                "hypothesis_id": hid,
                "cost_usd": round(cost, 6),
                "elapsed_sec": round(time.perf_counter() - t0, 2),
                "observation_trace_ids": list(obs_ids),
                "hypothesis_statement": sub.hypothesis_statement,
                "unseen_predictions": list(sub.unseen_predictions),
                "verifier_receipt": receipt,
                "ablation_val": ablation,
                "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
            }
            state["cycles"].append(cycle_rec)

            # Record full hash-linked provenance chain
            p_node = ledger.add_node(node_id=f"prompt_{hid}", kind="PROMPT", parent_ids=[obs_node.node_id], payload={"sha": cycle_rec["prompt_sha256"]})
            h_node = ledger.add_node(node_id=f"hyp_{hid}", kind="HYPOTHESIS", parent_ids=[p_node.node_id], payload={"stmt": sub.hypothesis_statement, "pred": sub.formal_predicate_source})
            ledger.add_node(node_id=f"ver_{hid}", kind="VERIFIER_RECEIPT", parent_ids=[h_node.node_id], payload=receipt)

            state["provenance"] = ledger.to_dict()
            out_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
            print(
                f"  [{hid}] {receipt['status']:24s} | checks={receipt.get('checks_run',0):4d} | ${cost:.3f} "
                f"| ablation={(ablation['val_total_rank'] if ablation and ablation.get('valid') else 'none')} | {sub.hypothesis_statement[:90]}",
                flush=True,
            )

    return state


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--cycles", type=int, default=8)
    ap.add_argument("--max-budget-usd", type=float, default=5.0)
    args = ap.parse_args()
    run_autonomous_conjecture_loop(args.out, num_cycles=args.cycles, max_budget_usd=args.max_budget_usd)
