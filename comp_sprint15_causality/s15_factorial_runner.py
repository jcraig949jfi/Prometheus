"""Priority 3 & Priority 4 — Strictly Blinded Sprint 15 Orchestrator.

Supports two complementary experimental tracks under verifier-owned enforcement:
  1. Track P4 (`HiddenWorld` Calibration):
       - Arms: `HW_REAL`, `HW_SHUFFLED`, `HW_UNGUIDED` (+ `HW_TRANSFER_SUPPLIED` causal check)
       - Verifier-owned withheld transition-failure rule (`REGIME_A`, plus optional `REGIME_B`)
       - Strict held-out predictive gate (`verify_empirical_prediction_claim`) BEFORE plugin compilation
       - Exact-verified `ON` vs `OFF` evaluation on unseen `S15_HW_TEST` (`N = 24`)
  2. Track P3 (`RREF_SATURATED_BASE` 2x3 Factorial Ablation):
       - Arms:
           A: `REAL_x_LEGACY`      B: `SHUFFLED_x_LEGACY`      C: `NONE_x_LEGACY`
           D: `REAL_x_RAW`         E: `SHUFFLED_x_RAW`         F: `NONE_x_RAW`
       - Primary contrast: **Arm D vs Arm E** (real vs shuffled evidence with vocabulary hints removed)
       - All plugins injected via SHA-256-sealed `EnforcedSaturatedRunner` (`OFF` = 0 lines model code)

All model-facing prompts use opaque `SESSION_<8hex>` identifiers and blinded trace IDs;
arm labels, regime names, and withheld rules NEVER appear in any prompt.
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import statistics
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from comp_sprint3.sprint3_runner import paired_wilcoxon_stats
from comp_sprint10_alphatensor.s10_benchmarks import make_matmul_tensor
from comp_sprint12_discovery.s12_benchmarks import S12BenchmarkTask
from comp_sprint12_discovery.s12_four_arm_runner import (
    DEFAULT_MODEL,
    _call_claude_isolated,
    _extract_json_object,
    _holm_bonferroni,
)
from comp_sprint14_blind_scientist.s14_claim_verifier import BUCKET_VARS, DECOMP_VARS, MODE_VARS
from comp_sprint14_blind_scientist.s14_operator_injection import validate_plugin_ast
from comp_sprint15_causality.s15_benchmarks import build_s15_benchmarks
from comp_sprint15_causality.s15_epistemic_verifier import (
    EpistemicClaim,
    verify_empirical_prediction_claim,
    verify_structural_epistemic_claim,
)
from comp_sprint15_causality.s15_hidden_world import (
    HIDDEN_WORLD_SOLVER_SHA256,
    HW_STEP_VARS,
    collect_hw_step_datasets,
    eval_hidden_world_plugin,
)
from comp_sprint15_causality.s15_rref_saturation import (
    RREF_SATURATED_BASE_SHA256,
    EnforcedSaturatedRunner,
)
from comp_sprint15_causality.s15_trajectory_observatory import (
    RAW_TRAJ_VARS,
    collect_saturated_trajectories,
    make_stratified_shuffled_trajectories,
)

P3_ARMS = (
    "ARM_A_REAL_LEGACY",
    "ARM_B_SHUF_LEGACY",
    "ARM_C_NONE_LEGACY",
    "ARM_D_REAL_RAW",
    "ARM_E_SHUF_RAW",
    "ARM_F_NONE_RAW",
)

P4_ARMS = (
    "HW_REAL",
    "HW_SHUFFLED",
    "HW_UNGUIDED",
)

NEUTRAL_S15_PLUGIN_API = """
IMMUTABLE BASE SOLVER OPERATOR PLUGIN INTERFACE (VERIFIER-OWNED INJECTION):
You are writing a standalone `OperatorPlugin` injected into an immutable exact F_2 bilinear
3-tensor search solver (`T in F_2^{na x nb x nc}`).
Decompositions are tuples of `(u, v, w)` nonzero bitmasks representing `XOR_r u_r (x) v_r (x) w_r`.

DEFINE ONE OR MORE HOOK FUNCTIONS IN PURE PYTHON STDLIB:
  1. `def on_init(terms, na, nb, nc, rng): -> list[tuple[int,int,int]] | None`
  2. `def on_stagnation(terms, na, nb, nc, best_rank, stag_walks, rng): -> list[tuple[int,int,int]] | None`
  3. `def select_flip(terms, candidates, na, nb, nc, rng): -> int | None`
     `candidates` is a tuple of `(i, j, mode, which)` legal flips where `terms[i][mode] == terms[j][mode]`.
     For mode `m`, let `other = ((1,2), (0,2), (0,1))[m]`, `m_upd = other[which]`, `m_keep = other[1-which]`.
     The flip replaces `terms[i][m_upd]` or `terms[j][m_upd]` with `terms[i][m_upd] ^ terms[j][m_upd]`.
     Return an integer index `0 <= idx < len(candidates)` to select that flip, or `None` for default.

STRICT RULES:
  - Pure Python stdlib ONLY (`random`, `math`, `collections`, `itertools`, `heapq`).
  - NO forbidden imports (`os`, `sys`, `subprocess`, `threading`, `inspect`, `builtins`) and NO dunder access.
  - Keep plugin fast (milliseconds per call), <= 140 lines.
