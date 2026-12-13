# seu_platform · FPGA 在轨辐射效应仿真平台

<p align="center">
  <img src="docs/media/orbit.webp" width="760" alt="轨道页实跑画面：辐射带、SAA、宇宙线、磁力线，卫星沿 MEO 轨道运行并闪出 SEU">
</p>
<p align="center"><sub>平台实跑画面 · MEO 20200 km / 55° · 内带质子、外带电子、SAA、宇宙线、磁力线 · 轨道颜色 = 地磁截止刚度 · 卫星上的闪点按算出的翻转率抽样</sub></p>

从**轨道辐射环境**算到**芯片每天翻几位**，再看**一颗离子打中之后**，芯片、模块和 SAR 出图各发生了什么。
环境谱、截面、位数都来自标准模型或实测数据；没有数据的效应标成「缺数据」，不编数字。

当前器件：Xilinx Virtex-7 **XC7VX690T**（28 nm）。示例设计：一个 1024 点流水线 FFT 的 Vivado 布局。平台按层次名自动划分模块，换成别的设计同样适用。

> **English.** An open simulation platform for space-radiation effects on an SRAM FPGA (Xilinx XC7VX690T). It goes from the orbit radiation environment (SPENVIS/CREME96 spectra, Bethe LET, 100 mil Al shielding) to per-bit upset rates (46.2 upsets/day for the whole chip in MEO; per-bit rates within 10% of the Lee et al. 2014 reference), then to where a single ion lands on a real Vivado layout and what that does to an on-board SAR image. The UI is in Chinese; every screen below is a real platform run.


---

## v1.3 产品化骨架：SPENVIS-like Studio

当前开发分支把平台从“五个演示页面”推进为 **SEU Platform Studio** 的软件骨架：

- `/` 是软件总览与 SPENVIS 功能地图；`/strike` 保留原布局打击页；
- SPENVIS 的主要模型族都有注册入口：坐标/轨道、磁场、辐射源项、屏蔽输运、辐射效应、航天器充电、大气/电离层、微流星体/碎片、辅助工具、行星环境；当前注册表包含 11 个模型包、41 个模块入口；
- 每个模块显式标注 `已实现 / 部分实现 / 需外部模型或数据 / 规划入口 / 平台扩展`，没有模型或数据的模块不生成伪造数值；
- `orbit_seu` 核心包与小型环境数据已 vendored 到 `code/layout_ecc_sim/space_env/`，默认运行不再依赖 sibling `tcas` 仓库或 `ORBIT_SEU_ROOT`；
- 当前优先实现 SEU 主线：轨道/地磁截止 → GCR/LET 谱 → 屏蔽后器件截面 → SEU 率/任务概率 → FPGA 布局打击与 SAR 后果。

这不是对 SPENVIS 网页或数据文件的复制，而是独立实现、用 SPENVIS 输出做对照验证的本地工程软件。大气/电离层、航天器充电、碎片、Geant4 与行星环境目前只是产品入口，不代表已经实算。

### v1.3 第二阶段：质子、太阳事件与损伤模块的第一步

- `/damage` 新增质子 TID/NIEL 页面：微分通量或注量谱 → 可选铝屏蔽 CSDA 输运 → Si 中电子阻止 TID；NIEL 只在使用者提供有出处表格时积分，不内置、不虚构 NIEL 数据。普通两列表文件按严格表格解析：非注释、非空且非法的行会带行号报错；σ(E)/NIEL 表按闭区间端点积分，表外为零且不会向表外泄漏积分尾部。
- 新增太阳质子事件 SEU 快算与 `/api/solar_event`：导入峰值通量谱时报告事件期间瞬时率/曝光期望，导入任务/事件注量谱时直接积分期望事件数；不会把 worst-week/day/5-min 谱静默摊入长期平均率。
- `orbit_seu` 任务链也支持 `solar_proton_flux_file` 与 `solar_proton_fluence_file`，结果放在独立的 `solar_particles` 输出中；质子 σ(E) 仍必须是有出处表格。
- `heavy_ion_weibull_by_domain` 现在可配 `proton_sigma_by_domain`；缺任一域的质子表会显式报错，不会静默按零计算。非分域单表同时配重离子 LET 谱和质子能谱时会拒绝计算，避免把同一张表的 x 轴同时当成 LET 和质子能量。
- 新增 SPENVIS/UNIRAD 结构化表解析器：既支持能量向量谱，也支持 `spenvis_sef.txt` / `spenvis_sefflare.txt` 的行式 `Energy`/`DFlux` 谱；行式文件必须显式选择 block，不会拼接或平均 “solar protons” 与 “solar ions H” 两个 block。方向性 `sr⁻¹` 通量默认拒绝计算，只有用户显式开启 `assume_isotropic` 才采用 4π 各向同性近似；`m⁻² → cm⁻²` 换算和该假设都会写入 provenance。
- 新增 ESA NOM REST 适配器与 CREME96-SEP 质子谱提取边界；需要用户自己的 `NOM_API_KEY`，方向性通量的 4π 全向假设必须显式开启，不默认混淆。
- 新增 AE9/AP9-IRENE preflight：检查外部可执行程序、工作目录和数据文件可见性；没有模型包时明确报缺，不生成通量。

