"""Sprint 17 P0/P1 — Verifier-Owned Restricted Typed Expression DSL (Zero `exec()` / Zero `eval()`).

Every residual hook artifact in Sprint 17 is represented as a statically typed, bounded-size
expression string parsed into a verifier-owned immutable IR (`ExprNode`), validated against the
target hook's typed `HookSchema`, content-hashed (`expr_sha256`), and compiled purely from
verifier-owned closures (NO `exec`, NO `eval`, NO arbitrary Python bytecode).

Supported types:
  - `num`  (int or float, promoted to finite float during evaluation)
  - `bool` (strictly boolean comparison / logical results)

Supported syntax (parsed via `ast.parse(..., mode='eval')` solely as a tokenizer/syntax frontend):
  - Literals: int, float, bool (`True`, `False`)
  - Variables: strictly those declared in the hook's `HookSchema`
  - Unary ops: `-x` (`num -> num`), `not b` (`bool -> bool`)
  - Binary numeric ops: `+`, `-`, `*` (`num, num -> num`)
  - Comparisons: `<`, `<=`, `>`, `>=`, `==`, `!=` (`num, num -> bool`; no chained ambiguity)
  - Boolean ops: `and`, `or` (`bool, bool -> bool`)
  - Pure bounded functions:
      - `abs(x)`                 : `num -> num`
      - `min(a, b)`              : `num, num -> num`
      - `max(a, b)`              : `num, num -> num`
      - `sdiv(a, b)`             : `num, num -> num` (protected division, returns 0.0 if |b| < 1e-9)
      - `clamp(x, lo, hi)`       : `num, num, num -> num`
      - `log1p_pos(x)`           : `num -> num` (`log(1 + max(0, x))`)
      - `inv1p(x)`               : `num -> num` (`1 / (1 + max(0, x))`)
      - `pow_pos(x, p)`          : `num, num -> num` (`max(1e-4, x) ** clamp(p, -4.0, 4.0)`)
      - `ite(cond, a, b)`        : `bool, num, num -> num`
      - `b2n(cond)`              : `bool -> num` (`1.0 if cond else 0.0`)
"""
from __future__ import annotations

import ast
import hashlib
import math
from dataclasses import dataclass
from typing import Any, Callable, Dict, Mapping, Optional, Sequence, Tuple, Union

MAX_AST_DEPTH = 8
MAX_AST_NODES = 40
MAX_ABS_RESULT = 1e6

ExprType = str  # "num" | "bool"


class DSLValidationError(ValueError):
    """Raised when an expression violates syntax, typing, variable scope, or size bounds."""


@dataclass(frozen=True)
class HookSchema:
    hook_name: str
    input_types: Mapping[str, ExprType]
    return_type: ExprType
    output_bounds: Tuple[float, float]  # Used for numeric hooks; (0.0, 1.0) for bool hooks
    description: str

    def canonical_dict(self) -> Dict[str, Any]:
        return {
            "hook_name": self.hook_name,
            "input_types": {k: self.input_types[k] for k in sorted(self.input_types)},
            "return_type": self.return_type,
            "output_bounds": list(self.output_bounds),
        }


# ---------------------------------------------------------------------------
# Immutable Verifier-Owned Expression IR
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ConstNum:
    value: float


@dataclass(frozen=True)
class ConstBool:
    value: bool


@dataclass(frozen=True)
class VarRef:
    name: str
    var_type: ExprType


@dataclass(frozen=True)
class UnaryOp:
    op: str  # "neg" | "not"
    arg: "ExprNode"


@dataclass(frozen=True)
class BinOp:
    op: str  # "+" | "-" | "*"
    left: "ExprNode"
    right: "ExprNode"


@dataclass(frozen=True)
class CompareOp:
    op: str  # "<" | "<=" | ">" | ">=" | "==" | "!="
    left: "ExprNode"
    right: "ExprNode"


@dataclass(frozen=True)
class BoolOp:
    op: str  # "and" | "or"
    args: Tuple["ExprNode", ...]


@dataclass(frozen=True)
class CallOp:
    func: str
    args: Tuple["ExprNode", ...]


