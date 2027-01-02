"""XP, levels and badges (FR-10)."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import XP_PER_LEVEL, Achievement, Case, CaseAttempt, User, UserAchievement

MULTIPLIER = {"EASY": 1.0, "MEDIUM": 1.5, "HARD": 2.0}

ACHIEVEMENTS = [
    ("FIRST_CASE", "First Case Solved", "Complete your first case.", {"type": "cases_completed", "value": 1}),
    ("DATA_DETECTIVE", "Data Detective", "Get every calculation right in a case.",
     {"type": "criterion_full", "criterion": "ACCURACY"}),
    ("STRATEGIST", "Strategist", "Reach every target with your decisions.",
     {"type": "criterion_full", "criterion": "OUTCOME"}),
    ("SHARP_EYE", "Sharp Eye", "Get full marks for data interpretation in a case.",
     {"type": "criterion_full", "criterion": "INTERPRETATION"}),
    ("TOP_CONSULTANT", "Top Consultant", "Score 90 or more in a case.", {"type": "score_at_least", "value": 90}),
    ("HALFWAY", "Halfway There", "Complete five different cases.", {"type": "cases_completed", "value": 5}),
    ("ALL_TEN", "All Ten Cracked", "Complete all ten cases.", {"type": "cases_completed", "value": 10}),
]


def xp_for(score: float, previous_best: float, difficulty: str) -> int:
    """XP for the improvement over the previous best score, weighted by difficulty."""
    return int(max(0.0, score - previous_best) * MULTIPLIER[difficulty] + 0.5)


def previous_best(db: Session, attempt: CaseAttempt) -> float:
    """Best earlier score in this case. Versions of a case share a title and count as one case."""
    return db.scalar(
        select(func.max(CaseAttempt.final_score)).join(Case).where(
            CaseAttempt.user_id == attempt.user_id, Case.title == attempt.case.title,
            CaseAttempt.status == "EVALUATED", CaseAttempt.id != attempt.id)) or 0.0


def grant_badges(db: Session, attempt: CaseAttempt) -> None:
    held = set(db.scalars(select(UserAchievement.achievement_id).where(UserAchievement.user_id == attempt.user_id)))
    completed = db.scalar(select(func.count(func.distinct(Case.title))).select_from(CaseAttempt).join(Case).where(
        CaseAttempt.user_id == attempt.user_id, CaseAttempt.status == "EVALUATED"))
    full = {b.criterion for b in attempt.breakdown if b.marks >= b.max_marks}
    for badge in db.scalars(select(Achievement).order_by(Achievement.id)):
        rule = badge.criteria
        met = {"cases_completed": lambda: completed >= rule["value"],
               "criterion_full": lambda: rule["criterion"] in full,
               "score_at_least": lambda: attempt.final_score >= rule["value"]}[rule["type"]]()
        if met and badge.id not in held:
            db.add(UserAchievement(user_id=attempt.user_id, achievement_id=badge.id, awarded_at=attempt.submitted_at))


def reward(db: Session, attempt: CaseAttempt, user: User) -> None:
    """Add XP and badges for an attempt that has just been scored. The caller commits."""
    attempt.xp_awarded = xp_for(attempt.final_score, previous_best(db, attempt), attempt.case.difficulty)
    user.xp = User.xp + attempt.xp_awarded
    db.flush()  # so that this attempt counts towards the badges
    grant_badges(db, attempt)


def progress(db: Session, user: User) -> dict:
    """XP, level and every badge, with the date the student earned it or None."""
    earned = dict(db.execute(select(UserAchievement.achievement_id, UserAchievement.awarded_at)
                             .where(UserAchievement.user_id == user.id)).all())
    return {
        "xp": user.xp, "level": user.level, "level_xp": user.xp % XP_PER_LEVEL, "xp_per_level": XP_PER_LEVEL,
        "badges": [{"code": b.code, "name": b.name, "description": b.description, "earned_at": earned.get(b.id)}
                   for b in db.scalars(select(Achievement).order_by(Achievement.id))],
    }
