# SPINE-75

> 一把从零设计的 **75% 标准 16U、真无线分体、双模热插拔矮轴机械键盘**（凯华 Choc V2 / 1353），以**弓长棘腹蛛（*Macracantha arcuata*）**为视觉图腾，集成 **1.3" 30° 倾斜 Bongo Cat OLED**、**左额头真鼠标滚轮**、**右额头 EC11 旋钮**、**翘翘板磁吸美国樱桃木激光铭牌** 与 **上灯位 RGB 物理防漏电电路**。

### 品牌铭牌与图腾（V4-C 定档）

| `SPINE-75` 美国樱桃木双功率激光铭牌（60×16×3mm） | 弓长棘腹蛛重装刃甲图腾（V2-B） |
| :---: | :---: |
| ![SPINE-75 樱桃木激光铭牌 V4-C](docs/brand/SPINE75_cherry_v4C_final.png) | <img src="docs/brand/macracantha_v2b_heavy_armor.svg" width="160" alt="Macracantha V2-B Crest" /> |

### 1:1 工程布局图纸

![SPINE-75 Step 1 Engineering Blueprint](hardware/case/step1_layout_preview.svg)

---

## 核心特性

- **严格 16U 无缝拼合真分体 + B3 上下双机械锁**：标准 `19.05 mm` 轴距，沿 `F6/F7`、`6/7`、`T/Y`、`G/H`、`B/N`、`2.25U/2.75U` 凹凸咬合，下中框内嵌 **3 对 `10 × 3 × 2 mm` 钕磁铁**自动吸合对位，并配备 **B3 上下双机械锁**（上：额头背墙 `22°` O 圈凸轮预紧钢芯枪机拉栓；下：底板 `16 mm` 纯平双阻尼暗滑栓，可作为选装件独立拆装），推拢即为 `319.8 × 164.3 mm` 完整矩形，拉开即纯无线人体工学分体。
- **底行分裂空格优化（86 键 + 2 编码器按压）**：
  - 左底行：`Ctrl(1.25) · Win(1.25) · Alt(1.25) · Fn(1.25) · LSpace(2.25)`（`Ctrl/Win/Alt` 100% 原位，左拇指自然悬停 `Fn`）
  - 右底行：`RSpace(2.75) · Alt · Fn · Ctrl · ← ↓ →`（拼合后左右空格无缝连成 `5.0U`）
- **额头 30° 倾斜控制台（V4 平滑 CSG SLA 3D 打印 + 磨砂黑透全 3mm 亚克力堆叠）**：
  - **左额头**：`1.3"` SH1106/CH1116 128×64 横屏 I2C OLED（`45°` 莱卡内倾视窗，原生横屏 Bongo Cat 互动 + 左右双边电量/WPM/蓝牙/层状态）+ 真鼠标滚轮模组（`TTC 11mm` 编码器 + `Ø24mm` 本色银铝滚轮 + 中键微动）
  - **右额头**：`EC11` 15mm 半轴编码器（`Ø21×17mm` 本色银直纹铝旋钮）+ **`SPINE-75` 翘翘板磁吸美国樱桃木激光铭牌**（`60 × 16 × 3.0 mm`，`C2.5 × 45°` 机甲切角，背面 `1.0 mm` 浅雕嵌 `Ø6×1` 强磁对吸，按左起右磁吸快拆）
- **高性价比硬件与安全防漏电供电架构**：
  - 双 `SuperMini nRF52840` 主控（左右对称各占 `19/21` GPIO，预留 `P1.02/P1.07` 4P 扩展口）+ 双边 `305080`（约 `2000mAh`）锂电藏于 `6 mm` 防穿刺电池腔（左净腔 `118.4×150.8 mm` / 右 `161.2×150.8 mm`）
  - 凯华 1353（Choc V2）热插拔（按 `perigoso` 实测封装校正：中心孔 **`Ø5.05 mm`** + 单侧定位柱孔 **`Ø1.75 mm`**）+ 86 颗反贴 `SK6812MINI-E` 上灯位轴灯 + 10 处 2U 矮轴卫星轴通用 PCB 避让通槽
  - **大电流分流 + 双 MOS 物理断电**：`2.0A 1206` 自恢复保险丝保护电池总口，`SK12D07VG4`（2.0mm 脚距侧拨开关）只过 `≤ 0.5A` 主控支路，RGB 大电流直走 `AO3401A (4A)` + `2N7002`（关灯/关开关静态漏电 `< 1 μA`）
  - **全板 2 层已布线并通过 KiCad 10 实测验收**：左右板与 5mm 工艺边拼板均 **`ERC 0 错 / DRC 0 错 / 未连接 0`**，已导出独立板 + 拼板 Gerber/Drill/SMT BOM/CPL 生产包（9 种基础库 + 仅 `SK6812MINI-E` 1 种扩展库；**打板前待实测主控实物焊盘并锁定 2U 卫星轴定型定位板**）
