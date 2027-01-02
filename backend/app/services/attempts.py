"""Loading, showing and submitting a student's attempt."""

import logging
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Achievement, CaseAttempt, Recommendation, ScoreBreakdown, User, UserAchievement
from . import answers, evaluation, gamification, simulator
from .case_check import dataset_loader

log = logging.getLogger(__name__)
UNPROCESSABLE = 422
MAX_REVIEWS = 2


def own_attempt(db: Session, attempt_id: int, user: User, lock: bool = False) -> CaseAttempt:
    """The student's own attempt. Another student's attempt looks like it does not exist."""
    query = select(CaseAttempt).where(CaseAttempt.id == attempt_id, CaseAttempt.user_id == user.id)
    if lock:  # re-read the row, because a parallel request may have changed it while we waited
        query = query.with_for_update().execution_options(populate_existing=True)
    attempt = db.scalar(query)
    if attempt is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Attempt not found.")
    return attempt


def open_attempt(db: Session, attempt_id: int, user: User) -> CaseAttempt:
    """The student's own attempt, locked against parallel changes and still editable."""
    attempt = own_attempt(db, attempt_id, user, lock=True)
    if attempt.status != "IN_PROGRESS":
        raise HTTPException(status.HTTP_409_CONFLICT, "This attempt has been submitted and cannot be changed.")
    return attempt


def public_metrics(case) -> list[dict]:
    values = simulator.baseline_values(case.baseline)
    return [{"key": m["key"], "label": m["label"], "unit": m.get("unit", ""), "better": m.get("better", "up"),
             "value": round(values[m["key"]], 4)} for m in case.baseline["metrics"]]


def attempt_out(attempt: CaseAttempt) -> dict:
    """Everything a student needs to work on a case.

    Fields are listed one by one on purpose: answer keys, simulation rules, accepted
    choices and the key-evidence flag must never reach the browser (FR-06.3).
    """
    case = attempt.case
    return {
        "id": attempt.id, "status": attempt.status, "started_at": attempt.started_at,
        "case": {"id": case.id, "title": case.title, "domain": case.domain, "difficulty": case.difficulty,
                 "scenario": case.scenario, "problem_statement": case.problem_statement,
                 "story": {k: case.story.get(k, "") for k in ("client", "client_role", "opening")}},
        "review": {"used": 0, "open": None} | (attempt.review or {}) | {"limit": MAX_REVIEWS},
        "evidence": [{"id": e.id, "title": e.title, "type": e.type, "content": e.content} for e in case.evidence],
        "datasets": [{"id": d.id, "name": d.name, "columns": d.columns_schema} for d in case.datasets],
        "challenges": [{"id": c.id, "dataset_id": c.dataset_id, "type": c.type, "category": c.category,
                        "prompt": c.prompt, "marks": c.marks, "unit": c.options.get("unit", ""),
                        "choices": [{"id": o["id"], "text": o["text"]} for o in c.options.get("choices", [])]}
                       for c in case.challenges],
        "answers": {a.challenge_id: a.response["value"] for a in attempt.answers},
        "decision": {
            "budget": case.baseline.get("budget"),
            "metrics": public_metrics(case),
            "objectives": [{"metric": o["metric"], "target": o["target"]} for o in case.rubric["objectives"]],
            "options": [{"id": o.id, "group": o.group_code, "label": o.label, "description": o.description,
                         "cost": o.cost} for o in case.options],
            "selected": sorted(d.option_id for d in attempt.decisions),
            "outcome": attempt.outcome,
        },
        "recommendation_choices": {
            part: [{"id": o["id"], "text": o["text"]} for o in case.rubric[part]["options"]]
            for part in ("problem", "root_cause")
        },
    }


def review_answers(db: Session, attempt: CaseAttempt) -> dict:
    """The partner review: how many answers are not fully right, but never which ones.

    It needs every answer and can be used twice, so that it cannot be used to test guesses.
    """
    given = {a.challenge_id: a.response["value"] for a in attempt.answers}
    used = (attempt.review or {}).get("used", 0)
    if used >= MAX_REVIEWS:
        raise HTTPException(status.HTTP_409_CONFLICT, "You have used every partner review for this attempt.")
    if any(c.id not in given for c in attempt.case.challenges):
        raise HTTPException(UNPROCESSABLE, "Answer every question before you ask for a review.")
    load = dataset_loader(attempt.case)
    wrong = sum(answers.mark(c, given[c.id], load) < c.marks for c in attempt.case.challenges)
    attempt.review = {"used": used + 1, "open": wrong}
    db.commit()
    return attempt.review | {"limit": MAX_REVIEWS}


def ending(attempt: CaseAttempt) -> dict | None:
    """The client's reply. It follows the simulated result and whether the root cause was found."""
    story, rubric = attempt.case.story, attempt.case.rubric
    if not story.get("endings"):
        return None
    reached = simulator.weighted_attainment(rubric["objectives"], attempt.outcome)
    found = attempt.recommendation.root_cause_choice in rubric["root_cause"]["accepted"]
    mood = "good" if reached >= 0.9 and found else "poor" if reached < 0.4 else "mixed"
    return {"mood": mood, "client": story["client"], "client_role": story["client_role"],
            "text": story["endings"][mood]}


