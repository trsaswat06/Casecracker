"""Interactive Data Lab: filters, tables, charts, summaries and KPIs (FR-05).

Every function works on a fresh DataFrame, so source data is never altered.
"""

import math

import numpy as np
import pandas as pd

from . import formula

NUMBER_AGGS = ("sum", "mean", "median", "min", "max")
AGGS = (*NUMBER_AGGS, "count", "nunique")
MAX_GROUPS = {"bar": 60, "line": 400, "pie": 6}
MAX_SCATTER = 1000


class DataLabError(ValueError):
    """The request does not fit the dataset. The message is shown to the user."""


def frame(dataset) -> pd.DataFrame:
    df = pd.DataFrame(dataset.rows, columns=[c["name"] for c in dataset.columns_schema])
    for column in dataset.columns_schema:
        if column["type"] == "number":
            df[column["name"]] = pd.to_numeric(df[column["name"]], errors="coerce")
        else:
            df[column["name"]] = df[column["name"]].astype(object)
    return df


def need_column(df: pd.DataFrame, name: str | None, number: bool = False) -> str:
    if name not in df.columns:
        raise DataLabError(f"This dataset has no column '{name}'.")
    if number and not pd.api.types.is_numeric_dtype(df[name]):
        raise DataLabError(f"'{name}' is not a number column.")
    return name


def apply_filters(df: pd.DataFrame, filters: list[dict]) -> pd.DataFrame:
    for f in filters:
        column = df[need_column(df, f.get("column"))]
        op, value = f.get("op"), f.get("value")
        numeric = pd.api.types.is_numeric_dtype(column)
        if op == "in":
            if not isinstance(value, list):
                raise DataLabError("An 'in' filter needs a list of values.")
            mask = column.isin(value)
        elif op == "contains":
            mask = column.astype(str).str.contains(str(value), case=False, regex=False)
        else:
            if numeric:
                try:
                    value = float(value)
                except (TypeError, ValueError):
                    raise DataLabError(f"'{f['column']}' needs a number to filter by.") from None
            else:
                # Text and ISO dates compare correctly as strings.
                column, value = column.astype(str), str(value)
            compare = {"==": column.eq, "!=": column.ne, ">": column.gt, ">=": column.ge,
                       "<": column.lt, "<=": column.le}.get(op)
            if compare is None:
                raise DataLabError(f"Unknown filter '{op}'.")
            mask = compare(value)
        df = df[mask]
    return df


def clean(value):
    """Turn a pandas/numpy value into plain JSON (NaN becomes null)."""
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float):
        return None if not math.isfinite(value) else round(value, 6)
    return value


def records(df: pd.DataFrame) -> list[dict]:
    return [{k: clean(v) for k, v in row.items()} for row in df.to_dict("records")]


def table(df: pd.DataFrame, filters, sort=None, descending=False, page=1, page_size=25) -> dict:
    df = apply_filters(df, filters)
    if sort:
        df = df.sort_values(need_column(df, sort), ascending=not descending, kind="stable", na_position="last")
    start = (page - 1) * page_size
    return {"total": len(df), "page": page, "page_size": page_size, "rows": records(df.iloc[start:start + page_size])}


def aggregate(df: pd.DataFrame, column: str | None, agg: str) -> float | None:
    if agg not in AGGS:
        raise DataLabError(f"Unknown calculation '{agg}'.")
    if agg == "count":
        return len(df)
    series = df[need_column(df, column, number=agg in NUMBER_AGGS)]
    if series.empty:
        return None
    return clean(getattr(series, agg)())


def ratio(df: pd.DataFrame, numerator: str, denominator: str) -> float | None:
    bottom = df[need_column(df, denominator, number=True)].sum()
    top = df[need_column(df, numerator, number=True)].sum()
    return clean(top / bottom) if bottom else None


def measure(df: pd.DataFrame, m: dict) -> float | None:
    if m["agg"] == "ratio":
        return ratio(df, m.get("column"), m.get("denominator"))
    return aggregate(df, m.get("column"), m["agg"])


def groups(df: pd.DataFrame, by: str):
    """Groups in order of first appearance for text, or sorted for numbers."""
    is_number = pd.api.types.is_numeric_dtype(df[need_column(df, by)])
    return df.groupby(by, sort=is_number, dropna=False)


def summary(df: pd.DataFrame, filters, group_by: str, measures: list[dict]) -> list[dict]:
    df = apply_filters(df, filters)
    if df.empty:
        need_column(df, group_by)
        return []
    return [{"group": clean(key), "values": [measure(part, m) for m in measures]} for key, part in groups(df, group_by)]


def chart(df: pd.DataFrame, filters, kind: str, x: str, y: str | None, agg: str,
          denominator: str | None = None) -> dict:
    df = apply_filters(df, filters)
    if kind == "scatter":
        need_column(df, x, number=True)
        need_column(df, y, number=True)
        points = df[[x, y]].dropna() if x != y else df[[x]].dropna()
        return {"points": [{"x": clean(a), "y": clean(b)} for a, b in zip(points[x][:MAX_SCATTER], points[y][:MAX_SCATTER])],
                "truncated": len(points) > MAX_SCATTER}
    result = [{"x": g["group"], "y": g["values"][0]}
              for g in summary(df, [], x, [{"agg": agg, "column": y, "denominator": denominator}])]
    if kind == "pie":
        if agg not in ("sum", "count"):
            raise DataLabError("A pie chart shows parts of a whole, so it needs a sum or a count.")
        if any((p["y"] or 0) < 0 for p in result):
            raise DataLabError("A pie chart cannot show negative values.")
        result.sort(key=lambda p: -(p["y"] or 0))
        if len(result) > 6:
            rest = result[5:]
            result = result[:5] + [{"x": f"Other ({len(rest)})", "y": clean(float(sum(p["y"] or 0 for p in rest)))}]
    return {"points": result[:MAX_GROUPS[kind]], "truncated": len(result) > MAX_GROUPS[kind]}


def percent_change(df: pd.DataFrame, filters, column: str, agg: str, period: str, start, end) -> dict:
    df = apply_filters(df, filters)
    before = aggregate(apply_filters(df, [{"column": period, "op": "==", "value": start}]), column, agg)
    after = aggregate(apply_filters(df, [{"column": period, "op": "==", "value": end}]), column, agg)
    change = None if not before or after is None else clean((after - before) / abs(before) * 100)
    return {"before": before, "after": after, "value": change}


# --- Expected answers -------------------------------------------------------

def expected_value(spec: dict, load_dataset) -> float:
    """Work out a numeric answer from the case data (SRS 2.4.4 A).

    spec = {"value": 12.5}, or
           {"vars": {"a": {"dataset", "agg", "column", "where"}}, "expr": "a / b * 100"}
    `column` can itself be a row-by-row formula such as "price * units".
    load_dataset(name) returns a DataFrame.
    """
    if spec.get("value") is not None:
        return float(spec["value"])
    values = {}
    for name, var in (spec.get("vars") or {}).items():
        try:
            df = apply_filters(load_dataset(var.get("dataset")), var.get("where") or [])
            column = var.get("column")
            if var.get("agg") != "count" and column not in df.columns:
                df = df.assign(_calc=formula.evaluate(column or "", {c: df[c] for c in df.columns}))
                column = "_calc"
            values[name] = aggregate(df, column, var.get("agg"))
        except DataLabError as error:
            raise formula.FormulaError(f"{name}: {error}") from None
        if values[name] is None:
            raise formula.FormulaError(f"{name}: no rows match.")
    return formula.evaluate_number(spec.get("expr") or "", values)
