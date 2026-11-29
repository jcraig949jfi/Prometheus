"""Priority 0.5 & Priority 3 — Externally Enforced Wall-Clock Execution Boundary.

Replaces Sprint 11's cooperative `_WallBudget` with an isolated child worker subprocess guarded by:
  1. Strict pre-deadline timestamp gating on every `submit_best` call inside the worker
     (submissions arriving after `t_start + time_limit_sec` are deterministically rejected).
  2. Streamed `submit` checkpoints flushed immediately to stdout so valid pre-deadline solutions
     are preserved even if a non-cooperative solver hangs afterward.
  3. External parent watchdog that issues a hard OS `proc.kill()` if the solver does not return
     within `time_limit_sec + hard_kill_grace_sec`.
  4. Separate recording of hardware metadata, initialization/compilation overhead, elapsed wall
     time, process CPU time (`time.process_time()`), exact verification cost, late-submission
     rejections, and every hard-kill timeout.
"""
from __future__ import annotations

import json
import os
import platform
import queue
import subprocess
import sys
import threading
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

from comp_sprint10_alphatensor.s10_core import (
    BilinearTensorF2,
    apply_flip,
    apply_plus,
    reduce_bilinear_terms,
    verify_bilinear_decomp,
)


def collect_hardware_info() -> Dict[str, Any]:
    return {
        "os": platform.system(),
        "os_release": platform.release(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "cpu_count_logical": os.cpu_count(),
        "python_version": platform.python_version(),
    }


def _worker_main() -> None:
    """Persistent isolated worker loop communicating over stdin/stdout JSON lines."""
    from comp_sprint12_discovery.s12_baselines import aih2024_adaptive_search, km2023_monitored
    from comp_sprint12_discovery.s12_observatory import SearchObserver

    def _emit(obj: Dict[str, Any]) -> None:
        sys.stdout.write(json.dumps(obj, separators=(",", ":")) + "\n")
        sys.stdout.flush()

    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        req = json.loads(line)
        if req.get("cmd") == "shutdown":
            _emit({"event": "bye"})
            return

        t_init0 = time.perf_counter()
        td = req["tensor"]
        target = BilinearTensorF2(
            name=td["name"],
            na=int(td["na"]),
            nb=int(td["nb"]),
            nc=int(td["nc"]),
            tensor_mask=int(td["tensor_mask_hex"], 16),
            init_terms=tuple((int(u), int(v), int(w)) for u, v, w in td["init_terms"]),
        )
        time_limit_sec = float(req["time_limit_sec"])
        seed = int(req.get("seed", 0))
        record_trace = bool(req.get("record_trace", False))
        init_red = reduce_bilinear_terms(target.init_terms)
        best_box: List[List[Tuple[int, int, int]]] = [list(init_red)]
        verify_sec = 0.0
        late_rejected = 0
        err_msg: Optional[str] = None
        meta: Dict[str, Any] = {}

        # Pre-compile source modules before starting the solver wall clock
        ns: Dict[str, Any] = {}
        solver_kind = req["solver_kind"]
        if solver_kind == "source":
            try:
                for m in req.get("modules", []):
                    exec(compile(m["source"], m["name"], "exec"), ns)
                exec(compile(req["orchestrator_source"], "orchestrator", "exec"), ns)
            except Exception as exc:
                err_msg = f"compile_error: {type(exc).__name__}: {exc}"
        init_overhead_sec = time.perf_counter() - t_init0

        _emit({"event": "started", "init_overhead_sec": round(init_overhead_sec, 6)})
        t0 = time.perf_counter()
        c0 = time.process_time()

        def _submit_best(terms: Sequence[Tuple[int, int, int]], tag: str = "sub") -> bool:
            nonlocal verify_sec, late_rejected
            elapsed = time.perf_counter() - t0
            if elapsed > time_limit_sec:
                late_rejected += 1
                return False
            vt0 = time.perf_counter()
            red = reduce_bilinear_terms(terms)
            ok = len(red) < len(best_box[0]) and verify_bilinear_decomp(target, red)
            verify_sec += time.perf_counter() - vt0
            if ok:
                best_box[0] = red
                _emit(
                    {
                        "event": "submit",
                        "rank": len(red),
                        "elapsed_sec": round(elapsed, 6),
                        "terms": [[u, v, w] for u, v, w in red],
                    }
                )
                return True
            return False

        if err_msg is None:
            try:
                if solver_kind == "builtin":
                    sname = req["solver_name"]
                    obs = (
                        SearchObserver(
                            task_id=target.name,
                            dims=(target.na, target.nb, target.nc),
                            baseline_name=sname,
                            seed=seed,
                            time_limit_sec=time_limit_sec,
                            init_terms=init_red,
                        )
                        if record_trace
                        else None
                    )
                    if sname == "KM2023_REF":
                        sol, meta = km2023_monitored(
                            target, time_limit_sec=time_limit_sec, seed=seed, observer=obs, submit_cb=_submit_best
                        )
                    elif sname == "AIH2024_ADAPTIVE":
                        sol, meta = aih2024_adaptive_search(
                            target, time_limit_sec=time_limit_sec, seed=seed, observer=obs, submit_cb=_submit_best
                        )
                    else:
                        raise ValueError(f"Unknown builtin solver: {sname}")
                    if len(sol) < len(best_box[0]):
                        _submit_best(sol, "final")
                elif solver_kind == "source":
                    class _Lib:
                        def __getattr__(self, name: str) -> Any:
                            return ns[name]
                        def has(self, name: str) -> bool:
                            return name in ns

                    class _DeadlineView:
                        limit = 10_000_000
                        @property
                        def spent(self) -> int:
                            frac = min(1.0, (time.perf_counter() - t0) / max(1e-6, time_limit_sec))
                            return int(frac * self.limit)

                    dv = _DeadlineView()
                    api = {
                        "na": target.na,
                        "nb": target.nb,
                        "nc": target.nc,
                        "init_terms": list(init_red),
                        "seed": seed,
                        "time_limit_sec": time_limit_sec,
                        "rem_time_sec": lambda: max(0.0, time_limit_sec - (time.perf_counter() - t0)),
                        "rem_budget": lambda: max(0, dv.limit - dv.spent),
                        "reduce_terms": reduce_bilinear_terms,
                        "flip_pair": apply_flip,
                        "plus_split": apply_plus,
                        "submit_best": _submit_best,
                    }
                    out = ns["solve"](api, _Lib(), dv)
                    if isinstance(out, (list, tuple)):
                        _submit_best(out, "final")
                else:
                    err_msg = f"unknown solver_kind: {solver_kind}"
            except Exception as exc:
                err_msg = f"runtime_error: {type(exc).__name__}: {exc}"

        wall_sec = time.perf_counter() - t0
        cpu_sec = time.process_time() - c0
        _emit(
            {
                "event": "done",
                "rank": len(best_box[0]),
                "terms": [[u, v, w] for u, v, w in best_box[0]],
                "wall_sec": round(wall_sec, 6),
                "cpu_sec": round(cpu_sec, 6),
                "init_overhead_sec": round(init_overhead_sec, 6),
                "verify_sec": round(verify_sec, 6),
                "late_submissions_rejected": late_rejected,
                "error": err_msg,
                "meta": meta,
            }
        )


class EnforcedWallClockRunner:
    """Parent controller managing an isolated worker subprocess with external hard-kill timeout."""

    def __init__(self, *, hard_kill_grace_sec: float = 0.25, compile_grace_sec: float = 2.0) -> None:
        self.hard_kill_grace_sec = float(hard_kill_grace_sec)
        self.compile_grace_sec = float(compile_grace_sec)
        self._proc: Optional[subprocess.Popen[str]] = None
        self._q: "queue.Queue[Optional[str]]" = queue.Queue()
        self._reader: Optional[threading.Thread] = None
        self.hardware_info = collect_hardware_info()

    def _ensure_worker(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            return
        self._q = queue.Queue()
        self._proc = subprocess.Popen(
            [sys.executable, "-m", "comp_sprint12_discovery.s12_timing", "--worker"],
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

        self._reader = threading.Thread(target=_pump, daemon=True)
        self._reader.start()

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

    def __enter__(self) -> "EnforcedWallClockRunner":
        self._ensure_worker()
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def run_task(
        self,
        target: BilinearTensorF2,
        *,
        solver_kind: str,
        time_limit_sec: float = 0.50,
        seed: int = 0,
        solver_name: Optional[str] = None,
        modules: Optional[List[Dict[str, str]]] = None,
        orchestrator_source: Optional[str] = None,
        record_trace: bool = False,
    ) -> Dict[str, Any]:
        self._ensure_worker()
        assert self._proc is not None and self._proc.stdin is not None
        init_red = reduce_bilinear_terms(target.init_terms)
        req = {
            "cmd": "run",
            "solver_kind": solver_kind,
            "solver_name": solver_name,
            "modules": modules or [],
            "orchestrator_source": orchestrator_source or "",
            "time_limit_sec": float(time_limit_sec),
            "seed": int(seed),
            "record_trace": bool(record_trace),
            "tensor": {
                "name": target.name,
                "na": target.na,
                "nb": target.nb,
                "nc": target.nc,
                "tensor_mask_hex": hex(target.tensor_mask),
                "init_terms": [[u, v, w] for u, v, w in init_red],
            },
        }
        self._proc.stdin.write(json.dumps(req, separators=(",", ":")) + "\n")
        self._proc.stdin.flush()

        best_terms: List[Tuple[int, int, int]] = list(init_red)
        init_overhead_sec = 0.0
        t_started: Optional[float] = None
        t_compile_deadline = time.perf_counter() + self.compile_grace_sec
        timed_out = False
        hard_killed = False
        done_msg: Optional[Dict[str, Any]] = None

        while True:
            now = time.perf_counter()
            if t_started is None:
                rem = t_compile_deadline - now
            else:
                rem = (t_started + time_limit_sec + self.hard_kill_grace_sec) - now

            if rem <= 0.0:
                timed_out = True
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
                # Worker died unexpectedly
                self._proc = None
                break

            msg = json.loads(raw)
            ev = msg.get("event")
            if ev == "started":
                t_started = time.perf_counter()
                init_overhead_sec = float(msg.get("init_overhead_sec", 0.0))
            elif ev == "submit":
                # Independently verify pre-deadline streamed submission in parent
                if float(msg.get("elapsed_sec", 1e9)) <= time_limit_sec:
                    cand = [(int(u), int(v), int(w)) for u, v, w in msg["terms"]]
                    if len(cand) < len(best_terms) and verify_bilinear_decomp(target, cand):
                        best_terms = cand
            elif ev == "done":
                done_msg = msg
                cand = [(int(u), int(v), int(w)) for u, v, w in msg["terms"]]
                if len(cand) < len(best_terms) and verify_bilinear_decomp(target, cand):
                    best_terms = cand
                break

        # Final parent-side exact verification (zero trust in child process!)
        vt0 = time.perf_counter()
        assert verify_bilinear_decomp(target, best_terms)
        parent_verify_sec = time.perf_counter() - vt0

        if done_msg is not None:
            return {
                "task_id": target.name,
                "rank": len(best_terms),
                "terms": best_terms,
                "wall_sec": float(done_msg["wall_sec"]),
                "cpu_sec": float(done_msg["cpu_sec"]),
                "init_overhead_sec": float(done_msg["init_overhead_sec"]),
                "verify_sec": round(float(done_msg["verify_sec"]) + parent_verify_sec, 6),
                "late_submissions_rejected": int(done_msg["late_submissions_rejected"]),
                "timed_out": timed_out,
                "hard_killed": hard_killed,
                "error": done_msg.get("error"),
                "meta": done_msg.get("meta", {}),
                "hardware": self.hardware_info,
            }

        elapsed_hard = (time.perf_counter() - t_started) if t_started is not None else self.compile_grace_sec
        return {
            "task_id": target.name,
            "rank": len(best_terms),
            "terms": best_terms,
            "wall_sec": round(elapsed_hard, 6),
            "cpu_sec": None,
            "init_overhead_sec": round(init_overhead_sec, 6),
            "verify_sec": round(parent_verify_sec, 6),
            "late_submissions_rejected": 0,
            "timed_out": timed_out,
            "hard_killed": hard_killed,
            "error": "hard_kill_timeout" if hard_killed else "worker_crash",
            "meta": {},
            "hardware": self.hardware_info,
        }


if __name__ == "__main__":
    if "--worker" in sys.argv:
        _worker_main()
