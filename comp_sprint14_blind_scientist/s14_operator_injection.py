"""Priority 0 — Externally Enforced Verifier-Owned Operator Injection & Frozen Base Solver.

Eliminates model-controlled `enable_operator=True/False` toggling!
  - `FrozenBaseSolver` is an immutable, SHA-256-sealed `AIH2024_ADAPTIVE` solver running over
    `IncrementalFlipState` inside an isolated hard-kill child worker subprocess (`--plugin-worker`).
  - When `inject_operator=False` (`OFF`): ZERO lines of model code are compiled or executed!
  - When `inject_operator=True` (`ON`): ONLY the AST-sandboxed `OperatorPlugin` hooks (`on_init`,
    `on_stagnation`, `select_flip`) are called with immutable copies of the state; every returned
    decomposition is independently verified (`verify_bilinear_decomp`) BEFORE entering the solver!
  - Records exact behavioral plugin telemetry (`hook_calls`, `hook_accepted_reductions`,
    `hook_accepted_escapes`, `hook_rejected_invalid`, `hook_wall_sec`) proving causal provenance.
"""
from __future__ import annotations

import ast
import hashlib
import inspect
import json
import queue
import random
import subprocess
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from comp_sprint10_alphatensor.s10_core import (
    BilinearTensorF2,
    reduce_bilinear_terms,
    verify_bilinear_decomp,
)
from comp_sprint11_audit.phase_a_km2023 import IncrementalFlipState
from comp_sprint12_discovery.s12_observatory import canonical_state_hash
from comp_sprint12_discovery.s12_timing import collect_hardware_info

FORBIDDEN_PLUGIN_IMPORTS = frozenset(
    {"os", "sys", "subprocess", "socket", "pathlib", "shutil", "ctypes", "importlib", "multiprocessing", "threading", "inspect", "builtins"}
)

# Frozen Sprint 13 HYP08 positive-control operator wrapped strictly as a standalone OperatorPlugin
S13_HYP08_FROZEN_PLUGIN_SOURCE = '''
def _gf2_slice_compress(terms, min_k=3):
    """Frozen Sprint 13 HYP08 bucket-slice rank factorization operator (positive control)."""
    cur = list(terms)
    for m in (0, 1, 2):
        p, q = (1, 2) if m == 0 else ((0, 2) if m == 1 else (0, 1))
        buckets = {}
        for idx, t in enumerate(cur):
            buckets.setdefault(t[m], []).append(idx)
        new_terms = []
        changed = False
        for f, idxs in buckets.items():
            if len(idxs) < min_k:
                for idx in idxs:
                    new_terms.append(cur[idx])
                continue
            # Build 2D binary slice M = sum_r v_r (x) w_r mod 2 as row dict {bit_p: mask_q}
            rows = {}
            for idx in idxs:
                vp, vq = cur[idx][p], cur[idx][q]
                t = vp
                while t:
                    lb = t & -t
                    rows[lb] = rows.get(lb, 0) ^ vq
                    t ^= lb
            # Exact GF(2) RREF: represent each nonzero row mask `w` with accumulated `u` bitmask of rows
            piv = {}
            for bit_p, mask_q in rows.items():
                if mask_q == 0:
                    continue
                x = mask_q
                u_acc = bit_p
                while x:
                    hb = 1 << (x.bit_length() - 1)
                    if hb in piv:
                        px, pu = piv[hb]
                        x ^= px
                        u_acc ^= pu
                    else:
                        piv[hb] = (x, u_acc)
                        break
            # Re-express M = sum_{(px, pu)} (combined_u) (x) (px) via back-substitution on pivot rows
            if len(piv) < len(idxs):
                changed = True
                # Exact factorization: every original row r has mask_q = XOR of basis rows px;
                # equivalently, track each original row's coordinates in basis -> M = sum_b u_b (x) basis_b!
                basis_list = []
                piv_order = sorted(piv.keys(), reverse=True)
                for hb in piv_order:
                    basis_list.append(piv[hb][0])
                # Re-reduce basis to exact RREF so each basis vector has a unique pivot bit!
                rref_piv = {}
                for w in basis_list:
                    x = w
                    while x:
                        hb = 1 << (x.bit_length() - 1)
                        if hb in rref_piv:
                            x ^= rref_piv[hb]
                        else:
                            rref_piv[hb] = x
                            break
                # Back-substitute in ascending pivot order so every lower pivot row is already canonical
                pbits = sorted(rref_piv.keys())
                for hi in pbits:
                    for lo in pbits:
                        if lo < hi and (rref_piv[hi] & lo):
                            rref_piv[hi] ^= rref_piv[lo]
                # For each basis pivot bit `pb`, its u-mask is the set of row bits `bit_p` whose row has bit `pb` set!
                for pb, w_vec in rref_piv.items():
                    u_mask = 0
                    for bit_p, mask_q in rows.items():
                        if mask_q & pb:
                            u_mask |= bit_p
                    if u_mask and w_vec:
                        trip = [0, 0, 0]
                        trip[m] = f
                        trip[p] = u_mask
                        trip[q] = w_vec
                        new_terms.append((trip[0], trip[1], trip[2]))
            else:
                for idx in idxs:
                    new_terms.append(cur[idx])
        if changed:
            cur = new_terms
    return cur


def on_init(terms, na, nb, nc, rng):
    return _gf2_slice_compress(terms, min_k=3)


def on_stagnation(terms, na, nb, nc, best_rank, stag_steps, rng):
    return _gf2_slice_compress(terms, min_k=3)
'''


