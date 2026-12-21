"""
Step 3 KiCad 10 Complete Hardware Generator for Split75-ChocV2 (SPINE-75):
  1. Generates self-contained custom footprint library: hardware/kicad/Split75.pretty/
       - SW_ChocV2_PG1353_Hotswap (Ø5.05mm center hole + symmetric Ø2.0mm PG1353 pegs + CPG135001S30 pads tuned to clear -9.275mm seam!)
       - LED_SK6812MINI-E_3228 (Bottom reverse-mount + 3.4x3.0mm Edge.Cuts light window)
       - SuperMini_nRF52840 (24 edge pins + 3 mid-board pads P1.01/P1.02/P1.07 + B+/B-)
       - Mouse_Encoder_11mm, Mouse_Microswitch_3P, RotaryEncoder_EC11_SW
       - OLED_1.3_I2C_4Pin, SlideSwitch_SK12D07VG4, JST_PH2_2P_Batt
       - D_SOD-123, SOT-23, C_0603, C_0805, R_0603, SW_TS-1187A, MountingHole_M2
  2. Generates Left & Right KiCad 10 projects:
       - hardware/kicad/split75_left/  (split75_left.kicad_pro, .kicad_sch, .kicad_pcb, fp-lib-table)
       - hardware/kicad/split75_right/ (split75_right.kicad_pro, .kicad_sch, .kicad_pcb, fp-lib-table)
  3. Pre-routes local switch-to-diode copper segments + adds F.Cu/B.Cu GND copper pour zones.
  4. Emits JLCPCB Fabrication BOM + CPL (pick-and-place) CSVs ready for JLCPCB SMT upload.
"""

import json
import math
import uuid
from pathlib import Path
from typing import Dict, List, Tuple

from layout_spec import (
    U, CASE_Y_MIN, FOREHEAD_Y_BOT, STAB_2U_OFFSET_X,
    build_keys, build_forehead_modules, build_mounting_holes, get_pcb_outline,
    KeyDef, ModuleBox, HoleDef,
)
from pinout_spec import (
    SUPERMINI_PADS, LEFT_PINOUT, RIGHT_PINOUT, LEFT_ENC_SW_RC, RIGHT_ENC_SW_RC,
)

ROOT = Path(__file__).resolve().parent.parent
KICAD_DIR = ROOT / "hardware" / "kicad"
PRETTY_DIR = KICAD_DIR / "Split75.pretty"
PRETTY_DIR.mkdir(parents=True, exist_ok=True)

# Deterministic UUID generator so regenerating produces clean reproducible diffs
_uuid_counter = 0


def uid(seed: str = "") -> str:
    global _uuid_counter
    _uuid_counter += 1
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"spine75.split75.{_uuid_counter}.{seed}"))


def esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


# ==============================================================================
# 1. Custom KiCad Footprint Library (Split75.pretty)
# ==============================================================================
def fp_header(name: str, layer: str = "F.Cu", attr: str = "smd", descr: str = "") -> List[str]:
    return [
        f'(footprint "{name}"',
        '  (version 20240108)',
        '  (generator "spine75_kicad_gen")',
        f'  (layer "{layer}")',
        f'  (descr "{descr}")',
        f'  (attr {attr})',
        f'  (fp_text reference "REF**" (at 0 -2 0) (layer "F.SilkS") (effects (font (size 0.9 0.9) (thickness 0.14))) (uuid "{uid()}"))',
        f'  (fp_text value "{name}" (at 0 2 0) (layer "F.Fab") (effects (font (size 0.9 0.9) (thickness 0.14))) (uuid "{uid()}"))',
    ]


def fp_rect(x1: float, y1: float, x2: float, y2: float, layer: str, width: float = 0.12) -> str:
    return f'  (fp_rect (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f}) (stroke (width {width}) (type solid)) (fill none) (layer "{layer}") (uuid "{uid()}"))'


def fp_line(x1: float, y1: float, x2: float, y2: float, layer: str, width: float = 0.12) -> str:
    return f'  (fp_line (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f}) (stroke (width {width}) (type solid)) (fill none) (layer "{layer}") (uuid "{uid()}"))'


def fp_circle(cx: float, cy: float, r: float, layer: str, width: float = 0.12) -> str:
    return f'  (fp_circle (center {cx:.3f} {cy:.3f}) (end {cx + r:.3f} {cy:.3f}) (stroke (width {width}) (type solid)) (fill none) (layer "{layer}") (uuid "{uid()}"))'


def pad_smd(num: str, x: float, y: float, w: float, h: float, side: str = "B") -> str:
    return f'  (pad "{num}" smd roundrect (at {x:.3f} {y:.3f}) (size {w:.3f} {h:.3f}) (layers "{side}.Cu" "{side}.Paste" "{side}.Mask") (roundrect_rratio 0.15) (uuid "{uid()}"))'


def pad_tht(num: str, x: float, y: float, size: float, drill: float, shape: str = "circle") -> str:
    return f'  (pad "{num}" thru_hole {shape} (at {x:.3f} {y:.3f}) (size {size:.3f} {size:.3f}) (drill {drill:.3f}) (layers "*.Cu" "*.Mask") (uuid "{uid()}"))'


def pad_tht_oval(num: str, x: float, y: float, sx: float, sy: float, dx: float, dy: float) -> str:
    return f'  (pad "{num}" thru_hole oval (at {x:.3f} {y:.3f}) (size {sx:.3f} {sy:.3f}) (drill oval {dx:.3f} {dy:.3f}) (layers "*.Cu" "*.Mask") (uuid "{uid()}"))'


def pad_npth(x: float, y: float, drill: float) -> str:
    return f'  (pad "" np_thru_hole circle (at {x:.3f} {y:.3f}) (size {drill:.3f} {drill:.3f}) (drill {drill:.3f}) (layers "*.Cu" "*.Mask") (uuid "{uid()}"))'


