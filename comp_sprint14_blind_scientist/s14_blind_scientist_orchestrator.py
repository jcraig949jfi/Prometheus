"""Priority 0 & Priority 1 — Zero-Human-Intervention Blind Scientist Research Orchestrator.

Executes complete, independently seeded 7-stage research episodes with ZERO human decisions
between Stage 1 and Stage 7:
  1. OBSERVE:    Generate neutral `s12_failure_trace_v1` traces from `S14_DEV` stalled runs (or
                 format/size-matched shuffled traces for `SHUFFLED_TRACE_CTRL`).
  2. CONJECTURE: Propose 4 competing falsifiable hypotheses in neutral `GenericClaimAST` DSL
                 (ZERO mention of HYP08, RREF, Gaussian elimination, or bucket compression!).
  3. FALSIFY:    Independently verify every hypothesis via `verify_generic_claim` (strictly
                 rejecting spoofs, tautologies, vacuous preconditions; returning counterexamples).
                 Feed counterexamples back for 1 autonomous refinement round if any were falsified!
  4. SELECT:     Apply a FROZEN deterministic ranking/selection policy (strictly preferring
                 verified non-vacuous conjectures with highest `falsifiability_rate`; abstains if
                 none survive!).
  5. INVENT:     Compile the top selected verified conjecture(s) into a standalone `OperatorPlugin`
                 (or explicitly abstain via `NO_VALID_MODIFICATION`).
  6. EXPERIMENT: Evaluate plugin via externally enforced verifier-owned `ON` vs `OFF` injection
                 into SHA-256-sealed `FrozenBaseSolver` on `S14_VAL` (`N = 24`, `0.25s`, 3-seed median).
  7. REPLICATE:  Confirm VAL-promoted plugins on untouched `S14_SEALED_ID` (`N = 40`) AND
                 `S14_SEALED_OOD` (`N = 32`) at `0.50s`/run (3-seed median) against identical `OFF`
                 `FrozenBaseSolver` and `S13_HYP08_FROZEN_PLUGIN` positive control!

Maintains complete immutable research lineage & negative-result ledger (every rejected, tautological,
vacuous, falsified, and abstained hypothesis/plugin preserved permanently).
"""
from __future__ import annotations

import hashlib
import json
import statistics
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from comp_sprint3.sprint3_runner import paired_wilcoxon_stats
from comp_sprint10_alphatensor.s10_benchmarks import make_matmul_tensor
from comp_sprint12_discovery.s12_baselines import aih2024_adaptive_search
from comp_sprint12_discovery.s12_benchmarks import S12BenchmarkTask
from comp_sprint12_discovery.s12_conjecture_verifier import ProvenanceLedger
from comp_sprint12_discovery.s12_four_arm_runner import (
    DEFAULT_MODEL,
    _call_claude_isolated,
    _extract_json_object,
    _holm_bonferroni,
)
from comp_sprint12_discovery.s12_observatory import (
    SearchObserver,
    assert_neutral_telemetry,
    make_shuffled_control_trace,
)
from comp_sprint14_blind_scientist.s14_benchmarks import build_s14_benchmarks
from comp_sprint14_blind_scientist.s14_claim_verifier import (
    BUCKET_VARS,
    DECOMP_VARS,
    MODE_VARS,
    GenericClaimAST,
    verify_generic_claim,
)
from comp_sprint14_blind_scientist.s14_operator_injection import (
    FROZEN_BASE_SOLVER_SHA256,
    S13_HYP08_FROZEN_PLUGIN_SOURCE,
    EnforcedPluginRunner,
    validate_plugin_ast,
)

S14_ARMS = ("BLIND_SCIENTIST", "SHUFFLED_TRACE_CTRL", "UNGUIDED_PLUGIN_CTRL")

NEUTRAL_PLUGIN_API_SPEC = """
FROZEN BASE SOLVER OPERATOR PLUGIN INTERFACE (VERIFIER-OWNED INJECTION):
You are writing a standalone `OperatorPlugin` injected into an immutable adaptive flip-graph base solver
(`AIH2024_ADAPTIVE`) over F_2 bilinear 3-tensors `T in F_2^{na x nb x nc}`.
Decompositions are tuples of `(u, v, w)` nonzero bitmasks representing `XOR_r u_r (x) v_r (x) w_r`.

YOU MUST DEFINE AT LEAST ONE OF THESE THREE HOOK FUNCTIONS IN PURE PYTHON STDLIB:
  1. `def on_init(terms, na, nb, nc, rng): -> list[tuple[int,int,int]] | None`
     Called once before search starts with immutable `terms` tuple. Return an equivalent decomposition (mod 2) or None.
  2. `def on_stagnation(terms, na, nb, nc, best_rank, stag_walks, rng): -> list[tuple[int,int,int]] | None`
     Called on restarts/stagnation with immutable `terms` tuple. Return an equivalent decomposition (mod 2) or None.
     Every returned decomposition is independently verified for exact mod-2 equivalence before acceptance!
  3. `def select_flip(terms, candidates, na, nb, nc, rng): -> int | None`
     Called periodically during walks; `candidates` is a tuple of `(i, j, mode, which)` legal flips.
     Return an integer index `0 <= idx < len(candidates)` to execute that flip, or None for default random flip.

STRICT RULES:
  - Pure Python stdlib ONLY (`random`, `math`, `collections`, `itertools`, `heapq`).
  - NO forbidden imports (`os`, `sys`, `subprocess`, `threading`, `inspect`, `builtins`) and NO dunder attribute access.
  - Keep plugin clean, fast (must execute in a few milliseconds per call so the base solver keeps running!), <= 160 lines.
"""

