"""Checks a case has to pass before it is published (UC-11, UC-12)."""

from . import answers, datalab, evaluation, formula, simulator


def dataset_loader(case):
    """Return a function that gives a DataFrame for a dataset name, loading each once."""
    by_name = {d.name: d for d in case.datasets}
    cache = {}

    def load(name):
        if name not in by_name:
            raise datalab.DataLabError(f"There is no dataset '{name}'.")
        if name not in cache:
            cache[name] = datalab.frame(by_name[name])
        return cache[name]

    return load


def check_baseline(baseline: dict) -> list[str]:
    problems, keys = [], [m["key"] for m in baseline.get("metrics", [])]
    if not keys:
        return ["Add at least one business metric."]
    if len(keys) != len(set(keys)):
        problems.append("Two metrics have the same key.")
    try:
        simulator.baseline_values(baseline)
    except formula.FormulaError as error:
        problems.append(f"Metric formulas: {error}")
    return problems


def check_rubric(baseline: dict, rubric: dict) -> list[str]:
    """Checks that do not depend on the decision options."""
    problems = []
    weights = rubric.get("weights", {})
    if set(weights) != set(evaluation.DEFAULT_WEIGHTS) or abs(sum(weights.values()) - 100) > 1e-6:
        problems.append(f"Rubric marks must total 100. They total {sum(weights.values()):g}.")
    for part, name in (("problem", "Problem"), ("root_cause", "Root cause")):
        ids = [o["id"] for o in rubric.get(part, {}).get("options", [])]
        accepted = rubric.get(part, {}).get("accepted", [])
        if len(ids) < 2 or len(ids) != len(set(ids)):
            problems.append(f"{name}: add at least two different choices.")
        if not accepted or not set(accepted) <= set(ids):
            problems.append(f"{name}: mark at least one of the choices as accepted.")
    metrics = {m["key"] for m in baseline.get("metrics", [])}
    objectives = rubric.get("objectives", [])
    if not objectives:
        problems.append("Add at least one objective with a target.")
    if any(o["metric"] not in metrics for o in objectives):
        problems.append("An objective uses a metric that does not exist.")
    elif objectives and not check_baseline(baseline):
        start = simulator.baseline_values(baseline)
        for o in objectives:
            if o["target"] == start[o["metric"]]:
                problems.append(f"The target for '{o['metric']}' is the same as its baseline.")
    return problems


def check_rule(baseline: dict, labels: set[str], rule) -> str | None:
    """Return why a simulation rule is invalid, or None. `rule` has the SimulationRule fields."""
    inputs = {m["key"] for m in baseline.get("metrics", []) if not m.get("formula")}
    metrics = {m["key"] for m in baseline.get("metrics", [])}
    if rule.metric not in inputs:
        return f"A rule changes '{rule.metric}', which is not a metric with its own baseline value."
    if rule.operator not in simulator.OPERATORS:
        return f"Unknown rule operator '{rule.operator}'."
    condition = rule.condition
    if condition and condition["type"] in ("with", "without") and condition["option"] not in labels:
        return f"A rule depends on '{condition['option']}', which is not a strategy in this case."
    if condition and condition["type"] == "metric" and condition["metric"] not in metrics:
        return f"A rule depends on '{condition['metric']}', which is not a metric in this case."
    return None


def check_challenge(challenge, load_dataset) -> tuple[str | None, float | None]:
    """Return (what is wrong or None, expected number for numeric questions)."""
    spec = challenge.answer_spec
    if challenge.type == "NUMERIC":
        try:
            return None, datalab.expected_value(spec, load_dataset)
        except (formula.FormulaError, datalab.DataLabError) as error:
            return str(error), None
    ids = [c["id"] for c in challenge.options.get("choices", [])]
    if len(ids) < 2 or len(ids) != len(set(ids)):
        return "Add at least two different choices.", None
    try:
        correct = spec["correct"] if challenge.type == "MCQ" else list(spec["correct"])
        answers.validate_response(challenge, correct)
    except (KeyError, TypeError, answers.AnswerError):
        return "Mark the correct choice.", None
    return None, None


def check_case(case) -> list[str]:
    """Everything that stops this case from being published. An empty list means it is ready."""
    problems = check_baseline(case.baseline)
    problems += check_rubric(case.baseline, case.rubric)
    if not case.datasets or any(not d.rows for d in case.datasets):
        problems.append("Add at least one dataset, and make sure none is empty.")
    if not any(e.is_key for e in case.evidence):
        problems.append("Add evidence, and mark at least one item as key.")
    for category, name in (("INTERPRETATION", "interpretation"), ("CALCULATION", "calculation")):
        if not any(c.category == category for c in case.challenges):
            problems.append(f"Add at least one {name} question.")
    load = dataset_loader(case)
    for number, challenge in enumerate(case.challenges, start=1):
        error, _ = check_challenge(challenge, load)
        if error:
            problems.append(f"Question {number}: {error}")
    labels = {o.label for o in case.options}
    if len(labels) < 2:
        problems.append("Add at least two strategies.")
    for option in case.options:
        if not option.rules:
            problems.append(f"Strategy '{option.label}' has no simulation rule.")
        for rule in option.rules:
            error = check_rule(case.baseline, labels, rule)
            if error:
                problems.append(f"Strategy '{option.label}': {error}")
    accepted = case.rubric.get("solution", {}).get("accepted", [])
    if not accepted or not set(accepted) <= labels:
        problems.append("Choose which strategies act on the root cause.")
    for rule in case.baseline.get("incompatible", []):
        if not set(rule["options"]) <= labels:
            problems.append("An incompatible pair names a strategy that does not exist.")
    if not problems:
        for option in case.options:  # each strategy has to run without an error
            try:
                simulator.simulate(case.baseline | {"budget": None}, [option])
            except (formula.FormulaError, simulator.SimulationError) as error:
                problems.append(f"Strategy '{option.label}': {error}")
    return problems
