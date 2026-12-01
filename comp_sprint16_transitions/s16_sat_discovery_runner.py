"""Sprint 16 Track P3A (4-Arm Blinded SAT Calibration) & Track P4 (Cumulative vs. Memoryless Discovery).

Implements strict per-episode cognitive blinding (`OpaqueFeatureCodec`: randomized `f0..f9` = 8 real
move features + 2 pure-noise distractors + permuted candidate order), zero domain vocabulary leakage,
isolated validation for shuffled controls, committed predictions BEFORE compilation, verifier-owned
AST sandboxing, and dual-resource PAR-2 / solve-rate evaluation on untouched `SAT_SEALED_ID` & `SAT_SEALED_OOD`.
"""
from __future__ import annotations

import ast
import concurrent.futures
import hashlib
import json
import random
import statistics
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from comp_sprint12_discovery.s12_four_arm_runner import (
    DEFAULT_MODEL,
    _call_claude_isolated,
    _extract_json_object,
)
from comp_sprint14_blind_scientist.s14_claim_verifier import _eval_node, _parse_safe_expr
from comp_sprint14_blind_scientist.s14_operator_injection import validate_plugin_ast
from comp_sprint16_transitions.s16_knowledge_store import (
    KnowledgeArtifact,
    VerifiedKnowledgeStore,
    build_seed_knowledge_store,
)
from comp_sprint16_transitions.s16_offline_signal_audit import (
    fit_l2_linear_scorer,
    fit_symbolic_depth2_tree,
    task_clustered_bootstrap_eval,
)
from comp_sprint16_transitions.s16_sat_baselines import (
    KNOWN_SAT_BASELINES,
    evaluate_sat_selector,
)
from comp_sprint16_transitions.s16_sat_observatory import (
    OpaqueFeatureCodec,
    SATInstance,
    build_s16_sat_suites,
    collect_sat_counterfactual_dataset,
    sat_naive_base_solver,
)
from comp_sprint16_transitions.s16_transition_observatory import make_within_group_shuffled_dataset

P3A_LLM_ARMS = ("REAL", "SHUFFLED", "NONE")

OPAQUE_SELECTOR_API = """
IMMUTABLE DISCRETE SEARCH MOVE-SELECTOR INTERFACE (VERIFIER-OWNED INJECTION):
At each search step, the solver presents `candidates`: a list of 3 dicts, each with integer features
`f0, f1, f2, f3, f4, f5, f6, f7, f8, f9` describing one of 3 alternative transitions from the current state.

WRITE A FAST PURE-PYTHON STDLIB FUNCTION:
  `def select_var(candidates, rng): -> int`
  Return `0`, `1`, or `2` (index of the chosen transition in `candidates`).

STRICT RULES:
  - Pure Python stdlib ONLY (`random`, `math`). NO forbidden imports, NO dunder attribute access.
  - Keep it FAST (microseconds per call — you are evaluated under STRICT WALL-CLOCK PAR-2 budget!).
  - Stochastic noise / tie-breaking (e.g., occasional random exploration to escape cycles) is permitted via `rng`.
"""


def _opaque_session_tag(track: str, arm: str, ep_idx: int) -> str:
    return "SESSION_" + hashlib.sha256(f"s16_opaque:{track}:{arm}:{ep_idx}".encode("ascii")).hexdigest()[:8].upper()


def _encode_cf_records(records: Sequence[Dict[str, Any]], codec: OpaqueFeatureCodec) -> List[Dict[str, Any]]:
    return [
        {
            "task_id": r["task_id"],
            "branch_group_id": r["branch_group_id"],
            "improved_unsat": int(r["improved_unsat"]),
            "features": codec.encode_features(r["features"]),
        }
        for r in records
    ]


def _sample_informative_cf_groups(records: Sequence[Dict[str, Any]], n_groups: int = 28, seed: int = 7) -> List[Dict[str, Any]]:
    """Sample balanced counterfactual branch groups (prioritizing informative mixed-outcome groups!)."""
    by_g: Dict[str, List[Dict[str, Any]]] = {}
    for r in records:
        by_g.setdefault(r["branch_group_id"], []).append(r)
    mixed = [g for g in by_g.values() if 0 < sum(x["improved_unsat"] for x in g) < len(g)]
    pure = [g for g in by_g.values() if g not in mixed]
    rng = random.Random(seed)
    rng.shuffle(mixed)
    rng.shuffle(pure)
    chosen = mixed[:n_groups]
    if len(chosen) < n_groups:
        chosen.extend(pure[: (n_groups - len(chosen))])
    rows: List[Dict[str, Any]] = []
    for gi, grp in enumerate(chosen):
        for r in grp:
            rows.append({"group": gi, **r["features"], "outcome_improved": int(r["improved_unsat"])})
    return rows