ExprNode = Union[ConstNum, ConstBool, VarRef, UnaryOp, BinOp, CompareOp, BoolOp, CallOp]


@dataclass(frozen=True)
class CompiledExpression:
    source: str
    canonical_source: str
    hook_name: str
    return_type: ExprType
    expr_sha256: str
    ast_nodes: int
    ast_depth: int
    used_vars: Tuple[str, ...]
    root: ExprNode
    _eval_fn: Callable[[Mapping[str, Any]], Any]
    _slot_eval_fn: Callable[[Sequence[Any]], Any]

    def evaluate(self, env: Mapping[str, Any]) -> Any:
        return self._eval_fn(env)

    def evaluate_slots(self, slots: Sequence[Any]) -> Any:
        return self._slot_eval_fn(slots)


# ---------------------------------------------------------------------------
# Safe Numeric Helpers
# ---------------------------------------------------------------------------

def _safe_num(val: float) -> float:
    if not math.isfinite(val):
        return 0.0
    if val > MAX_ABS_RESULT:
        return MAX_ABS_RESULT
    if val < -MAX_ABS_RESULT:
        return -MAX_ABS_RESULT
    return val


def _sdiv(a: float, b: float) -> float:
    if abs(b) < 1e-9:
        return 0.0
    return _safe_num(a / b)


def _clamp(x: float, lo: float, hi: float) -> float:
    if lo > hi:
        lo, hi = hi, lo
    if x < lo:
        return lo
    if x > hi:
        return hi
    return x


def _log1p_pos(x: float) -> float:
    return math.log1p(x) if x > 0.0 else 0.0


def _inv1p(x: float) -> float:
    return 1.0 / (1.0 + x) if x > 0.0 else 1.0


def _pow_pos(x: float, p: float) -> float:
    base = x if x > 1e-4 else 1e-4
    exp = _clamp(p, -4.0, 4.0)
    try:
        return _safe_num(math.pow(base, exp))
    except (OverflowError, ValueError):
        return 0.0


_FUNC_SIGS: Dict[str, Tuple[Tuple[ExprType, ...], ExprType]] = {
    "abs": (("num",), "num"),
    "min": (("num", "num"), "num"),
    "max": (("num", "num"), "num"),
    "sdiv": (("num", "num"), "num"),
    "clamp": (("num", "num", "num"), "num"),
    "log1p_pos": (("num",), "num"),
    "inv1p": (("num",), "num"),
    "pow_pos": (("num", "num"), "num"),
    "ite": (("bool", "num", "num"), "num"),
    "b2n": (("bool",), "num"),
}


# ---------------------------------------------------------------------------
# Parser, Static Type Checker & Canonical Serializer
# ---------------------------------------------------------------------------

