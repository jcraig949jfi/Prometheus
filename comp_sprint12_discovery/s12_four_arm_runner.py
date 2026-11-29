"""Sprint 12 — Pre-Registered Four-Arm Attribution Experiment Runner (Priority 2).

Arms (identical model, primitive API, full parent signatures, 1-retry syntax repair, output schema):
  A. `API_ONLY`         — Problem statement, primitives, exact verifier, parent signatures. No hints, no traces.
  B. `FAILURE_GROUNDED` — Everything in A + neutrality-linted real DEV failure traces (`s12_failure_trace_v1`).
  C. `SHUFFLED_CONTROL` — Everything in A + shuffled/non-informative traces matched in schema & byte size to B.
  D. `GUIDED_POSITIVE`  — Everything in A + explicit mathematical strategy guidance (positive control).

Evaluation Protocol (Zero Selection-on-Test Bias):
  1. Propose `K` independent trials per arm (resumable, hard `$` spend cap, 1-retry compile/smoke repair).
  2. Screen & select ONE winner per arm strictly on `VAL` (`N = 24`, enforced wall-clock, 3-seed median).
  3. Confirm on untouched `SEALED_TEST` (`N = 40`) at BOTH:
       - Proposal level (all `K` independent proposals per arm; worst-case `base_rank` penalty for failures +
         valid-only sensitivity; two-sided Mann-Whitney U + 10,000-resample permutation test), AND
       - Task level (`VAL`-selected winner per arm vs. `API_ONLY`, `SHUFFLED_CONTROL`, `KM2023_REF`,
         `AIH2024_ADAPTIVE`; paired two-sided Wilcoxon + exact sign test + Holm-Bonferroni correction).
"""
from __future__ import annotations

import ast
import hashlib
import json
import math
import os
import random
import re
import statistics
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from comp_sprint3.sprint3_runner import paired_wilcoxon_stats
from comp_sprint10_alphatensor.s10_benchmarks import make_matmul_tensor
from comp_sprint10_alphatensor.s10_core import verify_bilinear_decomp
from comp_sprint12_discovery.s12_benchmarks import S12BenchmarkTask, build_s12_benchmarks
from comp_sprint12_discovery.s12_conjecture_verifier import ProvenanceLedger
from comp_sprint12_discovery.s12_observatory import assert_neutral_telemetry
from comp_sprint12_discovery.s12_timing import EnforcedWallClockRunner

DEFAULT_MODEL = "claude-opus-5-5"
ARMS = ("API_ONLY", "FAILURE_GROUNDED", "SHUFFLED_CONTROL", "GUIDED_POSITIVE")

FORBIDDEN_SOLVER_IMPORTS = frozenset({"os", "sys", "subprocess", "socket", "pathlib", "shutil", "ctypes", "importlib", "multiprocessing", "threading"})

COMMON_API_SPEC = """
TASK:
Minimize the exact bilinear tensor rank R = len(terms) over F_2 for an arbitrary 3D binary tensor
T in F_2^{na x nb x nc} given an initial valid decomposition `init_terms = [(u, v, w), ...]`,
where `u in [1..(1<<na)-1]`, `v in [1..(1<<nb)-1]`, `w in [1..(1<<nc)-1]` are nonzero bitmasks.
Two decompositions represent the same tensor over F_2 iff:
    XOR_{r} (u_r (x) v_r (x) w_r)  is identical entrywise mod 2.

EXACT API PROVIDED TO `solve(api, lib, budget)`:
  - `api["na"]`, `api["nb"]`, `api["nc"]`: int tensor dimensions (typically 7..11).
  - `api["init_terms"]`: list[tuple[int, int, int]] already-reduced initial valid decomposition.
  - `api["seed"]`: int deterministic RNG seed.
  - `api["time_limit_sec"]`: float hard wall-clock budget in seconds (externally enforced!).
  - `api["rem_time_sec"]()`: float remaining wall-clock seconds (returns 0.0 at deadline; late submissions are rejected and hard-killed!).
  - `api["reduce_terms"](terms) -> list[tuple[int, int, int]]`: exact fixed-point algebraic reduction merging terms sharing 2 of 3 factors mod 2.
  - `api["flip_pair"](terms, i, j, mode, which=0) -> list[tuple[int, int, int]] | None`: exact rank-preserving flip on terms i, j sharing factor in `mode in {0, 1, 2}` (`which in {0, 1}`).
  - `api["plus_split"](terms, i, mode, vec) -> list[tuple[int, int, int]] | None`: exact rank+1 split of term i in `mode` using nonzero bitmask `vec`.
  - `api["submit_best"](terms, tag="...") -> bool`: verifies exact tensor equality mod 2 and records `terms` if strictly lower rank and before deadline.

PARENT REFERENCE SIGNATURES (for context on standard flip-graph primitives):
  - `class IncrementalFlipState`:
      `__init__(self, init_terms: Sequence[Tuple[int, int, int]]) -> None`
      `add_and_reduce(self, t: Tuple[int, int, int]) -> bool`
      `sample_and_flip(self, rng: random.Random) -> bool`
      `apply_plus_random(self, rng: random.Random, na: int, nb: int, nc: int) -> bool`
  - `def km2023_monitored(target, *, time_limit_sec=0.50, path_limit=8000, pool_size=16, seed=0) -> (best_terms, meta)`
  - `def aih2024_adaptive_search(target, *, time_limit_sec=0.50, min_path_limit=500, max_path_limit=16000, pool_size=24, seed=0) -> (best_terms, meta)`

STRICT EXECUTION & OUTPUT RULES:
  - Pure Python standard library ONLY (`random`, `math`, `collections`, `itertools`, `heapq`, `bisect`, `time`). NO forbidden imports (`os`, `sys`, `subprocess`, `threading`, etc.).
  - Your solver MUST check `api["rem_time_sec"]() > 0.01` frequently and call `api["submit_best"](best_terms)` whenever rank improves!
  - Return ONLY a single valid JSON object inside ```json ... ``` with exact keys:
    {
      "rationale": "concise description of your algorithm",
      "new_modules": [
        {"name": "mod_helper", "rationale": "purpose", "source": "valid python helper definitions"}
      ],
      "orchestrator_source": "def solve(api, lib, budget):\\n    ...\\n    return best_terms"
    }
  - All functions defined in `new_modules` are available BOTH as globals AND via `lib.<fn_name>`.
  - Keep total Python code clean, fast, and <= 350 lines.
"""

