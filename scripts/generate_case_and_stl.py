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
import manifold3d as m3d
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

    # --- Layer 1: 3mm Solid Bottom Plate (C3.0 outer mecha chamfers + 305080 battery guide + B3 16mm detent latch slot + Plan A stand guides!) ---
    doc1 = ezdxf.new("R2010"); doc1.units = ezdxf.units.MM; msp1 = doc1.modelspace()
    doc1.layers.add("CUT_OUTLINE", color=7)
    doc1.layers.add("CUT_HOLES", color=1)
    doc1.layers.add("ENGRAVE_FEET", color=3)
    doc1.layers.add("ENGRAVE_BATT", color=2)
    doc1.layers.add("ENGRAVE_LABELS", color=6)
    # B3 Lower 16mm Flush Latch Slot @ y = 107.5mm (y = 104.5 .. 110.5mm, width 6.0mm):
    #   Left slot:  x = 121.30 .. 137.8625 (16.56mm long -> parks 16mm slider completely inside Left half, 0 protrusion!)
    #               Includes symmetric 0.25mm concave tactile detent dimples on BOTH north & south walls @ x=125.5 (PARK) & x=134.5 (LOCK)!
    #   Right slot: x = 138.3625 .. 146.90 ( 8.54mm long -> locks slider 8.1mm into Right half across seam!)
    latch_y0, latch_y1 = 104.5, 110.5
    latch_xl, latch_xr = 121.30, 146.90

    def splice_seam_notch(pts: List[Tuple[float, float]], side: str, x_notch: float, y_top: float, y_bot: float) -> List[Tuple[float, float]]:
        """Splice rectangular U-notch (+ dual smooth 0.25mm detent dimples on Left walls) into lower vertical seam."""
        def dimpled_wall(xa: float, xb: float, yw: float, dir_out: float, centers: Tuple[float, ...]) -> List[Tuple[float, float]]:
            # dir_out = -1.0 (north wall moves to y_top - 0.25) or +1.0 (south wall moves to y_bot + 0.25)
            # Build ordered points from xa to xb with smooth 5-point cosine dimples of half-width 1.1mm & depth 0.25mm
            going_left = xb < xa
            ordered = sorted(centers, reverse=going_left)
            res = [(xa, yw)]
            hw, dp = 1.15, 0.35
            for cx in ordered:
                if min(xa, xb) + hw < cx < max(xa, xb) - hw:
                    s = -1.0 if going_left else 1.0
                    for t in (-1.0, -0.5, 0.0, 0.5, 1.0):
                        px = cx + s * t * hw
                        py = yw + dir_out * dp * 0.5 * (1.0 + math.cos(math.pi * t))
                        res.append((px, py))
            res.append((xb, yw))
            return res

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
                    out.extend(dimpled_wall(sx, x_notch, y_top, -1.0, (125.5, 134.5)))
                    out.extend(dimpled_wall(x_notch, sx, y_bot, +1.0, (125.5, 134.5)))
                elif p1[1] > y_bot and p2[1] < y_top:  # going UP (Right outline)
                    sx = p1[0]
                    out.extend([(sx, y_bot), (x_notch, y_bot), (x_notch, y_top), (sx, y_top)])
        return out

    def add_l1_corner_brackets(cx: float, cy: float, w: float, h: float, arm: float = 4.5):
        """Engrave subtle L-shaped registration corners + center crosshair for dead-square stand mounting."""
        x0, x1 = cx - w / 2.0, cx + w / 2.0
        y0, y1 = cy - h / 2.0, cy + h / 2.0
        for (px, py, dx, dy) in [
            (x0, y0, +arm, +arm), (x1, y0, -arm, +arm),
            (x1, y1, -arm, -arm), (x0, y1, +arm, -arm),
        ]:
            add_poly(msp1, [(px + dx, py), (px, py), (px, py + dy)], "ENGRAVE_FEET", close=False)
        add_poly(msp1, [(cx - 2.5, cy), (cx + 2.5, cy)], "ENGRAVE_FEET", close=False)
        add_poly(msp1, [(cx, cy - 2.5), (cx, cy + 2.5)], "ENGRAVE_FEET", close=False)

    def add_l1_polyline_glyphs(text: str, cx: float, cy: float, h: float, mirror_x: bool = False):
        """Pure LWPOLYLINE vector strokes (zero DXF TEXT font issues in RDWorks/LaserCAD!)."""
        glyphs = {
            "R": [[(0, 0), (0, 1), (0.65, 1), (0.8, 0.85), (0.8, 0.6), (0.65, 0.45), (0, 0.45)], [(0.4, 0.45), (0.8, 0)]],
            "S": [[(0.8, 0.9), (0.65, 1), (0.15, 1), (0, 0.85), (0, 0.62), (0.15, 0.5), (0.65, 0.5), (0.8, 0.38), (0.8, 0.15), (0.65, 0), (0.15, 0), (0, 0.1)]],
            "T": [[(0, 1), (0.8, 1)], [(0.4, 1), (0.4, 0)]],
            "P": [[(0, 0), (0, 1), (0.65, 1), (0.8, 0.85), (0.8, 0.6), (0.65, 0.45), (0, 0.45)]],
            "I": [[(0.4, 0), (0.4, 1)]],
            "N": [[(0, 0), (0, 1), (0.8, 0), (0.8, 1)]],
            "E": [[(0.8, 1), (0, 1), (0, 0), (0.8, 0)], [(0, 0.5), (0.65, 0.5)]],
            "-": [[(0.1, 0.5), (0.7, 0.5)]],
            "7": [[(0, 1), (0.8, 1), (0.25, 0)]],
            "5": [[(0.8, 1), (0, 1), (0, 0.55), (0.65, 0.55), (0.8, 0.42), (0.8, 0.15), (0.65, 0), (0.15, 0), (0, 0.12)]],
            "L": [[(0, 1), (0, 0), (0.75, 0)]],
            " ": [],
        }
        adv = h * 0.92
        tot_w = len(text) * adv - h * 0.12
        x0 = cx - tot_w / 2.0
        for idx, ch in enumerate(text):
            ox = x0 + idx * adv
            for seg in glyphs.get(ch, []):
                pts = []
                for gx, gy in seg:
                    px = (2.0 * cx - (ox + gx * h * 0.85)) if mirror_x else (ox + gx * h * 0.85)
                    py = cy + (0.5 - gy) * h  # layout +Y is down!
                    pts.append((px, py))
                add_poly(msp1, pts, "ENGRAVE_LABELS", close=False)

    for side in ("L", "R"):
        ol1 = splice_seam_notch(get_case_outline(side, OUTER_CHAMFER), side, latch_xl if side == "L" else latch_xr, latch_y0, latch_y1)
        add_poly(msp1, ol1, "CUT_OUTLINE")
        rst = mods[f"{side}_RST_SW"]
        msp1.add_circle((round(rst.cx, 4), round(-rst.cy, 4)), radius=1.50, dxfattribs={"layer": "CUT_HOLES"})
        # Subtle RST registration ring + underside-readable pure-polyline RST label (mirrored in X so it reads normally when keyboard is flipped belly-up!)
        msp1.add_circle((round(rst.cx, 4), round(-rst.cy, 4)), radius=2.60, dxfattribs={"layer": "ENGRAVE_LABELS"})
        add_l1_polyline_glyphs("RST", rst.cx, rst.cy + 5.2, h=2.2, mirror_x=True)
        batt = mods[f"{side}_BATT"]
        add_poly(msp1, rect_pts(batt.cx - batt.w / 2.0, batt.cy - batt.h / 2.0,
                                batt.cx + batt.w / 2.0, batt.cy + batt.h / 2.0), "ENGRAVE_BATT")
    for h in holes:
        msp1.add_circle((round(h.cx, 4), round(-h.cy, 4)), radius=M2_HOLE_DIA / 2.0, dxfattribs={"layer": "CUT_HOLES"})
    # Plan A front silicone feet markers (Ø10mm flat cylindrical feet; Left inner shifted to x=113.0 clear of B3 slot!)
    feet = [
        (10.0, 108.5), (113.0, 108.5),
        (156.0, 108.5), (294.0, 108.5),
    ]
    for fx, fy in feet:
        msp1.add_circle((fx, -fy), radius=5.0, dxfattribs={"layer": "ENGRAVE_FEET"})
    # Plan A rear 4x zinc-alloy folding stand registration brackets (32x26mm, verified >=3.0mm clear of all M2 & RST holes!)
    for (sx, sy) in [(22.0, -22.0), (108.0, -22.0), (168.0, -22.0), (282.0, -22.0)]:
        add_l1_corner_brackets(sx, sy, 32.0, 26.0, arm=4.5)
    # Pure-polyline orientation-proof B3 latch icons (Left park bar + triangle | Right lock triangle + solid padlock square)
    add_poly(msp1, [(125.0, 112.5), (122.2, 113.6), (125.0, 114.7)], "ENGRAVE_LABELS", close=True)
    add_poly(msp1, [(141.0, 112.5), (143.8, 113.6), (141.0, 114.7)], "ENGRAVE_LABELS", close=True)
    add_poly(msp1, rect_pts(144.8, 112.6, 146.8, 114.6), "ENGRAVE_LABELS", close=True)
    # Minimalist underside-readable SPINE-75 L / R signature (pure polylines, mirrored X for belly-up view!)
    add_l1_polyline_glyphs("SPINE-75 L", 56.0, 108.5, h=2.8, mirror_x=True)
    add_l1_polyline_glyphs("SPINE-75 R", 225.0, 108.5, h=2.8, mirror_x=True)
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
        "L1 底板 (3mm × 1, z=0..3) — C3.0斜切 + 复位孔 + 305080电池框 + 4支架对位角标 + B3阻尼滑槽",
        "L2A 磁铁下中框 (3mm × 1, z=3..6) — 封闭O型框 + 6磁铁槽 + 复位穿孔 + B3内压片通道",
        "L2B 元件避让中框 (3mm × 1, z=6..9) — 顶墙/中缝让位全部底层器件，零顶撞",
        "L3 键区上中框 (3mm × 1, z=9..12) — 额头切齐零干涉 + C型铜柱槽 + 配1mm O圈托定位板",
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
        "ENGRAVE_LABELS": "#e879f9",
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
# 2. Exact Smooth CSG Manifold 3D-Printed 30-deg SLA Forehead Hoods + B3 Lock Hardware (V4)
# ==============================================================================
def write_manifold_stl(man: m3d.Manifold, out_path: Path, header_text: str) -> dict:
    """Export a guaranteed watertight 2-manifold CSG solid to binary STL."""
    status = man.status()
    if status != m3d.Error.NoError:
        raise RuntimeError(f"Manifold error for {out_path.name}: {status}")
    ms = man.to_mesh()
    verts = np.asarray(ms.vert_properties[:, :3], dtype=np.float32)
    tris = np.asarray(ms.tri_verts, dtype=np.int32)
    v1 = verts[tris[:, 0]]
    v2 = verts[tris[:, 1]]
    v3 = verts[tris[:, 2]]
    cross = np.cross(v2 - v1, v3 - v1)
    norms = np.linalg.norm(cross, axis=1, keepdims=True)
    nrm = (cross / np.where(norms == 0, 1.0, norms)).astype(np.float32)

    n_tris = len(tris)
    rec = np.zeros(n_tris, dtype=[
        ("n", "<f4", 3), ("v1", "<f4", 3), ("v2", "<f4", 3), ("v3", "<f4", 3), ("attr", "<u2")
    ])
    rec["n"], rec["v1"], rec["v2"], rec["v3"] = nrm, v1, v2, v3
    with open(out_path, "wb") as f:
        f.write(header_text.encode("ascii")[:80].ljust(80, b"\x00"))
        f.write(struct.pack("<I", n_tris))
        f.write(rec.tobytes())

    bb = man.bounding_box()
    return {
        "path": out_path,
        "triangles": n_tris,
        "volume_cm3": round(man.volume() / 1000.0, 2),
        "bbox_mm": (
            round(bb[3] - bb[0], 2),
            round(bb[4] - bb[1], 2),
            round(bb[5] - bb[2], 2),
        ),
        "status": str(status),
    }


