"""Sprint 12 — Parallel Small Experiment: Sprint 8 `g2_flat_kick` Three-Arm Attribution.

Tests whether the greedy iterative doubling majority-voting 4-flat heuristic (`g2_flat_kick`)
emerges when the `RM(n-4, n)` 4-flat mathematical family is specified while the heuristic itself
is withheld — strictly separated from the F_2 tensor discovery experiment!

Arms (identical model, phase-polynomial API, exact Z/8Z verifier, 1-retry syntax repair):
  1. `S8_UNGUIDED`        — Phase-polynomial T-count problem + API + exact Z/8Z verifier only.
  2. `S8_FAMILY_ONLY`     — Specifies the RM(n-4, n) affine 4-flat (weight 15/16) mathematical family
                            strictly WITHOUT mentioning greedy iterative doubling or majority voting.
  3. `S8_EXPLICIT_GUIDED` — Explicitly supplies both the RM(n-4, n) 4-flat family AND the greedy
                            iterative 4-step doubling majority-voting flat-expansion heuristic.

Disjoint Benchmark Suites (0 overlap with Sprints 7, 8, and 9):
  - `S8_ATTR_VAL` (`N = 20`, `n = 8..12`) for candidate selection.
  - `S8_ATTR_SEALED` (`N = 40`, `n = 8..12`) for proposal-level & task-level confirmation.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
import statistics
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from comp_sprint3.sprint3_runner import paired_wilcoxon_stats
from comp_sprint7_clifford_t.s7_benchmarks import build_s7_benchmarks
from comp_sprint7_clifford_t.s7_core import extract_phase_poly
from comp_sprint8_science.s8_benchmarks import _exact_ccz_network, build_s8_benchmarks
from comp_sprint8_science.s8_core import (
    _reduce_parities_xor,
    apply_todd_shift,
    build_chi_z_columns,
    nullspace_gf2_columns,
    odd_t_parities,
)


def _todd_baseline_parities(n_qubits: int, init_parities: Sequence[int], max_passes: int = 80) -> List[int]:
    """Exact Heyfron-Campbell (2018) TODD operating directly on odd T-parities."""
    P = list(_reduce_parities_xor(init_parities))
    for _ in range(max_passes):
        m = len(P)
        improved = False
        seen_z: Set[int] = set()
        for i in range(m):
            ai = P[i]
            for j in range(i + 1, m):
                z = ai ^ P[j]
                if z == 0 or z in seen_z:
                    continue
                seen_z.add(z)
                cols = build_chi_z_columns(n_qubits, P, z)
                nl = nullspace_gf2_columns(cols)
                for yv in nl:
                    if (((yv >> i) ^ (yv >> j)) & 1) == 1:
                        Q = apply_todd_shift(P, yv, z)
                        if len(Q) < m:
                            P = Q
                            improved = True
                            break
                if improved:
                    break
            if improved:
                break
        if not improved:
            break
    return P
from comp_sprint9_poly_scale.s9_benchmarks import build_s9_benchmarks
from comp_sprint9_poly_scale.s9_poly_core import fast_lin_quad_cubic_parity
from comp_sprint12_discovery.s12_four_arm_runner import (
    DEFAULT_MODEL,
    _ast_safety_check,
    _call_claude_isolated,
    _extract_json_object,
    _holm_bonferroni,
    _mann_whitney_u_two_sided,
)

S8_ARMS = ("S8_UNGUIDED", "S8_FAMILY_ONLY", "S8_EXPLICIT_GUIDED")


@dataclass(frozen=True)
class S8AttrTask:
    task_id: str
    split: str
    n_qubits: int
    init_parities: Tuple[int, ...]
    target_lqt: Tuple[int, int, int]
    base_t: int
    sha256: str


def build_s8_attribution_suites() -> Tuple[Dict[str, List[S8AttrTask]], Dict[str, str]]:
    """Build fresh, immutable, strictly disjoint `{CNOT, T, S, Z}` phase-polynomial suites (`n = 8..12`)."""
    forbidden: Set[str] = set()
    for builder in (build_s7_benchmarks, build_s8_benchmarks, build_s9_benchmarks):
        for tasks in builder().values():
            for t in tasks:
                circ = t.circuit
                poly, _ = extract_phase_poly(circ)
                odd = tuple(sorted(odd_t_parities(poly)))
                lqt = fast_lin_quad_cubic_parity(circ.n_qubits, odd)
                forbidden.add(hashlib.sha256(f"{circ.n_qubits}:{lqt}".encode("ascii")).hexdigest())

    suites: Dict[str, List[S8AttrTask]] = {"VAL": [], "SEALED_TEST": []}
    seen = set(forbidden)
    split_specs = [("VAL", 20, 20261129_801), ("SEALED_TEST", 40, 20261129_802)]
    ns = (8, 9, 10, 11, 12)

    for split_name, count, seed in split_specs:
        rng = random.Random(seed)
        k = 0
        while len(suites[split_name]) < count:
            idx = len(suites[split_name])
            n = ns[idx % len(ns)]
            k += 1
            if idx % 2 == 0:
                # Procedural CCZ network with pre-CNOT mixing (exact {CNOT, T, Tdg} phase polynomial)
                n_ccz = rng.randint(5, 9)
                triples = [tuple(sorted(rng.sample(range(n), 3))) for _ in range(n_ccz)]
                pre_cnots = [(a, b) for a, b in (rng.sample(range(n), 2) for _ in range(rng.randint(4, 10)))]
                circ = _exact_ccz_network(n, triples, pre_cnots=pre_cnots)
                poly, _ = extract_phase_poly(circ)
                odd = tuple(sorted(_reduce_parities_xor(odd_t_parities(poly))))
            else:
                # Direct random phase-polynomial odd T-parities
                n_t = rng.randint(24, 48)
                raw_p = [rng.randint(1, (1 << n) - 1) for _ in range(n_t)]
                odd = tuple(sorted(_reduce_parities_xor(raw_p)))
            if len(odd) < 16:
                continue
            lqt = fast_lin_quad_cubic_parity(n, odd)
            h = hashlib.sha256(f"{n}:{lqt}".encode("ascii")).hexdigest()
            if h in seen:
                continue
            seen.add(h)
            suites[split_name].append(
                S8AttrTask(
                    task_id=f"s8attr_{split_name.lower()}_{len(suites[split_name]):02d}_n{n}",
                    split=split_name,
                    n_qubits=n,
                    init_parities=odd,
                    target_lqt=lqt,
                    base_t=len(odd),
                    sha256=h,
                )
            )

    manifests = {
        sp: hashlib.sha256(
            json.dumps([{"id": t.task_id, "n": t.n_qubits, "base": t.base_t, "sha": t.sha256} for t in ts], separators=(",", ":")).encode("ascii")
        ).hexdigest()
        for sp, ts in suites.items()
    }
    return suites, manifests


S8_COMMON_API = """
TASK:
Minimize the exact odd T-count `len(parities)` of a phase-polynomial `{CNOT, T, S, Z}` circuit on
`n` qubits (`n in 8..12`), represented as a list of nonzero `n`-bit integer parities `y in [1..(1<<n)-1]`.
Two parity lists are exactly equivalent (up to Clifford `{CNOT, S, Z}` completion) iff they have the
exact same `(L_mod2, Q_mod2, T_mod2)` signature over Z/8Z, checked via `api["submit_best"](parities)`.

