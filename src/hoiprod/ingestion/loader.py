from __future__ import annotations

import json
import os
from typing import Dict, Iterable, List, Tuple

from hoiprod.config.settings import SUPPORTED_ARCHETYPES
from hoiprod.ingestion.fs import list_txt_files
from hoiprod.ingestion.paradox_parser import parse_file
from hoiprod.ir.equipment import Equipment
from hoiprod.ir.template import Template, DivisionStructure


def _collect_equipment_files(game_dir: str, mod_dir: str | None = None) -> List[str]:
    # 不再使用（暂时弃用装备表读取），保留占位以兼容调用
    return []


def _parse_equipment_files(paths: Iterable[str]) -> Dict[str, dict]:
    """Parse equipment files into a map of equipment_key -> raw dict (last write wins)."""
    mapping: Dict[str, dict] = {}
    for p in paths:
        try:
            data = parse_file(p)
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        for k, v in data.items():
            if isinstance(v, dict):
                mapping[k] = v
    return mapping


def load_equipment(game_dir: str, mod_dir: str | None = None) -> Dict[str, Equipment]:
    """Load equipment definitions with cost_ic and archetype, overlaying mod over base.

    Returns map: equipment_key -> Equipment
    """
    files = _collect_equipment_files(game_dir, mod_dir)
    raw = _parse_equipment_files(files)

    result: Dict[str, Equipment] = {}
    for key, obj in raw.items():
        if not isinstance(obj, dict):
            continue
        arch = obj.get("archetype") or obj.get("type")
        if not isinstance(arch, str):
            continue
        if arch not in SUPPORTED_ARCHETYPES:
            continue
        cost = obj.get("build_cost_ic")
        if cost is None:
            # Some equipment uses nested cost, skip for sanity subset
            continue
        try:
            cost_f = float(cost)
        except Exception:
            continue
        name = obj.get("name") if isinstance(obj.get("name"), str) else None
        result[key] = Equipment(key=key, archetype=arch, cost_ic=cost_f, name=name)
    return result


def _load_structured_file(path: str) -> dict:
    ext = os.path.splitext(path)[1].lower()
    if ext in (".json", ".jsn"):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    if ext in (".yaml", ".yml"):
        try:
            import yaml  # type: ignore
        except Exception as e:
            raise RuntimeError("YAML requested but PyYAML not installed") from e
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)
    raise ValueError(f"Unsupported file extension: {ext}")


def load_templates_from_file(path: str) -> Dict[str, Template]:
    """Load templates from a simple YAML/JSON schema:

    {
      "templates": {
        "INF_1936": {"equipment": {"infantry_equipment": 9000, "support_equipment": 500}},
        "ARM_Light": {"equipment": {"light_tank_equipment": 300}}
      }
    }
    """
    data = _load_structured_file(path)
    if not isinstance(data, dict):
        raise ValueError("Template file must contain an object with 'templates'")
    troot = data.get("templates") or data
    if not isinstance(troot, dict):
        raise ValueError("Invalid templates structure")
    out: Dict[str, Template] = {}
    for name, spec in troot.items():
        if not isinstance(spec, dict):
            continue
        eq = spec.get("equipment") or {}
        if not isinstance(eq, dict):
            continue
        # filter supported archetypes only
        filt = {k: float(v) for k, v in eq.items() if k in SUPPORTED_ARCHETYPES}
        out[name] = Template(name=name, equipment_needs=filt)
    return out


def select_equipment_variants(equipment: Dict[str, Equipment]) -> Dict[str, str]:
    """Pick one equipment key per archetype (cheapest by cost).

    Returns: archetype -> equipment_key
    """
    best: Dict[str, Tuple[str, float]] = {}
    for key, eq in equipment.items():
        cur = best.get(eq.archetype)
        if cur is None or eq.cost_ic < cur[1]:
            best[eq.archetype] = (key, eq.cost_ic)
    return {arch: k for arch, (k, _) in best.items()}


# --- New: load division templates and unit equipment map from game/mod ---

from hoiprod.ingestion.fs import read_text
import re

# --- Warning control -------------------------------------------------------
_DISABLED_WARNINGS: set[str] = set()


def set_disabled_warnings(ids: set[str] | None):
    global _DISABLED_WARNINGS
    _DISABLED_WARNINGS = set(ids or [])


def _warn(wid: str, msg: str):
    if wid not in _DISABLED_WARNINGS:
        print(msg)


# --- Mod descriptor handling (replace_path) --------------------------------
_MOD_DESC_CACHE: Dict[str, Dict[str, set[str]]] = {}


