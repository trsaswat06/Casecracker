"""One case from start to score, through the API."""

import json

import pytest
from sqlalchemy import select, text, update

from app.models import Case, CaseAttempt, ScoreBreakdown
from app.services import attempts as attempt_service
from app.services import datalab
from app.services.case_check import dataset_loader

BEST_PLAN = ["Limit discounts to 10% in quiet hours", "Redesign the menu around high-margin drinks",
             "Sign a twelve-month supply contract", "Advertise to nearby offices"]
LEAD = "Limit discounts to 10% in quiet hours"


def option_ids(attempt, labels):
    return [o["id"] for o in attempt["decision"]["options"] if o["label"] in labels]


def simulate(client, attempt, labels=BEST_PLAN):
    return client.post(f"/api/attempts/{attempt['id']}/simulate", json={"option_ids": option_ids(attempt, labels)})


def recommendation(attempt, case, **changes):
    """The model answer."""
    return {
        "problem_choice": case.rubric["problem"]["accepted"][0],
        "evidence_ids": [e.id for e in case.evidence if e.is_key],
        "root_cause_choice": case.rubric["root_cause"]["accepted"][0],
        "solution_option_id": option_ids(attempt, [LEAD])[0],
        "expected_impact": {"profit": "UP", "demand": "UP"},
        "justification": "Discounts and input costs grew while prices stayed the same.",
    } | changes


def answer_everything(client, attempt, case):
    load = dataset_loader(case)
    for c in case.challenges:
        value = datalab.expected_value(c.answer_spec, load) if c.type == "NUMERIC" else c.answer_spec["correct"]
        reply = client.put(f"/api/attempts/{attempt['id']}/answers", json={"challenge_id": c.id, "value": value})
        assert reply.status_code == 200, reply.text


@pytest.fixture
def attempt(student, attempt_id):
    return student.get(f"/api/attempts/{attempt_id}").json()


def submit(client, attempt, body):
    return client.post(f"/api/attempts/{attempt['id']}/submit", json=body)


# --- Library ----------------------------------------------------------------

def test_library_status_follows_the_attempt(student, cafe, db):
    def status():
        return next((c["status"], c["best_score"]) for c in student.get("/api/cases").json() if c["id"] == cafe.id)

    assert status() == ("NOT_STARTED", None)
    first = student.post(f"/api/cases/{cafe.id}/attempts")
    again = student.post(f"/api/cases/{cafe.id}/attempts")
    assert (first.status_code, again.status_code) == (201, 200)
    assert first.json() == again.json()
    assert status() == ("IN_PROGRESS", None)
    attempt = student.get(f"/api/attempts/{first.json()['attempt_id']}").json()
    simulate(student, attempt)
    score = submit(student, attempt, recommendation(attempt, cafe)).json()["final_score"]
    assert status() == ("COMPLETED", score)
    assert student.post(f"/api/cases/{cafe.id}/attempts").status_code == 201


def test_unpublished_case_is_hidden_but_an_open_attempt_can_be_resumed(student, new_student, cafe, attempt_id, db):
    try:
        db.execute(update(Case).where(Case.id == cafe.id).values(is_published=False))
        db.commit()
        other = new_student("ravi@example.com")
        assert cafe.id not in [c["id"] for c in other.get("/api/cases").json()]
        assert other.post(f"/api/cases/{cafe.id}/attempts").status_code == 409
        assert student.post(f"/api/cases/{cafe.id}/attempts").json()["attempt_id"] == attempt_id
    finally:
        db.execute(update(Case).where(Case.id == cafe.id).values(is_published=True))
        db.commit()


# --- Secrets and access -----------------------------------------------------

def test_answer_keys_never_reach_the_student(attempt):
    sent = json.dumps(attempt)
    for secret in ("answer_spec", "correct", "accepted", "is_key", "rules", "explanation", "hint", "weight", "expr"):
        assert f'"{secret}"' not in sent, secret


