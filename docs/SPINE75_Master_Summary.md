# SPINE-75（Split75-ChocV2）全套工程设计总账（v2 审阅加固版）

> 本地项目根目录：`C:\Users\admin\.gemini\antigravity\scratch\split75-chocv2`
> 当前状态：**全栈打板就绪！全部 5 项审阅硬伤已修复：左右 PCB 100% 满布线（ERC 0 / DRC 0 / 未连接 0）+ 邮票孔拼板 + 嘉立创 Gerber/Drill/BOM/CPL 生产包 + 防穿刺 6mm 电池腔 + 安全分流电源架构 + ZMK v0.3 锁定 Commit 绿标固件！**

---

## 1. 配列与机械规格（100% 锁定）
- **命名与定位**：`SPINE-75` — 严格 `16.00U` 标准 ANSI 75% 真分体无线双模矮轴机械键盘（`1U = 19.05 mm`，以弓长棘腹蛛 *Macracantha arcuata* 为品牌图腾）
- **拼合外尺寸**：`319.80 × 164.30 mm`（键区 `304.80 × 114.30 mm` + 左右等高 `34.0 mm` 统一额头，推拢为完整大矩形）
- **外轮廓倒角**：全机外围 4 大角统一 **`C3.0 × 45°` 机甲斜切**（覆盖 1.2mm 定位板、全部亚克力层及 3D 打印额头罩外角）
- **总键数**：**86 键**（左 37 + 右 49）+ **2 颗编码器按压开关**（左滚轮中键 + 右 EC11 按压静音）
  - **F 区**：紧凑 16U 无间隔（左 `Esc + F1~F6 = 7U`，右 `F7~F12 + PrtSc + Ins + Del = 9U`）
  - **底行分裂空格（排法 2）**：
    - 左底行：`LCtrl(1.25) + LWin(1.25) + LAlt(1.25) + LFn(1.25) + LSpace(2.25)` = `7.25U`（`LSpace` 支持 ZMK Layer-Tap：短按空格 / 长按瞬切 `Fn`）
    - 右底行：`RSpace(2.75) + RAlt(1) + RFn(1) + RCtrl(1) + ←(1) + ↓(1) + →(1)` = `8.75U`
- **中缝无缝拼合与 B3 双机械锁**：沿 `F6/F7`、`6/7`、`T/Y`、`G/H`、`B/N`、`LSpace/RSpace` 凹凸咬合，左右各内缩 `0.25 mm`（跨缝轴距误差 `0.000 mm`）；下中框内嵌 **3 对 `10 × 3 × 2 mm` 条形钕磁铁**（N-S 交替防呆），并配备 **B3 上下双机械插销**（上：额头背墙 `Ø3×20mm` 钢芯枪机 L 槽拉栓 + 本色银 `M2×6` 滚花拉柄；下：空格正下方 `L1/L2A` `16mm` 亚光钛灰纯平暗滑栓），分体零凸起、合体三向刚性锁死。
- **大键卫星轴与 PCB 通用避让通槽**：5 组标准直线孔位 MX 十字芯 2U 矮轴钢板卫星轴，**南侧走钢丝**避让上灯位 RGB；PCB 已在全部 10 处卫星轴座位置预开 **通用倒角阶梯 `Edge.Cuts` 避让通槽**（北侧 `7.10 mm` / 南侧 `6.30 mm` × 总长 `14.50 mm @ ±12.00 mm`，同时对这 5 颗大键轴座左侧焊盘微调让位 `+0.45 mm` 保持 `≥ 0.30 mm` 边沿净空），向下通吃哈狐 Chosfox（下探 `5.50 mm`）、凯华 Choc V2、佳达隆 LP 及标准 MX 钢板矮卫。
- **键帽（实选锁定）**：透黑色 PC 透明等高矮球帽 `126 键小全套 (¥81.28)` + 同款透黑无刻 `2.75U (¥5.35)` = **`¥86.63`**（`18.3 × 18.3 × 7.0 mm`，与 `L5` 上框四边均留 `0.775 mm` 净空；装机时 `Caps` 使用增补区居中菊花 `1.75U`）。

---

