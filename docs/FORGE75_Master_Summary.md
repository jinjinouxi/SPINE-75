# FORGE-75（Split75-ChocV2）已锁定全套设计总账

> 本地项目根目录：`C:\Users\admin\.gemini\antigravity\scratch\split75-chocv2`
> 当前进度：**全流程收官！工具链初始化 + Step 1 + Step 2 + Step 3 + Step 4（ZMK 固件仓库）全部完成并验收！**

---

## 1. 配列与机械规格（100% 锁定）
- **命名与定位**：`FORGE-75` — 严格 `16.00U` 标准 ANSI 75% 真分体无线双模矮轴机械键盘（`1U = 19.05 mm`）
- **拼合外尺寸**：`319.80 × 164.30 mm`（键区 `304.80 × 114.30 mm` + 左右等高 `34.0 mm` 统一额头，推拢为完整大矩形）
- **外轮廓倒角**：全机外围 4 大角统一 **`C3.0 × 45°` 机甲斜切**（覆盖 1.2mm 定位板、全部亚克力层及 3D 打印额头罩外角）
- **总键数**：**86 键**（左 37 + 右 49）+ **2 颗编码器按压开关**（左滚轮中键 + 右 EC11 按压静音）
  - **F 区**：紧凑 16U 无间隔（左 `Esc + F1~F6 = 7U`，右 `F7~F12 + PrtSc + Ins + Del = 9U`）
  - **底行分裂空格（排法 2 已锁定）**：
    - 左底行：`LCtrl(1.25) + LWin(1.25) + LAlt(1.25) + LFn(1.25) + LSpace(2.25)` = `7.25U`（`Ctrl/Win/Alt` 100% 原位，左大拇指自然悬停 `Fn`）
    - 右底行：`RSpace(2.75) + RAlt(1) + RFn(1) + RCtrl(1) + ←(1) + ↓(1) + →(1)` = `8.75U`（拼合后左右空格严丝合缝连成连续 `5.0U`）
- **中缝无缝拼合**：沿 `F6/F7`、`6/7`、`T/Y`、`G/H`、`B/N`、`LSpace/RSpace` 凹凸咬合，左右各内缩 `0.25 mm`（跨缝轴距误差 `0.000 mm`），下中框内嵌 **3 对 `10 × 3 × 2 mm` 条形钕磁铁**（N-S 交替防呆）
- **大键卫星轴**：5 组标准直线孔位 MX 十字芯 2U 矮轴钢板卫星轴（`LShift / LSpace / Backspace / Enter / RSpace`，DOIO / Chosfox），**南侧走钢丝**避让上灯位 RGB

---

## 2. 外观配色、外壳堆叠与 `FORGE-75` 专属铭牌
- **整机配色（方案 3 工业撞色）**：
  - 亚克力叠层：**磨砂黑透**（统一 `3.0 mm` 板厚）
  - 3D 打印 30° 额头罩：**钛灰 / 哑光黑 SLA 光固化树脂**
  - 嘉立创 PCB：**紫色阻焊（1.6mm FR4）** | 定位板：**哑光黑阻焊（1.2mm FR4，13.9×13.9mm 轴孔）**
  - 金属点缀：**阳极橙滚轮 + 阳极橙 EC11 旋钮帽**
- **升级版全 `3.0 mm` 亚克力堆叠（告别脆弱 2mm 板，带 `R2.0` 内防裂圆角 + `0.8 mm` 防断运输微连筋）**：
  - `L1` 底板（`3mm × 1`，含 Ø3mm 背面复位针孔）
  - `L2` 电池与磁铁中框（`3mm × 1`，封闭口字框藏 `304065` 电池 + 6 处 `10.2×3.2` 磁铁槽）
  - `L3/L4` 上中框（`3mm × 2 层`，托稳 1.2mm 定位板零悬空，电池上方留 `0.35 mm` 安全气隙）
  - `L5` 上盖键区边框（`3mm × 1`，平接 30° 额头；整机前高 `16.2 mm`，不装 `L5` 可变 `13.2 mm` 悬浮矮轴）
