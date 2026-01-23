from __future__ import annotations

# Simplified linear production model constant (IC per factory per day)
BASE_IC_PER_FACTORY_PER_DAY: float = 4.5

# Supported archetypes for sanity subset
SUPPORTED_ARCHETYPES = {
    "infantry_equipment",
    "support_equipment",
    "artillery_equipment",
    "motorized_equipment",
    "light_tank_equipment",
    "fighter_equipment",
    "CAS_equipment",
}
