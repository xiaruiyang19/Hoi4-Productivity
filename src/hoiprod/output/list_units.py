from __future__ import annotations

import argparse
from typing import Dict

from hoiprod.ingestion.loader import (
    enumerate_units,
    load_equipment_costs_from_file,
)


_GROUP_CN = {
    "frontline": "前线部队",
    "support": "支援连",
}

_FRONTLINE_FAMILY_CN = {
    "infantry": "步兵",
    "armour": "装甲",
    "artillery": "炮兵",
    "cavalry": "骑兵",
    "other": "其他",
}

_TRANSPORT_CN = {
    "mechanized_equipment": "机械化",
    "recon_mot_equipment": "摩托车",
    "motorized_equipment": "摩托化",
    "motorized_lia_equipment": "汽车",
    "horse_equipment": "畜力",
    "bicycle_equipment": "自行车",
}

_SUPPORT_PARENT_CN = {
    # 常见支援连类型的友好名（若未命中则回退到原始id）
    "recon": "侦察连",
    "support_recon": "侦察连",
    "engineer": "工兵连",
    "signal": "信号连",
    "logistics": "后勤连",
    "maintenance": "维修连",
    "field_hospital": "医疗连",
    "support_artillery": "支援炮兵",
    "anti_tank": "反坦克连",
    "anti_air": "防空连",
    "DIV_HQ": "指挥部",
}


def _frontline_family(types: list[str]) -> str:
    tset = set(x.lower() for x in types)
    if tset & {"armour", "armor", "tank"}:
        return "armour"
    if tset & {"artillery"}:
        return "artillery"
    if tset & {"cavalry"}:
        return "cavalry"
    # 步兵家族：含 infantry/motorized/mechanized/marine/para/mountaineers 等
    if tset & {"infantry", "motorized", "mechanized", "marine", "paratrooper", "mountaineers", "militia"}:
        return "infantry"
    return "other"


def list_units_impl(
    game_dir: str,
    mod_dir: str | None,
    only_supported: bool = True,
    supported_from_costs: Dict[str, float] | None = None,
) -> int:
    supported_keys = set(supported_from_costs.keys()) if supported_from_costs else None
    meta = enumerate_units(game_dir, mod_dir, supported_archetypes=supported_keys)

    # Build hierarchy:
    #   - frontline/support
    #       - frontline: family (步兵/装甲/炮兵/…)
    #           - unit entries
    #       - support: parent (same_support_type)
    #           - unit entries

    tree: dict[str, dict[str, list[dict]]] = {"frontline": {}, "support": {}}
    for name, m in meta.items():
        # 忽略 AI 用占位（ai_ 开头）
        if name.lower().startswith("ai_"):
            continue
        if only_supported and not m.get("supported"):
            continue
        group = m.get("group")
        is_support = (group == "support")
        top = "support" if is_support else "frontline"
        if is_support:
            parent = m.get("parent") or name
            tree[top].setdefault(parent, []).append({"name": name, **m})
        else:
            fam = _frontline_family(m.get("types") or [])
            tree[top].setdefault(fam, []).append({"name": name, **m})

    # Pretty print 顺序：前线部队 -> 支援连
    print(_GROUP_CN["frontline"])  # 前线部队
    for fam in ["infantry", "armour", "artillery", "cavalry", "other"]:
        if fam not in tree["frontline"]:
            continue
        fam_cn = _FRONTLINE_FAMILY_CN.get(fam, fam)
        print(f"  - {fam_cn}")
        children = sorted(tree["frontline"][fam], key=lambda x: x["name"])
        for c in children:
            t = c.get("transport")
            # 若步行（transport=infantry_equipment）则不显示移动类型
            t_cn = _TRANSPORT_CN.get(t, t) if (t and t != "infantry_equipment") else None
            suffix = f" [{t_cn}]" if t_cn else ""
            print(f"    - {c['name']}{suffix}")

    print(_GROUP_CN["support"])  # 支援连
    for parent in sorted(tree["support"].keys()):
        parent_cn = _SUPPORT_PARENT_CN.get(parent, parent)
        print(f"  - {parent_cn}")
        children = sorted(tree["support"][parent], key=lambda x: x["name"]) 
        for c in children:
            t = c.get("transport")
            t_cn = _TRANSPORT_CN.get(t, t) if (t and t != "infantry_equipment") else None
            suffix = f" [{t_cn}]" if t_cn else ""
            print(f"    - {c['name']}{suffix}")
    return 0


def units_cmd(args: argparse.Namespace) -> int:
    costs = None
    if getattr(args, "equip_costs", None):
        try:
            costs = load_equipment_costs_from_file(args.equip_costs)
        except Exception:
            costs = None
    return list_units_impl(args.game_dir, args.mod_dir, only_supported=not args.all, supported_from_costs=costs)

