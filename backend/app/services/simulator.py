"""Decision Simulator (FR-07): fixed rules turn baseline metrics into outcomes."""

from ..money import inr
from . import formula

OPERATORS = ("ADD", "MULTIPLY", "SET")
COMPARE = {">": lambda a, b: a > b, ">=": lambda a, b: a >= b, "<": lambda a, b: a < b, "<=": lambda a, b: a <= b}


class SimulationError(ValueError):
    """The selection breaks a constraint. The message is the reason shown to the user."""


def derive(metrics: list[dict], values: dict) -> dict:
    """Fill in metrics that are formulas of the others, such as profit = revenue - cost."""
    result = dict(values)
    for m in metrics:
        if m.get("formula"):
            result[m["key"]] = formula.evaluate_number(m["formula"], result)
    return result


def baseline_values(baseline: dict) -> dict:
    metrics = baseline["metrics"]
    return derive(metrics, {m["key"]: float(m["value"]) for m in metrics if not m.get("formula")})


def check_constraints(baseline: dict, options: list) -> float:
    """Raise SimulationError if the selection is not allowed; return its total cost."""
    if not options:
        raise SimulationError("Choose at least one strategy to simulate.")
    seen = {}
    for option in options:
        if option.group_code in seen:
            raise SimulationError(f"'{seen[option.group_code]}' and '{option.label}' are alternatives for "
                                  f"{option.group_code}. Choose one of them.")
        seen[option.group_code] = option.label
    labels = {o.label for o in options}
    for rule in baseline.get("incompatible", []):
        if set(rule["options"]) <= labels:
            pair = " and ".join(f"'{label}'" for label in rule["options"])
            raise SimulationError(f"{pair} cannot be combined. {rule.get('reason', '')}".strip())
    cost = sum(o.cost for o in options)
    budget = baseline.get("budget")
    if budget is not None and cost > budget:
        raise SimulationError(f"This plan costs {inr(cost)}, which is {inr(cost - budget)} over the "
                              f"budget of {inr(budget)}.")
    return cost


def condition_holds(condition: dict | None, labels: set[str], values: dict) -> bool:
    if not condition:
        return True
    if condition["type"] == "with":
        return condition["option"] in labels
    if condition["type"] == "without":
        return condition["option"] not in labels
    return COMPARE[condition["op"]](values[condition["metric"]], condition["value"])


def simulate(baseline: dict, options: list) -> dict:
    """Apply the rules of the chosen options, lowest priority number first."""
    cost = check_constraints(baseline, options)
    metrics = baseline["metrics"]
    before = baseline_values(baseline)
    labels = {o.label for o in options}
    values = dict(before)
    rules = sorted(((r.priority, o.id or 0, r) for o in options for r in o.rules), key=lambda t: t[:2])
    for _, _, rule in rules:
        values = derive(metrics, values)
        if not condition_holds(rule.condition, labels, values):
            continue
        current = values[rule.metric]
        values[rule.metric] = {"ADD": current + rule.value, "MULTIPLY": current * rule.value,
                               "SET": rule.value}[rule.operator]
    for m in metrics:
        if not m.get("formula"):
            low, high = m.get("min"), m.get("max")
            if low is not None:
                values[m["key"]] = max(low, values[m["key"]])
            if high is not None:
                values[m["key"]] = min(high, values[m["key"]])
    after = derive(metrics, values)
    return {
        "baseline": {k: round(v, 4) for k, v in before.items()},
        "simulated": {k: round(v, 4) for k, v in after.items()},
        "options": sorted(labels),
        "cost": cost,
    }


def attainment(before: float, after: float, target: float) -> float:
    """(simulated - baseline) / (target - baseline), limited to 0..1 (SRS 2.4.4 B)."""
    if target == before:
        return 1.0
    return min(1.0, max(0.0, (after - before) / (target - before)))


def weighted_attainment(objectives: list[dict], outcome: dict) -> float:
    total = sum(o["weight"] for o in objectives)
    return sum(o["weight"] * attainment(outcome["baseline"][o["metric"]], outcome["simulated"][o["metric"]], o["target"])
               for o in objectives) / total


def direction(before: float, after: float) -> str:
    """UP, DOWN, or SAME when the change is under half a percent."""
    if abs(after - before) <= max(1e-9, 0.005 * abs(before)):
        return "SAME"
    return "UP" if after > before else "DOWN"