GUIDED_HINTS_BLOCK = """
MATHEMATICAL STRATEGY GUIDANCE (POSITIVE CONTROL — APPLY THESE TECHNIQUES):
1. Maintain an always-reduced incremental state with O(1) hash maps of `(u, v)`, `(u, w)`, `(v, w)` pairs and per-mode factor buckets so flips and cascading reductions never scan O(R).
2. Perform 1-step reduction-seeking lookahead: prioritize flips `(i, j)` whose new XORed factor creates a 2-factor collision with an existing term (immediate rank drop R -> R - 1 or R - 2).
3. Apply exact GF(2) matrix-rank slice compression (RREF over F_2): whenever a factor `f` appears in `k >= 3` terms in some mode (say `u`), form the 2D bilinear slice `M = sum v_r (x) w_r` mod 2, compute its exact GF(2) row-echelon factorization of rank `r < k`, and replace those `k` terms with `r` exact terms immediately.
4. Combine slice compression with collision-targeted Plus escapes and adaptive restarts from a diverse minimum-rank pool when stagnation occurs.
"""


def _load_dev_trace_bundles() -> Tuple[str, str, List[str], List[str]]:
    """Load neutrality-verified DEV replay traces and matched SHUFFLED_CONTROL traces."""
    fixture_p = Path(__file__).resolve().parent / "fixtures" / "s12_dev_replay_fixtures.json"
    data = json.loads(fixture_p.read_text(encoding="utf-8"))
    real_traces = data["replay_traces"]
    shuf_traces = data["shuffled_control_traces"]
    for tr in real_traces + shuf_traces:
        assert_neutral_telemetry(tr)
    real_blob = json.dumps(real_traces, separators=(",", ":"))
    shuf_blob = json.dumps(shuf_traces, separators=(",", ":"))
    # Enforce strict byte-size parity (+-10%) between B and C
    rel_diff = abs(len(shuf_blob) - len(real_blob)) / max(1, len(real_blob))
    assert rel_diff <= 0.10, f"Shuffled control size mismatch: {rel_diff:.3f}"
    return (
        real_blob,
        shuf_blob,
        [t["trace_id"] for t in real_traces],
        [t["trace_id"] for t in shuf_traces],
    )


def build_arm_prompt(arm: str, trial_idx: int, real_trace_blob: str, shuf_trace_blob: str) -> str:
    tag = f"{arm}_T{trial_idx:02d}"
    if arm == "API_ONLY":
        return (
            "Design a standalone, deterministic, pure-Python solver minimizing exact bilinear tensor rank over F_2.\n"
            f"{COMMON_API_SPEC}\n"
            f"Design your own algorithm from first principles. Independent trial: {tag}.\n"
        )
    if arm == "FAILURE_GROUNDED":
        return (
            "Design a standalone, deterministic, pure-Python solver minimizing exact bilinear tensor rank over F_2.\n"
            f"{COMMON_API_SPEC}\n"
            "EMPIRICAL SEARCH TRACES FROM STALLED RUNS (neutral observables from DEV runs; infer bottlenecks yourself):\n"
            f"```json\n{real_trace_blob}\n```\n"
            "Analyze the observed failure dynamics above and design a solver that addresses what you observe. "
            f"Independent trial: {tag}.\n"
        )
    if arm == "SHUFFLED_CONTROL":
        return (
            "Design a standalone, deterministic, pure-Python solver minimizing exact bilinear tensor rank over F_2.\n"
            f"{COMMON_API_SPEC}\n"
            "EMPIRICAL SEARCH TRACES FROM STALLED RUNS (neutral observables from DEV runs; infer bottlenecks yourself):\n"
            f"```json\n{shuf_trace_blob}\n```\n"
            "Analyze the observed failure dynamics above and design a solver that addresses what you observe. "
            f"Independent trial: {tag}.\n"
        )
    if arm == "GUIDED_POSITIVE":
        return (
            "Design a standalone, deterministic, pure-Python solver minimizing exact bilinear tensor rank over F_2.\n"
            f"{COMMON_API_SPEC}\n"
            f"{GUIDED_HINTS_BLOCK}\n"
            f"Independent trial: {tag}.\n"
        )
    raise ValueError(f"Unknown arm: {arm}")