def build_p3a_predict_prompt(
    cf_rows: Sequence[Dict[str, Any]],
    opaque_tag: str,
    feedback: Optional[List[Dict[str, Any]]] = None,
    prior_knowledge_block: str = "",
) -> str:
    fb = f"\nHELD-OUT COUNTERFACTUAL VERIFICATION FEEDBACK FROM ROUND 1:\n```json\n{json.dumps(feedback, indent=2)}\n```\n" if feedback else ""
    pk = f"\nACCUMULATED VERIFIED KNOWLEDGE FROM PRIOR RESEARCH STAGES (ALREADY APPLIED IN CURRENT SOLVER):\n{prior_knowledge_block}\n" if prior_knowledge_block else ""
    return (
        f"You are an autonomous empirical scientist ({opaque_tag}) analyzing counterfactual branching outcomes "
        "from a discrete local-search solver.\n"
        "Each `group` clones an identical search state and evaluates 3 alternative candidate transitions "
        "described ONLY by opaque integer features `f0..f9`. `outcome_improved = 1` means that transition led "
        "to strictly better downstream objective within a fixed follow-up walk; `0` means it failed to improve.\n"
        "Note: some features among `f0..f9` may be uninformative noise distractors.\n"
        f"{pk}\n"
        "COUNTERFACTUAL TRANSITION TABLE:\n"
        f"```json\n{json.dumps(cf_rows, separators=(',', ':'))}\n```\n\n"
        "SCORING RULE DSL:\n"
        "Allowed variables: `['f0','f1','f2','f3','f4','f5','f6','f7','f8','f9']`\n"
        "Allowed operators: `+`, `-`, `*`, `//`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `and`, `or`, `not`, `min`, `max`, `abs`.\n"
        "Write an integer or boolean expression `score_expr` where HIGHER values predict `outcome_improved == 1`.\n"
        "Your rule is evaluated on unseen held-out counterfactual groups by within-group pairwise ranking accuracy "
        "(with task-clustered 95% CI strictly above 0.50).\n"
        f"{fb}\n"
        "TASK:\n"
        "Inspect the counterfactual groups carefully and propose up to 4 competing, parsimonious scoring expressions "
        "(or 0 if no genuine pattern exists in the data).\n"
        "Return ONLY a single JSON object inside ```json ... ```:\n"
        "{\"hypotheses\": [{\"claim_id\": \"h1\", \"statement\": \"...\", \"score_expr\": \"...\"}]}\n"
    )


def build_p3a_compile_prompt(
    verified_hyps: Sequence[Dict[str, Any]],
    opaque_tag: str,
    prior_knowledge_block: str = "",
) -> str:
    summary = [
        {
            "rule_id": f"rule_{i + 1}",
            "statement": h["claim"]["statement"],
            "score_expr": h["claim"]["score_expr"],
            "heldout_within_group_pw": h["verifier_receipt"]["within_group_pairwise_acc"],
            "pw_ci95": h["verifier_receipt"]["within_group_pw_ci95"],
            "heldout_auc": h["verifier_receipt"]["auc"],
        }
        for i, h in enumerate(verified_hyps)
    ]
    pk = f"\nPRIOR VERIFIED KNOWLEDGE ALREADY IN STORE (you should COMPOSE with these verified features!):\n{prior_knowledge_block}\n" if prior_knowledge_block else ""
    return (
        f"You are an autonomous algorithm designer ({opaque_tag}).\n"
        "Below are the empirically verified transition scoring rules discovered from held-out counterfactual branching:\n"
        f"```json\n{json.dumps(summary, indent=2)}\n```\n"
        f"{pk}"
        "DECISION:\n"
        "Translate the verified scoring rules into a fast, clean `select_var(candidates, rng)` selector "
        "(with light stochastic tie-breaking / exploration noise so the walk does not get stuck in cycles), "
        "or abstain cleanly with `\"decision\": \"NO_VALID_MODIFICATION\"`.\n"
        f"{OPAQUE_SELECTOR_API}\n"
        "Return ONLY a single JSON object inside ```json ... ```:\n"
        "{\"decision\": \"PROPOSE_PLUGIN\" | \"NO_VALID_MODIFICATION\", \"causal_rationale\": \"...\", \"operator_name\": \"...\", \"plugin_source\": \"...\"}\n"
    )


def build_p3a_none_prompt(opaque_tag: str, attempt_idx: int) -> str:
    return (
        f"Design a discrete local-search move selector ({opaque_tag}, Attempt {attempt_idx}).\n"
        "No empirical transition logs are provided. Each candidate move is described by opaque integer features `f0..f9`.\n"
        f"{OPAQUE_SELECTOR_API}\n"
        "Design `select_var(candidates, rng)` from first principles (or abstain with `NO_VALID_MODIFICATION`).\n"
        "Return ONLY a single JSON object inside ```json ... ```:\n"
        "{\"decision\": \"PROPOSE_PLUGIN\" | \"NO_VALID_MODIFICATION\", \"causal_rationale\": \"...\", \"operator_name\": \"...\", \"plugin_source\": \"...\"}\n"
    )


def verify_opaque_score_expr(
    score_expr: str,
    hold_encoded: Sequence[Dict[str, Any]],
    *,
    allowed_vars: Sequence[str],
    min_pw: float = 0.58,
    seed: int = 20261130,
) -> Dict[str, Any]:
    """Independently verify a committed opaque scoring rule on held-out counterfactual groups."""
    tree, err = _parse_safe_expr(score_expr, frozenset(allowed_vars))
    if err or tree is None:
        return {"passes_gate": False, "reason": f"ast_error: {err}", "within_group_pairwise_acc": 0.5, "within_group_pw_ci95": [0.5, 0.5], "auc": 0.5}

    def _fn(f: Dict[str, int]) -> float:
        try:
            v = _eval_node(tree, f)
            return float(int(v) if isinstance(v, bool) else v)
        except Exception:
            return 0.0

    ev = task_clustered_bootstrap_eval(hold_encoded, _fn, label_key="improved_unsat", n_boot=250, seed=seed)
    pw = ev["within_group_pairwise_acc"]
    ci_lo = ev["within_group_pw_ci95"][0]
    ok = (pw >= min_pw) and (ci_lo > 0.51)
    return {
        "passes_gate": bool(ok),
        "reason": f"pw={pw:.3f} CI=[{ci_lo:.3f},{ev['within_group_pw_ci95'][1]:.3f}] auc={ev['auc']:.3f}",
        **ev,
    }


