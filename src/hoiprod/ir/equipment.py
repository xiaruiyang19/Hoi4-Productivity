from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Equipment:
    key: str
    archetype: str
    cost_ic: float
    name: str | None = None