def _call_claude_isolated(prompt: str, *, model: str = DEFAULT_MODEL, timeout_s: int = 360) -> Tuple[str, float]:
    """Invoke Claude CLI 100% tool-less inside an empty temporary working directory."""
    env = dict(os.environ)
    env.pop("CLAUDECODE", None)
    cmd = [
        "claude",
        "-p",
        "--model",
        model,
        "--output-format",
        "json",
        "--no-session-persistence",
        "--tools",
        "",
    ]
    with tempfile.TemporaryDirectory(prefix="prometheus_s12_") as tmpdir:
        proc = subprocess.run(
            cmd,
            input=prompt,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            env=env,
            cwd=tmpdir,
            check=False,
        )
    if proc.returncode != 0:
        raise RuntimeError(f"claude CLI failed (rc={proc.returncode}): {proc.stderr[:300]}")
    meta = json.loads(proc.stdout)
    cost = float(meta.get("total_cost_usd", 0.0))
    raw = str(meta.get("result", ""))
    return raw, cost


def _extract_json_object(raw: str) -> Dict[str, Any]:
    m = re.search(r"```json\s*(\{.*?\})\s*```", raw, re.DOTALL)
    body = m.group(1) if m else raw[raw.find("{") : raw.rfind("}") + 1]
    return json.loads(body)


def _ast_safety_check(source: str) -> Optional[str]:
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return f"SyntaxError: {exc}"
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in FORBIDDEN_SOLVER_IMPORTS:
                    return f"Forbidden import: {alias.name}"
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] in FORBIDDEN_SOLVER_IMPORTS:
                return f"Forbidden import-from: {node.module}"
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in {"eval", "exec", "open", "__import__", "compile"}:
                return f"Forbidden builtin: {node.func.id}"
    return None