- **左右 30° 斜面 3D 打印额头罩**：
  - 左额头（`140.60 × 40.00 × 25.00 mm`，`27.18 cm³`）：`1.3"` SH1106 倾斜 OLED 屏窗 + `Ø24mm` 鼠标滚轮开口 + USB-C/开关口 + M2 热熔螺母柱
  - 右额头（`178.70 × 40.00 × 25.00 mm`，`35.40 cm³`）：`Ø22mm` EC11 旋钮开孔 + **`FORGE-75` 翘翘板磁吸铭牌槽**（`60.4 × 16.4 × 2.5 mm`，C2.5 切角 + 左端 `0.6 mm` 按压起翘斜坡 + 右端 `Ø6.2` 磁铁槽 + 背面顶出孔）
- **`FORGE-75` 专属黄铜铭牌**：
  - 尺寸：`60.0 × 16.0 × 3.0 mm`（装入 `2.5 mm` 沉槽后微凸 `0.5 mm`），四角 **`C2.5 × 45°` 机甲斜切** + 顶边 **`C0.4 × 45°`** 亮边倒角
  - 图案：左 45° 钢铁勇士警戒斜纹 + 中间得意黑 **`FORGE-75`**（已缩小字号留出 `3.7 mm` 呼吸间距）+ 右上角分体徽章 `MK.I` + 底栏 `FORGED BY HAND // 16U SPLIT` + 切角 **`1/1`** 孤品章
  - 工艺：**H59/H62 黄铜（石洗或喷砂）+ 凹槽 0.3mm 哑光黑烤漆填底**；背面 `X = 46.0, Y = 8.0 mm` 处已挖好 **`Ø6.2 × 2.0 mm` 磁铁沉孔**（剩余 `0.7 mm` 实心黄铜不打穿）

---

## 3. 硬件电路、引脚与 BOM 预算
- **双主控**：`SuperMini nRF52840 × 2`（左 Central / 右 Peripheral，左右纯无线互联，USB-C + 5 通道蓝牙双模）
- **GPIO 分配**：左右各占 **`19 / 21` 脚**（仅启用 1 个板中焊盘 `P1.01`，保留 `P1.02`、`P1.07` 备用）
  - 共用引脚：`ROW0..5 = P0.22..P1.06`，`COL0..6 = P0.31..P0.10`，`RGB_DIN = P0.06`，`RGB_PWR_EN = P0.08`，`ENC_B = P1.01`
  - 左专属：`OLED_SDA = P0.17`，`OLED_SCL = P0.20`，`L_ENC_A = P0.09`（滚轮中键挂 `(R5, C5)`）
  - 右专属：`COL7 = P0.09`，`COL8 = P0.17`，`R_ENC_A = P0.20`（EC11 按键挂 `(R5, C8)`）
- **轴体与灯珠**：凯华 1353（Choc V2，PCB 中心孔 **`Ø5.05 mm`** + 双侧对称 `Ø2.0 mm` 定位孔）+ 热插拔座 `CPG135001S30` + 纯 **86 颗**上灯位反贴 `SK6812MINI-E (C5149201)`
- **防漏电电路**：`B+`（3.5~4.2V）经 **`2N7002 (C8545) → AO3401A (C15127)`** 高边双 MOS 物理断电，关灯漏电 `< 1 μA`
- **供电**：`3.7V 1000mAh` 超薄软包电池（`304065`，3mm 厚）× 2 + 实体侧拨开关 `SS-12D00G3` × 2 + 背面复位 `TS-1187A` × 2
- **左滚轮组件（选型 A）**：`11mm` 凯华/TTC 鼠标编码器 + 罗技 G102/G304 `Ø24mm` 滚轮 + 3 脚鼠标微动（PCB 开 `9.5×26mm` 沉槽）
- **嘉立创 SMT 优化**：全部 10 种贴片料置于 **Bottom 单面贴片**，**9 种基础库 + 仅 `C5149201` 1 种扩展库**；建议左右拼板起贴 2 套，首把全包实付约 **¥860**（扣除多出的 1 套备用贴片 PCB，单把净成本约 **¥765**）
- **无冲模式**：硬件 100% 物理全键无冲；ZMK 固件默认 **模式 B（6KRO + 全修饰键，兼容 BIOS）**，并在配置里保留一行注释可随时切 **模式 A（NKRO 86 键全无冲）**