def test_other_students_cannot_open_an_attempt(new_student, attempt_id):
    other = new_student("ravi@example.com")
    assert other.get(f"/api/attempts/{attempt_id}").status_code == 404
    assert other.get(f"/api/attempts/{attempt_id}/result").status_code == 404
    assert other.post(f"/api/attempts/{attempt_id}/simulate", json={"option_ids": [1]}).status_code == 404


# --- Answers ----------------------------------------------------------------

def test_answers_can_be_revised_and_cleared(student, attempt):
    question = next(c for c in attempt["challenges"] if c["type"] == "NUMERIC")
    url = f"/api/attempts/{attempt['id']}/answers"
    for value in (10, 12.5):
        assert student.put(url, json={"challenge_id": question["id"], "value": value}).status_code == 200
    assert student.put(url, json={"challenge_id": question["id"], "value": "ten"}).status_code == 422
    assert student.get(f"/api/attempts/{attempt['id']}").json()["answers"] == {str(question["id"]): 12.5}
    assert student.delete(f"{url}/{question['id']}").status_code == 204
    assert student.get(f"/api/attempts/{attempt['id']}").json()["answers"] == {}


# --- Simulation -------------------------------------------------------------

def test_a_rejected_plan_keeps_the_previous_outcome(student, attempt):
    good = simulate(student, attempt)
    assert good.status_code == 200
    everything = simulate(student, attempt, ["Add premium cakes and desserts", "Advertise to nearby offices",
                                             "Sign a twelve-month supply contract"])
    assert everything.status_code == 422 and "over the budget" in everything.json()["detail"]
    decision = student.get(f"/api/attempts/{attempt['id']}").json()["decision"]
    assert decision["selected"] == good.json()["selected"]
    assert simulate(student, attempt, BEST_PLAN[:1]).json()["selected"] == option_ids(attempt, BEST_PLAN[:1])


# --- Submission and scoring -------------------------------------------------

def test_the_model_answer_scores_100(student, attempt, cafe):
    answer_everything(student, attempt, cafe)
    simulate(student, attempt)
    result = submit(student, attempt, recommendation(attempt, cafe)).json()
    assert result["status"] == "EVALUATED" and result["final_score"] == 100
    assert [(b["criterion"], b["max_marks"]) for b in result["breakdown"]] == [
        ("PROBLEM", 15), ("INTERPRETATION", 25), ("ACCURACY", 20), ("RECOMMENDATION", 25), ("OUTCOME", 15)]
    assert all(b["feedback"] for b in result["breakdown"])


def test_a_poor_attempt_scores_part_by_part(student, attempt, cafe):
    simulate(student, attempt, ["Switch to the cheapest supplier"])
    key = [e.id for e in cafe.evidence if e.is_key]
    other = [e.id for e in cafe.evidence if not e.is_key]
    result = submit(student, attempt, recommendation(
        attempt, cafe, problem_choice="a", root_cause_choice="b", evidence_ids=[key[0], key[1], other[0]],
        solution_option_id=option_ids(attempt, ["Switch to the cheapest supplier"])[0],
        expected_impact={"profit": "UP", "demand": "UP"})).json()
    marks = {b["criterion"]: b["marks"] for b in result["breakdown"]}
    assert marks["PROBLEM"] == 0 and marks["ACCURACY"] == 0
    assert marks["INTERPRETATION"] == 3.75    # (2 - 0.5) of 4 key items, out of 10
    assert marks["RECOMMENDATION"] == 2.5     # profit direction right, visitors wrong
    assert 0 < marks["OUTCOME"] < 1
    assert result["final_score"] == pytest.approx(sum(marks.values()))


def test_submission_needs_a_simulation_and_valid_fields(student, attempt, cafe):
    body = recommendation(attempt, cafe)
    assert "simulation" in submit(student, attempt, body).json()["detail"]
    simulate(student, attempt)
    unused = option_ids(attempt, ["End every discount"])[0]
    bad = submit(student, attempt, body | {"problem_choice": "z", "evidence_ids": [999999], "solution_option_id": unused,
                                           "expected_impact": {"profit": "UP"}})
    assert bad.status_code == 422
    assert set(bad.json()["detail"]["fields"]) == {"problem_choice", "evidence_ids", "solution_option_id", "expected_impact"}
    assert submit(student, attempt, body | {"justification": "too short"}).status_code == 422
    assert student.get(f"/api/attempts/{attempt['id']}").json()["status"] == "IN_PROGRESS"


