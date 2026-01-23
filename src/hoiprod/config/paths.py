from __future__ import annotations

import os
from typing import List


def equipment_dirs(game_dir: str, mod_dir: str | None = None) -> List[str]:
    paths = []
    if game_dir:
        paths.append(os.path.join(game_dir, "common", "units", "equipment"))
    if mod_dir:
        paths.append(os.path.join(mod_dir, "common", "units", "equipment"))
    return paths


def division_template_dirs(game_dir: str, mod_dir: str | None = None) -> List[str]:
    # Placeholder for future, not used in sanity subset
    paths = []
    if game_dir:
        paths.append(os.path.join(game_dir, "common", "division_templates"))
    if mod_dir:
        paths.append(os.path.join(mod_dir, "common", "division_templates"))
    return paths
