from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import require_student
from ..services import gamification

router = APIRouter(prefix="/progress", tags=["Progress"])


@router.get("")
def my_progress(user: User = Depends(require_student), db: Session = Depends(get_db)):
    return gamification.progress(db, user)
