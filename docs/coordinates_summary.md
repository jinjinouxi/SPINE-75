# Step 1: Split75-ChocV2 精准坐标与几何核对报告

## 1. 关键尺寸汇总
- **拼合外轮廓**：`319.8 mm × 164.3 mm`（严格 `16.00U` 键区 `304.80 × 114.30 mm` + `34.0 mm` 统一额头）
- **中缝公差**：左右每侧内缩 `0.25 mm`（总拼缝 `0.50 mm`，推拢后跨缝轴距严格 `19.050 mm`）
- **总键数**：`86` 键（左半边 `37` 键 + 右半边 `49` 键），外加 2 颗编码器按压开关（左滚轮中键 + 右 EC11 按键）
- **2U 矮轴钢板卫星轴（共 5 组，南侧走钢丝避让上灯位 RGB）**：`Backspace, Enter, LShift, LSpace, RSpace`
- **定位板轴孔**：`14.0 × 14.0 mm`（1.2mm FR4，适配凯华 Choc V2 PG1353）

## 2. 自动化防干涉与间隙审计结果
- **审计结论**：**全部通过 (PASS)**

- Row 0 width = 16.00U (304.80mm) PASS
- Row 1 width = 16.00U (304.80mm) PASS
- Row 2 width = 16.00U (304.80mm) PASS
- Row 3 width = 16.00U (304.80mm) PASS
- Row 4 width = 16.00U (304.80mm) PASS
- Row 5 width = 16.00U (304.80mm) PASS
- Cross-seam F6/F7: dx=19.050mm (exact 0.000mm err) PASS
- Cross-seam 6/7: dx=19.050mm (exact 0.000mm err) PASS
- Cross-seam T/Y: dx=19.050mm (exact 0.000mm err) PASS
- Cross-seam G/H: dx=19.050mm (exact 0.000mm err) PASS
- Cross-seam B/N: dx=19.050mm (exact 0.000mm err) PASS
- Cross-seam LSpace/RSpace: dx=47.625mm (exact 0.000mm err) PASS
- Forehead module min clearance: 2.65mm (L_PWR_SW <-> L_MCU) PASS
- M2 standoff (OD 3.5mm) min clearance: 1.50mm (L_M2_TM <-> L_RST_SW) PASS
- 2U Stab Backspace seam clearance: 117.79mm PASS
- 2U Stab Enter seam clearance: 120.17mm PASS
- 2U Stab LShift seam clearance: 101.12mm PASS
- 2U Stab LSpace seam clearance: 5.87mm PASS
- 2U Stab RSpace seam clearance: 10.63mm PASS

## 3. 额头功能模块精准坐标（以 Esc 左上角为原点 `0, 0`，`+X` 向右，`+Y` 向下）
| ID | 模块名称 | 归属 | 中心 X (mm) | 中心 Y (mm) | 尺寸 W×H (mm) | 备注 |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `L_ROLLER_SLOT` | 鼠标滚轮沉槽 | L | `26.00` | `-19.50` | `9.5 × 26.0` | PCB through-slot for Ø24mm mouse wheel (lower arc drops into cavity) |
| `L_ROLLER_ENC` | 鼠标编码器 | L | `16.50` | `-19.50` | `6.5 × 11.0` | Kailh/TTC 9mm or 11mm mouse encoder (1.75mm hex shaft) |
| `L_ROLLER_SW` | 中键微动 | L | `36.00` | `-18.00` | `6.5 × 12.8` | Mouse wheel middle-click microswitch |
| `L_PWR_SW` | 左电源开关 | L | `46.50` | `-39.50` | `8.7 × 4.4` | SK12D07VG4 2.0mm-pitch 90-deg side slide switch (4mm handle) accessible from top edge |
| `L_MCU` | 左 SuperMini nRF52840 | L | `62.50` | `-25.35` | `18.0 × 33.3` | Central MCU, USB-C flush at top edge (y=-42.5mm) |
| `L_RST_SW` | 左复位 | L | `76.50` | `-38.50` | `4.5 × 4.5` | Tactile reset switch (double-tap for UF2 bootloader) |
| `L_OLED` | 1.3" SH1106 OLED (30°) | L | `103.00` | `-19.50` | `35.4 × 29.0` | Active display 29.4x14.7mm inside 3D-printed 30deg forehead hood; 4-pin I2C header below |
| `R_NAMEPLATE` | SPINE-75 磁吸铭牌 (60×16) | R | `180.00` | `-19.50` | `60.0 × 16.0` | 60x16x3mm cherry wood / brass interchangeable magnetic seesaw nameplate (C2.5 chamfers, rear Ø6.2 magnet) |
| `R_MCU` | 右 SuperMini nRF52840 | R | `228.00` | `-25.35` | `18.0 × 33.3` | Peripheral MCU, USB-C flush at top edge (y=-42.5mm) |
| `R_PWR_SW` | 右电源开关 | R | `245.50` | `-39.50` | `8.6 × 4.5` | Right power slide switch accessible from top edge |
| `R_RST_SW` | 右复位 | R | `256.50` | `-38.50` | `4.5 × 4.5` | Right tactile reset switch |
| `R_EC11` | EC11 旋钮 (Ø21银) | R | `282.00` | `-19.50` | `14.0 × 14.0` (Ø23旋钮) | EC11 15mm D-shaft encoder + Ø21x17mm solid silver knurled aluminum knob (Ø23.4mm well) |
| `L_BATT` | 左 305080 电池 (80×50×3) | L | `62.00` | `57.00` | `82.0 × 52.0` | 3.7V 305080 (3x50x80mm w/ PCM + PH2.0 plug) in 6.0mm L2 cavity + 0.3~0.5mm PP/PET anti-puncture sheet |
| `R_BATT` | 右 305080 电池 (80×50×3) | R | `222.00` | `57.00` | `82.0 × 52.0` | 3.7V 305080 (3x50x80mm w/ PCM + PH2.0 plug) in 6.0mm L2 cavity + 0.3~0.5mm PP/PET anti-puncture sheet |

## 4. 中缝嵌入式钕磁铁坐标（`10×3×2 mm`，置于下层 3mm 亚克力中框）
| ID | 归属 | 磁极朝向中缝 | 中心 X (mm) | 中心 Y (mm) |
| :--- | :---: | :---: | :---: | :---: |
| `MAG1_FH_L` | L | `N` | `131.00` | `-19.50` |
| `MAG1_FH_R` | R | `S` | `135.70` | `-19.50` |
| `MAG2_R01_L` | L | `S` | `131.00` | `19.05` |
| `MAG2_R01_R` | R | `N` | `135.70` | `19.05` |
| `MAG3_R45_L` | L | `N` | `135.76` | `95.25` |
| `MAG3_R45_R` | R | `S` | `140.46` | `95.25` |