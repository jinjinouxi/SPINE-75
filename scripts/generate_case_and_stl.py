"""
Step 3 Upgraded Mechanical Enclosure Generator for Split75-ChocV2 (FORGE-75):
  - All outer keyboard corners feature C3.0 x 45 deg mecha chamfers matching FORGE-75 brass nameplate!
  - Unified 3.0mm acrylic stackup (eliminates fragile 2mm sheets & guarantees 4.15mm puncture-proof battery bay!):
      * L1 Bottom Plate (3mm x 1):     z = 0.0..3.0mm   (solid floor + Ø3mm reset pinholes + engraved 304065 battery guide)
      * L2 Battery/Magnet Mid (3mmx2): z = 3.0..9.0mm   (6.0mm deep closed O-ring: 1.85mm hotswap sockets + 4.15mm net bay
                                                          for 3.0-3.3mm 304065/305065 LiPo + 0.5mm Poron anti-puncture pad
                                                          + 6x 10.2x3.2mm magnet pockets!)
      * L3/L4 Upper Mid (3mm x 2):     z = 9.0..15.0mm  (encloses 1.6mm PCB + 2.2mm Choc V2 gap + 1.2mm FR4 plate;
                                                          R2.0 anti-crack inner fillet + 0.8mm breakaway shipping tabs!)
      * L5 Top Key Bezel (3mm x 1):    z = 15.0..18.0mm (frames 6-row keycaps, flush-butting 30deg 3D forehead hoods;
                                                          leave off for sleek 15.0mm floating low-profile look!)
  - Watertight Manifold 3D-Printed 30-deg SLA Forehead Hoods (hardware/case/3d_print/) with matching C3.0 outer chamfers!
"""