边界不变：这些模块是**数据驱动的第一阶段**。平台仍不内置太阳粒子谱、AE9/AP9 数据、NIEL 数据库或 SHIELDOSE-2 全几何剂量。

## 一条链，五个画面

| 星载 SAR：从照射到出图 | 一颗离子打在真实布局上 |
|---|---|
| <img src="docs/media/sar.gif" width="100%" alt="SAR 页动图"> | <img src="docs/media/strike.gif" width="100%" alt="打击页动图"> |
| 3D 侧视几何 + 单机时间线（往返 6.3 ms、距离向压缩 262 µs……），逐级显示每台单机的外形 | 入射 → 电荷收集 → 4 位翻转（MCU）→ 后果与 SEL 风险 → 配置刷新恢复；每次打击按 SEU / MCU / SET / SEFI / SEL 分类 |

<p align="center"><img src="docs/media/sar_seu.jpg" width="880" alt="SAR 页：距离向 FFT 翻转前后的出图对比"></p>
<p align="center"><sub>一次 SEU 打在距离向 FFT（s1–s5）：右上是无故障出图，右下是翻转之后，点目标沿距离向被拉成横条</sub></p>

| 效应总览 | 器件内部 |
|---|---|
| <img src="docs/media/effects.png" width="100%" alt="效应总览页"> | <img src="docs/media/device.png" width="100%" alt="器件内部页"> |
| 整片 46.2 次/天，以及 CRAM / BRAM / FF 分项；每种效应标「在算 / 缺数据 / 范围外」 | 存储单元为什么会翻：收集电荷 1.4 × Qcrit 越过阈值，再生环锁到另一边 |

---

## 对谁有用

| 谁 | 能拿它做什么 |
|---|---|
| 做在轨处理载荷的 FPGA 工程师（SAR 成像、在轨 AI、计算星座） | 看自己的设计在这条轨道上每天翻几次、落在哪个模块、对出图有什么影响，据此决定哪一级加 TMR / ECC、刷新多快 |
| 可靠性与任务建模研究者 | 拿到有物理出处的故障率和后果参数，代替任务模型里常见的示意值 |
| 方案论证、抗辐射保证阶段的工程师 | 束流试验前先估量级，用画面向评审解释为什么要刷新、要加固 |
| 教学与科普 | 空间辐射 → 器件 → 电路 → 图像，一条链看完 |
| 航空、汽车、数据中心的软错误分析 | 「翻转 → 模块 → 功能后果」这一层可以复用，前端换成中子谱即可 |

它**不能替代**束流试验和鉴定。低轨以质子为主的场景和太阳粒子事件目前还缺数据，见下文「还没做的」。

---

## 当前结果

MEO 20200 km / 55°，银河宇宙线（GCR）太阳极小，100 mil Al 屏蔽：

| 域 | 每 bit 每天 | 整片每天 | 与 Lee 2014 表 2（GEO）之比 |
|---|---:|---:|---:|
| CRAM（配置存储） | 9.04×10⁻⁸ | 20.8 | 0.90 |
| BRAM | 4.67×10⁻⁷ | 25.3 | 0.90 |
| FF | 1.01×10⁻⁷ | 0.09 | 1.12 |
| **整片** | | **46.2 次/天** | 约每 31 分钟一次 |

交叉验证：同一组截面在 Lee 等人用 CREME96 算的 GEO 太阳极小环境下给出 1.0 / 5.2 / 0.9 ×10⁻⁷，本平台的 MEO 结果与之相差 10% 以内（MEO 地磁屏蔽弱，应与 GEO 同量级、略低）。

**不含**：太阳粒子事件、束缚质子、DSP。这些缺数据，不等于零。

---

## 计算链与依据