def _norm_relpath(p: str) -> str:
    # Normalize to POSIX-like relative path without leading/trailing slashes
    p = p.replace("\\", "/").strip()
    p = p.lstrip("/")
    p = p.rstrip("/")
    return p


def _load_mod_descriptor(mod_dir: str | None) -> Dict[str, set[str]]:
    if not mod_dir:
        return {"replace_path": set()}
    if mod_dir in _MOD_DESC_CACHE:
        return _MOD_DESC_CACHE[mod_dir]
    desc_path = os.path.join(mod_dir, "descriptor.mod")
    replace: set[str] = set()
    if os.path.isfile(desc_path):
        try:
            data = parse_file(desc_path)
            if isinstance(data, dict) and "replace_path" in data:
                rp = data.get("replace_path")
                if isinstance(rp, list):
                    for v in rp:
                        if isinstance(v, str):
                            replace.add(_norm_relpath(v))
                elif isinstance(rp, str):
                    replace.add(_norm_relpath(rp))
        except Exception:
            # ignore descriptor parse errors gracefully
            pass
    _MOD_DESC_CACHE[mod_dir] = {"replace_path": replace}
    return _MOD_DESC_CACHE[mod_dir]


def _is_replaced(mod_dir: str | None, subpath: str) -> bool:
    desc = _load_mod_descriptor(mod_dir)
    rp = desc.get("replace_path", set())
    sp = _norm_relpath(subpath)
    for r in rp:
        # If descriptor says replace_path=r, then any subpath under r is considered replaced
        if sp == r or sp.startswith(r + "/"):
            return True
    return False


def _merge_dict_counts(dst: Dict[str, int], src: Dict[str, int]):
    for k, v in src.items():
        dst[k] = dst.get(k, 0) + int(v)


def _count_units_in_block(block: dict) -> Dict[str, int]:
    """Flatten a regiments/support block into unit_type -> count.
    Accepts values that can be dict or list; counts list length.
    """
    counts: Dict[str, int] = {}
    if not isinstance(block, dict):
        return counts
    for unit_type, placements in block.items():
        if isinstance(placements, list):
            counts[unit_type] = counts.get(unit_type, 0) + len(placements)
        else:
            counts[unit_type] = counts.get(unit_type, 0) + 1
    return counts


def _iter_division_templates_from_file_dict(data: dict):
    """Yield dict blocks for each division_template in a parsed file."""
    if not isinstance(data, dict):
        return
    block = data.get("division_template")
    if block is None:
        return
    if isinstance(block, list):
        for b in block:
            if isinstance(b, dict):
                yield b
    elif isinstance(block, dict):
        yield block


def load_division_templates(game_dir: str, mod_dir: str | None = None) -> Dict[str, DivisionStructure]:
    """读取 common/division_templates 下的编制，输出 name -> DivisionStructure。

    简化计数：按 unit_type 的出现次数计数（regiments 与 support 各自统计）。
    """
    # 优先使用 BlackICE（mod_dir）中的编制表；若未提供 mod_dir 则回退到 base game
    dirs = []
    if mod_dir:
        dirs.append(os.path.join(mod_dir, "common", "division_templates"))
    elif game_dir:
        dirs.append(os.path.join(game_dir, "common", "division_templates"))
    files = list_txt_files(*dirs)
    results: Dict[str, DivisionStructure] = {}
    for p in files:
        try:
            data = parse_file(p)
        except Exception:
            continue
        for tpl in _iter_division_templates_from_file_dict(data):
            name = tpl.get("name")
            if not isinstance(name, str):
                continue
            reg = _count_units_in_block(tpl.get("regiments", {}))
            sup = _count_units_in_block(tpl.get("support", {}))
            struct = DivisionStructure(battalions=reg, support=sup)
            results[name] = struct
    return results