def chamfer_rect_poly(w: float, h: float, c: float) -> List[Tuple[float, float]]:
    """CCW centered chamfered rectangle of size w x h with C-chamfer on all 4 corners."""
    hw, hh = w / 2.0, h / 2.0
    if c <= 1e-6:
        return [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
    return [
        (-hw + c, -hh), (hw - c, -hh),
        (hw, -hh + c), (hw, hh - c),
        (hw - c, hh), (-hw + c, hh),
        (-hw, hh - c), (-hw, -hh + c),
    ]


def rounded_arch_poly(w: float, h: float, r: float, segs: int = 12) -> List[Tuple[float, float]]:
    """CCW 2D arch centered in X [-w/2, +w/2], spanning Y [0, h] with rounded top corners of radius r."""
    hw = w / 2.0
    r = min(r, hw - 0.05, h - 0.05)
    pts = [(-hw, 0.0), (hw, 0.0)]
    # Top-right arc: 0 -> 90 deg
    for i in range(segs + 1):
        a = math.radians(90.0 * i / segs)
        pts.append((hw - r + r * math.cos(a), h - r + r * math.sin(a)))
    # Top-left arc: 90 -> 180 deg
    for i in range(segs + 1):
        a = math.radians(90.0 + 90.0 * i / segs)
        pts.append((-hw + r + r * math.cos(a), h - r + r * math.sin(a)))
    return pts


def extrude_xz_along_y(poly_xz: List[Tuple[float, float]], y_start: float, y_len: float) -> m3d.Manifold:
    """Extrude a 2D polygon in (X, Z) along +Y from y_start to y_start + y_len."""
    # Extrude in local (X, Y_local=Z) along +Z_local (height = y_len), then rotate -90 deg around X:
    # (x, y_l, z_l) -> (x, z_l, -y_l) so pass (x, -z) to get +Z_world = z, +Y_world = z_l!
    poly_flip = [(x, -z) for (x, z) in reversed(poly_xz)]
    m = m3d.Manifold.extrude(m3d.CrossSection([poly_flip]), y_len)
    return m.rotate([-90.0, 0.0, 0.0]).translate([0.0, y_start, 0.0])


def extrude_yz_along_x(poly_yz: List[Tuple[float, float]], x_start: float, x_len: float) -> m3d.Manifold:
    """Extrude a 2D polygon in (Y, Z) along +X from x_start to x_start + x_len."""
    # Rotate (x_l, y_l, z_l) by [90, 0, 90]:
    # First rotate +90 around X: (x_l, -z_l, y_l); then +90 around Z: (z_l, x_l, y_l)!
    # So x_l -> Y_world, y_l -> Z_world, z_l -> X_world!
    m = m3d.Manifold.extrude(m3d.CrossSection([poly_yz]), x_len)
    return m.rotate([90.0, 0.0, 90.0]).translate([x_start, 0.0, 0.0])


def cyl_x(x0: float, x1: float, yc: float, zc: float, r0: float, r1: float = -1.0, qual: int = 64) -> m3d.Manifold:
    """Cylinder/frustum aligned along +X from x0 (radius r0) to x1 (radius r1)."""
    L = x1 - x0
    c = m3d.Manifold.cylinder(L, r0, r1, quality=qual, center=False)
    # Rotate +90 deg around Y maps +Z -> +X!
    return c.rotate([0.0, 90.0, 0.0]).translate([x0, yc, zc])


def cyl_y(xc: float, y0: float, y1: float, zc: float, r0: float, r1: float = -1.0, qual: int = 48) -> m3d.Manifold:
    """Cylinder/frustum aligned along +Y from y0 (radius r0) to y1 (radius r1)."""
    L = y1 - y0
    c = m3d.Manifold.cylinder(L, r0, r1, quality=qual, center=False)
    # Rotate -90 deg around X maps +Z -> +Y!
    return c.rotate([-90.0, 0.0, 0.0]).translate([xc, y0, zc])


def trim_outward_plane(man: m3d.Manifold, n_out: Tuple[float, float, float], pt_on_plane: Tuple[float, float, float]) -> m3d.Manifold:
    """Keep the half-space on the inward side of the plane through pt_on_plane with outward normal n_out."""
    nx, ny, nz = n_out
    L = math.sqrt(nx * nx + ny * ny + nz * nz)
    ux, uy, uz = nx / L, ny / L, nz / L
    d_out = ux * pt_on_plane[0] + uy * pt_on_plane[1] + uz * pt_on_plane[2]
    return man.trim_by_plane((-ux, -uy, -uz), -d_out)


def deboss_rear_strokes(
    segments: List[Tuple[Tuple[float, float], Tuple[float, float]]],
    y_wall: float, depth: float = 0.55, stroke_r: float = 0.36
) -> List[m3d.Manifold]:
    """Build crisp rounded-capsule 3D boolean cutters for debossing technical graphics onto rear wall y = y_wall."""
    cutters = []
    for (x1, z1), (x2, z2) in segments:
        c1 = cyl_y(x1, y_wall - depth, y_wall + 0.5, z1, stroke_r, stroke_r, qual=16)
        if math.hypot(x2 - x1, z2 - z1) < 1e-4:
            cutters.append(c1)
        else:
            c2 = cyl_y(x2, y_wall - depth, y_wall + 0.5, z2, stroke_r, stroke_r, qual=16)
            cutters.append(m3d.Manifold.batch_hull([c1, c2]))
    return cutters


def deboss_rear_text(
    text: str, cx: float, cz: float, h: float, y_wall: float,
    depth: float = 0.55, stroke_r: float = 0.34
) -> List[m3d.Manifold]:
    """
    Deboss technical uppercase text onto the rear wall (y = y_wall) readable left-to-right
    when standing BEHIND the keyboard (so reading +u maps to -X in hood coordinates!).
    """
    glyphs = {
        "S": [((0.75, 0.88), (0.60, 1.00)), ((0.60, 1.00), (0.15, 1.00)), ((0.15, 1.00), (0.00, 0.85)),
              ((0.00, 0.85), (0.00, 0.62)), ((0.00, 0.62), (0.15, 0.50)), ((0.15, 0.50), (0.60, 0.50)),
              ((0.60, 0.50), (0.75, 0.38)), ((0.75, 0.38), (0.75, 0.15)), ((0.75, 0.15), (0.60, 0.00)),
              ((0.60, 0.00), (0.15, 0.00)), ((0.15, 0.00), (0.00, 0.12))],
        "P": [((0.00, 0.00), (0.00, 1.00)), ((0.00, 1.00), (0.60, 1.00)), ((0.60, 1.00), (0.75, 0.85)),
              ((0.75, 0.85), (0.75, 0.62)), ((0.75, 0.62), (0.60, 0.48)), ((0.60, 0.48), (0.00, 0.48))],
        "I": [((0.38, 0.00), (0.38, 1.00))],
        "N": [((0.00, 0.00), (0.00, 1.00)), ((0.00, 1.00), (0.75, 0.00)), ((0.75, 0.00), (0.75, 1.00))],
        "E": [((0.75, 1.00), (0.00, 1.00)), ((0.00, 1.00), (0.00, 0.00)), ((0.00, 0.00), (0.75, 0.00)),
              ((0.00, 0.50), (0.60, 0.50))],
        "-": [((0.12, 0.50), (0.63, 0.50))],
        "7": [((0.00, 1.00), (0.75, 1.00)), ((0.75, 1.00), (0.25, 0.00))],
        "5": [((0.75, 1.00), (0.00, 1.00)), ((0.00, 1.00), (0.00, 0.55)), ((0.00, 0.55), (0.60, 0.55)),
              ((0.60, 0.55), (0.75, 0.42)), ((0.75, 0.42), (0.75, 0.15)), ((0.75, 0.15), (0.60, 0.00)),
              ((0.60, 0.00), (0.15, 0.00)), ((0.15, 0.00), (0.00, 0.12))],
        "U": [((0.00, 1.00), (0.00, 0.18)), ((0.00, 0.18), (0.18, 0.00)), ((0.18, 0.00), (0.57, 0.00)),
              ((0.57, 0.00), (0.75, 0.18)), ((0.75, 0.18), (0.75, 1.00))],
        "B": [((0.00, 0.00), (0.00, 1.00)), ((0.00, 1.00), (0.58, 1.00)), ((0.58, 1.00), (0.72, 0.86)),
              ((0.72, 0.86), (0.72, 0.62)), ((0.72, 0.62), (0.58, 0.50)), ((0.58, 0.50), (0.00, 0.50)),
              ((0.58, 0.50), (0.75, 0.36)), ((0.75, 0.36), (0.75, 0.14)), ((0.75, 0.14), (0.58, 0.00)),
              ((0.58, 0.00), (0.00, 0.00))],
        "L": [((0.00, 1.00), (0.00, 0.00)), ((0.00, 0.00), (0.72, 0.00))],
        "R": [((0.00, 0.00), (0.00, 1.00)), ((0.00, 1.00), (0.60, 1.00)), ((0.60, 1.00), (0.75, 0.85)),
              ((0.75, 0.85), (0.75, 0.60)), ((0.75, 0.60), (0.60, 0.48)), ((0.60, 0.48), (0.00, 0.48)),
              ((0.38, 0.48), (0.75, 0.00))],
        "O": [((0.18, 0.00), (0.57, 0.00)), ((0.57, 0.00), (0.75, 0.20)), ((0.75, 0.20), (0.75, 0.80)),
              ((0.75, 0.80), (0.57, 1.00)), ((0.57, 1.00), (0.18, 1.00)), ((0.18, 1.00), (0.00, 0.80)),
              ((0.00, 0.80), (0.00, 0.20)), ((0.00, 0.20), (0.18, 0.00))],
        " ": [],
    }
    char_w = h * 0.78
    adv = h * 1.04
    tot_w = max(char_w, len(text) * adv - (adv - char_w))
    u0 = -tot_w / 2.0
    segs = []
    for idx, ch in enumerate(text):
        cu = u0 + idx * adv
        for (gx1, gz1), (gx2, gz2) in glyphs.get(ch, []):
            # Viewer behind keyboard: reading +u maps to -X!
            x1 = cx - (cu + gx1 * h)
            z1 = cz + (gz1 - 0.5) * h
            x2 = cx - (cu + gx2 * h)
            z2 = cz + (gz2 - 0.5) * h
            segs.append(((x1, z1), (x2, z2)))
    return deboss_rear_strokes(segs, y_wall, depth=depth, stroke_r=stroke_r)


def generate_forehead_stls():
    """
    V4 Smooth CSG Manifold 30-degree SLA Forehead Hoods resting directly on L2B (z_hood=0 -> z_case=9.0mm):
      - Zero voxel stair-stepping: true analytical 30-deg sloped roof, true 64/72-seg circular bores & knob well,
        crisp CNC-style 45-deg industrial bevels along front lip, outer flanks, C3.0 corner, crown, and feature mouths!
      - B3 Upper Rifle-Bolt Interlock upgraded to 22-deg O-ring cam-preloaded bayonet lock (zero head collision,
        3x thicker 2.40mm lower notch wall, C0.5 self-centering funnel chamfer at split seam!).
      - Left 1.3" SH1106/CH1116 OLED viewfinder window & alignment pocket calibrated to real 35.5x33.7mm PCB +
        29.42x14.70mm active area in exact 30-deg local frame, aligned with Right nameplate at y_stl=18.5mm!
      - True 3D solid-vs-solid collision verification against every PCB component, OLED module, knob, and bolt!
    """
    fh_depth = abs(CASE_Y_MIN - FOREHEAD_Y_BOT)  # 40.0 mm
    wall_t = 2.8
    roof_t = 2.4
    pcb_relief = 1.65
    ang30 = math.radians(30.0)
    tan30 = math.tan(ang30)
    sin30 = math.sin(ang30)
    cos30 = math.cos(ang30)
    z_front = 8.5
    z_rear = 27.5
    y_slope0 = 2.0
    y_peak = y_slope0 + (z_rear - z_front) / tan30  # 34.909 mm

    def z_roof_at(y_stl: float) -> float:
        return min(z_rear, max(z_front, z_front + (y_stl - y_slope0) * tan30))

    mods = {m.mod_id: m for m in build_forehead_modules()}
    holes = build_mounting_holes()

    # Keep generated manifolds for cross-half B3 bolt kinematic audit
    built_hoods: Dict[str, m3d.Manifold] = {}

    def build_hood(side: str) -> dict:
        if side == "L":
            x_min, x_max = CASE_X_MIN, 7.00 * U - SEAM_HALF_GAP
        else:
            x_min, x_max = 7.00 * U + SEAM_HALF_GAP, CASE_X_MAX
        W = x_max - x_min

        def lx(x_lay: float) -> float:
            return x_lay - x_min

        def ly(y_lay: float) -> float:
            return FOREHEAD_Y_BOT - y_lay

        def over_pcb(x_lay: float) -> bool:
            return (x_lay >= -2.30) if side == "L" else (x_lay <= 307.10)

        # --- 1. Exact Smooth Outer Shell (YZ beveled prism ^ XY C3.0 planform) ---
        # Front lip C0.6 bevel, crisp 0.6mm crown blend across y_peak, rear top C0.8 bevel
        yz_outer = [
            (0.0, 0.0),
            (fh_depth, 0.0),
            (fh_depth, z_rear - 0.8),
            (fh_depth - 0.8, z_rear),
            (y_peak + 0.5, z_rear),
            (y_peak - 0.5, z_roof_at(y_peak - 0.5)),
            (y_slope0, z_front),
            (0.6, z_front),
            (0.0, z_front - 0.6),
        ]
        prism_outer = extrude_yz_along_x(yz_outer, -1.0, W + 2.0)

        c3 = OUTER_CHAMFER
        if side == "L":
            plan_xy = [(0.0, 0.0), (W, 0.0), (W, fh_depth), (c3, fh_depth), (0.0, fh_depth - c3)]
        else:
            plan_xy = [(0.0, 0.0), (W, 0.0), (W, fh_depth - c3), (W - c3, fh_depth), (0.0, fh_depth)]
        plan_solid = m3d.Manifold.extrude(m3d.CrossSection([plan_xy]), z_rear + 4.0).translate([0.0, 0.0, -1.0])
        outer = prism_outer ^ plan_solid

        # Exact C0.8 outer side bevel wrapping cleanly along 30-deg slope, rear crown & C3.0 corner
        # (and localized C0.6 bevel on the y=0..2 front lip corners), plus C0.35 micro-bevel on inner seam top edge!
        b_out = 0.8
        b_seam = 0.35
        n_roof = (0.0, -sin30, cos30)
        if side == "L":
            # Outer flank (x = 0): slope bevel + rear crown bevel + C3.0 corner bevel (NEVER global z_front cut!)
            outer = trim_outward_plane(outer, (-1.0, n_roof[1], n_roof[2]), (b_out, y_slope0, z_front))
            outer = trim_outward_plane(outer, (-1.0, 0.0, 1.0), (b_out, fh_depth, z_rear))
            outer = trim_outward_plane(outer, (-0.7071, 0.7071, 1.0), (c3, fh_depth, z_rear - b_out))
            # Inner seam (x = W) C0.35 micro-bevel
            outer = trim_outward_plane(outer, (1.0, n_roof[1], n_roof[2]), (W - b_seam, y_slope0, z_front))
            outer = trim_outward_plane(outer, (1.0, 0.0, 1.0), (W - b_seam, fh_depth, z_rear))
        else:
            # Outer flank (x = W): slope bevel + rear crown bevel + C3.0 corner bevel
            outer = trim_outward_plane(outer, (1.0, n_roof[1], n_roof[2]), (W - b_out, y_slope0, z_front))
            outer = trim_outward_plane(outer, (1.0, 0.0, 1.0), (W - b_out, fh_depth, z_rear))
            outer = trim_outward_plane(outer, (0.7071, 0.7071, 1.0), (W - c3, fh_depth, z_rear - b_out))
            # Inner seam (x = 0) C0.35 micro-bevel
            outer = trim_outward_plane(outer, (-1.0, n_roof[1], n_roof[2]), (b_seam, y_slope0, z_front))
            outer = trim_outward_plane(outer, (-1.0, 0.0, 1.0), (b_seam, fh_depth, z_rear))

        # --- 2. Left Sculpted 45-deg Mecha Shroud over TTC 11mm Mouse Encoder ---
        blister_cavity = None
        if side == "L":
            enc = mods["L_ROLLER_ENC"]
            ex, ey = lx(enc.cx), ly(enc.cy)
            # Crisp 3-tier chamfered frustum: C0.5 top bezel -> 21.2mm plateau -> 45-deg skirt melting into 30-deg roof
            p_top = m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(9.6, 13.6, 1.5)]), 0.05).translate([ex, ey, 21.15])
            p_mid = m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(10.6, 14.6, 1.7)]), 0.05).translate([ex, ey, 20.65])
            p_bot = m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(30.6, 34.6, 3.0)]), 0.05).translate([ex, ey, 10.65])
            blister = m3d.Manifold.batch_hull([p_top, p_mid]) + m3d.Manifold.batch_hull([p_mid, p_bot])
            outer = outer + (blister ^ plan_solid)

            # Matching hollowed inner cavity for TTC 11mm encoder (>= 17.3mm clear above 1.6mm PCB -> ceiling z=18.95mm!)
            c_top = m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(10.2, 14.2, 1.0)]), 0.05).translate([ex, ey, 18.90])
            c_mid = m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(22.0, 26.0, 2.5)]), 0.05).translate([ex, ey, 11.70])
            c_bot = m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(14.0, 18.0, 2.0)]), 0.05).translate([ex, ey, 7.00])
            blister_cavity = m3d.Manifold.batch_hull([c_top, c_mid]) + m3d.Manifold.batch_hull([c_mid, c_bot])

        # --- 3. Smooth Hollow Interior Cavity + PCB Relief Step ---
        dz_roof = roof_t / cos30  # 2.771 mm vertical offset -> exact 2.40mm normal roof thickness!
        y_peak_in = y_slope0 + ((z_rear - roof_t) - (z_front - dz_roof)) / tan30
        yz_inner = [
            (wall_t, -1.0),
            (fh_depth - wall_t, -1.0),
            (fh_depth - wall_t, z_rear - roof_t),
            (min(fh_depth - wall_t, y_peak_in), z_rear - roof_t),
            (wall_t, max(3.5, z_front + (wall_t - y_slope0) * tan30 - dz_roof)),
        ]
        cav_prism = extrude_yz_along_x(yz_inner, wall_t, W - 2.0 * wall_t)
        c_in = 2.5
        if side == "L":
            cav_plan = [
                (wall_t, wall_t), (W - wall_t, wall_t), (W - wall_t, fh_depth - wall_t),
                (wall_t + c_in, fh_depth - wall_t), (wall_t, fh_depth - wall_t - c_in),
            ]
        else:
            cav_plan = [
                (wall_t, wall_t), (W - wall_t, wall_t), (W - wall_t, fh_depth - wall_t - c_in),
                (W - wall_t - c_in, fh_depth - wall_t), (wall_t, fh_depth - wall_t),
            ]
        cavity = cav_prism ^ m3d.Manifold.extrude(m3d.CrossSection([cav_plan]), z_rear + 2.0).translate([0.0, 0.0, -1.5])
        if blister_cavity is not None:
            cavity = cavity + (blister_cavity ^ m3d.Manifold.extrude(m3d.CrossSection([cav_plan]), z_rear + 2.0).translate([0.0, 0.0, -1.5]))

        # PCB bottom clearance relief (z = 0 .. 1.65mm over PCB footprint)
        if side == "L":
            pcb_x0, pcb_x1 = lx(-2.30), W + 1.0
        else:
            pcb_x0, pcb_x1 = -1.0, lx(307.10)
        pcb_cut = m3d.Manifold.cube([pcb_x1 - pcb_x0, fh_depth + 2.0, pcb_relief + 1.0]).translate([pcb_x0, -1.0, -1.0])

        shell = outer - cavity - pcb_cut

        # --- 4. Internal B3 Rifle-Bolt Solid Barrel Housing (z = 9.0 .. roof, clears M2 blind inserts below!) ---
        y_bore = ly(-37.35)  # 34.85 mm (2.00mm solid rear wall behind Ø6.30 bore!)
        z_bore = 15.00
        r_bore = 3.15
        y_bar0 = ly(-32.20)  # 29.70 mm
        if side == "L":
            bx0, bx1 = lx(98.5), W
        else:
            bx0, bx1 = 0.0, lx(150.5)
        barrel_block = m3d.Manifold.cube([bx1 - bx0, fh_depth - y_bar0, z_rear - 9.0]).translate([bx0, y_bar0, 9.0])
        shell = shell + (barrel_block ^ outer)

        # --- 5. All 10 Bottom Blind M2 Mounting Bosses (solid Ø6.6mm bosses) ---
        boss_adds = []
        boss_cuts = []
        for h in holes:
            if h.side == side and h.cy < FOREHEAD_Y_BOT:
                hx, hy = lx(h.cx), ly(h.cy)
                b_base = pcb_relief if over_pcb(h.cx) else 0.0
                z_local_roof = z_roof_at(hy)
                boss_h = max(2.0, z_local_roof - b_base)
                boss = m3d.Manifold.cylinder(boss_h, 3.30, 3.30, quality=48).translate([hx, hy, b_base])
                boss_adds.append(boss ^ outer)

                # Bottom-opening Ø3.76 x 4.5mm blind insert socket (compensates -0.12mm SLA light-bleed -> Ø3.64mm ideal epoxy fit!) + C0.4 lead-in!
                sock_top = min(b_base + 4.50, z_local_roof - 1.80)
                sock_h = sock_top - b_base
                sock = m3d.Manifold.cylinder(sock_h + 1.0, 1.88, 1.88, quality=48).translate([hx, hy, b_base - 1.0])
                lead = m3d.Manifold.cylinder(0.45, 2.33, 1.88, quality=48).translate([hx, hy, b_base - 0.02])
                boss_cuts.extend([sock, lead])

        if boss_adds:
            shell = m3d.Manifold.batch_boolean([shell] + boss_adds, m3d.OpType.Add)

        # --- 6. Left / Right Top-Face Features (OLED, Scroll Wheel, EC11 Well, Seesaw Nameplate) ---
        feature_cuts = list(boss_cuts)

        if side == "L":
            # 6a. Left Scroll Wheel Slot (10.5 x 25.0mm C1.5 chamfered + C0.8 top rim bevel!)
            rs = mods["L_ROLLER_SLOT"]
            rx, ry = lx(rs.cx), ly(rs.cy)
            slot_core = m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(10.5, 25.0, 1.5)]), z_rear + 4.0).translate([rx, ry, -1.0])
            # Conformal 45-deg top rim bevel following the 30-deg slope around the wheel slot!
            # Build in 30-deg tilted frame centered at (rx, ry, z_roof_at(ry)):
            zr_rs = z_roof_at(ry)
            slot_len_slope = 25.0 / cos30
            bev_lo = m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(10.5, slot_len_slope, 1.5)]), 0.05).translate([0.0, 0.0, -0.85])
            bev_hi = m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(12.5, slot_len_slope + 2.0, 2.0)]), 0.05).translate([0.0, 0.0, 0.15])
            slot_bev = m3d.Manifold.batch_hull([bev_lo, bev_hi]).rotate([30.0, 0.0, 0.0]).translate([rx, ry, zr_rs])
            feature_cuts.extend([slot_core, slot_bev])

            # 6b. Left 1.3" SH1106/CH1116 OLED Viewfinder Bezel + True 30-deg Calibrated Seat & Alignment Rim!
            # Center aligned at y_stl = 18.5mm (exact midpoint of 2.0..34.9mm 30-deg slope; matches Right nameplate!)
            # Real module: PCB 35.5±0.5 x 33.7±0.5 x 2.6mm, V.A 31.42x16.70mm, A.A 29.42x14.70mm (+0.5mm upward offset).
            oled = mods["L_OLED"]
            ox = lx(oled.cx)
            oy = 18.50
            oz = z_roof_at(oy)

            def to_oled_world(m_local: m3d.Manifold) -> m3d.Manifold:
                return m_local.rotate([30.0, 0.0, 0.0]).translate([ox, oy, oz])

            # Solid bezel pad + full-depth 2.6mm perimeter alignment cradle (w = -2.0..-4.6mm) around 36.8 x 35.0mm PCB pocket!
            v_pcb_shift = -0.50
            rim_outer = m3d.Manifold.extrude(
                m3d.CrossSection([chamfer_rect_poly(36.8 + 3.2, 35.0 + 3.2, 1.0)]), 4.60
            ).translate([0.0, v_pcb_shift, -4.60])
            rim_inner = m3d.Manifold.extrude(
                m3d.CrossSection([chamfer_rect_poly(36.8, 35.0, 0.6)]), 6.40
            ).translate([0.0, v_pcb_shift, -6.40])
            # Wire exit notch on rear/top rim (14mm wide for 4x soldered silicone leads!)
            wire_notch = m3d.Manifold.cube([14.0, 4.0, 3.8], center=True).translate([0.0, v_pcb_shift + 18.3, -3.4])
            # Add alignment cradle clipped strictly inside outer shell and above PCB (z >= 4.0)
            oled_rim_world = (to_oled_world(rim_outer - rim_inner - wire_notch) ^ outer) - m3d.Manifold.cube([W + 2, fh_depth + 2, 5.0]).translate([-1, -1, -1])
            shell = shell + oled_rim_world

            # Clear OLED seat plane cleanly at w = -2.0mm (depth 4.0mm inward to w = -6.0mm, leaves >=1.94mm solid roof above B3 bore!)
            oled_pocket_cut = to_oled_world(
                m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(36.8, 35.0, 0.6)]), 4.20).translate([0.0, v_pcb_shift, -6.20])
            )
            # Crisp 30.8 x 15.8mm inner viewing aperture + 45-deg Leica viewfinder bevel flaring to 33.2 x 18.2mm on outer roof!
            win_thru = to_oled_world(
                m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(30.8, 15.8, 0.5)]), 6.0).translate([0.0, 0.0, -5.0])
            )
            w_lo = m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(30.8, 15.8, 0.5)]), 0.05).translate([0.0, 0.0, -1.25])
            w_hi = m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(34.0, 19.0, 1.0)]), 0.05).translate([0.0, 0.0, 0.35])
            win_bevel = to_oled_world(m3d.Manifold.batch_hull([w_lo, w_hi]))
            feature_cuts.extend([oled_pocket_cut, win_thru, win_bevel])

        else:
            # 6c. Right EC11 Knob Well (true 72-seg Ø23.4mm + conformal C1.0 45-deg top rim bevel!)
            ec11 = mods["R_EC11"]
            ex, ey = lx(ec11.cx), ly(ec11.cy)
            ze = z_roof_at(ey)
            ec_well = m3d.Manifold.cylinder(z_rear + 4.0, 11.70, 11.70, quality=72).translate([ex, ey, -1.0])
            # Conical bevel cutting the 30-deg elliptical rim cleanly at ~1.0mm
            ec_cone = m3d.Manifold.cylinder(2.20, 11.30, 13.50, quality=72).rotate([30.0, 0.0, 0.0]).translate([ex, ey, ze - 1.05])
            feature_cuts.extend([ec_well, ec_cone])

            # 6d. Right Magnetic Seesaw Nameplate Pocket (true 30-deg local frame, eyeline-matched at y_stl=18.5mm!)
            win = mods["R_NAMEPLATE"]
            nx_c = lx(win.cx)
            ny_c = 18.50
            nz_c = z_roof_at(ny_c)

            def to_np_world(m_local: m3d.Manifold) -> m3d.Manifold:
                return m_local.rotate([30.0, 0.0, 0.0]).translate([nx_c, ny_c, nz_c])

            # Thickened backing floor under pocket so >= 1.7mm solid resin always remains beneath magnet well!
            np_pad = to_np_world(
                m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(64.0, 20.0, 3.0)]), 6.20).translate([0.0, 0.0, -6.20])
            )
            shell = shell + (np_pad ^ outer)

            # Main pocket (60.4 x 16.4mm, C2.5 corners, 2.50mm normal depth) + smooth left seesaw ramp (u < -12 -> +0.65mm)
            np_main = m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(60.4, 16.4, 2.5)]), 4.0).translate([0.0, 0.0, -2.50])
            # Smooth triangular ramp prism on left end (u = -30.2 .. -12.0, drops from w=-2.50 down to w=-3.15!)
            ramp_uz = [(-30.3, -3.15), (-12.0, -2.50), (-30.3, -2.40)]
            ramp_prism = extrude_xz_along_y(ramp_uz, -8.5, 17.0)
            np_mask = m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(60.4, 16.4, 2.5)]), 5.0).translate([0.0, 0.0, -4.0])
            np_seesaw = ramp_prism ^ np_mask
            # Subtle C0.4 outer lip micro-relief
            np_lip_lo = m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(60.4, 16.4, 2.5)]), 0.05).translate([0.0, 0.0, -0.45])
            np_lip_hi = m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(61.6, 17.6, 2.8)]), 0.05).translate([0.0, 0.0, 0.15])
            np_lip = m3d.Manifold.batch_hull([np_lip_lo, np_lip_hi])
            # True Ø6.30 x 2.0mm normal-axis magnet pocket @ u=+16.0 (compensates -0.12mm SLA bleed -> Ø6.18mm slip fit!) + Ø2.5mm eject hole @ u=+6.0
            np_mag = m3d.Manifold.cylinder(2.50, 3.15, 3.15, quality=48).translate([16.0, 0.0, -4.50])
            np_eject = m3d.Manifold.cylinder(12.0, 1.25, 1.25, quality=32).translate([6.0, 0.0, -10.0])
            feature_cuts.extend([to_np_world(np_main + np_seesaw + np_lip + np_mag + np_eject)])

        # --- 7. B3 Upper Rifle-Bolt Horizontal Bore + C0.5 Seam Funnel + 22-deg Cam-Preloaded Bayonet L-Slot ---
        if side == "L":
            bore = cyl_x(lx(99.5), W + 0.5, y_bore, z_bore, r_bore, r_bore, qual=64)
            # Self-centering C0.5 funnel chamfer at split seam (x = W)
            funnel = cyl_x(W - 0.55, W + 0.05, y_bore, z_bore, r_bore, r_bore + 0.60, qual=64)
            # Rear bayonet horizontal slot (x = 126.5..W, z = 13.7..16.3, rounded left end)
            sx_park = lx(126.5)
            hslot = m3d.Manifold.batch_hull([
                cyl_y(sx_park, y_bore, fh_depth + 1.0, z_bore, 1.30, 1.30, qual=32),
                cyl_y(W + 0.5, y_bore, fh_depth + 1.0, z_bore, 1.30, 1.30, qual=32),
            ])
            # 22-deg cam-preloaded vertical locking drop notch (z_center 15.0 -> 12.7, bottom 11.40mm, 2.40mm solid wall below!)
            vnotch = m3d.Manifold.batch_hull([
                cyl_y(sx_park, y_bore, fh_depth + 1.0, z_bore, 1.30, 1.30, qual=32),
                cyl_y(sx_park, y_bore, fh_depth + 1.0, 12.70, 1.30, 1.30, qual=32),
            ])
            # Mouth C0.4 chamfer on rear outer wall for smooth O-ring glide
            m_hslot = m3d.Manifold.batch_hull([
                cyl_y(sx_park, fh_depth - 0.45, fh_depth + 0.15, z_bore, 1.30, 1.90, qual=32),
                cyl_y(W + 0.5, fh_depth - 0.45, fh_depth + 0.15, z_bore, 1.30, 1.90, qual=32),
            ])
            m_vnotch = m3d.Manifold.batch_hull([
                cyl_y(sx_park, fh_depth - 0.45, fh_depth + 0.15, z_bore, 1.30, 1.90, qual=32),
                cyl_y(sx_park, fh_depth - 0.45, fh_depth + 0.15, 12.70, 1.30, 1.90, qual=32),
            ])
            feature_cuts.extend([bore, funnel, hslot, vnotch, m_hslot, m_vnotch])
        else:
            bore = cyl_x(-0.5, lx(149.0), y_bore, z_bore, r_bore, r_bore, qual=64)
            # Self-centering C0.5 funnel chamfer at split seam (x = 0)
            funnel = cyl_x(-0.05, 0.55, y_bore, z_bore, r_bore + 0.60, r_bore, qual=64)
            sx_lock = lx(141.0)
            hslot = m3d.Manifold.batch_hull([
                cyl_y(-0.5, y_bore, fh_depth + 1.0, z_bore, 1.30, 1.30, qual=32),
                cyl_y(sx_lock, y_bore, fh_depth + 1.0, z_bore, 1.30, 1.30, qual=32),
            ])
            vnotch = m3d.Manifold.batch_hull([
                cyl_y(sx_lock, y_bore, fh_depth + 1.0, z_bore, 1.30, 1.30, qual=32),
                cyl_y(sx_lock, y_bore, fh_depth + 1.0, 12.70, 1.30, 1.30, qual=32),
            ])
            m_hslot = m3d.Manifold.batch_hull([
                cyl_y(-0.5, fh_depth - 0.45, fh_depth + 0.15, z_bore, 1.30, 1.90, qual=32),
                cyl_y(sx_lock, fh_depth - 0.45, fh_depth + 0.15, z_bore, 1.30, 1.90, qual=32),
            ])
            m_vnotch = m3d.Manifold.batch_hull([
                cyl_y(sx_lock, fh_depth - 0.45, fh_depth + 0.15, z_bore, 1.30, 1.90, qual=32),
                cyl_y(sx_lock, fh_depth - 0.45, fh_depth + 0.15, 12.70, 1.30, 1.90, qual=32),
            ])
            feature_cuts.extend([bore, funnel, hslot, vnotch, m_hslot, m_vnotch])

        # --- 8. Rear Wall Access Arches (Rounded Top Corners + Outer Bevel!) ---
        mcu = mods[f"{side}_MCU"]
        pwr = mods[f"{side}_PWR_SW"]
        mx, px = lx(mcu.cx), lx(pwr.cx)
        # Inner MCU body relief pocket (19.2mm wide x 11.5mm tall, y = 36.0..39.0 -> leaves 1.0mm outer USB-C bezel + clears full 18mm MCU PCB!)
        mcu_in = m3d.Manifold.cube([19.2, 3.0, 12.5]).translate([mx - 9.6, fh_depth - 4.0, -1.0])
        # Outer USB-C plug boot arch (15.0mm wide x 11.5mm tall, R2.0 top corners + C0.6 outer mouth bevel!)
        usbc_arch = extrude_xz_along_y(rounded_arch_poly(15.0, 12.5, 2.0), fh_depth - 4.0, 5.0).translate([mx, 0.0, -1.0])
        usbc_b0 = extrude_xz_along_y(rounded_arch_poly(15.0, 12.5, 2.0), fh_depth - 0.65, 0.05).translate([mx, 0.0, -1.0])
        usbc_b1 = extrude_xz_along_y(rounded_arch_poly(16.6, 13.3, 2.4), fh_depth + 0.15, 0.05).translate([mx, 0.0, -1.0])
        usbc_bev = m3d.Manifold.batch_hull([usbc_b0, usbc_b1])
        # Power switch arch (11.4mm wide x 9.5mm tall, R1.5 top corners + C0.5 outer mouth bevel!)
        pwr_arch = extrude_xz_along_y(rounded_arch_poly(11.4, 10.5, 1.5), fh_depth - 5.5, 6.5).translate([px, 0.0, -1.0])
        pwr_b0 = extrude_xz_along_y(rounded_arch_poly(11.4, 10.5, 1.5), fh_depth - 0.55, 0.05).translate([px, 0.0, -1.0])
        pwr_b1 = extrude_xz_along_y(rounded_arch_poly(12.8, 11.2, 1.9), fh_depth + 0.15, 0.05).translate([px, 0.0, -1.0])
        pwr_bev = m3d.Manifold.batch_hull([pwr_b0, pwr_b1])
        feature_cuts.extend([mcu_in, usbc_arch, usbc_bev, pwr_arch, pwr_bev])

        # --- 8b. Factory-Grade Debossed Functional Markings on Rear Wall (0.75mm deep for crisp shadow contrast on matte SLA!) ---
        # Power switch SK12D07VG4: Pin 1 (BATT_FUSED, ON='I') is at x = pwr.cx - 2.0 (-X); Pin 3 (OFF='O') is at +X!
        feature_cuts.extend(deboss_rear_text("I", px - 2.7, 13.8, 2.8, fh_depth, depth=0.70, stroke_r=0.38))
        feature_cuts.extend(deboss_rear_text("O", px + 2.7, 13.8, 2.8, fh_depth, depth=0.70, stroke_r=0.38))
        feature_cuts.extend(deboss_rear_text("USB", mx, 16.0, 2.8, fh_depth, depth=0.70, stroke_r=0.36))
        if side == "L":
            feature_cuts.extend(deboss_rear_text("L", 16.0, 20.6, 3.8, fh_depth, depth=0.75, stroke_r=0.42))
            # Left B3 park arrow above Left notch (x_lay=126.5 -> lx=134.0): slide toward -X (viewer RIGHT) to park/split!
            ax = lx(126.5)
            feature_cuts.extend(deboss_rear_strokes([
                ((ax + 2.4, 20.4), (ax - 1.2, 20.4)),
                ((ax - 1.2, 20.4), (ax + 0.3, 21.8)),
                ((ax - 1.2, 20.4), (ax + 0.3, 19.0)),
                ((ax - 2.8, 19.0), (ax - 2.8, 21.8)),  # Park stop bar
            ], fh_depth, depth=0.75, stroke_r=0.36))
        else:
            feature_cuts.extend(deboss_rear_text("R", W - 16.0, 20.6, 3.8, fh_depth, depth=0.75, stroke_r=0.42))
            # Right B3 lock arrow above Right notch (x_lay=141.0 -> lx=7.4): slide toward +X (viewer LEFT) + turn down!
            ax = lx(141.0)
            feature_cuts.extend(deboss_rear_strokes([
                ((ax - 2.6, 21.6), (ax + 1.2, 21.6)),
                ((ax + 1.2, 21.6), (ax + 1.2, 18.8)),
                ((ax + 1.2, 18.8), (ax - 0.1, 20.1)),
                ((ax + 1.2, 18.8), (ax + 2.5, 20.1)),
            ], fh_depth, depth=0.75, stroke_r=0.36))
            # Sleek industrial SPINE-75 wordmark on clean flat Right rear panel behind nameplate
            feature_cuts.extend(deboss_rear_text("SPINE-75", lx(180.0), 13.8, 4.2, fh_depth, depth=0.75, stroke_r=0.42))

        # Apply all subtractions in one exact boolean pass!
        cut_union = m3d.Manifold.batch_boolean(feature_cuts, m3d.OpType.Add)
        hood = shell - cut_union
        built_hoods[side] = hood

        out_name = "forehead_left_30deg.stl" if side == "L" else "forehead_right_30deg.stl"
        hdr = f"SPINE-75 V4 Smooth CSG {'Left' if side=='L' else 'Right'} 30deg SLA Forehead Hood"
        res = write_manifold_stl(hood, DIR_3D / out_name, hdr)

        # --- 9. True 3D Solid-vs-Solid Interference Verification! ---
        def check_box(label: str, cx_l: float, cy_l: float, w_b: float, d_b: float, z0: float, z1: float):
            box = m3d.Manifold.cube([w_b, d_b, z1 - z0]).translate([lx(cx_l) - w_b / 2.0, ly(cy_l) - d_b / 2.0, z0])
            vol = (hood ^ box).volume()
            return (round(vol, 4), vol < 1e-4)

        clearances = {}
        if side == "L":
            enc = mods["L_ROLLER_ENC"]
            sw = mods["L_ROLLER_SW"]
            clearances["L_ROLLER_ENC (15.8mm+0.6mm)"] = check_box("enc", enc.cx, enc.cy, 8.0, 10.4, 1.65, 1.60 + 16.4)
            clearances["L_ROLLER_SW  (7.2mm+0.8mm)"]  = check_box("sw",  sw.cx,  sw.cy,  5.6, 12.0, 1.65, 1.60 + 8.0)
            clearances["L_MCU        (5.5mm+1.0mm)"]  = check_box("mcu", mcu.cx, mcu.cy, 18.0, 31.6, 1.65, 1.60 + 6.5)
            clearances["L_PWR_SW     (5.0mm+1.0mm)"]  = check_box("pwr", pwr.cx, pwr.cy, 8.6,  4.4,  1.65, 1.60 + 6.0)
            # Real 1.3" OLED module (36.0 x 34.2 x 2.6mm) seated at w = -2.05 .. -4.65mm!
            oled_m = mods["L_OLED"]
            oled_box = m3d.Manifold.cube([36.0, 34.2, 2.6], center=True).translate([0.0, -0.50, -3.35]).rotate([30.0, 0.0, 0.0]).translate([lx(oled_m.cx), 18.50, z_roof_at(18.50)])
            ov = (hood ^ oled_box).volume()
            clearances["L_OLED_MOD   (36x34.2x2.6)"]  = (round(ov, 4), ov < 1e-4)
        else:
            ec = mods["R_EC11"]
            clearances["R_MCU        (5.5mm+1.0mm)"]  = check_box("mcu", mcu.cx, mcu.cy, 18.0, 31.6, 1.65, 1.60 + 6.5)
            clearances["R_PWR_SW     (5.0mm+1.0mm)"]  = check_box("pwr", pwr.cx, pwr.cy, 8.6,  4.4,  1.65, 1.60 + 6.0)
            knob_cyl = m3d.Manifold.cylinder(30.0, 10.6, 10.6, quality=64).translate([lx(ec.cx), ly(ec.cy), 2.0])
            kv = (hood ^ knob_cyl).volume()
            clearances["R_EC11_KNOB  (Ø21.2mm free)"] = (round(kv, 4), kv < 1e-4)
        res["clearances"] = clearances
        return res

    res_l = build_hood("L")
    res_r = build_hood("R")
    return res_l, res_r, built_hoods