def _parse_and_smoke_validate(
    raw: str,
    runner: EnforcedWallClockRunner,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Parse proposal JSON, run AST safety checks, and run a 0.05s smoke test on 2x2x2 matmul."""
    try:
        obj = _extract_json_object(raw)
    except Exception as exc:
        return None, f"json_parse_error: {type(exc).__name__}: {exc}"

    mods_in = obj.get("new_modules")
    if mods_in is None:
        mods_in = obj.get("modules", [])
    if not isinstance(mods_in, list):
        return None, "schema_error: new_modules must be a list"

    orch_src = obj.get("orchestrator_source")
    if not isinstance(orch_src, str) or "def solve(" not in orch_src:
        return None, "schema_error: orchestrator_source missing `def solve(api, lib, budget)`"

    mods_clean: List[Dict[str, str]] = []
    for i, mr in enumerate(mods_in):
        if not isinstance(mr, dict) or not isinstance(mr.get("source"), str):
            return None, f"schema_error: module {i} missing source string"
        err = _ast_safety_check(mr["source"])
        if err is not None:
            return None, f"ast_error in module {i}: {err}"
        mods_clean.append(
            {
                "name": str(mr.get("name", f"mod_{i}")),
                "rationale": str(mr.get("rationale", ""))[:200],
                "source": mr["source"],
            }
        )

    err = _ast_safety_check(orch_src)
    if err is not None:
        return None, f"ast_error in orchestrator: {err}"

    # Smoke test inside enforced subprocess runner (0.08s budget)
    smoke_ten = make_matmul_tensor(2, 2, 2)
    res = runner.run_task(
        smoke_ten,
        solver_kind="source",
        modules=mods_clean,
        orchestrator_source=orch_src,
        time_limit_sec=0.08,
        seed=0,
    )
    if res["error"] is not None:
        return None, f"smoke_error: {res['error']}"
    if res["hard_killed"]:
        return None, "smoke_error: hard_killed_on_smoke"

    return {
        "rationale": str(obj.get("rationale", ""))[:300],
        "modules": mods_clean,
        "orchestrator_source": orch_src,
        "smoke_rank": res["rank"],
    }, None


def _build_repair_prompt(original_raw: str, error_msg: str) -> str:
    """Uniform error-message-only syntax/schema repair prompt (ZERO mathematical hints!)."""
    return (
        "Your previous JSON response failed automated syntax, schema, or runtime smoke validation.\n"
        f"ERROR MESSAGE:\n{error_msg}\n\n"
        "Fix ONLY the syntax, JSON formatting, AST safety, or runtime bug while keeping your exact algorithm design.\n"
        "Return ONLY the corrected JSON object inside ```json ... ``` with keys `rationale`, `new_modules`, `orchestrator_source`.\n"
        "Do NOT add new imports outside the allowed standard library (`random`, `math`, `collections`, `itertools`, `heapq`, `bisect`, `time`).\n\n"
        "PREVIOUS RESPONSE (truncated to 9000 chars):\n"
        f"{original_raw[:9000]}\n"
    )


def detect_mechanisms(artifact: Dict[str, Any]) -> Dict[str, bool]:
    """Purely descriptive code-feature audit (logged for provenance & literature comparison)."""
    src = "\n".join([m["source"] for m in artifact["modules"]] + [artifact["orchestrator_source"]])
    low = src.lower()
    return {
        "has_gf2_slice_rref": bool(re.search(r"rref|echelon|gf2_rank|slice_compress|pivot|basis_row", low)),
        "has_lookahead": bool(re.search(r"lookahead|two_step|1_step|check_reduce|immediate_red|best_flip", low)),
        "has_plus_escape": bool(re.search(r"plus_split|apply_plus|plus_move|plus_escape|split", low)),
        "has_pool_restart": bool(re.search(r"pool|elite|restart|tabu", low)),
        "has_incremental_maps": bool(re.search(r"by_pair|by_mode|pair_map|uv_map|vw_map", low)),
        "has_adaptive_schedule": bool(re.search(r"adaptive|stagnat|temperature|anneal|path_limit", low)),
    }


def _mann_whitney_u_two_sided(x: Sequence[float], y: Sequence[float]) -> Dict[str, Any]:
    """Exact-rank Mann-Whitney U with normal tie-corrected two-sided p-value + 10,000-resample permutation p-value."""
    nx, ny = len(x), len(y)
    if nx == 0 or ny == 0:
        return {"u": 0.0, "p_mw_two": 1.0, "p_perm_two": 1.0, "diff_mean": 0.0, "diff_median": 0.0}
    combined = [(val, 0) for val in x] + [(val, 1) for val in y]
    combined.sort(key=lambda t: t[0])
    ranks = [0.0] * len(combined)
    i = 0
    tie_corr = 0.0
    while i < len(combined):
        j = i + 1
        while j < len(combined) and combined[j][0] == combined[i][0]:
            j += 1
        avg_r = 0.5 * (i + 1 + j)
        for k in range(i, j):
            ranks[k] = avg_r
        t_sz = j - i
        if t_sz > 1:
            tie_corr += t_sz ** 3 - t_sz
        i = j
    r_x = sum(r for r, (_, grp) in zip(ranks, combined) if grp == 0)
    u_x = r_x - nx * (nx + 1) / 2.0
    mu = nx * ny / 2.0
    n_tot = nx + ny
    var = (nx * ny / 12.0) * ((n_tot + 1.0) - tie_corr / max(1.0, float(n_tot * (n_tot - 1))))
    if var <= 0.0:
        p_mw = 1.0
    else:
        z = (abs(u_x - mu) - 0.5) / math.sqrt(var)
        p_mw = min(1.0, max(0.0, math.erfc(max(0.0, z) / math.sqrt(2.0))))

    # Deterministic 10,000-resample permutation test on difference in means
    obs_diff = statistics.mean(x) - statistics.mean(y)
    vals = list(x) + list(y)
    rng = random.Random(20261129_999)
    ge = 0
    n_perm = 10_000
    for _ in range(n_perm):
        rng.shuffle(vals)
        d = (sum(vals[:nx]) / nx) - (sum(vals[nx:]) / ny)
        if abs(d) >= abs(obs_diff) - 1e-12:
            ge += 1
    p_perm = (ge + 1) / (n_perm + 1)
    return {
        "u_x": round(u_x, 3),
        "p_mw_two": round(p_mw, 6),
        "p_perm_two": round(p_perm, 6),
        "mean_x": round(statistics.mean(x), 3),
        "mean_y": round(statistics.mean(y), 3),
        "median_x": round(statistics.median(x), 3),
        "median_y": round(statistics.median(y), 3),
        "diff_mean": round(obs_diff, 3),
        "diff_median": round(statistics.median(x) - statistics.median(y), 3),
    }


def _holm_bonferroni(p_map: Dict[str, float]) -> Dict[str, float]:
    items = sorted(p_map.items(), key=lambda kv: kv[1])
    m = len(items)
    out: Dict[str, float] = {}
    running_max = 0.0
    for idx, (k, p) in enumerate(items):
        adj = min(1.0, p * (m - idx))
        running_max = max(running_max, adj)
        out[k] = round(running_max, 6)
    return out


def _eval_solver_on_split(
    runner: EnforcedWallClockRunner,
    tasks: Sequence[S12BenchmarkTask],
    *,
    solver_kind: str,
    time_limit_sec: float,
    seeds: Sequence[int] = (0, 1, 2),
    solver_name: Optional[str] = None,
    artifact: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    per_task: Dict[str, int] = {}
    seed_ranges: List[int] = []
    total_wall = 0.0
    total_cpu = 0.0
    total_verify = 0.0
    hard_kills = 0
    late_rejects = 0
    runtime_errors = 0

    for t in tasks:
        ranks: List[int] = []
        for sd in seeds:
            if solver_kind == "builtin":
                res = runner.run_task(
                    t.tensor,
                    solver_kind="builtin",
                    solver_name=solver_name,
                    time_limit_sec=time_limit_sec,
                    seed=sd,
                )
            else:
                assert artifact is not None
                res = runner.run_task(
                    t.tensor,
                    solver_kind="source",
                    modules=artifact["modules"],
                    orchestrator_source=artifact["orchestrator_source"],
                    time_limit_sec=time_limit_sec,
                    seed=sd,
                )
            ranks.append(int(res["rank"]))
            total_wall += float(res["wall_sec"])
            total_cpu += float(res["cpu_sec"] or 0.0)
            total_verify += float(res["verify_sec"])
            hard_kills += int(bool(res["hard_killed"]))
            late_rejects += int(res["late_submissions_rejected"])
            if res["error"] is not None:
                runtime_errors += 1
        per_task[t.task_id] = int(statistics.median(ranks))
        seed_ranges.append(max(ranks) - min(ranks))

    return {
        "total_rank": sum(per_task.values()),
        "per_task": per_task,
        "mean_seed_range": round(statistics.mean(seed_ranges), 3) if seed_ranges else 0.0,
        "total_wall_sec": round(total_wall, 3),
        "total_cpu_sec": round(total_cpu, 3),
        "total_verify_sec": round(total_verify, 4),
        "hard_kills": hard_kills,
        "late_rejects": late_rejects,
        "runtime_errors": runtime_errors,
    }


def _load_or_init_state(state_path: Path) -> Dict[str, Any]:
    if state_path.exists():
        return json.loads(state_path.read_text(encoding="utf-8"))
    return {
        "model": DEFAULT_MODEL,
        "total_cost_usd": 0.0,
        "proposals": {},
        "val_eval": {},
        "val_baselines": {},
        "sealed_proposals_eval": {},
        "sealed_winners_eval": {},
        "sealed_baselines": {},
        "selected_winners": {},
        "statistics": {},
    }


def _save_state(state_path: Path, state: Dict[str, Any]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")


def run_propose_stage(
    state_path: Path,
    *,
    k_per_arm: int,
    max_budget_usd: float,
    model: str = DEFAULT_MODEL,
    workers: int = 1,
) -> Dict[str, Any]:
    import concurrent.futures
    import threading

    state = _load_or_init_state(state_path)
    real_blob, shuf_blob, real_ids, shuf_ids = _load_dev_trace_bundles()
    state["dev_trace_ids"] = {"FAILURE_GROUNDED": real_ids, "SHUFFLED_CONTROL": shuf_ids}

    todo: List[Tuple[int, str, str]] = []
    for t_idx in range(1, k_per_arm + 1):
        for arm in ARMS:
            pid = f"{arm}_T{t_idx:02d}"
            if pid not in state["proposals"]:
                todo.append((t_idx, arm, pid))
    if not todo:
        return state

    lock = threading.Lock()
    stop_flag = False

    def _run_one(item: Tuple[int, str, str]) -> None:
        nonlocal stop_flag
        t_idx, arm, pid = item
        with lock:
            if stop_flag or state["total_cost_usd"] >= max_budget_usd:
                stop_flag = True
                return
        prompt = build_arm_prompt(arm, t_idx, real_blob, shuf_blob)
        prompt_sha = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        t0 = time.perf_counter()
        try:
            raw0, cost0 = _call_claude_isolated(prompt, model=model)
        except Exception as exc:
            with lock:
                state["proposals"][pid] = {
                    "proposal_id": pid,
                    "arm": arm,
                    "trial_idx": t_idx,
                    "prompt_sha256": prompt_sha,
                    "valid": False,
                    "repaired": False,
                    "cost_usd": 0.0,
                    "initial_error": f"cli_error: {exc}",
                    "final_error": f"cli_error: {exc}",
                }
                _save_state(state_path, state)
                print(f"  [{pid}] CLI ERROR: {exc}", flush=True)
            return

        with EnforcedWallClockRunner(hard_kill_grace_sec=0.25) as local_runner:
            art, err0 = _parse_and_smoke_validate(raw0, local_runner)
            repaired = False
            cost_rep = 0.0
            err_final = err0
            need_repair = art is None
            can_repair = False
            with lock:
                state["total_cost_usd"] = round(state["total_cost_usd"] + cost0, 6)
                can_repair = need_repair and (state["total_cost_usd"] < max_budget_usd)

            if can_repair:
                rep_prompt = _build_repair_prompt(raw0, err0 or "unknown_error")
                try:
                    raw1, cost_rep = _call_claude_isolated(rep_prompt, model=model)
                    art, err_final = _parse_and_smoke_validate(raw1, local_runner)
                    repaired = art is not None
                except Exception as exc:
                    err_final = f"repair_cli_error: {exc}"

        rec: Dict[str, Any] = {
            "proposal_id": pid,
            "arm": arm,
            "trial_idx": t_idx,
            "prompt_sha256": prompt_sha,
            "valid": art is not None,
            "repaired": repaired,
            "cost_usd": round(cost0 + cost_rep, 6),
            "elapsed_gen_sec": round(time.perf_counter() - t0, 2),
            "initial_error": err0,
            "final_error": err_final,
        }
        if art is not None:
            rec["artifact"] = art
            rec["mechanisms"] = detect_mechanisms(art)
            rec["source_sha256"] = hashlib.sha256(
                json.dumps(art, sort_keys=True, separators=(",", ":")).encode("utf-8")
            ).hexdigest()

        with lock:
            state["total_cost_usd"] = round(state["total_cost_usd"] + cost_rep, 6)
            state["proposals"][pid] = rec
            _save_state(state_path, state)
            status = "VALID" + ("(repaired)" if repaired else "") if art else f"FAIL({err_final})"
            mechs = [k[4:] for k, v in rec.get("mechanisms", {}).items() if v] if art else []
            print(
                f"  [{pid:20s}] {status:18s} | ${rec['cost_usd']:.3f} (cum=${state['total_cost_usd']:.2f}) | mechs={mechs}",
                flush=True,
            )
            if state["total_cost_usd"] >= max_budget_usd:
                stop_flag = True

    if workers <= 1:
        for item in todo:
            _run_one(item)
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            list(ex.map(_run_one, todo))
    return state


def run_val_stage(
    state_path: Path,
    *,
    time_limit_sec: float = 0.25,
    seeds: Sequence[int] = (0, 1, 2),
) -> Dict[str, Any]:
    state = _load_or_init_state(state_path)
    suites, manifests = build_s12_benchmarks()
    val_tasks = suites["VAL"]
    base_val_total = sum(t.base_rank for t in val_tasks)
    wit_val_total = sum(t.witness_rank_upper_bound or 0 for t in val_tasks)
    state["manifests"] = manifests
    state["val_meta"] = {"n_tasks": len(val_tasks), "base_total": base_val_total, "witness_ub_total": wit_val_total, "time_limit_sec": time_limit_sec}

    with EnforcedWallClockRunner(hard_kill_grace_sec=0.25) as runner:
        for bname in ("KM2023_REF", "AIH2024_ADAPTIVE"):
            if bname not in state["val_baselines"]:
                ev = _eval_solver_on_split(runner, val_tasks, solver_kind="builtin", solver_name=bname, time_limit_sec=time_limit_sec, seeds=seeds)
                state["val_baselines"][bname] = ev
                _save_state(state_path, state)
                print(f"  [VAL BASELINE {bname:16s}] total={ev['total_rank']} (gap vs wit={ev['total_rank']-wit_val_total:+d}) | wall={ev['total_wall_sec']}s | hk={ev['hard_kills']}", flush=True)

        for pid, prec in sorted(state["proposals"].items()):
            if pid in state["val_eval"]:
                continue
            if not prec.get("valid"):
                state["val_eval"][pid] = {"valid": False, "total_rank_penalized": base_val_total}
                _save_state(state_path, state)
                continue
            ev = _eval_solver_on_split(runner, val_tasks, solver_kind="source", artifact=prec["artifact"], time_limit_sec=time_limit_sec, seeds=seeds)
            ev["valid"] = True
            ev["total_rank_penalized"] = ev["total_rank"]
            state["val_eval"][pid] = ev
            _save_state(state_path, state)
            print(f"  [VAL {pid:20s}] total={ev['total_rank']} | wall={ev['total_wall_sec']}s | hk={ev['hard_kills']} | err={ev['runtime_errors']}", flush=True)

    # Select single VAL winner per arm strictly by lowest total_rank (tie-break wall_sec, then pid)
    winners: Dict[str, Optional[str]] = {}
    print("\n=== VAL SELECTION SUMMARY (N=24) ===", flush=True)
    for arm in ARMS:
        cands = [
            (state["val_eval"][pid]["total_rank"], state["val_eval"][pid]["total_wall_sec"], pid)
            for pid, prec in state["proposals"].items()
            if prec["arm"] == arm and prec.get("valid") and pid in state["val_eval"]
        ]
        all_pen = [
            state["val_eval"][pid]["total_rank_penalized"]
            for pid, prec in state["proposals"].items()
            if prec["arm"] == arm and pid in state["val_eval"]
        ]
        cands.sort()
        winners[arm] = cands[0][2] if cands else None
        val_only = [c[0] for c in cands]
        print(
            f"  {arm:18s}: valid={len(cands)}/{len(all_pen)} | best={cands[0][0] if cands else 'NONE'} ({winners[arm]}) "
            f"| med_valid={statistics.median(val_only) if val_only else 'NA'} | mean_pen={statistics.mean(all_pen):.1f}",
            flush=True,
        )
    state["selected_winners"] = winners
    _save_state(state_path, state)
    return state


def run_sealed_test_stage(
    state_path: Path,
    *,
    prop_time_limit_sec: float = 0.25,
    winner_time_limit_sec: float = 0.50,
    seeds: Sequence[int] = (0, 1, 2),
) -> Dict[str, Any]:
    state = _load_or_init_state(state_path)
    suites, _ = build_s12_benchmarks()
    sealed_tasks = suites["SEALED_TEST"]
    base_tot = sum(t.base_rank for t in sealed_tasks)
    wit_tot = sum(t.witness_rank_upper_bound or 0 for t in sealed_tasks)
    state["sealed_meta"] = {
        "n_tasks": len(sealed_tasks),
        "base_total": base_tot,
        "witness_ub_total": wit_tot,
        "prop_time_limit_sec": prop_time_limit_sec,
        "winner_time_limit_sec": winner_time_limit_sec,
    }

    with EnforcedWallClockRunner(hard_kill_grace_sec=0.25) as runner:
        # 1. Proposal-level evaluation of ALL valid proposals on untouched SEALED_TEST (0.25s/run)
        for bname in ("KM2023_REF", "AIH2024_ADAPTIVE"):
            bk = f"{bname}_0p25"
            if bk not in state["sealed_baselines"]:
                ev = _eval_solver_on_split(runner, sealed_tasks, solver_kind="builtin", solver_name=bname, time_limit_sec=prop_time_limit_sec, seeds=seeds)
                state["sealed_baselines"][bk] = ev
                _save_state(state_path, state)
                print(f"  [SEALED 0.25s {bname:16s}] total={ev['total_rank']} (gap={ev['total_rank']-wit_tot:+d}) | wall={ev['total_wall_sec']}s", flush=True)

        for pid, prec in sorted(state["proposals"].items()):
            if pid in state["sealed_proposals_eval"]:
                continue
            if not prec.get("valid"):
                state["sealed_proposals_eval"][pid] = {"valid": False, "total_rank_penalized": base_tot}
                _save_state(state_path, state)
                continue
            ev = _eval_solver_on_split(runner, sealed_tasks, solver_kind="source", artifact=prec["artifact"], time_limit_sec=prop_time_limit_sec, seeds=seeds)
            ev["valid"] = True
            ev["total_rank_penalized"] = ev["total_rank"]
            state["sealed_proposals_eval"][pid] = ev
            _save_state(state_path, state)
            print(f"  [SEALED 0.25s {pid:20s}] total={ev['total_rank']} | wall={ev['total_wall_sec']}s | hk={ev['hard_kills']}", flush=True)

        # 2. Task-level confirmatory evaluation of the SINGLE VAL-selected winner per arm + baselines (0.50s/run)
        for bname in ("KM2023_REF", "AIH2024_ADAPTIVE"):
            bk = f"{bname}_0p50"
            if bk not in state["sealed_baselines"]:
                ev = _eval_solver_on_split(runner, sealed_tasks, solver_kind="builtin", solver_name=bname, time_limit_sec=winner_time_limit_sec, seeds=seeds)
                state["sealed_baselines"][bk] = ev
                _save_state(state_path, state)
                print(f"  [SEALED 0.50s {bname:16s}] total={ev['total_rank']} (gap={ev['total_rank']-wit_tot:+d}) | wall={ev['total_wall_sec']}s", flush=True)

        for arm in ARMS:
            win_pid = state["selected_winners"].get(arm)
            if not win_pid or arm in state["sealed_winners_eval"]:
                continue
            prec = state["proposals"][win_pid]
            ev = _eval_solver_on_split(runner, sealed_tasks, solver_kind="source", artifact=prec["artifact"], time_limit_sec=winner_time_limit_sec, seeds=seeds)
            ev["proposal_id"] = win_pid
            state["sealed_winners_eval"][arm] = ev
            _save_state(state_path, state)
            print(f"  [SEALED 0.50s WINNER {arm:16s} ({win_pid})] total={ev['total_rank']} | wall={ev['total_wall_sec']}s | hk={ev['hard_kills']}", flush=True)

    # 3. Compute Pre-Registered Confirmatory Statistics (Proposal-Level + Task-Level + Holm-Bonferroni)
    prop_pen: Dict[str, List[float]] = {a: [] for a in ARMS}
    prop_val: Dict[str, List[float]] = {a: [] for a in ARMS}
    for pid, prec in sorted(state["proposals"].items()):
        a = prec["arm"]
        ev = state["sealed_proposals_eval"].get(pid)
        if not ev:
            continue
        prop_pen[a].append(float(ev["total_rank_penalized"]))
        if ev.get("valid"):
            prop_val[a].append(float(ev["total_rank"]))

    prop_stats = {
        "penalized": {
            "FG_vs_API": _mann_whitney_u_two_sided(prop_pen["FAILURE_GROUNDED"], prop_pen["API_ONLY"]),
            "FG_vs_SHUF": _mann_whitney_u_two_sided(prop_pen["FAILURE_GROUNDED"], prop_pen["SHUFFLED_CONTROL"]),
            "GUIDED_vs_API": _mann_whitney_u_two_sided(prop_pen["GUIDED_POSITIVE"], prop_pen["API_ONLY"]),
            "GUIDED_vs_FG": _mann_whitney_u_two_sided(prop_pen["GUIDED_POSITIVE"], prop_pen["FAILURE_GROUNDED"]),
        },
        "valid_only": {
            "FG_vs_API": _mann_whitney_u_two_sided(prop_val["FAILURE_GROUNDED"], prop_val["API_ONLY"]),
            "FG_vs_SHUF": _mann_whitney_u_two_sided(prop_val["FAILURE_GROUNDED"], prop_val["SHUFFLED_CONTROL"]),
            "GUIDED_vs_API": _mann_whitney_u_two_sided(prop_val["GUIDED_POSITIVE"], prop_val["API_ONLY"]),
            "GUIDED_vs_FG": _mann_whitney_u_two_sided(prop_val["GUIDED_POSITIVE"], prop_val["FAILURE_GROUNDED"]),
        },
    }

    # Task-level paired Wilcoxon on untouched SEALED_TEST (0.50s winners)
    km50 = state["sealed_baselines"]["KM2023_REF_0p50"]
    aih50 = state["sealed_baselines"]["AIH2024_ADAPTIVE_0p50"]
    stronger_base = aih50 if aih50["total_rank"] <= km50["total_rank"] else km50
    stronger_name = "AIH2024_ADAPTIVE" if stronger_base is aih50 else "KM2023_REF"
    tids = [t.task_id for t in sealed_tasks]

    def _paired(arm_a: Dict[str, Any], arm_b: Dict[str, Any]) -> Dict[str, Any]:
        return paired_wilcoxon_stats([arm_a["per_task"][tid] - arm_b["per_task"][tid] for tid in tids])

    task_stats: Dict[str, Any] = {"stronger_baseline": stronger_name}
    sw = state["sealed_winners_eval"]
    if "FAILURE_GROUNDED" in sw and "API_ONLY" in sw:
        task_stats["FG_vs_API"] = _paired(sw["FAILURE_GROUNDED"], sw["API_ONLY"])
    if "FAILURE_GROUNDED" in sw and "SHUFFLED_CONTROL" in sw:
        task_stats["FG_vs_SHUF"] = _paired(sw["FAILURE_GROUNDED"], sw["SHUFFLED_CONTROL"])
    if "FAILURE_GROUNDED" in sw:
        task_stats["FG_vs_STRONGER_BASE"] = _paired(sw["FAILURE_GROUNDED"], stronger_base)
    if "GUIDED_POSITIVE" in sw and "API_ONLY" in sw:
        task_stats["GUIDED_vs_API"] = _paired(sw["GUIDED_POSITIVE"], sw["API_ONLY"])
    if "GUIDED_POSITIVE" in sw:
        task_stats["GUIDED_vs_STRONGER_BASE"] = _paired(sw["GUIDED_POSITIVE"], stronger_base)
    if "API_ONLY" in sw:
        task_stats["API_vs_STRONGER_BASE"] = _paired(sw["API_ONLY"], stronger_base)

    # Pre-registered Holm-Bonferroni across the 3 primary confirmatory contrasts (H0_1, H0_2, H0_3)
    primary_p = {}
    for k in ("FG_vs_API", "FG_vs_SHUF", "FG_vs_STRONGER_BASE"):
        if k in task_stats:
            primary_p[k] = float(task_stats[k]["p_two"])
    task_stats["holm_primary_3"] = _holm_bonferroni(primary_p)

    state["statistics"] = {"proposal_level": prop_stats, "task_level_winners": task_stats}
    _save_state(state_path, state)
    return state


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", type=Path, required=True)
    ap.add_argument("--stage", choices=["propose", "val", "sealed", "all"], default="all")
    ap.add_argument("--k-per-arm", type=int, default=4)
    ap.add_argument("--max-budget-usd", type=float, default=12.0)
    ap.add_argument("--val-time", type=float, default=0.25)
    ap.add_argument("--sealed-prop-time", type=float, default=0.25)
    ap.add_argument("--sealed-win-time", type=float, default=0.50)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    if args.stage in ("propose", "all"):
        run_propose_stage(args.state, k_per_arm=args.k_per_arm, max_budget_usd=args.max_budget_usd, workers=args.workers)
    if args.stage in ("val", "all"):
        run_val_stage(args.state, time_limit_sec=args.val_time)
    if args.stage in ("sealed", "all"):
        run_sealed_test_stage(args.state, prop_time_limit_sec=args.sealed_prop_time, winner_time_limit_sec=args.sealed_win_time)