def _parse_and_typecheck(
    node: ast.AST,
    input_types: Mapping[str, ExprType],
    depth: int,
    counter: list[int],
    used: set[str],
) -> Tuple[ExprNode, ExprType, int]:
    counter[0] += 1
    if counter[0] > MAX_AST_NODES:
        raise DSLValidationError(f"AST node count exceeds max ({MAX_AST_NODES})")
    if depth > MAX_AST_DEPTH:
        raise DSLValidationError(f"AST depth exceeds max ({MAX_AST_DEPTH})")

    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool):
            return ConstBool(bool(node.value)), "bool", depth
        if isinstance(node.value, (int, float)):
            fv = float(node.value)
            if not math.isfinite(fv) or abs(fv) > MAX_ABS_RESULT:
                raise DSLValidationError(f"Constant out of finite bounds: {node.value!r}")
            return ConstNum(fv), "num", depth
        raise DSLValidationError(f"Unsupported constant type: {type(node.value).__name__}")

    if isinstance(node, ast.Name):
        if node.id.startswith("__") or node.id not in input_types:
            raise DSLValidationError(f"Forbidden or undeclared variable: {node.id!r}")
        used.add(node.id)
        vt = input_types[node.id]
        return VarRef(node.id, vt), vt, depth

    if isinstance(node, ast.UnaryOp):
        arg, at, d_max = _parse_and_typecheck(node.operand, input_types, depth + 1, counter, used)
        if isinstance(node.op, ast.USub):
            if at != "num":
                raise DSLValidationError("Unary '-' requires numeric operand")
            if isinstance(arg, ConstNum):
                return ConstNum(-arg.value), "num", depth
            return UnaryOp("neg", arg), "num", d_max
        if isinstance(node.op, ast.UAdd):
            if at != "num":
                raise DSLValidationError("Unary '+' requires numeric operand")
            return arg, "num", d_max
        if isinstance(node.op, ast.Not):
            if at != "bool":
                raise DSLValidationError("'not' requires boolean operand")
            return UnaryOp("not", arg), "bool", d_max
        raise DSLValidationError(f"Unsupported unary operator: {type(node.op).__name__}")

    if isinstance(node, ast.BinOp):
        op_map = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*"}
        op_sym = op_map.get(type(node.op))
        if op_sym is None:
            raise DSLValidationError(
                f"Unsupported binary operator {type(node.op).__name__}; use +, -, *, or sdiv(a, b)"
            )
        l_ir, lt, dl = _parse_and_typecheck(node.left, input_types, depth + 1, counter, used)
        r_ir, rt, dr = _parse_and_typecheck(node.right, input_types, depth + 1, counter, used)
        if lt != "num" or rt != "num":
            raise DSLValidationError(f"Binary '{op_sym}' requires numeric operands, got ({lt}, {rt})")
        return BinOp(op_sym, l_ir, r_ir), "num", max(dl, dr)

    if isinstance(node, ast.Compare):
        if len(node.ops) != 1 or len(node.comparators) != 1:
            raise DSLValidationError("Chained comparisons are disallowed; use explicit 'and'")
        cmp_map = {
            ast.Lt: "<",
            ast.LtE: "<=",
            ast.Gt: ">",
            ast.GtE: ">=",
            ast.Eq: "==",
            ast.NotEq: "!=",
        }
        csym = cmp_map.get(type(node.ops[0]))
        if csym is None:
            raise DSLValidationError(f"Unsupported comparison operator: {type(node.ops[0]).__name__}")
        l_ir, lt, dl = _parse_and_typecheck(node.left, input_types, depth + 1, counter, used)
        r_ir, rt, dr = _parse_and_typecheck(node.comparators[0], input_types, depth + 1, counter, used)
        if lt != "num" or rt != "num":
            raise DSLValidationError(f"Comparison '{csym}' requires numeric operands, got ({lt}, {rt})")
        return CompareOp(csym, l_ir, r_ir), "bool", max(dl, dr)

    if isinstance(node, ast.BoolOp):
        bsym = "and" if isinstance(node.op, ast.And) else ("or" if isinstance(node.op, ast.Or) else None)
        if bsym is None:
            raise DSLValidationError(f"Unsupported boolean op: {type(node.op).__name__}")
        irs = []
        d_max = depth
        for v in node.values:
            ir, vt, dv = _parse_and_typecheck(v, input_types, depth + 1, counter, used)
            if vt != "bool":
                raise DSLValidationError(f"Boolean '{bsym}' requires bool operands, got {vt}")
            irs.append(ir)
            d_max = max(d_max, dv)
        return BoolOp(bsym, tuple(irs)), "bool", d_max

    if isinstance(node, ast.IfExp):
        c_ir, ct, dc = _parse_and_typecheck(node.test, input_types, depth + 1, counter, used)
        t_ir, tt, dt = _parse_and_typecheck(node.body, input_types, depth + 1, counter, used)
        e_ir, et, de = _parse_and_typecheck(node.orelse, input_types, depth + 1, counter, used)
        if ct != "bool" or tt != "num" or et != "num":
            raise DSLValidationError(f"Ternary requires (bool, num, num), got ({ct}, {tt}, {et})")
        return CallOp("ite", (c_ir, t_ir, e_ir)), "num", max(dc, dt, de)

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.keywords:
            raise DSLValidationError("Only simple positional calls to whitelisted DSL functions are allowed")
        fname = node.func.id
        if fname not in _FUNC_SIGS:
            raise DSLValidationError(f"Forbidden function call: {fname!r}")
        expected_args, ret_t = _FUNC_SIGS[fname]
        if len(node.args) != len(expected_args):
            raise DSLValidationError(f"Function {fname!r} expects {len(expected_args)} args, got {len(node.args)}")
        irs = []
        d_max = depth
        for idx, (a_node, exp_t) in enumerate(zip(node.args, expected_args)):
            a_ir, at, da = _parse_and_typecheck(a_node, input_types, depth + 1, counter, used)
            if at != exp_t:
                raise DSLValidationError(f"Function {fname!r} arg {idx} expects {exp_t}, got {at}")
            irs.append(a_ir)
            d_max = max(d_max, da)
        return CallOp(fname, tuple(irs)), ret_t, d_max

    raise DSLValidationError(f"Forbidden AST construct: {type(node).__name__}")


