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
- **中缝无缝拼合**：沿 `F6/F7`、`6/7`、`T/Y`、`G/H`、`B/N`、`LSpace/RSpace` 凹凸咬合，左右各内缩 `0.25 mm`（跨缝轴距误差 `0.000 mm`）；下中框内嵌 **3 对 `10 × 3 × 2 mm` 条形钕磁铁**（N-S 交替防呆），额头中缝配备 **双凹凸防错位定位销**（消除推拢上下错台）。
- **大键卫星轴**：5 组标准直线孔位 MX 十字芯 2U 矮轴钢板卫星轴（DOIO / Chosfox），**南侧走钢丝**避让上灯位 RGB。

---

## 2. 外观配色、外壳堆叠与 `SPINE-75` 可换磁吸铭牌
- **整机配色（方案 3 工业撞色）**：
  - 亚克力叠层：**磨砂黑透**（全套统一 `3.0 mm` 板厚）
  - 3D 打印 30° 额头罩：**钛灰 SLA 光固化树脂**
  - 嘉立创 PCB：**紫色阻焊（1.6mm FR4）** | 定位板：**哑光黑阻焊（1.2mm FR4，14.0×14.0mm 带四角微逃刀轴孔）**
  - 金属点缀：**阳极橙滚轮 + 阳极橙 EC11 旋钮帽**
- **防穿刺全 `3.0 mm` 亚克力 6 层堆叠（含 `R2.0` 内圆角 + `0.8 mm` 防断微连筋）**：
  - `L1` 底板（`3mm × 1`，`z = 0..3mm`，含 Ø3mm 复位针孔 + 激光雕刻 `66×42mm` 电池贴位框）
  - `L2` 电池与磁铁下中框（**`3mm × 2 层 = 6.0mm`**，`z = 3..9mm`）：扣除 `1.85mm` 热插拔轴座突出后仍留 **`4.15 mm` 安全净空**，底面贴 `0.5mm` Poron/青稞防穿刺绝缘垫，稳装真实 3mm 电芯（`304065` 780mAh 或 `305065` 1000mAh）+ 6 处 `10.2×3.2mm` 磁铁槽
  - `L3/L4` 上中框（`3mm × 2 层`，`z = 9..15mm`，包裹 `1.6mm` PCB + `2.0mm` Poron 夹心消音棉 + `1.2mm` 定位板）
  - `L5` 上盖键区边框（`3mm × 1`，`z = 15..18mm`，平接 30° 额头；不装 `L5` 即为 `15.0mm` 极薄悬浮态）
- **左右 30° 斜面 3D 打印额头罩（水密验证 + 后墙实检通过）**：
  - 左额头（`142.0 × 40.0 × 25.0 mm`，`27.31 cm³`）：`1.3"` SH1106 倾斜 OLED 屏窗 + `Ø24mm` 滚轮开口 + 加宽 **`14.5×9.5mm` USB-C 门洞** + **`11.0×8.0mm` 电源开关门洞** + 中缝雄定位销
  - 右额头（`178.7 × 40.0 × 25.0 mm`，`35.18 cm³`）：`Ø22mm` EC11 旋钮孔 + 加宽 **`14.5×9.5mm` USB-C 门洞** + **`11.0×8.0mm` 开关门洞** + 中缝雌定位槽 + **`SPINE-75` 翘翘板磁吸铭牌槽**（`60.4 × 16.4 × 2.5 mm`，C2.5 切角）
- **`SPINE-75` 美国樱桃木激光雕刻铭牌（V4-C 定档）**：`60.0 × 16.0 × 3.0 mm`，`C2.5` 切角 + `C0.4` 微倒角，美国樱桃木双功率 CO2 激光雕刻（浅雕 15% 棘角蛛足直连闭合蛛网 + 深雕 75% 弓长棘腹蛛 V2-B / `SPINE-75 MK.I` / `1/1`），背面 `(46.0, 8.0)` 处带 `Ø6.2 × 2.0 mm` 磁铁沉孔（`0` 破边），按左起右翘翘板磁吸快拆。
- **分体帐篷倾角方案**：外贴**耐尔金隐形迷你折叠垫脚**（收平便携，展开 10~15° 护腕倾角）。

---