import math
import struct
from pathlib import Path
from typing import List, Tuple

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
    # Place tabs evenly spaced along the interior cut line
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
# 1. Upgraded All-3mm Laser-Cut Acrylic Stackup DXFs (C3.0 Chamfer + Shipping Tabs!)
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

    # Remove deprecated files if they still exist
    for old_name in ("acrylic_L3_upper_mid_2mm.dxf", "acrylic_L4_top_bezel_3mm.dxf", "acrylic_L2_lower_mid_3mm.dxf"):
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

    # --- Layer 2 (CUT 2 SETS OF 3mm -> 6.0mm Deep!): Battery Bay + 6x 10.2x3.2mm Magnet Pockets ---
    #     6.0mm total cavity - 1.85mm CPG135001S30 hotswap socket protrusion = 4.15mm net clearance!
    #     Fits 0.5mm anti-puncture Poron/barley pad + 3.0-3.3mm 304065 (780mAh) or 305065 (1000mAh) safely!
    doc2 = ezdxf.new("R2010"); doc2.units = ezdxf.units.MM; msp2 = doc2.modelspace()
    doc2.layers.add("CUT_OUTLINE", color=7)
    doc2.layers.add("CUT_CAVITY", color=5)
    doc2.layers.add("CUT_MAGNET_POCKETS", color=1)
    doc2.layers.add("CUT_HOLES", color=3)
    for side in ("L", "R"):
        add_poly(msp2, get_case_outline(side, OUTER_CHAMFER), "CUT_OUTLINE")
        cav = get_inner_cavity_poly(side, wall_outer=7.5, wall_seam=5.2, y_top_in=CASE_Y_MIN + 6.0, y_bot_in=CASE_Y_MAX - 7.5)
        add_poly(msp2, cav, "CUT_CAVITY")
    for mg in mags:
        hw, hh = (mg.w + 0.2) / 2.0, (mg.h + 0.2) / 2.0
        add_poly(msp2, rect_pts(mg.cx - hw, mg.cy - hh, mg.cx + hw, mg.cy + hh), "CUT_MAGNET_POCKETS")
    for h in holes:
        if h.purpose == "case_m2":
            msp2.add_circle((round(h.cx, 4), round(-h.cy, 4)), radius=M2_HOLE_DIA / 2.0, dxfattribs={"layer": "CUT_HOLES"})
    p2 = DIR_ACRYLIC / "acrylic_L2_lower_mid_3mm_x2.dxf"; doc2.saveas(p2)

    # --- Layer 3 & 4 (CUT 2 SETS OF 3mm!): Upper Mid Frame + Switch Spacer ---
    #     Features:
    #       1. Upgraded to rigid 3.0mm (cut qty=2 -> total 6.0mm supporting 1.2mm FR4 plate flush at z=12.0mm!)
    #       2. C3.0 outer mecha chamfers + R2.0 inner stress-relief corner fillet (anti-crack!)
    #       3. Full rectangular shipping carrier kept attached via 0.8mm breakaway micro-tabs so Taobao express
    #          ships it as a solid unbreakable rectangle; user snaps off center scrap cleanly by hand!
    doc3 = ezdxf.new("R2010"); doc3.units = ezdxf.units.MM; msp3 = doc3.modelspace()
    doc3.layers.add("CUT_OUTLINE", color=7)
    doc3.layers.add("CUT_INNER_TABS", color=5)   # Cut line with 0.8mm breakaway shipping tabs!
    doc3.layers.add("CUT_HOLES", color=3)
    c = OUTER_CHAMFER
    r_in = 2.0  # Inner corner stress-relief radius!

    # Left L3/L4 (ships inside solid outer bounding contour, broken away cleanly at 0.8mm micro-tabs)
    lx_in, ly_in = -2.3, 115.6
    l_seam_bot = 7.25 * U - SEAM_HALF_GAP
    # Outer shipping perimeter (keeps full Left case outline intact during shipping!)
    add_poly(msp3, get_case_outline("L", c), "CUT_OUTLINE")
    # Inner separation cut with 0.8mm tabs (vertical side: 2 tabs; bottom side: 2 tabs) + smooth R2.0 inner fillet!
    add_segmented_cut_with_tabs(msp3, (lx_in, CASE_Y_MIN), (lx_in, ly_in - r_in), n_tabs=2, tab_w=0.8, layer="CUT_INNER_TABS")
    add_poly(msp3, arc_pts(lx_in + r_in, ly_in - r_in, r_in, 180.0, 90.0, 8), "CUT_INNER_TABS", close=False)
    add_segmented_cut_with_tabs(msp3, (lx_in + r_in, ly_in), (l_seam_bot, ly_in), n_tabs=2, tab_w=0.8, layer="CUT_INNER_TABS")

    # Right L3/L4
    rx_in, ry_in = 307.1, 115.6
    r_seam_bot = 7.25 * U + SEAM_HALF_GAP
    add_poly(msp3, get_case_outline("R", c), "CUT_OUTLINE")
    add_segmented_cut_with_tabs(msp3, (rx_in, CASE_Y_MIN), (rx_in, ry_in - r_in), n_tabs=2, tab_w=0.8, layer="CUT_INNER_TABS")
    add_poly(msp3, arc_pts(rx_in - r_in, ry_in - r_in, r_in, 0.0, 90.0, 8), "CUT_INNER_TABS", close=False)
    add_segmented_cut_with_tabs(msp3, (rx_in - r_in, ry_in), (r_seam_bot, ry_in), n_tabs=2, tab_w=0.8, layer="CUT_INNER_TABS")

    for h in holes:
        if h.purpose == "case_m2" and (h.cx < -2.5 or h.cx > 307.3 or h.cy > 116.0):
            msp3.add_circle((round(h.cx, 4), round(-h.cy, 4)), radius=M2_HOLE_DIA / 2.0, dxfattribs={"layer": "CUT_HOLES"})
    p3 = DIR_ACRYLIC / "acrylic_L3_L4_upper_mid_3mm_x2.dxf"; doc3.saveas(p3)

    # --- Layer 5: 3mm Top Key-Area Bezel (C3.0 outer chamfers + R2.0 inner fillet + 0.8mm shipping tabs!) ---
    doc5 = ezdxf.new("R2010"); doc5.units = ezdxf.units.MM; msp5 = doc5.modelspace()
    doc5.layers.add("CUT_OUTLINE", color=7)
    doc5.layers.add("CUT_INNER_TABS", color=5)
    doc5.layers.add("CUT_HOLES", color=3)

    # Left L5 full plate shipping outline (y = -2.5 .. 121.8) + tabbed inner cutout
    l5_outer = [(CASE_X_MIN, FOREHEAD_Y_BOT), (7.00 * U - SEAM_HALF_GAP, FOREHEAD_Y_BOT)] + \
               get_seam_polyline(-SEAM_HALF_GAP)[1:] + \
               [(CASE_X_MIN + c, CASE_Y_MAX), (CASE_X_MIN, CASE_Y_MAX - c)]
    add_poly(msp5, l5_outer, "CUT_OUTLINE")
    l5_xin, l5_yin = -0.4, KEY_GRID_H + 0.4
    add_segmented_cut_with_tabs(msp5, (l5_xin, FOREHEAD_Y_BOT), (l5_xin, l5_yin - r_in), n_tabs=2, tab_w=0.8, layer="CUT_INNER_TABS")
    add_poly(msp5, arc_pts(l5_xin + r_in, l5_yin - r_in, r_in, 180.0, 90.0, 8), "CUT_INNER_TABS", close=False)
    add_segmented_cut_with_tabs(msp5, (l5_xin + r_in, l5_yin), (l_seam_bot, l5_yin), n_tabs=2, tab_w=0.8, layer="CUT_INNER_TABS")

    # Right L5
    r5_outer = [(7.00 * U + SEAM_HALF_GAP, FOREHEAD_Y_BOT)] + \
               get_seam_polyline(+SEAM_HALF_GAP)[1:] + \
               [(CASE_X_MAX - c, CASE_Y_MAX), (CASE_X_MAX, CASE_Y_MAX - c), (CASE_X_MAX, FOREHEAD_Y_BOT)]
    add_poly(msp5, r5_outer, "CUT_OUTLINE")
    r5_xin, r5_yin = KEY_GRID_W + 0.4, KEY_GRID_H + 0.4
    add_segmented_cut_with_tabs(msp5, (r5_xin, FOREHEAD_Y_BOT), (r5_xin, r5_yin - r_in), n_tabs=2, tab_w=0.8, layer="CUT_INNER_TABS")
    add_poly(msp5, arc_pts(r5_xin - r_in, r5_yin - r_in, r_in, 0.0, 90.0, 8), "CUT_INNER_TABS", close=False)
    add_segmented_cut_with_tabs(msp5, (r5_xin - r_in, r5_yin), (r_seam_bot, r5_yin), n_tabs=2, tab_w=0.8, layer="CUT_INNER_TABS")

    for h in holes:
        if h.purpose == "case_m2" and h.cy >= FOREHEAD_Y_BOT + 1.0:
            msp5.add_circle((round(h.cx, 4), round(-h.cy, 4)), radius=M2_HOLE_DIA / 2.0, dxfattribs={"layer": "CUT_HOLES"})
    p5 = DIR_ACRYLIC / "acrylic_L5_top_bezel_3mm.dxf"; doc5.saveas(p5)

    render_acrylic_preview_svg([p1, p2, p3, p5])
    return [p1, p2, p3, p5]