def serialize_expr(ir: ExprNode) -> str:
    """Deterministic canonical string serialization of an ExprNode."""
    if isinstance(ir, ConstNum):
        if ir.value == int(ir.value) and abs(ir.value) < 1e9:
            return f"{ir.value:.1f}"
        return f"{ir.value:.6g}"
    if isinstance(ir, ConstBool):
        return "True" if ir.value else "False"
    if isinstance(ir, VarRef):
        return ir.name
    if isinstance(ir, UnaryOp):
        if ir.op == "neg":
            return f"(-{serialize_expr(ir.arg)})"
        return f"(not {serialize_expr(ir.arg)})"
    if isinstance(ir, BinOp):
        return f"({serialize_expr(ir.left)} {ir.op} {serialize_expr(ir.right)})"
    if isinstance(ir, CompareOp):
        return f"({serialize_expr(ir.left)} {ir.op} {serialize_expr(ir.right)})"
    if isinstance(ir, BoolOp):
        sep = f" {ir.op} "
        return "(" + sep.join(serialize_expr(a) for a in ir.args) + ")"
    if isinstance(ir, CallOp):
        return f"{ir.func}(" + ", ".join(serialize_expr(a) for a in ir.args) + ")"
    raise DSLValidationError(f"Unknown IR node: {ir!r}")


# ---------------------------------------------------------------------------
# Closure Compiler (Pure Verifier-Owned Combinators — ZERO exec / ZERO eval)
# ---------------------------------------------------------------------------

