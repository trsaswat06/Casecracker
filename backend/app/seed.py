"""Load the built-in cases and create the first administrator.

Run with `python -m app.seed`. It is safe to run on every deployment: cases that
already exist and existing accounts are left alone.
"""

import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import get_settings
from .content import all_cases
from .db import SessionLocal
from .models import Case, Challenge, Dataset, DecisionOption, Evidence, SimulationRule, User
from .security import hash_password
from .services.case_check import check_case
from .services.evaluation import DEFAULT_WEIGHTS

log = logging.getLogger("casecracker.seed")


def add_case(db: Session, content: dict) -> Case:
    """Save one case and publish it, if it passes every check."""
    fields = ("title", "domain", "difficulty", "scenario", "problem_statement", "baseline")
    case = Case(**{f: content[f] for f in fields}, rubric={"weights": DEFAULT_WEIGHTS} | content["rubric"],
                is_published=False)
    case.datasets = [Dataset(**d) for d in content["datasets"]]
    case.evidence = [Evidence(**e) for e in content["evidence"]]
    case.options = [DecisionOption(**{k: v for k, v in o.items() if k != "rules"},
                                   rules=[SimulationRule(**r) for r in o["rules"]]) for o in content["options"]]
    db.add(case)
    db.flush()  # gives the datasets their ids
    dataset_ids = {d.name: d.id for d in case.datasets}
    case.challenges = [Challenge(**{k: v for k, v in q.items() if k != "dataset"},
                                 dataset_id=dataset_ids[q["dataset"]] if q["dataset"] else None)
                       for q in content["challenges"]]
    problems = check_case(case)
    if problems:
        raise ValueError(f"{case.title}: " + " ".join(problems))
    case.is_published = True
    db.flush()
    return case


def seed_cases(db: Session) -> None:
    existing = set(db.scalars(select(Case.title)))
    for content in all_cases():
        if content["title"] not in existing:
            add_case(db, content)
            log.info("Added case: %s", content["title"])
    db.commit()


def seed_admin(db: Session) -> None:
    settings = get_settings()
    if db.scalar(select(func.count()).select_from(User).where(User.role == "ADMIN")):
        return
    if not settings.admin_email or not settings.admin_password:
        log.warning("No administrator created. Set ADMIN_EMAIL and ADMIN_PASSWORD and run this again.")
        return
    if len(settings.admin_password) < 8:
        raise ValueError("ADMIN_PASSWORD needs at least 8 characters.")
    db.add(User(name=settings.admin_name, email=settings.admin_email.strip().lower(),
                password_hash=hash_password(settings.admin_password), role="ADMIN"))
    db.commit()
    log.info("Created the first administrator.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    with SessionLocal() as session:
        # One seeder at a time, when several instances start together.
        session.execute(select(func.pg_advisory_lock(724001)))
        seed_cases(session)
        seed_admin(session)
