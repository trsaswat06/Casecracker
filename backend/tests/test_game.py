"""The game layer: partner review, endings, XP, levels and badges."""

import pytest
from sqlalchemy import select

from app.models import Case
from app.services.gamification import xp_for

from .test_case_flow import (  # noqa: F401  (attempt is a fixture)
    BEST_PLAN, answer_everything, attempt, option_ids, recommendation, simulate, submit,
)


def review(client, attempt):
    return client.post(f"/api/attempts/{attempt['id']}/review")


def test_review_needs_every_answer_and_gives_only_a_count(student, attempt, cafe):
    assert review(student, attempt).status_code == 422
    answer_everything(student, attempt, cafe)
    wrong = next(c for c in attempt["challenges"] if c["type"] == "NUMERIC")
    student.put(f"/api/attempts/{attempt['id']}/answers", json={"challenge_id": wrong["id"], "value": 1})
    assert review(student, attempt).json() == {"used": 1, "open": 1, "limit": 2}
    answer_everything(student, attempt, cafe)
    assert review(student, attempt).json() == {"used": 2, "open": 0, "limit": 2}
    assert review(student, attempt).status_code == 409
    assert student.get(f"/api/attempts/{attempt['id']}").json()["review"] == {"used": 2, "open": 0, "limit": 2}


def test_endings_are_not_sent_before_submission(attempt):
    assert attempt["case"]["story"]["client"] == "Meera"
    assert "endings" not in attempt["case"]["story"]


@pytest.mark.parametrize("plan,cause,mood", [
    (BEST_PLAN, "c", "good"), (BEST_PLAN, "a", "mixed"), (["Switch to the cheapest supplier"], "c", "poor"),
])
def test_the_client_reply_follows_the_result(student, attempt, cafe, plan, cause, mood):
    simulate(student, attempt, plan)
    body = recommendation(attempt, cafe, root_cause_choice=cause, solution_option_id=option_ids(attempt, plan)[0])
    ending = submit(student, attempt, body).json()["ending"]
    assert ending["mood"] == mood
    assert ending["text"] == cafe.story["endings"][mood]


@pytest.mark.parametrize("score,best,difficulty,xp", [
    (80, 0, "EASY", 80), (80, 0, "MEDIUM", 120), (80, 60, "HARD", 40), (50, 80, "HARD", 0), (62.5, 0, "EASY", 63),
])
def test_xp_rule(score, best, difficulty, xp):
    assert xp_for(score, best, difficulty) == xp


def test_xp_and_badges_for_a_perfect_case_and_none_for_repeating_it(student, attempt, cafe):
    before = student.get("/api/progress").json()
    assert (before["xp"], before["level"]) == (0, 1)
    assert len(before["badges"]) == 7 and not any(b["earned_at"] for b in before["badges"])

    def play(a):
        answer_everything(student, a, cafe)
        simulate(student, a)
        return submit(student, a, recommendation(a, cafe)).json()

    first = play(attempt)
    assert first["xp_awarded"] == 100
    codes = [b["code"] for b in first["new_badges"]]
    assert codes == ["FIRST_CASE", "DATA_DETECTIVE", "STRATEGIST", "SHARP_EYE", "TOP_CONSULTANT"]
    after = student.get("/api/progress").json()
    assert after["xp"] == 100 and [b["code"] for b in after["badges"] if b["earned_at"]] == codes

    again = student.post(f"/api/cases/{cafe.id}/attempts").json()["attempt_id"]
    second = play(student.get(f"/api/attempts/{again}").json())
    assert (second["xp_awarded"], second["new_badges"]) == (0, [])
    assert student.get("/api/progress").json()["xp"] == 100


def test_every_case_can_be_won(student, db):
    """The model answer scores 100 in each case, through the API."""
    for case in db.scalars(select(Case).order_by(Case.id)):
        attempt_id = student.post(f"/api/cases/{case.id}/attempts").json()["attempt_id"]
        attempt = student.get(f"/api/attempts/{attempt_id}").json()
        answer_everything(student, attempt, case)
        plan = {"Café Crisis": BEST_PLAN, "Marketing Mystery": [
            "Fix the mobile landing page", "Move video money to search and email", "Aim the ads at ages 25 to 44"]}[case.title]
        outcome = simulate(student, attempt, plan).json()["outcome"]
        impact = {o["metric"]: "UP" if outcome["simulated"][o["metric"]] > outcome["baseline"][o["metric"]]
                  else "DOWN" for o in case.rubric["objectives"]}
        body = {
            "problem_choice": case.rubric["problem"]["accepted"][0],
            "evidence_ids": [e.id for e in case.evidence if e.is_key],
            "root_cause_choice": case.rubric["root_cause"]["accepted"][0],
            "solution_option_id": option_ids(attempt, plan[:1])[0], "expected_impact": impact,
            "justification": "The model answer, with enough words to be accepted."}
        assert submit(student, attempt, body).json()["final_score"] == 100, case.title
    assert student.get("/api/progress").json()["xp"] == 200