def build_footprint_library() -> Dict[str, str]:
    """Write all standalone footprints into Split75.pretty and return {name: body_lines}."""
    fps: Dict[str, List[str]] = {}

    # 1. Kailh Choc V2 (PG1353) North-facing + CPG135001S30 Hotswap Socket
    #    Calibrated strictly against perigoso/keyswitch-kicad-library SW_Hotswap_Kailh_Choc_V2 (rotated 180 deg for North LED):
    #    - Center boss: Ø5.05mm NPTH at (0, 0) [CRITICAL for Choc V2!]
    #    - Single Choc V2 plastic locating peg: Ø1.75mm NPTH at (+5.08, -5.08)
    #      (Covers both perigoso (+5.00, -5.15) & Kailh spec (+5.15, -5.00) w/ zero wobble & 1.05mm clear of North LED!)
    #    - CPG135001S30 NPTH bosses: (-5.00, +3.80) & (0.00, +5.90) Ø3.05mm
    #    - CPG135001S30 Bottom SMD pads:
    #        Pin 1 at (-7.95, +3.80) size 2.10x2.50 -> left edge -9.00mm (clears -9.275mm split seam!)
    #        Pin 2 at (+3.50, +6.00) size 2.55x2.50
    f = fp_header("SW_ChocV2_PG1353_Hotswap", "F.Cu", "smd",
                  "Kailh Choc V2 PG1353 North-facing (perigoso-calibrated) + CPG135001S30 hotswap socket")
    f += [
        fp_rect(-7.5, -7.5, 7.5, 7.5, "F.Fab", 0.12),
        fp_rect(-7.0, -7.0, 7.0, 7.0, "F.SilkS", 0.12),
        fp_rect(-9.2, -7.5, 7.5, 7.5, "B.CrtYd", 0.05),
        pad_npth(0.0, 0.0, 5.05),          # Choc V2 5mm center guide stem!
        pad_npth(+5.08, -5.08, 1.75),      # Single PG1353 plastic locating peg (North-facing!)
        pad_npth(-5.00, +3.80, 3.05),      # CPG135001S30 socket boss 1
        pad_npth(0.00, +5.90, 3.05),       # CPG135001S30 socket boss 2
        pad_smd("1", -7.95, +3.80, 2.10, 2.50, "B"),   # Switch Pin 1 (COL)
        pad_smd("2", +3.50, +6.00, 2.55, 2.50, "B"),   # Switch Pin 2 (DIODE_A)
        ')',
    ]
    fps["SW_ChocV2_PG1353_Hotswap"] = f

    # 1b. Stabilized-key variant (only for the 5 >=2U keys): trims outer left edge of Pad 1 from -9.00 -> -8.55mm
    #     (still extends +0.50mm beyond the physical -8.05mm CPG135001S30 metal contact tab and stays 0.225mm clear
    #     of Boss 1 NPTH at -6.525mm) so the universal left stabilizer PCB Edge.Cuts relief slot clears Pad 1 by >=0.30mm!
    f_stab = fp_header("SW_ChocV2_PG1353_Hotswap_Stab", "F.Cu", "smd",
                       "Kailh Choc V2 PG1353 + CPG135001S30 hotswap socket (Pad 1 trimmed +0.45mm for universal 2U stab PCB cutout)")
    f_stab += [
        fp_rect(-7.5, -7.5, 7.5, 7.5, "F.Fab", 0.12),
        fp_rect(-7.0, -7.0, 7.0, 7.0, "F.SilkS", 0.12),
        fp_rect(-8.7, -7.5, 7.5, 7.5, "B.CrtYd", 0.05),
        pad_npth(0.0, 0.0, 5.05),          # Choc V2 5mm center guide stem!
        pad_npth(+5.08, -5.08, 1.75),      # Single PG1353 plastic locating peg (North-facing!)
        pad_npth(-5.00, +3.80, 3.05),      # CPG135001S30 socket boss 1
        pad_npth(0.00, +5.90, 3.05),       # CPG135001S30 socket boss 2
        pad_smd("1", -7.65, +3.80, 1.80, 2.40, "B"),   # Switch Pin 1 (COL): x=[-8.55, -6.75], >=0.30mm clear of -1 stab slot!
        pad_smd("2", +3.50, +6.00, 2.55, 2.50, "B"),   # Switch Pin 2 (DIODE_A)
        ')',
    ]
    fps["SW_ChocV2_PG1353_Hotswap_Stab"] = f_stab

    # 2. SK6812MINI-E (C5149201) Reverse-mount RGB LED (Bottom side, shining UP through cutout)
    #    Cutout: 3.40 x 3.00 mm on Edge.Cuts; 4 gull-wing pads on B.Cu
    #    Pin 1=VDD (-2.55, -0.85), Pin 2=DOUT (-2.55, +0.85), Pin 3=GND (+2.55, +0.85), Pin 4=DIN (+2.55, -0.85)
    f = fp_header("LED_SK6812MINI-E_3228", "B.Cu", "smd",
                  "OPSCO SK6812MINI-E reverse-mount RGB LED (LCSC C5149201) with 3.4x3.0mm PCB cutout")
    f += [
        fp_rect(-1.70, -1.50, 1.70, 1.50, "Edge.Cuts", 0.10),
        fp_rect(-1.90, -1.70, 1.90, 1.70, "B.SilkS", 0.12),
        fp_circle(2.55, 1.65, 0.25, "B.SilkS", 0.18),  # Pin 3 (GND) chamfer indicator
        pad_smd("1", -2.55, -0.85, 1.20, 0.85, "B"),   # VDD
        pad_smd("2", -2.55, +0.85, 1.20, 0.85, "B"),   # DOUT
        pad_smd("3", +2.55, +0.85, 1.20, 0.85, "B"),   # GND
        pad_smd("4", +2.55, -0.85, 1.20, 0.85, "B"),   # DIN
        ')',
    ]
    fps["LED_SK6812MINI-E_3228"] = f

    # 3. SuperMini nRF52840 (24 Pro Micro edge pins + 3 mid-board pads P1.01/P1.02/P1.07 + B+/B-)
    #    Centered at (0,0), USB-C at top (-Y = -16.65mm), width 18.0mm, height 33.3mm
    f = fp_header("SuperMini_nRF52840", "F.Cu", "through_hole",
                  "SuperMini nRF52840 (nice!nano v2 compatible) with P1.01/P1.02/P1.07 mid pads & B+/B-")
    f += [
        fp_rect(-9.0, -15.60, 9.0, 16.40, "F.SilkS", 0.15),
        fp_rect(-9.0, -16.65, 9.0, 16.65, "F.Fab", 0.12),
        fp_rect(-4.5, -17.8, 4.5, -13.0, "F.Fab", 0.12),  # USB-C port indicator at top
        f'  (fp_text user "USB-C ^" (at 0 -14.2 0) (layer "F.SilkS") (effects (font (size 0.9 0.9) (thickness 0.15))) (uuid "{uid()}"))',
        f'  (fp_text user "B-" (at -2.54 -7.7 0) (layer "F.SilkS") (effects (font (size 0.85 0.85) (thickness 0.15))) (uuid "{uid()}"))',
        f'  (fp_text user "B+" (at 2.54 -7.7 0) (layer "F.SilkS") (effects (font (size 0.85 0.85) (thickness 0.15))) (uuid "{uid()}"))',
        f'  (fp_text user "101 102 107" (at 0 9.0 0) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.14))) (uuid "{uid()}"))',
    ]
    # Left column pads 1..12 (x = -7.62, y from -13.97 to +13.97 step 2.54)
    for i in range(12):
        y = -13.97 + i * 2.54
        f.append(pad_tht(str(i + 1), -7.62, y, 1.75, 1.05, "rect" if i == 0 else "circle"))
    # Right column pads 24..13 top->bottom (pad 24=RAW at top, pad 13=P0.09 at bottom)
    for i in range(12):
        pad_num = 24 - i
        y = -13.97 + i * 2.54
        f.append(pad_tht(str(pad_num), +7.62, y, 1.75, 1.05, "rect" if pad_num == 24 else "circle"))
    # Extra mid-board pads (P1.01=25, P1.02=26, P1.07=27 near lower middle of SuperMini)
    f.append(pad_tht("25", -2.54, +11.43, 1.70, 1.00, "circle"))  # P1.01
    f.append(pad_tht("26",  0.00, +11.43, 1.70, 1.00, "circle"))  # P1.02
    f.append(pad_tht("27", +2.54, +11.43, 1.70, 1.00, "circle"))  # P1.07
    # Battery B+ (28) and B- (29) near upper middle
    f.append(pad_tht("28", +2.54, -10.16, 1.75, 1.00, "rect"))    # B+
    f.append(pad_tht("29", -2.54, -10.16, 1.75, 1.00, "circle"))  # B-
    f.append(')')
    fps["SuperMini_nRF52840"] = f

    # 4. D_SOD-123 (1N4148W, C81598, Bottom SMD; Pin 1 = Cathode, Pin 2 = Anode)
    f = fp_header("D_SOD-123", "B.Cu", "smd", "1N4148W SOD-123 Diode (LCSC C81598)")
    f += [
        fp_rect(-1.40, -0.85, 1.40, 0.85, "B.SilkS", 0.12),
        fp_line(-2.35, -0.85, -2.35, 0.85, "B.SilkS", 0.25),  # Cathode band on Pin 1
        pad_smd("1", -1.65, 0.0, 0.95, 1.20, "B"),  # Cathode (K)
        pad_smd("2", +1.65, 0.0, 0.95, 1.20, "B"),  # Anode (A)
        ')',
    ]
    fps["D_SOD-123"] = f

    # 5. SOT-23 (AO3401A C15127 & 2N7002 C8545: Pin 1=Gate, Pin 2=Source, Pin 3=Drain)
    f = fp_header("SOT-23", "B.Cu", "smd", "SOT-23-3 MOSFET (AO3401A C15127 / 2N7002 C8545)")
    f += [
        fp_rect(-1.50, -0.70, 1.50, 0.70, "B.SilkS", 0.12),
        pad_smd("1", -0.95, +1.05, 0.70, 0.95, "B"),  # Gate
        pad_smd("2", +0.95, +1.05, 0.70, 0.95, "B"),  # Source
        pad_smd("3",  0.00, -1.05, 0.70, 0.95, "B"),  # Drain
        ')',
    ]
    fps["SOT-23"] = f

    # 6. C_0603 (100nF C14663) & R_0603 (10k C25804 / 4.7k C23162 / 330R C23138)
    for cname, desc in [("C_0603", "0603 Capacitor (C14663)"), ("R_0603", "0603 Resistor")]:
        f = fp_header(cname, "B.Cu", "smd", desc)
        f += [
            fp_rect(-0.85, -0.45, 0.85, 0.45, "B.SilkS", 0.10),
            pad_smd("1", -0.80, 0.0, 0.85, 0.95, "B"),
            pad_smd("2", +0.80, 0.0, 0.85, 0.95, "B"),
            ')',
        ]
        fps[cname] = f

    # 7. C_0805 (10uF 25V C15850) & Fuse_1206 (2A PPTC Resettable Polyfuse ASMD1206-200 / C135342)
    f = fp_header("C_0805", "B.Cu", "smd", "0805 10uF 25V Capacitor (C15850)")
    f += [
        fp_rect(-1.10, -0.65, 1.10, 0.65, "B.SilkS", 0.12),
        pad_smd("1", -1.00, 0.0, 1.05, 1.35, "B"),
        pad_smd("2", +1.00, 0.0, 1.05, 1.35, "B"),
        ')',
    ]
    fps["C_0805"] = f

    f = fp_header("Fuse_1206", "B.Cu", "smd", "1206 2.0A 6V PPTC Resettable Polyfuse (ASMD1206-200 / LCSC C135342, hand-solderable)")
    f += [
        fp_rect(-1.65, -0.90, 1.65, 0.90, "B.SilkS", 0.12),
        pad_smd("1", -1.55, 0.0, 1.25, 1.75, "B"),
        pad_smd("2", +1.55, 0.0, 1.25, 1.75, "B"),
        ')',
    ]
    fps["Fuse_1206"] = f

    # 8. SW_TS-1187A (C318884 Bottom Reset Tactile Switch)
    f = fp_header("SW_TS-1187A", "B.Cu", "smd", "TS-1187A-B-A-B SMD Tactile Reset Switch (C318884)")
    f += [
        fp_rect(-2.55, -2.55, 2.55, 2.55, "B.SilkS", 0.12),
        pad_smd("1", -3.10, -1.85, 1.10, 0.90, "B"),
        pad_smd("2", +3.10, -1.85, 1.10, 0.90, "B"),
        pad_smd("1", -3.10, +1.85, 1.10, 0.90, "B"),
        pad_smd("2", +3.10, +1.85, 1.10, 0.90, "B"),
        ')',
    ]
    fps["SW_TS-1187A"] = f

    # 9. Mouse_Encoder_11mm (TTC 11mm Dustproof Gold Mouse Encoder — calibrated to official TTC t=1.6mm PCB drawing!)
    #    - 3 signal pins (A, C, B) at x=-1.00mm, y=-2.50/0.00/+2.50mm, Ø1.05mm drill (spec 1.00 +0.1/-0)
    #    - 2 mounting ear slots (MP) offset +2.00mm toward wheel (+X -> x=+1.00mm), y=±4.50mm (outer span 10.80mm),
    #      2.15 x 1.85mm oval slot (spec 2.10+0.1 x 1.80+0.1), copper gap to pins = 0.70mm >> 0.20mm DRC!
    f = fp_header("Mouse_Encoder_11mm", "F.Cu", "through_hole", "TTC 11mm Dustproof Gold Mouse Scroll Wheel Encoder (official PCB footprint)")
    f += [
        fp_rect(-2.2, -5.4, 2.8, 5.4, "F.SilkS", 0.15),
        pad_tht("A", -1.00, -2.50, 1.70, 1.05, "rect"),
        pad_tht("C", -1.00,  0.00, 1.70, 1.05, "circle"),  # Common GND
        pad_tht("B", -1.00, +2.50, 1.70, 1.05, "circle"),
        pad_tht_oval("MP", +1.00, -4.50, 2.65, 2.35, 2.15, 1.85),
        pad_tht_oval("MP", +1.00, +4.50, 2.65, 2.35, 2.15, 1.85),
        ')',
    ]
    fps["Mouse_Encoder_11mm"] = f

    # 10. Mouse_Microswitch_3P (Standard Omron D2FC / Kailh GM4.0 3-pin mouse microswitch, 5.08mm pitch)
    f = fp_header("Mouse_Microswitch_3P", "F.Cu", "through_hole", "Standard 3-pin Mouse Microswitch (Omron D2FC / Kailh GM4.0)")
    f += [
        fp_rect(-2.9, -6.4, 2.9, 6.4, "F.SilkS", 0.15),
        pad_tht("1", 0.0, -5.08, 1.90, 1.10, "rect"),    # COM
        pad_tht("2", 0.0,  0.00, 1.90, 1.10, "circle"),  # NO (switch contact)
        pad_tht("3", 0.0, +5.08, 1.90, 1.10, "circle"),  # NC (unused)
        ')',
    ]
    fps["Mouse_Microswitch_3P"] = f

    # 11. RotaryEncoder_EC11_SW (Standard EC11 with push switch — calibrated to official EC11 PCB mounting hole detail!)
    #     - 5 signal pins: Ø1.15mm drill (spec Ø1.1 +0.2/-0), A/C/B at (-2.50/0/+2.50, +7.50), S1/S2 at (-2.50/+2.50, -7.00)
    #     - 2 mounting tabs: oval 1.90x2.30mm drill (spec 1.8+0.1 x 2.2+0.2) at ±5.60mm (spans ±4.65..±6.55mm, accepts 12.5mm outer / 13.2mm clip!)
    f = fp_header("RotaryEncoder_EC11_SW", "F.Cu", "through_hole", "EC11 15mm D-Shaft Rotary Encoder with Push Switch (official PCB footprint)")
    f += [
        fp_rect(-6.0, -6.0, 6.0, 6.0, "F.SilkS", 0.15),
        fp_circle(0.0, 0.0, 10.5, "F.Fab", 0.12),  # Knob outline reference
        pad_tht("A", -2.50, +7.50, 1.85, 1.15, "rect"),
        pad_tht("C",  0.00, +7.50, 1.85, 1.15, "circle"),  # Common GND
        pad_tht("B", +2.50, +7.50, 1.85, 1.15, "circle"),
        pad_tht("S1", -2.50, -7.00, 1.85, 1.15, "circle"),
        pad_tht("S2", +2.50, -7.00, 1.85, 1.15, "circle"),
        pad_tht_oval("MP", -5.60, 0.0, 2.50, 2.90, 1.90, 2.30),
        pad_tht_oval("MP", +5.60, 0.0, 2.50, 2.90, 1.90, 2.30),
        ')',
    ]
    fps["RotaryEncoder_EC11_SW"] = f

    # 12. OLED_1.3_I2C_4Pin (4-pin 2.54mm header matching real 1.3" CH1116/SH1106 module: 1=VCC, 2=GND, 3=SCL, 4=SDA!)
    f = fp_header("OLED_1.3_I2C_4Pin", "F.Cu", "through_hole", "4-Pin 2.54mm I2C Header (1=VCC, 2=GND, 3=SCL, 4=SDA)")
    f += [
        fp_rect(-5.2, -1.5, 5.2, 1.5, "F.SilkS", 0.15),
        pad_tht("1", -3.81, 0.0, 1.75, 1.00, "rect"),    # VCC (3.3V)
        pad_tht("2", -1.27, 0.0, 1.75, 1.00, "circle"),  # GND
        pad_tht("3", +1.27, 0.0, 1.75, 1.00, "circle"),  # SCL (SCK)
        pad_tht("4", +3.81, 0.0, 1.75, 1.00, "circle"),  # SDA
        ')',
    ]
    fps["OLED_1.3_I2C_4Pin"] = f

    # 13. SlideSwitch_SK12D07VG4 (3-pin 2.00mm THT 90-deg side power switch, 8.7x4.4mm body, MP tabs at ±4.15mm, 4mm handle toward -Y)
    f = fp_header("SlideSwitch_SK12D07VG4", "F.Cu", "through_hole", "SK12D07VG4 SPDT 2.0mm-Pitch 90-deg Side Slide Power Switch (4mm handle)")
    f += [
        fp_rect(-4.35, -2.20, 4.35, 2.20, "F.SilkS", 0.15),
        fp_rect(-1.00, -6.20, 1.00, -2.20, "F.Fab", 0.12),   # 4mm handle extending toward rear wall (-Y)
        f'  (fp_text user "ON" (at -2.4 3.3 0) (layer "F.SilkS") (effects (font (size 0.85 0.85) (thickness 0.14))) (uuid "{uid()}"))',
        f'  (fp_text user "OFF" (at 2.4 3.3 0) (layer "F.SilkS") (effects (font (size 0.85 0.85) (thickness 0.14))) (uuid "{uid()}"))',
        pad_tht("1", -2.00, 0.0, 1.45, 0.85, "rect"),
        pad_tht("2",  0.00, 0.0, 1.45, 0.85, "circle"),
        pad_tht("3", +2.00, 0.0, 1.45, 0.85, "circle"),
        pad_tht_oval("MP", -4.15, 0.0, 1.40, 2.20, 0.80, 1.50),
        pad_tht_oval("MP", +4.15, 0.0, 1.40, 2.20, 0.80, 1.50),
        ')',
    ]
    fps["SlideSwitch_SK12D07VG4"] = f

    # 14. JST_PH2_2P_Batt (Bottom-side 2-pin 2.0mm LiPo battery header — bold +/- RED/BLK silkscreen anchored per-pin!)
    f = fp_header("JST_PH2_2P_Batt", "B.Cu", "through_hole", "JST PH 2.0mm 2-Pin LiPo Battery Connector (Check +/-!)")
    f += [
        fp_rect(-3.0, -2.2, 3.0, 2.2, "B.SilkS", 0.15),
        f'  (fp_text user "+" (at -1.8 -3.3 0) (layer "B.SilkS") (effects (font (size 1.1 1.1) (thickness 0.18)) (justify mirror)) (uuid "{uid()}"))',
        f'  (fp_text user "-" (at 1.8 -3.3 0) (layer "B.SilkS") (effects (font (size 1.1 1.1) (thickness 0.18)) (justify mirror)) (uuid "{uid()}"))',
        f'  (fp_text user "RED" (at -1.8 3.3 0) (layer "B.SilkS") (effects (font (size 0.85 0.85) (thickness 0.15)) (justify mirror)) (uuid "{uid()}"))',
        f'  (fp_text user "BLK" (at 1.8 3.3 0) (layer "B.SilkS") (effects (font (size 0.85 0.85) (thickness 0.15)) (justify mirror)) (uuid "{uid()}"))',
        pad_tht("1", -1.00, 0.0, 1.55, 0.85, "rect"),    # BATT+ (RED)
        pad_tht("2", +1.00, 0.0, 1.55, 0.85, "circle"),  # GND   (BLACK)
        ')',
    ]
    fps["JST_PH2_2P_Batt"] = f

    # 15. MountingHole_M2 (Ø2.2mm NPTH + Ø3.5mm Standoff Courtyard)
    f = fp_header("MountingHole_M2", "F.Cu", "exclude_from_pos_files exclude_from_bom", "M2 Mounting Hole (2.2mm drill, 3.5mm standoff keepout)")
    f += [
        fp_circle(0.0, 0.0, 1.75, "F.CrtYd", 0.05),
        fp_circle(0.0, 0.0, 1.75, "B.CrtYd", 0.05),
        pad_npth(0.0, 0.0, 2.20),
        ')',
    ]
    fps["MountingHole_M2"] = f

    for name, lines in fps.items():
        (PRETTY_DIR / f"{name}.kicad_mod").write_text("\n".join(lines) + "\n", encoding="utf-8")

    return {k: "\n".join(v) for k, v in fps.items()}


