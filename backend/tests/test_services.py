"""Unit tests of the calculations. They need no HTTP."""

from types import SimpleNamespace as Obj

import pandas as pd
import pytest

from app.services import answers, datalab, evaluation, formula, simulator


# --- Formulas ---------------------------------------------------------------

def test_formula_arithmetic():
    assert formula.evaluate_number("(a - b) / b * 100", {"a": 120, "b": 100}) == pytest.approx(20)
    assert formula.evaluate_number("ceil(sqrt(2 * 9)) - -1", {}) == 6


@pytest.mark.parametrize("text", [
    "__import__('os')", "a.b", "a[0]", "[1]", "'x'", "lambda: 1", "1 if 1 else 2", "9 ** 99", "1 / 0", "b", "", "1 +",
    "open(1)", "a > 1", "True",
])
def test_formula_refuses_everything_else(text):
    with pytest.raises(formula.FormulaError):
        formula.evaluate_number(text, {"a": 1})


# --- Simulator --------------------------------------------------------------

BASELINE = {"budget": 100, "metrics": [
    {"key": "revenue", "label": "Revenue", "value": 1000}, {"key": "cost", "label": "Cost", "value": 800},
    {"key": "profit", "label": "Profit", "formula": "revenue - cost"},
    {"key": "rate", "label": "Rate", "value": 90, "max": 100}],
    "incompatible": [{"options": ["A", "C"], "reason": "They clash."}]}


def rule(metric, operator, value, priority=1, condition=None):
    return Obj(metric=metric, operator=operator, value=value, priority=priority, condition=condition)


def opt(id, label, *rules, group=None, cost=10):
    return Obj(id=id, label=label, group_code=group or label, cost=cost, rules=list(rules))


def test_rules_run_in_priority_order_and_profit_is_derived():
    a = opt(1, "A", rule("revenue", "MULTIPLY", 2, priority=2))
    b = opt(2, "B", rule("revenue", "ADD", 100, priority=1), rule("cost", "SET", 500, priority=2))
    out = simulator.simulate(BASELINE, [a, b])
    assert out["simulated"]["revenue"] == 2200
    assert out["simulated"]["profit"] == 1700
    assert out["baseline"]["profit"] == 200
    assert out["cost"] == 20


@pytest.mark.parametrize("condition,expected", [
    ({"type": "with", "option": "B"}, 1000), ({"type": "with", "option": "A"}, 1100),
    ({"type": "without", "option": "B"}, 1100), ({"type": "metric", "metric": "profit", "op": "<", "value": 300}, 1100),
    ({"type": "metric", "metric": "profit", "op": ">=", "value": 300}, 1000),
])
def test_rule_conditions(condition, expected):
    a = opt(1, "A", rule("revenue", "ADD", 100, condition=condition))
    assert simulator.simulate(BASELINE, [a])["simulated"]["revenue"] == expected


def test_metric_limits():
    assert simulator.simulate(BASELINE, [opt(1, "A", rule("rate", "ADD", 50))])["simulated"]["rate"] == 100


@pytest.mark.parametrize("options,message", [
    ([], "at least one"),
    ([opt(1, "A", cost=60), opt(2, "B", cost=60)], "₹20 over"),
    ([opt(1, "A", group="G"), opt(2, "B", group="G")], "alternatives"),
    ([opt(1, "A"), opt(3, "C")], "They clash"),
])
def test_constraints(options, message):
    with pytest.raises(simulator.SimulationError, match=message):
        simulator.simulate(BASELINE, options)


@pytest.mark.parametrize("before,after,target,expected", [
    (100, 150, 200, 0.5), (100, 250, 200, 1), (100, 50, 200, 0), (100, 70, 60, 0.75), (100, 130, 60, 0),
])
def test_attainment(before, after, target, expected):
    assert simulator.attainment(before, after, target) == expected


# --- Answers ----------------------------------------------------------------

@pytest.mark.parametrize("submitted,spec,ok", [
    (101, {}, True), (99, {}, True), (101.1, {}, False), (100.5, {"tolerance_pct": 0.1}, False),
    (104, {"tolerance_abs": 5}, True),
])
def test_tolerance(submitted, spec, ok):
    assert answers.within_tolerance(submitted, 100, spec) is ok


def test_small_answers_use_the_absolute_tolerance():
    assert answers.within_tolerance(0.105, 0.1, {})
    assert not answers.within_tolerance(0.12, 0.1, {})


