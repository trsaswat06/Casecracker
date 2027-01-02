"""The curated fictional cases, in library order. Each module defines a CASE dictionary."""

from importlib import import_module

CASE_MODULES = ["case01_cafe_crisis"]


def all_cases() -> list[dict]:
    return [import_module(f".{name}", __name__).CASE for name in CASE_MODULES]
