from __future__ import annotations

import argparse
import json
import os
from datetime import date
from typing import Dict

from hoiprod.config.settings import BASE_IC_PER_FACTORY_PER_DAY, SUPPORTED_ARCHETYPES
from hoiprod.ingestion.loader import (
    load_templates_from_file,
    load_templates_from_game,
    load_equipment_costs_from_file,
    set_disabled_warnings,
)
from hoiprod.output.list_units import list_units_impl, units_cmd
from hoiprod.output.requirements import requirements_cmd
from hoiprod.ir.template import Template
from hoiprod.planner.optimizer import allocate_factories, compute_daily_targets
from hoiprod.planner.simulator import simulate_production
from hoiprod.output.report import print_summary, write_csv
from hoiprod.utils.dates import parse_date, today_hoi4_epoch, days_between


def _load_goals(path: str | None) -> dict:
    if not path:
        return {}
    with open(path, "r", encoding="utf-8") as f:
        if path.endswith(('.yaml', '.yml')):
            try:
                import yaml  # type: ignore
            except Exception as e:
                raise RuntimeError("YAML goals file requested but PyYAML not installed") from e
            return yaml.safe_load(f)
        return json.load(f)


def plan_cmd(args: argparse.Namespace) -> int:
    game_dir = args.game_dir
    mod_dir = args.mod_dir
    tpl_source = args.tpl_source
    templates_file = args.templates
    goals_file = args.goals
    csv_out = args.csv_out

    # If only listing units, do not run planning.
    if getattr(args, "list_units", False):
        costs = load_equipment_costs_from_file(args.equip_costs) if args.equip_costs else None
        return list_units_impl(game_dir, mod_dir, only_supported=True, supported_from_costs=costs)

    # Apply warnings filter (GNU style --Wno-*)
    disabled = set()
    if getattr(args, "Wno_all", False):
        disabled.update({"unsupported_equipment", "unknown_unit_types"})
    if getattr(args, "Wno_unsupported_equipment", False):
        disabled.add("unsupported_equipment")
    if getattr(args, "Wno_unknown_unit_types", False):
        disabled.add("unknown_unit_types")
    set_disabled_warnings(disabled)

    goals = _load_goals(goals_file)

    deadline_s = args.deadline or goals.get("deadline")
    if not deadline_s:
        raise SystemExit("--deadline or goals.deadline is required (YYYY-MM-DD)")
    deadline = parse_date(deadline_s)

    start_date = today_hoi4_epoch()
    days = days_between(start_date, deadline)

    total_mils = float(args.mil or goals.get("mil", 0))
    base_ic = float(args.base_ic or goals.get("base_ic", BASE_IC_PER_FACTORY_PER_DAY))

    if tpl_source == "file":
        if not templates_file:
            raise SystemExit("--templates is required when --tpl-source=file")
        templates = load_templates_from_file(templates_file)
    else:
        # Supported 集合以成本表为准（若提供）
        costs_for_support = load_equipment_costs_from_file(args.equip_costs) if args.equip_costs else None
        supported_set = None
        if costs_for_support:
            supported_set = set(costs_for_support.keys()) | set(SUPPORTED_ARCHETYPES)
        templates = load_templates_from_game(game_dir, mod_dir, supported_archetypes=supported_set)

    # Goals: divisions and aircraft
    demand: Dict[str, float] = {}
    for div in goals.get("divisions", []):
        tname = div["template"]
        count = float(div["count"]) if "count" in div else 0.0
        templ = templates.get(tname)
        if not templ:
            raise SystemExit(f"Template not found: {tname}")
        for arch, qty in templ.equipment_needs.items():
            demand[arch] = demand.get(arch, 0.0) + qty * count
    for arch, qty in goals.get("aircraft", {}).items():
        demand[arch] = demand.get(arch, 0.0) + float(qty)

    stockpile = {k: float(v) for k, v in goals.get("stockpile", {}).items()}

    # Load equipment costs from file (hand-authored)
    cost_ic = load_equipment_costs_from_file(args.equip_costs)
    missing = sorted([arch for arch in demand.keys() if arch not in cost_ic])
    if missing:
        print(f"Warning: missing equipment cost for archetypes in {args.equip_costs}: {', '.join(missing)}")

    needed_per_day = compute_daily_targets(demand, stockpile, days)
    allocation = allocate_factories(needed_per_day, cost_ic, total_mils, base_ic_per_day=base_ic)
    predicted = simulate_production(allocation, cost_ic, days, base_ic_per_day=base_ic)

    rows = []
    for arch in sorted(demand.keys() | predicted.keys() | allocation.keys()):
        d_total = float(demand.get(arch, 0.0))
        sp = float(stockpile.get(arch, 0.0))
        need_total = max(0.0, d_total - sp)
        row = {
            "type": arch,
            "cost_ic": float(cost_ic.get(arch, 0.0)),
            "demand_total": d_total,
            "stockpile": sp,
            "need_total": need_total,
            "need_per_day": float(needed_per_day.get(arch, 0.0)),
            "factories": float(allocation.get(arch, 0.0)),
            "predicted_total": float(predicted.get(arch, 0.0)),
            "deficit": max(0.0, need_total - float(predicted.get(arch, 0.0))),
        }
        rows.append(row)

    print_summary(rows)
    if csv_out:
        write_csv(rows, csv_out)
        print(f"\nCSV written: {csv_out}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="hoiprod", description="HOI4 BlackICE production planner (sanity subset)")
    sub = p.add_subparsers(dest="cmd")

    plan = sub.add_parser("plan", help="Compute allocation and production to deadline")
    plan.add_argument("--game-dir", required=True, help="Path to base game directory")
    plan.add_argument("--mod-dir", required=False, help="Path to mod directory (BlackICE)")
    plan.add_argument("--tpl-source", choices=["game", "file"], default="game", help="Template source: use game/mod division templates or a file")
    plan.add_argument("--templates", required=False, help="Templates YAML/JSON file (when --tpl-source=file)")
    plan.add_argument("--equip-costs", required=True, help="Equipment costs YAML/JSON: archetype -> build_cost_ic")
    plan.add_argument("--list-units", action="store_true", help="List supported unit types and exit")
    plan.add_argument("--goals", required=True, help="Goals JSON/YAML: divisions/aircraft/stockpile")
    plan.add_argument("--deadline", required=False, help="YYYY-MM-DD (overrides goals.deadline)")
    plan.add_argument("--mil", required=False, type=float, help="Total military factories (overrides goals.mil)")
    plan.add_argument("--base-ic", required=False, type=float, help="IC per factory per day (default 4.5)")
    plan.add_argument("--csv-out", required=False, help="Write CSV summary to path")
    plan.add_argument("--Wno-unsupported-equipment", dest="Wno_unsupported_equipment", action="store_true", help="Disable warnings for unsupported equipment in units")
    plan.add_argument("--Wno-unknown-unit-types", dest="Wno_unknown_unit_types", action="store_true", help="Disable warnings for unknown unit types in templates")
    plan.add_argument("--Wno-all", dest="Wno_all", action="store_true", help="Disable all warnings controllable via Wno")
    plan.set_defaults(func=plan_cmd)

    # Units listing as standalone subcommand
    units = sub.add_parser("list-units", help="List unit types (hierarchical)")
    units.add_argument("--game-dir", required=True, help="Path to base game directory")
    units.add_argument("--mod-dir", required=False, help="Path to mod directory (BlackICE)")
    units.add_argument("--all", action="store_true", help="Include units without supported equipment mapping")
    units.add_argument("--equip-costs", required=False, help="Equipment costs file to define supported equipment set")
    units.add_argument("--Wno-unsupported-equipment", dest="Wno_unsupported_equipment", action="store_true", help="Disable warnings for unsupported equipment in units")
    units.add_argument("--Wno-unknown-unit-types", dest="Wno_unknown_unit_types", action="store_true", help="Disable warnings for unknown unit types in templates")
    units.add_argument("--Wno-all", dest="Wno_all", action="store_true", help="Disable all warnings controllable via Wno")
    units.set_defaults(func=units_cmd)

    # Requirements: compute equipment totals for goals without planning
    req = sub.add_parser("requirements", help="Compute equipment requirements for goals without planning")
    req.add_argument("--game-dir", required=True, help="Path to base game directory")
    req.add_argument("--mod-dir", required=False, help="Path to mod directory (BlackICE)")
    req.add_argument("--tpl-source", choices=["game", "file"], default="game", help="Template source: game/mod or file")
    req.add_argument("--templates", required=False, help="Templates structure file (YAML/JSON) when --tpl-source=file")
    req.add_argument("--structure", action="store_true", help="Interpret --templates as structure (battalions/support)")
    req.add_argument("--equip-costs", required=False, help="Equipment costs file to define supported equipment set")
    req.add_argument("--goals", required=True, help="Goals JSON/YAML: divisions/aircraft/stockpile")
    req.add_argument("--csv-out", required=False, help="Write CSV summary to path")
    req.add_argument("--Wno-unsupported-equipment", dest="Wno_unsupported_equipment", action="store_true", help="Disable warnings for unsupported equipment in units")
    req.add_argument("--Wno-unknown-unit-types", dest="Wno_unknown_unit_types", action="store_true", help="Disable warnings for unknown unit types in templates")
    req.add_argument("--Wno-all", dest="Wno_all", action="store_true", help="Disable all warnings controllable via Wno")
    req.set_defaults(func=requirements_cmd)
    return p


def main(argv: list[str] | None = None) -> int:
    p = build_parser()
    args = p.parse_args(argv)
    if not hasattr(args, "func"):
        p.print_help()
        return 2
    return args.func(args)




if __name__ == "__main__":
    raise SystemExit(main())