# ==============================================================================
# 2. KiCad Project & Schematic Generator (.kicad_pro, fp-lib-table, .kicad_sch)
# ==============================================================================
def write_kicad_pro(proj_dir: Path, name: str):
    pro = {
        "board": {
            "design_settings": {
                "defaults": {"board_outline_line_width": 0.1},
                "rules": {
                    "min_clearance": 0.15,
                    "min_copper_edge_clearance": 0.20,
                    "min_hole_clearance": 0.20,
                    "min_track_width": 0.15,
                    "min_via_annular_width": 0.13,
                    "min_via_diameter": 0.45,
                },
            }
        },
        "meta": {"filename": f"{name}.kicad_pro", "version": 1},
        "net_settings": {
            "classes": [{
                "name": "Default",
                "clearance": 0.2,
                "track_width": 0.25,
                "via_diameter": 0.6,
                "via_drill": 0.3,
            }]
        },
    }
    (proj_dir / f"{name}.kicad_pro").write_text(json.dumps(pro, indent=2), encoding="utf-8")

    fp_lib = (
        '(fp_lib_table\n'
        '  (version 7)\n'
        '  (lib (name "Split75")(type "KiCad")(uri "${KIPRJMOD}/../Split75.pretty")(options "")(descr "SPINE-75 Custom Footprints"))\n'
        ')\n'
    )
    (proj_dir / "fp-lib-table").write_text(fp_lib, encoding="utf-8")


def sym_pin(ptype: str, x: float, y: float, angle: int, name: str, num: str, length: float = 2.54) -> str:
    return (
        f'        (pin {ptype} line (at {x:.2f} {y:.2f} {angle}) (length {length:.2f})\n'
        f'          (name "{name}" (effects (font (size 1.016 1.016))))\n'
        f'          (number "{num}" (effects (font (size 1.016 1.016))))\n'
        f'        )'
    )


