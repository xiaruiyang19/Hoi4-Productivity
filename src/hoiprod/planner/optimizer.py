from __future__ import annotations

from typing import Dict

from hoiprod.config.settings import BASE_IC_PER_FACTORY_PER_DAY
from hoiprod.utils.math import safe_div


def compute_daily_targets(total_demand: Dict[str, float], stockpile: Dict[str, float], days: int) -> Dict[str, float]:
    need_per_type: Dict[str, float] = {}
    for t, qty in total_demand.items():
        sp = float(stockpile.get(t, 0.0))
        need = max(0.0, float(qty) - sp)
        need_per_type[t] = safe_div(need, days, default=0.0) if days > 0 else need
    return need_per_type


def allocate_factories(required_per_day: Dict[str, float], cost_ic: Dict[str, float], total_factories: float, base_ic_per_day: float | None = None) -> Dict[str, float]:
    """Allocate factories proportionally to required IC/day.

    required_per_day: archetype -> units/day
    cost_ic: archetype -> cost per unit
    returns archetype -> assigned factories (float)
    """
    if base_ic_per_day is None:
        base_ic_per_day = BASE_IC_PER_FACTORY_PER_DAY

    ic_need = {t: required_per_day.get(t, 0.0) * cost_ic.get(t, 0.0) for t in required_per_day.keys()}
    total_ic = sum(ic_need.values())
    if total_ic <= 0:
        return {t: 0.0 for t in required_per_day.keys()}
    alloc = {t: total_factories * safe_div(ic, total_ic, 0.0) for t, ic in ic_need.items()}
    return alloc
