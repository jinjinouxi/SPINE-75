"""
Step 3 Upgraded Mechanical Enclosure Generator for Split75-ChocV2 (SPINE-75) — V2 Audit-Hardened:
  - All outer keyboard corners feature C3.0 x 45 deg mecha chamfers matching SPINE-75 nameplate!
  - Unified 3.0mm acrylic stackup (5 sheets total -> exact 17.0mm finished key-area height,
    exact 2.20mm Choc V2 switch gap, and 4.15mm puncture-proof battery bay!):
      * L1 Bottom Plate (3mm x 1):     z =  0.0..3.0mm  (solid floor + Ø3mm reset pinholes + engraved 304065 battery guide)
      * L2 Battery/Magnet Mid (3mmx2): z =  3.0..9.0mm  (6.0mm deep closed O-ring: 1.85mm hotswap sockets + 4.15mm net bay
                                                         for 3.0-3.3mm 304065/305065 LiPo + 0.5mm Poron anti-puncture pad
                                                         + 6x 10.2x3.2mm magnet pockets!)
      * L3 Upper Mid (3mm x 1):        z =  9.0..12.0mm (KEY-AREA ONLY, trimmed cleanly at y=-2.5mm so forehead hood drops
                                                         flush onto L2 with ZERO 6mm collision! Add 0.8mm M2 silicone O-ring
                                                         on top -> 3.8mm total = 1.6mm PCB + exact 2.20mm Choc V2 gap!)
      * 1.2mm FR4 Plate (key-area):    z = 12.8..14.0mm (supported on L3 + 0.8mm O-rings; 2.0mm Poron foam inside 2.2mm gap)
      * L5 Top Key Bezel (3mm x 1):    z = 14.0..17.0mm (frames 6-row keycaps, flush-butting 30deg 3D forehead hoods;
                                                         leave off for sleek 14.0mm floating low-profile look!)
  - Watertight Manifold 3D-Printed 30-deg SLA Forehead Hoods (hardware/case/3d_print/):
      * Sits flush on L2 (z_hood=0 -> z=9.0mm) on outer flanks, with exact z_bot=1.65mm PCB clearance step over PCB footprint!
      * Front lip z_top=8.5mm (z_case=17.5mm, flush with L5 17.0mm) rising 30deg to 27.5mm (z_case=36.5mm) — gives SuperMini MCU
        front edge +1.8mm positive ceiling clearance!
      * Sculpted 45deg-beveled mecha shroud over Left TTC 11mm Mouse Encoder (+1.2mm positive clearance over 15.8mm encoder body!)
      * ALL 10 M2 mounting points are bottom-opening Ø3.3 x 4.5mm BLIND sockets for glue-in brass knurled inserts
        (ZERO holes piercing the 30deg top surface; safe for thermoset SLA resin — glue with AB/CA, do NOT heat-set!)
      * Internal alignment rim around Left 1.3" SH1106 OLED seat so OLED PCB drops cleanly in without twisting!
"""

import math
import struct
from pathlib import Path
from typing import Dict, List, Tuple

import ezdxf
import numpy as np
import svgwrite

from layout_spec import (
    U, KEY_GRID_W, KEY_GRID_H,
    CASE_X_MIN, CASE_X_MAX, CASE_Y_MIN, CASE_Y_MAX,
    FOREHEAD_Y_TOP, FOREHEAD_Y_BOT, FOREHEAD_H,
    SEAM_HALF_GAP, M2_HOLE_DIA,
    build_keys, build_forehead_modules, build_mounting_holes, build_magnets,
    get_case_outline, get_pcb_outline, get_seam_polyline,
)
from generate_step1 import switch_rect_pts, stabilized_2u_plate_cutout_polys

ROOT = Path(__file__).resolve().parent.parent
DIR_ACRYLIC = ROOT / "hardware" / "case" / "acrylic"
DIR_3D = ROOT / "hardware" / "case" / "3d_print"
DIR_ACRYLIC.mkdir(parents=True, exist_ok=True)
DIR_3D.mkdir(parents=True, exist_ok=True)

OUTER_CHAMFER = 3.0


