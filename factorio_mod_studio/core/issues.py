"""Shared validation issue type."""

from dataclasses import dataclass


@dataclass
class Issue:
    severity: str  # "error" | "warning" | "ok"
    asset: str
    message: str
