"""A case with a mistake in it must not be published."""

from copy import deepcopy

import pytest

from app.money import inr
from app.services.case_check import check_case


def drop_evidence_keys(case):
    for item in case.evidence:
        item.is_key = False


def break_formula(case):
    next(c for c in case.challenges if c.type == "NUMERIC").answer_spec = {"expr": "a / b", "vars": {}}


def unmark_choice(case):
    next(c for c in case.challenges if c.type == "MCQ").answer_spec = {}


@pytest.mark.parametrize("damage,message", [
    (lambda c: c.rubric["weights"].update(PROBLEM=20), "total 105"),
    (lambda c: c.rubric["problem"].update(accepted=["z"]), "Problem: mark at least one"),
    (lambda c: c.rubric["solution"].update(accepted=["Nothing"]), "act on the root cause"),
    (lambda c: c.rubric["objectives"][0].update(metric="luck"), "metric that does not exist"),
    (lambda c: c.rubric["objectives"][1].update(target=195), "same as its baseline"),
    (lambda c: c.baseline["metrics"][2].update(formula="revenue - luck"), "Unknown name 'luck'"),
    (lambda c: c.baseline.update(metrics=[]), "at least one business metric"),
    (lambda c: c.baseline["incompatible"][0]["options"].append("Nothing"), "incompatible pair"),
    (lambda c: setattr(c.options[0].rules[0], "metric", "profit"), "own baseline value"),
    (lambda c: setattr(c.options[0].rules[0], "condition", {"type": "with", "option": "Nothing"}), "not a strategy"),
    (lambda c: c.options[0].rules.clear(), "no simulation rule"),
    (lambda c: c.datasets.clear(), "at least one dataset"),
    (lambda c: c.challenges.clear(), "calculation question"),
    (drop_evidence_keys, "at least one item as key"),
    (break_formula, "Unknown name 'a'"),
    (unmark_choice, "Mark the correct choice"),
])
def test_mistakes_are_reported(cafe, db, damage, message):
    assert check_case(cafe) == []
    cafe.rubric, cafe.baseline = deepcopy(cafe.rubric), deepcopy(cafe.baseline)
    with db.no_autoflush:
        damage(cafe)
        assert message in " ".join(check_case(cafe))
    db.rollback()


@pytest.mark.parametrize("amount,text", [(0, "₹0"), (999, "₹999"), (60000, "₹60,000"), (1234567, "₹12,34,567"), (-105000, "−₹1,05,000")])
def test_indian_digit_grouping(amount, text):
    assert inr(amount) == text
