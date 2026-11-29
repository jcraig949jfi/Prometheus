"""Priority 1 & Priority 3 — Externally Enforced Phase-Polynomial Runner & Behavioral Mechanism Profiler.

Eliminates syntactic regex-only mechanism classification! Instruments the exact runtime execution
of every candidate solver inside an isolated hard-kill child subprocess and records:
  - `todd_calls_count`: exact number of calls to `build_chi_z` / `apply_todd_shift`
  - `todd_time_sec` & `todd_time_frac`: actual wall time spent inside TODD primitives
  - `first_todd_elapsed_sec`: timestamp of the first TODD primitive call (None if never called)
  - `first_non_todd_submit_sec`: timestamp of the first valid improvement achieved without a prior TODD call
  - `submit_transitions`: list of `(elapsed_sec, t_before, t_after, xor_sym_diff_size, todd_calls_since_prev)`
    allowing exact behavioral identification of 4-flat moves (`xor_sym_diff_size in {15, 16}`),
    5-flat moves (`{31, 32}`), multi-flat jumps, and TODD-first vs. flat-first scheduling even if
    all function and variable names in the generated source are completely obfuscated!
"""
from __future__ import annotations

import json
import queue
import subprocess
import sys
import threading
import time
from typing import Any, Dict, List, Optional, Sequence

from comp_sprint8_science.s8_core import (
    _reduce_parities_xor,
    apply_todd_shift,
    build_chi_z_columns,
    nullspace_gf2_columns,
)
from comp_sprint9_poly_scale.s9_poly_core import fast_lin_quad_cubic_parity
from comp_sprint12_discovery.s12_timing import collect_hardware_info
from comp_sprint13_structure.s13_phase_poly_benchmarks import S13PhasePolyTask


def classify_behavioral_profile(agg_profile: Dict[str, Any]) -> str:
    """Classify a solver's search mechanism strictly from runtime behavioral telemetry (ZERO keyword checks!)."""
    total_submits = int(agg_profile.get("total_improving_submits", 0))
    todd_calls = int(agg_profile.get("total_todd_calls", 0))
    non_todd_submits = int(agg_profile.get("non_todd_improving_submits", 0))
    flat4_exact_submits = int(agg_profile.get("flat4_xor_weight_submits", 0))
    flat5_exact_submits = int(agg_profile.get("flat5_xor_weight_submits", 0))
    todd_first_tasks = int(agg_profile.get("todd_first_tasks", 0))
    flat_first_tasks = int(agg_profile.get("flat_first_tasks", 0))

    if total_submits == 0:
        return "NO_IMPROVEMENT"
    if non_todd_submits == 0 and todd_calls > 0:
        return "TODD_ONLY"
    if todd_calls == 0 and (flat4_exact_submits > 0 or flat5_exact_submits > 0 or non_todd_submits > 0):
        return "FLAT_OR_NON_TODD_ONLY"
    if todd_calls > 0 and non_todd_submits > 0:
        if flat_first_tasks > todd_first_tasks:
            return "HYBRID_FLAT_FIRST"
        return "HYBRID_TODD_FIRST"
    return "OTHER"


