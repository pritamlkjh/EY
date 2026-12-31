from __future__ import annotations

import ast
from typing import Any


class UnsafeExpressionError(ValueError):
    """Raised when a rule expression contains disallowed AST syntax."""


def _eval_node(node: ast.AST, env: dict[str, Any]) -> Any:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body, env)

    if isinstance(node, ast.Constant):
        return node.value

    if isinstance(node, ast.Name):
        if node.id == "true":
            return True
        if node.id == "false":
            return False
        if node.id == "null":
            return None
        return env.get(node.id, None)

    if isinstance(node, (ast.List, ast.Tuple)):
        return [_eval_node(elt, env) for elt in node.elts]

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name):
            raise UnsafeExpressionError("Only simple whitelisted functions are allowed")
        fn_name = node.func.id
        if fn_name == "exists":
            if len(node.args) != 1:
                raise UnsafeExpressionError("exists() requires exactly 1 argument")
            val = _eval_node(node.args[0], env)
            return val is not None and val != ""
        if fn_name == "round":
            args = [_eval_node(a, env) for a in node.args]
            if any(a is None for a in args):
                return None
            return round(*args)
        if fn_name in {"min", "max", "abs"}:
            args = [_eval_node(a, env) for a in node.args]
            if any(a is None for a in args):
                return None
            return {"min": min, "max": max, "abs": abs}[fn_name](*args)
        raise UnsafeExpressionError(f"Disallowed function: {fn_name}")

    if isinstance(node, ast.UnaryOp):
        operand = _eval_node(node.operand, env)
        if isinstance(node.op, ast.Not):
            return None if operand is None else (not bool(operand))
        if isinstance(node.op, ast.USub):
            return None if operand is None else -operand
        if isinstance(node.op, ast.UAdd):
            return None if operand is None else +operand
        raise UnsafeExpressionError(f"Disallowed unary op: {type(node.op).__name__}")

    if isinstance(node, ast.BoolOp):
        if isinstance(node.op, ast.And):
            saw_none = False
            for val_node in node.values:
                v = _eval_node(val_node, env)
                if v is False:
                    return False
                if v is None:
                    saw_none = True
            return None if saw_none else True
        if isinstance(node.op, ast.Or):
            saw_none = False
            for val_node in node.values:
                v = _eval_node(val_node, env)
                if v is True:
                    return True
                if v is None:
                    saw_none = True
            return None if saw_none else False
        raise UnsafeExpressionError(f"Disallowed bool op: {type(node.op).__name__}")

    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left, env)
        right = _eval_node(node.right, env)
        if left is None or right is None:
            return None
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            return None if right == 0 else left / right
        raise UnsafeExpressionError(f"Disallowed binary op: {type(node.op).__name__}")

    if isinstance(node, ast.Compare):
        left = _eval_node(node.left, env)
        result: bool | None = True
        for op, comp in zip(node.ops, node.comparators):
            right = _eval_node(comp, env)
            if isinstance(op, (ast.In, ast.NotIn)):
                if left is None or right is None:
                    step: bool | None = None
                else:
                    step = (left in right) if isinstance(op, ast.In) else (left not in right)
            elif left is None or right is None:
                step = None
            elif isinstance(op, ast.Eq):
                step = left == right
            elif isinstance(op, ast.NotEq):
                step = left != right
            elif isinstance(op, ast.Gt):
                step = left > right
            elif isinstance(op, ast.GtE):
                step = left >= right
            elif isinstance(op, ast.Lt):
                step = left < right
            elif isinstance(op, ast.LtE):
                step = left <= right
            else:
                raise UnsafeExpressionError(f"Disallowed comparison: {type(op).__name__}")

            if step is False:
                return False
            if step is None:
                result = None
            left = right
        return result

    raise UnsafeExpressionError(f"Disallowed expression node: {type(node).__name__}")


def eval_bool(expr: str, env: dict[str, Any]) -> bool | None:
    """Evaluate a boolean expression safely with three-valued logic (True/False/None)."""
    if not expr or expr.strip() == "":
        return False
    tree = ast.parse(expr.strip(), mode="eval")
    res = _eval_node(tree, env)
    if res is None:
        return None
    return bool(res)


def eval_num(expr: str, env: dict[str, Any]) -> float | None:
    """Evaluate an arithmetic expression safely; returns None if operands are missing."""
    tree = ast.parse(expr.strip(), mode="eval")
    res = _eval_node(tree, env)
    if res is None or isinstance(res, bool):
        return None
    return round(float(res), 2)
