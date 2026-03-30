#!/usr/bin/env python3
"""Deterministic calculator for Nova calculate skill."""

from __future__ import annotations

import argparse
import ast
import json
from typing import Iterable


_ALLOWED_BINOPS = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b,
    ast.Pow: lambda a, b: a**b,
    ast.Mod: lambda a, b: a % b,
}

_ALLOWED_UNARYOPS = {
    ast.UAdd: lambda x: +x,
    ast.USub: lambda x: -x,
}


def _safe_eval(expr: str) -> float:
    tree = ast.parse(expr, mode="eval")

    def walk(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return walk(node.body)

        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)

        if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_BINOPS:
            left = walk(node.left)
            right = walk(node.right)
            return float(_ALLOWED_BINOPS[type(node.op)](left, right))

        if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_UNARYOPS:
            return float(_ALLOWED_UNARYOPS[type(node.op)](walk(node.operand)))

        raise ValueError("Unsupported expression")

    return walk(tree)


def _parse_values(values_text: str) -> list[float]:
    values = []
    for raw in values_text.split(","):
        raw = raw.strip()
        if not raw:
            continue
        values.append(float(raw))
    if not values:
        raise ValueError("No numeric values provided")
    return values


def _stats(values: Iterable[float]) -> dict[str, float]:
    nums = list(values)
    return {
        "count": float(len(nums)),
        "sum": float(sum(nums)),
        "mean": float(sum(nums) / len(nums)),
        "min": float(min(nums)),
        "max": float(max(nums)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Nova calculate skill script")
    parser.add_argument("--mode", choices=["eval", "stats"], required=True)
    parser.add_argument("--expr", help="Expression for eval mode")
    parser.add_argument("--values", help="Comma-separated numbers for stats mode")
    args = parser.parse_args()

    try:
        if args.mode == "eval":
            if not args.expr:
                raise ValueError("--expr is required in eval mode")
            result = {"mode": "eval", "result": _safe_eval(args.expr)}
        else:
            if not args.values:
                raise ValueError("--values is required in stats mode")
            result = {"mode": "stats", **_stats(_parse_values(args.values))}

        print(json.dumps(result, ensure_ascii=False))
        return 0
    except Exception as e:
        print(json.dumps({"error": str(e)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