def generate_b3_lock_hardware_stls(built_hoods: Dict[str, m3d.Manifold] = None) -> List[dict]:
    """
    Generate the 3 tiny companion smooth CSG SLA STLs for the B3 Dual-Lock system (total < 1.5 cm^3):
      1. b3_upper_bolt_body.stl   : True 64-seg Ø5.90 x 32.0mm rifle-bolt carrier + C0.8 conical nose lead-in
                                    + true 48-seg axial Ø3.25 x 22.0mm bore (glue Ø3x20mm 304 steel dowel pin!)
                                    + radial Ø3.70 x 3.2mm blind socket @ x=27.0mm + C0.3 lead-in + Ø2.4mm tip relief
      2. b3_lower_latch_slider.stl: 16.0 x 5.6 x 2.9mm flush bottom slider (C0.5 corners, C0.3 bottom edge bevel,
                                    6 V-grooved thumb grip ribs, true Ø2.25mm hole, dual Ø1.60x1.2mm chamfered pegs)
      3. b3_lower_latch_keeper.stl: 16.0 x 9.6 x 3.0mm inner capture plate (C0.6 corners, true Ø3.70mm brass-insert
                                    hole with C0.3 lead-in, dual Ø1.90x1.45mm chamfered alignment sockets)
    """
    results = []

    # 1. b3_upper_bolt_body.stl (lying horizontally along X: 0..32mm, Y: -2.95..+2.95, Z: 0..5.90, radial socket +Z!)
    r_out = 2.95
    zc = r_out
    bolt_main = cyl_x(0.30, 31.20, 0.0, zc, r_out, r_out, qual=64)
    bolt_tail = cyl_x(0.00, 0.30, 0.0, zc, r_out - 0.30, r_out, qual=64)
    bolt_nose = cyl_x(31.20, 32.00, 0.0, zc, r_out, r_out - 0.80, qual=64)  # C0.8 smooth conical nose!
    bolt_outer = bolt_tail + bolt_main + bolt_nose
    # Axial Ø3.25 x 22.0mm steel-core bore from left end + C0.35 glue lead-in
    pin_bore = cyl_x(-0.50, 22.00, 0.0, zc, 1.625, 1.625, qual=48)
    pin_lead = cyl_x(-0.05, 0.40, 0.0, zc, 2.025, 1.625, qual=48)
    # Radial Ø3.76 x 3.2mm blind socket pointing UP (+Z) at x=27.0 (SLA bleed-compensated!) + C0.3 lead-in + Ø2.4mm tip relief
    ins_sock = m3d.Manifold.cylinder(4.0, 1.88, 1.88, quality=48).translate([27.0, 0.0, 2.70])
    ins_lead = m3d.Manifold.cylinder(0.40, 1.88, 2.28, quality=48).translate([27.0, 0.0, 5.55])
    tip_rel = m3d.Manifold.cylinder(2.0, 1.20, 1.20, quality=32).translate([27.0, 0.0, 1.55])
    bolt_man = bolt_outer - (pin_bore + pin_lead + ins_sock + ins_lead + tip_rel)
    res_bolt = write_manifold_stl(
        bolt_man, DIR_3D / "b3_upper_bolt_body.stl",
        "SPINE-75 V4 Smooth CSG B3 Upper Rifle-Bolt Carrier (Dia5.9x32mm)",
    )

    # Kinematic collision check against both hoods in PARKED (x=126.5) and LOCKED (x=141.0) positions!
    if built_hoods is not None:
        y_bore = FOREHEAD_Y_BOT - (-37.35)
        z_bore = 15.00
        # Orient bolt so radial socket (+Z in bolt STL) points +Y (out rear wall!)
        bolt_horiz = bolt_man.translate([0.0, 0.0, -zc]).rotate([-90.0, 0.0, 0.0])
        bolt_locked22 = bolt_horiz.rotate([-22.0, 0.0, 0.0])
        l_x0 = CASE_X_MIN
        r_x0 = 7.00 * U + SEAM_HALF_GAP
        # Parked: thumbscrew @ x_lay = 126.5 -> bolt x_lay = 99.5 .. 131.5 (recessed 1.6mm inside Left seam!)
        b_park = bolt_locked22.translate([99.5 - l_x0, y_bore, z_bore])
        v_park = (built_hoods["L"] ^ b_park).volume()
        # Locked: thumbscrew @ x_lay = 141.0 -> bolt x_lay = 114.0 .. 146.0 (crosses seam 12.4mm into Right!)
        b_lock_l = bolt_locked22.translate([114.0 - l_x0, y_bore, z_bore])
        b_lock_r = bolt_locked22.translate([114.0 - r_x0, y_bore, z_bore])
        v_lock = (built_hoods["L"] ^ b_lock_l).volume() + (built_hoods["R"] ^ b_lock_r).volume()
        res_bolt["kinematics"] = {
            "parked_22deg_clash_mm3": (round(v_park, 4), v_park < 1e-4),
            "locked_22deg_clash_mm3": (round(v_lock, 4), v_lock < 1e-4),
        }
    results.append(res_bolt)

    # 2. b3_lower_latch_slider.stl (16.0 x 5.6 x 2.9mm + dual chamfered pegs + 6 crisp V-grooves + symmetric tactile detent flexures!)
    s_bot = m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(15.4, 5.0, 0.4)]), 0.05).translate([8.0, 2.8, 0.0])
    s_mid = m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(16.0, 5.6, 0.5)]), 2.60).translate([8.0, 2.8, 0.30])
    slider_body = m3d.Manifold.batch_hull([s_bot, m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(16.0, 5.6, 0.5)]), 0.05).translate([8.0, 2.8, 0.30])]) + s_mid
    # Symmetric 0.35mm rounded detent bumps (6.30mm span across bumps -> clicks cleanly even after +0.15mm CO2 laser kerf on 6.0mm L1 slot!)
    bump_s = m3d.Manifold.cylinder(2.50, 0.60, 0.60, quality=24).translate([4.0, 0.25, 0.35])
    bump_n = m3d.Manifold.cylinder(2.50, 0.60, 0.60, quality=24).translate([4.0, 5.35, 0.35])
    slider_body = slider_body + bump_s + bump_n
    # Two Ø1.60 x 1.20mm alignment pegs on top face (with C0.25 top lead-in bevel!)
    pegs = []
    for px in (3.5, 12.5):
        p_cyl = m3d.Manifold.cylinder(0.95, 0.80, 0.80, quality=32).translate([px, 2.8, 2.90])
        p_tip = m3d.Manifold.cylinder(0.25, 0.80, 0.55, quality=32).translate([px, 2.8, 3.85])
        pegs.append(p_cyl + p_tip)
    slider_body = slider_body + pegs[0] + pegs[1]
    # Center Ø2.25mm through-hole + C0.25 bottom relief + 6 crisp 45-deg V-grooves + dual compliant flexure slots behind detent bumps!
    s_cuts = [
        m3d.Manifold.cylinder(6.0, 1.125, 1.125, quality=36).translate([8.0, 2.8, -1.0]),
        m3d.Manifold.cylinder(0.30, 1.425, 1.125, quality=36).translate([8.0, 2.8, -0.02]),
        # Compliant 0.65 x 4.0mm flexure relief slots 0.85mm behind each detent bump (lets SLA resin click cleanly without binding!)
        m3d.Manifold.cube([4.0, 0.65, 4.0]).translate([2.0, 0.85, -0.5]),
        m3d.Manifold.cube([4.0, 0.65, 4.0]).translate([2.0, 4.10, -0.5]),
    ]
    for rx in (2.0, 3.6, 5.2, 10.8, 12.4, 14.0):
        v_tri = [(rx - 0.45, -0.05), (rx + 0.45, -0.05), (rx, 0.42)]
        s_cuts.append(extrude_xz_along_y(v_tri, 1.75, 2.10))
    slider_man = slider_body - m3d.Manifold.batch_boolean(s_cuts, m3d.OpType.Add)
    results.append(write_manifold_stl(
        slider_man, DIR_3D / "b3_lower_latch_slider.stl",
        "SPINE-75 V4 Smooth CSG B3 Lower 16mm Detent Flush Latch Slider",
    ))

    # 3. b3_lower_latch_keeper.stl (16.0 x 9.6 x 3.0mm inner capture plate + Ø4.4x0.45mm silicone O-ring friction pocket!)
    keeper_body = m3d.Manifold.extrude(m3d.CrossSection([chamfer_rect_poly(16.0, 9.6, 0.6)]), 3.00).translate([8.0, 4.8, 0.0])
    k_cuts = [
        # Center Ø3.76mm brass-insert through-hole (SLA bleed-compensated!) + C0.3 lead-in on top face
        m3d.Manifold.cylinder(5.0, 1.88, 1.88, quality=48).translate([8.0, 4.8, -1.0]),
        m3d.Manifold.cylinder(0.35, 1.88, 2.23, quality=48).translate([8.0, 4.8, 2.68]),
        # Recessed Ø4.40 x 0.45mm friction damping seat on bottom face for 1x OD4x1mm silicone O-ring!
        m3d.Manifold.cylinder(0.55, 2.20, 2.20, quality=48).translate([8.0, 4.8, -0.10]),
    ]
    for px in (3.5, 12.5):
        k_cuts.append(m3d.Manifold.cylinder(2.00, 0.95, 0.95, quality=32).translate([px, 4.8, -0.55]))
        k_cuts.append(m3d.Manifold.cylinder(0.30, 1.25, 0.95, quality=32).translate([px, 4.8, -0.02]))
    keeper_man = keeper_body - m3d.Manifold.batch_boolean(k_cuts, m3d.OpType.Add)
    results.append(write_manifold_stl(
        keeper_man, DIR_3D / "b3_lower_latch_keeper.stl",
        "SPINE-75 V4 Smooth CSG B3 Lower Latch Keeper Plate (16x9.6x3.0mm)",
    ))
    return results