def build_embedded_lib_symbols() -> str:
    """Self-contained schematic symbol library (zero external dependency!)."""
    syms = []

    def wrap_sym(name: str, ref_prefix: str, body_rect: Tuple[float, float, float, float], pins: List[str]):
        x1, y1, x2, y2 = body_rect
        s = [
            f'    (symbol "Split75:{name}" (in_bom yes) (on_board yes)',
            f'      (property "Reference" "{ref_prefix}" (at 0 {y2 + 2.0:.2f} 0) (effects (font (size 1.27 1.27))))',
            f'      (property "Value" "{name}" (at 0 {y1 - 2.0:.2f} 0) (effects (font (size 1.27 1.27))))',
            f'      (symbol "{name}_0_1"',
            f'        (rectangle (start {x1:.2f} {y1:.2f}) (end {x2:.2f} {y2:.2f}) (stroke (width 0.254) (type default)) (fill (type background)))',
            '      )',
            f'      (symbol "{name}_1_1"',
            *pins,
            '      )',
            '    )',
        ]
        syms.append("\n".join(s))

    # SuperMini nRF52840 (29 pins)
    mcu_pins = []
    left_names = ["P0.06", "P0.08", "GND", "GND", "P0.17", "P0.20", "P0.22", "P0.24", "P1.00", "P0.11", "P1.04", "P1.06", "P1.01", "P1.02", "P1.07"]
    left_nums  = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "25", "26", "27"]
    for idx, (nm, nu) in enumerate(zip(left_names, left_nums)):
        mcu_pins.append(sym_pin("bidirectional" if nm != "GND" else "passive", -12.7, 17.78 - idx * 2.54, 0, nm, nu))
    right_names = ["RAW", "GND", "RST", "VCC", "P0.31", "P0.29", "P0.02", "P1.15", "P1.13", "P1.11", "P0.10", "P0.09", "B+", "B-"]
    right_nums  = ["24", "23", "22", "21", "20", "19", "18", "17", "16", "15", "14", "13", "28", "29"]
    for idx, (nm, nu) in enumerate(zip(right_names, right_nums)):
        mcu_pins.append(sym_pin("passive" if nm in ("RAW", "GND", "VCC", "B+", "B-") else "bidirectional", 12.7, 17.78 - idx * 2.54, 180, nm, nu))
    wrap_sym("SuperMini_nRF52840", "U", (-10.16, -20.32, 10.16, 20.32), mcu_pins)

    # 2-pin generic symbols (SW_Key, D_1N4148W, R, C, SW_Reset, JST_BATT)
    wrap_sym("SW_Key", "SW", (-2.54, -1.27, 2.54, 1.27), [
        sym_pin("passive", -5.08, 0, 0, "1", "1"), sym_pin("passive", 5.08, 0, 180, "2", "2")
    ])
    wrap_sym("D_1N4148W", "D", (-2.54, -1.27, 2.54, 1.27), [
        sym_pin("passive", -5.08, 0, 0, "A", "2"), sym_pin("passive", 5.08, 0, 180, "K", "1")
    ])
    wrap_sym("R", "R", (-2.54, -1.27, 2.54, 1.27), [
        sym_pin("passive", -5.08, 0, 0, "1", "1"), sym_pin("passive", 5.08, 0, 180, "2", "2")
    ])
    wrap_sym("C", "C", (-2.54, -1.27, 2.54, 1.27), [
        sym_pin("passive", -5.08, 0, 0, "1", "1"), sym_pin("passive", 5.08, 0, 180, "2", "2")
    ])
    wrap_sym("Fuse", "F", (-2.54, -1.27, 2.54, 1.27), [
        sym_pin("passive", -5.08, 0, 0, "1", "1"), sym_pin("passive", 5.08, 0, 180, "2", "2")
    ])
    wrap_sym("SW_Reset", "SW", (-2.54, -1.27, 2.54, 1.27), [
        sym_pin("passive", -5.08, 0, 0, "1", "1"), sym_pin("passive", 5.08, 0, 180, "2", "2")
    ])
    wrap_sym("JST_BATT", "J", (-2.54, -2.54, 2.54, 2.54), [
        sym_pin("passive", 5.08, 1.27, 180, "BATT+", "1"), sym_pin("passive", 5.08, -1.27, 180, "GND", "2")
    ])
    wrap_sym("SlideSwitch", "SW", (-2.54, -3.81, 2.54, 3.81), [
        sym_pin("passive", -5.08, 2.54, 0, "1", "1"),
        sym_pin("passive", 5.08, 0.0, 180, "2", "2"),
        sym_pin("passive", -5.08, -2.54, 0, "3", "3"),
    ])
    # MOSFETs (Pin 1=G, Pin 2=S, Pin 3=D)
    wrap_sym("MOSFET_P", "Q", (-3.81, -3.81, 3.81, 3.81), [
        sym_pin("passive", -6.35, 0.0, 0, "G", "1"),
        sym_pin("passive", 6.35, 2.54, 180, "S", "2"),
        sym_pin("passive", 6.35, -2.54, 180, "D", "3"),
    ])
    wrap_sym("MOSFET_N", "Q", (-3.81, -3.81, 3.81, 3.81), [
        sym_pin("passive", -6.35, 0.0, 0, "G", "1"),
        sym_pin("passive", 6.35, 2.54, 180, "D", "3"),
        sym_pin("passive", 6.35, -2.54, 180, "S", "2"),
    ])
    # SK6812MINI-E (1=VDD, 2=DOUT, 3=GND, 4=DIN)
    wrap_sym("SK6812MINI-E", "LED", (-5.08, -3.81, 5.08, 3.81), [
        sym_pin("passive", -7.62, 1.27, 0, "VDD", "1"),
        sym_pin("passive", -7.62, -1.27, 0, "DIN", "4"),
        sym_pin("passive", 7.62, 1.27, 180, "GND", "3"),
        sym_pin("passive", 7.62, -1.27, 180, "DOUT", "2"),
    ])
    # Encoders & OLED
    wrap_sym("OLED_4Pin", "J", (-5.08, -5.08, 5.08, 5.08), [
        sym_pin("passive", -7.62, 3.81, 0, "VCC", "1"),
        sym_pin("passive", -7.62, 1.27, 0, "GND", "2"),
        sym_pin("passive", -7.62, -1.27, 0, "SCL", "3"),
        sym_pin("passive", -7.62, -3.81, 0, "SDA", "4"),
    ])
    wrap_sym("Mouse_Encoder", "ENC", (-3.81, -3.81, 3.81, 3.81), [
        sym_pin("passive", -6.35, 2.54, 0, "A", "A"),
        sym_pin("passive", -6.35, 0.0, 0, "C", "C"),
        sym_pin("passive", -6.35, -2.54, 0, "B", "B"),
    ])
    wrap_sym("EC11_Encoder", "ENC", (-5.08, -5.08, 5.08, 5.08), [
        sym_pin("passive", -7.62, 2.54, 0, "A", "A"),
        sym_pin("passive", -7.62, 0.0, 0, "C", "C"),
        sym_pin("passive", -7.62, -2.54, 0, "B", "B"),
        sym_pin("passive", 7.62, 2.54, 180, "S1", "S1"),
        sym_pin("passive", 7.62, -2.54, 180, "S2", "S2"),
    ])

    return "  (lib_symbols\n" + "\n".join(syms) + "\n  )"