CHOICES = {"choices": [{"id": i, "text": i} for i in "abcd"]}


@pytest.mark.parametrize("kind,value", [
    ("NUMERIC", "12"), ("NUMERIC", True), ("NUMERIC", float("nan")), ("NUMERIC", None),
    ("MCQ", "z"), ("MCQ", ["a"]), ("MULTI_SELECT", []), ("MULTI_SELECT", ["a", "z"]), ("MULTI_SELECT", "a"),
])
def test_bad_input_is_rejected(kind, value):
    with pytest.raises(answers.AnswerError):
        answers.validate_response(Obj(type=kind, options=CHOICES), value)


@pytest.mark.parametrize("chosen,marks", [
    (["a", "b"], 4), (["a"], 2), (["a", "c"], 0), (["a", "b", "c"], 2), (["c", "d"], 0),
])
def test_multi_select_marks(chosen, marks):
    question = Obj(type="MULTI_SELECT", options=CHOICES, answer_spec={"correct": ["a", "b"]}, marks=4)
    assert answers.mark(question, chosen, None) == marks


def test_evidence_share():
    assert evaluation.evidence_share({1, 2}, {1, 2}) == 1
    assert evaluation.evidence_share({1, 9}, {1, 2}) == 0.25
    assert evaluation.evidence_share({8, 9}, {1, 2}) == 0


# --- Data Lab ---------------------------------------------------------------

@pytest.fixture
def sales():
    return datalab.frame(Obj(
        columns_schema=[{"name": "month", "type": "text"}, {"name": "item", "type": "text"},
                        {"name": "units", "type": "number"}, {"name": "price", "type": "number"}],
        rows=[{"month": "Mar", "item": "Tea", "units": 10, "price": 5}, {"month": "Mar", "item": "Coffee", "units": 4, "price": 10},
              {"month": "Apr", "item": "Tea", "units": 15, "price": 5}, {"month": "Apr", "item": "Coffee", "units": None, "price": 10}]))


def test_table_filters_sorts_and_pages(sales):
    out = datalab.table(sales, [{"column": "item", "op": "==", "value": "Tea"}], "units", True, 1, 1)
    assert out["total"] == 2 and out["rows"] == [{"month": "Apr", "item": "Tea", "units": 15, "price": 5}]
    assert datalab.table(sales, [{"column": "units", "op": ">", "value": "5"}])["total"] == 2
    assert datalab.table(sales, [{"column": "item", "op": "contains", "value": "COFF"}])["rows"][1]["units"] is None


def test_summary_keeps_data_order_and_computes_ratio(sales):
    out = datalab.summary(sales, [], "month", [{"agg": "sum", "column": "units"},
                                               {"agg": "ratio", "column": "units", "denominator": "price"}])
    assert [g["group"] for g in out] == ["Mar", "Apr"]
    assert out[0]["values"] == [14, pytest.approx(14 / 15)]


def test_percent_change(sales):
    tea = [{"column": "item", "op": "==", "value": "Tea"}]
    assert datalab.percent_change(sales, tea, "units", "sum", "month", "Mar", "Apr")["value"] == 50
    assert datalab.percent_change(sales, tea, "units", "sum", "month", "May", "Apr")["value"] is None


def test_charts(sales):
    assert datalab.chart(sales, [], "bar", "item", "units", "sum")["points"] == [{"x": "Tea", "y": 25}, {"x": "Coffee", "y": 4}]
    assert len(datalab.chart(sales, [], "scatter", "price", "units", "sum")["points"]) == 3
    with pytest.raises(datalab.DataLabError, match="number column"):
        datalab.chart(sales, [], "scatter", "item", "units", "sum")
    with pytest.raises(datalab.DataLabError, match="whole"):
        datalab.chart(sales, [], "pie", "item", "units", "mean")


def test_pie_folds_small_slices():
    df = pd.DataFrame({"k": list("abcdefgh"), "v": range(8, 0, -1)})
    points = datalab.chart(df, [], "pie", "k", "v", "sum")["points"]
    assert len(points) == 6 and points[-1] == {"x": "Other (3)", "y": 6}


def test_expected_value_from_a_row_formula(sales):
    spec = {"vars": {"r": {"agg": "sum", "column": "units * price", "where": [{"column": "month", "op": "==", "value": "Mar"}]}},
            "expr": "r / 2"}
    assert datalab.expected_value(spec, lambda name: sales) == 45
