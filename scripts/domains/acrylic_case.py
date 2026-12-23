"""Domain 3 (Acrylic Enclosure): 5-Layer Unified 3.0mm Smoked-Black Acrylic Stackup.

Decoupled from: MCU pad offset (Gate #1), 2U stabilizer (Gate #2), 3D STL engine (manifold3d), PCB, ZMK.
Outputs:
  - hardware/case/acrylic/acrylic_L1_bottom_3mm.dxf
  - hardware/case/acrylic/acrylic_L2A_magnet_mid_3mm.dxf
  - hardware/case/acrylic/acrylic_L2B_pcb_relief_3mm.dxf
  - hardware/case/acrylic/acrylic_L3_upper_mid_3mm.dxf
  - hardware/case/acrylic/acrylic_L5_top_bezel_3mm.dxf
  - hardware/case/acrylic/acrylic_stackup_preview.svg
"""

import math
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import ezdxf
import svgwrite

_SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from spec.layout import (
    U, KEY_GRID_W, KEY_GRID_H,
    CASE_X_MIN, CASE_X_MAX, CASE_Y_MIN, CASE_Y_MAX,
    FOREHEAD_Y_TOP, FOREHEAD_Y_BOT, FOREHEAD_H,
    SEAM_HALF_GAP, M2_HOLE_DIA, OUTER_CHAMFER,
    build_keys, build_forehead_modules, build_mounting_holes, build_magnets,
    get_case_outline, get_pcb_outline, get_seam_polyline,
)
from spec.paths import ROOT, DIR_ACRYLIC

DIR_ACRYLIC.mkdir(parents=True, exist_ok=True)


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

def run():
    acrylic_paths = generate_acrylic_layers()
    print("[Domain 3: Acrylic Case Stackup]")
    for p in acrylic_paths:
        doc = ezdxf.readfile(p)
        print(f"  - {p.relative_to(ROOT)} ({len(doc.modelspace())} entities)")
    print(f"  - {(DIR_ACRYLIC / 'acrylic_stackup_preview.svg').relative_to(ROOT)}")


if __name__ == "__main__":
    run()
