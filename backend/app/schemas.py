"""Request bodies. Responses are built in the routers and services."""

import re
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Register(Body):
    name: Name
    email: EmailStr
    password: str = Field(max_length=128)

    @field_validator("email")
    @classmethod
    def lower(cls, value: str) -> str:
        return value.lower()

    @field_validator("password")
    @classmethod
    def strong(cls, value: str) -> str:
        if len(value) < 8 or not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
            raise ValueError("Use at least 8 characters, with a letter and a number.")
        return value


class Login(Body):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)


class SaveAnswer(Body):
    challenge_id: int
    value: Any


class Simulate(Body):
    option_ids: list[int] = Field(max_length=50)


class Recommend(Body):
    problem_choice: str = Field(min_length=1, max_length=40)
    evidence_ids: list[int] = Field(min_length=1, max_length=50)
    root_cause_choice: str = Field(min_length=1, max_length=40)
    solution_option_id: int
    expected_impact: dict[str, Literal["UP", "DOWN", "SAME"]]
    justification: Annotated[str, StringConstraints(strip_whitespace=True, min_length=30, max_length=4000)]


class Filter(Body):
    column: str = Field(max_length=80)
    op: Literal["==", "!=", ">", ">=", "<", "<=", "in", "contains"]
    value: str | float | list[str | float]


Filters = Annotated[list[Filter], Field(max_length=20)]
Agg = Literal["sum", "mean", "median", "min", "max", "count", "nunique", "ratio"]


class TableQuery(Body):
    filters: Filters = []
    sort: str | None = None
    descending: bool = False
    page: int = Field(1, ge=1, le=100_000)
    page_size: int = Field(25, ge=1, le=100)


class ChartQuery(Body):
    filters: Filters = []
    kind: Literal["bar", "line", "pie", "scatter"]
    x: str
    y: str | None = None
    agg: Agg = "sum"
    denominator: str | None = None


class Measure(Body):
    agg: Agg
    column: str | None = None
    denominator: str | None = None


class SummaryQuery(Body):
    filters: Filters = []
    group_by: str | None = None
    measures: list[Measure] = Field(min_length=1, max_length=6)


class ChangeQuery(Body):
    filters: Filters = []
    column: str
    agg: Literal["sum", "mean", "median", "min", "max", "count", "nunique"] = "sum"
    period: str
    start: str | float
    end: str | float
