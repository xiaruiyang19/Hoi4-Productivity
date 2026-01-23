from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict


@dataclass
class DivisionStructure:
    battalions: Dict[str, int] = field(default_factory=dict)  # unit_type -> count
    support: Dict[str, int] = field(default_factory=dict)  # unit_type -> count


@dataclass
class Template:
    name: str
    equipment_needs: Dict[str, float] = field(default_factory=dict)  # archetype -> count per division
    structure: DivisionStructure | None = None
