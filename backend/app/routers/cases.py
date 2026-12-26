from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Case, CaseAttempt, User
from ..security import require_student

router = APIRouter(prefix="/cases", tags=["Case Library"])


@router.get("")
def list_cases(user: User = Depends(require_student), db: Session = Depends(get_db)):
    """Published cases with this student's status. Versions of a case share a title and count as one."""
    history = db.execute(
        select(Case.title,
               func.max(CaseAttempt.id).filter(CaseAttempt.status == "IN_PROGRESS"),
               func.max(CaseAttempt.final_score),
               func.count().filter(CaseAttempt.status != "IN_PROGRESS"))
        .join(CaseAttempt).where(CaseAttempt.user_id == user.id).group_by(Case.title))
    mine = {title: (open_id, best, done) for title, open_id, best, done in history}
    result = []
    for case in db.scalars(select(Case).where(Case.is_published).order_by(Case.id)):
        open_id, best, done = mine.get(case.title, (None, None, 0))
        result.append({
            "id": case.id, "title": case.title, "domain": case.domain, "difficulty": case.difficulty,
            "problem_statement": case.problem_statement,
            "status": "IN_PROGRESS" if open_id else "COMPLETED" if done else "NOT_STARTED",
            "attempt_id": open_id, "best_score": best,
        })
    return result


@router.post("/{case_id}/attempts")
def start_attempt(case_id: int, response: Response, user: User = Depends(require_student),
                  db: Session = Depends(get_db)):
    """Resume the unfinished attempt at this case, or start a new one."""
    case = db.get(Case, case_id)
    if case is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Case not found.")

    def unfinished():
        return db.scalar(select(CaseAttempt.id).join(Case).where(
            CaseAttempt.user_id == user.id, Case.title == case.title, CaseAttempt.status == "IN_PROGRESS")
            .order_by(CaseAttempt.id.desc()).limit(1))

    attempt_id = unfinished()
    if attempt_id is None:
        if not case.is_published:
            raise HTTPException(status.HTTP_409_CONFLICT, "This case is not available at the moment.")
        attempt = CaseAttempt(user_id=user.id, case_id=case.id, status="IN_PROGRESS")
        db.add(attempt)
        try:
            db.commit()
            attempt_id = attempt.id
            response.status_code = status.HTTP_201_CREATED
        except IntegrityError:  # a double click: the other request created it
            db.rollback()
            attempt_id = unfinished()
    return {"attempt_id": attempt_id}