def store_recommendation(db: Session, attempt: CaseAttempt, body) -> None:
    """Validate the recommendation, save it and lock the attempt (UC-08)."""
    case, errors = attempt.case, {}
    if attempt.outcome is None:
        raise HTTPException(UNPROCESSABLE, "Run a simulation before you submit.")
    for field, part in (("problem_choice", "problem"), ("root_cause_choice", "root_cause")):
        if getattr(body, field) not in {o["id"] for o in case.rubric[part]["options"]}:
            errors[field] = "Choose one of the options."
    if not set(body.evidence_ids) <= {e.id for e in case.evidence}:
        errors["evidence_ids"] = "Choose evidence from this case."
    chosen = {d.option_id: d.option.label for d in attempt.decisions}
    if body.solution_option_id not in chosen:
        errors["solution_option_id"] = "Choose one of the strategies in your simulated plan."
    if set(body.expected_impact) != {o["metric"] for o in case.rubric["objectives"]}:
        errors["expected_impact"] = "State the impact you expect on every objective."
    if errors:
        raise HTTPException(UNPROCESSABLE, {"message": "Some fields need attention.", "fields": errors})
    attempt.recommendation = Recommendation(
        problem_choice=body.problem_choice, evidence_ids=sorted(set(body.evidence_ids)),
        root_cause_choice=body.root_cause_choice, solution=chosen[body.solution_option_id],
        expected_impact=body.expected_impact, justification=body.justification)
    attempt.status = "SUBMITTED"
    attempt.submitted_at = datetime.now(timezone.utc)
    db.commit()


def evaluate_attempt(db: Session, attempt_id: int, user: User) -> CaseAttempt:
    """Score a submitted attempt in one transaction.

    If anything fails, nothing is stored and the attempt stays SUBMITTED, so that
    opening the results again retries it.
    """
    attempt = own_attempt(db, attempt_id, user, lock=True)
    if attempt.status != "SUBMITTED":
        db.commit()  # already evaluated by a parallel request, or not submitted
        return attempt
    try:
        criteria, marks = evaluation.evaluate(
            attempt.case, {a.challenge_id: a.response["value"] for a in attempt.answers},
            attempt.recommendation, attempt.outcome, dataset_loader(attempt.case))
        for answer in attempt.answers:
            answer.marks_awarded = marks[answer.challenge_id]
        attempt.breakdown = [ScoreBreakdown(criterion=c.code, max_marks=c.max_marks, marks=c.marks,
                                            feedback=c.feedback) for c in criteria]
        attempt.final_score = round(sum(c.marks for c in criteria), 2)
        attempt.status = "EVALUATED"
        gamification.reward(db, attempt, user)
        db.commit()
        db.refresh(user)
    except Exception:
        db.rollback()
        log.exception("Evaluation of attempt %s failed", attempt_id)
        attempt = own_attempt(db, attempt_id, user)
    return attempt


def result_out(db: Session, attempt: CaseAttempt) -> dict:
    case = attempt.case
    base = {"id": attempt.id, "status": attempt.status, "submitted_at": attempt.submitted_at,
            "case": {"id": case.id, "title": case.title, "domain": case.domain, "difficulty": case.difficulty}}
    if attempt.status != "EVALUATED":
        return base
    given = {a.challenge_id: a for a in attempt.answers}
    recommendation = attempt.recommendation
    names = {part: {o["id"]: o["text"] for o in case.rubric[part]["options"]} for part in ("problem", "root_cause")}
    cited = set(recommendation.evidence_ids)
    return base | {
        "final_score": attempt.final_score,
        "xp_awarded": attempt.xp_awarded,
        "new_badges": [{"code": b.code, "name": b.name, "description": b.description} for b in db.scalars(
            select(Achievement).join(UserAchievement).where(
                UserAchievement.user_id == attempt.user_id, UserAchievement.awarded_at == attempt.submitted_at)
            .order_by(Achievement.id))],
        "ending": ending(attempt),
        "breakdown": [{"criterion": b.criterion, "name": evaluation.CRITERIA[b.criterion][0], "marks": b.marks,
                       "max_marks": b.max_marks, "feedback": b.feedback} for b in attempt.breakdown],
        # The method is explained but the key itself is not shown, so a repeat attempt still means something.
        "questions": [{"id": c.id, "prompt": c.prompt, "category": c.category, "marks": c.marks,
                       "awarded": given[c.id].marks_awarded if c.id in given else 0,
                       "answered": c.id in given, "explanation": c.answer_spec.get("explanation", "")}
                      for c in case.challenges],
        "outcome": attempt.outcome,
        "metrics": public_metrics(case),
        "objectives": [{"metric": o["metric"], "target": o["target"]} for o in case.rubric["objectives"]],
        "recommendation": {
            "problem": names["problem"].get(recommendation.problem_choice, ""),
            "root_cause": names["root_cause"].get(recommendation.root_cause_choice, ""),
            "solution": recommendation.solution,
            "evidence": [e.title for e in case.evidence if e.id in cited],
            "expected_impact": recommendation.expected_impact,
            "justification": recommendation.justification,
        },
    }