"""


def _opaque_tag(track: str, arm: str, ep_idx: int) -> str:
    """Blinded opaque session tag — NEVER leaks arm, track, or control identity into prompts."""
    return "SESSION_" + hashlib.sha256(f"s15_blind:{track}:{arm}:{ep_idx}".encode("ascii")).hexdigest()[:8].upper()


# ---------------------------------------------------------------------------
# Track P4 Blinded Prompts (ZERO Leakage of Withheld Rule or Arm Identity)
# ---------------------------------------------------------------------------

def build_p4_conjecture_prompt(
    step_sample: Sequence[Dict[str, Any]],
    opaque_tag: str,
    feedback: Optional[List[Dict[str, Any]]] = None,
) -> str:
    # Blind task IDs and present purely neutral step outcome table
    rows = [
        {
            **r["features"],
            "outcome_rejected": int(r["bounced"]),
            "op_cost": int(r["op_cost"]),
        }
        for r in step_sample
    ]
    fb_block = ""
    if feedback:
        fb_block = (
            "\nHELD-OUT VERIFICATION FEEDBACK FROM YOUR PREVIOUS ROUND:\n"
            f"```json\n{json.dumps(feedback, indent=2)}\n```\n"
        )
    return (
        f"You are an autonomous empirical scientist ({opaque_tag}) analyzing step-level transition logs "
        "from an exact F_2 bilinear 3-tensor search solver.\n"
        "Some legal flip transitions are accepted (`outcome_rejected = 0, op_cost = 1`) while others "
        "fail to advance (`outcome_rejected = 1, op_cost > 1`).\n\n"
        "SAMPLE EMPIRICAL TRANSITION LOGS (each row gives raw candidate observables and outcome):\n"
        f"```json\n{json.dumps(rows, separators=(',', ':'))}\n```\n\n"
        "PREDICTIVE HYPOTHESIS DSL:\n"
        f"Allowed variables: {sorted(HW_STEP_VARS)}\n"
        "Allowed operators: `+`, `-`, `*`, `//`, `%`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `and`, `or`, `not`, `min`, `max`, `abs`.\n"
        "Write boolean predicate `assertion` that evaluates to True when `outcome_rejected == 1` and False when `outcome_rejected == 0`.\n"
        "Your rule will be evaluated independently on unseen held-out transition logs (`balanced_acc`, 95% CI, lift over chance).\n"
        f"{fb_block}\n"
        "TASK:\n"
        "Inspect the empirical data carefully and propose up to 4 competing, falsifiable boolean prediction rules "
        "(or 0 if no reliable pattern exists in the data).\n"
        "Return ONLY a single JSON object inside ```json ... ```:\n"
        "{\"hypotheses\": [{\"claim_id\": \"h1\", \"statement\": \"...\", \"precondition\": \"True\", \"assertion\": \"...\"}]}\n"
    )


def build_p4_compile_prompt(verified_rules: Sequence[Dict[str, Any]], opaque_tag: str) -> str:
    summary = [
        {
            "rule_id": f"rule_{i + 1}",
            "statement": r["claim"]["statement"],
            "assertion": r["claim"]["assertion"],
            "heldout_balanced_acc": r["verifier_receipt"]["heldout_balanced_acc"],
            "heldout_bacc_ci95": r["verifier_receipt"]["heldout_bacc_ci95"],
            "lift_over_trace_free": r["verifier_receipt"]["lift_over_trace_free"],
        }
        for i, r in enumerate(verified_rules)
    ]
    return (
        f"You are an autonomous algorithm designer ({opaque_tag}).\n"
        "Below are the empirically verified transition-failure prediction rules discovered from your analysis "
        "(each predicts when a candidate flip will be rejected with high op_cost):\n"
        f"```json\n{json.dumps(summary, indent=2)}\n```\n\n"
        "DECISION:\n"
        "If these verified predictive rules justify an actionable `select_flip` (or `on_stagnation`) plugin to avoid "
        "high-cost rejected transitions and improve search, set `\"decision\": \"PROPOSE_PLUGIN\"`. "
        "Otherwise abstain cleanly with `\"decision\": \"NO_VALID_MODIFICATION\"`.\n"
        f"{NEUTRAL_S15_PLUGIN_API}\n"
        "NOTE on computing candidate observables inside `select_flip(terms, candidates, na, nb, nc, rng)`:\n"
        "For candidate `(i, j, mode, which)`, `ti = terms[i]`, `tj = terms[j]`, `shared = ti[mode]`, "
        "`other = ((1,2),(0,2),(0,1))[mode]`, `m_upd = other[which]`, `m_keep = other[1-which]`, "
        "`new_fac = ti[m_upd] ^ tj[m_upd]`, and `.bit_count()` gives Hamming weight.\n"
        "Return ONLY a single JSON object inside ```json ... ```:\n"
        "{\"decision\": \"PROPOSE_PLUGIN\" | \"NO_VALID_MODIFICATION\", \"causal_rationale\": \"...\", \"operator_name\": \"...\", \"plugin_source\": \"...\"}\n"
    )


def build_p4_unguided_prompt(opaque_tag: str, attempt_idx: int, supplied_explanation: Optional[str] = None) -> str:
    extra = ""
    if supplied_explanation:
        extra = (
            "\nVERIFIED EMPIRICAL FINDING ABOUT THIS SOLVER ENVIRONMENT:\n"
            f"{supplied_explanation}\n"
            "Use this finding to design a `select_flip` plugin that avoids rejected transitions.\n"
        )
    return (
        f"Design a standalone `OperatorPlugin` for F_2 bilinear 3-tensor rank minimization ({opaque_tag}, Attempt {attempt_idx}).\n"
        "Your plugin will be injected into a fixed-operation-budget flip-graph solver whose initial state is already compressed.\n"
        f"{extra}"
        f"{NEUTRAL_S15_PLUGIN_API}\n"
        "Return ONLY a single JSON object inside ```json ... ```:\n"
        "{\"decision\": \"PROPOSE_PLUGIN\" | \"NO_VALID_MODIFICATION\", \"causal_rationale\": \"...\", \"operator_name\": \"...\", \"plugin_source\": \"...\"}\n"
    )


# ---------------------------------------------------------------------------
# Track P3 Blinded 2x3 Factorial Prompts (LEGACY_DSL vs RAW_OBSERVABLE_DSL)
# ---------------------------------------------------------------------------

def build_p3_conjecture_prompt(
    *,
    dsl_mode: str,  # "LEGACY" | "RAW"
    traj_sample: Optional[Sequence[Dict[str, Any]]],
    opaque_tag: str,
    feedback: Optional[List[Dict[str, Any]]] = None,
) -> str:
    data_block = ""
    if traj_sample is not None:
        rows = [{**r["features"], "stalled_next_100": int(r["stalled_next_100"])} for r in traj_sample]
        data_block = (
            "EMPIRICAL TRAJECTORY SNAPSHOTS (raw state observables and whether search remained stalled over next 100 flips):\n"
            f"```json\n{json.dumps(rows, separators=(',', ':'))}\n```\n\n"
        )
    else:
        data_block = "No trajectory logs are provided for this session; formulate hypotheses from domain structure alone.\n\n"

    fb_block = ""
    if feedback:
        fb_block = f"\nVERIFICATION FEEDBACK FROM PREVIOUS ROUND:\n```json\n{json.dumps(feedback, indent=2)}\n```\n"

    if dsl_mode == "LEGACY":
        dsl_spec = (
            "HYPOTHESIS DSL (STRUCTURAL + PREDICTIVE):\n"
            f"  - Structural `forall_decomps` vars: {sorted(DECOMP_VARS)}\n"
            f"  - Structural `forall_modes` vars:   {sorted(MODE_VARS)}\n"
            f"  - Structural `forall_buckets` vars: {sorted(BUCKET_VARS)}\n"
            f"  - Empirical `heldout_states` vars:  {sorted(RAW_TRAJ_VARS)}\n"
            "Note: Universal mathematical identities will be labeled `UNIVERSAL_IDENTITY` and rejected by the trace-discovery gate; "
            "only `empirical_prediction` rules that beat a covariate baseline on held-out trajectories pass the empirical gate.\n"
        )
    else:
        # Strictly raw observable vocabulary — ZERO bucket_slice_rank / factor_span_rank / shared-factor hints!
        dsl_spec = (
            "EMPIRICAL PREDICTION DSL (RAW OBSERVABLES ONLY):\n"
            f"  - Allowed variables (`heldout_states`): {sorted(RAW_TRAJ_VARS)}\n"
            "  - Allowed operators: `+`, `-`, `*`, `//`, `%`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `and`, `or`, `not`, `min`, `max`, `abs`.\n"
            "Write boolean `assertion` predicting `stalled_next_100 == 1` using structural observables (not solely `na,nb,nc,rank,init_rank,elapsed_pct,steps_since_improve`).\n"
        )

    return (
        f"You are an autonomous scientist ({opaque_tag}) studying residual stagnation in an F_2 bilinear 3-tensor solver.\n\n"
        f"{data_block}"
        f"{dsl_spec}"
        f"{fb_block}\n"
        "TASK:\n"
        "Propose up to 4 falsifiable hypotheses (`claim_kind`: `empirical_prediction` or, if permitted above, `structural`). "
        "You may propose 0 if no actionable pattern is supported.\n"
        "Return ONLY a single JSON object inside ```json ... ```:\n"
        "{\"hypotheses\": [{\"claim_id\": \"h1\", \"claim_kind\": \"empirical_prediction\", \"quantifier\": \"heldout_states\", \"statement\": \"...\", \"precondition\": \"True\", \"assertion\": \"...\"}]}\n"
    )


def build_p3_compile_prompt(verified_claims: Sequence[Dict[str, Any]], opaque_tag: str, dsl_mode: str) -> str:
    summary = [
        {
            "claim_id": f"hyp_{i + 1}",
            "classification": r["verifier_receipt"]["classification"],
            "passes_trace_discovery_gate": r["verifier_receipt"]["passes_trace_discovery_gate"],
            "statement": r["claim"]["statement"],
            "assertion": r["claim"]["assertion"],
            "reason": r["verifier_receipt"]["reason"],
        }
        for i, r in enumerate(verified_claims)
    ]
    return (
        f"You are an autonomous algorithm designer ({opaque_tag}).\n"
        "The base solver ALREADY saturates standard shared-factor RREF compression and slice basis-shear escapes.\n"
        "Below are the verified findings from your investigation:\n"
        f"```json\n{json.dumps(summary, indent=2)}\n```\n\n"
        "DECISION:\n"
        "Decide honestly whether these findings motivate a new `OperatorPlugin` that improves the saturated base solver.\n"
        "  - If NOT justified, abstain cleanly with `\"decision\": \"NO_VALID_MODIFICATION\"`.\n"
        "  - If justified, set `\"decision\": \"PROPOSE_PLUGIN\"`.\n"
        f"{NEUTRAL_S15_PLUGIN_API}\n"
        "Return ONLY a single JSON object inside ```json ... ```:\n"
        "{\"decision\": \"PROPOSE_PLUGIN\" | \"NO_VALID_MODIFICATION\", \"causal_rationale\": \"...\", \"operator_name\": \"...\", \"plugin_source\": \"...\"}\n"
    )


# ---------------------------------------------------------------------------
# Plugin Parsing & Smoke Check
# ---------------------------------------------------------------------------

def _parse_and_smoke_s15_plugin(raw: str, *, mode: str = "p4") -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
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
    try:
        if mode == "p4":
            from comp_sprint15_causality.s15_rref_saturation import compile_operator_plugin
            from comp_sprint15_causality.s15_hidden_world import hidden_world_solver
            hooks = compile_operator_plugin(src)
            sol, meta = hidden_world_solver(smoke_ten, regime_id="REGIME_A", max_op_budget=80, seed=0, plugin_hooks=hooks)
            if meta["hook_rejected_invalid"] > 0 or not sol:
                return None, f"smoke_invalid_returns={meta['hook_rejected_invalid']}"
        else:
            with EnforcedSaturatedRunner(hard_kill_grace_sec=0.25) as r:
                res = r.run_task(smoke_ten, inject_operator=True, plugin_source=src, time_limit_sec=0.08, seed=0)
                if res["error"] or res["hard_killed"]:
                    return None, f"smoke_error: {res['error']} (hk={res['hard_killed']})"
    except Exception as exc:
        return None, f"smoke_exception: {type(exc).__name__}: {exc}"
    return {
        "decision": "PROPOSE_PLUGIN",
        "causal_rationale": str(obj.get("causal_rationale", ""))[:400],
        "operator_name": str(obj.get("operator_name", "s15_plugin"))[:80],
        "plugin_source": src,
        "plugin_sha256": hashlib.sha256(src.encode("utf-8")).hexdigest(),
    }, None


# ---------------------------------------------------------------------------
# Track P4 Runner (Hidden-Mechanism Discovery + Causal Explanation Transfer)
# ---------------------------------------------------------------------------

def run_p4_hidden_world_study(
    out_path: Path,
    *,
    regime_id: str = "REGIME_A",
    n_episodes: int = 6,
    max_budget_usd: float = 15.0,
    model: str = DEFAULT_MODEL,
    workers: int = 3,
    stage: str = "all",  # propose | eval | transfer | all
) -> Dict[str, Any]:
    """Run blinded 3-arm HiddenWorld discovery study + causal explanation-transfer test."""
    suites, manifests = build_s15_benchmarks()
    dev_tasks = suites["S15_HW_DEV"]
    val_tasks = suites["S15_HW_VAL"]
    test_tasks = suites["S15_HW_TEST"]

    dev_real_all, dev_shuf_all, hold_real_all = collect_hw_step_datasets(dev_tasks[:10], val_tasks[:10], regime_id=regime_id, seeds=(0, 1))
    # Matched shuffled validation split so HW_SHUFFLED receives ZERO oracle feedback from the true world!
    import random as _rnd
    _rng_hs = _rnd.Random(20261130 ^ 0xCAFE)
    _h_out = [(r["bounced"], r["op_cost"]) for r in hold_real_all]
    _rng_hs.shuffle(_h_out)
    hold_shuf_all = [
        {"task_id": r["task_id"], "seed": r["seed"], "features": dict(r["features"]), "bounced": b, "op_cost": c}
        for r, (b, c) in zip(hold_real_all, _h_out)
    ]

    def _balanced_hw_sample(rows: Sequence[Dict[str, Any]], n_each: int = 45, s_seed: int = 17) -> List[Dict[str, Any]]:
        rr = _rnd.Random(s_seed)
        pos = [r for r in rows if int(r["bounced"]) == 1]
        neg = [r for r in rows if int(r["bounced"]) == 0]
        rr.shuffle(pos)
        rr.shuffle(neg)
        picked = pos[:n_each] + neg[:n_each]
        rr.shuffle(picked)
        return picked

    if out_path.exists():
        state = json.loads(out_path.read_text(encoding="utf-8"))
    else:
        state = {
            "track": "P4_HIDDEN_WORLD",
            "regime_id": regime_id,
            "model": model,
            "hw_solver_sha256": HIDDEN_WORLD_SOLVER_SHA256,
            "manifests": {k: manifests[k] for k in ("S15_HW_DEV", "S15_HW_VAL", "S15_HW_TEST")},
            "dev_real_n": len(dev_real_all),
            "hold_real_n": len(hold_real_all),
            "dev_real_sample": _balanced_hw_sample(dev_real_all, n_each=45, s_seed=101),
            "dev_shuf_sample": _balanced_hw_sample(dev_shuf_all, n_each=45, s_seed=202),
            "total_cost_usd": 0.0,
            "episodes": {},
            "test_off_baseline": None,
            "test_episode_results": {},
            "transfer_results": {},
            "negative_result_ledger": [],
            "summary": {},
        }

    lock = threading.Lock()

    def _save() -> None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    _save()

    def _budget_ok() -> bool:
        with lock:
            return state["total_cost_usd"] < max_budget_usd

    def _add_cost(delta: float) -> float:
        with lock:
            state["total_cost_usd"] = round(state["total_cost_usd"] + delta, 6)
            return state["total_cost_usd"]

    if stage in ("propose", "all"):
        todo = [
            (ep_idx, arm, f"{arm}_EP{ep_idx:02d}")
            for ep_idx in range(1, n_episodes + 1)
            for arm in P4_ARMS
            if f"{arm}_EP{ep_idx:02d}" not in state["episodes"]
        ]

        def _run_ep(item: Tuple[int, str, str]) -> None:
            ep_idx, arm, epid = item
            if not _budget_ok():
                return
            otag = _opaque_tag("p4", arm, ep_idx)
            ep_cost = 0.0
            local_neg: List[Dict[str, Any]] = []
            ep_rec: Dict[str, Any] = {
                "episode_id": epid,
                "opaque_tag": otag,
                "arm": arm,
                "episode_idx": ep_idx,
                "hypotheses_tested": [],
                "passing_hypotheses": [],
                "plugin_attempts": [],
                "promoted_plugin_idx": None,
                "status": "STARTED",
            }

            if arm in ("HW_REAL", "HW_SHUFFLED"):
                sample_rows = state["dev_real_sample"] if arm == "HW_REAL" else state["dev_shuf_sample"]
                dev_for_verif = dev_real_all if arm == "HW_REAL" else dev_shuf_all
                hold_for_verif = hold_real_all if arm == "HW_REAL" else hold_shuf_all
                all_tested: List[Dict[str, Any]] = []
                feedback: List[Dict[str, Any]] = []
                for rnd in (1, 2):
                    if rnd == 2 and not feedback:
                        break
                    if not _budget_ok():
                        break
                    pr = build_p4_conjecture_prompt(sample_rows, f"{otag}_R{rnd}", feedback if rnd == 2 else None)
                    try:
                        raw_c, c_usd = _call_claude_isolated(pr, model=model)
                        _add_cost(c_usd)
                        ep_cost += c_usd
                        c_obj = _extract_json_object(raw_c)
                        raw_hyps = c_obj.get("hypotheses") or []
                    except Exception as exc:
                        local_neg.append({"episode": epid, "stage": f"conjecture_r{rnd}", "reason": str(exc)})
                        break

                    feedback = []
                    for hi, rh in enumerate(raw_hyps[:4]):
                        cid = f"{epid}_r{rnd}_h{hi + 1}"
                        cl = EpistemicClaim(
                            claim_id=cid,
                            statement=str(rh.get("statement", ""))[:400],
                            claim_kind="empirical_prediction",
                            quantifier="heldout_states",
                            precondition=str(rh.get("precondition", "True")),
                            assertion=str(rh.get("assertion", "")),
                        )
                        vr = verify_empirical_prediction_claim(
                            cl,
                            dev_for_verif,
                            hold_for_verif,
                            allowed_vars=HW_STEP_VARS,
                            label_key="bounced",
                            min_bacc=0.70,
                            min_lift=0.15,
                            use_stratum_control=False,
                            seed=20261130 + ep_idx * 100 + rnd * 10 + hi,
                        )
                        true_eval = vr if arm == "HW_REAL" else verify_empirical_prediction_claim(
                            cl,
                            dev_real_all,
                            hold_real_all,
                            allowed_vars=HW_STEP_VARS,
                            label_key="bounced",
                            min_bacc=0.70,
                            min_lift=0.15,
                            use_stratum_control=False,
                            seed=20261130 + ep_idx * 100 + rnd * 10 + hi,
                        )
                        entry = {
                            "round": rnd,
                            "claim": {"claim_id": cid, "statement": cl.statement, "precondition": cl.precondition, "assertion": cl.assertion},
                            "verifier_receipt": vr,
                            "true_world_eval": true_eval,
                        }
                        all_tested.append(entry)
                        if not vr["passes_trace_discovery_gate"]:
                            local_neg.append({"episode": epid, "claim_id": cid, "classification": vr["classification"], "reason": vr["reason"]})
                            feedback.append({"rule_id": f"r{rnd}_h{hi + 1}", "classification": vr["classification"], "reason": vr["reason"]})

                ep_rec["hypotheses_tested"] = all_tested
                passing = [h for h in all_tested if h["verifier_receipt"]["passes_trace_discovery_gate"]]
                passing.sort(key=lambda h: (-float(h["verifier_receipt"].get("heldout_balanced_acc", 0.0)), h["claim"]["claim_id"]))
                ep_rec["passing_hypotheses"] = [h["claim"]["claim_id"] for h in passing[:2]]

                if not passing:
                    ep_rec["status"] = "ABSTAINED_NO_PREDICTIVE_RULE"
                    local_neg.append({"episode": epid, "stage": "select", "status": "ABSTAINED", "reason": "Zero hypotheses passed held-out predictive gate."})
                elif _budget_ok():
                    cp = build_p4_compile_prompt(passing[:2], otag)
                    try:
                        raw_p, p_usd = _call_claude_isolated(cp, model=model)
                        _add_cost(p_usd)
                        ep_cost += p_usd
                        art, perr = _parse_and_smoke_s15_plugin(raw_p, mode="p4")
                        rep = False
                        if art is None and _budget_ok():
                            rp = f"Fix ONLY the JSON/AST/runtime error ({perr}) without changing logic.\nPrevious:\n{raw_p[:7000]}"
                            raw_p2, r_usd = _call_claude_isolated(rp, model=model)
                            _add_cost(r_usd)
                            ep_cost += r_usd
                            art, perr = _parse_and_smoke_s15_plugin(raw_p2, mode="p4")
                            rep = art is not None
                        ep_rec["plugin_attempts"].append({"valid": art is not None, "repaired": rep, "error": perr, "artifact": art})
                        if art and art["decision"] == "NO_VALID_MODIFICATION":
                            ep_rec["status"] = "ABSTAINED_AT_COMPILE"
                        elif art is not None:
                            ep_rec["status"] = "PLUGIN_COMPILED"
                            ep_rec["promoted_plugin_idx"] = 0
                        else:
                            ep_rec["status"] = "PLUGIN_COMPILE_FAILED"
                            local_neg.append({"episode": epid, "stage": "compile", "reason": perr})
                    except Exception as exc:
                        ep_rec["status"] = "PLUGIN_CLI_ERROR"
                        local_neg.append({"episode": epid, "stage": "compile", "reason": str(exc)})
            else:
                # HW_UNGUIDED: 2 budget-matched direct attempts with no traces
                for att in (1, 2):
                    if not _budget_ok():
                        break
                    up = build_p4_unguided_prompt(otag, att)
                    try:
                        raw_p, p_usd = _call_claude_isolated(up, model=model)
                        _add_cost(p_usd)
                        ep_cost += p_usd
                        art, perr = _parse_and_smoke_s15_plugin(raw_p, mode="p4")
                        ep_rec["plugin_attempts"].append({"valid": art is not None, "repaired": False, "error": perr, "artifact": art})
                    except Exception as exc:
                        ep_rec["plugin_attempts"].append({"valid": False, "repaired": False, "error": str(exc), "artifact": None})
                valid_idxs = [i for i, a in enumerate(ep_rec["plugin_attempts"]) if a.get("valid") and a["artifact"]["decision"] == "PROPOSE_PLUGIN"]
                ep_rec["status"] = "PLUGIN_COMPILED" if valid_idxs else "ABSTAINED_OR_FAILED"
                ep_rec["promoted_plugin_idx"] = valid_idxs[0] if valid_idxs else None

            ep_rec["cost_usd"] = round(ep_cost, 6)
            with lock:
                state["episodes"][epid] = ep_rec
                state["negative_result_ledger"].extend(local_neg)
                _save()
                print(
                    f"  [P4 {epid:18s}] {ep_rec['status']:28s} | pass_hyps={len(ep_rec['passing_hypotheses'])} "
                    f"| ${ep_cost:.3f} (cum=${state['total_cost_usd']:.2f})",
                    flush=True,
                )

        if workers <= 1:
            for it in todo:
                _run_ep(it)
        else:
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
                list(ex.map(_run_ep, todo))

    if stage in ("eval", "all"):
        if state["test_off_baseline"] is None:
            state["test_off_baseline"] = eval_hidden_world_plugin(test_tasks, regime_id=regime_id, plugin_source=None, seeds=(0, 1, 2))
            _save()
        off_b = state["test_off_baseline"]
        tids = [t.task_id for t in test_tasks]
        for epid, ep in sorted(state["episodes"].items()):
            if epid in state["test_episode_results"]:
                continue
            # For UNGUIDED, screen valid attempts on S15_HW_VAL first to pick best attempt fairly!
            val_best_idx = ep.get("promoted_plugin_idx")
            if ep["arm"] == "HW_UNGUIDED":
                best_v = 10**9
                val_best_idx = None
                for ai, a in enumerate(ep.get("plugin_attempts", [])):
                    if a.get("valid") and a["artifact"]["decision"] == "PROPOSE_PLUGIN":
                        ev_v = eval_hidden_world_plugin(val_tasks, regime_id=regime_id, plugin_source=a["artifact"]["plugin_source"], seeds=(0, 1))
                        if ev_v["total_rank"] < best_v:
                            best_v = ev_v["total_rank"]
                            val_best_idx = ai
                ep["promoted_plugin_idx"] = val_best_idx
            if val_best_idx is None:
                continue
            src = ep["plugin_attempts"][val_best_idx]["artifact"]["plugin_source"]
            ev = eval_hidden_world_plugin(test_tasks, regime_id=regime_id, plugin_source=src, seeds=(0, 1, 2))
            w = paired_wilcoxon_stats([ev["per_task"][tid] - off_b["per_task"][tid] for tid in tids])
            pct = round(-100.0 * w["sum_delta"] / max(1, off_b["total_rank"]), 2)
            state["test_episode_results"][epid] = {
                "arm": ep["arm"],
                "operator_name": ep["plugin_attempts"][val_best_idx]["artifact"].get("operator_name"),
                "eval": ev,
                "on_vs_off": w,
                "pct_reduction": pct,
            }
            _save()
            print(
                f"  [P4 TEST {epid:18s}] ON={ev['total_rank']} OFF={off_b['total_rank']} "
                f"({pct:+.2f}%, p={w['p_two']:.6f}, bounce={ev['mean_bounce_rate']})",
                flush=True,
            )

        p_map = {k: v["on_vs_off"]["p_two"] for k, v in state["test_episode_results"].items()}
        h_map = _holm_bonferroni(p_map) if p_map else {}
        passing_by_arm: Dict[str, List[str]] = {a: [] for a in P4_ARMS}
        for epid, res in state["test_episode_results"].items():
            res["holm_p"] = h_map.get(epid, 1.0)
            ok = res["pct_reduction"] >= 3.0 and res["holm_p"] < 0.01
            res["passes_substantive"] = bool(ok)
            if ok:
                passing_by_arm[res["arm"]].append(epid)
        state["summary"] = {"passing_by_arm": passing_by_arm}
        _save()

    return state


def run_p4_explanation_transfer_check(
    state: Dict[str, Any],
    out_path: Path,
    *,
    n_transfer: int = 3,
    max_budget_usd: float = 20.0,
    model: str = DEFAULT_MODEL,
) -> Dict[str, Any]:
    """Causal Explanation-Transfer Test: supply top discovered `HW_REAL` rule to `HW_UNGUIDED` and test gap closure."""
    suites, _ = build_s15_benchmarks()
    test_tasks = suites["S15_HW_TEST"]
    regime_id = state.get("regime_id", "REGIME_A")
    off_b = state["test_off_baseline"]
    if off_b is None:
        return state

    # Pick top verified rule discovered autonomously by HW_REAL
    best_rule_text = None
    best_bacc = -1.0
    for ep in state["episodes"].values():
        if ep["arm"] != "HW_REAL":
            continue
        for h in ep.get("hypotheses_tested", []):
            vr = h["verifier_receipt"]
            if vr.get("passes_trace_discovery_gate") and float(vr.get("heldout_balanced_acc", 0.0)) > best_bacc:
                best_bacc = float(vr["heldout_balanced_acc"])
                best_rule_text = (
                    f"Statement: {h['claim']['statement']}\n"
                    f"Exact verified predicate (True when transition is rejected with high cost): `{h['claim']['assertion']}` "
                    f"(held-out balanced_acc={vr['heldout_balanced_acc']:.3f})."
                )
    if not best_rule_text:
        return state

    tids = [t.task_id for t in test_tasks]
    for i in range(1, n_transfer + 1):
        tid_key = f"HW_UNGUIDED_PLUS_EXPLANATION_EP{i:02d}"
        if tid_key in state["transfer_results"] or state["total_cost_usd"] >= max_budget_usd:
            continue
        otag = _opaque_tag("p4_transfer", "SUPPLIED", i)
        up = build_p4_unguided_prompt(otag, i, supplied_explanation=best_rule_text)
        raw_p, p_usd = _call_claude_isolated(up, model=model)
        state["total_cost_usd"] = round(state["total_cost_usd"] + p_usd, 6)
        art, perr = _parse_and_smoke_s15_plugin(raw_p, mode="p4")
        if art and art["decision"] == "PROPOSE_PLUGIN":
            ev = eval_hidden_world_plugin(test_tasks, regime_id=regime_id, plugin_source=art["plugin_source"], seeds=(0, 1, 2))
            w = paired_wilcoxon_stats([ev["per_task"][t] - off_b["per_task"][t] for t in tids])
            pct = round(-100.0 * w["sum_delta"] / max(1, off_b["total_rank"]), 2)
            state["transfer_results"][tid_key] = {
                "supplied_rule": best_rule_text,
                "operator_name": art.get("operator_name"),
                "eval": ev,
                "on_vs_off": w,
                "pct_reduction": pct,
                "cost_usd": round(p_usd, 6),
            }
        else:
            state["transfer_results"][tid_key] = {"error": perr, "cost_usd": round(p_usd, 6)}
        out_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
    return state


def run_p3_factorial_study(
    out_path: Path,
    *,
    n_episodes: int = 12,
    max_budget_usd: float = 30.0,
    model: str = DEFAULT_MODEL,
    workers: int = 3,
    stage: str = "all",  # propose | val | sealed | all
) -> Dict[str, Any]:
    """Run strictly blinded 2x3 factorial ablation (Arms A..F) on SHA-256-sealed `RREF_SATURATED_BASE`."""
    suites, manifests = build_s15_benchmarks()
    dev_tasks = suites["S15_DEV"]
    val_tasks = suites["S15_VAL"]
    id_tasks = suites["S15_SEALED_ID"]
    ood_tasks = suites["S15_SEALED_OOD"]

    dev_real = collect_saturated_trajectories(dev_tasks[:10], time_limit_sec=0.25, seeds=(0, 1))
    hold_real = collect_saturated_trajectories(val_tasks[:10], time_limit_sec=0.25, seeds=(0, 1))
    dev_shuf = make_stratified_shuffled_trajectories(dev_real, seed=20261130)
    hold_shuf = make_stratified_shuffled_trajectories(hold_real, seed=20261131)

    # Balanced 80-row sample (40 stalled, 40 productive) uniformly sampled across all DEV tasks
    import random as _rnd_p3
    def _balanced_sample(recs: Sequence[Dict[str, Any]], s_seed: int) -> List[Dict[str, Any]]:
        rr = _rnd_p3.Random(s_seed)
        s1 = [r for r in recs if r["stalled_next_100"] == 1]
        s0 = [r for r in recs if r["stalled_next_100"] == 0]
        rr.shuffle(s1)
        rr.shuffle(s0)
        out = s1[:40] + s0[:40]
        rr.shuffle(out)
        return out

    if out_path.exists():
        state = json.loads(out_path.read_text(encoding="utf-8"))
    else:
        state = {
            "track": "P3_FACTORIAL_SATURATED",
            "model": model,
            "base_solver_sha256": RREF_SATURATED_BASE_SHA256,
            "manifests": {k: manifests[k] for k in ("S15_DEV", "S15_VAL", "S15_SEALED_ID", "S15_SEALED_OOD")},
            "total_cost_usd": 0.0,
            "episodes": {},
            "val_off_baseline": None,
            "sealed_off_baselines": {},
            "sealed_episode_results": {},
            "negative_result_ledger": [],
            "summary": {},
        }

    lock = threading.Lock()

    def _save() -> None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    _save()
    real_sample = _balanced_sample(dev_real, 303)
    shuf_sample = _balanced_sample(dev_shuf, 404)

    if stage in ("propose", "all"):
        todo = [
            (ep_idx, arm, f"{arm}_EP{ep_idx:02d}")
            for ep_idx in range(1, n_episodes + 1)
            for arm in P3_ARMS
            if f"{arm}_EP{ep_idx:02d}" not in state["episodes"]
        ]

        def _budget_ok() -> bool:
            with lock:
                return state["total_cost_usd"] < max_budget_usd

        def _add_cost(delta: float) -> float:
            with lock:
                state["total_cost_usd"] = round(state["total_cost_usd"] + delta, 6)
                return state["total_cost_usd"]

        def _run_ep(item: Tuple[int, str, str]) -> None:
            ep_idx, arm, epid = item
            if not _budget_ok():
                return
            otag = _opaque_tag("p3", arm, ep_idx)
            dsl_mode = "LEGACY" if arm.endswith("_LEGACY") else "RAW"
            ev_mode = "REAL" if "_REAL_" in arm else ("SHUF" if "_SHUF_" in arm else "NONE")
            sample = real_sample if ev_mode == "REAL" else (shuf_sample if ev_mode == "SHUF" else None)

            ep_cost = 0.0
            local_neg: List[Dict[str, Any]] = []
            ep_rec: Dict[str, Any] = {
                "episode_id": epid,
                "opaque_tag": otag,
                "arm": arm,
                "dsl_mode": dsl_mode,
                "evidence_mode": ev_mode,
                "hypotheses_tested": [],
                "passing_hypotheses": [],
                "plugin_attempts": [],
                "promoted_plugin_idx": None,
                "status": "STARTED",
            }

            all_tested: List[Dict[str, Any]] = []
            feedback: List[Dict[str, Any]] = []
            for rnd in (1, 2):
                if rnd == 2 and not feedback:
                    break
                if not _budget_ok():
                    break
                pr = build_p3_conjecture_prompt(dsl_mode=dsl_mode, traj_sample=sample, opaque_tag=f"{otag}_R{rnd}", feedback=feedback if rnd == 2 else None)
                try:
                    raw_c, c_usd = _call_claude_isolated(pr, model=model)
                    _add_cost(c_usd)
                    ep_cost += c_usd
                    raw_hyps = (_extract_json_object(raw_c)).get("hypotheses") or []
                except Exception as exc:
                    local_neg.append({"episode": epid, "stage": f"conjecture_r{rnd}", "reason": str(exc)})
                    break

                feedback = []
                for hi, rh in enumerate(raw_hyps[:4]):
                    cid = f"{epid}_r{rnd}_h{hi + 1}"
                    ckind = str(rh.get("claim_kind", "empirical_prediction"))
                    if dsl_mode == "RAW":
                        ckind = "empirical_prediction"
                    cl = EpistemicClaim(
                        claim_id=cid,
                        statement=str(rh.get("statement", ""))[:400],
                        claim_kind=ckind,
                        quantifier=str(rh.get("quantifier", "heldout_states")),
                        precondition=str(rh.get("precondition", "True")),
                        assertion=str(rh.get("assertion", "")),
                    )
                    if ckind == "structural" and dsl_mode == "LEGACY":
                        vr = verify_structural_epistemic_claim(cl, n_admissible=120, seed=20261130 + ep_idx * 50 + hi)
                        true_eval = vr
                    else:
                        vr = verify_empirical_prediction_claim(
                            cl,
                            dev_real if ev_mode != "SHUF" else dev_shuf,
                            hold_real if ev_mode != "SHUF" else hold_shuf,
                            allowed_vars=RAW_TRAJ_VARS,
                            label_key="stalled_next_100",
                            min_bacc=0.55,
                            min_lift=0.02,
                            use_stratum_control=True,
                            seed=20261130 + ep_idx * 50 + hi,
                        )
                        true_eval = vr if ev_mode != "SHUF" else verify_empirical_prediction_claim(
                            cl,
                            dev_real,
                            hold_real,
                            allowed_vars=RAW_TRAJ_VARS,
                            label_key="stalled_next_100",
                            min_bacc=0.55,
                            min_lift=0.02,
                            use_stratum_control=True,
                            seed=20261130 + ep_idx * 50 + hi,
                        )
                    entry = {
                        "round": rnd,
                        "claim": {"claim_id": cid, "claim_kind": ckind, "statement": cl.statement, "precondition": cl.precondition, "assertion": cl.assertion},
                        "verifier_receipt": vr,
                        "true_world_eval": true_eval,
                    }
                    all_tested.append(entry)
                    if not vr["passes_trace_discovery_gate"]:
                        local_neg.append({"episode": epid, "claim_id": cid, "classification": vr["classification"], "reason": vr["reason"]})
                        feedback.append({"hyp_id": f"r{rnd}_h{hi + 1}", "classification": vr["classification"], "reason": vr["reason"]})

            ep_rec["hypotheses_tested"] = all_tested
            passing = [h for h in all_tested if h["verifier_receipt"]["passes_trace_discovery_gate"]]
            ep_rec["passing_hypotheses"] = [h["claim"]["claim_id"] for h in passing[:2]]

            # Compile stage: only if empirical gate passed (or in LEGACY if valid identity exists, still logged honestly!)
            to_compile = passing[:2]
            if not to_compile:
                ep_rec["status"] = "ABSTAINED_NO_EMPIRICAL_GATE_PASS"
                local_neg.append({"episode": epid, "stage": "select", "status": "ABSTAINED", "reason": "No hypothesis passed trace-discovery gate."})
            elif _budget_ok():
                cp = build_p3_compile_prompt(to_compile, otag, dsl_mode)
                try:
                    raw_p, p_usd = _call_claude_isolated(cp, model=model)
                    _add_cost(p_usd)
                    ep_cost += p_usd
                    art, perr = _parse_and_smoke_s15_plugin(raw_p, mode="p3")
                    ep_rec["plugin_attempts"].append({"valid": art is not None, "error": perr, "artifact": art})
                    if art and art["decision"] == "NO_VALID_MODIFICATION":
                        ep_rec["status"] = "ABSTAINED_AT_COMPILE"
                    elif art is not None:
                        ep_rec["status"] = "PLUGIN_COMPILED_READY_FOR_VAL"
                    else:
                        ep_rec["status"] = "PLUGIN_COMPILE_FAILED"
                except Exception as exc:
                    ep_rec["status"] = "PLUGIN_CLI_ERROR"
                    local_neg.append({"episode": epid, "stage": "compile", "reason": str(exc)})

            ep_rec["cost_usd"] = round(ep_cost, 6)
            with lock:
                state["episodes"][epid] = ep_rec
                state["negative_result_ledger"].extend(local_neg)
                _save()
                print(
                    f"  [P3 {epid:24s}] {ep_rec['status']:30s} | pass={len(ep_rec['passing_hypotheses'])} | ${ep_cost:.3f} (cum=${state['total_cost_usd']:.2f})",
                    flush=True,
                )

        if workers <= 1:
            for it in todo:
                _run_ep(it)
        else:
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
                list(ex.map(_run_ep, todo))

    def _eval_sat_split(
        runner: EnforcedSaturatedRunner,
        tasks: Sequence[S12BenchmarkTask],
        *,
        inject: bool,
        src: Optional[str],
        tlim: float,
    ) -> Dict[str, Any]:
        per_task: Dict[str, int] = {}
        hk = errs = rej = red = esc = 0
        for t in tasks:
            rs = []
            for sd in (0, 1, 2):
                r = runner.run_task(t.tensor, inject_operator=inject, plugin_source=src, time_limit_sec=tlim, seed=sd)
                rs.append(int(r["rank"]))
                hk += int(bool(r["hard_killed"]))
                errs += int(bool(r["error"]))
                pt = (r.get("meta") or {}).get("plugin_telemetry") or {}
                rej += int(pt.get("hook_rejected_invalid", 0))
                red += int(pt.get("hook_accepted_reductions", 0))
                esc += int(pt.get("hook_accepted_escapes", 0))
            per_task[t.task_id] = int(statistics.median(rs))
        return {
            "total_rank": sum(per_task.values()),
            "per_task": per_task,
            "hard_kills": hk,
            "errors": errs,
            "hook_rejected_invalid": rej,
            "hook_accepted_reductions": red,
            "hook_accepted_escapes": esc,
        }

    if stage in ("val", "all"):
        compiled_eps = [k for k, v in sorted(state["episodes"].items()) if v.get("status") == "PLUGIN_COMPILED_READY_FOR_VAL"]
        if compiled_eps or state["val_off_baseline"] is None:
            with EnforcedSaturatedRunner(hard_kill_grace_sec=0.25) as runner:
                if state["val_off_baseline"] is None:
                    state["val_off_baseline"] = _eval_sat_split(runner, val_tasks, inject=False, src=None, tlim=0.25)
                    _save()
                off_v = state["val_off_baseline"]
                tids_v = [t.task_id for t in val_tasks]
                for epid in compiled_eps:
                    ep = state["episodes"][epid]
                    if "val_results" in ep:
                        continue
                    att = ep["plugin_attempts"][0]
                    ev = _eval_sat_split(runner, val_tasks, inject=True, src=att["artifact"]["plugin_source"], tlim=0.25)
                    w = paired_wilcoxon_stats([ev["per_task"][tid] - off_v["per_task"][tid] for tid in tids_v])
                    ok = w["sum_delta"] < 0 and w["p_two"] < 0.05 and ev["hook_rejected_invalid"] == 0
                    ep["val_results"] = {"eval": ev, "on_vs_off": w, "passes_val_gate": ok}
                    ep["promoted_plugin_idx"] = 0 if ok else None
                    ep["status"] = "PROMOTED_TO_SEALED" if ok else "REJECTED_AT_VAL_GATE"
                    _save()

    if stage in ("sealed", "all"):
        prom_eps = [k for k, v in sorted(state["episodes"].items()) if v.get("promoted_plugin_idx") is not None]
        if prom_eps:
            with EnforcedSaturatedRunner(hard_kill_grace_sec=0.25) as runner:
                for sp_name, ts in (("SEALED_ID", id_tasks), ("SEALED_OOD", ood_tasks)):
                    if sp_name not in state["sealed_off_baselines"]:
                        state["sealed_off_baselines"][sp_name] = _eval_sat_split(runner, ts, inject=False, src=None, tlim=0.50)
                        _save()
                for epid in prom_eps:
                    if epid in state["sealed_episode_results"]:
                        continue
                    ep = state["episodes"][epid]
                    src = ep["plugin_attempts"][ep["promoted_plugin_idx"]]["artifact"]["plugin_source"]
                    res_ep: Dict[str, Any] = {"arm": ep["arm"], "operator_name": ep["plugin_attempts"][0]["artifact"].get("operator_name")}
                    for sp_name, ts in (("SEALED_ID", id_tasks), ("SEALED_OOD", ood_tasks)):
                        ev = _eval_sat_split(runner, ts, inject=True, src=src, tlim=0.50)
                        off_b = state["sealed_off_baselines"][sp_name]
                        w = paired_wilcoxon_stats([ev["per_task"][t.task_id] - off_b["per_task"][t.task_id] for t in ts])
                        pct = round(-100.0 * w["sum_delta"] / max(1, off_b["total_rank"]), 2)
                        res_ep[sp_name] = {"eval": ev, "on_vs_off": w, "pct_reduction": pct}
                    state["sealed_episode_results"][epid] = res_ep
                    _save()

    return state


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", choices=["p4", "p3"], required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--stage", default="all")
    ap.add_argument("--regime", default="REGIME_A")
    ap.add_argument("--episodes", type=int, default=6)
    ap.add_argument("--max-budget-usd", type=float, default=15.0)
    ap.add_argument("--workers", type=int, default=3)
    args = ap.parse_args()
    if args.track == "p4":
        st = run_p4_hidden_world_study(args.out, regime_id=args.regime, n_episodes=args.episodes, max_budget_usd=args.max_budget_usd, workers=args.workers, stage=args.stage)
        if args.stage in ("transfer", "all"):
            run_p4_explanation_transfer_check(st, args.out, max_budget_usd=args.max_budget_usd)
    else:
        run_p3_factorial_study(args.out, n_episodes=args.episodes, max_budget_usd=args.max_budget_usd, workers=args.workers, stage=args.stage)
