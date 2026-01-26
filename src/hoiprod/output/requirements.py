from __future__ import annotations

import argparse
from typing import Dict

from hoiprod.ingestion.loader import (
    load_templates_from_game,
    load_templates_from_file,  # legacy (equipment totals directly)
    load_equipment_costs_from_file,
    load_templates_from_structure_file,
    load_unit_defs,
    compute_template_width,
    set_disabled_warnings,
)
from hoiprod.output.report import (
    print_requirements as print_req,
    write_csv,
    print_goals,
    print_template_summaries,
)
from hoiprod.config.settings import SUPPORTED_ARCHETYPES


def requirements_cmd(args: argparse.Namespace) -> int:
    game_dir = args.game_dir
    mod_dir = args.mod_dir
    tpl_source = args.tpl_source
    templates_file = args.templates

    # Apply warnings filter early (GNU style --Wno-*)
    disabled = set()
    if getattr(args, "Wno_all", False):
        disabled.update({"unsupported_equipment", "unknown_unit_types"})
    if getattr(args, "Wno_unsupported_equipment", False):
        disabled.add("unsupported_equipment")
    if getattr(args, "Wno_unknown_unit_types", False):
        disabled.add("unknown_unit_types")
    set_disabled_warnings(disabled)

    # Supported set from costs (if provided)
    costs = load_equipment_costs_from_file(args.equip_costs) if args.equip_costs else {}
    supported_set = (set(costs.keys()) | set(SUPPORTED_ARCHETYPES)) if costs else None

    # Load templates
    if tpl_source == "file":
        # Prefer structure-driven file if flagged, else legacy equipment mapping
        if not templates_file:
            raise SystemExit("--templates is required when --tpl-source=file")
        if args.structure:
            templates = load_templates_from_structure_file(templates_file, game_dir, mod_dir, supported_archetypes=supported_set)
        else:
            templates = load_templates_from_file(templates_file)
    else:
        templates = load_templates_from_game(game_dir, mod_dir, supported_archetypes=supported_set)

    # Build demand from goals
    goals = args.goals
    if not goals:
        raise SystemExit("--goals is required")
    from hoiprod.output.cli import _load_goals  # reuse small helper
    goals_data = _load_goals(goals)

    # Print goals first
    print_goals(goals_data)

    demand: Dict[str, float] = {}
    for div in goals_data.get("divisions", []):
        tname = div["template"]
        count = float(div.get("count", 0))
        templ = templates.get(tname)
        if not templ:
            raise SystemExit(f"Template not found: {tname}")
        for arch, qty in templ.equipment_needs.items():
            demand[arch] = demand.get(arch, 0.0) + qty * count
    for arch, qty in goals_data.get("aircraft", {}).items():
        demand[arch] = demand.get(arch, 0.0) + float(qty)

    stockpile = {k: float(v) for k, v in goals_data.get("stockpile", {}).items()}

    # Emit summary rows: totals and net-after-stockpile
    rows = []
    for arch in sorted(demand.keys()):
        total = float(demand.get(arch, 0.0))
        sp = float(stockpile.get(arch, 0.0))
        rows.append({
            "type": arch,
            "cost_ic": float(costs.get(arch, 0.0)),
            "demand_total": total,
            "stockpile": sp,
            "need_total": max(0.0, total - sp),
        })

    # Totals summary
    print("")
    print("Total Requirements:")
    print_req(rows)
    if args.csv_out:
        write_csv(rows, args.csv_out)
        print(f"\nCSV written: {args.csv_out}")
    # Per-template breakdown
    unit_defs = load_unit_defs(game_dir, mod_dir, supported_archetypes=supported_set)
    unit_widths = {k: v.get("combat_width", 0.0) for k, v in unit_defs.items()}
    items = []
    for div in goals_data.get("divisions", []):
        tname = div["template"]
        count = int(div.get("count", 0))
        templ = templates.get(tname)
        if not templ:
            continue
        per_div = templ.equipment_needs
        ic_rows = []
        ic_sum = 0.0
        for arch, qty in sorted(per_div.items()):
            ic = float(costs.get(arch, 0.0)) * float(qty)
            ic_sum += ic
            ic_rows.append({
                "type": arch,
                "qty_per_div": float(qty),
                "qty_total": float(qty) * count,
                "ic_per_div": ic,
            })
        # share
        for r in ic_rows:
            r["ic_share_pct"] = (r["ic_per_div"] / ic_sum * 100.0) if ic_sum > 0 else 0.0
        width = compute_template_width(templ.structure, unit_widths) if templ.structure else 0.0
        items.append({
            "template": tname,
            "count": count,
            "width": width,
            "ic_per_div": ic_sum,
            "ic_total": ic_sum * count,
            "rows": ic_rows,
        })

    if items:
        print("")
        print("Per-template Details:")
        print_template_summaries(items)
    return 0