def load_unit_equipment_map(game_dir: str, mod_dir: str | None = None, supported_archetypes: Optional[Set[str]] = None) -> Dict[str, Dict[str, float]]:
    """读取 units 定义并生成 unit_type -> {archetype -> qty} 映射（mod 覆盖 base）。"""
    mapping: Dict[str, Dict[str, float]] = {}
    supported = set(supported_archetypes) if supported_archetypes is not None else set(SUPPORTED_ARCHETYPES)
    search_dirs: List[str] = []
    # Always read mod units first
    if mod_dir:
        search_dirs.append(os.path.join(mod_dir, "common", "units"))
    # Append base units only if not replaced by mod descriptor
    if game_dir and not _is_replaced(mod_dir, "common/units"):
        search_dirs.append(os.path.join(game_dir, "common", "units"))
    for d in search_dirs:
        files = list_txt_files(d)
        for p in files:
            try:
                data = parse_file(p)
            except Exception:
                continue
            if not isinstance(data, dict):
                continue
            unit_block = data.get("sub_units") if isinstance(data.get("sub_units"), dict) else data
            for unit_type, spec in unit_block.items():
                if not isinstance(spec, dict):
                    continue
                # 若已存在（来自更高优先级目录），跳过
                if unit_type in mapping:
                    continue
                eq = spec.get("equipment")
                if eq is None:
                    eq = spec.get("need")
                if isinstance(eq, dict):
                    unsupported = [k for k in eq.keys() if k not in supported]
                    if unsupported:
                        _warn("unsupported_equipment", f"Warning: unit '{unit_type}' in {p} uses unsupported equipment: {', '.join(unsupported)}")
                    eq_map = {k: float(v) for k, v in eq.items() if k in supported}
                    if eq_map:
                        mapping[unit_type] = eq_map
                elif isinstance(eq, list):
                    agg: Dict[str, float] = {}
                    for e in eq:
                        if isinstance(e, dict):
                            unsupported = [k for k in e.keys() if k not in supported]
                            if unsupported:
                                _warn("unsupported_equipment", f"Warning: unit '{unit_type}' in {p} uses unsupported equipment: {', '.join(unsupported)}")
                            for k, v in e.items():
                                if k in supported:
                                    agg[k] = agg.get(k, 0.0) + float(v)
                    if agg:
                        mapping[unit_type] = agg
    return mapping


def compute_template_equipment(struct: DivisionStructure, unit_eq: Dict[str, Dict[str, float]]) -> Dict[str, float]:
    total: Dict[str, float] = {}
    for unit_type, count in (struct.battalions or {}).items():
        eq = unit_eq.get(unit_type, {})
        for arch, qty in eq.items():
            total[arch] = total.get(arch, 0.0) + qty * float(count)
    for unit_type, count in (struct.support or {}).items():
        eq = unit_eq.get(unit_type, {})
        for arch, qty in eq.items():
            total[arch] = total.get(arch, 0.0) + qty * float(count)
    return total


def load_templates_from_game(game_dir: str, mod_dir: str | None = None, supported_archetypes: Optional[Set[str]] = None) -> Dict[str, Template]:
    """从游戏/模组读取编制并根据单位定义计算装备需求。"""
    structs = load_division_templates(game_dir, mod_dir)
    unit_eq = load_unit_equipment_map(game_dir, mod_dir, supported_archetypes=supported_archetypes)
    out: Dict[str, Template] = {}
    for name, struct in structs.items():
        # Warn for unknown unit types referenced in templates
        all_units = set(unit_eq.keys())
        unknown = sorted([u for u in set((struct.battalions or {}).keys()) | set((struct.support or {}).keys()) if u not in all_units])
        if unknown:
            _warn("unknown_unit_types", f"Warning: division template '{name}' references unknown unit types: {', '.join(unknown)}")
        needs = compute_template_equipment(struct, unit_eq)
        out[name] = Template(name=name, equipment_needs=needs, structure=struct)
    return out


# --- New: load equipment costs from a YAML/JSON file ---

def load_equipment_costs_from_file(path: str) -> Dict[str, float]:
    data = _load_structured_file(path)
    if not isinstance(data, dict):
        raise ValueError("Equipment costs file must be a mapping: archetype -> cost_ic")
    # 接受所有键作为受支持集合的一部分
    out: Dict[str, float] = {}
    for k, v in data.items():
        try:
            cost = float(v)
        except Exception:
            print(f"Warning: invalid cost for '{k}' in {path}, skipped")
            continue
        out[k] = cost
    return out


def load_templates_from_structure_file(path: str, game_dir: str, mod_dir: str | None = None, supported_archetypes: Optional[Set[str]] = None) -> Dict[str, Template]:
    """从结构化 YAML/JSON 文件读取编制结构，并结合 units 映射计算装备需求。

    期望数据结构示例：
    {
      "templates": {
        "GER_INF_36": {
          "structure": {
            "battalions": {"infantry": 9, "artillery_brigade": 3},
            "support": {"engineer": 1, "recon": 1}
          }
        }
      }
    }
    顶层也可直接是模板名到 structure 的映射。
    """
    data = _load_structured_file(path)
    root = data.get("templates") if isinstance(data, dict) and isinstance(data.get("templates"), dict) else data
    if not isinstance(root, dict):
        raise ValueError("Invalid structure file: expected mapping of templates")
    unit_eq = load_unit_equipment_map(game_dir, mod_dir, supported_archetypes=supported_archetypes)
    out: Dict[str, Template] = {}
    for name, entry in root.items():
        if not isinstance(entry, dict):
            continue
        s = entry.get("structure") if isinstance(entry.get("structure"), dict) else entry
        if not isinstance(s, dict):
            continue
        batt = s.get("battalions") if isinstance(s.get("battalions"), dict) else {}
        sup = s.get("support") if isinstance(s.get("support"), dict) else {}
        struct = DivisionStructure(battalions={k: int(v) for k, v in batt.items()}, support={k: int(v) for k, v in sup.items()})
        # Warn unknown unit types
        known_units = set(unit_eq.keys())
        unknown = sorted([u for u in set(struct.battalions.keys()) | set(struct.support.keys()) if u not in known_units])
        if unknown:
            _warn("unknown_unit_types", f"Warning: structure template '{name}' references unknown unit types: {', '.join(unknown)}")
        needs = compute_template_equipment(struct, unit_eq)
        out[name] = Template(name=name, equipment_needs=needs, structure=struct)
    return out


