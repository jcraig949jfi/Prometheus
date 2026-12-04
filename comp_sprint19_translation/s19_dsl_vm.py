"""Sprint 19 P1 — Typed, Bounded Compiled DSL Bytecode VM + Differential & End-to-End Verification.

Preserves `comp_sprint17_composition/s17_expression_dsl.py` completely untouched as the independent
reference interpreter and compiles verified `ExprNode` ASTs into statically validated, bounded,
type-checked flat bytecode programs executed by:
  1. Pure-Python flat stack VM (`exec_vm_python`) — zero external dependencies, deterministic.
  2. Native C shared-library VM (`s19_dsl_vm.dll`, `exec_vm_c` / `exec_vm_batch_c` / `run_sat_ab_c_vm`)
     compiled from `s19_dsl_vm.c` — zero arbitrary code execution, strict instruction budget.

Includes:
  - Static bytecode validator (`validate_vm_program`) checking stack discipline, types, bounds,
    acyclic termination, and instruction budgets.
  - Reversible hook activation controller (`ReversibleVMHookController`) with bit-for-bit recovery.
  - Differential equivalence verifier (`verify_vm_differential`) + end-to-end SAT & RCPSP throughput
    benchmark (`run_s19_p1_vm_benchmark`).
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import math
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from comp_sprint16_transitions.s16_sat_observatory import SATInstance, verify_sat_assignment
from comp_sprint17_composition.s17_expression_dsl import (
    MAX_ABS_RESULT,
    BinOp,
    BoolOp,
    CallOp,
    CompareOp,
    CompiledExpression,
    ConstBool,
    ConstNum,
    DSLValidationError,
    ExprNode,
    HookSchema,
    UnaryOp,
    VarRef,
    compile_dsl_expression,
)

MAX_VM_INSTRUCTIONS = 64
MAX_VM_STACK = 32

# Opcodes (MUST match s19_dsl_vm.c exactly)
OP_PUSH_CONST_NUM = 1
OP_PUSH_CONST_BOOL = 2
OP_LOAD_SLOT_NUM = 3
OP_LOAD_SLOT_BOOL = 4
OP_NEG = 5
OP_NOT = 6
OP_ADD = 7
OP_SUB = 8
OP_MUL = 9
OP_LT = 10
OP_LE = 11
OP_GT = 12
OP_GE = 13
OP_EQ = 14
OP_NE = 15
OP_AND = 16
OP_OR = 17
OP_ABS = 18
OP_MIN = 19
OP_MAX = 20
OP_SDIV = 21
OP_CLAMP = 22
OP_LOG1P_POS = 23
OP_INV1P = 24
OP_POW_POS = 25
OP_ITE = 26
OP_B2N = 27

VM_OK = 0
VM_ERR_BUDGET = 1
VM_ERR_STACK_OVER = 2
VM_ERR_STACK_UNDER = 3
VM_ERR_BAD_OP = 4
VM_ERR_BAD_INDEX = 5
VM_ERR_STACK_FINAL = 6

# Static stack signatures: opcode -> (popped_types, pushed_type)
_OP_STACK_SIG: Dict[int, Tuple[Tuple[str, ...], str]] = {
    OP_PUSH_CONST_NUM: ((), "num"),
    OP_PUSH_CONST_BOOL: ((), "bool"),
    OP_LOAD_SLOT_NUM: ((), "num"),
    OP_LOAD_SLOT_BOOL: ((), "bool"),
    OP_NEG: (("num",), "num"),
    OP_NOT: (("bool",), "bool"),
    OP_ADD: (("num", "num"), "num"),
    OP_SUB: (("num", "num"), "num"),
    OP_MUL: (("num", "num"), "num"),
    OP_LT: (("num", "num"), "bool"),
    OP_LE: (("num", "num"), "bool"),
    OP_GT: (("num", "num"), "bool"),
    OP_GE: (("num", "num"), "bool"),
    OP_EQ: (("num", "num"), "bool"),
    OP_NE: (("num", "num"), "bool"),
    OP_AND: (("bool", "bool"), "bool"),
    OP_OR: (("bool", "bool"), "bool"),
    OP_ABS: (("num",), "num"),
    OP_MIN: (("num", "num"), "num"),
    OP_MAX: (("num", "num"), "num"),
    OP_SDIV: (("num", "num"), "num"),
    OP_CLAMP: (("num", "num", "num"), "num"),
    OP_LOG1P_POS: (("num",), "num"),
    OP_INV1P: (("num",), "num"),
    OP_POW_POS: (("num", "num"), "num"),
    OP_ITE: (("bool", "num", "num"), "num"),
    OP_B2N: (("bool",), "num"),
}


class VMValidationError(ValueError):
    """Raised when bytecode fails static typing, bounds, or instruction budget validation."""


class VMBudgetExceededError(RuntimeError):
    """Raised when VM execution exceeds its configured instruction budget."""


@dataclass(frozen=True)
class DSLBytecodeProgram:
    hook_name: str
    canonical_source: str
    return_type: str  # "num" | "bool"
    slot_names: Tuple[str, ...]
    slot_types: Tuple[str, ...]
    ops: Tuple[int, ...]
    args: Tuple[int, ...]
    consts: Tuple[float, ...]
    max_stack_depth: int
    default_budget: int
    program_sha256: str
    # Pre-allocated ctypes buffers for zero-allocation C calls
    _c_ops: Any = None
    _c_args: Any = None
    _c_consts: Any = None

    @property
    def n_ops(self) -> int:
        return len(self.ops)


def validate_vm_program(
    ops: Sequence[int],
    args: Sequence[int],
    consts: Sequence[float],
    slot_types: Sequence[str],
    expected_return_type: str,
    max_instructions: int = MAX_VM_INSTRUCTIONS,
) -> int:
    """Statically verify stack typing, stack bounds, operand indices, and instruction budget.

    Returns exact maximum stack depth if valid; raises `VMValidationError` otherwise.
    """
    if len(ops) != len(args):
        raise VMValidationError("ops and args length mismatch")
    if len(ops) == 0:
        raise VMValidationError("Empty bytecode program")
    if len(ops) > max_instructions:
        raise VMValidationError(f"Program length {len(ops)} exceeds max_instructions {max_instructions}")

    type_stack: List[str] = []
    max_depth = 0
    for pc, (op, arg) in enumerate(zip(ops, args)):
        if op not in _OP_STACK_SIG:
            raise VMValidationError(f"Illegal opcode {op} at pc={pc}")
        if op in (OP_PUSH_CONST_NUM, OP_PUSH_CONST_BOOL):
            if arg < 0 or arg >= len(consts):
                raise VMValidationError(f"Constant index {arg} out of range at pc={pc}")
            if not math.isfinite(consts[arg]):
                raise VMValidationError(f"Non-finite constant at pc={pc}")
        elif op in (OP_LOAD_SLOT_NUM, OP_LOAD_SLOT_BOOL):
            if arg < 0 or arg >= len(slot_types):
                raise VMValidationError(f"Slot index {arg} out of range at pc={pc}")
            want_t = "num" if op == OP_LOAD_SLOT_NUM else "bool"
            if slot_types[arg] != want_t:
                raise VMValidationError(f"Slot {arg} type mismatch at pc={pc}: expected {want_t}, got {slot_types[arg]}")

        in_types, out_type = _OP_STACK_SIG[op]
        if len(type_stack) < len(in_types):
            raise VMValidationError(f"Stack underflow at pc={pc} (op={op})")
        if in_types:
            got = tuple(type_stack[-len(in_types):])
            if got != in_types:
                raise VMValidationError(f"Type mismatch at pc={pc} (op={op}): expected {in_types}, got {got}")
            del type_stack[-len(in_types):]
        type_stack.append(out_type)
        if len(type_stack) > MAX_VM_STACK:
            raise VMValidationError(f"Stack overflow > {MAX_VM_STACK} at pc={pc}")
        if len(type_stack) > max_depth:
            max_depth = len(type_stack)

    if len(type_stack) != 1:
        raise VMValidationError(f"Program must end with stack depth 1, got {len(type_stack)}")
    if type_stack[0] != expected_return_type:
        raise VMValidationError(f"Return type mismatch: expected {expected_return_type}, got {type_stack[0]}")
    return max_depth


def compile_ir_to_bytecode(
    compiled_expr: CompiledExpression,
    schema: HookSchema,
    *,
    slot_order: Optional[Sequence[str]] = None,
    instruction_budget: int = MAX_VM_INSTRUCTIONS,
) -> DSLBytecodeProgram:
    """Compile a verified `CompiledExpression` IR into a statically validated `DSLBytecodeProgram`."""
    s_names = tuple(slot_order) if slot_order is not None else tuple(sorted(schema.input_types.keys()))
    s_types = tuple(schema.input_types[k] for k in s_names)
    slot_map = {name: i for i, name in enumerate(s_names)}

    ops: List[int] = []
    args: List[int] = []
    consts: List[float] = []

    def _add_const(v: float) -> int:
        consts.append(float(v))
        return len(consts) - 1

    def _emit(node: ExprNode) -> None:
        if isinstance(node, ConstNum):
            idx = _add_const(node.value)
            ops.append(OP_PUSH_CONST_NUM)
            args.append(idx)
            return
        if isinstance(node, ConstBool):
            idx = _add_const(1.0 if node.value else 0.0)
            ops.append(OP_PUSH_CONST_BOOL)
            args.append(idx)
            return
        if isinstance(node, VarRef):
            idx = slot_map[node.name]
            ops.append(OP_LOAD_SLOT_BOOL if node.var_type == "bool" else OP_LOAD_SLOT_NUM)
            args.append(idx)
            return
        if isinstance(node, UnaryOp):
            _emit(node.arg)
            ops.append(OP_NEG if node.op == "neg" else OP_NOT)
            args.append(0)
            return
        if isinstance(node, BinOp):
            _emit(node.left)
            _emit(node.right)
            ops.append({"+": OP_ADD, "-": OP_SUB, "*": OP_MUL}[node.op])
            args.append(0)
            return
        if isinstance(node, CompareOp):
            _emit(node.left)
            _emit(node.right)
            ops.append({"<": OP_LT, "<=": OP_LE, ">": OP_GT, ">=": OP_GE, "==": OP_EQ, "!=": OP_NE}[node.op])
            args.append(0)
            return
        if isinstance(node, BoolOp):
            _emit(node.args[0])
            bop = OP_AND if node.op == "and" else OP_OR
            for a in node.args[1:]:
                _emit(a)
                ops.append(bop)
                args.append(0)
            return
        if isinstance(node, CallOp):
            for a in node.args:
                _emit(a)
            fmap = {
                "abs": OP_ABS,
                "min": OP_MIN,
                "max": OP_MAX,
                "sdiv": OP_SDIV,
                "clamp": OP_CLAMP,
                "log1p_pos": OP_LOG1P_POS,
                "inv1p": OP_INV1P,
                "pow_pos": OP_POW_POS,
                "ite": OP_ITE,
                "b2n": OP_B2N,
            }
            ops.append(fmap[node.func])
            args.append(0)
            return
        raise VMValidationError(f"Unsupported IR node: {node!r}")

    _emit(compiled_expr.root)
    max_depth = validate_vm_program(
        ops, args, consts, s_types, schema.return_type, max_instructions=instruction_budget
    )
    payload = {
        "hook": schema.hook_name,
        "ret": schema.return_type,
        "slots": list(s_names),
        "ops": ops,
        "args": args,
        "consts": [round(c, 12) for c in consts],
    }
    sha = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()

    c_ops = (ctypes.c_int32 * len(ops))(*ops)
    c_args = (ctypes.c_int32 * len(args))(*args)
    c_consts = (ctypes.c_double * max(1, len(consts)))(*(consts if consts else [0.0]))

    return DSLBytecodeProgram(
        hook_name=schema.hook_name,
        canonical_source=compiled_expr.canonical_source,
        return_type=schema.return_type,
        slot_names=s_names,
        slot_types=s_types,
        ops=tuple(ops),
        args=tuple(args),
        consts=tuple(consts),
        max_stack_depth=max_depth,
        default_budget=instruction_budget,
        program_sha256=sha,
        _c_ops=c_ops,
        _c_args=c_args,
        _c_consts=c_consts,
    )


def compile_dsl_to_vm(
    source: str,
    schema: HookSchema,
    *,
    slot_order: Optional[Sequence[str]] = None,
    instruction_budget: int = MAX_VM_INSTRUCTIONS,
) -> Tuple[CompiledExpression, DSLBytecodeProgram]:
    """Compile DSL string into BOTH reference interpreter (`CompiledExpression`) and VM bytecode."""
    ref = compile_dsl_expression(source, schema)
    prog = compile_ir_to_bytecode(ref, schema, slot_order=slot_order, instruction_budget=instruction_budget)
    return ref, prog


# ---------------------------------------------------------------------------
# Pure-Python Bounded Bytecode VM (Zero Native Dependencies)
# ---------------------------------------------------------------------------

def _py_safe_num(v: float) -> float:
    if not math.isfinite(v):
        return 0.0
    if v > MAX_ABS_RESULT:
        return MAX_ABS_RESULT
    if v < -MAX_ABS_RESULT:
        return -MAX_ABS_RESULT
    return v


def exec_vm_python(
    prog: DSLBytecodeProgram,
    slots: Sequence[float],
    *,
    instr_budget: Optional[int] = None,
) -> Any:
    """Execute `DSLBytecodeProgram` in pure Python with strict instruction-budget enforcement."""
    budget = prog.default_budget if instr_budget is None else instr_budget
    n_ops = len(prog.ops)
    if n_ops > budget:
        raise VMBudgetExceededError(f"Program requires {n_ops} ops > budget {budget}")

    ops = prog.ops
    args = prog.args
    consts = prog.consts
    st: List[float] = []
    append = st.append
    pop = st.pop

    for pc in range(n_ops):
        op = ops[pc]
        if op == OP_PUSH_CONST_NUM or op == OP_PUSH_CONST_BOOL:
            append(consts[args[pc]])
        elif op == OP_LOAD_SLOT_NUM:
            append(float(slots[args[pc]]))
        elif op == OP_LOAD_SLOT_BOOL:
            append(1.0 if slots[args[pc]] else 0.0)
        elif op == OP_NEG:
            st[-1] = -st[-1]
        elif op == OP_NOT:
            st[-1] = 1.0 if st[-1] == 0.0 else 0.0
        elif op == OP_ADD:
            b = pop(); st[-1] = _py_safe_num(st[-1] + b)
        elif op == OP_SUB:
            b = pop(); st[-1] = _py_safe_num(st[-1] - b)
        elif op == OP_MUL:
            b = pop(); st[-1] = _py_safe_num(st[-1] * b)
        elif op == OP_LT:
            b = pop(); st[-1] = 1.0 if st[-1] < b else 0.0
        elif op == OP_LE:
            b = pop(); st[-1] = 1.0 if st[-1] <= b else 0.0
        elif op == OP_GT:
            b = pop(); st[-1] = 1.0 if st[-1] > b else 0.0
        elif op == OP_GE:
            b = pop(); st[-1] = 1.0 if st[-1] >= b else 0.0
        elif op == OP_EQ:
            b = pop(); st[-1] = 1.0 if st[-1] == b else 0.0
        elif op == OP_NE:
            b = pop(); st[-1] = 1.0 if st[-1] != b else 0.0
        elif op == OP_AND:
            b = pop(); st[-1] = 1.0 if (st[-1] != 0.0 and b != 0.0) else 0.0
        elif op == OP_OR:
            b = pop(); st[-1] = 1.0 if (st[-1] != 0.0 or b != 0.0) else 0.0
        elif op == OP_ABS:
            st[-1] = abs(st[-1])
        elif op == OP_MIN:
            b = pop()
            if b < st[-1]:
                st[-1] = b
        elif op == OP_MAX:
            b = pop()
            if b > st[-1]:
                st[-1] = b
        elif op == OP_SDIV:
            b = pop()
            st[-1] = 0.0 if abs(b) < 1e-9 else _py_safe_num(st[-1] / b)
        elif op == OP_CLAMP:
            hi = pop(); lo = pop(); x = st[-1]
            if lo > hi:
                lo, hi = hi, lo
            st[-1] = lo if x < lo else (hi if x > hi else x)
        elif op == OP_LOG1P_POS:
            x = st[-1]
            st[-1] = math.log1p(x) if x > 0.0 else 0.0
        elif op == OP_INV1P:
            x = st[-1]
            st[-1] = (1.0 / (1.0 + x)) if x > 0.0 else 1.0
        elif op == OP_POW_POS:
            p = pop(); x = st[-1]
            base = x if x > 1e-4 else 1e-4
            ex = -4.0 if p < -4.0 else (4.0 if p > 4.0 else p)
            st[-1] = _py_safe_num(math.pow(base, ex))
        elif op == OP_ITE:
            ev = pop(); tv = pop(); cond = st[-1]
            st[-1] = tv if cond != 0.0 else ev
        elif op == OP_B2N:
            st[-1] = 1.0 if st[-1] != 0.0 else 0.0
        else:
            raise VMValidationError(f"Bad opcode {op}")

    res = st[0]
    return bool(res != 0.0) if prog.return_type == "bool" else float(res)


# ---------------------------------------------------------------------------
# Native C Bounded Bytecode VM Loader & Wrapper
# ---------------------------------------------------------------------------

_C_LIB_CACHE: Optional[ctypes.CDLL] = None
_C_DLL_PATH_CACHE: Optional[Path] = None


def build_or_load_c_vm(dll_dir: Optional[Path] = None) -> ctypes.CDLL:
    """Compile `s19_dsl_vm.c` once via `gcc -O3 -shared` if needed and return configured CDLL."""
    global _C_LIB_CACHE, _C_DLL_PATH_CACHE
    if _C_LIB_CACHE is not None:
        return _C_LIB_CACHE

    c_src = Path(__file__).resolve().parent / "s19_dsl_vm.c"
    assert c_src.exists(), f"Missing C VM source: {c_src}"

    candidates: List[Path] = []
    if dll_dir is not None:
        candidates.append(dll_dir / "s19_dsl_vm.dll")
    candidates.append(c_src.parent / "s19_dsl_vm.dll")
    # Fallback temp directory if repo is read-only inside sandbox
    import tempfile
    candidates.append(Path(tempfile.gettempdir()) / "prometheus_s19_dsl_vm.dll")

    dll_path: Optional[Path] = None
    for cand in candidates:
        if cand.exists() and cand.stat().st_mtime >= c_src.stat().st_mtime:
            dll_path = cand
            break

    if dll_path is None:
        last_err: Optional[Exception] = None
        for cand in candidates:
            try:
                cand.parent.mkdir(parents=True, exist_ok=True)
                cmd = ["gcc", "-O3", "-shared", "-fPIC", str(c_src), "-o", str(cand), "-lm"]
                proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
                if proc.returncode == 0 and cand.exists():
                    dll_path = cand
                    break
                last_err = RuntimeError(f"gcc failed for {cand}: {proc.stderr}")
            except Exception as exc:
                last_err = exc
        if dll_path is None:
            raise RuntimeError(f"Could not compile s19_dsl_vm.c: {last_err}")

    lib = ctypes.CDLL(str(dll_path))
    i32_p = ctypes.POINTER(ctypes.c_int32)
    f64_p = ctypes.POINTER(ctypes.c_double)

    lib.vm_eval_single.argtypes = [
        i32_p, i32_p, ctypes.c_int32,
        f64_p, ctypes.c_int32,
        f64_p, ctypes.c_int32,
        ctypes.c_int32, i32_p,
    ]
    lib.vm_eval_single.restype = ctypes.c_double

    lib.vm_eval_batch.argtypes = [
        i32_p, i32_p, ctypes.c_int32,
        f64_p, ctypes.c_int32,
        f64_p, ctypes.c_int32, ctypes.c_int32,
        ctypes.c_int32, f64_p,
    ]
    lib.vm_eval_batch.restype = ctypes.c_int32

    lib.sat_ab_vm_run.argtypes = [
        ctypes.c_int32, ctypes.c_int32,
        i32_p, i32_p, i32_p, i32_p,
        ctypes.c_int32, ctypes.c_uint64, ctypes.c_double,
        ctypes.c_int32, i32_p, i32_p, ctypes.c_int32, f64_p, ctypes.c_int32, ctypes.c_int32,
        ctypes.c_int32, i32_p, i32_p, ctypes.c_int32, f64_p, ctypes.c_int32, ctypes.c_int32,
        i32_p, i32_p, i32_p,
    ]
    lib.sat_ab_vm_run.restype = ctypes.c_int32

    _C_LIB_CACHE = lib
    _C_DLL_PATH_CACHE = dll_path
    return lib


def exec_vm_c(
    prog: DSLBytecodeProgram,
    slots: Sequence[float],
    *,
    instr_budget: Optional[int] = None,
) -> Any:
    """Execute `DSLBytecodeProgram` on native C bounded VM."""
    lib = build_or_load_c_vm()
    budget = prog.default_budget if instr_budget is None else instr_budget
    n_slots = len(slots)
    c_slots = (ctypes.c_double * max(1, n_slots))(*(float(x) for x in slots) if n_slots else [0.0])
    err = ctypes.c_int32(0)
    val = lib.vm_eval_single(
        prog._c_ops, prog._c_args, prog.n_ops,
        prog._c_consts, len(prog.consts),
        c_slots, n_slots,
        budget, ctypes.byref(err),
    )
    if err.value == VM_ERR_BUDGET:
        raise VMBudgetExceededError(f"C VM budget exceeded ({prog.n_ops} > {budget})")
    if err.value != VM_OK:
        raise VMValidationError(f"C VM runtime error code {err.value}")
    return bool(val != 0.0) if prog.return_type == "bool" else float(val)


def exec_vm_batch_c(
    prog: DSLBytecodeProgram,
    slot_rows: Sequence[Sequence[float]],
    *,
    instr_budget: Optional[int] = None,
) -> List[Any]:
    """Evaluate a batch of slot vectors in ONE native C VM call."""
    if not slot_rows:
        return []
    lib = build_or_load_c_vm()
    budget = prog.default_budget if instr_budget is None else instr_budget
    n_rows = len(slot_rows)
    n_slots = len(slot_rows[0])
    flat = [float(x) for row in slot_rows for x in row]
    c_mat = (ctypes.c_double * len(flat))(*flat)
    c_out = (ctypes.c_double * n_rows)()
    err = lib.vm_eval_batch(
        prog._c_ops, prog._c_args, prog.n_ops,
        prog._c_consts, len(prog.consts),
        c_mat, n_rows, n_slots,
        budget, c_out,
    )
    if err == VM_ERR_BUDGET:
        raise VMBudgetExceededError(f"C VM batch budget exceeded ({prog.n_ops} > {budget})")
    if err != VM_OK:
        raise VMValidationError(f"C VM batch error code {err}")
    if prog.return_type == "bool":
        return [bool(c_out[i] != 0.0) for i in range(n_rows)]
    return [float(c_out[i]) for i in range(n_rows)]


# ---------------------------------------------------------------------------
# Reversible Knowledge Activation Controller
# ---------------------------------------------------------------------------

class ReversibleVMHookController:
    """Reversible activation/deactivation wrapper for compiled VM hook programs."""

    def __init__(self, programs: Mapping[str, DSLBytecodeProgram]) -> None:
        self._programs: Dict[str, DSLBytecodeProgram] = dict(programs)
        self._active: Dict[str, bool] = {k: True for k in programs}
        self._history: List[Tuple[str, bool, str]] = []

    def deactivate(self, hook_name: str, reason: str = "ablation_or_unlearning") -> None:
        if hook_name in self._active:
            self._active[hook_name] = False
            self._history.append((hook_name, False, reason))

    def activate(self, hook_name: str, reason: str = "recovery") -> None:
        if hook_name in self._active:
            self._active[hook_name] = True
            self._history.append((hook_name, True, reason))

    def is_active(self, hook_name: str) -> bool:
        return bool(self._active.get(hook_name, False))

    def active_program(self, hook_name: str) -> Optional[DSLBytecodeProgram]:
        return self._programs[hook_name] if self._active.get(hook_name, False) else None

    @property
    def audit_log(self) -> List[Tuple[str, bool, str]]:
        return list(self._history)


# ---------------------------------------------------------------------------
# Native C End-to-End SAT + VM Runner (Verifying Real Search Throughput)
# ---------------------------------------------------------------------------

SAT_VM_TIE_SLOTS = ("break_cnt", "make_cnt", "flip_age", "flip_count", "unsat_count", "stag_steps", "step")
SAT_VM_NOISE_SLOTS = ("unsat_count", "stag_steps", "min_break", "step", "best_unsat")


def _pack_sat_instance(inst: SATInstance) -> Tuple[Any, Any, Any, Any]:
    n_vars = inst.n_vars
    n_clauses = len(inst.clauses)
    flat_lits: List[int] = []
    occ_by_v: List[List[Tuple[int, int]]] = [[] for _ in range(n_vars + 1)]
    for ci, cl in enumerate(inst.clauses):
        for lit in cl:
            flat_lits.append(int(lit))
            v = abs(int(lit))
            occ_by_v[v].append((ci, 1 if lit > 0 else -1))
    offsets = [0] * (n_vars + 2)
    occ_cl: List[int] = []
    occ_sgn: List[int] = []
    for v in range(1, n_vars + 1):
        offsets[v] = len(occ_cl)
        for ci, sgn in occ_by_v[v]:
            occ_cl.append(ci)
            occ_sgn.append(sgn)
    offsets[n_vars + 1] = len(occ_cl)
    return (
        (ctypes.c_int32 * len(flat_lits))(*flat_lits),
        (ctypes.c_int32 * len(offsets))(*offsets),
        (ctypes.c_int32 * max(1, len(occ_cl)))(*(occ_cl if occ_cl else [0])),
        (ctypes.c_int32 * max(1, len(occ_sgn)))(*(occ_sgn if occ_sgn else [0])),
    )


def run_sat_ab_c_vm(
    inst: SATInstance,
    *,
    max_flips: int = 12000,
    seed: int = 0,
    base_noise: float = 0.35,
    tie_prog: Optional[DSLBytecodeProgram] = None,
    noise_prog: Optional[DSLBytecodeProgram] = None,
) -> Tuple[bool, int, int, float]:
    """Run native C FROZEN_AB WalkSAT invoking compiled VM programs directly (exact witness verified!)."""
    lib = build_or_load_c_vm()
    c_lits, c_off, c_ocl, c_osgn = _pack_sat_instance(inst)
    dummy_i = (ctypes.c_int32 * 1)(0)
    dummy_d = (ctypes.c_double * 1)(0.0)
    assign_out = (ctypes.c_int32 * (inst.n_vars + 1))()
    flips_out = ctypes.c_int32(0)
    vm_calls_out = ctypes.c_int32(0)

    t0 = time.perf_counter()
    ret = lib.sat_ab_vm_run(
        inst.n_vars,
        len(inst.clauses),
        c_lits, c_off, c_ocl, c_osgn,
        max_flips,
        ctypes.c_uint64((seed + 1) * 0x9E3779B97F4A7C15 & ((1 << 64) - 1)),
        float(base_noise),
        1 if tie_prog is not None else 0,
        tie_prog._c_ops if tie_prog is not None else dummy_i,
        tie_prog._c_args if tie_prog is not None else dummy_i,
        tie_prog.n_ops if tie_prog is not None else 0,
        tie_prog._c_consts if tie_prog is not None else dummy_d,
        len(tie_prog.consts) if tie_prog is not None else 0,
        tie_prog.default_budget if tie_prog is not None else 0,
        1 if noise_prog is not None else 0,
        noise_prog._c_ops if noise_prog is not None else dummy_i,
        noise_prog._c_args if noise_prog is not None else dummy_i,
        noise_prog.n_ops if noise_prog is not None else 0,
        noise_prog._c_consts if noise_prog is not None else dummy_d,
        len(noise_prog.consts) if noise_prog is not None else 0,
        noise_prog.default_budget if noise_prog is not None else 0,
        assign_out,
        ctypes.byref(flips_out),
        ctypes.byref(vm_calls_out),
    )
    elapsed = time.perf_counter() - t0
    solved = False
    if ret == 1:
        assign_py = [0] + [int(assign_out[v]) for v in range(1, inst.n_vars + 1)]
        solved = verify_sat_assignment(inst, assign_py)
        assert solved, "CRITICAL: Native C VM returned unverified SAT assignment!"
    return solved, int(flips_out.value), int(vm_calls_out.value), elapsed


# ---------------------------------------------------------------------------
# P1 Comprehensive Differential, Adversarial & End-to-End Benchmark Runner
# ---------------------------------------------------------------------------

def run_s19_p1_vm_benchmark(out_path: Path) -> Dict[str, Any]:
    import random
    from comp_sprint17_composition.s17_modular_solver import HOOK_SCHEMAS, ResidualHookBundle, run_modular_sat_solver
    from comp_sprint18_plasticity.s18_rcpsp_domain import RCPSP_HOOK_SCHEMAS, RCPSPHookBundle, run_modular_rcpsp_solver
    from comp_sprint19_translation.s19_benchmarks import build_s19_rcpsp_suites, build_s19_sat_suites

    t0 = time.perf_counter()
    build_or_load_c_vm()

    # 1. Differential parity across SAT & RCPSP expressions (Interpreter vs Python VM vs C VM)
    sat_tie_schema = HOOK_SCHEMAS["tie_break"]
    sat_noise_schema = HOOK_SCHEMAS["exploration_schedule"]
    rc_swap_schema = RCPSP_HOOK_SCHEMAS["rcpsp_swap_bias"]
    rc_rst_schema = RCPSP_HOOK_SCHEMAS["rcpsp_restart_policy"]

    test_cases: List[Tuple[HookSchema, str, Sequence[str]]] = [
        (sat_tie_schema, "flip_age", SAT_VM_TIE_SLOTS),
        (sat_tie_schema, "log1p_pos(flip_age) - 0.5 * flip_count + sdiv(make_cnt, break_cnt + 1.0)", SAT_VM_TIE_SLOTS),
        (sat_tie_schema, "ite(stag_steps >= 25.0, pow_pos(flip_age + 1.0, 0.5) - inv1p(make_cnt), clamp(flip_age - flip_count, -50.0, 50.0))", SAT_VM_TIE_SLOTS),
        (sat_tie_schema, "abs(make_cnt - break_cnt) + min(flip_age, 100.0) - max(0.0, flip_count - 5.0) + b2n(not (break_cnt == 0.0))", SAT_VM_TIE_SLOTS),
        (sat_noise_schema, "clamp(0.30 + 0.002 * stag_steps - 0.05 * inv1p(unsat_count), 0.05, 0.70)", SAT_VM_NOISE_SLOTS),
        (rc_swap_schema, "log1p_pos(swap_age) - 0.5 * swap_count + (v_bottleneck - u_bottleneck)", tuple(sorted(rc_swap_schema.input_types.keys()))),
        (rc_rst_schema, "(iters_since_restart >= 30.0) and (stag_iters > 10.0) or (not (stag_iters <= 40.0))", tuple(sorted(rc_rst_schema.input_types.keys()))),
    ]

    rng = random.Random(20261204)
    n_diff_checks = 0
    max_abs_err_py = 0.0
    max_abs_err_c = 0.0
    for schema, expr, sorder in test_cases:
        ref, prog = compile_dsl_to_vm(expr, schema, slot_order=sorder)
        rows: List[List[float]] = []
        ref_vals: List[Any] = []
        for _ in range(250):
            env: Dict[str, Any] = {}
            row: List[float] = []
            for k in sorder:
                if schema.input_types[k] == "bool":
                    v = rng.choice([True, False])
                    env[k] = v
                    row.append(1.0 if v else 0.0)
                else:
                    v = rng.choice([0.0, -5.0, 1e-10, 1e5, rng.uniform(-20.0, 200.0)])
                    env[k] = v
                    row.append(float(v))
            rows.append(row)
            r_val = ref.evaluate(env)
            p_val = exec_vm_python(prog, row)
            c_val = exec_vm_c(prog, row)
            if schema.return_type == "bool":
                assert bool(r_val) == bool(p_val) == bool(c_val), f"Bool mismatch on {expr}: {r_val}, {p_val}, {c_val}"
            else:
                ep = abs(float(r_val) - float(p_val))
                ec = abs(float(r_val) - float(c_val))
                max_abs_err_py = max(max_abs_err_py, ep)
                max_abs_err_c = max(max_abs_err_c, ec)
                assert ep < 1e-9 and ec < 1e-9, f"Float mismatch on {expr}: ref={r_val} py={p_val} c={c_val}"
            ref_vals.append(r_val)
            n_diff_checks += 1
        batch_vals = exec_vm_batch_c(prog, rows)
        for rv, bv in zip(ref_vals, batch_vals):
            if schema.return_type == "bool":
                assert bool(rv) == bool(bv)
            else:
                assert abs(float(rv) - float(bv)) < 1e-9

    # 2. Isolated micro-benchmark (10,000 evaluations of complex tie_break expression)
    bench_expr = "log1p_pos(flip_age) - 0.5 * flip_count + sdiv(make_cnt, break_cnt + 1.0)"
    ref_b, prog_b = compile_dsl_to_vm(bench_expr, sat_tie_schema, slot_order=SAT_VM_TIE_SLOTS)
    sample_rows = [[float(i % 5), float((i * 3) % 7), float(i % 100), float(i % 20), 15.0, 12.0, 1.0] for i in range(10000)]
    sample_envs = [dict(zip(SAT_VM_TIE_SLOTS, r)) for r in sample_rows]
    # Also slot-ordered for S17 slot_eval
    ref_slot_rows = [[e[k] for k in ref_b.used_vars] for e in sample_envs]

    t_s = time.perf_counter()
    for sr in ref_slot_rows:
        ref_b.evaluate_slots(sr)
    t_interp_slot = time.perf_counter() - t_s

    t_s = time.perf_counter()
    for r in sample_rows:
        exec_vm_python(prog_b, r)
    t_py_vm = time.perf_counter() - t_s

    t_s = time.perf_counter()
    for r in sample_rows:
        exec_vm_c(prog_b, r)
    t_c_single = time.perf_counter() - t_s

    t_s = time.perf_counter()
    exec_vm_batch_c(prog_b, sample_rows)
    t_c_batch = time.perf_counter() - t_s

    # 3. End-to-End SAT Throughput Comparison (Python Interpreter vs Native C VM Kernel!)
    s19_sat, _ = build_s19_sat_suites()
    sat_sub = s19_sat["S19_SAT_DEV"][:12]
    _, tie_noop_prog = compile_dsl_to_vm("flip_age", sat_tie_schema, slot_order=SAT_VM_TIE_SLOTS)
    _, tie_active_prog = compile_dsl_to_vm("log1p_pos(flip_age) - 0.5 * flip_count", sat_tie_schema, slot_order=SAT_VM_TIE_SLOTS)
    _, noise_active_prog = compile_dsl_to_vm("clamp(0.001 * stag_steps, -0.10, 0.15)", sat_noise_schema, slot_order=SAT_VM_NOISE_SLOTS)

    # 3a. Python S17 Modular Solver (Reference Interpreter)
    py_base_flips, py_base_sec = 0, 0.0
    py_act_flips, py_act_sec = 0, 0.0
    b_act_py = ResidualHookBundle.from_dsl_expressions({"tie_break": "log1p_pos(flip_age) - 0.5 * flip_count"})
    for inst in sat_sub:
        ts = time.perf_counter()
        _, m0 = run_modular_sat_solver(inst, hooks=None, max_flips=4000, wall_limit_sec=None, seed=0)
        py_base_sec += time.perf_counter() - ts
        py_base_flips += m0["flips_used"]

        ts = time.perf_counter()
        _, m1 = run_modular_sat_solver(inst, hooks=b_act_py, max_flips=4000, wall_limit_sec=None, seed=0)
        py_act_sec += time.perf_counter() - ts
        py_act_flips += m1["flips_used"]

    # 3b. Native C SAT + Compiled VM Kernel (BASE vs NOOP_VM vs ACTIVE_VM + reversible deactivation check!)
    c_stats: Dict[str, Dict[str, Any]] = {}
    ctrl = ReversibleVMHookController({"tie_break": tie_active_prog, "noise_schedule": noise_active_prog})
    ctrl.deactivate("tie_break", "verify_reversible_zero_overhead")
    ctrl.deactivate("noise_schedule", "verify_reversible_zero_overhead")

    for label, tp, np_ in (
        ("C_BASE_FROZEN", None, None),
        ("C_DEACTIVATED_REVERSIBLE", ctrl.active_program("tie_break"), ctrl.active_program("noise_schedule")),
        ("C_NOOP_VM", tie_noop_prog, None),
        ("C_ACTIVE_TIE_VM", tie_active_prog, None),
        ("C_ACTIVE_TIE_AND_NOISE_VM", tie_active_prog, noise_active_prog),
    ):
        tot_flips, tot_calls, tot_sec, solved_n = 0, 0, 0.0, 0
        per_inst_flips: List[int] = []
        for inst in sat_sub:
            for sd in (0, 1, 2):
                sol, fl, vc, el = run_sat_ab_c_vm(inst, max_flips=20000, seed=sd, tie_prog=tp, noise_prog=np_)
                solved_n += int(sol)
                tot_flips += fl
                tot_calls += vc
                tot_sec += el
                per_inst_flips.append(fl)
        c_stats[label] = {
            "total_flips": tot_flips,
            "vm_calls": tot_calls,
            "elapsed_sec": round(tot_sec, 5),
            "flips_per_sec": round(tot_flips / max(1e-9, tot_sec), 1),
            "solve_rate": round(solved_n / (len(sat_sub) * 3), 4),
            "per_run_flips_sig": hashlib.sha256(str(per_inst_flips).encode()).hexdigest()[:16],
        }

    # Verify bit-for-bit identical search trajectory when VM hooks are deactivated!
    reversible_sat_identical = (
        c_stats["C_BASE_FROZEN"]["per_run_flips_sig"] == c_stats["C_DEACTIVATED_REVERSIBLE"]["per_run_flips_sig"]
        and c_stats["C_DEACTIVATED_REVERSIBLE"]["vm_calls"] == 0
    )
    assert reversible_sat_identical, "Reversible VM deactivation failed bit-for-bit check!"

    # 4. End-to-End RCPSP Throughput Comparison (Interpreter vs Compiled C VM batch/single)
    s19_rc, _ = build_s19_rcpsp_suites()
    rc_sub = s19_rc["S19_RCPSP_DEV"][:8]
    t_s = time.perf_counter()
    rc_iters_base = 0
    for inst in rc_sub:
        _, _, m = run_modular_rcpsp_solver(inst, hooks=None, max_iters=60, wall_limit_sec=None, seed=0)
        rc_iters_base += m.get("iters", m.get("iters_used", 60))
    t_rc_base = time.perf_counter() - t_s

    b_rc_interp = RCPSPHookBundle.from_dsl_expressions({"rcpsp_perturbation_rate": "0.30", "rcpsp_swap_bias": "log1p_pos(swap_age) - 0.5 * swap_count"})
    t_s = time.perf_counter()
    rc_iters_interp = 0
    for inst in rc_sub:
        _, _, m = run_modular_rcpsp_solver(inst, hooks=b_rc_interp, max_iters=60, wall_limit_sec=None, seed=0)
        rc_iters_interp += m.get("iters", m.get("iters_used", 60))
    t_rc_interp = time.perf_counter() - t_s

    py_base_fps = py_base_flips / max(1e-9, py_base_sec)
    py_act_fps = py_act_flips / max(1e-9, py_act_sec)
    c_base_fps = c_stats["C_BASE_FROZEN"]["flips_per_sec"]
    c_noop_fps = c_stats["C_NOOP_VM"]["flips_per_sec"]
    c_act_fps = c_stats["C_ACTIVE_TIE_VM"]["flips_per_sec"]

    res = {
        "stage": "SPRINT19_P1_BOUNDED_COMPILED_DSL_VM",
        "paid_llm_spend_usd": 0.0,
        "c_dll_path": str(_C_DLL_PATH_CACHE),
        "differential_verification": {
            "total_random_checks": n_diff_checks,
            "max_abs_err_python_vm_vs_interpreter": max_abs_err_py,
            "max_abs_err_c_vm_vs_interpreter": max_abs_err_c,
            "all_exact_parity": True,
            "reversible_sat_deactivation_bit_identical": reversible_sat_identical,
        },
        "isolated_microbench_10k_evals": {
            "s17_interpreter_slots_ns_per_eval": round(1e9 * t_interp_slot / 10000.0, 1),
            "python_flat_vm_ns_per_eval": round(1e9 * t_py_vm / 10000.0, 1),
            "c_vm_single_ffi_ns_per_eval": round(1e9 * t_c_single / 10000.0, 1),
            "c_vm_batch_ns_per_eval": round(1e9 * t_c_batch / 10000.0, 1),
            "batch_speedup_vs_interpreter": round(t_interp_slot / max(1e-9, t_c_batch), 2),
        },
        "end_to_end_sat_throughput": {
            "python_interpreter_base_flips_per_sec": round(py_base_fps, 1),
            "python_interpreter_active_hook_flips_per_sec": round(py_act_fps, 1),
            "python_interpreter_modular_ratio": round(py_act_fps / max(1e-9, py_base_fps), 4),
            "c_vm_results": c_stats,
            "c_vm_noop_modular_ratio": round(c_noop_fps / max(1e-9, c_base_fps), 4),
            "c_vm_active_tie_modular_ratio": round(c_act_fps / max(1e-9, c_base_fps), 4),
            "c_vm_active_speedup_vs_python_active": round(c_act_fps / max(1e-9, py_act_fps), 2),
        },
        "end_to_end_rcpsp_throughput": {
            "rcpsp_base_iters_per_sec": round(rc_iters_base / max(1e-9, t_rc_base), 1),
            "rcpsp_hook_iters_per_sec": round(rc_iters_interp / max(1e-9, t_rc_interp), 1),
            "rcpsp_modular_ratio": round((rc_iters_interp / max(1e-9, t_rc_interp)) / max(1e-9, rc_iters_base / max(1e-9, t_rc_base)), 4),
        },
        "elapsed_wall_sec": round(time.perf_counter() - t0, 3),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("comp_sprint19_translation/receipts/S19_P1_VM_BENCHMARK_RECEIPT.json"))
    args = ap.parse_args()
    r = run_s19_p1_vm_benchmark(args.out)
    print(json.dumps(r, indent=2))