| 环节 | 做法 | 依据 |
|---|---|---|
| GCR 能谱 | CREME96 太阳极小，Z = 1–92，含该轨道地磁屏蔽 | SPENVIS 4.6（20200 km / 55°） |
| 屏蔽 | 100 mil Al 球壳，连续慢化输运 | CREME96 / Lee 2014 的参考屏蔽 |
| LET | Bethe-Bloch + Barkas 有效电荷 + Sternheimer 密度修正 | 与 NIST PSTAR 差 1.3%；Fe 峰值 29 MeV·cm²/mg |
| 截面 σ(LET) | CRAM / BRAM / FF 三域 Weibull | Lee, Wirthlin, Swift, Le, IEEE REDW 2014 表 1（A 为 cm²/bit） |
| 位数 | CRAM 229,878,496 · BRAM 54,190,080 · FF 866,400 | AMD UG470 / DS180 / UG474 |
| 事件率 | 有效 LET 薄板近似 R = (φ/2)·⟨σ(L/cosθ)⟩ | CREME86 传统方法 |
| 任务统计 | 泊松：P(≥1) = 1 − e^(−RT) | |
| 截止刚度 | IGRF-13 2020 偶极 Størmer 式 | |
| 多位比例、SEL 起始 LET 15 | 用于打击页分类 | Lee 2014 表 3、§IV.C |

## 还没做的

- 太阳粒子谱模型实算与置信场景（CREME96/SAPPHIRE/ESP/JPL）；当前只支持导入外部谱后的事件级计算
- AE9/AP9 外部包端到端验收；束缚质子各向异性；有出处的分域质子 σ(E) 数据；DSP、SEFI、SEL 截面
- 电子/重离子 TID、深度-剂量曲线和 SHIELDOSE-2 对照；有出处 NIEL 数据库
- 完整 IRPP（目前是有效 LET 近似）；屏蔽输运目前是平台内过渡实现，标准做法是 SPENVIS 直接导出带屏蔽的 LET 谱
- 现有能谱只对 20200 km / 55° 有效，换轨道要在 SPENVIS 重跑（平台会拒绝不匹配的轨道）

---

## 运行

需要 Python 3.10+（核心计算只用标准库；原生窗口另需 `pywebview`）。`orbit_seu` 与环境数据已经 vendored 在仓库内，**不再需要** `ORBIT_SEU_ROOT` 或 sibling `tcas` 仓库。

```bash
cd code/layout_ecc_sim
python -m unittest discover -s tests
python desktop/app.py --server-only
```

最后一条会打印本地端口。浏览器打开后：`/` 软件总览 · `/orbit` 轨道 · `/strike` 打击 · `/sar` SAR · `/effects` 效应 · `/seu` 器件内部。去掉 `--server-only` 则打开原生窗口。

复算整片翻转次数：

```bash
cd code/layout_ecc_sim/space_env
python -m orbit_seu examples/xc7vx690t_measured_meo.json -o /path/to/new-orbit-output
```

`dist/` 与 `release/` 里的 exe 是旧版本，不含 v1.2.0/v1.3.0 的更正和产品骨架，请从源码运行。

**无界面批跑**：在 `code/layout_ecc_sim` 中执行 `python -m layout_ecc.campaign --out campaign-p1`，输出固定种子的打击清单和可追溯的运行记录。默认用冻结的 MEO 快照，无需 `tcas`；实算模式见[批跑与 CI 说明](docs/campaign.md)。

## 目录

```
code/layout_ecc_sim/
  layout_ecc/          打击模型、效应分类、布局导入、Web 服务
  layout_ecc/webapp/   Studio 总览、打击、SAR、效应、器件内部页面
  desktop/             桌面入口（pywebview）与统一模型路由
  space_env/           vendored orbit_seu 核心包、轨道示例与环境数据
  data/                布局、截面、位数、效应表等证据文件
  out_vx690t_measured/ 现行翻转次数报告
  tests/               单元测试
experiments/fault_injection_1024/   冻结的 FFT 位级故障注入实验包
docs/media/                         README 里的实跑画面（无头浏览器逐帧截取）
```

## 版本

**v1.3.0-dev（2026-12）**：加入 SPENVIS-like Studio 软件总览和全模块注册表；`/` 改为产品首页，`/strike` 保留原打击页；vendored `orbit_seu` 核心链，默认摆脱外部 `tcas` 依赖；桌面打包清单改为使用仓库内 `space_env`。第二阶段加入 `/damage` 质子 TID/NIEL、太阳质子事件 SEU、SPENVIS/UNIRAD 表解析和 AE9/AP9 preflight。

**v1.2.0（2026-09）**：更正整片翻转次数（0.1007 → 46.2 次/天：Lee 2014 表头单位笔误、LET 换算、屏蔽、角度归一化、离子种类五处）；重做五个页面。

地表贴图：NASA Blue Marble（公有领域）。引用的论文与厂商文档不随仓库分发。