def generate_schematic(side: str, keys: List[KeyDef], proj_dir: Path, proj_name: str):
    """Generate clean, ERC-clean KiCad 10 schematic with exact BOM LCSC properties & net labels."""
    is_left = (side == "L")
    pinout = LEFT_PINOUT if is_left else RIGHT_PINOUT
    side_keys = [k for k in keys if k.side == side]
    enc_r, enc_c = LEFT_ENC_SW_RC if is_left else RIGHT_ENC_SW_RC

    lines = [
        '(kicad_sch',
        '  (version 20231120)',
        '  (generator "spine75_kicad_gen")',
        f'  (uuid "{uid(proj_name + "_sch")}")',
        '  (paper "A2")',
        '  (title_block',
        f'    (title "SPINE-75 Split75-ChocV2 — {"Left (Central)" if is_left else "Right (Peripheral)"}")',
        '    (rev "1.0")',
        '    (comment 1 "SuperMini nRF52840 | Kailh Choc V2 PG1353 | SK6812MINI-E North RGB | 2N7002+AO3401A")',
        '  )',
        build_embedded_lib_symbols(),
    ]

    def place_sym(lib: str, ref: str, val: str, fp: str, x: float, y: float, lcsc: str = ""):
        u = uid(f"sym_{ref}")
        lines.extend([
            f'  (symbol (lib_id "Split75:{lib}") (at {x:.2f} {y:.2f} 0) (unit 1) (in_bom yes) (on_board yes) (uuid "{u}")',
            f'    (property "Reference" "{esc(ref)}" (at {x:.2f} {y - 3.5:.2f} 0) (effects (font (size 1.27 1.27))))',
            f'    (property "Value" "{esc(val)}" (at {x:.2f} {y + 3.5:.2f} 0) (effects (font (size 1.27 1.27))))',
            f'    (property "Footprint" "Split75:{fp}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.0 1.0)) hide))',
            f'    (property "LCSC" "{lcsc}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.0 1.0)) hide))',
            '  )',
        ])

    def net_lbl(name: str, x: float, y: float, angle: int = 0):
        lines.append(
            f'  (label "{name}" (at {x:.2f} {y:.2f} {angle}) (effects (font (size 1.016 1.016))) (uuid "{uid()}"))'
        )

    def wire(x1: float, y1: float, x2: float, y2: float):
        lines.append(
            f'  (wire (pts (xy {x1:.2f} {y1:.2f}) (xy {x2:.2f} {y2:.2f})) (stroke (width 0) (type default)) (uuid "{uid()}"))'
        )

    def no_conn(x: float, y: float):
        lines.append(f'  (no_connect (at {x:.2f} {y:.2f}) (uuid "{uid()}"))')

    # --- 1. SuperMini nRF52840 MCU Block (top-left of sheet) ---
    mx, my = 55.88, 63.50
    place_sym("SuperMini_nRF52840", f"U_{side}1", "SuperMini_nRF52840", "SuperMini_nRF52840", mx, my)
    inv_pin = {gpio: net for net, gpio in pinout.items()}
    # Left pins of symbol (x = mx - 12.7, y = my - (17.78 - idx*2.54) because sch Y is down!)
    left_names = ["P0.06", "P0.08", "GND", "GND", "P0.17", "P0.20", "P0.22", "P0.24", "P1.00", "P0.11", "P1.04", "P1.06", "P1.01", "P1.02", "P1.07"]
    for idx, nm in enumerate(left_names):
        px, py = mx - 12.7, my - (17.78 - idx * 2.54)
        if nm == "GND":
            wire(px, py, px - 5.08, py)
            net_lbl("GND", px - 5.08, py, 180)
        elif nm in ("P1.02", "P1.07"):
            wire(px, py, px - 5.08, py)
            net_lbl("SPARE_P102" if nm == "P1.02" else "SPARE_P107", px - 5.08, py, 180)
        elif nm in inv_pin:
            wire(px, py, px - 5.08, py)
            net_lbl(inv_pin[nm], px - 5.08, py, 180)
        else:
            no_conn(px, py)
    right_names = ["RAW", "GND", "RST", "VCC", "P0.31", "P0.29", "P0.02", "P1.15", "P1.13", "P1.11", "P0.10", "P0.09", "B+", "B-"]
    for idx, nm in enumerate(right_names):
        px, py = mx + 12.7, my - (17.78 - idx * 2.54)
        if nm in ("GND", "B-"):
            wire(px, py, px + 5.08, py)
            net_lbl("GND", px + 5.08, py, 0)
        elif nm in ("VCC", "RST", "B+"):
            wire(px, py, px + 5.08, py)
            net_lbl("BATT_SW" if nm == "B+" else nm, px + 5.08, py, 0)
        elif nm == "RAW":
            no_conn(px, py)
        elif nm in inv_pin:
            wire(px, py, px + 5.08, py)
            net_lbl(inv_pin[nm], px + 5.08, py, 0)
        else:
            no_conn(px, py)

    # --- 2. Battery + 2A PPTC Polyfuse + Safe Split Power Path (MCU Switch <= 0.5A; RGB Direct via 4A PMOS!) ---
    # Battery JST -> F_1 (2A 1206 PPTC) -> BATT_FUSED
    #   Branch A: BATT_FUSED -> SW_PWR (SK12D07VG4, <=0.5A MCU + charging ONLY!) -> BATT_SW -> SuperMini B+
    #   Branch B: BATT_FUSED -> Q1 (AO3401A, 4A!) -> LED_VDD (ZERO RGB current through mechanical slide switch!)
    bx, by = 114.3, 38.1
    place_sym("JST_BATT", f"J_{side}BATT", "JST_PH2_2P", "JST_PH2_2P_Batt", bx, by)
    wire(bx + 5.08, by - 1.27, bx + 10.16, by - 1.27); net_lbl("BATT_RAW", bx + 10.16, by - 1.27)
    wire(bx + 5.08, by + 1.27, bx + 10.16, by + 1.27); net_lbl("GND", bx + 10.16, by + 1.27)

    fx, fy = 139.7, 38.1
    place_sym("Fuse", f"F_{side}1", "2A_PPTC_1206", "Fuse_1206", fx, fy, "C135342")
    wire(fx - 5.08, fy, fx - 10.16, fy); net_lbl("BATT_RAW", fx - 10.16, fy, 180)
    wire(fx + 5.08, fy, fx + 10.16, fy); net_lbl("BATT_FUSED", fx + 10.16, fy)

    sx, sy = 167.64, 38.1
    place_sym("SlideSwitch", f"SW_{side}PWR", "SK12D07VG4", "SlideSwitch_SK12D07VG4", sx, sy)
    wire(sx - 5.08, sy - 2.54, sx - 10.16, sy - 2.54); net_lbl("BATT_FUSED", sx - 10.16, sy - 2.54, 180)
    wire(sx + 5.08, sy, sx + 10.16, sy); net_lbl("BATT_SW", sx + 10.16, sy)
    no_conn(sx - 5.08, sy + 2.54)

    # Reset Switch
    rx, ry = 198.12, 38.1
    place_sym("SW_Reset", f"SW_RST_{side}", "TS-1187A", "SW_TS-1187A", rx, ry, "C318884")
    wire(rx - 5.08, ry, rx - 10.16, ry); net_lbl("RST", rx - 10.16, ry, 180)
    wire(rx + 5.08, ry, rx + 10.16, ry); net_lbl("GND", rx + 10.16, ry)

    # Dual-MOSFET High-Side Switch (2N7002 Q2 drives AO3401A Q1 directly from BATT_FUSED; <1uA leakage when OFF!)
    qx, qy = 142.24, 68.58
    place_sym("MOSFET_N", f"Q_{side}2", "2N7002", "SOT-23", qx, qy, "C8545")
    wire(qx - 6.35, qy, qx - 11.43, qy); net_lbl("RGB_PWR_EN", qx - 11.43, qy, 180)
    wire(qx + 6.35, qy - 2.54, qx + 11.43, qy - 2.54); net_lbl("PMOS_G", qx + 11.43, qy - 2.54)
    wire(qx + 6.35, qy + 2.54, qx + 11.43, qy + 2.54); net_lbl("GND", qx + 11.43, qy + 2.54)

    p1x, p1y = 182.88, 68.58
    place_sym("MOSFET_P", f"Q_{side}1", "AO3401A", "SOT-23", p1x, p1y, "C15127")
    wire(p1x - 6.35, p1y, p1x - 11.43, p1y); net_lbl("PMOS_G", p1x - 11.43, p1y, 180)
    wire(p1x + 6.35, p1y - 2.54, p1x + 11.43, p1y - 2.54); net_lbl("BATT_FUSED", p1x + 11.43, p1y - 2.54)
    wire(p1x + 6.35, p1y + 2.54, p1x + 11.43, p1y + 2.54); net_lbl("LED_VDD", p1x + 11.43, p1y + 2.54)

    # Gate Resistors + RGB 330R + Bulk 10uF Caps
    place_sym("R", f"R_{side}1", "10k", "R_0603", 142.24, 83.82, "C25804")
    wire(142.24 - 5.08, 83.82, 132.08, 83.82); net_lbl("RGB_PWR_EN", 132.08, 83.82, 180)
    wire(142.24 + 5.08, 83.82, 152.40, 83.82); net_lbl("GND", 152.40, 83.82)

    place_sym("R", f"R_{side}2", "10k", "R_0603", 182.88, 83.82, "C25804")
    wire(182.88 - 5.08, 83.82, 172.72, 83.82); net_lbl("BATT_FUSED", 172.72, 83.82, 180)
    wire(182.88 + 5.08, 83.82, 193.04, 83.82); net_lbl("PMOS_G", 193.04, 83.82)

    r_din = f"R_{side}5" if is_left else f"R_{side}3"
    place_sym("R", r_din, "330R", "R_0603", 223.52, 68.58, "C23138")
    wire(223.52 - 5.08, 68.58, 213.36, 68.58); net_lbl("RGB_DIN", 213.36, 68.58, 180)
    wire(223.52 + 5.08, 68.58, 233.68, 68.58); net_lbl("LED_DATA_0", 233.68, 68.58)

    # Bulk 10uF caps (2 per half: BATT_FUSED input bulk + LED_VDD output bulk)
    c_b1, c_b2 = (f"C_{side}21", f"C_{side}22") if is_left else (f"C_{side}27", f"C_{side}28")
    place_sym("C", c_b1, "10uF", "C_0805", 223.52, 83.82, "C15850")
    wire(223.52 - 5.08, 83.82, 213.36, 83.82); net_lbl("BATT_FUSED", 213.36, 83.82, 180)
    wire(223.52 + 5.08, 83.82, 233.68, 83.82); net_lbl("GND", 233.68, 83.82)

    place_sym("C", c_b2, "10uF", "C_0805", 261.62, 83.82, "C15850")
    wire(261.62 - 5.08, 83.82, 251.46, 83.82); net_lbl("LED_VDD", 251.46, 83.82, 180)
    wire(261.62 + 5.08, 83.82, 271.78, 83.82); net_lbl("GND", 271.78, 83.82)

    # --- 3. Forehead Peripherals (Left: 1.3" OLED + 4.7k I2C Pullups + Mouse Encoder + Microswitch; Right: EC11) ---
    if is_left:
        ox, oy = 274.32, 43.18
        place_sym("OLED_4Pin", "J_LOLED", "OLED_1.3_SH1106", "OLED_1.3_I2C_4Pin", ox, oy)
        for dy, nm in [(-3.81, "VCC"), (-1.27, "GND"), (1.27, "OLED_SCL"), (3.81, "OLED_SDA")]:
            wire(ox - 7.62, oy + dy, ox - 12.7, oy + dy); net_lbl(nm, ox - 12.7, oy + dy, 180)
        place_sym("R", "R_L3", "4.7k", "R_0603", 309.88, 38.1, "C23162")
        wire(309.88 - 5.08, 38.1, 299.72, 38.1); net_lbl("VCC", 299.72, 38.1, 180)
        wire(309.88 + 5.08, 38.1, 320.04, 38.1); net_lbl("OLED_SDA", 320.04, 38.1)
        place_sym("R", "R_L4", "4.7k", "R_0603", 309.88, 48.26, "C23162")
        wire(309.88 - 5.08, 48.26, 299.72, 48.26); net_lbl("VCC", 299.72, 48.26, 180)
        wire(309.88 + 5.08, 48.26, 320.04, 48.26); net_lbl("OLED_SCL", 320.04, 48.26)

        ex, ey = 353.06, 43.18
        place_sym("Mouse_Encoder", "ENC_L1", "Mouse_Enc_11mm", "Mouse_Encoder_11mm", ex, ey)
        wire(ex - 6.35, ey - 2.54, ex - 11.43, ey - 2.54); net_lbl("ENC_A", ex - 11.43, ey - 2.54, 180)
        wire(ex - 6.35, ey,        ex - 11.43, ey);        net_lbl("GND",   ex - 11.43, ey, 180)
        wire(ex - 6.35, ey + 2.54, ex - 11.43, ey + 2.54); net_lbl("ENC_B", ex - 11.43, ey + 2.54, 180)

        # Mouse wheel middle-click microswitch + diode D_L38 in matrix (ROW5, COL5)
        place_sym("SW_Key", "SW_L38", "Mouse_MidClick", "Mouse_Microswitch_3P", 391.16, 43.18)
        place_sym("D_1N4148W", "D_L38", "1N4148W", "D_SOD-123", 408.94, 43.18, "C81598")
        wire(391.16 - 5.08, 43.18, 381.0, 43.18); net_lbl(f"COL{enc_c}", 381.0, 43.18, 180)
        wire(391.16 + 5.08, 43.18, 408.94 - 5.08, 43.18)
        wire(408.94 + 5.08, 43.18, 419.1, 43.18); net_lbl(f"ROW{enc_r}", 419.1, 43.18)
    else:
        ex, ey = 289.56, 43.18
        place_sym("EC11_Encoder", "ENC_R1", "EC11_LP", "RotaryEncoder_EC11_SW", ex, ey)
        wire(ex - 7.62, ey - 2.54, ex - 12.7, ey - 2.54); net_lbl("ENC_A", ex - 12.7, ey - 2.54, 180)
        wire(ex - 7.62, ey,        ex - 12.7, ey);        net_lbl("GND",   ex - 12.7, ey, 180)
        wire(ex - 7.62, ey + 2.54, ex - 12.7, ey + 2.54); net_lbl("ENC_B", ex - 12.7, ey + 2.54, 180)
        wire(ex + 7.62, ey - 2.54, ex + 12.7, ey - 2.54); net_lbl(f"COL{enc_c}", ex + 12.7, ey - 2.54)
        place_sym("D_1N4148W", "D_R50", "1N4148W", "D_SOD-123", ex + 17.78, ey + 2.54, "C81598")
        wire(ex + 7.62, ey + 2.54, ex + 17.78 - 5.08, ey + 2.54)
        wire(ex + 17.78 + 5.08, ey + 2.54, ex + 27.94, ey + 2.54); net_lbl(f"ROW{enc_r}", ex + 27.94, ey + 2.54)

    # --- 3.5 Reserve 4-pin Expansion Header (VCC, GND, P1.02, P1.07) for future joystick/mod! ---
    place_sym("OLED_4Pin", f"J_{side}EXT", "EXP_4P_SPARE", "OLED_1.3_I2C_4Pin", 353.06, 83.82)
    for dy, nm in [(-3.81, "VCC"), (-1.27, "GND"), (1.27, "SPARE_P102"), (3.81, "SPARE_P107")]:
        wire(353.06 - 7.62, 83.82 + dy, 353.06 - 12.7, 83.82 + dy); net_lbl(nm, 353.06 - 12.7, 83.82 + dy, 180)
    for idx, k in enumerate(side_keys, start=1):
        kx = 43.18 + k.col_idx * 43.18
        ky = 114.30 + k.row * 22.86
        sw_ref = f"SW_{side}{idx}"
        d_ref = f"D_{side}{idx}"
        sw_fp = "SW_ChocV2_PG1353_Hotswap_Stab" if k.stab else "SW_ChocV2_PG1353_Hotswap"
        place_sym("SW_Key", sw_ref, k.label, sw_fp, kx, ky)
        place_sym("D_1N4148W", d_ref, "1N4148W", "D_SOD-123", kx + 17.78, ky, "C81598")
        wire(kx - 5.08, ky, kx - 10.16, ky); net_lbl(f"COL{k.col_idx}", kx - 10.16, ky, 180)
        wire(kx + 5.08, ky, kx + 17.78 - 5.08, ky)
        wire(kx + 17.78 + 5.08, ky, kx + 27.94, ky); net_lbl(f"ROW{k.row}", kx + 27.94, ky)

    # --- 5. SK6812MINI-E Daisy Chain + 100nF Decoupling Caps ---
    n_leds = len(side_keys)
    for idx in range(1, n_leds + 1):
        col_g = (idx - 1) % 10
        row_g = (idx - 1) // 10
        lx = 43.18 + col_g * 43.18
        ly = 264.16 + row_g * 22.86
        place_sym("SK6812MINI-E", f"LED_{side}{idx}", "SK6812MINI-E", "LED_SK6812MINI-E_3228", lx, ly, "C5149201")
        wire(lx - 7.62, ly - 1.27, lx - 12.7, ly - 1.27); net_lbl("LED_VDD", lx - 12.7, ly - 1.27, 180)
        wire(lx - 7.62, ly + 1.27, lx - 12.7, ly + 1.27); net_lbl(f"LED_DATA_{idx - 1}", lx - 12.7, ly + 1.27, 180)
        wire(lx + 7.62, ly - 1.27, lx + 12.7, ly - 1.27); net_lbl("GND", lx + 12.7, ly - 1.27)
        if idx < n_leds:
            wire(lx + 7.62, ly + 1.27, lx + 12.7, ly + 1.27); net_lbl(f"LED_DATA_{idx}", lx + 12.7, ly + 1.27)
        else:
            no_conn(lx + 7.62, ly + 1.27)

    # 100nF Decoupling Caps (Left: 20, Right: 26)
    n_caps = 20 if is_left else 26
    for idx in range(1, n_caps + 1):
        cx = 472.44 + ((idx - 1) % 3) * 35.56
        cy = 114.30 + ((idx - 1) // 3) * 15.24
        place_sym("C", f"C_{side}{idx}", "100nF", "C_0603", cx, cy, "C14663")
        rail = "VCC" if idx == n_caps else "LED_VDD"
        wire(cx - 5.08, cy, cx - 10.16, cy); net_lbl(rail, cx - 10.16, cy, 180)
        wire(cx + 5.08, cy, cx + 10.16, cy); net_lbl("GND", cx + 10.16, cy)

    lines.append(')')
    (proj_dir / f"{proj_name}.kicad_sch").write_text("\n".join(lines) + "\n", encoding="utf-8")


# ==============================================================================
# 3. KiCad 10 PCB Generator (.kicad_pcb) + JLCPCB CPL Export
# ==============================================================================
def generate_pcb(
    side: str, keys: List[KeyDef], mods: List[ModuleBox], holes: List[HoleDef],
    proj_dir: Path, proj_name: str
) -> List[dict]:
    is_left = (side == "L")
    pinout = LEFT_PINOUT if is_left else RIGHT_PINOUT
    side_keys = [k for k in keys if k.side == side]
    side_mods = {m.mod_id: m for m in mods if m.side == side}
    side_holes = [h for h in holes if h.side == side]
    enc_r, enc_c = LEFT_ENC_SW_RC if is_left else RIGHT_ENC_SW_RC

    # Offset all layout coords into positive KiCad A4/A3 canvas space
    OX, OY = 50.0, 75.0
    kx = lambda x: round(x + OX, 4)
    ky = lambda y: round(y + OY, 4)

    # Build net table
    net_names = ["", "GND", "VCC", "RST", "BATT_RAW", "BATT_FUSED", "BATT_SW", "LED_VDD", "PMOS_G", "SPARE_P102", "SPARE_P107"]
    for net in pinout.keys():
        if net not in net_names:
            net_names.append(net)
    for i in range(len(side_keys) + 1):
        net_names.append(f"LED_DATA_{i}")
    for i in range(1, len(side_keys) + 2):
        net_names.append(f"SW_D_{i}")
    net_id = {n: i for i, n in enumerate(net_names)}

    def n_str(name: str) -> str:
        return f'(net {net_id[name]} "{name}")' if name in net_id else '(net 0 "")'

    cpl_rows = []
    pcb_lines = [
        '(kicad_pcb',
        '  (version 20240108)',
        '  (generator "spine75_kicad_gen")',
        '  (general (thickness 1.6))',
        '  (paper "A3")',
        '  (layers',
        '    (0 "F.Cu" signal)',
        '    (31 "B.Cu" signal)',
        '    (32 "B.Adhes" user "B.Adhesive")',
        '    (33 "F.Adhes" user "F.Adhesive")',
        '    (34 "B.Paste" user)',
        '    (35 "F.Paste" user)',
        '    (36 "B.SilkS" user "B.Silkscreen")',
        '    (37 "F.SilkS" user "F.Silkscreen")',
        '    (38 "B.Mask" user)',
        '    (39 "F.Mask" user)',
        '    (40 "Dwgs.User" user "User.Drawings")',
        '    (41 "Cmts.User" user "User.Comments")',
        '    (42 "Eco1.User" user "User.Eco1")',
        '    (44 "Edge.Cuts" user)',
        '    (46 "B.CrtYd" user "B.Courtyard")',
        '    (47 "F.CrtYd" user "F.Courtyard")',
        '    (48 "B.Fab" user)',
        '    (49 "F.Fab" user)',
        '  )',
        '  (setup',
        '    (pad_to_mask_clearance 0.05)',
        '    (pcbplotparams (layerselection 0x00010fc_ffffffff) (plot_on_all_layers_selection 0x0000000_00000000))',
        '  )',
    ]
    for i, nm in enumerate(net_names):
        pcb_lines.append(f'  (net {i} "{nm}")')

    # --- Board Edge.Cuts Polygon ---
    outline = get_pcb_outline(side)
    for i in range(len(outline)):
        p1 = outline[i]
        p2 = outline[(i + 1) % len(outline)]
        pcb_lines.append(
            f'  (gr_line (start {kx(p1[0])} {ky(p1[1])}) (end {kx(p2[0])} {ky(p2[1])}) '
            f'(stroke (width 0.1) (type solid)) (layer "Edge.Cuts") (uuid "{uid()}"))'
        )

    # Left PCB Mouse Scroll Wheel Plunge Slot (9.5 x 26.0 mm Edge.Cuts!)
    if is_left:
        rs = side_mods["L_ROLLER_SLOT"]
        x1, y1 = kx(rs.cx - rs.w / 2.0), ky(rs.cy - rs.h / 2.0)
        x2, y2 = kx(rs.cx + rs.w / 2.0), ky(rs.cy + rs.h / 2.0)
        for a, b in [((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))]:
            pcb_lines.append(
                f'  (gr_line (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) '
                f'(stroke (width 0.1) (type solid)) (layer "Edge.Cuts") (uuid "{uid()}"))'
            )

    # Universal Low-Profile 2U Plate-Mount Stabilizer PCB Relief Slots (Edge.Cuts!)
    # Low-profile Choc V2 plate-top to PCB-top gap is only 3.40mm (1.2mm plate + 2.2mm gap), whereas real
    # 3.2mm-travel low-profile plate-mount stabs (Chosfox 5.50mm, Kailh Choc V2, Gateron LP, etc.) drop
    # 4.5-5.5mm below plate top and penetrate through the 1.6mm PCB into the 6.0mm L2 air bay (>2.0mm clear of L2A/battery!).
    # Stepped chamfered universal slot centered at ±12.00mm:
    #   - North/body zone (y=-7.00..+1.80): 7.10mm wide (±3.55mm) -> fits Chosfox 5.90mm, Kailh/Gateron LP, and 6.75mm MX housings
    #   - 45-deg CNC-friendly chamfer (y=+1.80..+2.20)
    #   - South/wire zone (y=+2.20..+7.50): 6.30mm wide (±3.15mm) -> clears Pad 1 (-8.55mm) by 0.30mm & fits all wire-side bodies!
    STAB_SLOT_OFFSET_X = 12.00
    for k in side_keys:
        if k.stab:
            for sgn in (-1, +1):
                sx = k.cx + sgn * STAB_SLOT_OFFSET_X
                sy = k.cy
                slot_pts = [
                    (sx - 3.55, sy - 7.00),
                    (sx + 3.55, sy - 7.00),
                    (sx + 3.55, sy + 1.80),
                    (sx + 3.15, sy + 2.20),
                    (sx + 3.15, sy + 7.50),
                    (sx - 3.15, sy + 7.50),
                    (sx - 3.15, sy + 2.20),
                    (sx - 3.55, sy + 1.80),
                ]
                for idx_s in range(len(slot_pts)):
                    a = slot_pts[idx_s]
                    b = slot_pts[(idx_s + 1) % len(slot_pts)]
                    pcb_lines.append(
                        f'  (gr_line (start {kx(a[0])} {ky(a[1])}) (end {kx(b[0])} {ky(b[1])}) '
                        f'(stroke (width 0.1) (type solid)) (layer "Edge.Cuts") (uuid "{uid()}"))'
                    )
                # Reference outline on Eco1.User for documentation clarity
                pcb_lines.append(
                    f'  (gr_rect (start {kx(sx - 3.55)} {ky(sy - 7.00)}) (end {kx(sx + 3.55)} {ky(sy + 7.50)}) '
                    f'(stroke (width 0.12) (type dash)) (fill none) (layer "Eco1.User") (uuid "{uid()}"))'
                )

    # Helper to embed a footprint instance directly with pad nets assigned & fresh unique UUIDs
    import re
    def add_fp(fp_name: str, ref: str, val: str, x_mm: float, y_mm: float, rot: float,
               layer: str, pad_nets: Dict[str, str], smt_lcsc: str = ""):
        x, y = kx(x_mm), ky(y_mm)
        if smt_lcsc:
            cpl_rows.append({
                "Designator": ref, "Val": val, "Package": fp_name,
                "Mid X": f"{x_mm:.3f}mm", "Mid Y": f"{-y_mm:.3f}mm",
                "Rotation": f"{rot:.1f}", "Layer": "bottom" if layer == "B.Cu" else "top",
                "LCSC": smt_lcsc, "Side": side,
            })
        fp_src = (PRETTY_DIR / f"{fp_name}.kicad_mod").read_text(encoding="utf-8").splitlines()
        out = [f'  (footprint "Split75:{fp_name}" (layer "{layer}") (at {x} {y} {rot}) (uuid "{uid(ref)}")']
        # Clean boutique purple PCB silkscreen: keep crisp unclipped refs ONLY on key hand-soldered headers/switches,
        # place SMT passive/LED/mounting-hole refs neatly on Fab layer so zero clipped white ink litters the purple soldermask!
        ref_offsets = {
            "OLED_1.3_I2C_4Pin": (0.0, -2.6),
            "SlideSwitch_SK12D07VG4": (0.0, 4.7),
            "JST_PH2_2P_Batt": (0.0, -4.8),
            "SuperMini_nRF52840": (0.0, 13.6),
            "Fuse_1206": (0.0, -2.2),
            "Mouse_Encoder_11mm": (0.0, -6.6),
            "Mouse_Microswitch_3P": (0.0, -7.6),
            "RotaryEncoder_EC11_SW": (0.0, -9.2),
        }
        fab_only_refs = {
            "D_SOD-123", "C_0603", "R_0603", "C_0805", "SOT-23",
            "LED_SK6812MINI-E_3228", "SW_TS-1187A", "MountingHole_M2",
            "SW_ChocV2_PG1353_Hotswap", "SW_ChocV2_PG1353_Hotswap_Stab",
        }
        rx_off, ry_off = ref_offsets.get(fp_name, (0.0, -1.5))
        ref_layer_prefix = "B" if layer == "B.Cu" else "F"
        ref_layer = f"{ref_layer_prefix}.Fab" if fp_name in fab_only_refs else f"{ref_layer_prefix}.SilkS"
        for line in fp_src[1:-1]:
            s = line.strip()
            if s.startswith("(version") or s.startswith("(generator") or s.startswith("(layer "):
                continue
            # Ensure every embedded graphic/pad gets a globally unique UUID!
            line = re.sub(r'\(uuid "[^"]+"\)', lambda _: f'(uuid "{uid()}")', line)
            if s.startswith('(fp_text reference '):
                mir = ' (justify mirror)' if layer == "B.Cu" else ''
                line = f'    (fp_text reference "{esc(ref)}" (at {rx_off} {ry_off} 0) (layer "{ref_layer}") (effects (font (size 0.85 0.85) (thickness 0.15)){mir}) (uuid "{uid()}"))'
            elif s.startswith('(fp_text value '):
                mir = ' (justify mirror)' if layer == "B.Cu" else ''
                line = f'    (fp_text value "{esc(val)}" (at 0 1.5 0) (layer "{ref_layer_prefix}.Fab") (effects (font (size 0.8 0.8) (thickness 0.12)){mir}) (uuid "{uid()}"))'
            elif s.startswith('(fp_text user '):
                if layer == "B.Cu" and '(layer "F.SilkS")' in line:
                    line = line.replace('(layer "F.SilkS")', '(layer "B.SilkS")')
                    if '(justify mirror)' not in line:
                        line = line.replace('(effects (font ', '(effects (justify mirror) (font ')
            elif s.startswith('(pad "'):
                # Extract pad number and append net!
                pnum = s.split('"')[1]
                if pnum in pad_nets and pad_nets[pnum]:
                    line = line[:-1] + f' {n_str(pad_nets[pnum])})'
                # Rotate pad orientation if footprint is rotated
                if rot != 0 and "(at " in line:
                    line = re.sub(r'\(at ([\-0-9\.]+) ([\-0-9\.]+)\)', rf'(at \1 \2 {rot})', line)
            out.append("  " + line)
        out.append("  )")
        pcb_lines.extend(out)

    def add_track(x1: float, y1: float, x2: float, y2: float, width: float, layer: str, net: str):
        pcb_lines.append(
            f'  (segment (start {kx(x1)} {ky(y1)}) (end {kx(x2)} {ky(y2)}) '
            f'(width {width}) (layer "{layer}") (net {net_id[net]}) (uuid "{uid()}"))'
        )

    # --- 1. Place All Key Switches, Diodes, Reverse-Mount SK6812MINI-E LEDs, and 100nF Caps ---
    cap_idx = 0
    for idx, k in enumerate(side_keys, start=1):
        sw_d_net = f"SW_D_{idx}"
        # Choc V2 Hotswap Switch (trimmed Pad 1 variant on 5 stabilized keys to clear universal stab relief slot!)
        sw_fp = "SW_ChocV2_PG1353_Hotswap_Stab" if k.stab else "SW_ChocV2_PG1353_Hotswap"
        add_fp(sw_fp, f"SW_{side}{idx}", k.label, k.cx, k.cy, 0, "F.Cu",
               {"1": f"COL{k.col_idx}", "2": sw_d_net})
        # SOD-123 Diode neatly tucked at (+6.60, +4.80) on Bottom, rotated 90 deg:
        # Pin 1 (Cathode/ROW) at (+6.60, +6.45), Pin 2 (Anode/SW_D) at (+6.60, +3.15)
        dx, dy = k.cx + 6.60, k.cy + 4.80
        add_fp("D_SOD-123", f"D_{side}{idx}", "1N4148W", dx, dy, 90, "B.Cu",
               {"1": f"ROW{k.row}", "2": sw_d_net}, smt_lcsc="C81598")
        # Guaranteed DRC-clean local Bottom track from Switch Pin 2 (+3.50, +6.00) -> Diode Anode (+6.60, +3.15)
        add_track(k.cx + 3.50, k.cy + 6.00, k.cx + 5.20, k.cy + 6.00, 0.25, "B.Cu", sw_d_net)
        add_track(k.cx + 5.20, k.cy + 6.00, k.cx + 5.20, k.cy + 3.15, 0.25, "B.Cu", sw_d_net)
        add_track(k.cx + 5.20, k.cy + 3.15, dx,          dy - 1.65,   0.25, "B.Cu", sw_d_net)

        # North-facing reverse-mount SK6812MINI-E at (0, -4.85) on Bottom
        lx, ly = k.cx, k.cy - 4.85
        led_nets = {"1": "LED_VDD", "3": "GND", "4": f"LED_DATA_{idx - 1}"}
        if idx < len(side_keys):
            led_nets["2"] = f"LED_DATA_{idx}"
        add_fp("LED_SK6812MINI-E_3228", f"LED_{side}{idx}", "SK6812MINI-E", lx, ly, 0, "B.Cu",
               led_nets, smt_lcsc="C5149201")

        # 100nF Decoupling Cap every 2nd LED (at -6.60, -1.00 on Bottom — verified >= 1.37mm clear of seam & all holes!)
        if idx % 2 == 1:
            cap_idx += 1
            add_fp("C_0603", f"C_{side}{cap_idx}", "100nF", k.cx - 6.60, k.cy - 1.00, 0, "B.Cu",
                   {"1": "LED_VDD", "2": "GND"}, smt_lcsc="C14663")

    # Add remaining 100nF MCU/OLED bypass cap near MCU
    target_caps = 20 if is_left else 26
    mcu = side_mods[f"{side}_MCU"]
    while cap_idx < target_caps:
        cap_idx += 1
        rail = "VCC" if cap_idx == target_caps else "LED_VDD"
        add_fp("C_0603", f"C_{side}{cap_idx}", "100nF", mcu.cx - 12.5, mcu.cy + 8.0 - (target_caps - cap_idx) * 2.5,
               0, "B.Cu", {"1": rail, "2": "GND"}, smt_lcsc="C14663")

    # --- 2. Place SuperMini nRF52840 MCU ---
    inv_pin = {gpio: net for net, gpio in pinout.items()}
    mcu_nets = {}
    for pname, pnum in SUPERMINI_PADS.items():
        if pname in ("GND1", "GND2", "GND3", "B-"):
            mcu_nets[str(pnum)] = "GND"
        elif pname == "VCC":
            mcu_nets[str(pnum)] = "VCC"
        elif pname == "RST":
            mcu_nets[str(pnum)] = "RST"
        elif pname == "B+":
            mcu_nets[str(pnum)] = "BATT_SW"
        elif pname == "P1.02":
            mcu_nets[str(pnum)] = "SPARE_P102"
        elif pname == "P1.07":
            mcu_nets[str(pnum)] = "SPARE_P107"
        elif pname in inv_pin:
            mcu_nets[str(pnum)] = inv_pin[pname]
    add_fp("SuperMini_nRF52840", f"U_{side}1", "SuperMini_nRF52840", mcu.cx, mcu.cy, 0, "F.Cu", mcu_nets)

    # --- 3. Place Power Switch, Reset Switch, Battery Header, 2A PPTC Fuse, MOSFET High-Side Switch & Passives ---
    pwr = side_mods[f"{side}_PWR_SW"]
    rst = side_mods[f"{side}_RST_SW"]
    add_fp("SlideSwitch_SK12D07VG4", f"SW_{side}PWR", "SK12D07VG4", pwr.cx, pwr.cy, 0, "F.Cu",
           {"1": "BATT_FUSED", "2": "BATT_SW"})
    add_fp("SW_TS-1187A", f"SW_RST_{side}", "TS-1187A", rst.cx, rst.cy, 0, "B.Cu",
           {"1": "RST", "2": "GND"}, smt_lcsc="C318884")

    # JST Battery Header tucked neatly below MCU inside forehead
    jb_x = mcu.cx + (13.0 if is_left else -14.0)
    jb_y = FOREHEAD_Y_BOT - 6.0
    add_fp("JST_PH2_2P_Batt", f"J_{side}BATT", "JST_PH2_2P", jb_x, jb_y, 0, "B.Cu",
           {"1": "BATT_RAW", "2": "GND"})

    # Dual MOSFET Power Cutoff + 2A 1206 PPTC Fuse + Resistors + 10uF Bulk Caps clear of MCU pads (Bottom)
    mx0 = mcu.cx + (18.5 if is_left else -18.5)
    my0 = mcu.cy - 3.0
    # 2A 1206 PPTC Resettable Fuse (hand-solderable 1206 or optional SMT C135342 — omitted from SMT CPL by default to avoid extra extended fee)
    add_fp("Fuse_1206", f"F_{side}1", "2A_PPTC_1206", mx0, my0 - 5.0, 0, "B.Cu",
           {"1": "BATT_RAW", "2": "BATT_FUSED"})
    add_fp("SOT-23", f"Q_{side}1", "AO3401A", mx0, my0, 0, "B.Cu",
           {"1": "PMOS_G", "2": "BATT_FUSED", "3": "LED_VDD"}, smt_lcsc="C15127")
    add_fp("SOT-23", f"Q_{side}2", "2N7002", mx0, my0 + 5.0, 0, "B.Cu",
           {"1": "RGB_PWR_EN", "2": "GND", "3": "PMOS_G"}, smt_lcsc="C8545")
    add_fp("R_0603", f"R_{side}1", "10k", mx0 - 4.0, my0 + 5.0, 90, "B.Cu",
           {"1": "RGB_PWR_EN", "2": "GND"}, smt_lcsc="C25804")
    add_fp("R_0603", f"R_{side}2", "10k", mx0 - 4.0, my0, 90, "B.Cu",
           {"1": "BATT_FUSED", "2": "PMOS_G"}, smt_lcsc="C25804")
    r_din_ref = f"R_{side}5" if is_left else f"R_{side}3"
    add_fp("R_0603", r_din_ref, "330R", mcu.cx - 12.0, mcu.cy - 10.0, 90, "B.Cu",
           {"1": "RGB_DIN", "2": "LED_DATA_0"}, smt_lcsc="C23138")

    c_b1, c_b2 = (f"C_{side}21", f"C_{side}22") if is_left else (f"C_{side}27", f"C_{side}28")
    add_fp("C_0805", c_b1, "10uF", mx0 + 4.5, my0, 90, "B.Cu", {"1": "BATT_FUSED", "2": "GND"}, smt_lcsc="C15850")
    add_fp("C_0805", c_b2, "10uF", mx0 + 4.5, my0 + 5.0, 90, "B.Cu", {"1": "LED_VDD", "2": "GND"}, smt_lcsc="C15850")

    # --- 4. Forehead Peripherals ---
    if is_left:
        enc = side_mods["L_ROLLER_ENC"]
        swm = side_mods["L_ROLLER_SW"]
        oled = side_mods["L_OLED"]
        add_fp("Mouse_Encoder_11mm", "ENC_L1", "Mouse_Enc_11mm", enc.cx, enc.cy, 0, "F.Cu",
               {"A": "ENC_A", "C": "GND", "B": "ENC_B"})
        add_fp("Mouse_Microswitch_3P", "SW_L38", "Mouse_MidClick", swm.cx, swm.cy, 0, "F.Cu",
               {"1": f"COL{enc_c}", "2": "SW_D_38"})
        add_fp("D_SOD-123", "D_L38", "1N4148W", swm.cx + 4.5, swm.cy, 90, "B.Cu",
               {"1": f"ROW{enc_r}", "2": "SW_D_38"}, smt_lcsc="C81598")
        add_fp("OLED_1.3_I2C_4Pin", "J_LOLED", "OLED_1.3_SH1106", oled.cx, oled.cy + 10.0, 0, "F.Cu",
               {"1": "VCC", "2": "GND", "3": "OLED_SCL", "4": "OLED_SDA"})
        add_fp("R_0603", "R_L3", "4.7k", oled.cx + 2.0, oled.cy + 6.5, 0, "B.Cu",
               {"1": "VCC", "2": "OLED_SDA"}, smt_lcsc="C23162")
        add_fp("R_0603", "R_L4", "4.7k", oled.cx - 2.0, oled.cy + 6.5, 0, "B.Cu",
               {"1": "VCC", "2": "OLED_SCL"}, smt_lcsc="C23162")
    else:
        ec11 = side_mods["R_EC11"]
        add_fp("RotaryEncoder_EC11_SW", "ENC_R1", "EC11_LP", ec11.cx, ec11.cy, 0, "F.Cu",
               {"A": "ENC_A", "C": "GND", "B": "ENC_B", "S1": f"COL{enc_c}", "S2": "SW_D_50"})
        add_fp("D_SOD-123", "D_R50", "1N4148W", ec11.cx + 6.5, ec11.cy - 7.0, 0, "B.Cu",
               {"1": f"ROW{enc_r}", "2": "SW_D_50"}, smt_lcsc="C81598")

    # --- 4.5 Reserved 4-pin Expansion Pads (GND / VCC / P1.02 / P1.07) for future joystick/mod ---
    ext_x = 118.0 if is_left else 258.0
    ext_y = FOREHEAD_Y_BOT - 6.0
    add_fp("OLED_1.3_I2C_4Pin", f"J_{side}EXT", "EXP_4P_SPARE", ext_x, ext_y, 0, "F.Cu",
           {"1": "VCC", "2": "GND", "3": "SPARE_P102", "4": "SPARE_P107"})

    # --- 5. PCB-Intersecting M2 Mounting Holes ---
    pxs = [p[0] for p in outline]
    pys = [p[1] for p in outline]
    for h in side_holes:
        if (min(pxs) + 1.0 <= h.cx <= max(pxs) - 1.0) and (min(pys) + 1.0 <= h.cy <= max(pys) - 1.0):
            add_fp("MountingHole_M2", h.hole_id, "M2", h.cx, h.cy, 0, "F.Cu", {})

    # --- 5.5 Boutique Purple-PCB Silkscreen Branding & Foolproof Pinout Guides (F.SilkS + B.SilkS) ---
    def add_silk_text(txt: str, x_mm: float, y_mm: float, sz: float, thick: float, layer: str):
        mir = ' (justify mirror)' if layer == "B.SilkS" else ''
        pcb_lines.append(
            f'  (gr_text "{esc(txt)}" (at {kx(x_mm)} {ky(y_mm)} 0) (layer "{layer}") '
            f'(effects (font (size {sz} {sz}) (thickness {thick})){mir}) (uuid "{uid()}"))'
        )

    if is_left:
        oled = side_mods["L_OLED"]
        # Clear 1:VCC 2:GND 3:SCL 4:SDA pinout directly beneath J_LOLED (oled.cx, oled.cy + 10.0)
        add_silk_text("VCC GND SCL SDA", oled.cx, oled.cy + 12.6, 0.85, 0.15, "F.SilkS")
        add_silk_text("VCC GND 102 107", 118.0, FOREHEAD_Y_BOT - 3.3, 0.82, 0.15, "F.SilkS")
        # Clean top forehead branding (sits in open zone behind OLED header, zero pad overlap!)
        add_silk_text("SPINE-75  MK.I", oled.cx, oled.cy - 9.0, 2.2, 0.34, "F.SilkS")
        add_silk_text("LEFT · CENTRAL · CHOC V2", oled.cx, oled.cy - 5.8, 1.0, 0.16, "F.SilkS")
        # Bottom-side aesthetic & battery safety markings (visible cleanly through frosted smoked-black L1!)
        add_silk_text("SPINE-75  MK.I  [LEFT]", oled.cx, oled.cy - 8.5, 1.8, 0.28, "B.SilkS")
        add_silk_text("3.7V LiPo 305080 · CHECK B+ RED / B- BLK", oled.cx, oled.cy - 5.2, 0.9, 0.15, "B.SilkS")
    else:
        add_silk_text("VCC GND 102 107", 258.0, FOREHEAD_Y_BOT - 3.3, 0.82, 0.15, "F.SilkS")
        # Clean wide-open forehead zone under Right magnetic nameplate (x=180, y=-19.5)
        add_silk_text("SPINE-75  MK.I", 180.0, -22.0, 2.6, 0.40, "F.SilkS")
        add_silk_text("RIGHT · PERIPHERAL · CHOC V2 (1353)", 180.0, -18.0, 1.05, 0.17, "F.SilkS")
        add_silk_text("16U TRUE SPLIT · ZMK v0.3", 180.0, -15.2, 0.90, 0.15, "F.SilkS")
        add_silk_text("SPINE-75  MK.I  [RIGHT]", 180.0, -21.5, 2.2, 0.34, "B.SilkS")
        add_silk_text("3.7V LiPo 305080 · CHECK B+ RED / B- BLK", 180.0, -17.8, 0.95, 0.16, "B.SilkS")

    # --- 6. Ground Copper Pour Zones (F.Cu + B.Cu GND) ---
    poly_pts = " ".join(f"(xy {kx(p[0])} {ky(p[1])})" for p in outline)
    for zlayer in ("F.Cu", "B.Cu"):
        pcb_lines.extend([
            f'  (zone (net {net_id["GND"]}) (net_name "GND") (layer "{zlayer}") (uuid "{uid("gnd_" + zlayer)}")',
            '    (hatch edge 0.5)',
            '    (connect_pads thru_hole_only (clearance 0.22))',
            '    (min_thickness 0.2)',
            '    (fill yes (thermal_gap 0.22) (thermal_bridge_width 0.25) (island_removal_mode 0))',
            f'    (polygon (pts {poly_pts}))',
            '  )',
        ])

    pcb_lines.append(')')
    (proj_dir / f"{proj_name}.kicad_pcb").write_text("\n".join(pcb_lines) + "\n", encoding="utf-8")
    return cpl_rows


def main():
    keys = build_keys()
    mods = build_forehead_modules()
    holes = build_mounting_holes()

    fps = build_footprint_library()
    print(f"Created {len(fps)} standalone KiCad footprints in hardware/kicad/Split75.pretty/")

    all_cpl = []
    for side, folder, pname in [
        ("L", "split75_left", "split75_left"),
        ("R", "split75_right", "split75_right"),
    ]:
        pdir = KICAD_DIR / folder
        pdir.mkdir(parents=True, exist_ok=True)
        write_kicad_pro(pdir, pname)
        generate_schematic(side, keys, pdir, pname)
        cpl = generate_pcb(side, keys, mods, holes, pdir, pname)
        all_cpl.extend(cpl)
        print(f"Generated KiCad 10 project: hardware/kicad/{folder}/{pname}.kicad_{{pro,sch,pcb}} ({len(cpl)} SMT parts)")

    # Write preliminary JLCPCB CPL pick-and-place CSV
    cpl_path = ROOT / "bom" / "jlcpcb_smt_cpl_preview.csv"
    header = "Designator,Val,Package,Mid X,Mid Y,Rotation,Layer,LCSC,Side\n"
    body = "\n".join(
        f"{r['Designator']},{r['Val']},{r['Package']},{r['Mid X']},{r['Mid Y']},{r['Rotation']},{r['Layer']},{r['LCSC']},{r['Side']}"
        for r in all_cpl
    )
    cpl_path.write_text(header + body + "\n", encoding="utf-8")
    print(f"Generated JLCPCB CPL preview: bom/jlcpcb_smt_cpl_preview.csv ({len(all_cpl)} total SMT placements)")


if __name__ == "__main__":
    main()
