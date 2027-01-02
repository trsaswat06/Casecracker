"""Every built-in case has to be complete, consistent with its data, and fair to play."""

from itertools import combinations
from types import SimpleNamespace as Obj

import pytest

from app.content import all_cases
from app.services import datalab, simulator

CASES = {c["title"]: c for c in all_cases()}


def plans(case):
    """Every allowed combination of strategies, with its attainment."""
    options = [Obj(id=i, **{**o, "rules": [Obj(**r) for r in o["rules"]]}) for i, o in enumerate(case["options"])]
    for size in range(1, len({o.group_code for o in options}) + 1):
        for chosen in combinations(options, size):
            try:
                outcome = simulator.simulate(case["baseline"], list(chosen))
            except simulator.SimulationError:
                continue
            yield {o.label for o in chosen}, simulator.weighted_attainment(case["rubric"]["objectives"], outcome)


@pytest.mark.parametrize("title", CASES)
def test_decisions_are_balanced(title):
    results = list(plans(CASES[title]))
    scores = [score for _, score in results]
    assert max(scores) >= 0.95, "the targets can be reached"
    assert sum(s >= 0.9 for s in scores) >= 3, "more than one plan does well"
    assert sum(scores) / len(scores) < 0.75, "careless plans do not do well"
    accepted = set(CASES[title]["rubric"]["solution"]["accepted"])
    assert any(s >= 0.95 and labels & accepted for labels, s in results), "a root-cause strategy is in a top plan"


@pytest.mark.parametrize("title", CASES)
def test_case_has_distractors_and_explanations(title):
    case = CASES[title]
    assert 0 < sum(e["is_key"] for e in case["evidence"]) < len(case["evidence"])
    assert all(q["answer_spec"]["explanation"] for q in case["challenges"])


def frames(title):
    return {d["name"]: datalab.frame(Obj(**d)) for d in CASES[title]["datasets"]}


def answer_text(title, start):
    """The text of the correct choice(s) of the question that starts this way."""
    question = next(q for q in CASES[title]["challenges"] if q["prompt"].startswith(start))
    correct = question["answer_spec"]["correct"]
    texts = [c["text"] for c in question["options"]["choices"] if c["id"] in correct]
    return texts[0] if len(texts) == 1 else texts


def test_cafe_answers_match_the_data():
    data = frames("Café Crisis")
    sales, footfall = data["Daily sales"], data["Footfall log"]
    month = sales.groupby("month")[["gross_sales", "discount", "net_sales", "ingredient_cost"]].sum()
    visits = footfall.groupby("month")[["visitors", "bills"]].sum()
    bill = month.net_sales / visits.bills
    assert visits.visitors["Jun"] > visits.visitors["Jan"] and bill["Jun"] < 0.95 * bill["Jan"]
    assert answer_text("Café Crisis", "Compare January") == "Visitors rose and the average bill fell"

    june = sales[sales.month == "Jun"].groupby("item")[["net_sales", "ingredient_cost"]].sum()
    assert answer_text("Café Crisis", "Which item") == (1 - june.ingredient_cost / june.net_sales).idxmin()

    # The three real causes: discounts, unit costs and product mix. Rent and bills are not among them.
    share = month.discount / month.gross_sales
    assert share["Jun"] > 5 * share["Jan"]
    units = sales.pivot_table(index="item", columns="month", values=["units", "ingredient_cost"], aggfunc="sum")
    unit_cost = units["ingredient_cost"] / units["units"]
    assert (unit_cost["Jun"] > unit_cost["Jan"]).all()
    mix = units["units"] / units["units"].sum()
    assert mix.loc["Chocolate Brownie", "Jun"] > 1.5 * mix.loc["Chocolate Brownie", "Jan"]
    assert mix.loc["Filter Coffee", "Jun"] < mix.loc["Filter Coffee", "Jan"]
    overheads = data["Monthly overheads"]
    assert overheads[overheads.cost_type == "Rent"].amount.nunique() == 1
    assert visits.bills["Jun"] > visits.bills["Jan"]


def test_marketing_answers_match_the_data():
    title = "Marketing Mystery"
    data = frames(title)
    ads, funnel, audience = data["Channel performance"], data["Website funnel"], data["June audience"]
    month = ads.groupby("month")[["spend", "impressions", "clicks", "orders"]].sum()
    assert month.spend["Jun"] > 2 * month.spend["Apr"] and month.orders["Jun"] < month.orders["Apr"]
    assert month.clicks["Jun"] > month.clicks["Apr"] and month.impressions["Jun"] > month.impressions["Apr"]

    june = ads[ads.month == "Jun"].groupby("channel")[["spend", "clicks", "orders"]].sum()
    per_order = june.spend / june.orders
    assert answer_text(title, "Which channel") == per_order.idxmin()
    assert per_order["Search ads"] < per_order["Video ads"]

    # The landing page is where mobile visitors are lost, and desktop did not change.
    steps = ["visits", "product_views", "carts", "checkouts", "orders"]
    counts = funnel.groupby(["device", "month"])[steps].sum()
    left = 1 - counts[steps[1:]].to_numpy() / counts[steps[:-1]].to_numpy()
    left = {key: row for key, row in zip(counts.index, left)}
    mobile = left["Mobile", "Jun"] - left["Mobile", "Apr"]
    assert mobile.argmax() == 0 and mobile[0] > 0.25 and sorted(mobile)[-2] < 0.08
    assert abs(left["Desktop", "Jun"][0] - left["Desktop", "Apr"][0]) < 0.02

    # The three datasets describe the same clicks and orders.
    assert counts.visits.groupby("month").sum().equals(month.clicks.rename("visits"))
    assert (audience.groupby("channel")[["clicks", "orders"]].sum() == june[["clicks", "orders"]]).all().all()
    video = audience[audience.channel == "Video ads"].set_index("age_group")
    assert video.clicks["18 to 24"] > 0.6 * video.clicks.sum() and video.orders["18 to 24"] < 0.25 * video.orders.sum()


@pytest.mark.parametrize("title", CASES)
def test_case_has_a_client_and_three_endings(title):
    story = CASES[title]["story"]
    assert story["client"] and story["client_role"] and story["opening"]
    assert set(story["endings"]) == {"good", "mixed", "poor"}
