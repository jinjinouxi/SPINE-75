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

    # --- Layer 1: 3mm Solid Bottom Plate (C3.0 outer mecha chamfers + 305080 battery guide + B3 16mm lower latch slot!) ---
    doc1 = ezdxf.new("R2010"); doc1.units = ezdxf.units.MM; msp1 = doc1.modelspace()
    doc1.layers.add("CUT_OUTLINE", color=7)
    doc1.layers.add("CUT_HOLES", color=1)
    doc1.layers.add("ENGRAVE_FEET", color=3)
    doc1.layers.add("ENGRAVE_BATT", color=2)
    # B3 Lower 16mm Flush Latch Slot @ y = 107.5mm (y = 104.5 .. 110.5mm, width 6.0mm):
    #   Left slot:  x = 121.30 .. 137.8625 (16.56mm long -> parks 16mm slider completely inside Left half, 0 protrusion!)
    #   Right slot: x = 138.3625 .. 146.90 ( 8.54mm long -> locks slider 8.0mm into Right half across seam!)
    latch_y0, latch_y1 = 104.5, 110.5
    latch_xl, latch_xr = 121.30, 146.90

    def splice_seam_notch(pts: List[Tuple[float, float]], side: str, x_notch: float, y_top: float, y_bot: float) -> List[Tuple[float, float]]:
        """Splice a clean rectangular U-notch into the lower vertical seam segment (y = 76.2..121.8) of an outline."""
        out = []
        n = len(pts)
        for i in range(n):
            p1 = pts[i]
            p2 = pts[(i + 1) % n]
            out.append(p1)
            # Detect lower vertical seam segment at x ≈ 7.25*U ± SEAM_HALF_GAP spanning y_top..y_bot
            if abs(p1[0] - p2[0]) < 1e-3 and abs(p1[0] - 7.25 * U) < 1.0:
                if p1[1] < y_top and p2[1] > y_bot:  # going DOWN (Left outline)
                    sx = p1[0]
                    out.extend([(sx, y_top), (x_notch, y_top), (x_notch, y_bot), (sx, y_bot)])
                elif p1[1] > y_bot and p2[1] < y_top:  # going UP (Right outline)
                    sx = p1[0]
                    out.extend([(sx, y_bot), (x_notch, y_bot), (x_notch, y_top), (sx, y_top)])
        return out

    for side in ("L", "R"):
        ol1 = splice_seam_notch(get_case_outline(side, OUTER_CHAMFER), side, latch_xl if side == "L" else latch_xr, latch_y0, latch_y1)
        add_poly(msp1, ol1, "CUT_OUTLINE")
        rst = mods[f"{side}_RST_SW"]
        msp1.add_circle((round(rst.cx, 4), round(-rst.cy, 4)), radius=1.50, dxfattribs={"layer": "CUT_HOLES"})
        batt = mods[f"{side}_BATT"]
        add_poly(msp1, rect_pts(batt.cx - batt.w / 2.0, batt.cy - batt.h / 2.0,
                                batt.cx + batt.w / 2.0, batt.cy + batt.h / 2.0), "ENGRAVE_BATT")
    for h in holes:
        msp1.add_circle((round(h.cx, 4), round(-h.cy, 4)), radius=M2_HOLE_DIA / 2.0, dxfattribs={"layer": "CUT_HOLES"})
    # Plan A silicone feet markers (Ø10mm, shifted Left inner foot to x=113.0 to clear B3 lower latch slot @ 121.3!)
    feet = [
        (10.0, 108.5), (113.0, 108.5),
        (156.0, 108.5), (294.0, 108.5),
    ]
    for fx, fy in feet:
        msp1.add_circle((fx, -fy), radius=5.0, dxfattribs={"layer": "ENGRAVE_FEET"})
    p1 = DIR_ACRYLIC / "acrylic_L1_bottom_3mm.dxf"; doc1.saveas(p1)

    # --- Layer 2A (3mm x 1, z=3..6mm): Battery Bay + 6x 10.2x3.2mm Magnet Pockets + B3 Lower Keeper Channel (y=102.4..112.6) ---
    #     Sits 3.0mm BELOW PCB bottom -> clears ALL B.Cu SMD diodes/caps & 1.85mm hotswap sockets completely!
    doc2a = ezdxf.new("R2010"); doc2a.units = ezdxf.units.MM; msp2a = doc2a.modelspace()
    doc2a.layers.add("CUT_OUTLINE", color=7)
    doc2a.layers.add("CUT_CAVITY", color=5)
    doc2a.layers.add("CUT_MAGNET_POCKETS", color=1)
    doc2a.layers.add("CUT_HOLES", color=3)
    ky0, ky1 = 102.4, 112.6  # 10.2mm wide keeper channel in L2A seam wall (2.05mm below MAG3 @ 100.35, 1.70mm above cavity @ 114.3!)
    for side in ("L", "R"):
        # Splice outer contour & inner cavity cleanly into a single closed C-loop opening the 10.2mm keeper doorway
        # across the 5.2mm seam wall (retains a 0.8mm breakaway shipping tab across the doorway in CUT_CAVITY!)
        out_pts = get_case_outline(side, OUTER_CHAMFER)
        cav_pts = get_inner_cavity_poly(side, wall_outer=7.5, wall_seam=5.2, y_top_in=CASE_Y_MIN + 6.0, y_bot_in=CASE_Y_MAX - 7.5)
        sx_out = (7.25 * U - SEAM_HALF_GAP) if side == "L" else (7.25 * U + SEAM_HALF_GAP)
        sx_in = (sx_out - 5.2) if side == "L" else (sx_out + 5.2)
        # Emit outer outline with doorway gap on the seam face (replaced by 2 horizontal keeper channel walls!)
        n_o = len(out_pts)
        for i in range(n_o):
            q1, q2 = out_pts[i], out_pts[(i + 1) % n_o]
            if abs(q1[0] - sx_out) < 1e-3 and abs(q2[0] - sx_out) < 1e-3 and ((q1[1] < ky0 and q2[1] > ky1) or (q1[1] > ky1 and q2[1] < ky0)):
                if q1[1] < q2[1]:
                    add_poly(msp2a, [q1, (sx_out, ky0), (sx_in, ky0)], "CUT_OUTLINE", close=False)
                    add_poly(msp2a, [(sx_in, ky1), (sx_out, ky1), q2], "CUT_OUTLINE", close=False)
                else:
                    add_poly(msp2a, [q1, (sx_out, ky1), (sx_in, ky1)], "CUT_OUTLINE", close=False)
                    add_poly(msp2a, [(sx_in, ky0), (sx_out, ky0), q2], "CUT_OUTLINE", close=False)
                # Tiny 0.8mm breakaway tab bridging doorway during shipping so seam rim stays rock-rigid!
                add_segmented_cut_with_tabs(msp2a, (sx_out, ky0), (sx_out, ky1), n_tabs=1, tab_w=0.8, layer="CUT_CAVITY")
            else:
                msp2a.add_line((round(q1[0], 4), round(-q1[1], 4)), (round(q2[0], 4), round(-q2[1], 4)), dxfattribs={"layer": "CUT_OUTLINE"})
        # Emit inner cavity with matching doorway gap on the inner seam wall
        n_c = len(cav_pts)
        for i in range(n_c):
            q1, q2 = cav_pts[i], cav_pts[(i + 1) % n_c]
            if abs(q1[0] - sx_in) < 1e-3 and abs(q2[0] - sx_in) < 1e-3 and ((q1[1] < ky0 and q2[1] > ky1) or (q1[1] > ky1 and q2[1] < ky0)):
                if q1[1] < q2[1]:
                    msp2a.add_line((round(q1[0], 4), round(-q1[1], 4)), (round(sx_in, 4), round(-ky0, 4)), dxfattribs={"layer": "CUT_CAVITY"})
                    msp2a.add_line((round(sx_in, 4), round(-ky1, 4)), (round(q2[0], 4), round(-q2[1], 4)), dxfattribs={"layer": "CUT_CAVITY"})
                else:
                    msp2a.add_line((round(q1[0], 4), round(-q1[1], 4)), (round(sx_in, 4), round(-ky1, 4)), dxfattribs={"layer": "CUT_CAVITY"})
                    msp2a.add_line((round(sx_in, 4), round(-ky0, 4)), (round(q2[0], 4), round(-q2[1], 4)), dxfattribs={"layer": "CUT_CAVITY"})
            else:
                msp2a.add_line((round(q1[0], 4), round(-q1[1], 4)), (round(q2[0], 4), round(-q2[1], 4)), dxfattribs={"layer": "CUT_CAVITY"})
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
# 2. Watertight Manifold 3D-Printed 30-deg SLA Forehead Hoods + B3 Lock Hardware
# ==============================================================================
def build_watertight_heightfield_stl(
    xs: np.ndarray, ys: np.ndarray, solid: np.ndarray,
    z_bot: np.ndarray, z_top: np.ndarray, out_path: Path, header_text: str,
    cut_lo: np.ndarray = None, cut_hi: np.ndarray = None,
) -> dict:
    """
    Watertight manifold 2-interval Z-column STL exporter.
    When optional (cut_lo, cut_hi) horizontal tunnel/slot arrays are given, each column [z_bot, z_top]
    splits cleanly into up to 2 disjoint intervals [a1,b1] and [a2,b2] while keeping exact smooth 30deg roofs!
    """
    dx = float(xs[1] - xs[0])
    dy = float(ys[1] - ys[0])
    ny, nx = solid.shape
    solid = solid & (z_top > z_bot + 1e-4)

    # Build exact 2-slot interval arrays: iv_lo[2, ny, nx], iv_hi[2, ny, nx], iv_ok[2, ny, nx]
    iv_lo = np.zeros((2, ny, nx), dtype=np.float64)
    iv_hi = np.zeros((2, ny, nx), dtype=np.float64)
    iv_ok = np.zeros((2, ny, nx), dtype=bool)

    if cut_lo is None or cut_hi is None:
        iv_lo[0] = z_bot
        iv_hi[0] = z_top
        iv_ok[0] = solid
    else:
        has_cut = solid & (cut_hi > cut_lo + 1e-4) & (cut_hi > z_bot + 1e-4) & (cut_lo < z_top - 1e-4)
        no_cut = solid & (~has_cut)
        iv_lo[0] = np.where(no_cut, z_bot, 0.0)
        iv_hi[0] = np.where(no_cut, z_top, 0.0)
        iv_ok[0] = no_cut

        # Lower piece [z_bot, min(z_top, cut_lo)]
        lo_hi = np.minimum(z_top, cut_lo)
        lo_ok = has_cut & (lo_hi > z_bot + 1e-4)
        # Upper piece [max(z_bot, cut_hi), z_top]
        hi_lo = np.maximum(z_bot, cut_hi)
        hi_ok = has_cut & (z_top > hi_lo + 1e-4)

        # Pack into slots 0 & 1 cleanly
        iv_lo[0] = np.where(lo_ok, z_bot, np.where(hi_ok & (~lo_ok), hi_lo, iv_lo[0]))
        iv_hi[0] = np.where(lo_ok, lo_hi, np.where(hi_ok & (~lo_ok), z_top, iv_hi[0]))
        iv_ok[0] |= lo_ok | (hi_ok & (~lo_ok))

        both = lo_ok & hi_ok
        iv_lo[1] = np.where(both, hi_lo, 0.0)
        iv_hi[1] = np.where(both, z_top, 0.0)
        iv_ok[1] = both

    tris_v1, tris_v2, tris_v3 = [], [], []
    iv_ok_p = np.pad(iv_ok, ((0, 0), (1, 1), (1, 1)), constant_values=False)
    iv_lo_p = np.pad(iv_lo, ((0, 0), (1, 1), (1, 1)), constant_values=0.0)
    iv_hi_p = np.pad(iv_hi, ((0, 0), (1, 1), (1, 1)), constant_values=0.0)

    def push_quads(p0, p1, p2, p3):
        tris_v1.append(p0); tris_v2.append(p1); tris_v3.append(p2)
        tris_v1.append(p0); tris_v2.append(p2); tris_v3.append(p3)

    min_t = 1e9
    for slot in (0, 1):
        iy_idx, ix_idx = np.nonzero(iv_ok[slot])
        if len(iy_idx) == 0:
            continue
        x0, x1 = xs[ix_idx], xs[ix_idx] + dx
        y0, y1 = ys[iy_idx], ys[iy_idx] + dy
        zb, zt = iv_lo[slot, iy_idx, ix_idx], iv_hi[slot, iy_idx, ix_idx]
        min_t = min(min_t, float(np.min(zt - zb)))

        # Top & bottom caps for this solid interval
        push_quads(np.stack([x0, y0, zt], -1), np.stack([x1, y0, zt], -1),
                   np.stack([x1, y1, zt], -1), np.stack([x0, y1, zt], -1))
        push_quads(np.stack([x0, y0, zb], -1), np.stack([x0, y1, zb], -1),
                   np.stack([x1, y1, zb], -1), np.stack([x1, y0, zb], -1))

        def emit_walls_2iv(dy_n: int, dx_n: int, edge_fn):
            # Subtract neighbor slot 0 and neighbor slot 1 from [zb, zt]
            n0_ok = iv_ok_p[0, iy_idx + 1 + dy_n, ix_idx + 1 + dx_n]
            n0_lo = iv_lo_p[0, iy_idx + 1 + dy_n, ix_idx + 1 + dx_n]
            n0_hi = iv_hi_p[0, iy_idx + 1 + dy_n, ix_idx + 1 + dx_n]
            n1_ok = iv_ok_p[1, iy_idx + 1 + dy_n, ix_idx + 1 + dx_n]
            n1_lo = iv_lo_p[1, iy_idx + 1 + dy_n, ix_idx + 1 + dx_n]
            n1_hi = iv_hi_p[1, iy_idx + 1 + dy_n, ix_idx + 1 + dx_n]

            # Start with 1 piece per active cell: (mask, lo, hi)
            pieces = [(np.ones(len(zb), dtype=bool), zb, zt)]
            for (nok, nlo, nhi) in ((n0_ok, n0_lo, n0_hi), (n1_ok, n1_lo, n1_hi)):
                nxt_pieces = []
                for pm, plo, phi in pieces:
                    ov = pm & nok & (nhi > plo + 1e-5) & (nlo < phi - 1e-5)
                    # Unchanged part (no overlap)
                    no_ov = pm & (~ov)
                    if np.any(no_ov):
                        nxt_pieces.append((no_ov, plo, phi))
                    # Left remainder [plo, min(phi, nlo)]
                    if np.any(ov):
                        l_hi = np.minimum(phi, nlo)
                        l_m = ov & (l_hi > plo + 1e-5)
                        if np.any(l_m):
                            nxt_pieces.append((l_m, plo, l_hi))
                        r_lo = np.maximum(plo, nhi)
                        r_m = ov & (phi > r_lo + 1e-5)
                        if np.any(r_m):
                            nxt_pieces.append((r_m, r_lo, phi))
                pieces = nxt_pieces
            for pm, plo, phi in pieces:
                if np.any(pm):
                    push_quads(*edge_fn(pm, plo[pm], phi[pm]))

        emit_walls_2iv(-1, 0, lambda m, lo, hi: (
            np.stack([x0[m], y0[m], lo], -1), np.stack([x1[m], y0[m], lo], -1),
            np.stack([x1[m], y0[m], hi], -1), np.stack([x0[m], y0[m], hi], -1),
        ))
        emit_walls_2iv(+1, 0, lambda m, lo, hi: (
            np.stack([x1[m], y1[m], lo], -1), np.stack([x0[m], y1[m], lo], -1),
            np.stack([x0[m], y1[m], hi], -1), np.stack([x1[m], y1[m], hi], -1),
        ))
        emit_walls_2iv(0, -1, lambda m, lo, hi: (
            np.stack([x0[m], y1[m], lo], -1), np.stack([x0[m], y0[m], lo], -1),
            np.stack([x0[m], y0[m], hi], -1), np.stack([x0[m], y1[m], hi], -1),
        ))
        emit_walls_2iv(0, +1, lambda m, lo, hi: (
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
        "min_wall_mm": round(min_t, 2),
    }


def generate_forehead_stls():
    """
    30-degree SLA Forehead Hoods resting directly on L2 (z_hood=0 -> z_case=9.0mm):
      - B3 Upper Rifle-Bolt Interlock built right into rear wall (y=-37.35, z_hood=15.0):
          * Ø6.30mm horizontal bore spanning Left (x=99..133.1) & Right (x=133.6..149.0)
          * Rear-wall 2.6mm bayonet L-slot (Left park @ x=126.5, Right lock @ x=141.0, drop to z=9.8mm for ~38deg turn)
          * 100% seamless unbroken 30-deg top roof on BOTH halves (old brittle lugs & top pit eliminated!)
      - ALL 10 M2 mounting points are bottom-opening Ø3.70 x 4.5mm BLIND sockets for glue-in M2x3.5x3mm knurled brass inserts
      - Right EC11 knob well Ø23.4mm for locked Ø21x17mm silver aluminum knob
    """
    step = 0.35
    fh_depth = abs(CASE_Y_MIN - FOREHEAD_Y_BOT)  # 40.0 mm
    wall_t = 2.8
    roof_t = 2.4
    pcb_relief = 1.65
    tan30 = math.tan(math.radians(30.0))

    mods = {m.mod_id: m for m in build_forehead_modules()}
    holes = build_mounting_holes()

    def build_hood(side: str) -> dict:
        if side == "L":
            x_body_min, x_body_max = CASE_X_MIN, 7.00 * U - SEAM_HALF_GAP
            over_pcb = lambda xx: xx >= -2.30
        else:
            x_body_min, x_body_max = 7.00 * U + SEAM_HALF_GAP, CASE_X_MAX
            over_pcb = lambda xx: xx <= 307.10
        x_min, x_max = x_body_min, x_body_max

        nx = int(round((x_max - x_min) / step))
        ny = int(round(fh_depth / step))
        dx_ex, dy_ex = (x_max - x_min) / nx, fh_depth / ny
        xs = np.linspace(x_min, x_max - dx_ex, nx)
        ys = np.linspace(0.0, fh_depth - dy_ex, ny)
        XX, YY = np.meshgrid(xs + dx_ex / 2.0, ys + dy_ex / 2.0)
        Y_LAY = FOREHEAD_Y_BOT - YY

        solid = np.ones_like(XX, dtype=bool)
        if side == "L":
            solid &= ((XX - x_body_min) + (fh_depth - YY) >= OUTER_CHAMFER)
        else:
            solid &= ((x_body_max - XX) + (fh_depth - YY) >= OUTER_CHAMFER)

        # Base 30-deg sloped roof: front lip 8.5mm (z_case=17.5mm, flush with L5 17.0mm) -> rear peak 27.5mm
        z_top = np.clip(8.5 + (YY - 2.0) * tan30, 8.5, 27.5)

        # Sculpted 45deg-beveled mecha encoder blister over Left TTC 11mm Mouse Encoder (15.8mm above PCB -> z_hood=17.45mm)
        if side == "L":
            enc = mods["L_ROLLER_ENC"]
            d_x = np.maximum(0.0, np.abs(XX - enc.cx) - 4.2)
            d_y = np.maximum(0.0, np.abs(Y_LAY - enc.cy) - 6.2)
            dist_plateau = np.maximum(d_x, d_y)
            z_blister = 21.0 - dist_plateau * 1.0
            z_top = np.maximum(z_top, z_blister)

        # Bottom floor: 0.0mm on outer L2 flanks, 1.65mm over PCB footprint, hollowed to (z_top - roof_t) inside cavity
        in_cavity = (
            (XX > x_body_min + wall_t) & (XX < x_body_max - wall_t) &
            (YY > wall_t) & (YY < fh_depth - wall_t)
        )
        base_floor = np.where(over_pcb(XX), pcb_relief, 0.0)
        z_bot = np.where(in_cavity, np.maximum(base_floor, z_top - roof_t), base_floor)

        # --- B3 UPPER RIFLE-BOLT BARREL + HORIZONTAL Ø6.30mm BORE + REAR BAYONET L-SLOT ---
        # Internal solid barrel block (z = 9.0..z_top, y = -42.5..-32.2) clears L_M2_TR/R_M2_TL blind inserts (<=6.15) by 2.85mm!
        y_bore = -37.35   # 2.00mm solid rear wall behind Ø6.30mm bore (y=-42.5..-40.5)
        z_bore = 15.00
        r_bore = 3.15
        if side == "L":
            in_barrel = (XX >= 98.5) & (XX <= x_body_max) & (Y_LAY <= -32.2)
            in_bore_x = (XX >= 99.5) & (XX <= x_body_max)
            in_hslot = (XX >= 125.20) & (XX <= x_body_max) & (Y_LAY <= -40.2)
            in_vnotch = (XX >= 125.20) & (XX <= 127.80) & (Y_LAY <= -40.2)  # Parked lock @ x=126.5
        else:
            in_barrel = (XX >= x_body_min) & (XX <= 150.5) & (Y_LAY <= -32.2)
            in_bore_x = (XX >= x_body_min) & (XX <= 149.0)
            in_hslot = (XX >= x_body_min) & (XX <= 142.30) & (Y_LAY <= -40.2)
            in_vnotch = (XX >= 139.70) & (XX <= 142.30) & (Y_LAY <= -40.2)  # Locked bayonet @ x=141.0

        # Ensure solid barrel housing around bore (keeping z >= 9.0 so M2 blind sockets below are untouched!)
        z_bot = np.where(in_barrel, np.minimum(z_bot, 9.0), z_bot)

        # Build horizontal cutout interval [cut_lo, cut_hi] for cylindrical bore + rear L-slot!
        cut_lo = np.zeros_like(XX)
        cut_hi = np.zeros_like(XX)
        dy_b = np.abs(Y_LAY - y_bore)
        in_cyl = in_bore_x & (dy_b < r_bore - 1e-4)
        dz_cyl = np.sqrt(np.maximum(0.0, r_bore * r_bore - dy_b * dy_b))
        cut_lo = np.where(in_cyl, z_bore - dz_cyl, cut_lo)
        cut_hi = np.where(in_cyl, z_bore + dz_cyl, cut_hi)

        # Rear horizontal slide slot (z = 13.70 .. 16.30, 2.60mm tall for M2 shaft)
        cut_lo = np.where(in_hslot, np.where(cut_hi > cut_lo, np.minimum(cut_lo, 13.70), 13.70), cut_lo)
        cut_hi = np.where(in_hslot, np.where(cut_hi > cut_lo, np.maximum(cut_hi, 16.30), 16.30), cut_hi)
        # Rear vertical bayonet drop notch (drops down to z = 9.80mm for crisp ~38deg downward rotation lock!)
        cut_lo = np.where(in_vnotch, np.where(cut_hi > cut_lo, np.minimum(cut_lo, 9.80), 9.80), cut_lo)
        cut_hi = np.where(in_vnotch, np.where(cut_hi > cut_lo, np.maximum(cut_hi, 16.30), 16.30), cut_hi)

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
                "SPINE-75 V3 Left 30deg SLA Forehead Hood (B3 Rifle-Bolt + Blind Inserts)",
                cut_lo=cut_lo, cut_hi=cut_hi,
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
                "SPINE-75 V3 Right 30deg SLA Forehead Hood (B3 Rifle-Bolt + Seesaw Pocket)",
                cut_lo=cut_lo, cut_hi=cut_hi,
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


def generate_b3_lock_hardware_stls() -> List[dict]:
    """
    Generate the 3 tiny companion watertight SLA STLs for the B3 Dual-Lock system (total < 1.5 cm^3):
      1. b3_upper_bolt_body.stl   : Ø5.90 x 32.0mm cylindrical rifle-bolt carrier
                                    - Axial Ø3.25 x 22.0mm steel-core bore from left end (glue Ø3x20mm 304 steel dowel pin!)
                                    - Radial Ø3.70 x 3.2mm blind socket @ x=27.0mm (glue M2x3.5x3mm brass insert + M2x6 silver knurled thumbscrew!)
                                    - Plus Ø2.4mm screw-tip clearance pocket 1.0mm deeper & C0.6 right nose lead-in chamfer!
      2. b3_lower_latch_slider.stl: 16.0 x 5.6 x 2.9mm flush bottom slider riding inside L1 6.0mm slot
                                    - 5 crisp 0.4mm thumb grip ribs on bottom face + C0.5 lead-in chamfer + Ø2.25mm M2x5 screw hole + dual Ø1.6mm alignment pegs
      3. b3_lower_latch_keeper.stl: 16.0 x 9.6 x 3.0mm inner capture plate riding inside L2A 10.2mm keeper channel
                                    - Center Ø3.70mm brass-insert hole (glue M2x3.5x3mm insert) + dual Ø1.9mm alignment sockets
    """
    results = []

    # 1. b3_upper_bolt_body.stl (lying horizontally along X: 0..32mm, Y: -3..+3mm, Z: 0..5.9mm, radial brass socket pointing UP +Z for crisp circular print!)
    step = 0.15
    xs = np.arange(0.0, 32.0, step)
    ys = np.arange(-3.0, 3.0, step)
    XX, YY = np.meshgrid(xs + step / 2.0, ys + step / 2.0)
    r_out = 2.95
    # C0.6 nose chamfer on right tip (x=31.4..32.0)
    r_eff = np.where(XX > 31.4, r_out - (XX - 31.4), r_out)
    solid = np.abs(YY) < (r_eff - 1e-4)
    dz = np.sqrt(np.maximum(0.0, r_eff * r_eff - YY * YY))
    zc = 2.95
    z_bot = zc - dz
    z_top = zc + dz
    # Axial Ø3.25mm bore from x=0.0..22.0mm (R=1.625mm) -> horizontal tunnel split!
    r_pin = 1.625
    in_pin = (XX <= 22.0) & (np.abs(YY) < r_pin - 1e-4)
    dz_pin = np.sqrt(np.maximum(0.0, r_pin * r_pin - YY * YY))
    cut_lo = np.where(in_pin, zc - dz_pin, 0.0)
    cut_hi = np.where(in_pin, zc + dz_pin, 0.0)
    # Radial brass-insert socket pointing UP (+Z) at x=27.0, y=0.0:
    #   Ø3.70mm (R=1.85) down 3.20mm from top (z = 2.70..5.90) + Ø2.40mm (R=1.20) screw-tip relief down to z = 1.60
    dist_ins = np.hypot(XX - 27.0, YY)
    z_top = np.where(dist_ins <= 1.85, np.minimum(z_top, 2.70), z_top)
    z_top = np.where(dist_ins <= 1.20, np.minimum(z_top, 1.60), z_top)
    results.append(build_watertight_heightfield_stl(
        xs, ys, solid, z_bot, z_top,
        DIR_3D / "b3_upper_bolt_body.stl",
        "SPINE-75 B3 Upper Rifle-Bolt Carrier (Dia5.9x32mm, Dia3x20 Pin + M2x3.5 Insert)",
        cut_lo=cut_lo, cut_hi=cut_hi,
    ))

    # 2. b3_lower_latch_slider.stl (16.0 x 5.6 x 2.9mm + 1.2mm tall dual alignment pegs on top; bottom face has 5 thumb ribs!)
    step2 = 0.15
    xs2 = np.arange(0.0, 16.0, step2)
    ys2 = np.arange(0.0, 5.6, step2)
    X2, Y2 = np.meshgrid(xs2 + step2 / 2.0, ys2 + step2 / 2.0)
    sol2 = np.ones_like(X2, dtype=bool)
    # C0.5 corner chamfers on all 4 corners so it glides smoothly across the split seam
    sol2 &= (X2 + Y2 >= 0.5) & ((16.0 - X2) + Y2 >= 0.5) & (X2 + (5.6 - Y2) >= 0.5) & ((16.0 - X2) + (5.6 - Y2) >= 0.5)
    # Center Ø2.25mm through-hole for M2x5 pan-head screw
    sol2 &= (np.hypot(X2 - 8.0, Y2 - 2.8) >= 1.125)
    zb2 = np.zeros_like(X2)
    # 5 crisp 0.4mm deep thumb-grip ribs on visible bottom face (avoiding center Ø4.2 screw boss!)
    rib_xs = (2.0, 3.6, 5.2, 10.8, 12.4, 14.0)
    for rx in rib_xs:
        in_rib = (np.abs(X2 - rx) <= 0.40) & (Y2 >= 0.7) & (Y2 <= 4.9)
        zb2 = np.where(in_rib, 0.40, zb2)
    zt2 = np.full_like(X2, 2.90)
    # Two Ø1.60 x 1.20mm alignment pegs on top face at x=3.5 and x=12.5 (locks rotation against keeper!)
    in_peg = (np.hypot(X2 - 3.5, Y2 - 2.8) <= 0.80) | (np.hypot(X2 - 12.5, Y2 - 2.8) <= 0.80)
    zt2 = np.where(in_peg, 4.10, zt2)
    results.append(build_watertight_heightfield_stl(
        xs2, ys2, sol2, zb2, zt2,
        DIR_3D / "b3_lower_latch_slider.stl",
        "SPINE-75 B3 Lower 16mm Flush Latch Slider (16x5.6x2.9mm, Matte Titanium SLA)",
    ))

    # 3. b3_lower_latch_keeper.stl (16.0 x 9.6 x 3.0mm inner capture plate inside L2A 10.2mm channel)
    xs3 = np.arange(0.0, 16.0, step2)
    ys3 = np.arange(0.0, 9.6, step2)
    X3, Y3 = np.meshgrid(xs3 + step2 / 2.0, ys3 + step2 / 2.0)
    sol3 = np.ones_like(X3, dtype=bool)
    sol3 &= (X3 + Y3 >= 0.6) & ((16.0 - X3) + Y3 >= 0.6) & (X3 + (9.6 - Y3) >= 0.6) & ((16.0 - X3) + (9.6 - Y3) >= 0.6)
    # Center Ø3.70mm through-hole for glue-in M2x3.5x3mm knurled brass insert
    sol3 &= (np.hypot(X3 - 8.0, Y3 - 4.8) >= 1.85)
    # Dual Ø1.90mm alignment sockets matching slider pegs @ x=3.5 and x=12.5
    zb3 = np.zeros_like(X3)
    in_sock = (np.hypot(X3 - 3.5, Y3 - 4.8) <= 0.95) | (np.hypot(X3 - 12.5, Y3 - 4.8) <= 0.95)
    zb3 = np.where(in_sock, 1.45, zb3)
    zt3 = np.full_like(X3, 3.00)
    results.append(build_watertight_heightfield_stl(
        xs3, ys3, sol3, zb3, zt3,
        DIR_3D / "b3_lower_latch_keeper.stl",
        "SPINE-75 B3 Lower Latch Keeper Plate (16x9.6x3.0mm, M2x3.5x3 Insert)",
    ))
    return results


def main():
    acrylic_files = generate_acrylic_layers()
    print("Generated V3 Audit-Hardened All-3mm Laser-Cut Acrylic DXFs (5 Sheets + B3 Lower Latch Channel):")
    for p in acrylic_files:
        doc = ezdxf.readfile(p)
        print(f"  - {p.relative_to(ROOT)} ({len(doc.modelspace())} entities)")

    foam_p = generate_poron_foam_dxf()
    print(f"\nGenerated 2.0mm Poron Plate Foam DXF:\n  - {foam_p.relative_to(ROOT)} ({len(ezdxf.readfile(foam_p).modelspace())} entities)")

    res_l, res_r = generate_forehead_stls()
    print("\nRegenerated V3 Watertight 30-deg SLA Forehead STLs (B3 Rifle-Bolt + Blind Inserts + Seamless Roof):")
    for r in (res_l, res_r):
        print(f"  - {r['path'].relative_to(ROOT)}: {r['triangles']:,} tris, bbox={r['bbox_mm']} mm, vol={r['volume_cm3']} cm^3, min_wall={r['min_wall_mm']} mm")
        for k, (val, ok) in r["clearances"].items():
            status = "PASS" if ok else "FAIL"
            print(f"      Clearance {k}: min={val} mm [{status}]")

    b3_parts = generate_b3_lock_hardware_stls()
    print("\nGenerated B3 Companion Lock Hardware STLs (Print Alongside Forehead Hoods):")
    for r in b3_parts:
        print(f"  - {r['path'].relative_to(ROOT)}: {r['triangles']:,} tris, bbox={r['bbox_mm']} mm, vol={r['volume_cm3']} cm^3")


if __name__ == "__main__":
    main()