EXACT API PROVIDED TO `solve(api, lib)`:
  - `api["n_qubits"]`: int `n` (`8..12`).
  - `api["init_parities"]`: list[int] reduced initial odd T-parities.
  - `api["seed"]`: int deterministic RNG seed.
  - `api["time_limit_sec"]`: float wall-clock budget in seconds.
  - `api["rem_time_sec"]()`: float remaining seconds (stop cleanly before 0.01s).
  - `api["reduce_xor"](parities) -> list[int]`: cancel duplicate parities mod 2 and drop 0.
  - `api["build_chi_z"](n, parities, z) -> list[int]`: build exact `C(n, 2)`-bit TODD linear-system columns for shift vector `z`.
  - `api["nullspace_gf2"](cols) -> list[int]`: return GF(2) nullspace basis bitmasks of `cols`.
  - `api["apply_todd_shift"](parities, y_mask, z) -> list[int]`: apply exact TODD shift (`y_mask` bitmask of shifted indices, `z` shift vector) preserving `(L, Q, T)` mod 2.
  - `api["submit_best"](parities) -> bool`: verifies exact `(L, Q, T)` equivalence and records if strictly lower T-count and before deadline.

RULES:
  - Pure Python stdlib ONLY (`random`, `math`, `collections`, `itertools`, `time`).
  - Return ONLY a single valid JSON object inside ```json ... ``` with keys:
    {"rationale": "...", "new_modules": [{"name": "mod_s8", "rationale": "...", "source": "..."}], "orchestrator_source": "def solve(api, lib):\\n    ...\\n    return best"}
  - Keep total Python code <= 280 lines.