## 2. 外观配色、外壳堆叠与 `SPINE-75` 可换磁吸铭牌
- **整机配色（方案 3 工业撞色）**：
  - 亚克力叠层：**磨砂黑透**（全套统一 `3.0 mm` 板厚）
  - 3D 打印 30° 额头罩：**钛灰 SLA 光固化树脂**
  - 嘉立创 PCB：**紫色阻焊（1.6mm FR4）** | 定位板：**哑光黑阻焊（1.2mm FR4，14.0×14.0mm 带四角微逃刀轴孔）**
  - 金属点缀：**本色银铝合金滚轮 + 本色银实心直纹 EC11 旋钮帽 (`Ø21×17mm`)**
- **防穿刺全 `3.0 mm` 亚克力 5 层零干涉堆叠（含 `R2.0` 内圆角 + `0.8 mm` 防断微连筋，精确 `17.0 mm` 键区总高）**：
  - `L1` 底板（`3mm × 1`，`z = 0..3mm`，含 Ø3mm 复位针孔 + 纯矢量翻面可读 `RST`/`SPINE-75` 浅雕 + `82×52mm` `305080` 电池框 + **4 处折叠支架精确角标** + **B3 底部 `16mm` 双侧 `0.35mm` 阻尼凹坑暗滑栓槽**）
  - `L2A` 磁铁下中框（`3mm × 1`，`z = 3..6mm`）：嵌 6 处 `10.2×3.2mm` 磁铁槽 + 2 处 `Ø4.0mm` 复位通道 + 键区外圈 10 处 `Ø3.3mm` 铜柱过孔 + `y=102.4..112.6mm` B3 底部滑栓内压片通道（带 0.8mm 运输防断微连筋）
  - `L2B` 底层元件避让中框（`3mm × 1`，`z = 6..9mm`，与 `L2A` 共同构成 `6.0mm` 防穿刺电池腔，扣 `1.85mm` 轴座剩 `4.15mm` 净空）：键区 10 处 `Ø3.3mm` 铜柱过孔，沿中缝和顶墙开让位缺口，PCB 底层器件 0 顶撞
  - `L3` 键区上中框（`3mm × 1`，`z = 9..12mm`，仅键区切齐 `y=-2.5mm` 彻底避让额头罩）：侧边 4 孔集成 `R1.65mm` C 型半圆铜柱让位槽 + 底边 6 孔 `Ø3.3mm` 铜柱过孔，顶部垫 `OD4×1mm` 硅胶 O 圈（压紧约 `0.8mm`）精确凑齐 `3.8mm = 1.6mm PCB + 2.2mm Choc V2 轴腔`（内夹 `2.0mm` Poron 消音棉），稳托 `1.2mm` 哑光黑 FR4 定位板（`z = 12.8..14.0mm`）
  - `L5` 上盖键区边框（`3mm × 1`，`z = 14..17mm`，平接 30° 额头前唇；不装 `L5` 即为 `14.0mm` 极薄悬浮态）
- **左右 30° 斜面 3D 打印额头罩 + B3 双锁 3 小件（V4 平滑 CSG 曲面重构 · 10/10 实心 3D 零干涉验收）**：
  - 彻底淘汰体素阶梯，采用 `manifold3d` 解析平滑 CSG 建模（30° 镜面斜坡 + 全外沿 `C0.8` / 中缝 `C0.35` / 功能口 `45°` 工业倒角 + 背墙 `0.75mm` 凹印正向 `SPINE-75` / `USB` / `I O` / `L R` / 枪机锁止箭头）
  - 全套 10 处固定孔为底面向上 `Ø3.76×4.5mm` 盲孔（已按 SLA `-0.12mm` 光渗补偿 + `C0.4` 导角，AB 胶粘接 `M2×3.5×3mm` 滚花铜嵌件螺母，严禁热熔）；**30° 顶面 100% 完整无坑**，后背墙内建 `Ø6.30mm` 真圆枪机孔（中缝 `C0.5` 自定心漏斗导角）与 **`22°` O 圈预紧凸轮 L 型卡槽**（左 `x=126.5` 停放 + 右 `x=141.0` 落锁，下槽壁加厚至 `2.40mm`，旋转无顶撞）
  - 左额头（`140.6 × 40.0 × 27.5 mm`，`29.30 cm³`，`4,924` 面）：**真 30° 斜面 `45°` 莱卡内倾 OLED 视窗**（`30.8×15.8mm` 精准遮蔽 CH1116 玻璃黑边与排线，内建 `36.8×35.0×2.6mm` 全深定位摇篮与顶部出线缺口，与右铭牌统一 `y=18.5mm` 视平线）+ 倒角滚轮槽 + **三段倒角 `TTC 11mm` 编码器机甲包罩**
  - 右额头（`178.7 × 40.0 × 27.5 mm`，`38.07 cm³`，`6,890` 面）：**72 面真圆 `Ø23.4mm` EC11 旋钮井 + `C1.0` 锥面高光倒角** + **`SPINE-75` 翘翘板磁吸铭牌槽**（`60.4 × 16.4 × 2.5 mm`，`Ø6.30mm` 补偿磁铁坑 + `C0.4` 唇缘微导角）
  - 配套 B3 双锁 3 个平滑 CSG 打印件（总计仅 `1.29 cm³`）：`b3_upper_bolt_body.stl`（64 面真圆 `Ø5.9×32mm` + `C0.8` 鼻锥 + `Ø3×20` 钢销孔 + `Ø3.76` 铜螺母孔）、`b3_lower_latch_slider.stl`（`16×5.6×2.9mm` + 6 道 V 槽 + 双侧弹性阻尼悬臂卡点 `6.30mm` 跨距补偿激光割缝）、`b3_lower_latch_keeper.stl`（`16×9.6×3.0mm` + `Ø4.4×0.45mm` O 圈阻尼摩擦槽 + `Ø3.76` 铜螺母孔）
