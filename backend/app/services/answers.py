"""Challenge Engine (FR-06): input checks and marking."""

import math

from . import datalab

DEFAULT_TOLERANCE_PCT = 1.0
DEFAULT_TOLERANCE_ABS = 0.01


class AnswerError(ValueError):
    pass


def validate_response(challenge, value):
    """Check the type of an answer before saving it, and return it in a standard form."""
    if challenge.type == "NUMERIC":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise AnswerError("Enter a number.")
        return float(value)
    choices = {c["id"] for c in challenge.options.get("choices", [])}
    if challenge.type == "MCQ":
        if not isinstance(value, str) or value not in choices:
            raise AnswerError("Choose one of the options.")
        return value
    if not isinstance(value, list) or not value or not all(isinstance(v, str) and v in choices for v in value):
        raise AnswerError("Choose at least one of the options.")
    return sorted(set(value))


def within_tolerance(submitted: float, expected: float, spec: dict) -> bool:
    pct = spec.get("tolerance_pct", DEFAULT_TOLERANCE_PCT)
    absolute = spec.get("tolerance_abs", DEFAULT_TOLERANCE_ABS)
    # The tiny extra term keeps an answer exactly on the edge from failing by float rounding.
    return abs(submitted - expected) <= max(absolute, pct / 100 * abs(expected)) + 1e-9


def mark(challenge, value, load_dataset) -> float:
    spec = challenge.answer_spec
    if value is None:
        return 0.0
    if challenge.type == "NUMERIC":
        return challenge.marks if within_tolerance(value, datalab.expected_value(spec, load_dataset), spec) else 0.0
    if challenge.type == "MCQ":
        return challenge.marks if value == spec["correct"] else 0.0
    # Multi-select: each wrong choice cancels a right one.
    correct, chosen = set(spec["correct"]), set(value)
    share = (len(chosen & correct) - len(chosen - correct)) / len(correct)
    return round(challenge.marks * max(0.0, share), 4)
