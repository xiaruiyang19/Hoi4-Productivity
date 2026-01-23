from __future__ import annotations

from typing import Dict

from hoiprod.config.settings import BASE_IC_PER_FACTORY_PER_DAY


def simulate_production(assign_factories: Dict[str, float], cost_ic: Dict[str, float], days: int, base_ic_per_day: float | None = None) -> Dict[str, float]:
    if base_ic_per_day is None:
        base_ic_per_day = BASE_IC_PER_FACTORY_PER_DAY
    out: Dict[str, float] = {}
    for t, f in assign_factories.items():
        c = cost_ic.get(t, 0.0)
        if c <= 0 or f <= 0 or days <= 0:
            out[t] = 0.0
        else:
            out[t] = f * base_ic_per_day * days / c
    return out