- **`SPINE-75` 美国樱桃木激光雕刻铭牌（V4-C 定档 · 纯激光平替 A）**：`60.0 × 16.0 × 3.0 mm`，`C2.5` 切角 + `C0.4` 微倒角，美国樱桃木双功率 CO2 激光雕刻（浅雕 15% 棘角蛛足直连闭合蛛网 + 深雕 75% 弓长棘腹蛛 V2-B / `SPINE-75 MK.I` / `1/1`），背面 `(46.0, 8.0)` 处纯激光浅雕 **`Ø6.2 × 1.0 mm`** 浅坑直粘 **`Ø6 × 1 mm`** 强磁对吸（按左起右翘翘板磁吸快拆）。
- **底座支脚方案（方案 A 锁定）**：外贴 **4 个装两段式加厚锌合金折叠垫脚（`¥27.81`，左右后侧各 2 个实现四点稳撑）** + 前缘 4 颗 **`Ø10 × 3 mm` 黑色平顶圆柱硅胶脚垫**找平。

---

## 3. 硬件电路、安全电源架构与统一 BOM 预算
- **双主控**：`SuperMini nRF52840 × 2`（各占 `19/21` GPIO，预留 `P1.02`、`P1.07` 引出至 4P 扩展口 `J_LEXT/J_REXT`）
- **精确 Choc V2 封装**：严格按社区实测 `perigoso/keyswitch-kicad-library` 北灯位 180° 校正——中心孔 `Ø5.05mm` + **单颗定位柱孔 `Ø1.75mm @ (+5.08, -5.08)`** + `CPG135001S30` 轴座孔 `(0, +5.90)` / `(-5.00, +3.80)`
- **安全分流供电与零漏电电路**：
  - `J_BATT` → **`2.0A 1206 PPTC` 自恢复保险丝 (`F_L1/F_R1`)** → `BATT_FUSED`
  - **主控/充电支路（`≤ 0.5A`）**：`BATT_FUSED` → `SK12D07VG4`（2.0mm 脚距侧拨开关）→ `SuperMini B+`（彻底杜绝大电流烤开关）
  - **RGB 支路（`4A` 额定）**：`BATT_FUSED` 直连 `AO3401A`（由 `P0.08 → 2N7002` 控制），关灯或拨断开关时漏电 `< 1 μA`；ZMK 固件限制 `BRT_MAX=50%`（峰值电流 `< 0.9A`）
- **统一总预算**（与 `bom/BOM_Summary.md` / `bom/taobao_shopping_list.csv` / 桌面 Excel 100% 一致）：
  - **首把全包实付**：**¥1,003.57**（含 2 套贴片拼板 PCB、5 层亚克力、左右 FR4 定位板 Gerber、Poron 棉、3D 额头与 B3 双锁件、樱桃木铭牌、实选透黑矮球帽 ¥86.63、全套实选电子件与 M2/B3 五金、4 折叠脚、一拖二分离线与 XFJI 硬壳键盘包）
  - **单把净成本**（扣除多出 1 套备用贴片 PCB ¥95）：**¥908.57**（纯键盘本体不含硬壳包/分离线/折叠脚 ≈ **¥802.34**）

---

## 4. 全套已验证工程文件索引

