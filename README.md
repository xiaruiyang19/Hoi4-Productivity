# HOI4 BlackICE 生产规划器（Skeleton）

本项目是一个面向《钢铁雄心 IV》及 BlackICE Mod 的生产规划器项目骨架，按分层架构组织，便于后续扩展与实现。

## 分层架构

- Ingestion / Loader：读取 base game + mod 的目录与覆盖关系，解析 Paradox script（txt）到原始结构或 AST。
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
