# HOI4 BlackICE 生产规划器（Skeleton）

本项目是一个面向《钢铁雄心 IV》及 BlackICE Mod 的生产规划器项目骨架，按分层架构组织，便于后续扩展与实现。

## 分层架构

- Ingestion / Loader：读取 base game + mod 的目录与覆盖关系，解析 Paradox script（txt）到原始结构或 AST（已集成 vendored `pyradox-txt-parser`）。
- IR / Domain Model：规范化领域模型（Equipment、Template、Modifier、TimelineEvent 等）。
- Effect Engine：统一解释科技/精神/部长/法案/国策等来源的修正，生成时间线上的有效修正集合。
- Planner / Optimizer / Simulator：根据目标与时间线修正进行生产分配与模拟。
- Outputs（CLI/Web/Report）：输出报表（CSV/Excel/网页等），不包含业务逻辑。

## 目录结构

```
.
├── pyproject.toml
├── src/
│   └── hoiprod/
│       ├── ingestion/
│       ├── ir/
│       ├── effect_engine/
│       ├── planner/
│       ├── output/
│       ├── utils/
│       └── config/
└── README.md
```

各层内目前仅包含空的 `.py` 文件，后续可逐步填充实现。

示例与用户配置（examples/）：
- `examples/config/`：装备成本等通用配置（equipment_costs.yml）
- `examples/divisions/`：自定义师编制（结构化 battalions/support）
- `examples/goals/`：目标文件（截止日、分配、库存）

## Sanity 子集（已实现）

- 暂不读取 `common/equipments/*.txt`（涉及原型与换代）。当前通过手写 `equipment_costs.(yml|json)` 提供受支持装备的 `build_cost_ic`。
- 支持两种模板来源：
  - `--tpl-source=game`（默认）：从 HoI4/BlackICE 的 `common/division_templates/*.txt` 自动读取编制；结合 `common/units/*.txt` 推导每种营/连的装备需求并汇总到模板总需求。
  - `--tpl-source=file`：从外部 `templates.yml/json` 直接提供装备需求（旧方式，便于调试）。
- 从 `goals.json/yaml` 读取目标（截止日、师数量、飞机数量、库存、军工数）。
- 线性生产模型：`日产量 = 工厂数 * base_ic_per_day / cost_ic`。
- 规划：按“所需 IC/日”比例分配军工；模拟至截止日，输出缺口与建议分配。

### 运行

1) 准备示例文件（已分目录维护）：
   - 装备成本：`examples/config/equipment_costs.yml`
   - 自定义编制（结构化）：`examples/divisions/germany_1936.yml`
   - 目标：`examples/goals/germany_1936.json`

2) 运行（确保 `PYTHONPATH=src` 或安装为包）：

本地的游戏路径为："/mnt/e/SteamLibrary/steamapps/common/Hearts of Iron IV"
本地的黑冰Mod路径为：/mnt/e/SteamLibrary/steamapps/workshop/content/394360/1137372539

```
# 列出“目前支持”的营/连名称（按组与变体分层显示）
PYTHONPATH=src python -m hoiprod.output.cli list-units \
  --game-dir "/mnt/e/SteamLibrary/steamapps/common/Hearts of Iron IV" \
  --mod-dir /mnt/e/SteamLibrary/steamapps/workshop/content/394360/1137372539 \
  --equip-costs examples/config/equipment_costs.yml

# 从游戏/Mod 自动读取编制（推荐）
PYTHONPATH=src python -m hoiprod.output.cli plan \
  --game-dir "/mnt/e/SteamLibrary/steamapps/common/Hearts of Iron IV" \
  --mod-dir /mnt/e/SteamLibrary/steamapps/workshop/content/394360/1137372539 \
  --tpl-source game \
  --equip-costs examples/config/equipment_costs.yml \
  --goals examples/goals/germany_1936.json \
  --csv-out plan.csv

# 仍可使用文件提供装备需求（旧方式）
PYTHONPATH=src python -m hoiprod.output.cli plan \
  --game-dir "/mnt/e/SteamLibrary/steamapps/common/Hearts of Iron IV" \
  --mod-dir /mnt/e/SteamLibrary/steamapps/workshop/content/394360/1137372539 \
  --tpl-source file \
  --templates examples/divisions/germany_1936.yml \
  --structure \
  --equip-costs examples/config/equipment_costs.yml \
  --goals examples/goals/germany_1936.json \
  --csv-out plan.csv
```

也可通过 `plan --list-units` 快速查看并退出：
```
PYTHONPATH=src python -m hoiprod.output.cli plan \
  --game-dir "/mnt/e/SteamLibrary/steamapps/common/Hearts of Iron IV" \
  --mod-dir /mnt/e/SteamLibrary/steamapps/workshop/content/394360/1137372539 \
  --list-units \
  --equip-costs examples/config/equipment_costs.yml \
  --goals examples/goals/germany_1936.json
```

仅输出需求（不做规划）：
```
PYTHONPATH=src python -m hoiprod.output.cli requirements \
  --game-dir "/mnt/e/SteamLibrary/steamapps/common/Hearts of Iron IV" \
  --mod-dir /mnt/e/SteamLibrary/steamapps/workshop/content/394360/1137372539 \
  --tpl-source file \
  --templates examples/divisions/germany_1936.yml \
  --structure \
  --equip-costs examples/config/equipment_costs.yml \
  --goals examples/goals/germany_1936.json
```

或安装后使用：`hoiprod plan ...`

注意：模板文件提供“模板 → 装备需求”映射；飞机需求直接写在 goals 中。