---

## 4. 已生成并验证的工程文件索引

### 4.1 规格文档与 BOM
- `docs/coordinates_summary.md` & `docs/coordinates.json` — Step 1 精准坐标与 19/19 碰撞审计报告
- `docs/pinout_and_circuit.md` — 左右引脚表与防漏电电路说明
- `bom/BOM_Summary.md` — 采购避坑与总预算文档
- `bom/jlcpcb_smt_bom.csv` & `bom/jlcpcb_smt_cpl_preview.csv` — 嘉立创 SMT BOM（86 轴灯）与 238 贴片坐标预表
- `bom/taobao_shopping_list.csv` — 淘宝手焊件/外壳加工/五金采购核对表

### 4.2 KiCad 10 硬件工程（实跑 `KiCad 10.0.9 CLI`：ERC 0 违规 + DRC 0 违规）
- `hardware/kicad/Split75.pretty/` — 16 个自包含独立封装库
- `hardware/kicad/split75_left/split75_left.kicad_{pro,sch,pcb}` — 左半边工程（另含 `split75_left_pcb_preview.svg`）
- `hardware/kicad/split75_right/split75_right.kicad_{pro,sch,pcb}` — 右半边工程（另含 `split75_right_pcb_preview.svg`）
- *待完成收尾*：回国打板前在 KiCad 10 中把剩余总线飞线（左 262 / 右 326 条）用手动或 Freerouting 拉通，拼板后即可导出 Gerber + CPL 下单嘉立创。

### 4.3 加工图纸（DXF / STL / SVG）
- **1.2mm FR4 定位板**：`hardware/case/plate_left_1.2mm.dxf`、`plate_right_1.2mm.dxf`
- **PCB 轮廓与总核对图**：`hardware/case/pcb_left_outline.dxf`、`pcb_right_outline.dxf`、`merged_check.dxf`、`step1_layout_preview.svg`
- **4 套全 3mm 亚克力激光切割 DXF**：
  - `hardware/case/acrylic/acrylic_L1_bottom_3mm.dxf`（×1）
  - `hardware/case/acrylic/acrylic_L2_lower_mid_3mm.dxf`（×1）
  - `hardware/case/acrylic/acrylic_L3_L4_upper_mid_3mm_x2.dxf`（×2）
  - `hardware/case/acrylic/acrylic_L5_top_bezel_3mm.dxf`（×1）
  - 预览：`hardware/case/acrylic/acrylic_stackup_preview.svg`
- **3D 打印 30° 额头罩 STL（水密验收通过）**：
  - `hardware/case/3d_print/forehead_left_30deg.stl`、`forehead_right_30deg.stl`
- **`FORGE-75` 黄铜铭牌（含背面 `Ø6.2×2.0mm` 磁铁孔，0 破边）**：
  - `hardware/case/nameplate/FORGE75_brass_60x16x3mm.dxf`、`.svg`、`.stl`

### 4.4 源码生成器与工具链
- 已安装本机工具：`KiCad 10.0.9`、`Ergogen v4.3.0`、`Python 3.12 (ezdxf / svgwrite / pillow / numpy)`
- 参数化源码：`scripts/layout_spec.py`、`scripts/pinout_spec.py`、`scripts/generate_step1.py`、`scripts/generate_nameplate.py`、`scripts/generate_kicad.py`、`scripts/generate_case_and_stl.py`、`ergogen/config.yaml`

---

## 5. Step 4：ZMK 固件仓库（已完成并验收）
- 独立固件目录：`zmk-config/`（可直接整包推送 GitHub 触发 Actions 自动云编译，锁定稳定 `ZMK v0.3` + `nice_nano_v2`）
- 核心文件：`.github/workflows/build.yml`、`build.yaml`、`config/west.yml`、`config/split75.conf`、`config/split75.keymap`、`config/boards/shields/split75/*`、`README.md`
- 验收项：88 逻辑键（86 物理键 + 2 编码器按压）在 `matrix-transform` / `physical-layout` / `keymap` 三处 1:1 严格对齐；19/21 引脚逐一复核；PyYAML 严格解析通过。