- **ZMK v0.3 固件 + GitHub Actions 自动云编译**：
  - 原生开启 **ZMK Studio**（网页/桌面端实时改键，`Fn + Esc` 解锁），集成原生横屏 `128×64` 模块 **`englmaxi/zmk-dongle-display`**（已锁定 `v0.3` 绿标 commit `c6c4be11`）+ 左 `24` / 右 `20` 编码器 1:1 定位校准
  - 支持 USB-C 有线 + 5 通道蓝牙，蓝牙无操作 2.5 分钟自动灭灯熄屏并物理切断 MOS 供电（最大亮度限幅 50% 兼顾续航与电流安全）

![SPINE-75 Cherry Nameplate Laser Vector](hardware/case/nameplate/SPINE75_cherry_60x16x3mm.svg)

---

## 仓库目录结构

```text
SPINE-75/
├── .github/workflows/build.yml        # GitHub Actions ZMK v0.3 自动云编译流水线
├── build.yaml                         # 编译矩阵：左主机(+dongle_display横屏+Studio)、右从机、settings_reset
├── config/                            # ZMK 固件配置、88 位键位表与自定义 split75 Shield 定义
├── hardware/
│   ├── kicad/
│   │   ├── split75_{left,right}/      # KiCad 10 满布线原理图/PCB（ERC 0 / DRC 0 / 未连接 0）
│   │   ├── split75_panel/             # 带 5mm SMT 工艺边与邮票孔的左右合并拼板工程
│   │   ├── production/                # 嘉立创直接下单包：SPINE75_* Gerber ZIP + 钻孔 + SMT BOM/CPL
│   │   └── Split75.pretty/            # 18 个自包含独立封装库（含校正后的 Choc V2 单定位柱与实图封装）
│   └── case/
│       ├── plate_fr4_gerbers/                 # 1.2mm 哑光黑 FR4 定位板 Gerber ZIP（待锁定 2U 矮卫后更新下单）
│       ├── plate_{left,right}_1.2mm.dxf       # 1.2mm FR4 定位板 DXF（14.0mm 带逃刀轴孔 + 南走线 2U 卫星轴）
│       ├── foam_poron_2mm.dxf                 # 2.0mm Poron 夹心消音棉激光切割 DXF
│       ├── acrylic/                           # 全 3mm 磨砂黑透 5 层零干涉亚克力 DXF（L1/L2A/L2B/L3/L5）
│       ├── 3d_print/                          # V4 平滑 CSG 左右 30° 额头罩 + B3 双锁 3 小件共 5 个水密 STL
│       └── nameplate/                         # SPINE-75 樱桃木激光铭牌 DXF / 1:1 mm SVG / STL（背面 1.0mm 浅雕 Ø6×1 强磁槽）
├── bom/                               # 嘉立创 SMT BOM/最终 CPL、淘宝手焊/五金采购清单与统一预算
├── docs/                              # 全套设计总账、分层解耦架构(ARCHITECTURE.md)、坐标审计、引脚说明、ZMK 手册与品牌矢量
├── ergogen/                           # Ergogen v4.3 声明式参考配置（历史遗留，已与主生成链路解耦）
└── scripts/                           # 四层单向解耦工程脚本
    ├── build.py                       # Layer 2: 统一调度 CLI + AST 层级防火墙审计（自动切换系统/KiCad Python）
    ├── spec/                          # Layer 0: 纯标准库真相源（paths.py / layout.py / pinout.py，零 I/O）
    └── domains/                       # Layer 1: 7 个零横向耦合独立域（layout/plate/acrylic/stl/nameplate/pcb/zmk）
```

---

## 快速开始：云编译固件

1. 推送或 Fork 本仓库后，打开 GitHub 顶部的 **Actions** 页面，运行 **`Build SPINE-75 ZMK Firmware`**。
2. 等待 2~3 分钟编译变绿，下载底部 Artifacts 里的 `firmware`，解压得到：
   - `spine75_left_central.uf2`（左半边主机，蓝牙广播名 `SPINE-75`）
   - `spine75_right_peripheral.uf2`（右半边从机）
   - `spine75_settings_reset.uf2`（配对重置工具）
3. 详细刷机、分体配对、滚轮/旋钮逻辑与排错见 [docs/ZMK_Firmware_Guide.md](docs/ZMK_Firmware_Guide.md)。

---

## 详细工程文档

- 依赖关系与分层解耦架构：[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- 项目完整总账：[docs/SPINE75_Master_Summary.md](docs/SPINE75_Master_Summary.md)
- 引脚分配与防漏电电路：[docs/pinout_and_circuit.md](docs/pinout_and_circuit.md)
- 坐标与碰撞审计：[docs/coordinates_summary.md](docs/coordinates_summary.md)
- 完整 BOM 与嘉立创省钱策略：[bom/BOM_Summary.md](bom/BOM_Summary.md)