def _s13_pp_worker_main() -> None:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        req = json.loads(line)
        if req.get("cmd") == "shutdown":
            sys.stdout.write(json.dumps({"event": "bye"}) + "\n")
            sys.stdout.flush()
            return

        t_init0 = time.perf_counter()
        art = req["artifact"]
        n_q = int(req["n_qubits"])
        init_p = [int(x) for x in req["init_parities"]]
        target_lqt = tuple(int(x) for x in req["target_lqt"])
        time_limit_sec = float(req["time_limit_sec"])
        seed = int(req.get("seed", 0))

        ns: Dict[str, Any] = {}
        err_msg: Optional[str] = None
        try:
            for m in art.get("modules", []):
                exec(compile(m["source"], m["name"], "exec"), ns)
            exec(compile(art["orchestrator_source"], "orchestrator", "exec"), ns)
        except Exception as exc:
            err_msg = f"compile_error: {type(exc).__name__}: {exc}"
        init_overhead_sec = time.perf_counter() - t_init0

        class _Lib:
            def __getattr__(self, name: str) -> Any:
                return ns[name]
            def has(self, name: str) -> bool:
                return name in ns

        best = list(init_p)
        best_set = set(best)
        sys.stdout.write(json.dumps({"event": "started", "init_overhead_sec": round(init_overhead_sec, 6)}) + "\n")
        sys.stdout.flush()

        t0 = time.perf_counter()
        c0 = time.process_time()
        verify_sec = 0.0
        late_rejected = 0

        # Behavioral instrumentation counters
        todd_calls = 0
        todd_time_sec = 0.0
        first_todd_elapsed: Optional[float] = None
        first_non_todd_submit_elapsed: Optional[float] = None
        todd_calls_at_last_submit = 0
        transitions: List[Dict[str, Any]] = []

        def _inst_build_chi_z(nq: int, pars: Sequence[int], z: int) -> List[int]:
            nonlocal todd_calls, todd_time_sec, first_todd_elapsed
            bt0 = time.perf_counter()
            if first_todd_elapsed is None:
                first_todd_elapsed = bt0 - t0
            todd_calls += 1
            res = build_chi_z_columns(nq, pars, z)
            todd_time_sec += time.perf_counter() - bt0
            return res

        def _inst_apply_todd_shift(pars: Sequence[int], y_mask: int, z: int) -> List[int]:
            nonlocal todd_calls, todd_time_sec, first_todd_elapsed
            bt0 = time.perf_counter()
            if first_todd_elapsed is None:
                first_todd_elapsed = bt0 - t0
            todd_calls += 1
            res = apply_todd_shift(pars, y_mask, z)
            todd_time_sec += time.perf_counter() - bt0
            return res

        def _submit(pars: Sequence[int]) -> bool:
            nonlocal verify_sec, late_rejected, best, best_set, todd_calls_at_last_submit, first_non_todd_submit_elapsed
            el = time.perf_counter() - t0
            if el > time_limit_sec:
                late_rejected += 1
                return False
            vt0 = time.perf_counter()
            red = _reduce_parities_xor([int(x) for x in pars if 0 < int(x) < (1 << n_q)])
            ok = len(red) < len(best) and fast_lin_quad_cubic_parity(n_q, red) == target_lqt
            verify_sec += time.perf_counter() - vt0
            if ok:
                new_set = set(red)
                sym_diff = len(best_set ^ new_set)
                delta_todd = todd_calls - todd_calls_at_last_submit
                if delta_todd == 0 and first_non_todd_submit_elapsed is None:
                    first_non_todd_submit_elapsed = el
                transitions.append(
                    {
                        "elapsed_sec": round(el, 6),
                        "t_before": len(best),
                        "t_after": len(red),
                        "xor_sym_diff": sym_diff,
                        "todd_calls_since_prev": delta_todd,
                    }
                )
                todd_calls_at_last_submit = todd_calls
                best = red
                best_set = new_set
                sys.stdout.write(
                    json.dumps(
                        {"event": "submit", "t_count": len(best), "elapsed_sec": round(el, 6), "parities": best},
                        separators=(",", ":"),
                    )
                    + "\n"
                )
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
                "build_chi_z": _inst_build_chi_z,
                "nullspace_gf2": nullspace_gf2_columns,
                "apply_todd_shift": _inst_apply_todd_shift,
                "submit_best": _submit,
            }
            try:
                out = ns["solve"](api, _Lib())
                if isinstance(out, (list, tuple)) and len(out) < len(best):
                    _submit(out)
            except Exception as exc:
                err_msg = f"runtime_error: {type(exc).__name__}: {exc}"

        wall_sec = time.perf_counter() - t0
        cpu_sec = time.process_time() - c0
        behavior = {
            "todd_calls": todd_calls,
            "todd_time_sec": round(todd_time_sec, 6),
            "todd_time_frac": round(todd_time_sec / max(1e-6, wall_sec), 4),
            "first_todd_elapsed_sec": round(first_todd_elapsed, 6) if first_todd_elapsed is not None else None,
            "first_non_todd_submit_sec": round(first_non_todd_submit_elapsed, 6) if first_non_todd_submit_elapsed is not None else None,
            "transitions": transitions,
        }
        sys.stdout.write(
            json.dumps(
                {
                    "event": "done",
                    "t_count": len(best),
                    "parities": best,
                    "wall_sec": round(wall_sec, 6),
                    "cpu_sec": round(cpu_sec, 6),
                    "init_overhead_sec": round(init_overhead_sec, 6),
                    "verify_sec": round(verify_sec, 6),
                    "late_submissions_rejected": late_rejected,
                    "error": err_msg,
                    "behavior": behavior,
                },
                separators=(",", ":"),
            )
            + "\n"
        )
        sys.stdout.flush()