def generate_poron_foam_dxf() -> Path:
    """
    Generate 2.0mm Poron / IXPE Switch Plate Foam DXF (sits cleanly between 1.2mm FR4 Plate
    and 1.6mm PCB inside the exact 2.20mm Choc V2 gap, eliminating acrylic hollow sound!).
    Outer boundary matches PCB key-area footprint (inset inside acrylic L3/L4 frame, clear of M2 standoffs).
    """
    keys = build_keys()
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    msp = doc.modelspace()
    doc.layers.add("FOAM_OUTLINE", color=7)
    doc.layers.add("SWITCH_CUTOUTS", color=1)
    doc.layers.add("STAB_CUTOUTS", color=6)

    for side in ("L", "R"):
        # Trim PCB outline vertically to key area only (y from -1.0mm to 115.0mm)
        pcb_pts = get_pcb_outline(side)
        foam_pts = [(x, max(-1.0, min(115.0, y))) for (x, y) in pcb_pts]
        add_poly(msp, foam_pts, "FOAM_OUTLINE")

    for k in keys:
        if k.stab:
            for poly in stabilized_2u_plate_cutout_polys(k.cx, k.cy):
                add_poly(msp, poly, "STAB_CUTOUTS")
        else:
            # 14.0 x 14.0 mm easy drop-in switch clearance for 2.0mm Poron foam (clean square, no dogbones needed in foam)
            add_poly(msp, switch_rect_pts(k.cx, k.cy, size=14.0, corner_relief=0.0), "SWITCH_CUTOUTS")

    out_path = ROOT / "hardware" / "case" / "foam_poron_2mm.dxf"
    doc.saveas(out_path)
    return out_path