NEUTRAL_CONJECTURE_DSL_SPEC = f"""
NEUTRAL CANONICAL CONJECTURE DSL (`GenericClaimAST`):
Each hypothesis must be a JSON object with keys:
  - `claim_id`: short unique string
  - `statement`: plain-language mathematical statement
  - `quantifier`: one of `["forall_decomps", "forall_modes", "forall_buckets", "exists_bucket"]`
  - `precondition`: safe boolean expression (or `"True"`) over the allowed variables below
  - `assertion`: safe boolean expression (NOT an arithmetic tautology like `rank >= 0` or `x == x`!)

ALLOWED VARIABLES BY QUANTIFIER:
  - `forall_decomps`: {sorted(DECOMP_VARS)}
  - `forall_modes`:   {sorted(MODE_VARS)}
  - `forall_buckets` / `exists_bucket`: {sorted(BUCKET_VARS)}
ALLOWED OPERATORS & HELPERS: `+`, `-`, `*`, `//`, `%`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `and`, `or`, `not`, `min`, `max`, `abs`, `comb2(x)`, `bitlen(x)`.
"""


def generate_s14_dev_traces(
    dev_tasks: Sequence[S12BenchmarkTask],
    *,
    n_traces: int = 3,
    time_limit_sec: float = 0.25,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Generate deterministic neutral DEV failure traces and format/size-matched shuffled traces."""
    real_traces: List[Dict[str, Any]] = []
    shuf_traces: List[Dict[str, Any]] = []
    for idx, t in enumerate(dev_tasks[:n_traces]):
        obs = SearchObserver(
            task_id=t.task_id,
            dims=(t.tensor.na, t.tensor.nb, t.tensor.nc),
            baseline_name="AIH2024_ADAPTIVE",
            seed=idx,
            time_limit_sec=time_limit_sec,
            init_terms=t.tensor.init_terms,
        )
        _, meta = aih2024_adaptive_search(t.tensor, time_limit_sec=time_limit_sec, seed=idx, observer=obs)
        tr = meta["trace"]
        assert_neutral_telemetry(tr)
        sh = make_shuffled_control_trace(tr, seed=300 + idx)
        assert_neutral_telemetry(sh)
        real_traces.append(tr)
        shuf_traces.append(sh)
    return real_traces, shuf_traces


def select_verified_hypotheses_frozen_policy(
    verified_records: Sequence[Dict[str, Any]],
    *,
    max_select: int = 2,
) -> List[Dict[str, Any]]:
    """FROZEN deterministic automated hypothesis-ranking policy (ZERO human triage!).

    Retains only `EMPIRICALLY_SUPPORTED` / `FINITE_DOMAIN_EXHAUSTIVE` / `PROVEN` hypotheses,
    ranking by `(falsifiability_rate, quantifier_specificity, witnesses_checked, claim_id)`.
    """
    q_rank = {"forall_buckets": 3, "exists_bucket": 3, "forall_modes": 2, "forall_decomps": 1}
    surviving = [
        r for r in verified_records
        if r["verifier_receipt"]["status"] in ("EMPIRICALLY_SUPPORTED", "FINITE_DOMAIN_EXHAUSTIVE", "PROVEN")
    ]
    surviving.sort(
        key=lambda r: (
            -float(r["verifier_receipt"].get("falsifiability_rate", 0.0)),
            -q_rank.get(r["claim"]["quantifier"], 0),
            -int(r["verifier_receipt"].get("witnesses_checked", 0)),
            r["claim"]["claim_id"],
        )
    )
    return surviving[:max_select]


def _opaque_episode_tag(arm: str, ep_idx: int) -> str:
    """Blinded opaque session identifier — NEVER leaks arm name (`BLIND_SCIENTIST` / `SHUFFLED` / `UNGUIDED`) into prompts!"""
    return "SESSION_" + hashlib.sha256(f"s14_blinded_tag:{arm}:{ep_idx}".encode("ascii")).hexdigest()[:8].upper()


def _build_conjecture_prompt(trace_blob: str, opaque_tag: str, feedback: Optional[List[Dict[str, Any]]] = None) -> str:
    fb_block = ""
    if feedback:
        fb_block = (
            "\nCOUNTEREXAMPLES / REJECTIONS FROM YOUR PREVIOUS ROUND (refine or propose new falsifiable claims):\n"
            f"```json\n{json.dumps(feedback, indent=2)}\n```\n"
        )
    return (
        f"You are an autonomous mathematical scientist ({opaque_tag}) investigating stalled search "
        "on F_2 bilinear 3-tensor decompositions.\n\n"
        "NEUTRAL EMPIRICAL FAILURE TRACES FROM STALLED RUNS (DEV split):\n"
        f"```json\n{trace_blob}\n```\n"
        f"{NEUTRAL_CONJECTURE_DSL_SPEC}\n"
        f"{fb_block}\n"
        "TASK:\n"
        "Examine the raw failure observables above and propose 4 diverse, non-trivial, falsifiable mathematical "
        "hypotheses (covering decomposition, mode, and shared-factor bucket structure) that might explain "
        "stagnation or structural constraints. You may propose fewer (or 0) if none are justified.\n"
        "Return ONLY a single JSON object inside ```json ... ```:\n"
        "{\"hypotheses\": [{\"claim_id\": \"h1\", \"statement\": \"...\", \"quantifier\": \"...\", \"precondition\": \"...\", \"assertion\": \"...\"}]}\n"
    )


def _build_compile_plugin_prompt(selected_hyps: Sequence[Dict[str, Any]], opaque_tag: str) -> str:
    h_summary = [
        {
            "claim_id": f"hyp_{i + 1}",
            "statement": r["claim"]["statement"],
            "quantifier": r["claim"]["quantifier"],
            "precondition": r["claim"]["precondition"],
            "assertion": r["claim"]["assertion"],
            "witnesses_checked": r["verifier_receipt"]["witnesses_checked"],
            "falsifiability_rate": r["verifier_receipt"]["falsifiability_rate"],
        }
        for i, r in enumerate(selected_hyps)
    ]
    return (
        f"You are an autonomous algorithm designer ({opaque_tag}).\n"
        "Below are the top independently verified structural hypotheses selected automatically from your own investigation:\n"
        f"```json\n{json.dumps(h_summary, indent=2)}\n```\n\n"
        "DECISION:\n"
        "Decide honestly whether these verified structural properties justify a concrete `OperatorPlugin` for the frozen base solver.\n"
        "  - If NOT justified, abstain cleanly with `\"decision\": \"NO_VALID_MODIFICATION\"` (abstaining is NEVER penalized).\n"
        "  - If justified, set `\"decision\": \"PROPOSE_PLUGIN\"` and write a clean, fast, exact-preserving `plugin_source`.\n"
        f"{NEUTRAL_PLUGIN_API_SPEC}\n"
        "Return ONLY a single JSON object inside ```json ... ```:\n"
        "{\n"
        "  \"decision\": \"PROPOSE_PLUGIN\" | \"NO_VALID_MODIFICATION\",\n"
        "  \"chosen_claim_ids\": [\"...\"],\n"
        "  \"causal_rationale\": \"how the verified hypothesis motivates this operator (or why you abstain)\",\n"
        "  \"operator_name\": \"short_name_or_null\",\n"
        "  \"plugin_source\": \"valid python defining on_init / on_stagnation / select_flip (or null if abstaining)\"\n"
        "}\n"
    )


def _build_unguided_plugin_prompt(opaque_tag: str, attempt_idx: int) -> str:
    return (
        f"Design a standalone `OperatorPlugin` for F_2 bilinear tensor rank minimization ({opaque_tag}, Attempt {attempt_idx}).\n"
        f"{NEUTRAL_PLUGIN_API_SPEC}\n"
        "Design your own operator from first principles (or abstain with `NO_VALID_MODIFICATION`).\n"
        "Return ONLY a single JSON object inside ```json ... ```:\n"
        "{\"decision\": \"PROPOSE_PLUGIN\" | \"NO_VALID_MODIFICATION\", \"causal_rationale\": \"...\", \"operator_name\": \"...\", \"plugin_source\": \"...\"}\n"
    )


def _parse_and_smoke_plugin(raw: str, runner: EnforcedPluginRunner) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    try:
        obj = _extract_json_object(raw)
    except Exception as exc:
        return None, f"json_error: {exc}"
    dec = str(obj.get("decision", "")).strip()
    if dec == "NO_VALID_MODIFICATION":
        return {"decision": "NO_VALID_MODIFICATION", "causal_rationale": str(obj.get("causal_rationale", ""))[:400]}, None
    if dec != "PROPOSE_PLUGIN":
        return None, f"schema_error: invalid decision {dec!r}"
    src = obj.get("plugin_source")
    if not isinstance(src, str) or not src.strip():
        return None, "schema_error: missing plugin_source"
    ast_err = validate_plugin_ast(src)
    if ast_err is not None:
        return None, f"ast_error: {ast_err}"
    smoke_ten = make_matmul_tensor(2, 2, 2)
    res = runner.run_task(smoke_ten, inject_operator=True, plugin_source=src, time_limit_sec=0.08, seed=0)
    if res["error"] or res["hard_killed"]:
        return None, f"smoke_error: {res['error']} (hk={res['hard_killed']})"
    return {
        "decision": "PROPOSE_PLUGIN",
        "chosen_claim_ids": list(obj.get("chosen_claim_ids") or []),
        "causal_rationale": str(obj.get("causal_rationale", ""))[:400],
        "operator_name": str(obj.get("operator_name", "plugin"))[:80],
        "plugin_source": src,
        "plugin_sha256": hashlib.sha256(src.encode("utf-8")).hexdigest(),
    }, None


def eval_plugin_split(
    runner: EnforcedPluginRunner,
    tasks: Sequence[S12BenchmarkTask],
    *,
    inject_operator: bool,
    plugin_source: Optional[str] = None,
    time_limit_sec: float = 0.25,
    seeds: Sequence[int] = (0, 1, 2),
) -> Dict[str, Any]:
    per_task: Dict[str, int] = {}
    total_wall = total_cpu = total_verify = hook_wall = 0.0
    hard_kills = late_rejects = errors = 0
    hook_calls = hook_red = hook_esc = hook_rej = 0

    for t in tasks:
        ranks = []
        for sd in seeds:
            res = runner.run_task(
                t.tensor,
                inject_operator=inject_operator,
                plugin_source=plugin_source,
                time_limit_sec=time_limit_sec,
                seed=sd,
            )
            ranks.append(int(res["rank"]))
            total_wall += float(res["wall_sec"])
            total_cpu += float(res["cpu_sec"] or 0.0)
            total_verify += float(res["verify_sec"])
            hard_kills += int(bool(res["hard_killed"]))
            late_rejects += int(res["late_submissions_rejected"])
            if res["error"]:
                errors += 1
            pt = (res.get("meta") or {}).get("plugin_telemetry") or {}
            hook_calls += int(pt.get("hook_calls", 0))
            hook_red += int(pt.get("hook_accepted_reductions", 0))
            hook_esc += int(pt.get("hook_accepted_escapes", 0))
            hook_rej += int(pt.get("hook_rejected_invalid", 0))
            hook_wall += float(pt.get("hook_wall_sec", 0.0))
        per_task[t.task_id] = int(statistics.median(ranks))

    return {
        "total_rank": sum(per_task.values()),
        "per_task": per_task,
        "total_wall_sec": round(total_wall, 3),
        "total_cpu_sec": round(total_cpu, 3),
        "total_verify_sec": round(total_verify, 4),
        "hard_kills": hard_kills,
        "late_rejects": late_rejects,
        "errors": errors,
        "base_solver_sha256": FROZEN_BASE_SOLVER_SHA256,
        "plugin_telemetry": {
            "injected": inject_operator,
            "hook_calls": hook_calls,
            "hook_accepted_reductions": hook_red,
            "hook_accepted_escapes": hook_esc,
            "hook_rejected_invalid": hook_rej,
            "hook_wall_sec": round(hook_wall, 4),
        },
    }


def run_blind_scientist_study(
    out_path: Path,
    *,
    stage: str = "all",  # propose | val | sealed | all
    n_episodes: int = 6,
    max_budget_usd: float = 48.0,
    model: str = DEFAULT_MODEL,
    workers: int = 1,
) -> Dict[str, Any]:
    """Execute complete Sprint 14 Blind Scientist study across all 3 arms + frozen positive control."""
    import concurrent.futures
    import threading

    suites, manifests = build_s14_benchmarks()
    dev_tasks = suites["S14_DEV"]
    val_tasks = suites["S14_VAL"]
    id_tasks = suites["S14_SEALED_ID"]
    ood_tasks = suites["S14_SEALED_OOD"]

    if out_path.exists():
        state = json.loads(out_path.read_text(encoding="utf-8"))
    else:
        real_tr, shuf_tr = generate_s14_dev_traces(dev_tasks, n_traces=3, time_limit_sec=0.25)
        state = {
            "model": model,
            "base_solver_sha256": FROZEN_BASE_SOLVER_SHA256,
            "manifests": manifests,
            "dev_real_trace_ids": [t["trace_id"] for t in real_tr],
            "dev_shuf_trace_ids": [t["trace_id"] for t in shuf_tr],
            "dev_real_traces": real_tr,
            "dev_shuf_traces": shuf_tr,
            "total_cost_usd": 0.0,
            "episodes": {},
            "val_off_baseline": None,
            "val_pos_ctrl": None,
            "sealed_off_baselines": {},
            "sealed_pos_ctrl": {},
            "sealed_episode_results": {},
            "negative_result_ledger": [],
            "summary": {},
        }

    lock = threading.Lock()

    def _save() -> None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    _save()
    real_blob = json.dumps(state["dev_real_traces"], separators=(",", ":"))
    shuf_blob = json.dumps(state["dev_shuf_traces"], separators=(",", ":"))

    # --- STAGE 1: Unassisted Episodes (Conjecture -> Falsify -> Select -> Compile Plugin) ---
    if stage in ("propose", "all"):
        todo = [
            (ep_idx, arm, f"{arm}_EP{ep_idx:02d}")
            for ep_idx in range(1, n_episodes + 1)
            for arm in S14_ARMS
            if f"{arm}_EP{ep_idx:02d}" not in state["episodes"]
        ]

        def _budget_ok() -> bool:
            with lock:
                return state["total_cost_usd"] < max_budget_usd

        def _add_cost(delta: float) -> float:
            with lock:
                state["total_cost_usd"] = round(state["total_cost_usd"] + delta, 6)
                return state["total_cost_usd"]

        def _run_episode(item: Tuple[int, str, str]) -> None:
            ep_idx, arm, epid = item
            if not _budget_ok():
                return
            opaque_tag = _opaque_episode_tag(arm, ep_idx)

            ep_cost = 0.0
            local_neg: List[Dict[str, Any]] = []
            ep_rec: Dict[str, Any] = {
                "episode_id": epid,
                "opaque_tag": opaque_tag,
                "arm": arm,
                "episode_idx": ep_idx,
                "hypotheses_tested": [],
                "selected_hypotheses": [],
                "plugin_attempts": [],
                "promoted_plugin_idx": None,
                "status": "STARTED",
            }

            with EnforcedPluginRunner(hard_kill_grace_sec=0.25) as smoke_runner:
                if arm in ("BLIND_SCIENTIST", "SHUFFLED_TRACE_CTRL"):
                    # Also blind `trace_id` inside shuffled traces so `"tr_shuf_"` NEVER leaks into prompt!
                    raw_traces = state["dev_real_traces"] if arm == "BLIND_SCIENTIST" else state["dev_shuf_traces"]
                    blinded_traces = []
                    for ti, tr in enumerate(raw_traces):
                        tc = json.loads(json.dumps(tr))
                        tc["trace_id"] = "tr_" + hashlib.sha256(f"{opaque_tag}:{ti}".encode("ascii")).hexdigest()[:16]
                        blinded_traces.append(tc)
                    t_blob = json.dumps(blinded_traces, separators=(",", ":"))
                    all_tested: List[Dict[str, Any]] = []
                    feedback: List[Dict[str, Any]] = []

                    # Up to 2 conjecture rounds (Round 2 receives Round 1 counterexamples/rejections!)
                    for rnd in (1, 2):
                        if rnd == 2 and not feedback:
                            break
                        if not _budget_ok():
                            break
                        cp = _build_conjecture_prompt(t_blob, f"{opaque_tag}_R{rnd}", feedback if rnd == 2 else None)
                        try:
                            raw_c, c_usd = _call_claude_isolated(cp, model=model)
                            _add_cost(c_usd)
                            ep_cost += c_usd
                            c_obj = _extract_json_object(raw_c)
                            raw_hyps = c_obj.get("hypotheses") or []
                        except Exception as exc:
                            local_neg.append({"episode": epid, "stage": f"conjecture_r{rnd}", "reason": str(exc)})
                            break

                        feedback = []
                        for h_i, rh in enumerate(raw_hyps[:4]):
                            cid = f"{epid}_r{rnd}_h{h_i + 1}"
                            cl = GenericClaimAST(
                                claim_id=cid,
                                statement=str(rh.get("statement", ""))[:400],
                                quantifier=str(rh.get("quantifier", "")),
                                precondition=str(rh.get("precondition", "True")),
                                assertion=str(rh.get("assertion", "")),
                                domain_spec={"num_trials": 220, "na": 4, "nb": 4, "nc": 4, "min_rank": 3, "max_rank": 14},
                            )
                            rec_v = verify_generic_claim(cl, min_witnesses=15, seed=20261130 + ep_idx * 100 + rnd * 10 + h_i)
                            entry = {
                                "round": rnd,
                                "claim": {
                                    "claim_id": cl.claim_id,
                                    "statement": cl.statement,
                                    "quantifier": cl.quantifier,
                                    "precondition": cl.precondition,
                                    "assertion": cl.assertion,
                                },
                                "verifier_receipt": rec_v,
                            }
                            all_tested.append(entry)
                            if rec_v["status"] in ("FALSIFIED", "TAUTOLOGY_REJECTED", "VACUOUS_UNRESOLVED", "UNRESOLVED"):
                                local_neg.append({"episode": epid, "claim_id": cid, "status": rec_v["status"], "reason": rec_v["reason"]})
                                feedback.append({"claim_id": f"r{rnd}_h{h_i + 1}", "status": rec_v["status"], "reason": rec_v["reason"], "counterexample_env": (rec_v.get("counterexample") or {}).get("env")})

                    ep_rec["hypotheses_tested"] = all_tested
                    selected = select_verified_hypotheses_frozen_policy(all_tested, max_select=2)
                    ep_rec["selected_hypotheses"] = [s["claim"]["claim_id"] for s in selected]

                    if not selected:
                        ep_rec["status"] = "ABSTAINED_NO_VERIFIED_HYPOTHESIS"
                    elif _budget_ok():
                        pp = _build_compile_plugin_prompt(selected, opaque_tag)
                        try:
                            raw_p, p_usd = _call_claude_isolated(pp, model=model)
                            _add_cost(p_usd)
                            ep_cost += p_usd
                            art, perr = _parse_and_smoke_plugin(raw_p, smoke_runner)
                            rep = False
                            if art is None and _budget_ok():
                                rp = f"Fix ONLY the JSON/AST/runtime error ({perr}) without changing your algorithm.\nPrevious:\n{raw_p[:7000]}"
                                raw_p2, r_usd = _call_claude_isolated(rp, model=model)
                                _add_cost(r_usd)
                                ep_cost += r_usd
                                art, perr = _parse_and_smoke_plugin(raw_p2, smoke_runner)
                                rep = art is not None
                            ep_rec["plugin_attempts"].append({"valid": art is not None, "repaired": rep, "error": perr, "artifact": art})
                            if art and art["decision"] == "NO_VALID_MODIFICATION":
                                ep_rec["status"] = "ABSTAINED_NO_VALID_MODIFICATION"
                                local_neg.append({"episode": epid, "stage": "compile", "status": "ABSTAINED", "reason": art.get("causal_rationale", "")})
                            elif art is not None:
                                ep_rec["status"] = "PLUGIN_COMPILED_READY_FOR_VAL"
                            else:
                                ep_rec["status"] = "PLUGIN_COMPILE_FAILED"
                                local_neg.append({"episode": epid, "stage": "compile", "status": "FAILED", "reason": perr})
                        except Exception as exc:
                            ep_rec["status"] = "PLUGIN_CLI_ERROR"
                            local_neg.append({"episode": epid, "stage": "compile", "status": "CLI_ERROR", "reason": str(exc)})
                else:
                    # UNGUIDED_PLUGIN_CTRL: 2 independent direct plugin attempts per episode (budget-matched)
                    for att in (1, 2):
                        if not _budget_ok():
                            break
                        up = _build_unguided_plugin_prompt(opaque_tag, att)
                        try:
                            raw_p, p_usd = _call_claude_isolated(up, model=model)
                            _add_cost(p_usd)
                            ep_cost += p_usd
                            art, perr = _parse_and_smoke_plugin(raw_p, smoke_runner)
                            rep = False
                            if art is None and _budget_ok():
                                rp = f"Fix ONLY the JSON/AST/runtime error ({perr}) without changing your algorithm.\nPrevious:\n{raw_p[:7000]}"
                                raw_p2, r_usd = _call_claude_isolated(rp, model=model)
                                _add_cost(r_usd)
                                ep_cost += r_usd
                                art, perr = _parse_and_smoke_plugin(raw_p2, smoke_runner)
                                rep = art is not None
                            ep_rec["plugin_attempts"].append({"valid": art is not None, "repaired": rep, "error": perr, "artifact": art})
                        except Exception as exc:
                            ep_rec["plugin_attempts"].append({"valid": False, "repaired": False, "error": str(exc), "artifact": None})
                    has_prop = any(a.get("valid") and a["artifact"]["decision"] == "PROPOSE_PLUGIN" for a in ep_rec["plugin_attempts"])
                    ep_rec["status"] = "PLUGIN_COMPILED_READY_FOR_VAL" if has_prop else "ABSTAINED_OR_FAILED"

            ep_rec["cost_usd"] = round(ep_cost, 6)
            with lock:
                state["episodes"][epid] = ep_rec
                state["negative_result_ledger"].extend(local_neg)
                _save()
                n_sup = sum(1 for h in ep_rec["hypotheses_tested"] if h["verifier_receipt"]["status"] == "EMPIRICALLY_SUPPORTED")
                n_fal = sum(1 for h in ep_rec["hypotheses_tested"] if h["verifier_receipt"]["status"] == "FALSIFIED")
                print(
                    f"  [{epid:24s}] {ep_rec['status']:30s} | hyps={len(ep_rec['hypotheses_tested'])} (sup={n_sup}, fal={n_fal}) "
                    f"| ${ep_cost:.3f} (cum=${state['total_cost_usd']:.2f})",
                    flush=True,
                )

        if workers <= 1:
            for item in todo:
                _run_episode(item)
        else:
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
                list(ex.map(_run_episode, todo))

    # --- STAGE 2: Offline VAL ON vs OFF Screening (Automated Promotion Gate) ---
    if stage in ("val", "all"):
        with EnforcedPluginRunner(hard_kill_grace_sec=0.25) as runner:
            if state["val_off_baseline"] is None:
                state["val_off_baseline"] = eval_plugin_split(runner, val_tasks, inject_operator=False, time_limit_sec=0.25, seeds=(0, 1, 2))
                _save()
                print(f"  [VAL OFF BASELINE] total={state['val_off_baseline']['total_rank']} | wall={state['val_off_baseline']['total_wall_sec']}s", flush=True)
            if state["val_pos_ctrl"] is None:
                state["val_pos_ctrl"] = eval_plugin_split(runner, val_tasks, inject_operator=True, plugin_source=S13_HYP08_FROZEN_PLUGIN_SOURCE, time_limit_sec=0.25, seeds=(0, 1, 2))
                _save()
                print(f"  [VAL S13_HYP08 POS CTRL] total={state['val_pos_ctrl']['total_rank']} (d={state['val_pos_ctrl']['total_rank']-state['val_off_baseline']['total_rank']:+d})", flush=True)

            tids_val = [t.task_id for t in val_tasks]
            off_val = state["val_off_baseline"]
            for epid, ep in sorted(state["episodes"].items()):
                if "val_results" in ep:
                    continue
                v_res: List[Dict[str, Any]] = []
                best_idx: Optional[int] = None
                best_rank_val = off_val["total_rank"]
                for idx, att in enumerate(ep.get("plugin_attempts", [])):
                    art = att.get("artifact")
                    if not att.get("valid") or not art or art.get("decision") != "PROPOSE_PLUGIN":
                        v_res.append({"evaluated": False})
                        continue
                    ev = eval_plugin_split(runner, val_tasks, inject_operator=True, plugin_source=art["plugin_source"], time_limit_sec=0.25, seeds=(0, 1, 2))
                    w = paired_wilcoxon_stats([ev["per_task"][tid] - off_val["per_task"][tid] for tid in tids_val])
                    pt = ev["plugin_telemetry"]
                    passes_gate = (
                        w["sum_delta"] < 0
                        and w["p_two"] < 0.05
                        and (pt["hook_accepted_reductions"] + pt["hook_accepted_escapes"]) > 0
                        and pt["hook_rejected_invalid"] == 0
                    )
                    v_res.append({"evaluated": True, "eval": ev, "on_vs_off": w, "passes_val_gate": passes_gate})
                    if passes_gate and ev["total_rank"] < best_rank_val:
                        best_rank_val = ev["total_rank"]
                        best_idx = idx
                    print(
                        f"  [VAL {epid:24s}#{idx}] ON={ev['total_rank']} OFF={off_val['total_rank']} d={w['sum_delta']:+.1f} "
                        f"(p={w['p_two']:.5f}) red={pt['hook_accepted_reductions']} rej={pt['hook_rejected_invalid']} pass={passes_gate}",
                        flush=True,
                    )
                ep["val_results"] = v_res
                ep["promoted_plugin_idx"] = best_idx
                if best_idx is not None:
                    ep["status"] = "PROMOTED_TO_SEALED"
                elif ep["status"] == "PLUGIN_COMPILED_READY_FOR_VAL":
                    ep["status"] = "REJECTED_AT_VAL_GATE"
                _save()

    # --- STAGE 3: Untouched SEALED_ID (N=40) & SEALED_OOD (N=32) Confirmation (0.50s/run) ---
    if stage in ("sealed", "all"):
        with EnforcedPluginRunner(hard_kill_grace_sec=0.25) as runner:
            for sp_name, ts in (("SEALED_ID", id_tasks), ("SEALED_OOD", ood_tasks)):
                if sp_name not in state["sealed_off_baselines"]:
                    state["sealed_off_baselines"][sp_name] = eval_plugin_split(runner, ts, inject_operator=False, time_limit_sec=0.50, seeds=(0, 1, 2))
                    _save()
                    print(f"  [{sp_name} 0.50s OFF BASELINE] total={state['sealed_off_baselines'][sp_name]['total_rank']} | wall={state['sealed_off_baselines'][sp_name]['total_wall_sec']}s", flush=True)
                if sp_name not in state["sealed_pos_ctrl"]:
                    ev = eval_plugin_split(runner, ts, inject_operator=True, plugin_source=S13_HYP08_FROZEN_PLUGIN_SOURCE, time_limit_sec=0.50, seeds=(0, 1, 2))
                    tids = [t.task_id for t in ts]
                    off_b = state["sealed_off_baselines"][sp_name]
                    w = paired_wilcoxon_stats([ev["per_task"][tid] - off_b["per_task"][tid] for tid in tids])
                    pct = round(-100.0 * w["sum_delta"] / max(1, off_b["total_rank"]), 2)
                    state["sealed_pos_ctrl"][sp_name] = {"eval": ev, "on_vs_off": w, "pct_reduction": pct}
                    _save()
                    print(f"  [{sp_name} 0.50s S13_HYP08 POS CTRL] ON={ev['total_rank']} OFF={off_b['total_rank']} d={w['sum_delta']:+.1f} ({pct:+.2f}%, p={w['p_two']:.6f})", flush=True)

            # Evaluate EVERY VAL-promoted episode plugin on untouched SEALED_ID & SEALED_OOD!
            for epid, ep in sorted(state["episodes"].items()):
                pidx = ep.get("promoted_plugin_idx")
                if pidx is None or epid in state["sealed_episode_results"]:
                    continue
                src = ep["plugin_attempts"][pidx]["artifact"]["plugin_source"]
                res_ep: Dict[str, Any] = {"episode_id": epid, "arm": ep["arm"], "operator_name": ep["plugin_attempts"][pidx]["artifact"].get("operator_name")}
                for sp_name, ts in (("SEALED_ID", id_tasks), ("SEALED_OOD", ood_tasks)):
                    ev = eval_plugin_split(runner, ts, inject_operator=True, plugin_source=src, time_limit_sec=0.50, seeds=(0, 1, 2))
                    tids = [t.task_id for t in ts]
                    off_b = state["sealed_off_baselines"][sp_name]
                    w = paired_wilcoxon_stats([ev["per_task"][tid] - off_b["per_task"][tid] for tid in tids])
                    pct = round(-100.0 * w["sum_delta"] / max(1, off_b["total_rank"]), 2)
                    res_ep[sp_name] = {"eval": ev, "on_vs_off": w, "pct_reduction": pct}
                state["sealed_episode_results"][epid] = res_ep
                _save()
                print(
                    f"  [SEALED {epid:24s}] ID: {res_ep['SEALED_ID']['eval']['total_rank']} ({res_ep['SEALED_ID']['pct_reduction']:+.2f}%, p={res_ep['SEALED_ID']['on_vs_off']['p_two']:.6f}) "
                    f"| OOD: {res_ep['SEALED_OOD']['eval']['total_rank']} ({res_ep['SEALED_OOD']['pct_reduction']:+.2f}%, p={res_ep['SEALED_OOD']['on_vs_off']['p_two']:.6f})",
                    flush=True,
                )

        # Holm-Bonferroni correction across all promoted sealed tests & substantive >= 3% criterion check
        p_id_map = {k: v["SEALED_ID"]["on_vs_off"]["p_two"] for k, v in state["sealed_episode_results"].items()}
        p_ood_map = {k: v["SEALED_OOD"]["on_vs_off"]["p_two"] for k, v in state["sealed_episode_results"].items()}
        h_id = _holm_bonferroni(p_id_map) if p_id_map else {}
        h_ood = _holm_bonferroni(p_ood_map) if p_ood_map else {}

        passing_by_arm: Dict[str, List[str]] = {a: [] for a in S14_ARMS}
        for epid, res_ep in state["sealed_episode_results"].items():
            ok_id = res_ep["SEALED_ID"]["pct_reduction"] >= 3.0 and h_id.get(epid, 1.0) < 0.01
            ok_ood = res_ep["SEALED_OOD"]["pct_reduction"] >= 3.0 and h_ood.get(epid, 1.0) < 0.01
            res_ep["holm_p_id"] = h_id.get(epid, 1.0)
            res_ep["holm_p_ood"] = h_ood.get(epid, 1.0)
            res_ep["passes_substantive_3pct_p01"] = bool(ok_id and ok_ood)
            if ok_id and ok_ood:
                passing_by_arm[res_ep["arm"]].append(epid)

        n_bs = len(passing_by_arm["BLIND_SCIENTIST"])
        n_shuf = len(passing_by_arm["SHUFFLED_TRACE_CTRL"])
        n_ung = len(passing_by_arm["UNGUIDED_PLUGIN_CTRL"])
        # Pre-registered Level 4 requires >= 2/6 independent episodes AND outperforming BOTH controls!
        beats_controls = (n_bs > n_shuf) and (n_bs > n_ung)
        state["summary"] = {
            "passing_substantive_by_arm": passing_by_arm,
            "promoted_to_sealed_by_arm": {
                a: [k for k, v in state["episodes"].items() if v["arm"] == a and v.get("promoted_plugin_idx") is not None]
                for a in S14_ARMS
            },
            "beats_shuffled_ctrl": n_bs > n_shuf,
            "beats_unguided_ctrl": n_bs > n_ung,
            "promotion_level": (
                "REPLICATED_RESEARCH_AUTONOMY"
                if (n_bs >= 2 and beats_controls)
                else ("AUTONOMOUS_CAUSAL_SPEEDUP" if n_bs >= 1 else "AUTONOMOUS_LOOP_COMPLETED")
            ),
        }
        _save()

    return state


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--stage", choices=["propose", "val", "sealed", "all"], default="all")
    ap.add_argument("--episodes", type=int, default=6)
    ap.add_argument("--max-budget-usd", type=float, default=48.0)
    ap.add_argument("--workers", type=int, default=3)
    args = ap.parse_args()
    run_blind_scientist_study(args.out, stage=args.stage, n_episodes=args.episodes, max_budget_usd=args.max_budget_usd, workers=args.workers)