def main():
    acrylic_files = generate_acrylic_layers()
    print("Generated V4 All-3mm Laser-Cut Acrylic DXFs (5 Sheets + B3 Lower Latch Channel):")
    for p in acrylic_files:
        doc = ezdxf.readfile(p)
        print(f"  - {p.relative_to(ROOT)} ({len(doc.modelspace())} entities)")

    foam_p = generate_poron_foam_dxf()
    print(f"\nGenerated 2.0mm Poron Plate Foam DXF:\n  - {foam_p.relative_to(ROOT)} ({len(ezdxf.readfile(foam_p).modelspace())} entities)")

    res_l, res_r, built_hoods = generate_forehead_stls()
    print("\nRegenerated V4 Smooth CSG 30-deg SLA Forehead STLs (Zero Staircase + Industrial Bevels + 22deg Cam-Lock):")
    for r in (res_l, res_r):
        print(f"  - {r['path'].relative_to(ROOT)}: {r['triangles']:,} tris, bbox={r['bbox_mm']} mm, vol={r['volume_cm3']} cm^3, status={r['status']}")
        for k, (val, ok) in r["clearances"].items():
            status = "PASS" if ok else "FAIL"
            print(f"      3D Solid Clash {k}: overlap={val} mm^3 [{status}]")

    b3_parts = generate_b3_lock_hardware_stls(built_hoods)
    print("\nGenerated V4 Smooth CSG B3 Companion Lock Hardware STLs:")
    for r in b3_parts:
        print(f"  - {r['path'].relative_to(ROOT)}: {r['triangles']:,} tris, bbox={r['bbox_mm']} mm, vol={r['volume_cm3']} cm^3, status={r['status']}")
        if "kinematics" in r:
            for k, (val, ok) in r["kinematics"].items():
                print(f"      Kinematic {k}: overlap={val} mm^3 [{'PASS' if ok else 'FAIL'}]")


if __name__ == "__main__":
    main()
