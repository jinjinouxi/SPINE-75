# SPINE-75 依赖关系梳理与分层解耦架构（Architecture & Dependency DAG）

本文档定义了 `SPINE-75`（`Split75-ChocV2`）全栈硬件/结构/固件/采购工程的 **4 层单向依赖架构** 与 **物理实物闸门解耦矩阵**，确保任何单点硬件变更（如量完主控焊盘、定型 2U 卫星轴、切换 OLED 偏移）都只触发最小影响域，绝不牵连无关制造件。

---

## 1. 四层单向依赖架构（Software & CAD Pipeline DAG）

```mermaid
flowchart TD
    subgraph L0["Layer 0 · 纯规格真相源 scripts/spec/ (纯标准库 · 零 I/O)"]
        P["paths.py<br/>路径与 KiCad 10 自动发现"]
        L["layout.py<br/>86 键网格 / 中缝 / 轴孔与卫星轴 / 额头模块 / 铭牌与 B3 接口契约"]
        E["pinout.py<br/>19/21 GPIO 网表 / 29 脚 SuperMini 物理焊盘坐标 / LED 链长"]
    end

    subgraph L1["Layer 1 · 7 个严格隔离的独立域模块 scripts/domains/ (严禁同级互导)"]
        D1["Domain 1 · layout_docs.py<br/>参考轮廓 / 工程蓝图 SVG / coordinates / 2D 审计"]
        D2["Domain 2 · plate_and_foam.py<br/>1.2mm 定位板 DXF + Gerber + 2.0mm Poron 棉"]
        D3["Domain 3 · acrylic_case.py<br/>5 层全 3mm 亚克力 DXF + 堆叠预览"]
        D4["Domain 4 · forehead_stl.py<br/>30° SLA 额头罩 + B3 双锁 3 小件 STL + 3D 碰撞审计"]
        D5["Domain 5 · nameplate.py<br/>SPINE-75 樱桃木铭牌 DXF/SVG/STL"]
        D6["Domain 6 · pcb_kicad → pcb_router → pcb_export<br/>KiCad 原理图/封装 → A* 双层布线 → 嘉立创拼板包"]
        D7["Domain 7 · zmk_firmware.py<br/>只读引脚/V4 显示屏一致性审计 (+ --write-dts)"]
    end

    subgraph L2["Layer 2 · 统一调度与架构防火墙 scripts/build.py"]
        CLI["build.py<br/>自动切换系统 Python / KiCad pcbnew Python + AST 层级防火墙审计"]
    end

    subgraph L3["Layer 3 · 生产交付物与 CI"]
        O_PCB["hardware/kicad/production/ (嘉立创 PCB+SMT)"]
        O_PLT["hardware/case/plate_fr4_gerbers/ & foam_poron_2mm.dxf"]
        O_ACR["hardware/case/acrylic/ (L1~L5 DXF)"]
        O_STL["hardware/case/3d_print/ (5 STL)"]
        O_NP["hardware/case/nameplate/ (V4-C 铭牌)"]
        O_ZMK["config/ + build.yaml → GitHub Actions UF2"]
    end

    L --> D1 & D2 & D3 & D4 & D5 & D6 & D7
    E --> D6 & D7
    P --> D1 & D2 & D3 & D4 & D5 & D6 & D7
    CLI -. 调度与审计 .-> D1 & D2 & D3 & D4 & D5 & D6 & D7

    D2 --> O_PLT
    D3 --> O_ACR
    D4 --> O_STL
    D5 --> O_NP
    D6 --> O_PCB
    D7 -. 只读校验 .-> O_ZMK
```

### 硬性防火墙规则（由 `python scripts/build.py audit` AST 自动校验）
1. **L0 纯净度红线**：`scripts/spec/*` 仅允许导入 Python 标准库，严禁依赖 `ezdxf`、`manifold3d`、`pcbnew`、`PIL`、`svgwrite` 等重型运行时，也不得反向导入 `domains/`。
2. **L1 零横向耦合**：`scripts/domains/*` 中任意域模块**严禁 import 同级域模块**（旧版 `generate_case_and_stl.py` 跨文件 import `generate_step1.py` 以及把 `Poron` 棉硬塞在亚克力/STL 脚本里的耦合已彻底切除）。PCB 内部三阶段（`pcb_kicad` → `pcb_router` → `pcb_export`）仅通过磁盘上的 `.kicad_pcb` 契约文件交接。
3. **ZMK 硬件层与 UX 层解耦**：`config/west.yml`、`build.yaml`、`config/split75.keymap`、`split75_left.conf`、`docs/ZMK_Firmware_Guide.md` 直接由 `config/` 持有（防止旧版脚本把 `zmk-dongle-display` 覆盖回已废弃的 `nice_oled`）；`domains/zmk_firmware.py` 默认仅执行只读 1:1 引脚/显示/YAML 审计，仅在引脚表变更时显式传 `--write-dts` 重写底层 DTS。

