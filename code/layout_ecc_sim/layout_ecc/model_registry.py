"""SPENVIS-like product model registry.

The registry is deliberately explicit about maturity.  An entry marked
``planned`` is a product placeholder, not a hidden implementation; entries
marked ``adapter`` require external model packages or measured data before
they can produce mission numbers.
"""

PRODUCT = {
    "name": "SEU Platform Studio",
    "version": "1.3.0-dev",
    "positioning": "SPENVIS-like local software skeleton with FPGA/SEU mission-effects core",
    "evidence_rule": "没有模型、数据或验证链的模块只能标记为 adapter/planned，不得编造任务数值。",
}

STATUS_LABELS = {
    "implemented": "已实现",
    "partial": "部分实现",
    "adapter": "需外部模型/数据",
    "planned": "规划入口",
    "extension": "平台扩展",
}

STATUS_ORDER = ["implemented", "partial", "adapter", "planned", "extension"]

PACKAGES = [
    {
        "id": "coordinate_generators",
        "title": "坐标与轨道生成",
        "spenvis_scope": "orbit generator / coordinate grid generator / planet selection",
        "summary": "先生成任务轨迹或空间网格，再供后续环境模型复用。",
        "modules": [
            {
                "id": "orbit_generator",
                "title": "航天器轨道生成与 J2 传播",
                "status": "implemented",
                "core": True,
                "route": "/orbit",
                "capability": "开普勒轨道、一阶长期 J2、任务采样；作为环境链输入。",
                "limitations": "无短周期项；GMST 为线性模型。",
            },
            {
                "id": "coordinate_grid",
                "title": "地理/地磁坐标网格生成",
                "status": "planned",
                "core": False,
                "capability": "用于通量地图、磁场地图和大气/电离层网格评估。",
                "next": "定义网格 JSON schema 与可视化图层。",
            },
            {
                "id": "planet_selection",
                "title": "行星切换与项目坐标上下文",
                "status": "planned",
                "core": False,
                "capability": "Earth/Mars/Jupiter 项目上下文切换；非地球模型长期扩展。",
            },
        ],
    },
    {
        "id": "magnetic_field",
        "title": "磁场与地磁坐标",
        "spenvis_scope": "geomagnetic coordinates / field line tracing / magnetic drift shells / Magnetocosmics",
        "summary": "计算地磁坐标、截止刚度和后续磁层模型所需几何量。",
        "modules": [
            {
                "id": "dipole_cutoff",
                "title": "偶极磁场、McIlwain L 与垂直截止刚度",
                "status": "partial",
                "core": True,
                "route": "/orbit",
                "capability": "IGRF-13 偶极项、Størmer 垂直截止、沿轨道曲线。",
                "limitations": "不是多极 IGRF 全场；无方向相关截止。",
            },
            {
                "id": "full_igrf",
                "title": "完整 IGRF 多极磁场",
                "status": "planned",
                "core": True,
                "capability": "更准确的磁场向量、磁纬和截止刚度。",
                "next": "引入带年份/系数的 IGRF 数据包并建立版本哈希。",
            },
            {
                "id": "field_tracing",
                "title": "磁力线追踪与磁漂移壳",
                "status": "planned",
                "core": False,
                "capability": "磁力线追踪、漂移壳可视化和世界地图。",
            },
            {
                "id": "magnetocosmics",
                "title": "Magnetocosmics 粒子轨迹/截止刚度",
                "status": "planned",
                "core": True,
                "capability": "方向相关截止刚度、带电粒子轨迹和磁力线可视化。",
                "next": "优先做外部结果导入，再评估本地 Geant4 实现。",
            },
        ],
    },
    {
        "id": "radiation_sources",
        "title": "辐射源项",
        "spenvis_scope": "trapped protons/electrons / solar protons / galactic cosmic rays",
        "summary": "生成任务轨道上的束缚粒子、太阳粒子和银河宇宙线环境。",
        "modules": [
            {
                "id": "gcr_creme96_import",
                "title": "GCR / CREME96 谱导入与轨道平均",
                "status": "implemented",
                "core": True,
                "route": "/orbit",
                "capability": "读取 SPENVIS 导出的 LET/GCR 谱并进入 SEU 率积分；已有 MEO 对照结果。",
                "limitations": "谱文件携带生成轨道与屏蔽条件；换轨道需要重新导入或实算。",
            },
            {
                "id": "gcr_bo",
                "title": "Badhwar-O'Neill GCR 实算链路",
                "status": "partial",
                "core": True,
                "route": "/orbit",
                "capability": "力场调制 + LIS 系数文件；代码链已打通。",
                "limitations": "系数表覆盖和精度仍需与 SPENVIS/CREME96 系统校验。",
            },
            {
                "id": "trapped_ae9ap9",
                "title": "束缚质子/电子 AE9-AP9",
                "status": "adapter",
                "core": True,
                "route": "/damage",
                "capability": "已有 AE9/AP9-IRENE 外部程序适配器；新增 preflight 检查可执行文件、工作目录和数据文件可见性。",
                "requires": "AFRL/SET AE9/AP9-IRENE v1.50 公共程序包与数据文件。",
                "next": "下载/注册模型包后做端到端 smoke run 与 SPENVIS/AE9 对照，不把缺数据当零。",
            },
            {
                "id": "trapped_anisotropy",
                "title": "低高度束缚质子各向异性",
                "status": "planned",
                "core": True,
                "capability": "方向相关 trapped proton flux/anisotropy，用于低轨质子和方向灵敏器件分析。",
                "next": "依赖 trapped_ae9ap9 完成后补建方向核。",
            },
            {
                "id": "solar_particles",
                "title": "太阳粒子任务通量与峰值通量",
                "status": "adapter",
                "core": True,
                "route": "/damage",
                "capability": "支持导入太阳质子峰值通量/任务注量文件（含 SPENVIS/UNIRAD 表）并作为事件分量计算质子 SEU；已有 ESA NOM REST/CREME96-SEP 提取适配边界。",
                "requires": "SPENVIS/CREME96/SAPPHIRE 导出的任务注量或峰值通量谱，或 ESA NOM API key。",
                "next": "接入 NOM/SPENVIS 实际导出文件验收，补重离子 SEP、geomagnetic shielding 与置信场景。",
            },
        ],
    },
    {
        "id": "shielding_transport",
        "title": "屏蔽与输运",
        "spenvis_scope": "simple geometry shielding / sectoring / Mulassis / SSAT / GRAS",
        "summary": "把外部环境谱输运到器件位置，形成屏蔽后 LET/剂量/NIEL 输入。",
        "modules": [
            {
                "id": "simple_al_shielding",
                "title": "简单铝屏蔽与 Bethe LET 输运",
                "status": "partial",
                "core": True,
                "route": "/orbit",
                "capability": "100 mil Al 球壳类连续慢化输运，已进入当前 SEU 率链。",
                "limitations": "无核碎裂；布拉格峰附近约 ±10%；不是完整 Monte Carlo。",
            },
            {
                "id": "shieldose_dose",
                "title": "SHIELDOSE 类电离剂量",
                "status": "planned",
                "core": True,
                "capability": "点/球壳/有限厚度几何的 TID 计算。",
                "next": "先实现电子化剂量表/深度-剂量曲线验证。",
            },
            {
                "id": "geant4_tools",
                "title": "Geant4 / Mulassis / GEMAT / SSAT / GRAS 桥接",
                "status": "planned",
                "core": False,
                "capability": "复杂屏蔽、微剂量和三维结构的 Monte Carlo 输运。",
                "next": "先做外部 Geant4 结果导入与 provenance，不把本地占位当 Monte Carlo。",
            },
            {
                "id": "geometry_definition",
                "title": "GDML 几何定义与 sector shielding 输入",
                "status": "planned",
                "core": False,
                "capability": "简单航天器几何、GDML 导出和 SSAT shielding distribution 输入。",
            },
        ],
    },
    {
        "id": "radiation_effects",
        "title": "辐射效应与器件率",
        "spenvis_scope": "ionising dose / NIEL / EQFLUX / LET spectra / SEU rates",
        "summary": "把屏蔽后环境转化为器件损伤、LET 谱和 SEU/SET/SEFI 任务率。",
        "modules": [
            {
                "id": "let_spectra",
                "title": "离子 LET 谱生成/导入",
                "status": "implemented",
                "core": True,
                "route": "/orbit",
                "capability": "SPENVIS LET 谱导入、轨道截止平均与可视化。",
            },
            {
                "id": "seu_long_term",
                "title": "长期 SEU 率与任务概率",
                "status": "implemented",
                "core": True,
                "route": "/orbit",
                "capability": "重离子 Weibull/表格截面、质子表格截面、泊松任务统计、JSON/Markdown 溯源。",
                "limitations": "有效 LET 薄板近似，不是完整 IRPP。",
            },
            {
                "id": "seu_short_term",
                "title": "短期/太阳事件 SEU 率",
                "status": "partial",
                "core": True,
                "route": "/damage",
                "capability": "对导入的太阳质子峰值通量计算瞬时 upset rate；有曝光时长时计算事件期望数。",
                "limitations": "质子 sigma(E) 必须是有出处表格；不会把峰值谱静默摊入长期任务率。",
                "next": "补 SEP 重离子分量、方向/屏蔽修正，并接入有出处的 per-domain proton sigma 曲线。"
            },
            {
                "id": "tid_niel",
                "title": "TID / NIEL / 位移损伤",
                "status": "partial",
                "core": True,
                "route": "/damage",
                "capability": "质子微分通量/注量谱 → 可选铝 CSDA 输运 → Si 电子阻止 TID；NIEL 表驱动积分。",
                "limitations": "一阶电子阻止近似，不是 SHIELDOSE-2；不含核碎裂/build-up；NIEL 不内置数据。",
                "next": "补电子/重离子剂量、深度-剂量验证、SHIELDOSE-2 对照和有出处 NIEL 数据库。",
            },
            {
                "id": "eqflux_solar_cells",
                "title": "太阳能电池损伤等效通量 EQFLUX",
                "status": "planned",
                "core": False,
                "capability": "不同电池类型的 damage-equivalent electron/proton fluence。",
            },
            {
                "id": "ccd_degradation",
                "title": "CCD 电荷转移效率退化",
                "status": "planned",
                "core": False,
                "capability": "由 NIEL/质子通量估计 CCD charge transfer efficiency loss。",
            },
            {
                "id": "combined_run",
                "title": "组合运行与参数敏感性批量链",
                "status": "planned",
                "core": True,
                "capability": "选择多个环境/效应模型连续运行，统一保存输入、版本和输出哈希。",
            },
            {
                "id": "device_library",
                "title": "器件截面与效应数据库",
                "status": "partial",
                "core": True,
                "route": "/effects",
                "capability": "当前已有 XC7VX690T CRAM/BRAM/FF 实测 Weibull 与覆盖率表。",
                "limitations": "DSP/SEFI/SEL 等仍缺实测截面，界面必须显式标缺数据。",
            },
        ],
    },
    {
        "id": "spacecraft_charging",
        "title": "航天器充电",
        "spenvis_scope": "DICTAT / EQUIPOT / SOLARC / LEOPOLD",
        "summary": "表面充电、内部充电、等离子体电流和静电放电风险。",
        "modules": [
            {
                "id": "charging_suite",
                "title": "DICTAT / EQUIPOT / SOLARC 充电模型族",
                "status": "planned",
                "core": False,
                "capability": "表面充电、内部介质充电、太阳阵列电流收集与功率损失。",
                "next": "独立工作包；与 FPGA/SEU 主线解耦。",
            },
            {
                "id": "charging_events_db",
                "title": "充电事件数据库查询",
                "status": "planned",
                "core": False,
                "capability": "GORIZONT/ADIPE、CRRES/LEPA 类历史充电事件查询。",
            }
        ],
    },
    {
        "id": "atmosphere_ionosphere",
        "title": "大气与电离层",
        "spenvis_scope": "neutral atmosphere / ionosphere / atomic oxygen erosion",
        "summary": "密度、温度、粒子通量和原子氧侵蚀评估。",
        "modules": [
            {
                "id": "atmosphere_models",
                "title": "大气/电离层模型入口",
                "status": "planned",
                "core": False,
                "capability": "NRLMSIS/IGRI 类模型的网格和轨道版本。",
            }
        ],
    },
    {
        "id": "meteoroids_debris",
        "title": "微流星体与空间碎片",
        "spenvis_scope": "Grün / NASA90 / MASTER / wall penetration",
        "summary": "微流星体、碎片通量和壁面穿透风险。",
        "modules": [
            {
                "id": "mmod_models",
                "title": "MMOD 环境及穿透模型",
                "status": "planned",
                "core": False,
                "capability": "Grün/NASA90/MASTER 类模型入口与 ballistic limit 分析。",
            }
        ],
    },
    {
        "id": "data_misc",
        "title": "数据库与辅助工具",
        "spenvis_scope": "satellite data queries / coordinate transforms / view factors / contamination / RDC converter",
        "summary": "SPENVIS 中的辅助计算、数据库查询和工程工具。",
        "modules": [
            {
                "id": "misc_tools",
                "title": "坐标变换、view factor、污染与数据查询",
                "status": "planned",
                "core": False,
                "capability": "辅助工程工具入口；优先级低于 SEU 核心链。",
            },
            {
                "id": "em_surface",
                "title": "入射到定向表面的电磁辐射",
                "status": "planned",
                "core": False,
                "capability": "计算太阳/反照等电磁辐射在航天器定向表面上的辐照量。",
            },
            {
                "id": "rdc_converter",
                "title": "太阳电池 RDC 单向/全向转换",
                "status": "planned",
                "core": False,
                "capability": "covered solar cell 的 unidirectional-to-omnidirectional RDC 转换。",
            },
            {
                "id": "niel_calculator",
                "title": "NIEL 曲线计算器",
                "status": "adapter",
                "core": True,
                "capability": "可使用用户提供的 NIEL 表参与损伤积分；尚不能从相互作用模型生成 NIEL 曲线。",
                "requires": "有出处的粒子-材料-能量 NIEL 数据表。",
                "next": "接入公开 NIEL 数据库或文献数字化表，记录来源和适用粒子/材料。"
            },
            {
                "id": "view_factor",
                "title": "几何 view factor 工具",
                "status": "planned",
                "core": False,
                "capability": "表面间视角系数计算与验证。",
            },
            {
                "id": "contamination",
                "title": "污染沉积评估",
                "status": "planned",
                "core": False,
                "capability": "分子污染沉积/敏感表面污染风险计算入口。",
            },
            {
                "id": "ecss_standard",
                "title": "ECSS 空间环境标准对照",
                "status": "planned",
                "core": False,
                "capability": "把模型输入、假设和输出映射到 ECSS 空间环境标准条目。",
            }
        ],
    },
    {
        "id": "planetary_environment",
        "title": "行星环境",
        "spenvis_scope": "Martian and Jovian model packages / Planetocosmics",
        "summary": "火星、木星等非地球环境模型。",
        "modules": [
            {
                "id": "planetary_models",
                "title": "火星/木星环境模型入口",
                "status": "planned",
                "core": False,
                "capability": "长期扩展；不影响 Earth-orbit SEU 核心。",
            },
            {
                "id": "planetocosmics",
                "title": "Planetocosmics 行星宇宙线输运",
                "status": "planned",
                "core": False,
                "capability": "行星大气/磁场中的宇宙线输运与剂量评估。",
            }
        ],
    },
    {
        "id": "fpga_mission_effects",
        "title": "FPGA 任务后果链（SPENVIS 之外的平台扩展）",
        "spenvis_scope": "not part of SPENVIS; local platform differentiator",
        "summary": "把环境事件率接到真实布局、故障域、功能模块和 SAR 图像后果。",
        "modules": [
            {
                "id": "layout_strike",
                "title": "真实布局感知离子打击",
                "status": "extension",
                "core": True,
                "route": "/strike",
                "capability": "Vivado 布局导入、椭圆打击核、CRAM/FF/BRAM/DSP 故障域、MCU 候选与翻转可视化。",
            },
            {
                "id": "effect_coverage",
                "title": "辐射效应覆盖率与缺数据边界",
                "status": "extension",
                "core": True,
                "route": "/effects",
                "capability": "CRAM/BRAM/FF 分量、整片事件率、缺数据效应显式标注。",
            },
            {
                "id": "sar_consequence",
                "title": "SAR 单机链路与图像后果",
                "status": "extension",
                "core": True,
                "route": "/sar",
                "capability": "从照射、接收、FFT 到出图的故障后果可视化原型。",
                "limitations": "目前为可视化/原型链，不代表完整 SAR 成像仿真验证。",
            },
            {
                "id": "device_inside",
                "title": "器件内部机理可视化",
                "status": "extension",
                "core": False,
                "route": "/seu",
                "capability": "LUT/FF/BRAM 电荷收集与翻转阈值解释。",
            },
        ],
    },
]


def find_module(module_id):
    """Return ``(package, module)`` for a registered module id."""
    for pkg in PACKAGES:
        for mod in pkg["modules"]:
            if mod["id"] == module_id:
                return pkg, mod
    return None, None


def get_registry():
    """Return a JSON-serialisable registry with aggregate statistics."""
    stats = {k: 0 for k in STATUS_ORDER}
    n_modules = 0
    n_core = 0
    for pkg in PACKAGES:
        for mod in pkg["modules"]:
            status = mod["status"]
            stats[status] = stats.get(status, 0) + 1
            n_modules += 1
            n_core += 1 if mod.get("core") else 0
    return {
        "product": PRODUCT,
        "status_labels": STATUS_LABELS,
        "status_order": STATUS_ORDER,
        "packages": PACKAGES,
        "stats": {
            "packages": len(PACKAGES),
            "modules": n_modules,
            "core_modules": n_core,
            "by_status": stats,
        },
    }