def validate_plugin_ast(source: str) -> Optional[str]:
    """Strict AST safety check blocking forbidden imports, builtins, and dunder/attribute escapes."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return f"SyntaxError: {exc}"
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] in FORBIDDEN_PLUGIN_IMPORTS:
                    return f"Forbidden import: {a.name}"
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] in FORBIDDEN_PLUGIN_IMPORTS:
                return f"Forbidden import-from: {node.module}"
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in {"eval", "exec", "open", "__import__", "compile", "globals", "locals", "vars", "setattr", "delattr"}:
                return f"Forbidden builtin: {node.func.id}"
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__") and node.attr.endswith("__"):
            return f"Forbidden dunder attribute access: {node.attr}"
    return None


def _frozen_base_search_impl(
    target: BilinearTensorF2,
    *,
    time_limit_sec: float = 0.50,
    seed: int = 0,
    plugin_hooks: Optional[Dict[str, Callable[..., Any]]] = None,
    submit_cb: Optional[Callable[[Sequence[Tuple[int, int, int]]], bool]] = None,
) -> Tuple[List[Tuple[int, int, int]], Dict[str, Any]]:
    """SHA-256-sealed immutable base solver (`AIH2024_ADAPTIVE` core) with verifier-owned plugin hooks.

    When `plugin_hooks is None` (`OFF`): executes literally ZERO lines of model code!
    When `plugin_hooks` is supplied (`ON`): calls ONLY `on_init`, `on_stagnation`, `select_flip`
    with immutable deep copies and exact mod-2 verification on every returned state.
    """
    t0 = time.perf_counter()
    deadline = t0 + time_limit_sec
    rng = random.Random(seed * 11400714819323198485 + 31)
    plugin_rng = random.Random(seed * 6364136223846793005 + 1442695040888963407)

    init_red = reduce_bilinear_terms(target.init_terms)
    best_terms = list(init_red)
    best_rank = len(best_terms)

    hook_calls = 0
    hook_accepted_reductions = 0
    hook_accepted_escapes = 0
    hook_rejected_invalid = 0
    hook_wall_sec = 0.0
    hook_errors = 0

    def _try_apply_state_hook(
        hook_fn: Callable[..., Any],
        args: Tuple[Any, ...],
        cur_rank: int,
        allow_escape: bool,
    ) -> Optional[List[Tuple[int, int, int]]]:
        nonlocal hook_calls, hook_accepted_reductions, hook_accepted_escapes, hook_rejected_invalid, hook_wall_sec, hook_errors
        if time.perf_counter() >= deadline:
            return None
        hook_calls += 1
        ht0 = time.perf_counter()
        try:
            cand_raw = hook_fn(*args)
        except Exception:
            hook_errors += 1
            hook_wall_sec += time.perf_counter() - ht0
            return None
        hook_wall_sec += time.perf_counter() - ht0
        if cand_raw is None or not isinstance(cand_raw, (list, tuple)):
            return None
        try:
            cand_clean = [(int(x[0]), int(x[1]), int(x[2])) for x in cand_raw]
        except Exception:
            hook_rejected_invalid += 1
            return None
        red = reduce_bilinear_terms(cand_clean)
        if not verify_bilinear_decomp(target, red):
            hook_rejected_invalid += 1
            return None
        if len(red) < cur_rank:
            hook_accepted_reductions += 1
            return red
        if allow_escape and len(red) <= cur_rank + 2 and tuple(sorted(red)) != tuple(sorted(args[0])):
            hook_accepted_escapes += 1
            return red
        return None

    # Hook 1: optional `on_init(terms_tuple, na, nb, nc, rng)`
    if plugin_hooks and "on_init" in plugin_hooks:
        out_init = _try_apply_state_hook(
            plugin_hooks["on_init"],
            (tuple(best_terms), target.na, target.nb, target.nc, plugin_rng),
            best_rank,
            allow_escape=True,
        )
        if out_init is not None:
            if len(out_init) < best_rank:
                best_terms = out_init
                best_rank = len(best_terms)
                if submit_cb is not None:
                    submit_cb(best_terms)

    h0 = canonical_state_hash(best_terms)
    pool_terms: Dict[str, List[Tuple[int, int, int]]] = {h0: list(best_terms)}
    pool_visits: Dict[str, int] = {h0: 0}

    cur_path_limit = 2000
    min_path_limit = 500
    max_path_limit = 16000
    pool_size = 24
    stagnant_walks = 0
    total_flips = 0
    total_plus = 0
    walks = 0

    sel_flip_hook = plugin_hooks.get("select_flip") if plugin_hooks else None
    stag_hook = plugin_hooks.get("on_stagnation") if plugin_hooks else None

    while time.perf_counter() < deadline and best_rank > 1:
        walks += 1
        min_v = min(pool_visits.values())
        least_keys = [k for k, v in pool_visits.items() if v == min_v]
        chosen_k = least_keys[rng.randrange(len(least_keys))]
        pool_visits[chosen_k] += 1
        st = IncrementalFlipState(pool_terms[chosen_k])

        # Hook 2: optional `on_stagnation(terms_tuple, na, nb, nc, best_rank, stagnant_walks, rng)`
        if stag_hook is not None and (walks == 1 or stagnant_walks >= 1):
            out_st = _try_apply_state_hook(
                stag_hook,
                (tuple(st.terms), target.na, target.nb, target.nc, best_rank, stagnant_walks, plugin_rng),
                len(st.terms),
                allow_escape=True,
            )
            if out_st is not None:
                st = IncrementalFlipState(out_st)
                if len(st.terms) < best_rank:
                    best_rank = len(st.terms)
                    best_terms = list(st.terms)
                    if submit_cb is not None:
                        submit_cb(best_terms)
                    hk = canonical_state_hash(best_terms)
                    pool_terms = {hk: list(best_terms)}
                    pool_visits = {hk: 0}
                    stagnant_walks = 0

        plus_depth = 0
        if stagnant_walks >= 2:
            plus_depth = 2 if (stagnant_walks >= 8 and (stagnant_walks % 3 == 0)) else 1
            for _ in range(plus_depth):
                st.apply_plus_random(rng, target.na, target.nb, target.nc)
                total_plus += 1

        max_allowed_rank = best_rank + max(1, plus_depth)
        discovered_novel = False
        improved = False
        step = 0

        while step < cur_path_limit:
            if (step & 127) == 0 and time.perf_counter() >= deadline:
                break
            total_flips += 1
            step += 1

            # Hook 3: optional `select_flip(terms_tuple, candidate_flips, na, nb, nc, rng)` every 32 steps
            used_select = False
            if sel_flip_hook is not None and (step & 31) == 1:
                cands: List[Tuple[int, int, int, int]] = []
                for m in (0, 1, 2):
                    for lst in st.by_mode[m].values():
                        if len(lst) >= 2:
                            cands.append((lst[0], lst[1], m, 0))
                            cands.append((lst[0], lst[1], m, 1))
                            if len(cands) >= 16:
                                break
                    if len(cands) >= 16:
                        break
                if cands:
                    hook_calls += 1
                    ht0 = time.perf_counter()
                    try:
                        pick = sel_flip_hook(tuple(st.terms), tuple(cands), target.na, target.nb, target.nc, plugin_rng)
                    except Exception:
                        pick = None
                        hook_errors += 1
                    hook_wall_sec += time.perf_counter() - ht0
                    if isinstance(pick, int) and 0 <= pick < len(cands):
                        i, j, m, tw = cands[pick]
                        if i < j:
                            i, j = j, i
                        u1, v1, w1 = st.terms[i]
                        u2, v2, w2 = st.terms[j]
                        if m == 0:
                            nt1, nt2 = ((u1, v1, w1 ^ w2), (u2, v1 ^ v2, w2)) if tw == 0 else ((u1, v1 ^ v2, w1), (u2, v2, w1 ^ w2))
                        elif m == 1:
                            nt1, nt2 = ((u1, v1, w1 ^ w2), (u1 ^ u2, v2, w2)) if tw == 0 else ((u1 ^ u2, v1, w1), (u2, v2, w1 ^ w2))
                        else:
                            nt1, nt2 = ((u1, v1 ^ v2, w1), (u1 ^ u2, v2, w2)) if tw == 0 else ((u1 ^ u2, v1, w1), (u2, v1 ^ v2, w2))
                        rb = len(st.terms)
                        st._remove_at(i)
                        st._remove_at(j)
                        st.add_and_reduce(nt1)
                        st.add_and_reduce(nt2)
                        reduced = len(st.terms) < rb
                        if reduced:
                            hook_accepted_reductions += 1
                        used_select = True
                    elif pick is not None:
                        hook_rejected_invalid += 1

            if not used_select:
                reduced = st.sample_and_flip(rng)

            r = len(st.terms)
            if r < best_rank:
                best_rank = r
                best_terms = list(st.terms)
                if submit_cb is not None:
                    submit_cb(best_terms)
                hk = canonical_state_hash(best_terms)
                pool_terms = {hk: list(best_terms)}
                pool_visits = {hk: 0}
                stagnant_walks = 0
                cur_path_limit = min(max_path_limit, max(2000, cur_path_limit))
                improved = True
                discovered_novel = True
                step = 0
                max_allowed_rank = best_rank + 1
            elif r == best_rank and reduced:
                hk = canonical_state_hash(st.terms)
                if hk not in pool_terms:
                    discovered_novel = True
                    if len(pool_terms) >= pool_size:
                        evict_k = max(pool_visits.items(), key=lambda kv: kv[1])[0]
                        del pool_terms[evict_k]
                        del pool_visits[evict_k]
                    pool_terms[hk] = list(st.terms)
                    pool_visits[hk] = 0
            elif r > max_allowed_rank:
                break

        if not improved:
            if len(st.terms) == best_rank:
                hk = canonical_state_hash(st.terms)
                if hk not in pool_terms and len(pool_terms) < pool_size:
                    pool_terms[hk] = list(st.terms)
                    pool_visits[hk] = 0
                    discovered_novel = True
            if discovered_novel:
                stagnant_walks = max(0, stagnant_walks - 1)
                cur_path_limit = min(max_path_limit, int(cur_path_limit * 1.5))
            else:
                stagnant_walks += 1
                cur_path_limit = max(min_path_limit, int(cur_path_limit * 0.75))

    assert verify_bilinear_decomp(target, best_terms)
    return best_terms, {
        "rank": best_rank,
        "total_flips": total_flips,
        "total_plus": total_plus,
        "walks": walks,
        "plugin_telemetry": {
            "injected": plugin_hooks is not None,
            "hook_calls": hook_calls,
            "hook_accepted_reductions": hook_accepted_reductions,
            "hook_accepted_escapes": hook_accepted_escapes,
            "hook_rejected_invalid": hook_rejected_invalid,
            "hook_errors": hook_errors,
            "hook_wall_sec": round(hook_wall_sec, 6),
        },
    }


FROZEN_BASE_SOLVER_SHA256 = hashlib.sha256(inspect.getsource(_frozen_base_search_impl).encode("utf-8")).hexdigest()


def _plugin_worker_main() -> None:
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
        inject = bool(req.get("inject_operator", False))
        plugin_src = req.get("plugin_source")

        plugin_hooks: Optional[Dict[str, Callable[..., Any]]] = None
        err_msg: Optional[str] = None
        if inject:
            if not isinstance(plugin_src, str) or not plugin_src.strip():
                err_msg = "missing_plugin_source"
            else:
                ast_err = validate_plugin_ast(plugin_src)
                if ast_err is not None:
                    err_msg = f"ast_error: {ast_err}"
                else:
                    ns: Dict[str, Any] = {}
                    try:
                        exec(compile(plugin_src, "operator_plugin", "exec"), ns)
                        plugin_hooks = {}
                        for hname in ("on_init", "on_stagnation", "select_flip"):
                            if callable(ns.get(hname)):
                                plugin_hooks[hname] = ns[hname]
                        if not plugin_hooks:
                            err_msg = "plugin_missing_hooks: must define at least one of on_init, on_stagnation, select_flip"
                    except Exception as exc:
                        err_msg = f"compile_error: {type(exc).__name__}: {exc}"

        init_overhead = time.perf_counter() - t_init0
        sys.stdout.write(json.dumps({"event": "started", "init_overhead_sec": round(init_overhead, 6)}) + "\n")
        sys.stdout.flush()

        t0 = time.perf_counter()
        c0 = time.process_time()
        init_red = reduce_bilinear_terms(target.init_terms)
        best_box: List[List[Tuple[int, int, int]]] = [list(init_red)]
        verify_sec = 0.0
        late_rejected = 0
        meta: Dict[str, Any] = {}

        def _submit(terms: Sequence[Tuple[int, int, int]]) -> bool:
            nonlocal verify_sec, late_rejected
            el = time.perf_counter() - t0
            if el > time_limit_sec:
                late_rejected += 1
                return False
            vt0 = time.perf_counter()
            red = reduce_bilinear_terms(terms)
            ok = len(red) < len(best_box[0]) and verify_bilinear_decomp(target, red)
            verify_sec += time.perf_counter() - vt0
            if ok:
                best_box[0] = red
                sys.stdout.write(
                    json.dumps(
                        {"event": "submit", "rank": len(red), "elapsed_sec": round(el, 6), "terms": [[u, v, w] for u, v, w in red]},
                        separators=(",", ":"),
                    )
                    + "\n"
                )
                sys.stdout.flush()
                return True
            return False

        if err_msg is None:
            sol, meta = _frozen_base_search_impl(
                target,
                time_limit_sec=time_limit_sec,
                seed=seed,
                plugin_hooks=plugin_hooks if inject else None,
                submit_cb=_submit,
            )
            if len(sol) < len(best_box[0]):
                _submit(sol)

        sys.stdout.write(
            json.dumps(
                {
                    "event": "done",
                    "rank": len(best_box[0]),
                    "terms": [[u, v, w] for u, v, w in best_box[0]],
                    "wall_sec": round(time.perf_counter() - t0, 6),
                    "cpu_sec": round(time.process_time() - c0, 6),
                    "init_overhead_sec": round(init_overhead, 6),
                    "verify_sec": round(verify_sec, 6),
                    "late_submissions_rejected": late_rejected,
                    "base_solver_sha256": FROZEN_BASE_SOLVER_SHA256,
                    "error": err_msg,
                    "meta": meta,
                },
                separators=(",", ":"),
            )
            + "\n"
        )
        sys.stdout.flush()


class EnforcedPluginRunner:
    """Isolated hard-kill subprocess runner executing `FrozenBaseSolver` with ON/OFF verifier-owned plugin injection."""

    def __init__(self, *, hard_kill_grace_sec: float = 0.25, compile_grace_sec: float = 2.0) -> None:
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
            [sys.executable, "-m", "comp_sprint14_blind_scientist.s14_operator_injection", "--plugin-worker"],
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

    def __enter__(self) -> "EnforcedPluginRunner":
        self._ensure()
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def run_task(
        self,
        target: BilinearTensorF2,
        *,
        inject_operator: bool,
        plugin_source: Optional[str] = None,
        time_limit_sec: float = 0.50,
        seed: int = 0,
    ) -> Dict[str, Any]:
        self._ensure()
        assert self._proc is not None and self._proc.stdin is not None
        init_red = reduce_bilinear_terms(target.init_terms)
        req = {
            "cmd": "run",
            "inject_operator": bool(inject_operator),
            "plugin_source": plugin_source if inject_operator else None,
            "time_limit_sec": float(time_limit_sec),
            "seed": int(seed),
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

        best_terms = list(init_red)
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
                cand = [(int(u), int(v), int(w)) for u, v, w in msg["terms"]]
                if len(cand) < len(best_terms) and verify_bilinear_decomp(target, cand):
                    best_terms = cand
            elif ev == "done":
                done_msg = msg
                cand = [(int(u), int(v), int(w)) for u, v, w in msg["terms"]]
                if len(cand) < len(best_terms) and verify_bilinear_decomp(target, cand):
                    best_terms = cand
                break

        assert verify_bilinear_decomp(target, best_terms)
        if done_msg is not None:
            return {
                "task_id": target.name,
                "rank": len(best_terms),
                "wall_sec": float(done_msg["wall_sec"]),
                "cpu_sec": float(done_msg["cpu_sec"]),
                "init_overhead_sec": float(done_msg["init_overhead_sec"]),
                "verify_sec": float(done_msg["verify_sec"]),
                "late_submissions_rejected": int(done_msg["late_submissions_rejected"]),
                "base_solver_sha256": done_msg["base_solver_sha256"],
                "hard_killed": hard_killed,
                "error": done_msg.get("error"),
                "meta": done_msg.get("meta", {}),
            }
        return {
            "task_id": target.name,
            "rank": len(best_terms),
            "wall_sec": round(time_limit_sec + self.hard_kill_grace_sec, 6),
            "cpu_sec": None,
            "init_overhead_sec": 0.0,
            "verify_sec": 0.0,
            "late_submissions_rejected": 0,
            "base_solver_sha256": FROZEN_BASE_SOLVER_SHA256,
            "hard_killed": hard_killed,
            "error": "hard_kill_timeout" if hard_killed else "worker_crash",
            "meta": {},
        }


if __name__ == "__main__":
    if "--plugin-worker" in sys.argv:
        _plugin_worker_main()
