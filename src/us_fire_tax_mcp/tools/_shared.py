"""Shared helpers for the five tool wrappers."""
from __future__ import annotations

import math
from typing import Any


class ToolInputError(ValueError):
    """Raised when tool input is semantically invalid (not a schema violation)."""


def clean_json(value: Any) -> Any:
    """Recursively convert non-finite floats to None so output is strict JSON."""
    if isinstance(value, float):
        if math.isinf(value) or math.isnan(value):
            return None
        return value
    if isinstance(value, dict):
        return {k: clean_json(v) for k, v in value.items()}
    if isinstance(value, list):
        return [clean_json(v) for v in value]
    if isinstance(value, tuple):
        return [clean_json(v) for v in value]
    return value


def num_or_none(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, float) and (math.isinf(value) or math.isnan(value)):
        return None
    return value


def pick(d: dict, keys) -> dict:
    return {k: d.get(k) for k in keys}


def require_finite(value: float, name: str) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        raise ToolInputError(f"{name} must be a finite number")
    return float(value)