---

## 2. 硬件制造与采购物理闸门解耦矩阵

每个物理实物变更只命中**唯一对应域**，其余已定型域 0 返工：

| 物理闸门 / 变更触发点 | 唯一受影响配置文件 | 单条重建命令 | 受影响制造件 | **完全免疫（无需重做/可先下单）** |
| :--- | :--- | :--- | :--- | :--- |
| **闸门 #1**：`DZQJ ProMicro nRF52840` 到货卡尺复核 `B+/B-`、`P1.01/1.02/1.07` + 凯华 1353 定位柱 | `scripts/spec/pinout.py` (`SUPERMINI_EXTRA_PADS`) | `python scripts/build.py pcb` | `hardware/kicad/production/`（嘉立创紫色 PCB+SMT） | 定位板、Poron 棉、5 层亚克力、3D 额头/B3、樱桃木铭牌、ZMK 固件 |
| **闸门 #2**：16 轴体验包试完手感 & 锁定 `2U` 矮轴钢板卫星轴型号 | `scripts/spec/layout.py` (`STAB_*` / `SWITCH_CUTOUT`) | `python scripts/build.py plate` | `plate_{left,right}_1.2mm.{dxf,zip}` + `foam_poron_2mm.dxf` | **PCB 免疫**（已预开 10 处通用阶梯卫星轴避让槽）、5 层亚克力、3D 额头/B3、樱桃木铭牌、ZMK 固件 |
| **闸门 #3a**：`305080` 电池实厚（`≤3.3mm`）与 B3 三小件试装微调 | `scripts/domains/forehead_stl.py` / `spec/layout.py` | `python scripts/build.py stl` | `hardware/case/3d_print/*.stl` | PCB、定位板、樱桃木铭牌、ZMK 固件 |
| **闸门 #3b**：`CH1116` OLED 实测偏移（2px 偏移 vs 0px） | `config/boards/shields/split75/split75_left.overlay` (`segment-offset`) | `python scripts/build.py zmk` → Push 触发 Actions | 仅云编译 `.uf2` 固件 | **全部硬件制造件免疫** |
| **无闸门（已冻结）**：亚克力外壳 / 樱桃木铭牌 / 全部手焊电子件与五金 | 无 | `acrylic` / `nameplate` | 已冻结定型 | 可独立下单采购 |

---

## 3. 常用命令速查

```bash
# 查看全部分层依赖图与 3 大物理闸门
python scripts/build.py graph

# 一键执行 AST 层级防火墙 + ZMK 引脚/显示审计 + BOM 一致性 + 交付物完整性检查
python scripts/build.py audit

# 仅重建单个受影响域（互不干扰）
python scripts/build.py layout       # Domain 1: 参考轮廓、工程蓝图 SVG、coordinates.{json,md}
python scripts/build.py plate        # Domain 2 [闸门 #2]: 1.2mm 定位板 DXF+Gerber + 2.0mm Poron DXF
python scripts/build.py acrylic      # Domain 3: 5 层全 3mm 亚克力 DXF + 预览
python scripts/build.py stl          # Domain 4 [闸门 #3]: 30° 额头罩 + B3 双锁 3 小件 STL + 10/10 3D 碰撞审计
python scripts/build.py nameplate    # Domain 5 [已冻结]: SPINE-75 樱桃木铭牌 DXF/SVG/STL
python scripts/build.py pcb          # Domain 6 [闸门 #1]: KiCad 生成 → pcbnew 自动布线 → 嘉立创拼板导出
python scripts/build.py zmk          # Domain 7: 只读校验 ZMK 引脚与 V4 显示屏配置（--write-dts 仅重写硬件 DTS）
```
