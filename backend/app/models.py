"""Database tables (SRS section 2.11).

Additions to the SRS schema, and why:
- users.is_active: FR-13.1 lets an administrator deactivate a user.
- cases.version: section 2.12 releases a changed case as a new record, so the
  title is unique per version, and only one version of a title is published.
- simulation rules, rubric etc. refer to decision options by label, which is
  unique inside a case, so that a copied case keeps working.
- cases.story and case_attempts.review: the client's messages and the partner
  review, which the SRS does not describe.
- login_failures: login is limited to 5 failures per 15 minutes (NFR-01), and
  the count has to be shared by all API instances (NFR-05).
"""

from datetime import datetime

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, Text,
    UniqueConstraint, false, func, text, true,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def one_of(column: str, *values: str) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def fk(target: str, ondelete: str, **kwargs) -> Mapped[int]:
    return mapped_column(ForeignKey(target, ondelete=ondelete), **kwargs)


XP_PER_LEVEL = 250


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(one_of("role", "STUDENT", "ADMIN"), name="ck_users_role"),
        CheckConstraint("xp >= 0", name="ck_users_xp"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(10), default="STUDENT")
    xp: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    @property
    def level(self) -> int:
        return 1 + self.xp // XP_PER_LEVEL


class LoginFailure(Base):
    __tablename__ = "login_failures"
    __table_args__ = (Index("ix_login_failures_email_at", "email", "at"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Case(Base):
    __tablename__ = "cases"
    __table_args__ = (
        UniqueConstraint("title", "version", name="uq_cases_title_version"),
        Index("uq_cases_published_title", "title", unique=True, postgresql_where=text("is_published")),
        CheckConstraint(one_of("difficulty", "EASY", "MEDIUM", "HARD"), name="ck_cases_difficulty"),
        CheckConstraint("version >= 1", name="ck_cases_version"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    domain: Mapped[str] = mapped_column(String(80))
    difficulty: Mapped[str] = mapped_column(String(10))
    scenario: Mapped[str] = mapped_column(Text)
    problem_statement: Mapped[str] = mapped_column(Text)
    baseline: Mapped[dict] = mapped_column(JSONB, default=dict)
    rubric: Mapped[dict] = mapped_column(JSONB, default=dict)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # {client, client_role, opening, endings: {good, mixed, poor}}
    story: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")

    datasets: Mapped[list["Dataset"]] = relationship(
        order_by="Dataset.id", cascade="all, delete-orphan", passive_deletes=True)
    evidence: Mapped[list["Evidence"]] = relationship(
        order_by="Evidence.id", cascade="all, delete-orphan", passive_deletes=True)
    challenges: Mapped[list["Challenge"]] = relationship(
        order_by="Challenge.id", cascade="all, delete-orphan", passive_deletes=True)
    options: Mapped[list["DecisionOption"]] = relationship(
        order_by="DecisionOption.id", cascade="all, delete-orphan", passive_deletes=True)


class Dataset(Base):
    __tablename__ = "datasets"
    __table_args__ = (UniqueConstraint("case_id", "name", name="uq_datasets_case_name"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = fk("cases.id", "CASCADE")
    name: Mapped[str] = mapped_column(String(80))
    columns_schema: Mapped[list] = mapped_column(JSONB)  # [{name, label, type, unit}]
    rows: Mapped[list] = mapped_column(JSONB, deferred=True)  # [{column: value}]


class Evidence(Base):
    __tablename__ = "evidence"
    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = fk("cases.id", "CASCADE", index=True)
    title: Mapped[str] = mapped_column(String(120))
    type: Mapped[str] = mapped_column(String(40))
    content: Mapped[str] = mapped_column(Text)
    is_key: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())


class Challenge(Base):
    __tablename__ = "challenges"
    __table_args__ = (
        CheckConstraint(one_of("type", "NUMERIC", "MCQ", "MULTI_SELECT"), name="ck_challenges_type"),
        CheckConstraint(one_of("category", "INTERPRETATION", "CALCULATION"), name="ck_challenges_category"),
        CheckConstraint("marks > 0", name="ck_challenges_marks"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = fk("cases.id", "CASCADE", index=True)
    dataset_id: Mapped[int | None] = fk("datasets.id", "RESTRICT", nullable=True)
    type: Mapped[str] = mapped_column(String(20))
    category: Mapped[str] = mapped_column(String(20))
    prompt: Mapped[str] = mapped_column(Text)
    options: Mapped[dict] = mapped_column(JSONB, default=dict)  # {choices: [{id, text}]} or {unit}
    answer_spec: Mapped[dict] = mapped_column(JSONB, default=dict)  # never sent to students
    marks: Mapped[float] = mapped_column(Float)


class DecisionOption(Base):
    __tablename__ = "decision_options"
    __table_args__ = (
        UniqueConstraint("case_id", "label", name="uq_options_case_label"),
        CheckConstraint("cost >= 0", name="ck_options_cost"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = fk("cases.id", "CASCADE")
    group_code: Mapped[str] = mapped_column(String(60))
    label: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    cost: Mapped[float] = mapped_column(Float, default=0)
    rules: Mapped[list["SimulationRule"]] = relationship(
        order_by="SimulationRule.priority", cascade="all, delete-orphan", passive_deletes=True)


class SimulationRule(Base):
    __tablename__ = "simulation_rules"
    __table_args__ = (
        UniqueConstraint("option_id", "priority", name="uq_rules_option_priority"),
        CheckConstraint(one_of("operator", "ADD", "MULTIPLY", "SET"), name="ck_rules_operator"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    option_id: Mapped[int] = fk("decision_options.id", "CASCADE")
    metric: Mapped[str] = mapped_column(String(40))
    operator: Mapped[str] = mapped_column(String(10))
    value: Mapped[float] = mapped_column(Float)
    condition: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True), nullable=True)
    priority: Mapped[int] = mapped_column(Integer, default=1)


class CaseAttempt(Base):
    __tablename__ = "case_attempts"
    __table_args__ = (
        CheckConstraint(one_of("status", "IN_PROGRESS", "SUBMITTED", "EVALUATED"), name="ck_attempts_status"),
        CheckConstraint("final_score BETWEEN 0 AND 100", name="ck_attempts_score"),
        CheckConstraint("xp_awarded >= 0", name="ck_attempts_xp"),
        Index("uq_attempts_one_open", "user_id", "case_id", unique=True,
              postgresql_where=text("status = 'IN_PROGRESS'")),
        Index("ix_attempts_user_status", "user_id", "status"),
        Index("ix_attempts_case", "case_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = fk("users.id", "RESTRICT")
    case_id: Mapped[int] = fk("cases.id", "RESTRICT")
    status: Mapped[str] = mapped_column(String(20), default="IN_PROGRESS")
    outcome: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True), nullable=True)
    final_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    xp_awarded: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # The latest partner review of the answers: {used, open}
    review: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    case: Mapped[Case] = relationship()
    user: Mapped[User] = relationship()
    answers: Mapped[list["Answer"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    decisions: Mapped[list["AttemptDecision"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    recommendation: Mapped["Recommendation | None"] = relationship(
        cascade="all, delete-orphan", passive_deletes=True)
    breakdown: Mapped[list["ScoreBreakdown"]] = relationship(
        order_by="ScoreBreakdown.id", cascade="all, delete-orphan", passive_deletes=True)


class Answer(Base):
    __tablename__ = "answers"
    __table_args__ = (
        UniqueConstraint("attempt_id", "challenge_id", name="uq_answers_attempt_challenge"),
        CheckConstraint("marks_awarded >= 0", name="ck_answers_marks"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    attempt_id: Mapped[int] = fk("case_attempts.id", "CASCADE")
    challenge_id: Mapped[int] = fk("challenges.id", "RESTRICT")
    response: Mapped[dict] = mapped_column(JSONB)  # {"value": number | choice id | [choice ids]}
    marks_awarded: Mapped[float | None] = mapped_column(Float, nullable=True)


class AttemptDecision(Base):
    __tablename__ = "attempt_decisions"
    attempt_id: Mapped[int] = fk("case_attempts.id", "CASCADE", primary_key=True)
    option_id: Mapped[int] = fk("decision_options.id", "RESTRICT", primary_key=True)
    selected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    option: Mapped[DecisionOption] = relationship()


class Recommendation(Base):
    __tablename__ = "recommendations"
    id: Mapped[int] = mapped_column(primary_key=True)
    attempt_id: Mapped[int] = fk("case_attempts.id", "CASCADE", unique=True)
    problem_choice: Mapped[str] = mapped_column(String(40))
    evidence_ids: Mapped[list] = mapped_column(JSONB)
    root_cause_choice: Mapped[str] = mapped_column(String(40))
    solution: Mapped[str] = mapped_column(String(120))  # label of the lead strategy
    expected_impact: Mapped[dict] = mapped_column(JSONB)  # {metric: UP | DOWN | SAME}
    justification: Mapped[str] = mapped_column(Text)


class ScoreBreakdown(Base):
    __tablename__ = "score_breakdowns"
    __table_args__ = (
        UniqueConstraint("attempt_id", "criterion", name="uq_breakdown_attempt_criterion"),
        CheckConstraint("marks >= 0 AND marks <= max_marks", name="ck_breakdown_marks"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    attempt_id: Mapped[int] = fk("case_attempts.id", "CASCADE")
    criterion: Mapped[str] = mapped_column(String(20))
    max_marks: Mapped[float] = mapped_column(Float)
    marks: Mapped[float] = mapped_column(Float)
    feedback: Mapped[str] = mapped_column(Text)


class Achievement(Base):
    __tablename__ = "achievements"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(String(200))
    criteria: Mapped[dict] = mapped_column(JSONB)


class UserAchievement(Base):
    __tablename__ = "user_achievements"
    user_id: Mapped[int] = fk("users.id", "CASCADE", primary_key=True)
    achievement_id: Mapped[int] = fk("achievements.id", "CASCADE", primary_key=True)
    awarded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    achievement: Mapped[Achievement] = relationship()