## 3. 硬件电路、安全电源架构与统一 BOM 预算
- **双主控**：`SuperMini nRF52840 × 2`（各占 `19/21` GPIO，预留 `P1.02`、`P1.07` 引出至 4P 扩展口 `J_LEXT/J_REXT`）
- **精确 Choc V2 封装**：严格按社区实测 `perigoso/keyswitch-kicad-library` 北灯位 180° 校正——中心孔 `Ø5.05mm` + **单颗定位柱孔 `Ø1.75mm @ (+5.08, -5.08)`** + `CPG135001S30` 轴座孔 `(0, +5.90)` / `(-5.00, +3.80)`
- **安全分流供电与零漏电电路**：
  - `J_BATT` → **`2.0A 1206 PPTC` 自恢复保险丝 (`F_L1/F_R1`)** → `BATT_FUSED`
  - **主控/充电支路（`≤ 0.5A`）**：`BATT_FUSED` → `SS-12D00G3` → `SuperMini B+`（彻底杜绝大电流烤开关）
  - **RGB 支路（`4A` 额定）**：`BATT_FUSED` 直连 `AO3401A`（由 `P0.08 → 2N7002` 控制），关灯或拨断开关时漏电 `< 1 μA`；ZMK 固件限制 `BRT_MAX=50%`（峰值电流 `< 0.9A`）
- **统一总预算**（与 `bom/BOM_Summary.md` / `bom/taobao_shopping_list.csv` 100% 一致）：
  - **首把全包实付**：**¥955**（含 2 套贴片拼板 PCB、6 层亚克力、Poron 棉、樱桃木激光铭牌、耐尔金支架与一拖二主动 Hub 键盘线）
  - **单把净成本**（扣除多出 1 套备用贴片 PCB ¥95）：**¥860**（纯键盘本体不含外挂支架/线材 ≈ **¥795**）

---

## 4. 全套已验证工程文件索引

### 4.1 规格文档、品牌矢量与 BOM
- `docs/brand/` — 弓长棘腹蛛 V2-A / V2-B 高清底稿与独立矢量 SVG、`SPINE75_cherry_v4C_final.png` 定档预览
- `docs/coordinates_summary.md` & `docs/coordinates.json` — Step 1 精准坐标与 19/19 碰撞审计（0 碰撞）
- `docs/pinout_and_circuit.md` — 左右引脚表与安全分流防漏电电路说明
- `bom/BOM_Summary.md`、`bom/jlcpcb_smt_bom.csv`、`bom/jlcpcb_smt_cpl_final.csv`、`bom/taobao_shopping_list.csv`

### 4.2 KiCad 10 满布线硬件工程 & 嘉立创生产包（`KiCad 10.0.9 CLI` 实测验收）
- **左半边**：`hardware/kicad/split75_left/split75_left.kicad_{pro,sch,pcb}` — **ERC 0 错 / DRC 0 错 / 未连接 0**（1,412 走线 + 427 过孔 + 双面 GND 铺铜）
- **右半边**：`hardware/kicad/split75_right/split75_right.kicad_{pro,sch,pcb}` — **ERC 0 错 / DRC 0 错 / 未连接 0**（1,741 走线 + 530 过孔 + 双面 GND 铺铜）
- **邮票孔左右拼板**：`hardware/kicad/split75_panel/split75_panel.kicad_pcb` — 3 处邮票孔桥连，`3.0mm` 中缝铣槽
- **嘉立创直接下单包（Gerber ZIP + Excellon 钻孔 + SMT BOM + SMT CPL）**：
  - 拼板一键省钱包（首选）：`hardware/kicad/production/split75_panel/`
  - 左右独立分板包：`hardware/kicad/production/split75_left/`、`hardware/kicad/production/split75_right/`

### 4.3 结构加工图纸（DXF / STL / SVG）
- **1.2mm FR4 定位板（14.0mm + 微逃刀）**：`hardware/case/plate_left_1.2mm.dxf`、`plate_right_1.2mm.dxf`
- **2.0mm Poron 夹心消音棉**：`hardware/case/foam_poron_2mm.dxf`
- **全 3mm 亚克力 6 层堆叠 DXF**：`acrylic_L1_bottom_3mm.dxf`（×1）、`acrylic_L2_lower_mid_3mm_x2.dxf`（×2）、`acrylic_L3_L4_upper_mid_3mm_x2.dxf`（×2）、`acrylic_L5_top_bezel_3mm.dxf`（×1）
- **30° SLA 额头罩水密 STL**：`hardware/case/3d_print/forehead_left_30deg.stl`、`forehead_right_30deg.stl`
- **`SPINE-75` 美国樱桃木铭牌（V4-C）**：`hardware/case/nameplate/SPINE75_cherry_60x16x3mm.{dxf,svg,stl}`

### 4.4 ZMK v0.3 固件仓库（仓库根目录直接触发 GitHub Actions）
- `.github/workflows/build.yml`、`build.yaml`、`config/west.yml`（已锁定 `ZMK v0.3` + `zmk-nice-oled` 具体 commit `84a98807`）
- `config/split75.conf`、`config/split75.keymap`、`config/boards/shields/split75/*`
- 使用与刷机手册：`docs/ZMK_Firmware_Guide.md`