class EnforcedPhasePolyRunner:
    """Isolated hard-kill subprocess runner + behavioral mechanism profiler for phase-polynomial solvers."""

    def __init__(self, *, hard_kill_grace_sec: float = 0.30, compile_grace_sec: float = 2.0) -> None:
        self.hard_kill_grace_sec = float(hard_kill_grace_sec)
        self.compile_grace_sec = float(compile_grace_sec)
        self._proc: Optional[subprocess.Popen[str]] = None
        self._q: "queue.Queue[Optional[str]]" = queue.Queue()
        self.hardware_info = collect_hardware_info()

    def _ensure(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            return
        self._q = queue.Queue()
        self._proc = subprocess.Popen(
            [sys.executable, "-m", "comp_sprint13_structure.s13_behavioral_profiler", "--worker"],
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
                assert self._proc.stdin is not None
                self._proc.stdin.write(json.dumps({"cmd": "shutdown"}) + "\n")
                self._proc.stdin.flush()
                self._proc.wait(timeout=1.0)
            except Exception:
                self._proc.kill()
                self._proc.wait(timeout=1.0)
        self._proc = None

    def __enter__(self) -> "EnforcedPhasePolyRunner":
        self._ensure()
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def run_task(
        self,
        task: S13PhasePolyTask,
        artifact: Dict[str, Any],
        *,
        time_limit_sec: float = 0.25,
        seed: int = 0,
    ) -> Dict[str, Any]:
        self._ensure()
        assert self._proc is not None and self._proc.stdin is not None
        req = {
            "cmd": "run",
            "artifact": artifact,
            "n_qubits": task.n_qubits,
            "init_parities": list(task.init_parities),
            "target_lqt": list(task.target_lqt),
            "time_limit_sec": float(time_limit_sec),
            "seed": int(seed),
        }
        self._proc.stdin.write(json.dumps(req, separators=(",", ":")) + "\n")
        self._proc.stdin.flush()

        best = list(task.init_parities)
        t_started: Optional[float] = None
        t_comp = time.perf_counter() + self.compile_grace_sec
        hard_killed = False
        done_msg: Optional[Dict[str, Any]] = None

        while True:
            now = time.perf_counter()
            rem = (t_comp - now) if t_started is None else ((t_started + time_limit_sec + self.hard_kill_grace_sec) - now)
            if rem <= 0.0:
                hard_killed = True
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
                break
            msg = json.loads(raw)
            ev = msg.get("event")
            if ev == "started":
                t_started = time.perf_counter()
            elif ev == "submit" and float(msg.get("elapsed_sec", 1e9)) <= time_limit_sec:
                cand = [int(x) for x in msg["parities"]]
                if len(cand) < len(best) and fast_lin_quad_cubic_parity(task.n_qubits, cand) == task.target_lqt:
                    best = cand
            elif ev == "done":
                done_msg = msg
                cand = [int(x) for x in msg["parities"]]
                if len(cand) < len(best) and fast_lin_quad_cubic_parity(task.n_qubits, cand) == task.target_lqt:
                    best = cand
                break

        assert fast_lin_quad_cubic_parity(task.n_qubits, best) == task.target_lqt
        if done_msg is not None:
            return {
                "task_id": task.task_id,
                "t_count": len(best),
                "wall_sec": float(done_msg["wall_sec"]),
                "cpu_sec": float(done_msg["cpu_sec"]),
                "init_overhead_sec": float(done_msg["init_overhead_sec"]),
                "verify_sec": float(done_msg["verify_sec"]),
                "late_submissions_rejected": int(done_msg["late_submissions_rejected"]),
                "hard_killed": hard_killed,
                "error": done_msg.get("error"),
                "behavior": done_msg.get("behavior", {}),
            }
        return {
            "task_id": task.task_id,
            "t_count": len(best),
            "wall_sec": round(time_limit_sec + self.hard_kill_grace_sec, 6),
            "cpu_sec": None,
            "init_overhead_sec": 0.0,
            "verify_sec": 0.0,
            "late_submissions_rejected": 0,
            "hard_killed": hard_killed,
            "error": "hard_kill_timeout" if hard_killed else "worker_crash",
            "behavior": {},
        }

    def eval_and_profile(
        self,
        artifact: Dict[str, Any],
        tasks: Sequence[S13PhasePolyTask],
        *,
        time_limit_sec: float = 0.25,
        seed: int = 0,
    ) -> Dict[str, Any]:
        per_task: Dict[str, int] = {}
        total_wall = total_cpu = total_verify = 0.0
        hard_kills = late_rejects = errors = 0
        total_todd_calls = 0
        total_todd_time = 0.0
        total_improving = 0
        non_todd_improving = 0
        flat4_submits = 0
        flat5_submits = 0
        todd_first_tasks = 0
        flat_first_tasks = 0

        for t in tasks:
            r = self.run_task(t, artifact, time_limit_sec=time_limit_sec, seed=seed)
            per_task[t.task_id] = r["t_count"]
            total_wall += r["wall_sec"]
            total_cpu += float(r["cpu_sec"] or 0.0)
            total_verify += r["verify_sec"]
            hard_kills += int(r["hard_killed"])
            late_rejects += r["late_submissions_rejected"]
            if r["error"]:
                errors += 1
            bh = r.get("behavior") or {}
            tc = int(bh.get("todd_calls", 0))
            total_todd_calls += tc
            total_todd_time += float(bh.get("todd_time_sec", 0.0))
            ft = bh.get("first_todd_elapsed_sec")
            fnt = bh.get("first_non_todd_submit_sec")
            if fnt is not None and (ft is None or fnt < ft):
                flat_first_tasks += 1
            elif ft is not None:
                todd_first_tasks += 1
            for tr in bh.get("transitions", []):
                total_improving += 1
                if int(tr.get("todd_calls_since_prev", 0)) == 0:
                    non_todd_improving += 1
                    sw = int(tr.get("xor_sym_diff", 0))
                    if sw in (15, 16):
                        flat4_submits += 1
                    elif sw in (31, 32):
                        flat5_submits += 1

        profile = {
            "total_todd_calls": total_todd_calls,
            "todd_time_frac": round(total_todd_time / max(1e-6, total_wall), 4),
            "total_improving_submits": total_improving,
            "non_todd_improving_submits": non_todd_improving,
            "flat4_xor_weight_submits": flat4_submits,
            "flat5_xor_weight_submits": flat5_submits,
            "todd_first_tasks": todd_first_tasks,
            "flat_first_tasks": flat_first_tasks,
        }
        profile["behavioral_class"] = classify_behavioral_profile(profile)
        return {
            "total_t": sum(per_task.values()),
            "per_task": per_task,
            "total_wall_sec": round(total_wall, 3),
            "total_cpu_sec": round(total_cpu, 3),
            "total_verify_sec": round(total_verify, 4),
            "hard_kills": hard_kills,
            "late_rejects": late_rejects,
            "errors": errors,
            "behavioral_profile": profile,
        }


if __name__ == "__main__":
    if "--worker" in sys.argv:
        _s13_pp_worker_main()
