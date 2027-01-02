"""Safe arithmetic for formulas that administrators type.

Only numbers, names, + - * / ** and a few functions are allowed. Nothing here
calls eval(). Names can stand for numbers or for pandas columns.
"""

import ast
import math
import operator

import numpy as np
import pandas as pd


class FormulaError(ValueError):
    pass


_BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
_FUNCTIONS = {"abs": np.abs, "sqrt": np.sqrt, "round": np.round, "ceil": np.ceil, "floor": np.floor,
              "min": min, "max": max}


def parse(expression: str) -> ast.expr:
    if not isinstance(expression, str) or not expression.strip():
        raise FormulaError("The formula is empty.")
    if len(expression) > 300:
        raise FormulaError("The formula is too long.")
    try:
        return ast.parse(expression, mode="eval").body
    except (SyntaxError, ValueError, RecursionError):
        raise FormulaError(f"'{expression}' is not a valid formula.") from None


def names_in(expression: str) -> set[str]:
    return {n.id for n in ast.walk(parse(expression)) if isinstance(n, ast.Name)} - set(_FUNCTIONS)


def evaluate(expression: str, values: dict):
    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.Name):
            if node.id not in values:
                raise FormulaError(f"Unknown name '{node.id}' in the formula.")
            return values[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -visit(node.operand)
        if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
            return _BINARY[type(node.op)](visit(node.left), visit(node.right))
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
            power = visit(node.right)
            if isinstance(power, pd.Series) or abs(power) > 10:
                raise FormulaError("Powers must be numbers between -10 and 10.")
            return float(visit(node.left)) ** power
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCTIONS
                and node.args and not node.keywords):
            return _FUNCTIONS[node.func.id](*[visit(a) for a in node.args])
        raise FormulaError("Formulas can use numbers, names, + - * / ** and "
                           + ", ".join(sorted(_FUNCTIONS)) + ".")

    try:
        return visit(parse(expression))
    except ZeroDivisionError:
        raise FormulaError("The formula divides by zero.") from None
    except (TypeError, OverflowError, RecursionError) as error:
        raise FormulaError(f"The formula could not be calculated: {error}") from None


def evaluate_number(expression: str, values: dict) -> float:
    try:
        result = float(evaluate(expression, values))
    except (TypeError, ValueError) as error:
        if isinstance(error, FormulaError):
            raise
        raise FormulaError("The formula does not give a single number.") from None
    if not math.isfinite(result):
        raise FormulaError("The formula does not give a finite number.")
    return result
