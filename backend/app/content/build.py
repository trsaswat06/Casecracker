"""Small helpers that keep the case files short and readable."""

from datetime import date, timedelta


def col(name: str, label: str, type: str = "number", unit: str = "") -> dict:
    return {"name": name, "label": label, "type": type, "unit": unit}


def dataset(name: str, columns: list[dict], rows: list[dict]) -> dict:
    return {"name": name, "columns_schema": columns, "rows": rows}


def evidence(title: str, type: str, content: str, key: bool = False) -> dict:
    return {"title": title, "type": type, "content": content.strip(), "is_key": key}


def var(dataset: str, agg: str, column: str | None = None, **where) -> dict:
    """One number taken from a dataset, e.g. var("Sales", "sum", "units", month="Jun")."""
    return {"dataset": dataset, "agg": agg, "column": column,
            "where": [{"column": k, "op": "in" if isinstance(v, list) else "==", "value": v} for k, v in where.items()]}


def numeric(prompt: str, unit: str, expr: str, vars: dict, method: str, marks: float = 5, **tolerance) -> dict:
    return {"type": "NUMERIC", "category": "CALCULATION", "prompt": prompt, "options": {"unit": unit}, "marks": marks,
            "dataset": next(iter(vars.values()))["dataset"],
            "answer_spec": {"expr": expr, "vars": vars, "explanation": method} | tolerance}


def _choices(texts: list[str]) -> list[dict]:
    return [{"id": "abcdefgh"[i], "text": t.lstrip("*")} for i, t in enumerate(texts)]


def _correct(texts: list[str]) -> list[str]:
    return ["abcdefgh"[i] for i, t in enumerate(texts) if t.startswith("*")]


def choice(prompt: str, texts: list[str], method: str, marks: float = 5, dataset: str | None = None,
           category: str = "INTERPRETATION") -> dict:
    """A multiple-choice question. Correct choices start with '*'; more than one makes it multi-select."""
    correct = _correct(texts)
    single = len(correct) == 1
    return {"type": "MCQ" if single else "MULTI_SELECT", "category": category, "prompt": prompt, "marks": marks,
            "options": {"choices": _choices(texts)}, "dataset": dataset,
            "answer_spec": {"correct": correct[0] if single else correct, "explanation": method}}


def pick(texts: list[str], hint: str) -> dict:
    """Choices for the recommendation. Accepted ones start with '*'."""
    return {"options": _choices(texts), "accepted": _correct(texts), "hint": hint}


def metric(key: str, label: str, value: float | None = None, unit: str = "₹", better: str = "up",
           formula: str | None = None, **limits) -> dict:
    result = {"key": key, "label": label, "unit": unit, "better": better} | limits
    return result | ({"formula": formula} if formula else {"value": value})


def rule(metric: str, operator: str, value: float, *, when: str | None = None, unless: str | None = None) -> dict:
    condition = ({"type": "with", "option": when} if when else
                 {"type": "without", "option": unless} if unless else None)
    return {"metric": metric, "operator": operator, "value": value, "condition": condition}


def option(group: str, label: str, cost: float, description: str, *rules: dict) -> dict:
    return {"group_code": group, "label": label, "cost": cost, "description": description,
            "rules": [r | {"priority": i} for i, r in enumerate(rules, start=1)]}


def days(start: date, end: date):
    while start <= end:
        yield start
        start += timedelta(days=1)


def total(rows: list[dict], column: str, **where) -> float:
    return sum(r[column] for r in rows if all(r[k] == v for k, v in where.items()))