def test_a_submitted_attempt_is_locked_and_resubmitting_changes_nothing(student, attempt, cafe, db):
    simulate(student, attempt)
    first = submit(student, attempt, recommendation(attempt, cafe)).json()
    again = submit(student, attempt, recommendation(attempt, cafe, problem_choice="a")).json()
    assert again == first
    question = attempt["challenges"][0]["id"]
    assert student.put(f"/api/attempts/{attempt['id']}/answers", json={"challenge_id": question, "value": "a"}).status_code == 409
    assert simulate(student, attempt).status_code == 409
    assert len(db.scalars(select(ScoreBreakdown)).all()) == 5


def test_a_failed_evaluation_stores_nothing_and_is_retried(student, attempt, cafe, db, monkeypatch):
    simulate(student, attempt)
    with monkeypatch.context() as patch:
        patch.setattr(attempt_service.evaluation, "evaluate", lambda *a: 1 / 0)
        reply = submit(student, attempt, recommendation(attempt, cafe))
        assert reply.status_code == 200 and reply.json()["status"] == "SUBMITTED"
        assert not db.scalars(select(ScoreBreakdown)).all()
    db.rollback()
    assert student.get(f"/api/attempts/{attempt['id']}/result").json()["status"] == "EVALUATED"


def test_result_is_not_available_before_submission(student, attempt):
    assert student.get(f"/api/attempts/{attempt['id']}/result").status_code == 409


# --- Data Lab ---------------------------------------------------------------

def test_data_lab_endpoints(student, attempt, db):
    before = db.execute(text("SELECT md5(string_agg(rows::text, '' ORDER BY id)) FROM datasets")).scalar()
    sales = f"/api/attempts/{attempt['id']}/datasets/{attempt['datasets'][0]['id']}"
    june = [{"column": "month", "op": "==", "value": "Jun"}]
    table = student.post(f"{sales}/table", json={"filters": june, "sort": "units", "descending": True, "page_size": 5}).json()
    assert table["total"] == 180 and len(table["rows"]) == 5
    chart = student.post(f"{sales}/chart", json={"kind": "bar", "x": "item", "y": "units"}).json()
    assert len(chart["points"]) == 6
    summary = student.post(f"{sales}/summary", json={"filters": june, "group_by": "item", "measures": [
        {"agg": "ratio", "column": "ingredient_cost", "denominator": "net_sales"}]}).json()
    assert len(summary["rows"]) == 6 and 0 < summary["total"][0] < 1
    change = student.post(f"{sales}/change", json={"column": "ingredient_cost", "period": "month", "start": "Jan", "end": "Jun"}).json()
    assert change["value"] == pytest.approx((change["after"] - change["before"]) / change["before"] * 100, abs=1e-4)
    assert student.get(f"{sales}/values/month").json()["values"] == ["Jan", "Feb", "Mar", "Apr", "May", "Jun"]
    assert student.get(f"{sales}/csv").text.startswith("date,month,item")
    assert student.post(f"{sales}/chart", json={"kind": "scatter", "x": "item", "y": "units"}).status_code == 422
    assert student.post(f"{sales}/table", json={"sort": "nope"}).status_code == 422
    db.rollback()
    assert db.execute(text("SELECT md5(string_agg(rows::text, '' ORDER BY id)) FROM datasets")).scalar() == before


def test_database_allows_one_open_attempt(student, attempt_id, db):
    row = db.get(CaseAttempt, attempt_id)
    db.add(CaseAttempt(user_id=row.user_id, case_id=row.case_id, status="IN_PROGRESS"))
    with pytest.raises(Exception, match="uq_attempts_one_open"):
        db.commit()
    db.rollback()


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}