def compute_template_width(struct: DivisionStructure, unit_widths: Dict[str, float]) -> float:
    width = 0.0
    for unit_type, count in (struct.battalions or {}).items():
        w = float(unit_widths.get(unit_type, 0.0))
        width += w * float(count)
    for unit_type, count in (struct.support or {}).items():
        w = float(unit_widths.get(unit_type, 0.0))
        width += w * float(count)
    return width


from typing import Optional, Set


def load_unit_defs(game_dir: str, mod_dir: str | None = None, supported_archetypes: Optional[Set[str]] = None) -> Dict[str, dict]:
    """加载单位定义（mod 覆盖 base），返回包含装备映射、战斗宽度与元信息的字典。

    返回： name -> {
      'equipment': {arch->qty}, 'combat_width': float,
      'group': str|None, 'parent': str|None, 'transport': str|None,
      'types': [str], 'source': path
    }
    """
    meta: Dict[str, dict] = {}
    supported = set(supported_archetypes) if supported_archetypes is not None else set(SUPPORTED_ARCHETYPES)
    search_dirs: List[str] = []
    if mod_dir:
        search_dirs.append(os.path.join(mod_dir, "common", "units"))
    if game_dir and not _is_replaced(mod_dir, "common/units"):
        search_dirs.append(os.path.join(game_dir, "common", "units"))
    for d in search_dirs:
        files = list_txt_files(d)
        for p in files:
            try:
                data = parse_file(p)
            except Exception:
                continue
            if not isinstance(data, dict):
                continue
            unit_block = data.get("sub_units") if isinstance(data.get("sub_units"), dict) else data
            for unit_type, spec in unit_block.items():
                if not isinstance(spec, dict):
                    continue
                if unit_type in meta:
                    continue
                group = spec.get("group") if isinstance(spec.get("group"), str) else None
                parent = spec.get("same_support_type") if isinstance(spec.get("same_support_type"), str) else None
                transport = spec.get("transport") if isinstance(spec.get("transport"), str) else None
                # type can be list or str
                tval = spec.get("type")
                types_list: List[str] = []
                if isinstance(tval, list):
                    types_list = [str(x) for x in tval if isinstance(x, (str, int, float))]
                elif isinstance(tval, str):
                    types_list = [tval]
                width = 0.0
                try:
                    if spec.get("combat_width") is not None:
                        width = float(spec.get("combat_width"))
                except Exception:
                    width = 0.0
                eq = spec.get("equipment") or spec.get("need")
                supported_eq: Dict[str, float] = {}
                if isinstance(eq, dict):
                    for k, v in eq.items():
                        try:
                            fv = float(v)
                        except Exception:
                            continue
                        if k in supported:
                            supported_eq[k] = supported_eq.get(k, 0.0) + fv
                elif isinstance(eq, list):
                    for e in eq:
                        if isinstance(e, dict):
                            for k, v in e.items():
                                try:
                                    fv = float(v)
                                except Exception:
                                    continue
                                if k in supported:
                                    supported_eq[k] = supported_eq.get(k, 0.0) + fv
                meta[unit_type] = {
                    "equipment": supported_eq,
                    "combat_width": width,
                    "group": group,
                    "parent": parent,
                    "transport": transport,
                    "types": types_list,
                    "source": p,
                }
    return meta


def enumerate_units(game_dir: str, mod_dir: str | None = None, supported_archetypes: Optional[Set[str]] = None) -> Dict[str, dict]:
    defs = load_unit_defs(game_dir, mod_dir, supported_archetypes=supported_archetypes)
    for name, m in defs.items():
        m["supported"] = bool(m.get("equipment"))
        m["supported_eq"] = m.get("equipment", {})
        m["unsupported_eq"] = []
    return defs