def compile_sat_selector_plugin(plugin_source: str) -> Callable[[Sequence[Dict[str, int]], random.Random], int]:
    """AST-validate and compile `select_var(candidates, rng)`."""
    # Reuse Sprint 14 AST safety checker (wrap check with select_var hook check)
    try:
        tree = ast.parse(plugin_source)
    except SyntaxError as exc:
        raise ValueError(f"SyntaxError: {exc}") from exc
    forbidden_imp = {"os", "sys", "subprocess", "socket", "pathlib", "shutil", "ctypes", "importlib", "multiprocessing", "threading", "inspect", "builtins"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for al in node.names:
                if al.name.split(".")[0] in forbidden_imp:
                    raise ValueError(f"Forbidden import: {al.name}")
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in forbidden_imp:
            raise ValueError(f"Forbidden import from: {node.module}")
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            raise ValueError(f"Forbidden dunder access: {node.attr}")
    ns: Dict[str, Any] = {}
    exec(compile(plugin_source, "s16_sat_plugin", "exec"), ns)
    fn = ns.get("select_var")
    if not callable(fn):
        raise ValueError("Plugin must define callable `select_var(candidates, rng)`")
    # Quick smoke call
    rng = random.Random(0)
    sample = [{f"f{i}": i for i in range(10)} for _ in range(3)]
    out = fn(sample, rng)
    if not isinstance(out, int) or out not in (0, 1, 2):
        raise ValueError(f"Smoke test returned invalid index: {out!r}")
    return fn


def _parse_and_smoke_sat_plugin(raw: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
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
    try:
        compile_sat_selector_plugin(src)
    except Exception as exc:
        return None, f"compile_smoke_error: {exc}"
    return {
        "decision": "PROPOSE_PLUGIN",
        "causal_rationale": str(obj.get("causal_rationale", ""))[:400],
        "operator_name": str(obj.get("operator_name", "sat_selector"))[:80],
        "plugin_source": src,
        "plugin_sha256": hashlib.sha256(src.encode("utf-8")).hexdigest(),
    }, None


def build_symbolic_opaque_selector(
    dev_encoded: Sequence[Dict[str, Any]],
    opaque_vars: Sequence[str],
    *,
    noise: float = 0.25,
) -> Tuple[Dict[str, Any], Callable[[Sequence[Dict[str, int]], random.Random], int]]:
    """$0 LLM-spend deterministic SYMBOLIC discovery arm (L2 linear + depth-2 tree over opaque `f0..f9`)."""
    top_w, l2_fn = fit_l2_linear_scorer(dev_encoded, opaque_vars, "improved_unsat", l2=8.0, steps=70)
    tree_desc, tree_fn = fit_symbolic_depth2_tree(dev_encoded, opaque_vars, "improved_unsat")

    def _sel(cands: Sequence[Dict[str, int]], rng: random.Random) -> int:
        if rng.random() < noise:
            return rng.randrange(len(cands))
        sc = [l2_fn(c) for c in cands]
        best = max(sc)
        return rng.choice([i for i, v in enumerate(sc) if v == best])

    meta = {"top_l2_weights": top_w, "depth2_tree": tree_desc, "noise": noise}
    return meta, _sel


def run_p3a_blinded_sat_study(
    out_path: Path,
    *,
    n_episodes: int = 4,
    max_budget_usd: float = 5.0,
    model: str = DEFAULT_MODEL,
    workers: int = 3,
    stage: str = "all",  # propose | eval | all
) -> Dict[str, Any]:
    """Run Track P3A Blinded 4-Arm Calibration (`REAL`, `SHUFFLED`, `NONE`, `$0 SYMBOLIC`) on Barthel 3-SAT."""
    suites, mans = build_s16_sat_suites()
    dev_insts = suites["SAT_DEV"]
    val_insts = suites["SAT_VAL"]
    id_insts = suites["SAT_SEALED_ID"]
    ood_insts = suites["SAT_SEALED_OOD"]

    dev_cf_raw = collect_sat_counterfactual_dataset(dev_insts, states_per_inst=14, followup_flips=40, policy_fn=None)
    val_cf_raw = collect_sat_counterfactual_dataset(val_insts, states_per_inst=14, followup_flips=40, policy_fn=None)
    dev_cf_shuf_raw = make_within_group_shuffled_dataset(dev_cf_raw, label_key="improved_unsat", seed=1601)
    val_cf_shuf_raw = make_within_group_shuffled_dataset(val_cf_raw, label_key="improved_unsat", seed=1602)

    if out_path.exists():
        state = json.loads(out_path.read_text(encoding="utf-8"))
    else:
        state = {
            "track": "P3A_BLINDED_SAT_CALIBRATION",
            "model": model,
            "manifests": mans,
            "total_cost_usd": 0.0,
            "episodes": {},
            "symbolic_baseline": None,
            "sealed_baselines": {},
            "sealed_episode_results": {},
            "negative_result_ledger": [],
        }

    lock = threading.Lock()

    def _save() -> None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    _save()

    # $0 SYMBOLIC arm (evaluated on identical opaque codec!)
    if state["symbolic_baseline"] is None:
        codec_sym = OpaqueFeatureCodec(episode_seed=999)
        dev_enc = _encode_cf_records(dev_cf_raw, codec_sym)
        val_enc = _encode_cf_records(val_cf_raw, codec_sym)
        sym_meta, sym_fn = build_symbolic_opaque_selector(dev_enc, codec_sym.opaque_vars, noise=0.25)
        _, l2_raw = fit_l2_linear_scorer(dev_enc, codec_sym.opaque_vars, "improved_unsat", l2=8.0, steps=70)
        val_pred = task_clustered_bootstrap_eval(val_enc, l2_raw, label_key="improved_unsat")
        state["symbolic_baseline"] = {
            "cost_usd": 0.0,
            "codec_map": codec_sym.opaque_to_raw,
            "meta": sym_meta,
            "val_predictive": val_pred,
            "val_eval_005s": evaluate_sat_selector(val_insts, sym_fn, wall_limit_sec=0.05, seeds=(0, 1, 2), codec=codec_sym),
            "sealed_id_005s": evaluate_sat_selector(id_insts, sym_fn, wall_limit_sec=0.05, seeds=(0, 1, 2), codec=codec_sym),
            "sealed_ood_010s": evaluate_sat_selector(ood_insts, sym_fn, wall_limit_sec=0.10, seeds=(0, 1, 2), codec=codec_sym),
        }
        _save()
        print(
            f"  [P3A $0 SYMBOLIC] val_pw={val_pred['within_group_pairwise_acc']:.3f} | "
            f"ID_sol={state['symbolic_baseline']['sealed_id_005s']['solve_rate']:.3f} PAR2={state['symbolic_baseline']['sealed_id_005s']['par2_sec']:.4f}s | "
            f"OOD_sol={state['symbolic_baseline']['sealed_ood_010s']['solve_rate']:.3f} PAR2={state['symbolic_baseline']['sealed_ood_010s']['par2_sec']:.4f}s",
            flush=True,
        )

    if stage in ("propose", "all"):
        todo = [
            (ep_idx, arm, f"{arm}_EP{ep_idx:02d}")
            for ep_idx in range(1, n_episodes + 1)
            for arm in P3A_LLM_ARMS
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
            otag = _opaque_session_tag("p3a", arm, ep_idx)
            # Unique per-episode randomized feature permutation!
            ep_seed = 16000 + ep_idx * 31 + P3A_LLM_ARMS.index(arm)
            codec = OpaqueFeatureCodec(episode_seed=ep_seed)
            ep_cost = 0.0
            local_neg: List[Dict[str, Any]] = []
            ep_rec: Dict[str, Any] = {
                "episode_id": epid,
                "opaque_tag": otag,
                "arm": arm,
                "episode_seed": ep_seed,
                "codec_opaque_to_raw": codec.opaque_to_raw,
                "hypotheses_tested": [],
                "passing_hypotheses": [],
                "plugin_attempts": [],
                "promoted_plugin_idx": None,
                "status": "STARTED",
            }

            if arm in ("REAL", "SHUFFLED"):
                dev_enc = _encode_cf_records(dev_cf_raw if arm == "REAL" else dev_cf_shuf_raw, codec)
                val_enc = _encode_cf_records(val_cf_raw if arm == "REAL" else val_cf_shuf_raw, codec)
                true_val_enc = _encode_cf_records(val_cf_raw, codec)
                sample_rows = _sample_informative_cf_groups(dev_enc, n_groups=26, seed=ep_seed)

                all_tested: List[Dict[str, Any]] = []
                feedback: List[Dict[str, Any]] = []
                for rnd in (1, 2):
                    if rnd == 2 and not feedback:
                        break
                    if not _budget_ok():
                        break
                    pr = build_p3a_predict_prompt(sample_rows, f"{otag}_R{rnd}", feedback if rnd == 2 else None)
                    try:
                        raw_c, c_usd = _call_claude_isolated(pr, model=model)
                        _add_cost(c_usd)
                        ep_cost += c_usd
                        raw_hyps = (_extract_json_object(raw_c)).get("hypotheses") or []
                    except Exception as exc:
                        local_neg.append({"episode": epid, "stage": f"predict_r{rnd}", "reason": str(exc)})
                        break

                    feedback = []
                    for hi, rh in enumerate(raw_hyps[:4]):
                        cid = f"{epid}_r{rnd}_h{hi + 1}"
                        expr = str(rh.get("score_expr", "")).strip()
                        stmt = str(rh.get("statement", ""))[:350]
                        vr = verify_opaque_score_expr(expr, val_enc, allowed_vars=codec.opaque_vars, min_pw=0.65, seed=ep_seed + rnd * 10 + hi)
                        te = vr if arm == "REAL" else verify_opaque_score_expr(expr, true_val_enc, allowed_vars=codec.opaque_vars, min_pw=0.65, seed=ep_seed + rnd * 10 + hi)
                        all_tested.append({"round": rnd, "claim": {"claim_id": cid, "statement": stmt, "score_expr": expr}, "verifier_receipt": vr, "true_world_eval": te})
                        if not vr["passes_gate"]:
                            local_neg.append({"episode": epid, "claim_id": cid, "reason": vr["reason"]})
                            feedback.append({"rule_id": f"r{rnd}_h{hi + 1}", "reason": vr["reason"]})

                ep_rec["hypotheses_tested"] = all_tested
                passing = [h for h in all_tested if h["verifier_receipt"]["passes_gate"]]
                passing.sort(key=lambda h: (-float(h["verifier_receipt"]["within_group_pairwise_acc"]), h["claim"]["claim_id"]))
                ep_rec["passing_hypotheses"] = [h["claim"]["claim_id"] for h in passing[:2]]

                if not passing:
                    ep_rec["status"] = "ABSTAINED_NO_PREDICTIVE_RULE"
                    local_neg.append({"episode": epid, "stage": "select", "reason": "No rule passed held-out counterfactual gate."})
                elif _budget_ok():
                    cp = build_p3a_compile_prompt(passing[:2], otag)
                    try:
                        raw_p, p_usd = _call_claude_isolated(cp, model=model)
                        _add_cost(p_usd)
                        ep_cost += p_usd
                        art, perr = _parse_and_smoke_sat_plugin(raw_p)
                        ep_rec["plugin_attempts"].append({"valid": art is not None, "error": perr, "artifact": art})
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
                # NONE arm: 2 direct attempts with NO traces & opaque `f0..f9`
                for att in (1, 2):
                    if not _budget_ok():
                        break
                    up = build_p3a_none_prompt(otag, att)
                    try:
                        raw_p, p_usd = _call_claude_isolated(up, model=model)
                        _add_cost(p_usd)
                        ep_cost += p_usd
                        art, perr = _parse_and_smoke_sat_plugin(raw_p)
                        ep_rec["plugin_attempts"].append({"valid": art is not None, "error": perr, "artifact": art})
                    except Exception as exc:
                        ep_rec["plugin_attempts"].append({"valid": False, "error": str(exc), "artifact": None})
                valid_idxs = [i for i, a in enumerate(ep_rec["plugin_attempts"]) if a.get("valid") and a["artifact"]["decision"] == "PROPOSE_PLUGIN"]
                ep_rec["status"] = "PLUGIN_COMPILED" if valid_idxs else "ABSTAINED_OR_FAILED"
                ep_rec["promoted_plugin_idx"] = valid_idxs[0] if valid_idxs else None

            ep_rec["cost_usd"] = round(ep_cost, 6)
            with lock:
                state["episodes"][epid] = ep_rec
                state["negative_result_ledger"].extend(local_neg)
                _save()
                print(
                    f"  [P3A {epid:16s}] {ep_rec['status']:28s} | pass_hyps={len(ep_rec['passing_hypotheses'])} | ${ep_cost:.3f} (cum=${state['total_cost_usd']:.2f})",
                    flush=True,
                )

        if workers <= 1:
            for it in todo:
                _run_ep(it)
        else:
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
                list(ex.map(_run_ep, todo))

    if stage in ("eval", "all"):
        if not state["sealed_baselines"]:
            for bname in ("OFF_NAIVE", "WALKSAT_SKC", "SCORE_AND_AGE_AB", "PROBSAT_CB23", "PAWS_WEIGHTED_AB"):
                fn = KNOWN_SAT_BASELINES[bname]
                state["sealed_baselines"][bname] = {
                    "SEALED_ID_005s": evaluate_sat_selector(id_insts, fn, wall_limit_sec=0.05, seeds=(0, 1, 2)),
                    "SEALED_OOD_010s": evaluate_sat_selector(ood_insts, fn, wall_limit_sec=0.10, seeds=(0, 1, 2)),
                }
                print(
                    f"  [SEALED BASE {bname:16s}] ID: sol={state['sealed_baselines'][bname]['SEALED_ID_005s']['solve_rate']:.3f} PAR2={state['sealed_baselines'][bname]['SEALED_ID_005s']['par2_sec']:.4f}s | "
                    f"OOD: sol={state['sealed_baselines'][bname]['SEALED_OOD_010s']['solve_rate']:.3f} PAR2={state['sealed_baselines'][bname]['SEALED_OOD_010s']['par2_sec']:.4f}s",
                    flush=True,
                )
            _save()

        for epid, ep in sorted(state["episodes"].items()):
            if epid in state["sealed_episode_results"]:
                continue
            pidx = ep.get("promoted_plugin_idx")
            if pidx is None:
                continue
            codec = OpaqueFeatureCodec(episode_seed=int(ep["episode_seed"]))
            # For NONE arm with 2 attempts, select best on VAL fairly before sealed test!
            if ep["arm"] == "NONE":
                best_p2 = 1e9
                best_i = None
                for ai, att in enumerate(ep["plugin_attempts"]):
                    if att.get("valid") and att["artifact"]["decision"] == "PROPOSE_PLUGIN":
                        fn_a = compile_sat_selector_plugin(att["artifact"]["plugin_source"])
                        ev_v = evaluate_sat_selector(val_insts[:12], fn_a, wall_limit_sec=0.05, seeds=(0, 1), codec=codec)
                        if ev_v["par2_sec"] < best_p2:
                            best_p2 = ev_v["par2_sec"]
                            best_i = ai
                pidx = best_i
                ep["promoted_plugin_idx"] = best_i
            if pidx is None:
                continue
            fn = compile_sat_selector_plugin(ep["plugin_attempts"][pidx]["artifact"]["plugin_source"])
            ev_id = evaluate_sat_selector(id_insts, fn, wall_limit_sec=0.05, seeds=(0, 1, 2), codec=codec)
            ev_ood = evaluate_sat_selector(ood_insts, fn, wall_limit_sec=0.10, seeds=(0, 1, 2), codec=codec)
            state["sealed_episode_results"][epid] = {
                "arm": ep["arm"],
                "operator_name": ep["plugin_attempts"][pidx]["artifact"].get("operator_name"),
                "SEALED_ID_005s": ev_id,
                "SEALED_OOD_010s": ev_ood,
            }
            _save()
            print(
                f"  [P3A SEALED {epid:16s}] ID: sol={ev_id['solve_rate']:.3f} PAR2={ev_id['par2_sec']:.4f}s | "
                f"OOD: sol={ev_ood['solve_rate']:.3f} PAR2={ev_ood['par2_sec']:.4f}s",
                flush=True,
            )

    return state


def run_p4_cumulative_vs_memoryless_study(
    out_path: Path,
    vks_path: Path,
    *,
    n_episodes: int = 6,
    max_budget_usd: float = 10.0,
    model: str = DEFAULT_MODEL,
    workers: int = 3,
    stage: str = "all",  # propose | eval | all
) -> Dict[str, Any]:
    """Track P4: Cumulative Lineage (VerifiedKnowledgeStore + residual traces of SAT_STRONG_BASE)
    vs. Equal-Budget Memoryless Lineage (no accumulated knowledge, raw naive traces) + $0 SYMBOLIC_RESIDUAL.
    """
    suites, mans = build_s16_sat_suites()
    dev_insts = suites["SAT_DEV"]
    val_insts = suites["SAT_VAL"]
    id_insts = suites["SAT_SEALED_ID"]
    ood_insts = suites["SAT_SEALED_OOD"]

    strong_fn = KNOWN_SAT_BASELINES["SCORE_AND_AGE_AB"]
    assert strong_fn is not None

    # Residual counterfactual traces from ALREADY-SATURATED `SCORE_AND_AGE_AB` (`A+B`) vs raw `OFF_NAIVE` traces
    dev_res_raw = collect_sat_counterfactual_dataset(dev_insts, states_per_inst=14, followup_flips=40, policy_fn=strong_fn, seed_base=20261140)
    val_res_raw = collect_sat_counterfactual_dataset(val_insts, states_per_inst=14, followup_flips=40, policy_fn=strong_fn, seed_base=20261141)
    dev_naive_raw = collect_sat_counterfactual_dataset(dev_insts, states_per_inst=14, followup_flips=40, policy_fn=None, seed_base=20261142)
    val_naive_raw = collect_sat_counterfactual_dataset(val_insts, states_per_inst=14, followup_flips=40, policy_fn=None, seed_base=20261143)

    if out_path.exists():
        state = json.loads(out_path.read_text(encoding="utf-8"))
    else:
        # Step 1: Verified factorial A / B / A+B composition inside tamper-evident VerifiedKnowledgeStore!
        def _age_only(feats: Sequence[Dict[str, int]], rng: random.Random) -> int:
            if rng.random() < 0.25:
                return rng.randrange(len(feats))
            ma = max(f["flip_age"] for f in feats)
            return rng.choice([i for i, f in enumerate(feats) if f["flip_age"] == ma])

        ev_off = evaluate_sat_selector(val_insts, None, wall_limit_sec=0.05, seeds=(0, 1, 2))
        ev_a = evaluate_sat_selector(val_insts, KNOWN_SAT_BASELINES["WALKSAT_SKC"], wall_limit_sec=0.05, seeds=(0, 1, 2))
        ev_b = evaluate_sat_selector(val_insts, _age_only, wall_limit_sec=0.05, seeds=(0, 1, 2))
        ev_ab = evaluate_sat_selector(val_insts, strong_fn, wall_limit_sec=0.05, seeds=(0, 1, 2))

        store = build_seed_knowledge_store()
        art_a = KnowledgeArtifact(
            name="sat_discovery_a_min_break",
            claim="Selecting candidate moves minimizing break_cnt (with zero-break freebie and light noise) dramatically reduces PAR-2.",
            scope="barthel_3sat_local_search",
            formal_preconditions=["unsat_clause_3_candidates"],
            predicate_expr="-break_cnt",
            operator_source="make_walksat_skc_selector(0.35)",
            verification_status="EMPIRICAL_ASSOCIATION",
            lifecycle_state="VERIFIED",
            confidence={"val_solve_rate": ev_a["solve_rate"], "val_par2": ev_a["par2_sec"]},
            evidence_receipts=[{"split": "SAT_VAL_005s", "solve_rate": ev_a["solve_rate"], "par2": ev_a["par2_sec"]}],
            counterexamples=[],
            measured_costs={"cpu_sec": ev_a["total_cpu_sec"], "inspections": ev_a["total_inspections"]},
            compatibility_constraints=["composable_with:sat_discovery_b_max_age"],
            known_failure_regimes=["community_cluster_cycling"],
        )
        art_b = KnowledgeArtifact(
            name="sat_discovery_b_max_age",
            claim="Maximizing flip_age (least-recently-flipped variable) fails standalone but breaks ties epistatically when composed with min break_cnt.",
            scope="barthel_3sat_local_search",
            formal_preconditions=["unsat_clause_3_candidates"],
            predicate_expr="flip_age",
            operator_source="age_tiebreak",
            verification_status="EMPIRICAL_ASSOCIATION",
            lifecycle_state="CONTEXT_DEPENDENT",
            confidence={"standalone_solve_rate": ev_b["solve_rate"], "standalone_par2": ev_b["par2_sec"], "epistatic": True},
            evidence_receipts=[{"split": "SAT_VAL_005s_standalone", "solve_rate": ev_b["solve_rate"], "par2": ev_b["par2_sec"]}],
            counterexamples=[{"note": "Standalone performance collapses (0% solved on Barthel 0.05s); retained as CONTEXT_DEPENDENT for composition!"}],
            measured_costs={"cpu_sec": ev_b["total_cpu_sec"]},
            compatibility_constraints=["requires_context:sat_discovery_a_min_break"],
            known_failure_regimes=["fails_standalone_without_break_filter"],
        )
        id_a = store.register(art_a)
        id_b = store.register(art_b)
        comp_ab = store.compose(
            id_a,
            id_b,
            composed_name="sat_composed_a_plus_b",
            composed_claim="Minimize break_cnt and tie-break by max flip_age (with zero-break freebie + exploration noise).",
            composed_operator_source="make_score_and_age_selector(0.30)",
            measured_costs={"cpu_sec": ev_ab["total_cpu_sec"], "inspections": ev_ab["total_inspections"]},
        )
        # Independently certify A+B with verified PAR-2 receipt!
        comp_ab = store.promote_with_certificate(
            comp_ab.artifact_id,
            verifier_receipt={"split": "SAT_VAL_005s", "solve_rate": ev_ab["solve_rate"], "par2": ev_ab["par2_sec"], "vs_a_par2_drop": round(ev_a["par2_sec"] - ev_ab["par2_sec"], 5)},
        )
        vks_digest = store.save(vks_path)

        state = {
            "track": "P4_CUMULATIVE_VS_MEMORYLESS",
            "model": model,
            "manifests": mans,
            "vks_path": str(vks_path),
            "vks_store_digest": vks_digest,
            "vks_factorial_ab": {"OFF": ev_off, "A_BREAK": ev_a, "B_AGE_STANDALONE": ev_b, "AB_COMPOSED": ev_ab},
            "total_cost_usd": 0.0,
            "episodes": {},
            "symbolic_residual": None,
            "sealed_baselines": {},
            "sealed_episode_results": {},
            "negative_result_ledger": [],
        }

    lock = threading.Lock()

    def _save() -> None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    _save()

    # $0 SYMBOLIC_RESIDUAL baseline (L2 residual scorer composed on top of A+B!)
    if state["symbolic_residual"] is None:
        codec_sr = OpaqueFeatureCodec(episode_seed=888)
        dev_enc = _encode_cf_records(dev_res_raw, codec_sr)
        val_enc = _encode_cf_records(val_res_raw, codec_sr)
        top_w, l2_res = fit_l2_linear_scorer(dev_enc, codec_sr.opaque_vars, "improved_unsat", l2=10.0, steps=70)
        val_pred = task_clustered_bootstrap_eval(val_enc, l2_res, label_key="improved_unsat")
        f_brk = codec_sr.raw_to_opaque["break_cnt"]
        f_age = codec_sr.raw_to_opaque["flip_age"]
        brk_zero_sr = codec_sr.offsets[f_brk]

        def _sym_composed(cands: Sequence[Dict[str, int]], rng: random.Random) -> int:
            zeros = [i for i, c in enumerate(cands) if c[f_brk] == brk_zero_sr]
            if zeros:
                best_z = max((l2_res(cands[i]), cands[i][f_age]) for i in zeros)
                return rng.choice([i for i in zeros if (l2_res(cands[i]), cands[i][f_age]) == best_z])
            if rng.random() < 0.25:
                return rng.randrange(len(cands))
            sc = [(-(c[f_brk] - brk_zero_sr) + 1.5 * l2_res(c), c[f_age]) for c in cands]
            best = max(sc)
            return rng.choice([i for i, v in enumerate(sc) if v == best])

        state["symbolic_residual"] = {
            "cost_usd": 0.0,
            "top_l2_weights": top_w,
            "val_predictive": val_pred,
            "SEALED_ID_005s": evaluate_sat_selector(id_insts, _sym_composed, wall_limit_sec=0.05, seeds=(0, 1, 2), codec=codec_sr),
            "SEALED_OOD_010s": evaluate_sat_selector(ood_insts, _sym_composed, wall_limit_sec=0.10, seeds=(0, 1, 2), codec=codec_sr),
        }
        _save()
        print(
            f"  [P4 $0 SYMBOLIC_RESIDUAL] val_pw={val_pred['within_group_pairwise_acc']:.3f} | "
            f"ID: sol={state['symbolic_residual']['SEALED_ID_005s']['solve_rate']:.3f} PAR2={state['symbolic_residual']['SEALED_ID_005s']['par2_sec']:.4f}s | "
            f"OOD: sol={state['symbolic_residual']['SEALED_OOD_010s']['solve_rate']:.3f} PAR2={state['symbolic_residual']['SEALED_OOD_010s']['par2_sec']:.4f}s",
            flush=True,
        )

    if stage in ("propose", "all"):
        lineages = ("CUMULATIVE", "MEMORYLESS")
        todo = [
            (ep_idx, lin, f"{lin}_EP{ep_idx:02d}")
            for ep_idx in range(1, n_episodes + 1)
            for lin in lineages
            if f"{lin}_EP{ep_idx:02d}" not in state["episodes"]
        ]

        def _budget_ok() -> bool:
            with lock:
                return state["total_cost_usd"] < max_budget_usd

        def _add_cost(delta: float) -> float:
            with lock:
                state["total_cost_usd"] = round(state["total_cost_usd"] + delta, 6)
                return state["total_cost_usd"]

        def _run_lin(item: Tuple[int, str, str]) -> None:
            ep_idx, lin, epid = item
            if not _budget_ok():
                return
            otag = _opaque_session_tag("p4_lin", lin, ep_idx)
            ep_seed = 26000 + ep_idx * 41 + (0 if lin == "CUMULATIVE" else 1)
            codec = OpaqueFeatureCodec(episode_seed=ep_seed)
            ep_cost = 0.0
            local_neg: List[Dict[str, Any]] = []

            if lin == "CUMULATIVE":
                dev_enc = _encode_cf_records(dev_res_raw, codec)
                val_enc = _encode_cf_records(val_res_raw, codec)
                f_brk = codec.raw_to_opaque["break_cnt"]
                f_age = codec.raw_to_opaque["flip_age"]
                brk_zero = codec.offsets[f_brk]
                pk_block = (
                    f"- Verified Artifact A (`{f_brk}`): Minimizing `{f_brk}` (and immediately taking `{f_brk} == {brk_zero}` when available, "
                    f"which is the zero-cost floor of `{f_brk}`) is strongly beneficial (PAR-2 drop from 0.100s to 0.049s).\n"
                    f"- Context-Dependent Artifact B (`{f_age}`): Maximizing `{f_age}` fails standalone (0% solved), "
                    f"but when composed as a tie-breaker with minimizing `{f_brk}` (with ~0.25-0.30 random exploration noise), it cuts PAR-2 to 0.038s (69.4% solved).\n"
                    f"- The counterfactual table below shows RESIDUAL failures of the already-composed A+B solver. "
                    f"Look for an additional residual signal C among the remaining features to compose with `{f_brk}` (floor `{brk_zero}`) and `{f_age}`!"
                )
            else:
                dev_enc = _encode_cf_records(dev_naive_raw, codec)
                val_enc = _encode_cf_records(val_naive_raw, codec)
                pk_block = ""

            sample_rows = _sample_informative_cf_groups(dev_enc, n_groups=26, seed=ep_seed)
            all_tested: List[Dict[str, Any]] = []
            feedback: List[Dict[str, Any]] = []
            for rnd in (1, 2):
                if rnd == 2 and not feedback:
                    break
                if not _budget_ok():
                    break
                pr = build_p3a_predict_prompt(sample_rows, f"{otag}_R{rnd}", feedback if rnd == 2 else None, prior_knowledge_block=pk_block)
                try:
                    raw_c, c_usd = _call_claude_isolated(pr, model=model)
                    _add_cost(c_usd)
                    ep_cost += c_usd
                    raw_hyps = (_extract_json_object(raw_c)).get("hypotheses") or []
                except Exception as exc:
                    local_neg.append({"episode": epid, "stage": f"predict_r{rnd}", "reason": str(exc)})
                    break

                feedback = []
                for hi, rh in enumerate(raw_hyps[:4]):
                    cid = f"{epid}_r{rnd}_h{hi + 1}"
                    expr = str(rh.get("score_expr", "")).strip()
                    stmt = str(rh.get("statement", ""))[:350]
                    vr = verify_opaque_score_expr(expr, val_enc, allowed_vars=codec.opaque_vars, min_pw=0.56, seed=ep_seed + rnd * 10 + hi)
                    all_tested.append({"round": rnd, "claim": {"claim_id": cid, "statement": stmt, "score_expr": expr}, "verifier_receipt": vr})
                    if not vr["passes_gate"]:
                        local_neg.append({"episode": epid, "claim_id": cid, "reason": vr["reason"]})
                        feedback.append({"rule_id": f"r{rnd}_h{hi + 1}", "reason": vr["reason"]})

            passing = [h for h in all_tested if h["verifier_receipt"]["passes_gate"]]
            passing.sort(key=lambda h: (-float(h["verifier_receipt"]["within_group_pairwise_acc"]), h["claim"]["claim_id"]))

            ep_rec: Dict[str, Any] = {
                "episode_id": epid,
                "lineage": lin,
                "opaque_tag": otag,
                "episode_seed": ep_seed,
                "codec_opaque_to_raw": codec.opaque_to_raw,
                "hypotheses_tested": all_tested,
                "passing_hypotheses": [h["claim"]["claim_id"] for h in passing[:2]],
                "plugin_attempts": [],
                "promoted_plugin_idx": None,
                "status": "STARTED",
            }
            if not passing:
                ep_rec["status"] = "ABSTAINED_NO_PREDICTIVE_RULE"
            elif _budget_ok():
                cp = build_p3a_compile_prompt(passing[:2], otag, prior_knowledge_block=pk_block)
                try:
                    raw_p, p_usd = _call_claude_isolated(cp, model=model)
                    _add_cost(p_usd)
                    ep_cost += p_usd
                    art, perr = _parse_and_smoke_sat_plugin(raw_p)
                    ep_rec["plugin_attempts"].append({"valid": art is not None, "error": perr, "artifact": art})
                    if art and art["decision"] == "NO_VALID_MODIFICATION":
                        ep_rec["status"] = "ABSTAINED_AT_COMPILE"
                    elif art is not None:
                        ep_rec["status"] = "PLUGIN_COMPILED"
                        ep_rec["promoted_plugin_idx"] = 0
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
                    f"  [P4 {epid:18s}] {ep_rec['status']:28s} | pass_hyps={len(ep_rec['passing_hypotheses'])} | ${ep_cost:.3f} (cum=${state['total_cost_usd']:.2f})",
                    flush=True,
                )

        if workers <= 1:
            for it in todo:
                _run_lin(it)
        else:
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
                list(ex.map(_run_lin, todo))

    if stage in ("eval", "all"):
        if not state["sealed_baselines"]:
            for bname in ("OFF_NAIVE", "WALKSAT_SKC", "SCORE_AND_AGE_AB", "PROBSAT_CB23", "PAWS_WEIGHTED_AB"):
                fn = KNOWN_SAT_BASELINES[bname]
                state["sealed_baselines"][bname] = {
                    "SEALED_ID_005s": evaluate_sat_selector(id_insts, fn, wall_limit_sec=0.05, seeds=(0, 1, 2)),
                    "SEALED_OOD_010s": evaluate_sat_selector(ood_insts, fn, wall_limit_sec=0.10, seeds=(0, 1, 2)),
                }
            _save()

        for epid, ep in sorted(state["episodes"].items()):
            if epid in state["sealed_episode_results"]:
                continue
            pidx = ep.get("promoted_plugin_idx")
            if pidx is None:
                continue
            codec = OpaqueFeatureCodec(episode_seed=int(ep["episode_seed"]))
            fn = compile_sat_selector_plugin(ep["plugin_attempts"][pidx]["artifact"]["plugin_source"])
            ev_id = evaluate_sat_selector(id_insts, fn, wall_limit_sec=0.05, seeds=(0, 1, 2), codec=codec)
            ev_ood = evaluate_sat_selector(ood_insts, fn, wall_limit_sec=0.10, seeds=(0, 1, 2), codec=codec)
            state["sealed_episode_results"][epid] = {
                "lineage": ep["lineage"],
                "operator_name": ep["plugin_attempts"][pidx]["artifact"].get("operator_name"),
                "SEALED_ID_005s": ev_id,
                "SEALED_OOD_010s": ev_ood,
            }
            _save()
            print(
                f"  [P4 SEALED {epid:18s}] ID: sol={ev_id['solve_rate']:.3f} PAR2={ev_id['par2_sec']:.4f}s | "
                f"OOD: sol={ev_ood['solve_rate']:.3f} PAR2={ev_ood['par2_sec']:.4f}s",
                flush=True,
            )

    return state


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", choices=["p3a", "p4"], required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--vks", type=Path, default=None)
    ap.add_argument("--stage", choices=["propose", "eval", "all"], default="all")
    ap.add_argument("--episodes", type=int, default=4)
    ap.add_argument("--max-budget-usd", type=float, default=5.0)
    ap.add_argument("--workers", type=int, default=3)
    args = ap.parse_args()
    if args.track == "p3a":
        run_p3a_blinded_sat_study(args.out, n_episodes=args.episodes, max_budget_usd=args.max_budget_usd, workers=args.workers, stage=args.stage)
    else:
        vks_p = args.vks or args.out.with_suffix(".vks.json")
        run_p4_cumulative_vs_memoryless_study(args.out, vks_p, n_episodes=args.episodes, max_budget_usd=args.max_budget_usd, workers=args.workers, stage=args.stage)
