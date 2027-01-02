import csv
import io
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .. import schemas
from ..db import get_db
from ..models import Answer, AttemptDecision, User
from ..security import require_student
from ..services import answers, datalab, simulator
from ..services.attempts import (
    UNPROCESSABLE, attempt_out, evaluate_attempt, open_attempt, own_attempt, result_out, review_answers,
    store_recommendation,
)

router = APIRouter(prefix="/attempts", tags=["Case Workspace"])


@router.get("/{attempt_id}")
def get_attempt(attempt_id: int, user: User = Depends(require_student), db: Session = Depends(get_db)):
    return attempt_out(own_attempt(db, attempt_id, user))


# --- Challenge Engine -------------------------------------------------------

@router.put("/{attempt_id}/answers")
def save_answer(attempt_id: int, body: schemas.SaveAnswer, user: User = Depends(require_student),
                db: Session = Depends(get_db)):
    """Save one answer. It can be changed until the attempt is submitted."""
    attempt = open_attempt(db, attempt_id, user)
    challenge = next((c for c in attempt.case.challenges if c.id == body.challenge_id), None)
    if challenge is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This question is not part of the case.")
    try:
        value = answers.validate_response(challenge, body.value)
    except answers.AnswerError as error:
        raise HTTPException(UNPROCESSABLE, str(error)) from None
    db.execute(insert(Answer).values(attempt_id=attempt.id, challenge_id=challenge.id, response={"value": value})
               .on_conflict_do_update(constraint="uq_answers_attempt_challenge", set_={"response": {"value": value}}))
    db.commit()
    return {"challenge_id": challenge.id, "value": value}


@router.delete("/{attempt_id}/answers/{challenge_id}", status_code=status.HTTP_204_NO_CONTENT)
def clear_answer(attempt_id: int, challenge_id: int, user: User = Depends(require_student),
                 db: Session = Depends(get_db)):
    attempt = open_attempt(db, attempt_id, user)
    attempt.answers = [a for a in attempt.answers if a.challenge_id != challenge_id]
    db.commit()


@router.post("/{attempt_id}/review")
def partner_review(attempt_id: int, user: User = Depends(require_student), db: Session = Depends(get_db)):
    """Say how many answers need another look, without saying which."""
    return review_answers(db, open_attempt(db, attempt_id, user))


# --- Decision Simulator -----------------------------------------------------

@router.post("/{attempt_id}/simulate")
def simulate(attempt_id: int, body: schemas.Simulate, user: User = Depends(require_student),
             db: Session = Depends(get_db)):
    """Apply the chosen strategies. A rejected plan leaves the previous outcome in place."""
    attempt = open_attempt(db, attempt_id, user)
    wanted = set(body.option_ids)
    options = [o for o in attempt.case.options if o.id in wanted]
    if len(options) != len(wanted):
        raise HTTPException(UNPROCESSABLE, "One of the strategies is not part of this case.")
    try:
        outcome = simulator.simulate(attempt.case.baseline, options)
    except simulator.SimulationError as error:
        raise HTTPException(UNPROCESSABLE, str(error)) from None
    attempt.outcome = outcome
    now = datetime.now(timezone.utc)
    kept = [d for d in attempt.decisions if d.option_id in wanted]
    new = wanted - {d.option_id for d in kept}
    attempt.decisions = kept + [AttemptDecision(option_id=i, selected_at=now) for i in sorted(new)]
    db.commit()
    return {"selected": sorted(wanted), "outcome": outcome}


# --- Recommendation and evaluation ------------------------------------------

@router.post("/{attempt_id}/submit")
def submit(attempt_id: int, body: schemas.Recommend, user: User = Depends(require_student),
           db: Session = Depends(get_db)):
    """Lock the attempt and score it. A repeated submission just returns the result."""
    attempt = own_attempt(db, attempt_id, user, lock=True)
    if attempt.status == "IN_PROGRESS":
        store_recommendation(db, attempt, body)
    return result_out(db, evaluate_attempt(db, attempt_id, user))


@router.get("/{attempt_id}/result")
def result(attempt_id: int, user: User = Depends(require_student), db: Session = Depends(get_db)):
    attempt = own_attempt(db, attempt_id, user)
    if attempt.status == "IN_PROGRESS":
        raise HTTPException(status.HTTP_409_CONFLICT, "This attempt has not been submitted yet.")
    if attempt.status == "SUBMITTED":  # an earlier evaluation failed, so try again
        attempt = evaluate_attempt(db, attempt_id, user)
    return result_out(db, attempt)


# --- Interactive Data Lab ---------------------------------------------------

def lab_dataset(attempt_id: int, dataset_id: int, user: User = Depends(require_student),
                db: Session = Depends(get_db)):
    attempt = own_attempt(db, attempt_id, user)
    dataset = next((d for d in attempt.case.datasets if d.id == dataset_id), None)
    if dataset is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This dataset is not part of the case.")
    return dataset


LAB = "/{attempt_id}/datasets/{dataset_id}"


@router.post(LAB + "/table")
def lab_table(body: schemas.TableQuery, dataset=Depends(lab_dataset)):
    q = body.model_dump()
    return datalab.table(datalab.frame(dataset), **q)


@router.post(LAB + "/chart")
def lab_chart(body: schemas.ChartQuery, dataset=Depends(lab_dataset)):
    return datalab.chart(datalab.frame(dataset), **body.model_dump())


@router.post(LAB + "/summary")
def lab_summary(body: schemas.SummaryQuery, dataset=Depends(lab_dataset)):
    """Grouped summary, with the same measures over all matching rows as the total."""
    df, q = datalab.frame(dataset), body.model_dump()
    matching = datalab.apply_filters(df, q["filters"])
    return {"rows": datalab.summary(df, q["filters"], q["group_by"], q["measures"]) if q["group_by"] else [],
            "total": [datalab.measure(matching, m) for m in q["measures"]], "matching": len(matching)}


@router.post(LAB + "/change")
def lab_change(body: schemas.ChangeQuery, dataset=Depends(lab_dataset)):
    return datalab.percent_change(datalab.frame(dataset), **body.model_dump())


@router.get(LAB + "/values/{column}")
def lab_values(column: str, dataset=Depends(lab_dataset)):
    """The distinct values of a column, for the filter menus."""
    df = datalab.frame(dataset)
    values = df[datalab.need_column(df, column)].dropna().unique().tolist()
    return {"values": values[:200]}


@router.get(LAB + "/csv")
def lab_csv(dataset=Depends(lab_dataset)):
    names = [c["name"] for c in dataset.columns_schema]
    out = io.StringIO()
    writer = csv.DictWriter(out, names, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(dataset.rows)
    return Response(out.getvalue(), media_type="text/csv")