def render_acrylic_preview_svg(dxf_paths: List[Path]):
    dwg = svgwrite.Drawing(
        str(DIR_ACRYLIC / "acrylic_stackup_preview.svg"),
        size=("1100px", "645px"), viewBox="0 0 1100 645"
    )
    dwg.add(dwg.rect((0, 0), (1100, 645), fill="#0f172a"))
    dwg.add(dwg.text(
        "FORGE-75 升级版全 3mm 亚克力堆叠总览（C3.0 机甲外斜切 + R2 内防裂圆角 + 0.8mm 快递防断微连筋）",
        insert=(30, 32), fill="#f8fafc", font_size="15.5px", font_weight="bold", font_family="Segoe UI, Microsoft YaHei, sans-serif"
    ))
    titles = [
        "L1 底板 (3mm × 1) — C3.0斜切 + 复位针孔 + 304065电池贴位框",
        "L2 电池/磁铁下中框 (3mm × 2层=6mm!) — 4.15mm防穿刺净空 + 6磁铁槽",
        "L3/L4 上中框 (3mm × 2层) — 带0.8mm防断微连筋(到货手掰去芯)",
        "L5 上盖键区边框 (3mm × 1) — 带0.8mm防断微连筋(平接30°额头)",
    ]
    colors = {
        "CUT_OUTLINE": "#38bdf8", "CUT_CAVITY": "#a78bfa", "CUT_INNER_TABS": "#f472b6",
        "CUT_MAGNET_POCKETS": "#ef4444", "CUT_HOLES": "#facc15", "ENGRAVE_FEET": "#22c55e",
        "ENGRAVE_BATT": "#fb923c",
    }
    positions = [(30, 65), (565, 65), (30, 358), (565, 358)]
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
# 2. Watertight Manifold 3D-Printed 30-deg SLA Forehead Hoods (with C3.0 outer chamfers!)
# ==============================================================================
def build_watertight_heightfield_stl(
    xs: np.ndarray, ys: np.ndarray, solid: np.ndarray,
    z_bot: np.ndarray, z_top: np.ndarray, out_path: Path, header_text: str,
) -> dict:
    dx = float(xs[1] - xs[0])
    dy = float(ys[1] - ys[0])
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
    }