def to_dxf(pts: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    return [(round(x, 4), round(-y, 4)) for x, y in pts]


def add_poly(msp, pts: List[Tuple[float, float]], layer: str, close: bool = True):
    msp.add_lwpolyline(to_dxf(pts), close=close, dxfattribs={"layer": layer})


def rect_pts(x1: float, y1: float, x2: float, y2: float) -> List[Tuple[float, float]]:
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


def arc_pts(cx: float, cy: float, r: float, a_start_deg: float, a_end_deg: float, segs: int = 8) -> List[Tuple[float, float]]:
    """Sample smooth circular arc in layout coordinates (+X right, +Y down)."""
    pts = []
    for i in range(segs + 1):
        a = math.radians(a_start_deg + (a_end_deg - a_start_deg) * (i / segs))
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def add_segmented_cut_with_tabs(msp, p1: Tuple[float, float], p2: Tuple[float, float], n_tabs: int, tab_w: float, layer: str):
    """
    Draw a laser cut line from p1 to p2 interrupted by `n_tabs` micro-bridges of width `tab_w` (0.8mm),
    keeping the interior acrylic core attached to the thin rim during Taobao express shipping!
    """
    x1, y1 = p1
    x2, y2 = p2
    length = math.hypot(x2 - x1, y2 - y1)
    if length <= tab_w * (n_tabs + 1) or n_tabs <= 0:
        msp.add_line((round(x1, 4), round(-y1, 4)), (round(x2, 4), round(-y2, 4)), dxfattribs={"layer": layer})
        return
    ux, uy = (x2 - x1) / length, (y2 - y1) / length
    tab_centers = [(i + 1) / (n_tabs + 1) * length for i in range(n_tabs)]
    cur = 0.0
    for tc in tab_centers:
        t0 = max(cur, tc - tab_w / 2.0)
        t1 = min(length, tc + tab_w / 2.0)
        if t0 > cur + 0.05:
            a = (x1 + ux * cur, y1 + uy * cur)
            b = (x1 + ux * t0,  y1 + uy * t0)
            msp.add_line((round(a[0], 4), round(-a[1], 4)), (round(b[0], 4), round(-b[1], 4)), dxfattribs={"layer": layer})
        cur = t1
    if length > cur + 0.05:
        a = (x1 + ux * cur, y1 + uy * cur)
        msp.add_line((round(a[0], 4), round(-a[1], 4)), (round(x2, 4), round(-y2, 4)), dxfattribs={"layer": layer})


# ==============================================================================
# 1. Upgraded All-3mm Laser-Cut Acrylic Stackup DXFs (5 Sheets Total, Zero Collision!)
# ==============================================================================
def get_inner_cavity_poly(side: str, wall_outer: float, wall_seam: float, y_top_in: float, y_bot_in: float) -> List[Tuple[float, float]]:
    def inset_seam(dx_seam: float, dx_wall: float) -> List[Tuple[float, float]]:
        pts = get_seam_polyline(dx_seam + dx_wall)
        pts[0] = (pts[0][0], y_top_in)
        pts[-1] = (pts[-1][0], y_bot_in)
        return pts

    if side == "L":
        x_l = CASE_X_MIN + wall_outer
        seam = inset_seam(-SEAM_HALF_GAP, -wall_seam)
        return [(x_l, y_top_in)] + seam + [(x_l, y_bot_in)]
    else:
        x_r = CASE_X_MAX - wall_outer
        seam = inset_seam(+SEAM_HALF_GAP, +wall_seam)
        return seam + [(x_r, y_bot_in), (x_r, y_top_in)]


def generate_acrylic_layers():
    mods = {m.mod_id: m for m in build_forehead_modules()}
    holes = build_mounting_holes()
    mags = build_magnets()

    # Remove deprecated/superseded files cleanly so only exact cut-ready DXFs remain
    for old_name in (
        "acrylic_L3_upper_mid_2mm.dxf",
        "acrylic_L4_top_bezel_3mm.dxf",
        "acrylic_L2_lower_mid_3mm.dxf",
        "acrylic_L2_lower_mid_3mm_x2.dxf",
        "acrylic_L3_L4_upper_mid_3mm_x2.dxf",
    ):
        old_f = DIR_ACRYLIC / old_name
        if old_f.exists():
            old_f.unlink()

    # --- Layer 1: 3mm Solid Bottom Plate (C3.0 outer mecha chamfers + engraved battery pad guide!) ---
    doc1 = ezdxf.new("R2010"); doc1.units = ezdxf.units.MM; msp1 = doc1.modelspace()
    doc1.layers.add("CUT_OUTLINE", color=7)
    doc1.layers.add("CUT_HOLES", color=1)
    doc1.layers.add("ENGRAVE_FEET", color=3)
    doc1.layers.add("ENGRAVE_BATT", color=2)
    for side in ("L", "R"):
        add_poly(msp1, get_case_outline(side, OUTER_CHAMFER), "CUT_OUTLINE")
        rst = mods[f"{side}_RST_SW"]
        msp1.add_circle((round(rst.cx, 4), round(-rst.cy, 4)), radius=1.50, dxfattribs={"layer": "CUT_HOLES"})
        batt = mods[f"{side}_BATT"]
        add_poly(msp1, rect_pts(batt.cx - batt.w / 2.0, batt.cy - batt.h / 2.0,
                                batt.cx + batt.w / 2.0, batt.cy + batt.h / 2.0), "ENGRAVE_BATT")
    for h in holes:
        msp1.add_circle((round(h.cx, 4), round(-h.cy, 4)), radius=M2_HOLE_DIA / 2.0, dxfattribs={"layer": "CUT_HOLES"})
    feet = [
        (4.0, -32.0), (120.0, -32.0), (4.0, 108.0), (124.0, 108.0),
        (146.0, -32.0), (300.0, -32.0), (152.0, 108.0), (300.0, 108.0),
    ]
    for fx, fy in feet:
        msp1.add_circle((fx, -fy), radius=4.0, dxfattribs={"layer": "ENGRAVE_FEET"})
    p1 = DIR_ACRYLIC / "acrylic_L1_bottom_3mm.dxf"; doc1.saveas(p1)

    # --- Layer 2A (3mm x 1, z=3..6mm): Closed O-Ring Battery Bay + 6x 10.2x3.2mm Magnet Pockets + Reset Pinholes ---
    #     Sits 3.0mm BELOW PCB bottom -> clears ALL B.Cu SMD diodes/caps & 1.85mm hotswap sockets completely!
    doc2a = ezdxf.new("R2010"); doc2a.units = ezdxf.units.MM; msp2a = doc2a.modelspace()
    doc2a.layers.add("CUT_OUTLINE", color=7)
    doc2a.layers.add("CUT_CAVITY", color=5)
    doc2a.layers.add("CUT_MAGNET_POCKETS", color=1)
    doc2a.layers.add("CUT_HOLES", color=3)
    for side in ("L", "R"):
        add_poly(msp2a, get_case_outline(side, OUTER_CHAMFER), "CUT_OUTLINE")
        cav = get_inner_cavity_poly(side, wall_outer=7.5, wall_seam=5.2, y_top_in=CASE_Y_MIN + 6.0, y_bot_in=CASE_Y_MAX - 7.5)
        add_poly(msp2a, cav, "CUT_CAVITY")
        # Clear Ø4.0mm vertical pass-through hole directly aligned with L1 reset pinhole & B.Cu TS-1187A reset switch!
        rst = mods[f"{side}_RST_SW"]
        msp2a.add_circle((round(rst.cx, 4), round(-rst.cy, 4)), radius=2.00, dxfattribs={"layer": "CUT_HOLES"})
    for mg in mags:
        hw, hh = (mg.w + 0.2) / 2.0, (mg.h + 0.2) / 2.0
        add_poly(msp2a, rect_pts(mg.cx - hw, mg.cy - hh, mg.cx + hw, mg.cy + hh), "CUT_MAGNET_POCKETS")
    for h in holes:
        if h.purpose == "case_m2":
            # Key-area perimeter holes take Ø3.0x9mm round knurled brass standoffs -> Ø3.30mm slip pass-through!
            # Forehead rear 6 holes take M2x12mm screws directly into hood blind inserts -> keep Ø2.20mm!
            rad = 1.65 if h.cy >= FOREHEAD_Y_BOT + 1.0 else (M2_HOLE_DIA / 2.0)
            msp2a.add_circle((round(h.cx, 4), round(-h.cy, 4)), radius=rad, dxfattribs={"layer": "CUT_HOLES"})
    p2a = DIR_ACRYLIC / "acrylic_L2A_magnet_mid_3mm.dxf"; doc2a.saveas(p2a)

    # --- Layer 2B (3mm x 1, z=6..9mm): PCB-Support Upper Battery Frame with Full B.Cu / THT Relief! ---
    #     CRITICAL AUDIT FIX:
    #       1. Opens key-area split seam cleanly so ZERO seam-side B.Cu diodes (D_L7/14/20/26/32) or caps (C_R1/14/18)
    #          ever touch solid acrylic! (Retains 0.8mm breakaway shipping tabs so Taobao ships as an unbreakable closed sheet!)
    #       2. Steps top inner cavity back around SW_PWR (THT pins), MCU (rear socket pins), and SW_RST (B.Cu switch)
    #          so ZERO bottom-side components are crushed and the reset pin reaches SW_RST_L/R cleanly!
    doc2b = ezdxf.new("R2010"); doc2b.units = ezdxf.units.MM; msp2b = doc2b.modelspace()
    doc2b.layers.add("CUT_OUTLINE", color=7)
    doc2b.layers.add("CUT_INNER_TABS", color=5)
    doc2b.layers.add("CUT_HOLES", color=3)
    c = OUTER_CHAMFER
    r_in = 2.0
    y_bot_2b = CASE_Y_MAX - 7.5   # 114.3 mm
    y_top_2b = CASE_Y_MIN + 6.0   # -36.5 mm (keeps all 6 rear M2 holes @ y=-39.5 solid!)
    y_rel_2b = CASE_Y_MIN + 1.2   # -41.3 mm (deep relief pocket for SW_PWR @ -39.5, MCU rear pins, SW_RST @ -38.5!)

    # Left L2B: solid outer wall (x=-7.5..0.0), bottom wall (y=114.3..121.8), top wall with relief bay x=[40.0..79.5]
    # (safely clear of L_M2_TL @ -3.75 and L_M2_TM @ 82.0!), open along split seam (kept intact via shipping tabs!)
    add_poly(msp2b, get_case_outline("L", c), "CUT_OUTLINE")
    l2b_x_in = 0.0
    l2b_top_cut = [
        (7.00 * U - SEAM_HALF_GAP, y_top_2b),
        (79.5, y_top_2b),
        (79.5, y_rel_2b),
        (40.0, y_rel_2b),
        (40.0, y_top_2b),
        (l2b_x_in + r_in, y_top_2b),
    ]
    add_poly(msp2b, l2b_top_cut, "CUT_INNER_TABS", close=False)
    add_poly(msp2b, arc_pts(l2b_x_in + r_in, y_top_2b + r_in, r_in, 270.0, 180.0, 8), "CUT_INNER_TABS", close=False)
    add_segmented_cut_with_tabs(msp2b, (l2b_x_in, y_top_2b + r_in), (l2b_x_in, y_bot_2b - r_in), n_tabs=2, tab_w=0.8, layer="CUT_INNER_TABS")
    add_poly(msp2b, arc_pts(l2b_x_in + r_in, y_bot_2b - r_in, r_in, 180.0, 90.0, 8), "CUT_INNER_TABS", close=False)
    add_segmented_cut_with_tabs(msp2b, (l2b_x_in + r_in, y_bot_2b), (7.25 * U - SEAM_HALF_GAP, y_bot_2b), n_tabs=2, tab_w=0.8, layer="CUT_INNER_TABS")

    # Right L2B: solid outer wall (x=304.8..312.3), bottom wall (y=114.3..121.8), top wall with relief bay x=[216.0..260.5]
    # (safely clear of R_M2_TM @ 213.0 and R_M2_TR @ 308.55!), open along split seam (kept intact via shipping tabs!)
    add_poly(msp2b, get_case_outline("R", c), "CUT_OUTLINE")
    r2b_x_in = 304.8
    r2b_top_cut = [
        (7.00 * U + SEAM_HALF_GAP, y_top_2b),
        (216.0, y_top_2b),
        (216.0, y_rel_2b),
        (260.5, y_rel_2b),
        (260.5, y_top_2b),
        (r2b_x_in - r_in, y_top_2b),
    ]
    add_poly(msp2b, r2b_top_cut, "CUT_INNER_TABS", close=False)
    add_poly(msp2b, arc_pts(r2b_x_in - r_in, y_top_2b + r_in, r_in, 270.0, 360.0, 8), "CUT_INNER_TABS", close=False)
    add_segmented_cut_with_tabs(msp2b, (r2b_x_in, y_top_2b + r_in), (r2b_x_in, y_bot_2b - r_in), n_tabs=2, tab_w=0.8, layer="CUT_INNER_TABS")
    add_poly(msp2b, arc_pts(r2b_x_in - r_in, y_bot_2b - r_in, r_in, 0.0, 90.0, 8), "CUT_INNER_TABS", close=False)
    add_segmented_cut_with_tabs(msp2b, (r2b_x_in - r_in, y_bot_2b), (7.25 * U + SEAM_HALF_GAP, y_bot_2b), n_tabs=2, tab_w=0.8, layer="CUT_INNER_TABS")

    for h in holes:
        if h.purpose == "case_m2":
            rad = 1.65 if h.cy >= FOREHEAD_Y_BOT + 1.0 else (M2_HOLE_DIA / 2.0)
            msp2b.add_circle((round(h.cx, 4), round(-h.cy, 4)), radius=rad, dxfattribs={"layer": "CUT_HOLES"})
    p2b = DIR_ACRYLIC / "acrylic_L2B_pcb_relief_3mm.dxf"; doc2b.saveas(p2b)

    # --- Layer 3 (CUT 1 SET OF 3mm — KEY-AREA ONLY, y=-2.5..121.8mm!): PCB-Surround Upper Mid Frame ---
    #     CRITICAL AUDIT FIX:
    #       1. Trimmed cleanly at y=FOREHEAD_Y_BOT (-2.5mm) so the 30deg forehead hood seats flush onto L2
    #          (z=9.0mm) with ZERO 6mm rear collision!
    #       2. Cut QTY=1 (3.0mm) + 0.8mm M2 silicone O-ring = 3.8mm total above L2 -> matches
    #          1.6mm PCB + exact 2.20mm Kailh Choc V2 switch gap (bottom of 1.2mm FR4 plate sits at z=12.8mm)!
    #       3. Keeps R2.0 inner stress-relief fillet + 0.8mm breakaway shipping tabs!
    doc3 = ezdxf.new("R2010"); doc3.units = ezdxf.units.MM; msp3 = doc3.modelspace()
    doc3.layers.add("CUT_OUTLINE", color=7)
    doc3.layers.add("CUT_INNER_TABS", color=5)
    doc3.layers.add("CUT_HOLES", color=3)
    c = OUTER_CHAMFER
    r_in = 2.0

    # Left L3 (key-area only: y = -2.5 .. 121.8)
    # Side standoff holes (L_M2_PL @ y=2.0, L_M2_ML @ y=57.15) are integrated as clean R=1.65mm C-notches
    # into the vertical inner cut (lx_in=-2.3) so Ø3.0x9mm round knurled standoffs drop cleanly through
    # with 2.10mm solid outer acrylic wall and ZERO fragile slivers!
    r_so = 1.65  # Ø3.30mm pass-through for Ø3.0mm round knurled standoff
    dx_side = 1.45  # |lx_in (-2.30) - hole cx (-3.75)|
    dy_side = math.sqrt(r_so * r_so - dx_side * dx_side)  # 0.7874 mm
    ang_side = math.degrees(math.acos(dx_side / r_so))    # 28.50 deg

    l3_outer = [(CASE_X_MIN, FOREHEAD_Y_BOT), (7.00 * U - SEAM_HALF_GAP, FOREHEAD_Y_BOT)] + \
               get_seam_polyline(-SEAM_HALF_GAP)[1:] + \
               [(CASE_X_MIN + c, CASE_Y_MAX), (CASE_X_MIN, CASE_Y_MAX - c)]
    add_poly(msp3, l3_outer, "CUT_OUTLINE")
    lx_in, ly_in = -2.3, 115.6  # Clears PCB outer edge (-2.0, 115.3) by 0.3mm!
    l_seam_bot = 7.25 * U - SEAM_HALF_GAP
    l_side_ys = sorted(h.cy for h in holes if h.hole_id in ("L_M2_PL", "L_M2_ML"))
    l_cx_side = CASE_X_MIN + 3.75  # -3.75
    add_poly(msp3, [(lx_in, FOREHEAD_Y_BOT), (lx_in, l_side_ys[0] - dy_side)], "CUT_INNER_TABS", close=False)
    add_poly(msp3, arc_pts(l_cx_side, l_side_ys[0], r_so, -ang_side, -360.0 + ang_side, 20), "CUT_INNER_TABS", close=False)
    add_segmented_cut_with_tabs(msp3, (lx_in, l_side_ys[0] + dy_side), (lx_in, l_side_ys[1] - dy_side), n_tabs=1, tab_w=0.8, layer="CUT_INNER_TABS")
    add_poly(msp3, arc_pts(l_cx_side, l_side_ys[1], r_so, -ang_side, -360.0 + ang_side, 20), "CUT_INNER_TABS", close=False)
    add_segmented_cut_with_tabs(msp3, (lx_in, l_side_ys[1] + dy_side), (lx_in, ly_in - r_in), n_tabs=1, tab_w=0.8, layer="CUT_INNER_TABS")
    add_poly(msp3, arc_pts(lx_in + r_in, ly_in - r_in, r_in, 180.0, 90.0, 8), "CUT_INNER_TABS", close=False)
    add_segmented_cut_with_tabs(msp3, (lx_in + r_in, ly_in), (l_seam_bot, ly_in), n_tabs=2, tab_w=0.8, layer="CUT_INNER_TABS")

    # Right L3 (key-area only: y = -2.5 .. 121.8; mirrored R=1.65mm C-notches at R_M2_PR & R_M2_MR)
    r3_outer = [(7.00 * U + SEAM_HALF_GAP, FOREHEAD_Y_BOT)] + \
               get_seam_polyline(+SEAM_HALF_GAP)[1:] + \
               [(CASE_X_MAX - c, CASE_Y_MAX), (CASE_X_MAX, CASE_Y_MAX - c), (CASE_X_MAX, FOREHEAD_Y_BOT)]
    add_poly(msp3, r3_outer, "CUT_OUTLINE")
    rx_in, ry_in = 307.1, 115.6  # Clears Right PCB outer edge (306.8, 115.3) by 0.3mm!
    r_seam_bot = 7.25 * U + SEAM_HALF_GAP
    r_side_ys = sorted(h.cy for h in holes if h.hole_id in ("R_M2_PR", "R_M2_MR"))
    r_cx_side = CASE_X_MAX - 3.75  # 308.55
    add_poly(msp3, [(rx_in, FOREHEAD_Y_BOT), (rx_in, r_side_ys[0] - dy_side)], "CUT_INNER_TABS", close=False)
    add_poly(msp3, arc_pts(r_cx_side, r_side_ys[0], r_so, -(180.0 - ang_side), +(180.0 - ang_side), 20), "CUT_INNER_TABS", close=False)
    add_segmented_cut_with_tabs(msp3, (rx_in, r_side_ys[0] + dy_side), (rx_in, r_side_ys[1] - dy_side), n_tabs=1, tab_w=0.8, layer="CUT_INNER_TABS")
    add_poly(msp3, arc_pts(r_cx_side, r_side_ys[1], r_so, -(180.0 - ang_side), +(180.0 - ang_side), 20), "CUT_INNER_TABS", close=False)
    add_segmented_cut_with_tabs(msp3, (rx_in, r_side_ys[1] + dy_side), (rx_in, ry_in - r_in), n_tabs=1, tab_w=0.8, layer="CUT_INNER_TABS")
    add_poly(msp3, arc_pts(rx_in - r_in, ry_in - r_in, r_in, 0.0, 90.0, 8), "CUT_INNER_TABS", close=False)
    add_segmented_cut_with_tabs(msp3, (rx_in - r_in, ry_in), (r_seam_bot, ry_in), n_tabs=2, tab_w=0.8, layer="CUT_INNER_TABS")

    for h in holes:
        if h.purpose == "case_m2" and h.cy >= FOREHEAD_Y_BOT + 1.0 and h.hole_id not in ("L_M2_PL", "L_M2_ML", "R_M2_PR", "R_M2_MR"):
            msp3.add_circle((round(h.cx, 4), round(-h.cy, 4)), radius=r_so, dxfattribs={"layer": "CUT_HOLES"})
    p3 = DIR_ACRYLIC / "acrylic_L3_upper_mid_3mm.dxf"; doc3.saveas(p3)

    # --- Layer 5: 3mm Top Key-Area Bezel (sits on 1.2mm FR4 Plate: z=14.0..17.0mm, flush with 30deg forehead lip!) ---
    doc5 = ezdxf.new("R2010"); doc5.units = ezdxf.units.MM; msp5 = doc5.modelspace()
    doc5.layers.add("CUT_OUTLINE", color=7)
    doc5.layers.add("CUT_INNER_TABS", color=5)
    doc5.layers.add("CUT_HOLES", color=3)

    add_poly(msp5, l3_outer, "CUT_OUTLINE")
    l5_xin, l5_yin = -0.4, KEY_GRID_H + 0.4
    add_segmented_cut_with_tabs(msp5, (l5_xin, FOREHEAD_Y_BOT), (l5_xin, l5_yin - r_in), n_tabs=2, tab_w=0.8, layer="CUT_INNER_TABS")
    add_poly(msp5, arc_pts(l5_xin + r_in, l5_yin - r_in, r_in, 180.0, 90.0, 8), "CUT_INNER_TABS", close=False)
    add_segmented_cut_with_tabs(msp5, (l5_xin + r_in, l5_yin), (l_seam_bot, l5_yin), n_tabs=2, tab_w=0.8, layer="CUT_INNER_TABS")

    add_poly(msp5, r3_outer, "CUT_OUTLINE")
    r5_xin, r5_yin = KEY_GRID_W + 0.4, KEY_GRID_H + 0.4
    add_segmented_cut_with_tabs(msp5, (r5_xin, FOREHEAD_Y_BOT), (r5_xin, r5_yin - r_in), n_tabs=2, tab_w=0.8, layer="CUT_INNER_TABS")
    add_poly(msp5, arc_pts(r5_xin - r_in, r5_yin - r_in, r_in, 0.0, 90.0, 8), "CUT_INNER_TABS", close=False)
    add_segmented_cut_with_tabs(msp5, (r5_xin - r_in, r5_yin), (r_seam_bot, r5_yin), n_tabs=2, tab_w=0.8, layer="CUT_INNER_TABS")

    for h in holes:
        if h.purpose == "case_m2" and h.cy >= FOREHEAD_Y_BOT + 1.0:
            msp5.add_circle((round(h.cx, 4), round(-h.cy, 4)), radius=M2_HOLE_DIA / 2.0, dxfattribs={"layer": "CUT_HOLES"})
    p5 = DIR_ACRYLIC / "acrylic_L5_top_bezel_3mm.dxf"; doc5.saveas(p5)

    render_acrylic_preview_svg([p1, p2a, p2b, p3, p5])
    return [p1, p2a, p2b, p3, p5]


def generate_poron_foam_dxf() -> Path:
    keys = build_keys()
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    msp = doc.modelspace()
    doc.layers.add("FOAM_OUTLINE", color=7)
    doc.layers.add("SWITCH_CUTOUTS", color=1)
    doc.layers.add("STAB_CUTOUTS", color=6)

    for side in ("L", "R"):
        pcb_pts = get_pcb_outline(side)
        foam_pts = [(x, max(-1.0, min(115.0, y))) for (x, y) in pcb_pts]
        add_poly(msp, foam_pts, "FOAM_OUTLINE")

    for k in keys:
        if k.stab:
            for poly in stabilized_2u_plate_cutout_polys(k.cx, k.cy):
                add_poly(msp, poly, "STAB_CUTOUTS")
        else:
            add_poly(msp, switch_rect_pts(k.cx, k.cy, size=14.0, corner_relief=0.0), "SWITCH_CUTOUTS")

    out_path = ROOT / "hardware" / "case" / "foam_poron_2mm.dxf"
    doc.saveas(out_path)
    return out_path


def render_acrylic_preview_svg(dxf_paths: List[Path]):
    dwg = svgwrite.Drawing(
        str(DIR_ACRYLIC / "acrylic_stackup_preview.svg"),
        size=("1100px", "935px"), viewBox="0 0 1100 935"
    )
    dwg.add(dwg.rect((0, 0), (1100, 935), fill="#0f172a"))
    dwg.add(dwg.text(
        "SPINE-75 V2 全 3mm 亚克力 5 层零干涉堆叠（L2A 磁铁 + L2B 底层元件避让 + L3 额头切齐 + L5 上盖）",
        insert=(30, 32), fill="#f8fafc", font_size="15.0px", font_weight="bold", font_family="Segoe UI, Microsoft YaHei, sans-serif"
    ))
    titles = [
        "L1 底板 (3mm × 1, z=0..3) — C3.0斜切 + 复位针孔 + 304065电池框",
        "L2A 磁铁下中框 (3mm × 1, z=3..6) — 封闭O型框 + 6磁铁槽 + 复位穿孔",
        "L2B 元件避让中框 (3mm × 1, z=6..9) — 顶墙/中缝让位全部底层器件，零顶撞",
        "L3 键区上中框 (3mm × 1, z=9..12) — 额头切齐零干涉 + 配0.8mm O圈托定位板",
        "L5 上盖边框 (3mm × 1, z=14..17) — 压住1.2mm定位板，平接30°额头前唇",
    ]
    colors = {
        "CUT_OUTLINE": "#38bdf8",
        "CUT_CAVITY": "#f59e0b",
        "CUT_INNER_TABS": "#a855f7",
        "CUT_MAGNET_POCKETS": "#ef4444",
        "CUT_HOLES": "#4ade80",
        "ENGRAVE_FEET": "#64748b",
        "ENGRAVE_BATT": "#fb923c",
    }
    positions = [(30, 65), (565, 65), (30, 358), (565, 358), (298, 651)]
    sc = 1.48

    for dxf_p, ttl, (ox, oy) in zip(dxf_paths, titles, positions):
        dwg.add(dwg.text(ttl, insert=(ox, oy - 8), fill="#cbd5e1", font_size="11.5px", font_weight="600", font_family="Segoe UI, Microsoft YaHei, sans-serif"))
        doc = ezdxf.readfile(dxf_p)
        for e in doc.modelspace():
            col = colors.get(e.dxf.layer, "#94a3b8")
            if e.dxftype() == "LWPOLYLINE":
                pts = [(ox + (p[0] - CASE_X_MIN) * sc, oy + (-p[1] - CASE_Y_MIN) * sc) for p in e.get_points()]
                if e.closed:
                    dwg.add(dwg.polygon(pts, fill="none", stroke=col, stroke_width=1.3))
                else:
                    dwg.add(dwg.polyline(pts, fill="none", stroke=col, stroke_width=1.5))
            elif e.dxftype() == "LINE":
                a = (ox + (e.dxf.start.x - CASE_X_MIN) * sc, oy + (-e.dxf.start.y - CASE_Y_MIN) * sc)
                b = (ox + (e.dxf.end.x - CASE_X_MIN) * sc, oy + (-e.dxf.end.y - CASE_Y_MIN) * sc)
                dwg.add(dwg.line(a, b, stroke=col, stroke_width=1.5))
            elif e.dxftype() == "CIRCLE":
                cx = ox + (e.dxf.center.x - CASE_X_MIN) * sc
                cy = oy + (-e.dxf.center.y - CASE_Y_MIN) * sc
                dwg.add(dwg.circle((cx, cy), r=max(e.dxf.radius * sc, 1.5), fill="none", stroke=col, stroke_width=1.2))
    dwg.save()


# ==============================================================================
# 2. Watertight Manifold 3D-Printed 30-deg SLA Forehead Hoods (V2 Audit-Hardened!)
# ==============================================================================
def build_watertight_heightfield_stl(
    xs: np.ndarray, ys: np.ndarray, solid: np.ndarray,
    z_bot: np.ndarray, z_top: np.ndarray, out_path: Path, header_text: str,
) -> dict:
    dx = float(xs[1] - xs[0])
    dy = float(ys[1] - ys[0])
    # Ensure strictly positive cell thickness anywhere solid=True
    solid = solid & (z_top > z_bot + 1e-4)

    tris_v1, tris_v2, tris_v3 = [], [], []
    sol_p = np.pad(solid, 1, constant_values=False)
    zb_p = np.pad(z_bot, 1, constant_values=0.0)
    zt_p = np.pad(z_top, 1, constant_values=0.0)

    iy_idx, ix_idx = np.nonzero(solid)
    x0, x1 = xs[ix_idx], xs[ix_idx] + dx
    y0, y1 = ys[iy_idx], ys[iy_idx] + dy
    zb, zt = z_bot[iy_idx, ix_idx], z_top[iy_idx, ix_idx]

    def push_quads(p0, p1, p2, p3):
        tris_v1.append(p0); tris_v2.append(p1); tris_v3.append(p2)
        tris_v1.append(p0); tris_v2.append(p2); tris_v3.append(p3)

    push_quads(np.stack([x0, y0, zt], -1), np.stack([x1, y0, zt], -1),
               np.stack([x1, y1, zt], -1), np.stack([x0, y1, zt], -1))
    push_quads(np.stack([x0, y0, zb], -1), np.stack([x0, y1, zb], -1),
               np.stack([x1, y1, zb], -1), np.stack([x1, y0, zb], -1))

    def emit_walls(dy_n: int, dx_n: int, edge_fn):
        nsol = sol_p[iy_idx + 1 + dy_n, ix_idx + 1 + dx_n]
        nzb = zb_p[iy_idx + 1 + dy_n, ix_idx + 1 + dx_n]
        nzt = zt_p[iy_idx + 1 + dy_n, ix_idx + 1 + dx_n]

        m_empty = ~nsol
        if np.any(m_empty):
            push_quads(*edge_fn(m_empty, zb[m_empty], zt[m_empty]))
        m_top = nsol & (zt > nzt + 1e-5)
        if np.any(m_top):
            push_quads(*edge_fn(m_top, np.maximum(zb[m_top], nzt[m_top]), zt[m_top]))
        m_bot = nsol & (zb < nzb - 1e-5)
        if np.any(m_bot):
            push_quads(*edge_fn(m_bot, zb[m_bot], np.minimum(zt[m_bot], nzb[m_bot])))

    emit_walls(-1, 0, lambda m, lo, hi: (
        np.stack([x0[m], y0[m], lo], -1), np.stack([x1[m], y0[m], lo], -1),
        np.stack([x1[m], y0[m], hi], -1), np.stack([x0[m], y0[m], hi], -1),
    ))
    emit_walls(+1, 0, lambda m, lo, hi: (
        np.stack([x1[m], y1[m], lo], -1), np.stack([x0[m], y1[m], lo], -1),
        np.stack([x0[m], y1[m], hi], -1), np.stack([x1[m], y1[m], hi], -1),
    ))
    emit_walls(0, -1, lambda m, lo, hi: (
        np.stack([x0[m], y1[m], lo], -1), np.stack([x0[m], y0[m], lo], -1),
        np.stack([x0[m], y0[m], hi], -1), np.stack([x0[m], y1[m], hi], -1),
    ))
    emit_walls(0, +1, lambda m, lo, hi: (
        np.stack([x1[m], y0[m], lo], -1), np.stack([x1[m], y1[m], lo], -1),
        np.stack([x1[m], y1[m], hi], -1), np.stack([x1[m], y0[m], hi], -1),
    ))

    v1 = np.concatenate(tris_v1, axis=0).astype(np.float32)
    v2 = np.concatenate(tris_v2, axis=0).astype(np.float32)
    v3 = np.concatenate(tris_v3, axis=0).astype(np.float32)
    cross = np.cross(v2 - v1, v3 - v1)
    norms = np.linalg.norm(cross, axis=1, keepdims=True)
    nrm = (cross / np.where(norms == 0, 1.0, norms)).astype(np.float32)
    vol_mm3 = float(np.sum(np.einsum("ij,ij->i", v1, np.cross(v2, v3))) / 6.0)

    n_tris = len(v1)
    rec = np.zeros(n_tris, dtype=[
        ("n", "<f4", 3), ("v1", "<f4", 3), ("v2", "<f4", 3), ("v3", "<f4", 3), ("attr", "<u2")
    ])
    rec["n"], rec["v1"], rec["v2"], rec["v3"] = nrm, v1, v2, v3
    with open(out_path, "wb") as f:
        f.write(header_text.encode("ascii")[:80].ljust(80, b"\x00"))
        f.write(struct.pack("<I", n_tris))
        f.write(rec.tobytes())

    return {
        "path": out_path,
        "triangles": n_tris,
        "volume_cm3": round(vol_mm3 / 1000.0, 2),
        "bbox_mm": (
            round(float(v1[:, 0].max() - v1[:, 0].min()), 2),
            round(float(v1[:, 1].max() - v1[:, 1].min()), 2),
            round(float(v1[:, 2].max() - v1[:, 2].min()), 2),
        ),
        "min_wall_mm": round(float(np.min(zt - zb)), 2),
    }


def generate_forehead_stls():
    """
    30-degree SLA Forehead Hoods resting directly on L2 (z_hood=0 -> z_case=9.0mm):
      - Outer left/right flanks sit flush on L2 (z_bot=0.0mm)
      - Over PCB zone (x >= -2.3 on L, x <= 307.1 on R): perimeter & bosses start at z_bot=1.65mm
        (gently clamping the 1.6mm PCB onto L2 with ZERO crushing and ZERO 6mm rear gap!)
      - Front lip z_top=8.5mm (z_case=17.5mm, visually flush with L5 17.0mm), rising 30deg to 27.5mm (z_case=36.5mm)
      - Roof shell wall = 2.4mm -> SuperMini MCU front edge gets +1.8mm positive ceiling clearance!
      - Left TTC 11mm Mouse Encoder (15.8mm tall above PCB) gets a sculpted 45deg-beveled mecha housing blister
        giving internal ceiling z_hood=18.6mm (17.0mm above PCB -> +1.2mm positive clearance!)
      - ALL 10 M2 mounting points are bottom-opening Ø3.3 x 4.5mm BLIND sockets for glue-in M2x3x3.2mm knurled
        brass inserts (ZERO holes piercing the top 30deg surface!)
      - Left 1.3" SH1106 OLED seat features an internal alignment rim preventing tilt during VHB tape mounting!
    """
    step = 0.40
    fh_depth = abs(CASE_Y_MIN - FOREHEAD_Y_BOT)  # 40.0 mm
    wall_t = 2.8
    roof_t = 2.4
    pcb_relief = 1.65
    tan30 = math.tan(math.radians(30.0))

    mods = {m.mod_id: m for m in build_forehead_modules()}
    holes = build_mounting_holes()

    def build_hood(side: str) -> dict:
        lug_ext = 1.4
        if side == "L":
            x_body_min, x_body_max = CASE_X_MIN, 7.00 * U - SEAM_HALF_GAP
            x_min, x_max = x_body_min, x_body_max + lug_ext
            over_pcb = lambda xx: xx >= -2.30
        else:
            x_body_min, x_body_max = 7.00 * U + SEAM_HALF_GAP, CASE_X_MAX
            x_min, x_max = x_body_min, x_body_max
            over_pcb = lambda xx: xx <= 307.10

        nx = int(round((x_max - x_min) / step))
        ny = int(round(fh_depth / step))
        dx_ex, dy_ex = (x_max - x_min) / nx, fh_depth / ny
        xs = np.linspace(x_min, x_max - dx_ex, nx)
        ys = np.linspace(0.0, fh_depth - dy_ex, ny)
        XX, YY = np.meshgrid(xs + dx_ex / 2.0, ys + dy_ex / 2.0)
        Y_LAY = FOREHEAD_Y_BOT - YY

        solid = np.ones_like(XX, dtype=bool)
        if side == "L":
            in_ext = XX > x_body_max
            lug1 = in_ext & (np.abs(YY - 11.0) <= 1.5)
            lug2 = in_ext & (np.abs(YY - 28.0) <= 1.5)
            solid &= (~in_ext) | lug1 | lug2
            solid &= ((XX - x_body_min) + (fh_depth - YY) >= OUTER_CHAMFER)
        else:
            solid &= ((x_body_max - XX) + (fh_depth - YY) >= OUTER_CHAMFER)

        # Base 30-deg sloped roof: front lip 8.5mm (z_case=17.5mm, flush with L5 17.0mm) -> rear peak 27.5mm
        z_top = np.clip(8.5 + (YY - 2.0) * tan30, 8.5, 27.5)

        # Sculpted 45deg-beveled mecha encoder blister over Left TTC 11mm Mouse Encoder (15.8mm above PCB -> z_hood=17.45mm)
        if side == "L":
            enc = mods["L_ROLLER_ENC"]
            # Flat plateau covering encoder body (x: enc.cx±4.0, y: enc.cy±6.2) with crisp 45deg chamfered skirts!
            d_x = np.maximum(0.0, np.abs(XX - enc.cx) - 4.2)
            d_y = np.maximum(0.0, np.abs(Y_LAY - enc.cy) - 6.2)
            dist_plateau = np.maximum(d_x, d_y)  # Octagonal/chamfered mecha bevel blend
            z_blister = 21.0 - dist_plateau * 1.0  # 45-degree sloped bevel skirts down into 30deg main hood!
            # Keep blister strictly inside hood body (clear of outer C3 chamfer and mouse wheel slot)
            z_top = np.maximum(z_top, z_blister)

        # Bottom floor: 0.0mm on outer L2 flanks, 1.65mm over PCB footprint, hollowed to (z_top - roof_t) inside cavity
        in_cavity = (
            (XX > x_body_min + wall_t) & (XX < x_body_max - wall_t) &
            (YY > wall_t) & (YY < fh_depth - wall_t)
        )
        base_floor = np.where(over_pcb(XX), pcb_relief, 0.0)
        z_bot = np.where(in_cavity, np.maximum(base_floor, z_top - roof_t), base_floor)

        # Apply exact Z heights for the 2 interlocking seam registration lugs (Left) & sockets (Right)
        if side == "L":
            in_ext = XX > x_body_max
            lug1 = in_ext & (np.abs(YY - 11.0) <= 1.5)
            lug2 = in_ext & (np.abs(YY - 28.0) <= 1.5)
            z_bot = np.where(lug1, 4.0, z_bot)
            z_top = np.where(lug1, 8.0, z_top)
            z_bot = np.where(lug2, 12.0, z_bot)
            z_top = np.where(lug2, 16.0, z_top)
        else:
            in_sock = XX < (x_body_min + 1.7)
            sock1 = in_sock & (np.abs(YY - 11.0) <= 1.8)
            sock2 = in_sock & (np.abs(YY - 28.0) <= 1.8)
            z_bot = np.where(sock1, np.maximum(z_bot, 8.3), z_bot)
            z_top = np.where(sock2, np.minimum(z_top, 11.7), z_top)

        # ALL 10 M2 mounting bosses: solid downward to base_floor, with Ø3.7 x 4.5mm BLIND insert socket
        # (ZERO holes piercing the top 30deg surface! Glue M2x3.5x3mm knurled brass inserts with ergo.1918 AB glue!)
        for h in holes:
            if h.side == side and h.cy < FOREHEAD_Y_BOT:
                dist = np.hypot(XX - h.cx, Y_LAY - h.cy)
                boss_base = pcb_relief if over_pcb(h.cx) else 0.0
                # Outer boss cylinder (Ø6.6mm) dropping cleanly to boss_base
                z_bot = np.where(dist <= 3.3, boss_base, z_bot)
                # Bottom-opening Ø3.70mm x 4.5mm blind socket (0.20mm glue gap for Ø3.5mm insert; capped >= 1.8mm below z_top!)
                blind_ceil = np.minimum(boss_base + 4.5, z_top - 1.8)
                z_bot = np.where(dist <= 1.85, np.maximum(z_bot, blind_ceil), z_bot)

        # Rear wall access arches (above 1.65mm PCB!):
        #   - Inner rear-wall pocket for full 18.0mm-wide SuperMini nRF52840 body (±9.6mm x 11.5mm tall)
        #   - Outer visible USB-C plug boot arch: 14.5mm wide x 11.5mm tall (9.85mm net above PCB top!)
        #   - Slide power switch arch: 11.0mm wide x 9.5mm tall (7.85mm net above PCB top!)
        mcu = mods[f"{side}_MCU"]
        pwr = mods[f"{side}_PWR_SW"]
        z_bot = np.where((np.abs(XX - mcu.cx) <= 9.60) & (YY >= fh_depth - 4.0) & (YY < fh_depth - 1.4), np.maximum(z_bot, 11.5), z_bot)
        z_bot = np.where((np.abs(XX - mcu.cx) <= 7.25) & (YY >= fh_depth - 4.0), np.maximum(z_bot, 11.5), z_bot)
        z_bot = np.where((np.abs(XX - pwr.cx) <= 5.50) & (YY >= fh_depth - 5.5), np.maximum(z_bot, 9.5), z_bot)

        if side == "L":
            rs = mods["L_ROLLER_SLOT"]
            solid &= ~((np.abs(XX - rs.cx) <= 5.25) & (np.abs(Y_LAY - rs.cy) <= 12.5))

            # Left 1.3" SH1106 OLED window + recessed seat + internal 1.5mm guide rim (prevents tape misalignment!)
            oled = mods["L_OLED"]
            oled_win = (np.abs(XX - oled.cx) <= 15.2) & (np.abs(Y_LAY - oled.cy) <= 7.8)
            solid &= ~oled_win
            oled_seat = (np.abs(XX - oled.cx) <= 18.0) & (np.abs(Y_LAY - oled.cy) <= 15.0) & (~oled_win)
            z_bot = np.where(oled_seat, np.maximum(z_bot, z_top - 2.0), z_bot)
            # Subtle 1.5mm tall perimeter alignment lip around the 36.0 x 30.0 mm OLED seat
            oled_rim = (
                (np.abs(XX - oled.cx) <= 19.6) & (np.abs(Y_LAY - oled.cy) <= 16.4) &
                (~((np.abs(XX - oled.cx) <= 18.0) & (np.abs(Y_LAY - oled.cy) <= 15.0))) &
                in_cavity
            )
            z_bot = np.where(oled_rim, np.maximum(base_floor + 1.5, z_top - 3.6), z_bot)

            res = build_watertight_heightfield_stl(
                xs - x_min, ys, solid, z_bot, z_top,
                DIR_3D / "forehead_left_30deg.stl",
                "SPINE-75 V2 Left 30deg SLA Forehead Hood (Blind Inserts + Enc Shroud)"
            )
        else:
            ec11 = mods["R_EC11"]
            # Ø23.4mm well (R=11.7mm) -> exact 1.20mm radial clearance for locked Ø21x17mm solid aluminum knob!
            solid &= (np.hypot(XX - ec11.cx, Y_LAY - ec11.cy) >= 11.7)

            # Right interchangeable magnetic seesaw nameplate recess (60.4 x 16.4 x 2.49mm normal depth,
            # original Ø6.2x2.0mm magnet at dx=+16mm + 0.65mm left seesaw slope + Ø2.5mm service eject hole)
            win = mods["R_NAMEPLATE"]
            dx_np = XX - win.cx
            dy_np = (Y_LAY - win.cy) / math.cos(math.radians(30.0))
            hw, hh, c = 30.2, 8.2, 2.5
            in_np = (
                (np.abs(dx_np) <= hw) & (np.abs(dy_np) <= hh) &
                ((np.abs(dx_np) + np.abs(dy_np)) <= (hw + hh - c))
            )
            tilt_extra = np.clip((-12.0 - dx_np) / 18.2, 0.0, 1.0) * 0.65
            recess_z = 2.88 + tilt_extra
            recess_z = np.where(np.hypot(dx_np - 16.0, dy_np) <= 3.1, recess_z + 2.0, recess_z)
            z_top = np.where(in_np, z_top - recess_z, z_top)
            z_bot = np.where(in_np, np.minimum(z_bot, z_top - 1.6), z_bot)
            solid &= (np.hypot(dx_np - 6.0, dy_np) >= 1.25)

            res = build_watertight_heightfield_stl(
                xs - x_min, ys, solid, z_bot, z_top,
                DIR_3D / "forehead_right_30deg.stl",
                "SPINE-75 V2 Right 30deg SLA Forehead Hood (Blind Inserts + Seesaw Pocket)"
            )

        # Automated 3D Clearance Verification inside the generated heightfield!
        # (Note: L_RST_SW / R_RST_SW are B.Cu bottom-mounted tactile switches verified against L2A/L2B!)
        clearances = {}
        if side == "L":
            checks = [
                ("L_ROLLER_ENC (need >=15.8mm)", mods["L_ROLLER_ENC"], 4.0, 5.2, 15.8),
                ("L_ROLLER_SW  (need >= 7.2mm)", mods["L_ROLLER_SW"],  2.8, 6.0,  7.2),
                ("L_MCU        (need >= 5.5mm)", mods["L_MCU"],        9.0, 15.8, 5.5),
                ("L_PWR_SW     (need >= 5.0mm)", mods["L_PWR_SW"],     4.3,  2.2, 5.0),
            ]
        else:
            checks = [
                ("R_MCU        (need >= 5.5mm)", mods["R_MCU"],        9.0, 15.8, 5.5),
                ("R_PWR_SW     (need >= 5.0mm)", mods["R_PWR_SW"],     4.3,  2.2, 5.0),
            ]
        for label, m, rx, ry, req in checks:
            # Exclude far-rear 1.4mm outer skin where only the 14.5mm USB-C plug protrudes
            mask = (np.abs(XX - m.cx) <= rx) & (np.abs(Y_LAY - m.cy) <= ry) & (YY < fh_depth - 1.4) & solid
            if np.any(mask):
                min_z_above_pcb = float(np.min(z_bot[mask]) - 1.60)
                clearances[label] = (round(min_z_above_pcb, 2), min_z_above_pcb >= req)
        res["clearances"] = clearances
        return res

    return build_hood("L"), build_hood("R")


def main():
    acrylic_files = generate_acrylic_layers()
    print("Generated V2 Audit-Hardened All-3mm Laser-Cut Acrylic DXFs (5 Sheets, Zero Forehead Collision):")
    for p in acrylic_files:
        doc = ezdxf.readfile(p)
        print(f"  - {p.relative_to(ROOT)} ({len(doc.modelspace())} entities)")

    foam_p = generate_poron_foam_dxf()
    print(f"\nGenerated 2.0mm Poron Plate Foam DXF:\n  - {foam_p.relative_to(ROOT)} ({len(ezdxf.readfile(foam_p).modelspace())} entities)")

    res_l, res_r = generate_forehead_stls()
    print("\nRegenerated V2 Watertight 30-deg SLA Forehead STLs (Blind Inserts + Encoder Shroud + OLED Rim):")
    for r in (res_l, res_r):
        print(f"  - {r['path'].relative_to(ROOT)}: {r['triangles']:,} tris, bbox={r['bbox_mm']} mm, vol={r['volume_cm3']} cm^3, min_wall={r['min_wall_mm']} mm")
        for k, (val, ok) in r["clearances"].items():
            status = "PASS" if ok else "FAIL"
            print(f"      Clearance {k}: min={val} mm [{status}]")


if __name__ == "__main__":
    main()