def _compile_node(ir: ExprNode, slot_index: Optional[Mapping[str, int]] = None) -> Callable[[Any], Any]:
    if isinstance(ir, ConstNum):
        v = ir.value
        return lambda env, _v=v: _v
    if isinstance(ir, ConstBool):
        v = ir.value
        return lambda env, _v=v: _v
    if isinstance(ir, VarRef):
        if slot_index is not None:
            idx = slot_index[ir.name]
            if ir.var_type == "bool":
                return lambda env, _i=idx: bool(env[_i])
            return lambda env, _i=idx: float(env[_i])
        k = ir.name
        if ir.var_type == "bool":
            return lambda env, _k=k: bool(env[_k])
        return lambda env, _k=k: float(env[_k])
    if isinstance(ir, UnaryOp):
        fa = _compile_node(ir.arg, slot_index)
        if ir.op == "neg":
            return lambda env, _a=fa: -_a(env)
        return lambda env, _a=fa: not _a(env)
    if isinstance(ir, BinOp):
        fl = _compile_node(ir.left, slot_index)
        fr = _compile_node(ir.right, slot_index)
        if ir.op == "+":
            return lambda env, _l=fl, _r=fr: _safe_num(_l(env) + _r(env))
        if ir.op == "-":
            return lambda env, _l=fl, _r=fr: _safe_num(_l(env) - _r(env))
        if ir.op == "*":
            return lambda env, _l=fl, _r=fr: _safe_num(_l(env) * _r(env))
    if isinstance(ir, CompareOp):
        fl = _compile_node(ir.left, slot_index)
        fr = _compile_node(ir.right, slot_index)
        if ir.op == "<":
            return lambda env, _l=fl, _r=fr: _l(env) < _r(env)
        if ir.op == "<=":
            return lambda env, _l=fl, _r=fr: _l(env) <= _r(env)
        if ir.op == ">":
            return lambda env, _l=fl, _r=fr: _l(env) > _r(env)
        if ir.op == ">=":
            return lambda env, _l=fl, _r=fr: _l(env) >= _r(env)
        if ir.op == "==":
            return lambda env, _l=fl, _r=fr: _l(env) == _r(env)
        if ir.op == "!=":
            return lambda env, _l=fl, _r=fr: _l(env) != _r(env)
    if isinstance(ir, BoolOp):
        fns = tuple(_compile_node(a, slot_index) for a in ir.args)
        if ir.op == "and":
            def _and(env: Any, _fs=fns) -> bool:
                for fn in _fs:
                    if not fn(env):
                        return False
                return True
            return _and
        def _or(env: Any, _fs=fns) -> bool:
            for fn in _fs:
                if fn(env):
                    return True
            return False
        return _or
    if isinstance(ir, CallOp):
        fns = tuple(_compile_node(a, slot_index) for a in ir.args)
        fn_name = ir.func
        if fn_name == "abs":
            f0 = fns[0]
            return lambda env, _f0=f0: abs(_f0(env))
        if fn_name == "min":
            f0, f1 = fns
            return lambda env, _f0=f0, _f1=f1: min(_f0(env), _f1(env))
        if fn_name == "max":
            f0, f1 = fns
            return lambda env, _f0=f0, _f1=f1: max(_f0(env), _f1(env))
        if fn_name == "sdiv":
            f0, f1 = fns
            return lambda env, _f0=f0, _f1=f1: _sdiv(_f0(env), _f1(env))
        if fn_name == "clamp":
            f0, f1, f2 = fns
            return lambda env, _f0=f0, _f1=f1, _f2=f2: _clamp(_f0(env), _f1(env), _f2(env))
        if fn_name == "log1p_pos":
            f0 = fns[0]
            return lambda env, _f0=f0: _log1p_pos(_f0(env))
        if fn_name == "inv1p":
            f0 = fns[0]
            return lambda env, _f0=f0: _inv1p(_f0(env))
        if fn_name == "pow_pos":
            f0, f1 = fns
            return lambda env, _f0=f0, _f1=f1: _pow_pos(_f0(env), _f1(env))
        if fn_name == "ite":
            fc, ft, fe = fns
            return lambda env, _c=fc, _t=ft, _e=fe: _t(env) if _c(env) else _e(env)
        if fn_name == "b2n":
            f0 = fns[0]
            return lambda env, _f0=f0: 1.0 if _f0(env) else 0.0
    raise DSLValidationError(f"Cannot compile IR node: {ir!r}")


def compile_dsl_expression(source: str, schema: HookSchema) -> CompiledExpression:
    """Parse, statically type-check, bound-check, and compile a restricted DSL expression."""
    if not isinstance(source, str) or not source.strip():
        raise DSLValidationError("Expression source must be a non-empty string")
    if len(source) > 512:
        raise DSLValidationError(f"Expression source too long ({len(source)} > 512 chars)")
    try:
        parsed = ast.parse(source.strip(), mode="eval")
    except SyntaxError as exc:
        raise DSLValidationError(f"Syntax error in DSL expression: {exc}") from exc

    counter = [0]
    used: set[str] = set()
    root_ir, ret_type, max_depth = _parse_and_typecheck(parsed.body, schema.input_types, 1, counter, used)
    if ret_type != schema.return_type:
        raise DSLValidationError(
            f"Hook {schema.hook_name!r} requires return type {schema.return_type!r}, got {ret_type!r}"
        )

    canon = serialize_expr(root_ir)
    digest = hashlib.sha256(f"{schema.hook_name}:{schema.return_type}:{canon}".encode("utf-8")).hexdigest()
    used_tuple = tuple(sorted(used))
    slot_idx = {name: i for i, name in enumerate(used_tuple)}
    fn = _compile_node(root_ir, None)
    slot_fn = _compile_node(root_ir, slot_idx)
    return CompiledExpression(
        source=source.strip(),
        canonical_source=canon,
        hook_name=schema.hook_name,
        return_type=ret_type,
        expr_sha256=digest,
        ast_nodes=counter[0],
        ast_depth=max_depth,
        used_vars=used_tuple,
        root=root_ir,
        _eval_fn=fn,
        _slot_eval_fn=slot_fn,
    )