### 4.1 规格文档、品牌矢量与 BOM
- `docs/brand/` — 弓长棘腹蛛 V2-A / V2-B 高清底稿与独立矢量 SVG、`SPINE75_cherry_v4C_final.png` 定档预览
- `docs/coordinates_summary.md` & `docs/coordinates.json` — Step 1 精准坐标与 19/19 碰撞审计（0 碰撞）
- `docs/pinout_and_circuit.md` — 左右引脚表与安全分流防漏电电路说明
- `bom/BOM_Summary.md`、`bom/jlcpcb_smt_bom.csv`、`bom/jlcpcb_smt_cpl_final.csv`、`bom/taobao_shopping_list.csv`

### 4.2 KiCad 10 满布线硬件工程 & 嘉立创生产包（`KiCad 10.0.9 CLI` 实测验收）
- **左半边**：`hardware/kicad/split75_left/split75_left.kicad_{pro,sch,pcb}` — **ERC 0 错 / DRC 0 错 / 未连接 0**（1,419 走线 + 429 过孔 + 双面 GND 铺铜 + 4 处大键通用卫星轴避让槽 + 实图封装 `SK12D07VG4` / `OLED 1:VCC 2:GND` / `TTC 11mm` 偏移支架孔）
- **右半边**：`hardware/kicad/split75_right/split75_right.kicad_{pro,sch,pcb}` — **ERC 0 错 / DRC 0 错 / 未连接 0**（1,765 走线 + 525 过孔 + 双面 GND 铺铜 + 6 处大键通用卫星轴避让槽 + 实图封装 `SK12D07VG4` / `EC11 Ø1.15 孔 + ±5.6mm 槽`）
- **5mm 工艺边邮票孔拼板**：`hardware/kicad/split75_panel/split75_panel.kicad_pcb` — 上下 5mm 工艺边 + 8 处外缘邮票孔桥连（中缝全 CNC 铣光零毛刺，**DRC 0 错 / 未连接 0**）
- **嘉立创直接下单包（Gerber ZIP + Excellon 钻孔 + SMT BOM + SMT CPL）**：
  - 拼板一键省钱包（首选）：`hardware/kicad/production/split75_panel/`
  - 左右独立分板包：`hardware/kicad/production/split75_left/`、`hardware/kicad/production/split75_right/`

### 4.3 结构加工图纸（DXF / Gerber / STL / SVG）
- **1.2mm FR4 定位板（14.0mm + 微逃刀）**：
  - 嘉立创直接下单 Gerber 包（KiCad DRC 0 错）：`hardware/case/plate_fr4_gerbers/SPINE75_plate_{left,right}_1.2mm_gerbers.zip`
  - 原始 DXF：`hardware/case/plate_left_1.2mm.dxf`、`plate_right_1.2mm.dxf`
- **2.0mm Poron 夹心消音棉**：`hardware/case/foam_poron_2mm.dxf`
- **全 3mm 亚克力 5 层零干涉堆叠 DXF**：`acrylic_L1_bottom_3mm.dxf`（×1）、`acrylic_L2A_magnet_mid_3mm.dxf`（×1）、`acrylic_L2B_pcb_relief_3mm.dxf`（×1）、`acrylic_L3_upper_mid_3mm.dxf`（×1）、`acrylic_L5_top_bezel_3mm.dxf`（×1）
- **30° SLA 额头罩 & B3 双锁水密 STL（V3 枪机 L 槽 + 盲孔 + 3 小件共 5 个 STL）**：`hardware/case/3d_print/forehead_{left,right}_30deg.stl`、`b3_upper_bolt_body.stl`、`b3_lower_latch_{slider,keeper}.stl`
- **`SPINE-75` 美国樱桃木铭牌（V4-C · 背面 1.0mm 浅雕 Ø6×1 强磁槽）**：`hardware/case/nameplate/SPINE75_cherry_60x16x3mm.{dxf,svg,stl}`

### 4.4 ZMK v0.3 固件仓库（仓库根目录直接触发 GitHub Actions）
- `.github/workflows/build.yml`、`build.yaml`、`config/west.yml`（已锁定 `ZMK v0.3` + 原生横屏 `128×64` `englmaxi/zmk-dongle-display` 具体 commit `c6c4be11`）
- `config/split75.conf`、`config/split75.keymap`、`config/boards/shields/split75/*`（已按左 TTC 24 定位 / 右 EC11 20 定位 1:1 精校分传感器触发 + `5ms` 去抖 + 熄屏防烧屏）
- 使用与刷机手册：`docs/ZMK_Firmware_Guide.md`