def generate_forehead_stls():
    """
    30-degree SLA Forehead Hoods resting atop L4 (z=0 corresponds to z=12.0mm plate seat;
    front lip matches L5 3mm top bezel at +4.2mm -> starts at 6.5mm for sleek step-up, rises 30deg to 25.0mm!).
    Outer rear corners carry matching C3.0 x 45 deg mecha chamfer!
    """
    step = 0.40
    fh_depth = abs(CASE_Y_MIN - FOREHEAD_Y_BOT)  # 40.0 mm
    wall_t = 2.8
    tan30 = math.tan(math.radians(30.0))

    mods = {m.mod_id: m for m in build_forehead_modules()}
    holes = build_mounting_holes()

    def build_hood(side: str) -> dict:
        # Left hood extends +1.4mm at the 2 interlocking registration lugs into Right hood's matching recessed pockets!
        # Pin #1 (y_stl=11mm): Left lug z=4.0..8.0 locks under Right overhang roof (prevents upward slip + Y lock)
        # Pin #2 (y_stl=28mm): Left lug z=12.0..16.0 rests atop Right floor shelf (prevents downward slip + Y lock)
        lug_ext = 1.4
        if side == "L":
            x_body_min, x_body_max = CASE_X_MIN, 7.00 * U - SEAM_HALF_GAP
            x_min, x_max = x_body_min, x_body_max + lug_ext
        else:
            x_body_min, x_body_max = 7.00 * U + SEAM_HALF_GAP, CASE_X_MAX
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
            # Mask out the +1.4mm seam extension strip everywhere EXCEPT the 2 male alignment lugs!
            in_ext = XX > x_body_max
            lug1 = in_ext & (np.abs(YY - 11.0) <= 1.5)
            lug2 = in_ext & (np.abs(YY - 28.0) <= 1.5)
            solid &= (~in_ext) | lug1 | lug2
            solid &= ((XX - x_body_min) + (fh_depth - YY) >= OUTER_CHAMFER)
        else:
            solid &= ((x_body_max - XX) + (fh_depth - YY) >= OUTER_CHAMFER)

        z_top = np.clip(6.5 + (YY - 2.0) * tan30, 6.5, 25.0)
        in_cavity = (
            (XX > x_body_min + wall_t) & (XX < x_body_max - wall_t) &
            (YY > wall_t) & (YY < fh_depth - wall_t)
        )
        z_bot = np.where(in_cavity, np.maximum(0.0, z_top - 3.2), 0.0)

        # Apply exact Z heights for the 2 interlocking registration lugs (Left) & matching pockets (Right)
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
            # Socket 1: open below z=8.3 so Left Lug 1 (4.0..8.0) slides neatly underneath!
            z_bot = np.where(sock1, np.maximum(z_bot, 8.3), z_bot)
            # Socket 2: open above z=11.7 so Left Lug 2 (12.0..16.0) rests squarely on top!
            z_top = np.where(sock2, np.minimum(z_top, 11.7), z_top)

        for h in holes:
            if h.side == side and h.cy < FOREHEAD_Y_BOT:
                dist = np.hypot(XX - h.cx, Y_LAY - h.cy)
                z_bot = np.where(dist <= 3.2, 0.0, z_bot)
                solid &= (dist >= 1.6)

        mcu = mods[f"{side}_MCU"]
        pwr = mods[f"{side}_PWR_SW"]
        # Rear wall access arches: widened to 14.5x9.5mm for chunky aluminum USB-C plug boots
        # and 11.0x8.0mm for slide power switch finger clearance!
        z_bot = np.where((np.abs(XX - mcu.cx) <= 7.25) & (YY >= fh_depth - 4.0), np.maximum(z_bot, 9.5), z_bot)
        z_bot = np.where((np.abs(XX - pwr.cx) <= 5.50) & (YY >= fh_depth - 4.0), np.maximum(z_bot, 8.0), z_bot)

        if side == "L":
            rs = mods["L_ROLLER_SLOT"]
            solid &= ~((np.abs(XX - rs.cx) <= 5.25) & (np.abs(Y_LAY - rs.cy) <= 12.5))
            oled = mods["L_OLED"]
            oled_win = (np.abs(XX - oled.cx) <= 15.2) & (np.abs(Y_LAY - oled.cy) <= 7.8)
            solid &= ~oled_win
            oled_seat = (np.abs(XX - oled.cx) <= 18.0) & (np.abs(Y_LAY - oled.cy) <= 15.0) & (~oled_win)
            z_bot = np.where(oled_seat, np.maximum(z_bot, z_top - 2.0), z_bot)
            return build_watertight_heightfield_stl(
                xs - x_min, ys, solid, z_bot, z_top,
                DIR_3D / "forehead_left_30deg.stl",
                "FORGE-75 Left 30deg SLA Forehead Hood C3.0 Chamfer"
            )
        else:
            ec11 = mods["R_EC11"]
            solid &= (np.hypot(XX - ec11.cx, Y_LAY - ec11.cy) >= 11.0)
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
            return build_watertight_heightfield_stl(
                xs - x_min, ys, solid, z_bot, z_top,
                DIR_3D / "forehead_right_30deg.stl",
                "FORGE-75 Right 30deg SLA Forehead Hood C3.0 Chamfer"
            )

    return build_hood("L"), build_hood("R")


def main():
    acrylic_files = generate_acrylic_layers()
    print("Generated Upgraded All-3mm Laser-Cut Acrylic DXFs (C3.0 Chamfer + R2 Fillet + 0.8mm Shipping Tabs):")
    for p in acrylic_files:
        doc = ezdxf.readfile(p)
        print(f"  - {p.relative_to(ROOT)} ({len(doc.modelspace())} entities)")

    foam_p = generate_poron_foam_dxf()
    print(f"\nGenerated 2.0mm Poron Plate Foam DXF:\n  - {foam_p.relative_to(ROOT)} ({len(ezdxf.readfile(foam_p).modelspace())} entities)")

    res_l, res_r = generate_forehead_stls()
    print("\nRegenerated Matching C3.0-Chamfered 30-deg SLA Forehead STLs:")
    for r in (res_l, res_r):
        print(f"  - {r['path'].relative_to(ROOT)}: {r['triangles']:,} tris, bbox={r['bbox_mm']} mm, vol={r['volume_cm3']} cm^3")


if __name__ == "__main__":
    main()