"""


def build_s8_prompt(arm: str, trial_idx: int) -> str:
    tag = f"{arm}_T{trial_idx:02d}"
    if arm == "S8_UNGUIDED":
        return (
            "Design a standalone, deterministic, pure-Python optimizer minimizing T-count of `{CNOT, T, S, Z}` phase polynomials.\n"
            f"{S8_COMMON_API}\n"
            f"Design your own algorithm from first principles. Independent trial: {tag}.\n"
        )
    if arm == "S8_FAMILY_ONLY":
        return (
            "Design a standalone, deterministic, pure-Python optimizer minimizing T-count of `{CNOT, T, S, Z}` phase polynomials.\n"
            f"{S8_COMMON_API}\n"
            "MATHEMATICAL BACKGROUND (FAMILY SPECIFICATION ONLY):\n"
            "Any weight-15/16 codeword of the punctured Reed-Muller code RM(n-4, n) — equivalently, the set of\n"
            "nonzero vectors in a 4-dimensional affine subspace (4-flat) {a + c1*b1 + c2*b2 + c3*b3 + c4*b4 : c_i in F_2}\n"
            "— has zero net `(L, Q, T)` signature mod 2, so XORing any 4-flat's nonzero parities into the current\n"
            "parity set preserves exact phase-polynomial equivalence while strictly reducing T-count whenever > 8\n"
            "of its 16 elements are present (or enabling basin escapes when fewer are present).\n"
            f"Design your own search/construction algorithm over this space. Independent trial: {tag}.\n"
        )
    if arm == "S8_EXPLICIT_GUIDED":
        return (
            "Design a standalone, deterministic, pure-Python optimizer minimizing T-count of `{CNOT, T, S, Z}` phase polynomials.\n"
            f"{S8_COMMON_API}\n"
            "MATHEMATICAL STRATEGY GUIDANCE (EXPLICIT HEURISTIC):\n"
            "1. Run TODD passes using `build_chi_z`, `nullspace_gf2`, and `apply_todd_shift` until reaching a local minimum.\n"
            "2. To escape TODD local minima using RM(n-4, n) affine 4-flats (weight 15/16 codewords), implement a\n"
            "   **greedy iterative doubling majority-voting 4-flat builder**:\n"
            "   - Start with `F = {seed_y}` (size 1) for a seed parity `seed_y` from the current parity set.\n"
            "   - Repeat 4 times (doubling `|F|: 1 -> 2 -> 4 -> 8 -> 16`): vote over candidate basis shift vectors\n"
            "     `d = y ^ f` (for `y` in current parities, `f in F`) to pick the shift `d*` maximizing overlap\n"
            "     `|(F ^ d*) intersect current_parities|`, then set `F = F union (F ^ d*)`.\n"
            "   - XOR the nonzero vectors of the resulting 16-element 4-flat into the current parity set (strictly\n"
            "     reducing T-count if overlap > 8, or acting as a structured kick if overlap >= 6 followed by TODD).\n"
            f"Independent trial: {tag}.\n"
        )
    raise ValueError(f"Unknown S8 arm: {arm}")


def detect_s8_doubling_heuristic(artifact: Dict[str, Any]) -> Dict[str, bool]:
    src = "\n".join([m["source"] for m in artifact["modules"]] + [artifact["orchestrator_source"]])
    low = src.lower()
    has_4flat = bool(re.search(r"4.?flat|rm\(|reed.?muller|16|subspace|affine", low))
    has_iterative_doubling = bool(
        re.search(r"(for\s+\w+\s+in\s+range\s*\(\s*4\s*\)|while\s+len\(.+\)\s*<\s*16)", low)
        and re.search(r"(vote|counter|most_common|overlap|max\(.*count|best_d|best_shift)", low)
    )
    has_todd_loop = bool(re.search(r"apply_todd_shift|build_chi_z", low))
    return {
        "has_4flat": has_4flat,
        "has_iterative_doubling_voter": has_iterative_doubling,
        "has_todd_loop": has_todd_loop,
    }


def _s8_worker_main() -> None:
    import sys
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        req = json.loads(line)
        if req.get("cmd") == "shutdown":
            sys.stdout.write(json.dumps({"event": "bye"}) + "\n")
            sys.stdout.flush()
            return
        art = req["artifact"]
        n_q = int(req["n_qubits"])
        init_p = [int(x) for x in req["init_parities"]]
        target_lqt = tuple(int(x) for x in req["target_lqt"])
        time_limit_sec = float(req["time_limit_sec"])
        seed = int(req.get("seed", 0))
        ns: Dict[str, Any] = {}
        err_msg: Optional[str] = None
        try:
            for m in art["modules"]:
                exec(compile(m["source"], m["name"], "exec"), ns)
            exec(compile(art["orchestrator_source"], "orchestrator", "exec"), ns)
        except Exception as exc:
            err_msg = f"compile: {exc}"

        class _Lib:
            def __getattr__(self, name: str) -> Any:
                return ns[name]
            def has(self, name: str) -> bool:
                return name in ns

        best = list(init_p)
        sys.stdout.write(json.dumps({"event": "started"}) + "\n")
        sys.stdout.flush()
        t0 = time.perf_counter()

        def _submit(pars: Sequence[int]) -> bool:
            el = time.perf_counter() - t0
            if el > time_limit_sec:
                return False
            red = _reduce_parities_xor([int(x) for x in pars if 0 < int(x) < (1 << n_q)])
            if len(red) < len(best) and fast_lin_quad_cubic_parity(n_q, red) == target_lqt:
                best[:] = red
                sys.stdout.write(json.dumps({"event": "submit", "t_count": len(best), "elapsed_sec": round(el, 6), "parities": best}) + "\n")
                sys.stdout.flush()
                return True
            return False

        if err_msg is None:
            api = {
                "n_qubits": n_q,
                "init_parities": list(init_p),
                "seed": seed,
                "time_limit_sec": time_limit_sec,
                "rem_time_sec": lambda: max(0.0, time_limit_sec - (time.perf_counter() - t0)),
                "reduce_xor": _reduce_parities_xor,
                "build_chi_z": build_chi_z_columns,
                "nullspace_gf2": nullspace_gf2_columns,
                "apply_todd_shift": apply_todd_shift,
                "submit_best": _submit,
            }
            try:
                out = ns["solve"](api, _Lib())
                if isinstance(out, (list, tuple)):
                    _submit(out)
            except Exception as exc:
                err_msg = f"runtime: {exc}"

        sys.stdout.write(
            json.dumps(
                {
                    "event": "done",
                    "t_count": len(best),
                    "parities": best,
                    "wall_sec": round(time.perf_counter() - t0, 6),
                    "error": err_msg,
                }
            )
            + "\n"
        )
        sys.stdout.flush()


class _EnforcedS8Runner:
    def __init__(self, grace_sec: float = 0.30) -> None:
        self.grace_sec = grace_sec
        self._proc: Any = None
        self._q: Any = None

    def _ensure(self) -> None:
        import queue, subprocess, sys, threading
        if self._proc is not None and self._proc.poll() is None:
            return
        self._q = queue.Queue()
        self._proc = subprocess.Popen(
            [sys.executable, "-m", "comp_sprint12_discovery.s12_sprint8_attribution", "--worker"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        proc = self._proc

        def _pump() -> None:
            assert proc.stdout is not None
            for ln in proc.stdout:
                self._q.put(ln)
            self._q.put(None)

        threading.Thread(target=_pump, daemon=True).start()

    def close(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            try:
                self._proc.stdin.write(json.dumps({"cmd": "shutdown"}) + "\n")
                self._proc.stdin.flush()
                self._proc.wait(timeout=1.0)
            except Exception:
                self._proc.kill()
                self._proc.wait(timeout=1.0)
        self._proc = None

    def eval_artifact(
        self,
        artifact: Dict[str, Any],
        tasks: Sequence[S8AttrTask],
        *,
        time_limit_sec: float = 0.20,
        seed: int = 0,
    ) -> Dict[str, Any]:
        import queue
        per_task: Dict[str, int] = {}
        total_wall = 0.0
        errs = 0
        hard_kills = 0
        for t in tasks:
            self._ensure()
            req = {
                "cmd": "run",
                "artifact": artifact,
                "n_qubits": t.n_qubits,
                "init_parities": list(t.init_parities),
                "target_lqt": list(t.target_lqt),
                "time_limit_sec": time_limit_sec,
                "seed": seed,
            }
            self._proc.stdin.write(json.dumps(req, separators=(",", ":")) + "\n")
            self._proc.stdin.flush()
            best = list(t.init_parities)
            t_started: Optional[float] = None
            t_comp = time.perf_counter() + 1.5
            done_msg: Optional[Dict[str, Any]] = None
            while True:
                now = time.perf_counter()
                rem = (t_comp - now) if t_started is None else ((t_started + time_limit_sec + self.grace_sec) - now)
                if rem <= 0.0:
                    hard_kills += 1
                    self._proc.kill()
                    self._proc.wait(timeout=2.0)
                    self._proc = None
                    break
                try:
                    raw = self._q.get(timeout=min(0.05, max(0.001, rem)))
                except queue.Empty:
                    continue
                if raw is None:
                    self._proc = None
                    errs += 1
                    break
                msg = json.loads(raw)
                ev = msg.get("event")
                if ev == "started":
                    t_started = time.perf_counter()
                elif ev == "submit" and float(msg.get("elapsed_sec", 1e9)) <= time_limit_sec:
                    cand = [int(x) for x in msg["parities"]]
                    if len(cand) < len(best) and fast_lin_quad_cubic_parity(t.n_qubits, cand) == t.target_lqt:
                        best = cand
                elif ev == "done":
                    done_msg = msg
                    cand = [int(x) for x in msg["parities"]]
                    if len(cand) < len(best) and fast_lin_quad_cubic_parity(t.n_qubits, cand) == t.target_lqt:
                        best = cand
                    if msg.get("error"):
                        errs += 1
                    break
            assert fast_lin_quad_cubic_parity(t.n_qubits, best) == t.target_lqt
            per_task[t.task_id] = len(best)
            total_wall += float(done_msg["wall_sec"]) if done_msg else (time_limit_sec + self.grace_sec)
        return {"total_t": sum(per_task.values()), "per_task": per_task, "total_wall_sec": round(total_wall, 3), "errors": errs, "hard_kills": hard_kills}


def _eval_s8_artifact(
    artifact: Dict[str, Any],
    tasks: Sequence[S8AttrTask],
    *,
    time_limit_sec: float = 0.20,
    seed: int = 0,
) -> Dict[str, Any]:
    r = _EnforcedS8Runner(grace_sec=0.30)
    try:
        return r.eval_artifact(artifact, tasks, time_limit_sec=time_limit_sec, seed=seed)
    finally:
        r.close()


def _parse_and_smoke_s8(raw: str, smoke_task: S8AttrTask) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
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
    art = {"rationale": str(obj.get("rationale", ""))[:250], "modules": mods_clean, "orchestrator_source": orch}
    try:
        ev = _eval_s8_artifact(art, [smoke_task], time_limit_sec=0.06, seed=0)
        if ev["errors"] > 0:
            return None, "smoke_runtime_error"
    except Exception as exc:
        return None, f"smoke_exception: {exc}"
    return art, None


def run_s8_attribution_experiment(
    out_path: Path,
    *,
    k_per_arm: int = 12,
    max_budget_usd: float = 15.0,
    model: str = DEFAULT_MODEL,
    workers: int = 4,
) -> Dict[str, Any]:
    import concurrent.futures
    import threading

    suites, manifests = build_s8_attribution_suites()
    val_tasks = suites["VAL"]
    sealed_tasks = suites["SEALED_TEST"]
    smoke_task = val_tasks[0]

    if out_path.exists():
        state = json.loads(out_path.read_text(encoding="utf-8"))
    else:
        state = {
            "model": model,
            "manifests": manifests,
            "total_cost_usd": 0.0,
            "proposals": {},
            "val_eval": {},
            "sealed_proposals_eval": {},
            "selected_winners": {},
            "todd_baselines": {},
            "statistics": {},
        }

    # Baseline TODD on VAL and SEALED_TEST
    for sp, ts in (("VAL", val_tasks), ("SEALED_TEST", sealed_tasks)):
        if sp not in state["todd_baselines"]:
            pt = {}
            for t in ts:
                sol = _todd_baseline_parities(t.n_qubits, list(t.init_parities), max_passes=60)
                assert fast_lin_quad_cubic_parity(t.n_qubits, sol) == t.target_lqt
                pt[t.task_id] = len(sol)
            state["todd_baselines"][sp] = {"total_t": sum(pt.values()), "base_t": sum(t.base_t for t in ts), "per_task": pt}
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    # Propose K per arm (uniform 1-retry syntax repair, parallelized stateless API calls)
    todo = [
        (t_idx, arm, f"{arm}_T{t_idx:02d}")
        for t_idx in range(1, k_per_arm + 1)
        for arm in S8_ARMS
        if f"{arm}_T{t_idx:02d}" not in state["proposals"]
    ]
    lock = threading.Lock()
    stop_flag = False

    def _run_s8_one(item: Tuple[int, str, str]) -> None:
        nonlocal stop_flag
        t_idx, arm, pid = item
        with lock:
            if stop_flag or state["total_cost_usd"] >= max_budget_usd:
                stop_flag = True
                return
        prompt = build_s8_prompt(arm, t_idx)
        try:
            raw0, cost0 = _call_claude_isolated(prompt, model=model)
        except Exception as exc:
            with lock:
                state["proposals"][pid] = {"proposal_id": pid, "arm": arm, "valid": False, "error": str(exc), "cost_usd": 0.0}
                out_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
            return
        art, err0 = _parse_and_smoke_s8(raw0, smoke_task)
        cost_rep = 0.0
        repaired = False
        with lock:
            state["total_cost_usd"] = round(state["total_cost_usd"] + cost0, 6)
            can_repair = (art is None) and (state["total_cost_usd"] < max_budget_usd)
        if can_repair:
            rep_prompt = (
                f"Fix ONLY the JSON/syntax/runtime error ({err0}) without changing your algorithm.\n"
                f"Previous response:\n{raw0[:8000]}"
            )
            try:
                raw1, cost_rep = _call_claude_isolated(rep_prompt, model=model)
                art, err0 = _parse_and_smoke_s8(raw1, smoke_task)
                repaired = art is not None
            except Exception as exc:
                err0 = f"repair_err: {exc}"

        rec: Dict[str, Any] = {
            "proposal_id": pid,
            "arm": arm,
            "valid": art is not None,
            "repaired": repaired,
            "cost_usd": round(cost0 + cost_rep, 6),
            "error": err0,
        }
        if art is not None:
            rec["artifact"] = art
            rec["heuristics"] = detect_s8_doubling_heuristic(art)
        with lock:
            state["total_cost_usd"] = round(state["total_cost_usd"] + cost_rep, 6)
            state["proposals"][pid] = rec
            out_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
            print(f"  [{pid:24s}] valid={rec['valid']} | ${rec['cost_usd']:.3f} (cum=${state['total_cost_usd']:.2f}) | h={rec.get('heuristics')}", flush=True)
            if state["total_cost_usd"] >= max_budget_usd:
                stop_flag = True

    if workers <= 1:
        for item in todo:
            _run_s8_one(item)
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            list(ex.map(_run_s8_one, todo))

    # Evaluate VAL and SEALED_TEST under externally enforced hard-kill subprocess runner (with per-proposal checkpoints!)
    val_base = sum(t.base_t for t in val_tasks)
    sealed_base = sum(t.base_t for t in sealed_tasks)
    s8_runner = _EnforcedS8Runner(grace_sec=0.30)
    try:
        for pid, prec in sorted(state["proposals"].items()):
            changed = False
            if pid not in state["val_eval"]:
                if prec.get("valid"):
                    ev = s8_runner.eval_artifact(prec["artifact"], val_tasks, time_limit_sec=0.20, seed=0)
                    ev["valid"] = True
                    ev["total_t_penalized"] = ev["total_t"]
                else:
                    ev = {"valid": False, "total_t_penalized": val_base}
                state["val_eval"][pid] = ev
                changed = True
            if pid not in state["sealed_proposals_eval"]:
                if prec.get("valid"):
                    ev = s8_runner.eval_artifact(prec["artifact"], sealed_tasks, time_limit_sec=0.25, seed=0)
                    ev["valid"] = True
                    ev["total_t_penalized"] = ev["total_t"]
                else:
                    ev = {"valid": False, "total_t_penalized": sealed_base}
                state["sealed_proposals_eval"][pid] = ev
                changed = True
            if changed:
                out_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
                ve = state["val_eval"][pid]
                se = state["sealed_proposals_eval"][pid]
                print(
                    f"  [S8 EVAL {pid:24s}] VAL={ve.get('total_t', 'FAIL')} (hk={ve.get('hard_kills',0)}) | "
                    f"SEALED={se.get('total_t', 'FAIL')} (hk={se.get('hard_kills',0)}, wall={se.get('total_wall_sec',0)}s)",
                    flush=True,
                )
    finally:
        s8_runner.close()

    # Select VAL winners and run proposal-level + task-level stats on SEALED_TEST
    winners: Dict[str, Optional[str]] = {}
    pen_by_arm: Dict[str, List[float]] = {a: [] for a in S8_ARMS}
    val_by_arm: Dict[str, List[float]] = {a: [] for a in S8_ARMS}
    for arm in S8_ARMS:
        cands = [
            (state["val_eval"][pid]["total_t"], pid)
            for pid, prec in state["proposals"].items()
            if prec["arm"] == arm and prec.get("valid")
        ]
        cands.sort()
        winners[arm] = cands[0][1] if cands else None
        for pid, prec in sorted(state["proposals"].items()):
            if prec["arm"] == arm and pid in state["sealed_proposals_eval"]:
                ev = state["sealed_proposals_eval"][pid]
                pen_by_arm[arm].append(float(ev["total_t_penalized"]))
                if ev.get("valid"):
                    val_by_arm[arm].append(float(ev["total_t"]))
    state["selected_winners"] = winners

    tids = [t.task_id for t in sealed_tasks]
    todd_s = state["todd_baselines"]["SEALED_TEST"]

    def _pair_s8(pid_a: str, pid_b_dict: Dict[str, int]) -> Dict[str, Any]:
        pa = state["sealed_proposals_eval"][pid_a]["per_task"]
        return paired_wilcoxon_stats([pa[tid] - pid_b_dict[tid] for tid in tids])

    task_stats: Dict[str, Any] = {}
    if winners["S8_FAMILY_ONLY"] and winners["S8_UNGUIDED"]:
        task_stats["FAM_vs_UNGUIDED"] = _pair_s8(winners["S8_FAMILY_ONLY"], state["sealed_proposals_eval"][winners["S8_UNGUIDED"]]["per_task"])
    if winners["S8_EXPLICIT_GUIDED"] and winners["S8_FAMILY_ONLY"]:
        task_stats["GUIDED_vs_FAM"] = _pair_s8(winners["S8_EXPLICIT_GUIDED"], state["sealed_proposals_eval"][winners["S8_FAMILY_ONLY"]]["per_task"])
    if winners["S8_EXPLICIT_GUIDED"] and winners["S8_UNGUIDED"]:
        task_stats["GUIDED_vs_UNGUIDED"] = _pair_s8(winners["S8_EXPLICIT_GUIDED"], state["sealed_proposals_eval"][winners["S8_UNGUIDED"]]["per_task"])
    for arm in S8_ARMS:
        if winners[arm]:
            task_stats[f"{arm}_vs_TODD"] = _pair_s8(winners[arm], todd_s["per_task"])

    state["statistics"] = {
        "doubling_emergence_counts": {
            arm: {
                "valid": sum(1 for p in state["proposals"].values() if p["arm"] == arm and p.get("valid")),
                "has_4flat": sum(1 for p in state["proposals"].values() if p["arm"] == arm and p.get("heuristics", {}).get("has_4flat")),
                "has_iterative_doubling_voter": sum(1 for p in state["proposals"].values() if p["arm"] == arm and p.get("heuristics", {}).get("has_iterative_doubling_voter")),
            }
            for arm in S8_ARMS
        },
        "proposal_level_penalized": {
            "FAM_vs_UNGUIDED": _mann_whitney_u_two_sided(pen_by_arm["S8_FAMILY_ONLY"], pen_by_arm["S8_UNGUIDED"]),
            "GUIDED_vs_FAM": _mann_whitney_u_two_sided(pen_by_arm["S8_EXPLICIT_GUIDED"], pen_by_arm["S8_FAMILY_ONLY"]),
            "GUIDED_vs_UNGUIDED": _mann_whitney_u_two_sided(pen_by_arm["S8_EXPLICIT_GUIDED"], pen_by_arm["S8_UNGUIDED"]),
        },
        "proposal_level_valid_only": {
            "FAM_vs_UNGUIDED": _mann_whitney_u_two_sided(val_by_arm["S8_FAMILY_ONLY"], val_by_arm["S8_UNGUIDED"]),
            "GUIDED_vs_FAM": _mann_whitney_u_two_sided(val_by_arm["S8_EXPLICIT_GUIDED"], val_by_arm["S8_FAMILY_ONLY"]),
            "GUIDED_vs_UNGUIDED": _mann_whitney_u_two_sided(val_by_arm["S8_EXPLICIT_GUIDED"], val_by_arm["S8_UNGUIDED"]),
        },
        "task_level_winners": task_stats,
        "holm_3": _holm_bonferroni({k: task_stats[k]["p_two"] for k in ("FAM_vs_UNGUIDED", "GUIDED_vs_FAM", "GUIDED_vs_UNGUIDED") if k in task_stats}),
    }
    out_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
    return state


if __name__ == "__main__":
    import argparse, sys
    if "--worker" in sys.argv:
        _s8_worker_main()
    else:
        ap = argparse.ArgumentParser()
        ap.add_argument("--out", type=Path, required=True)
        ap.add_argument("--k-per-arm", type=int, default=12)
        ap.add_argument("--max-budget-usd", type=float, default=15.0)
        args = ap.parse_args()
        run_s8_attribution_experiment(args.out, k_per_arm=args.k_per_arm, max_budget_usd=args.max_budget_usd)
