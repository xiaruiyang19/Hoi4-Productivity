from __future__ import annotations

# Simplified linear production model constant (IC per factory per day)
BASE_IC_PER_FACTORY_PER_DAY: float = 4.5

# Supported archetypes for sanity subset
SUPPORTED_ARCHETYPES = {

    # 步兵营装备
    "infantry_equipment",      # 步兵装备
    "infantry_uniforms",       # 步兵制服
    "SMG_equipment",           # 冲锋枪（突击步枪）
    "HMG_equipment",           # 重机枪
    "mortar_equipment",        # 迫击炮
    "infantrygun_equipment",   # 步兵炮

    # 支援连装备
    "support_equipment",       # 支援装备
    "recon_equipment",         # 侦察装备
    "horse_equipment",         # 骑兵装备

    # 炮兵营/连装备+牵引力量
    "artillery_equipment",     # 轻炮
    "medartillery_equipment", # 中炮
    "Hvartillery_equipment",  # 重炮
    "artyhorse_equipment",     # 牵引炮的马匹
    "artytruck_equipment",     # 牵引中炮的重型卡车
    "artytractor_equipment",   # 牵引重炮的拖拉机

    # 摩托化部队装备
    "motorized_equipment",     # 摩托化卡车
    "motorized_lia_equipment", # 轻型汽车

    # 装甲部队装备
    # "light_tank_equipment",   # 轻型坦克
    "light_tank_chassis",     # 轻型坦克底盘
    # "medium_tank_equipment",  # 中型坦克
    "medium_tank_chassis",    # 中型坦克底盘
    # "heavy_tank_equipment",   # 重型坦克
    "heavy_tank_chassis",     # 重型坦克底盘

    # 空军装备
    "fighter_equipment",      # 战斗机
    "CAS_equipment",          # 近距支援机

}

