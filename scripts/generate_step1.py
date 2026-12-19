"""
Step 1 Generator for Split75-ChocV2:
  1. Emits Ergogen v4 config (ergogen/config.yaml) from single source of truth.
  2. Emits precision DXFs:
       - hardware/case/pcb_left_outline.dxf
       - hardware/case/pcb_right_outline.dxf
       - hardware/case/plate_left_1.2mm.dxf
       - hardware/case/plate_right_1.2mm.dxf
       - hardware/case/merged_check.dxf
  3. Emits high-resolution engineering blueprint SVG:
       - hardware/case/step1_layout_preview.svg
  4. Emits docs/coordinates.json & docs/coordinates_summary.md.
  5. Runs automated geometric collision & clearance audit.
"""

import json
import math
import os
from pathlib import Path
from typing import List, Tuple

import ezdxf
import svgwrite

from layout_spec import (
    U, TOTAL_WIDTH_U, KEY_GRID_W, KEY_GRID_H,
    CASE_X_MIN, CASE_X_MAX, CASE_Y_MIN, CASE_Y_MAX,
    FOREHEAD_Y_TOP, FOREHEAD_Y_BOT, FOREHEAD_H,
    SEAM_HALF_GAP, SWITCH_CUTOUT,
    STAB_2U_OFFSET_X, STAB_HOUSING_W, STAB_TOP_EXT, STAB_BOT_EXT,
    M2_HOLE_DIA, M2_STANDOFF_OD,
    KeyDef, ModuleBox, HoleDef, MagnetDef,
    build_keys, build_forehead_modules, build_mounting_holes, build_magnets,
    get_case_outline, get_pcb_outline, get_plate_outline,
    export_summary_dict,
)

ROOT = Path(__file__).resolve().parent.parent
DIR_ERGOGEN = ROOT / "ergogen"
DIR_CASE = ROOT / "hardware" / "case"
DIR_DOCS = ROOT / "docs"


# ==============================================================================
# 1. Unified 2U Switch + MX Plate-Mount Stabilizer Cutout (South-wire)
# ==============================================================================
def switch_rect_pts(cx: float, cy: float, size: float = SWITCH_CUTOUT, corner_relief: float = 0.35) -> List[Tuple[float, float]]:
    """
    14.00 x 14.00 mm Choc V2 switch cutout with tiny 0.35mm CNC corner dogbone reliefs
    so JLCPCB's Ø1.0mm FR4 router bit leaves zero rounded corner interference on 13.95mm switch housings.
    """
    h = size / 2.0
    if corner_relief <= 0.0:
        return [
            (cx - h, cy - h),
            (cx + h, cy - h),
            (cx + h, cy + h),
            (cx - h, cy + h),
        ]
    r = corner_relief
    # Subtle outward micro-dogbone notches along X at the 4 corners (leaves full snap-fit ledges on N/S clips!)
    return [
        (cx - h - r, cy - h),
        (cx + h + r, cy - h),
        (cx + h + r, cy - h + r),
        (cx + h,     cy - h + r),
        (cx + h,     cy + h - r),
        (cx + h + r, cy + h - r),
        (cx + h + r, cy + h),
        (cx - h - r, cy + h),
        (cx - h - r, cy + h - r),
        (cx - h,     cy + h - r),
        (cx - h,     cy - h + r),
        (cx - h - r, cy - h + r),
    ]


def stabilized_2u_plate_cutout_polys(cx: float, cy: float) -> List[List[Tuple[float, float]]]:
    """
    Returns clean closed polygon(s) for a 1.2mm FR4 plate cutout of a 2U MX plate-mount
    low-profile stabilizer (straight-line ±11.938mm, wire on South/+Y side to clear
    north-facing SK6812 MINI-E LED).
    Notice:
      - Switch square: x in [-6.95, +6.95], y in [-6.95, +6.95]
      - Left/Right stab pockets: x in [±11.938 - 3.375, ±11.938 + 3.375] = [±8.563, ±15.313]
      - Gap between switch edge (6.95) and stab inner edge (8.563) = 1.613 mm solid bridge!
      - South wire channel connects switch pocket & stab pockets along y in [+4.2, +7.0]
        so the stabilizer wire passes cleanly with zero interference.
    We emit a single unified closed polygon (standard Swillkb/ai03 plate-mount style) so
    CNC milling on 1.2mm FR4 produces one clean connected opening!
    """
    sw = SWITCH_CUTOUT / 2.0         # 6.95 mm
    sx_in = STAB_2U_OFFSET_X - STAB_HOUSING_W / 2.0   # 8.563 mm
    sx_out = STAB_2U_OFFSET_X + STAB_HOUSING_W / 2.0  # 15.313 mm
    y_st_n = -STAB_TOP_EXT           # -6.75 mm (North)
    y_st_s = +STAB_BOT_EXT           # +7.25 mm (South, wire side)
    y_wire_n = +4.20                 # South wire bridge top
    y_wire_s = +7.00                 # South wire bridge bottom

    # Single unified closed polygon traversing clockwise in layout coords (+X right, +Y down)
    pts = [
        # Start top-left of Left Stabilizer
        (cx - sx_out, cy + y_st_n),
        (cx - sx_in,  cy + y_st_n),
        # Down inner edge of Left Stabilizer to wire channel
        (cx - sx_in,  cy + y_wire_n),
        # Right across bridge to Left edge of Switch cutout
        (cx - sw,     cy + y_wire_n),
        # Up Left edge of Switch cutout
        (cx - sw,     cy - sw),
        # Across North edge of Switch cutout
        (cx + sw,     cy - sw),
        # Down Right edge of Switch cutout to wire channel
        (cx + sw,     cy + y_wire_n),
        # Right across bridge to inner edge of Right Stabilizer
        (cx + sx_in,  cy + y_wire_n),
        # Up inner edge of Right Stabilizer
        (cx + sx_in,  cy + y_st_n),
        # Across North edge of Right Stabilizer
        (cx + sx_out, cy + y_st_n),
        # Down outer edge of Right Stabilizer
        (cx + sx_out, cy + y_st_s),
        # Across South edge of Right Stabilizer
        (cx + sx_in,  cy + y_st_s),
        # Slight step to South wire channel
        (cx + sx_in,  cy + y_wire_s),
        # Across South edge of Switch & Left wire channel
        (cx - sx_in,  cy + y_wire_s),
        # Step to South edge of Left Stabilizer
        (cx - sx_in,  cy + y_st_s),
        # Across South edge of Left Stabilizer
        (cx - sx_out, cy + y_st_s),
    ]
    return [pts]


# ==============================================================================
# 2. Ergogen v4 YAML Generator
# ==============================================================================
def generate_ergogen_yaml(keys: List[KeyDef]) -> Path:
    """
    Generate a clean, valid Ergogen v4 config.yaml encoding all 86 exact keys
    plus interlocking left/right PCB & case outlines so Ergogen can build base
    KiCad/DXF assets cleanly.
    """
    lines = [
        "# Auto-generated by scripts/generate_step1.py from scripts/layout_spec.py",
        "# Split75-ChocV2: 16U True Split Low-Profile Keyboard (Left 37 + Right 49 = 86 keys)",
        "units:",
        f"  u: {U}",
        f"  cutout: {SWITCH_CUTOUT}",
        "",
        "points:",
        "  zones:",
    ]

    # Emit each key as a precise 1-point zone (guarantees 0.000mm drift on row-staggered ANSI 75%)
    for k in keys:
        x_erg = round(k.cx, 4)
        y_erg = round(-k.cy, 4)  # Ergogen uses +Y up
        safe_name = k.key_id.lower()
        lines.extend([
            f"    {safe_name}:",
            f"      anchor:",
            f"        shift: [{x_erg}, {y_erg}]",
            f"      key:",
            f"        width: {round(k.w_u * U - 1.0, 3)}",
            f"        height: {round(U - 1.0, 3)}",
            f"        tags: [{k.side.lower()}_key, row_{k.row}{', stab' if k.stab else ''}]",
        ])

    lines.extend([
        "",
        "outlines:",
        "  pcb_left:",
        "    - what: polygon",
        "      points:",
    ])
    for px, py in get_pcb_outline("L"):
        lines.append(f"        - shift: [{round(px, 4)}, {round(-py, 4)}]")

    lines.extend([
        "  pcb_right:",
        "    - what: polygon",
        "      points:",
    ])
    for px, py in get_pcb_outline("R"):
        lines.append(f"        - shift: [{round(px, 4)}, {round(-py, 4)}]")

    lines.extend([
        "  case_left:",
        "    - what: polygon",
        "      points:",
    ])
    for px, py in get_case_outline("L"):
        lines.append(f"        - shift: [{round(px, 4)}, {round(-py, 4)}]")

    lines.extend([
        "  case_right:",
        "    - what: polygon",
        "      points:",
    ])
    for px, py in get_case_outline("R"):
        lines.append(f"        - shift: [{round(px, 4)}, {round(-py, 4)}]")

    lines.extend([
        "  keys_preview:",
        "    - what: rectangle",
        "      where: true",
        "      size: [u - 1.0, u - 1.0]",
        "  combo_preview:",
        "    - name: case_left",
        "    - operation: stack",
        "      name: case_right",
        "    - operation: stack",
        "      name: pcb_left",
        "    - operation: stack",
        "      name: pcb_right",
        "    - operation: stack",
        "      name: keys_preview",
        "",
    ])

    out_path = DIR_ERGOGEN / "config.yaml"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


# ==============================================================================
# 3. Precision DXF Exporters (Cartesian +Y Up)
# ==============================================================================
def to_dxf_pts(pts: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    return [(round(x, 4), round(-y, 4)) for x, y in pts]


def add_closed_poly(msp, pts: List[Tuple[float, float]], layer: str):
    msp.add_lwpolyline(to_dxf_pts(pts), close=True, dxfattribs={"layer": layer})


def export_pcb_dxf(side: str, mods: List[ModuleBox], holes: List[HoleDef]) -> Path:
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    msp = doc.modelspace()
    doc.layers.add("EDGE_CUTS", color=7)
    doc.layers.add("MOUNT_HOLES", color=3)
    doc.layers.add("KEEPOUT_REF", color=4)

    add_closed_poly(msp, get_pcb_outline(side), "EDGE_CUTS")

    # Left PCB includes the mouse scroll wheel plunge through-slot!
    for m in mods:
        if m.side == side and m.kind == "roller_slot":
            hw, hh = m.w / 2.0, m.h / 2.0
            slot = [(m.cx - hw, m.cy - hh), (m.cx + hw, m.cy - hh),
                    (m.cx + hw, m.cy + hh), (m.cx - hw, m.cy + hh)]
            add_closed_poly(msp, slot, "EDGE_CUTS")

    # Add PCB-intersecting forehead M2 holes (hood + top forehead anchors)
    pcb_poly = get_pcb_outline(side)
    pxs = [p[0] for p in pcb_poly]
    pys = [p[1] for p in pcb_poly]
    for h in holes:
        if h.side == side and (min(pxs) + 1.0 <= h.cx <= max(pxs) - 1.0) and (min(pys) + 1.0 <= h.cy <= max(pys) - 1.0):
            msp.add_circle((round(h.cx, 4), round(-h.cy, 4)), radius=h.dia / 2.0, dxfattribs={"layer": "MOUNT_HOLES"})

    # Reference boxes for forehead modules (non-cut reference layer)
    for m in mods:
        if m.side == side and m.kind != "battery":
            hw, hh = m.w / 2.0, m.h / 2.0
            box = [(m.cx - hw, m.cy - hh), (m.cx + hw, m.cy - hh),
                   (m.cx + hw, m.cy + hh), (m.cx - hw, m.cy + hh)]
            add_closed_poly(msp, box, "KEEPOUT_REF")
            if m.radius > 0:
                msp.add_circle((round(m.cx, 4), round(-m.cy, 4)), radius=m.radius, dxfattribs={"layer": "KEEPOUT_REF"})

    out_path = DIR_CASE / f"pcb_{'left' if side == 'L' else 'right'}_outline.dxf"
    doc.saveas(out_path)
    return out_path


def export_plate_dxf(side: str, keys: List[KeyDef], holes: List[HoleDef]) -> Path:
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    msp = doc.modelspace()
    doc.layers.add("OUTLINE", color=7)
    doc.layers.add("SWITCH_CUTOUTS", color=1)
    doc.layers.add("STAB_CUTOUTS", color=6)
    doc.layers.add("MOUNT_HOLES", color=3)

    plate_poly = get_plate_outline(side)
    add_closed_poly(msp, plate_poly, "OUTLINE")

    for k in keys:
        if k.side != side:
            continue
        if k.stab:
            for poly in stabilized_2u_plate_cutout_polys(k.cx, k.cy):
                add_closed_poly(msp, poly, "STAB_CUTOUTS")
        else:
            add_closed_poly(msp, switch_rect_pts(k.cx, k.cy), "SWITCH_CUTOUTS")

    # Include all case M2 holes that fall inside the plate Y range (y >= FOREHEAD_Y_BOT)
    for h in holes:
        if h.side == side and h.cy >= FOREHEAD_Y_BOT + 1.0:
            msp.add_circle((round(h.cx, 4), round(-h.cy, 4)), radius=h.dia / 2.0, dxfattribs={"layer": "MOUNT_HOLES"})

    out_path = DIR_CASE / f"plate_{'left' if side == 'L' else 'right'}_1.2mm.dxf"
    doc.saveas(out_path)
    return out_path


def export_merged_check_dxf(
    keys: List[KeyDef], mods: List[ModuleBox], holes: List[HoleDef], mags: List[MagnetDef]
) -> Path:
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    msp = doc.modelspace()
    layers = {
        "CASE_LEFT": 5, "CASE_RIGHT": 4,
        "PCB_LEFT": 3, "PCB_RIGHT": 2,
        "PLATE_CUTOUTS": 7, "KEYCAPS_REF": 8,
        "MODULES": 6, "MAGNETS": 1, "MOUNT_HOLES": 3, "BATTERIES": 40
    }
    for lname, col in layers.items():
        doc.layers.add(lname, color=col)

    add_closed_poly(msp, get_case_outline("L"), "CASE_LEFT")
    add_closed_poly(msp, get_case_outline("R"), "CASE_RIGHT")
    add_closed_poly(msp, get_pcb_outline("L"), "PCB_LEFT")
    add_closed_poly(msp, get_pcb_outline("R"), "PCB_RIGHT")

    for k in keys:
        # Keycap outline (1.0mm inter-cap gap)
        kc_w = k.w_u * U - 1.0
        kc_h = U - 1.0
        kc = [(k.cx - kc_w / 2, k.cy - kc_h / 2), (k.cx + kc_w / 2, k.cy - kc_h / 2),
              (k.cx + kc_w / 2, k.cy + kc_h / 2), (k.cx - kc_w / 2, k.cy + kc_h / 2)]
        add_closed_poly(msp, kc, "KEYCAPS_REF")
        if k.stab:
            for poly in stabilized_2u_plate_cutout_polys(k.cx, k.cy):
                add_closed_poly(msp, poly, "PLATE_CUTOUTS")
        else:
            add_closed_poly(msp, switch_rect_pts(k.cx, k.cy), "PLATE_CUTOUTS")

    for m in mods:
        hw, hh = m.w / 2.0, m.h / 2.0
        box = [(m.cx - hw, m.cy - hh), (m.cx + hw, m.cy - hh),
               (m.cx + hw, m.cy + hh), (m.cx - hw, m.cy + hh)]
        layer = "BATTERIES" if m.kind == "battery" else "MODULES"
        add_closed_poly(msp, box, layer)
        if m.radius > 0:
            msp.add_circle((round(m.cx, 4), round(-m.cy, 4)), radius=m.radius, dxfattribs={"layer": layer})

    for mg in mags:
        hw, hh = mg.w / 2.0, mg.h / 2.0
        box = [(mg.cx - hw, mg.cy - hh), (mg.cx + hw, mg.cy - hh),
               (mg.cx + hw, mg.cy + hh), (mg.cx - hw, mg.cy + hh)]
        add_closed_poly(msp, box, "MAGNETS")

    for h in holes:
        msp.add_circle((round(h.cx, 4), round(-h.cy, 4)), radius=h.dia / 2.0, dxfattribs={"layer": "MOUNT_HOLES"})

    out_path = DIR_CASE / "merged_check.dxf"
    doc.saveas(out_path)
    return out_path


# ==============================================================================
# 4. High-Resolution Engineering Blueprint SVG
# ==============================================================================
def export_blueprint_svg(
    keys: List[KeyDef], mods: List[ModuleBox], holes: List[HoleDef], mags: List[MagnetDef]
) -> Path:
    scale = 3.2  # px per mm -> 320mm = 1024px wide (ultra-crisp)
    margin_x = 60
    top_view_y = 90
    case_h_px = (CASE_Y_MAX - CASE_Y_MIN) * scale
    split_view_y = top_view_y + case_h_px + 105
    svg_w = 1220
    svg_h = int(split_view_y + case_h_px + 90)

    dwg = svgwrite.Drawing(
        str(DIR_CASE / "step1_layout_preview.svg"),
        size=(f"{svg_w}px", f"{svg_h}px"),
        viewBox=f"0 0 {svg_w} {svg_h}",
    )

    # Dark blueprint background
    dwg.add(dwg.rect((0, 0), (svg_w, svg_h), fill="#0f172a"))

    # Title header
    dwg.add(dwg.text(
        "Split75-ChocV2 — Step 1 精准 16U 真分体坐标与拼合核对工程图 (1:1 比例)",
        insert=(margin_x, 38), fill="#f8fafc", font_size="20px", font_weight="bold", font_family="Segoe UI, Microsoft YaHei, sans-serif"
    ))
    dwg.add(dwg.text(
        f"总宽 {(CASE_X_MAX - CASE_X_MIN):.2f}mm (16.00U 键区 = {KEY_GRID_W:.2f}mm) × 总深 {(CASE_Y_MAX - CASE_Y_MIN):.2f}mm | "
        f"86 键 (左37 + 右49) | 5 组 2U 矮轴钢板卫星轴 | 左 1.3\" OLED + 鼠标滚轮 | 右 EC11 旋钮 | 3 对中缝钕磁铁",
        insert=(margin_x, 62), fill="#94a3b8", font_size="12.5px", font_family="Segoe UI, Microsoft YaHei, sans-serif"
    ))

    def draw_keyboard_view(origin_x_px: float, origin_y_px: float, split_offset_mm: float, title: str):
        # Section subtitle
        dwg.add(dwg.text(
            title, insert=(margin_x, origin_y_px - 14),
            fill="#38bdf8", font_size="14px", font_weight="bold", font_family="Segoe UI, Microsoft YaHei, sans-serif"
        ))

        def tx(x_mm: float, side: str) -> float:
            dx = (-split_offset_mm if side == "L" else +split_offset_mm)
            return origin_x_px + (x_mm - CASE_X_MIN + dx) * scale

        def ty(y_mm: float) -> float:
            return origin_y_px + (y_mm - CASE_Y_MIN) * scale

        def poly_px(pts, side):
            return [(round(tx(x, side), 2), round(ty(y), 2)) for x, y in pts]

        for side in ("L", "R"):
            accent = "#38bdf8" if side == "L" else "#34d399"
            # Case acrylic outline
            dwg.add(dwg.polygon(
                poly_px(get_case_outline(side), side),
                fill="#1e293b", stroke=accent, stroke_width=2.0
            ))
            # PCB outline (dashed green/cyan)
            dwg.add(dwg.polygon(
                poly_px(get_pcb_outline(side), side),
                fill="none", stroke="#a3e635", stroke_width=1.2, stroke_dasharray="5,3", opacity=0.85
            ))
            # 1.2mm FR4 Plate outline
            dwg.add(dwg.polygon(
                poly_px(get_plate_outline(side), side),
                fill="#0b1220", fill_opacity=0.45, stroke="#64748b", stroke_width=1.0
            ))

        # Under-PCB Battery zones (drawn behind keys)
        for m in mods:
            if m.kind != "battery":
                continue
            bx = tx(m.cx - m.w / 2.0, m.side)
            by = ty(m.cy - m.h / 2.0)
            dwg.add(dwg.rect(
                (bx, by), (m.w * scale, m.h * scale), rx=4,
                fill="#f59e0b", fill_opacity=0.12, stroke="#f59e0b", stroke_width=1.2, stroke_dasharray="4,3"
            ))
            dwg.add(dwg.text(
                m.label, insert=(tx(m.cx, m.side), ty(m.cy + m.h / 2.0 - 2.5)),
                text_anchor="middle", fill="#fbbf24", font_size="10px", font_family="Segoe UI, Microsoft YaHei, sans-serif"
            ))

        # Keys, switch cutouts, and 2U stabilizer cutouts
        for k in keys:
            kc_w = (k.w_u * U - 1.0) * scale
            kc_h = (U - 1.0) * scale
            kx = tx(k.cx, k.side) - kc_w / 2.0
            ky = ty(k.cy) - kc_h / 2.0
            # Keycap boundary
            dwg.add(dwg.rect(
                (kx, ky), (kc_w, kc_h), rx=4,
                fill="#1e293b", fill_opacity=0.72,
                stroke="#475569" if not k.stab else "#f472b6", stroke_width=1.2
            ))
            # Switch or unified stabilizer plate cutout
            if k.stab:
                for sp in stabilized_2u_plate_cutout_polys(k.cx, k.cy):
                    dwg.add(dwg.polygon(
                        poly_px(sp, k.side),
                        fill="#f472b6", fill_opacity=0.16, stroke="#f472b6", stroke_width=1.1
                    ))
            else:
                dwg.add(dwg.polygon(
                    poly_px(switch_rect_pts(k.cx, k.cy), k.side),
                    fill="#0f172a", fill_opacity=0.55, stroke="#64748b", stroke_width=0.9
                ))
            # North-facing SK6812 MINI-E LED indicator dot (north of center: cy - 5.2mm)
            dwg.add(dwg.rect(
                (tx(k.cx - 1.6, k.side), ty(k.cy - 6.0)),
                (3.2 * scale, 1.6 * scale), rx=1,
                fill="#38bdf8", fill_opacity=0.7
            ))
            # Key label
            dwg.add(dwg.text(
                k.label, insert=(tx(k.cx, k.side), ty(k.cy + 1.5)),
                text_anchor="middle", fill="#e2e8f0",
                font_size="11px" if len(k.label) <= 4 else "9.5px",
                font_weight="600", font_family="Segoe UI, Microsoft YaHei, sans-serif"
            ))

        # Forehead modules
        mod_colors = {
            "oled": ("#0ea5e9", "#0c4a6e"),
            "roller_slot": ("#ec4899", "#831843"),
            "roller_enc": ("#f472b6", "#500724"),
            "roller_sw": ("#fb7185", "#4c0519"),
            "ec11": ("#a855f7", "#3b0764"),
            "mcu": ("#22c55e", "#14532d"),
            "switch": ("#f59e0b", "#78350f"),
            "reset": ("#eab308", "#713f12"),
            "nameplate": ("#eab308", "#422006"),
        }
        for m in mods:
            if m.kind == "battery":
                continue
            stroke_c, fill_c = mod_colors.get(m.kind, ("#94a3b8", "#1e293b"))
            mx = tx(m.cx - m.w / 2.0, m.side)
            my = ty(m.cy - m.h / 2.0)
            dwg.add(dwg.rect(
                (mx, my), (m.w * scale, m.h * scale), rx=3,
                fill=fill_c, fill_opacity=0.65, stroke=stroke_c, stroke_width=1.5
            ))
            if m.radius > 0:
                dwg.add(dwg.circle(
                    (tx(m.cx, m.side), ty(m.cy)), r=m.radius * scale,
                    fill=fill_c, fill_opacity=0.35, stroke=stroke_c, stroke_width=1.6, stroke_dasharray="4,2"
                ))
            # Active OLED glass inside 1.3" PCB
            if m.kind == "oled":
                aw, ah = 29.4 * scale, (14.7 * 0.866) * scale
                dwg.add(dwg.rect(
                    (tx(m.cx, m.side) - aw / 2.0, ty(m.cy) - ah / 2.0 - 2), (aw, ah), rx=2,
                    fill="#020617", stroke="#38bdf8", stroke_width=1.2
                ))
                dwg.add(dwg.text(
                    "1.3\" OLED", insert=(tx(m.cx, m.side), ty(m.cy) - 2),
                    text_anchor="middle", fill="#7dd3fc", font_size="10.5px", font_weight="bold",
                    font_family="Segoe UI, Microsoft YaHei, sans-serif"
                ))
                dwg.add(dwg.text(
                    "SH1106 · 30°", insert=(tx(m.cx, m.side), ty(m.cy) + 11),
                    text_anchor="middle", fill="#38bdf8", font_size="8.5px",
                    font_family="Segoe UI, Microsoft YaHei, sans-serif"
                ))
            elif m.kind == "mcu":
                dwg.add(dwg.text(
                    f"{'左' if m.side == 'L' else '右'}主控", insert=(tx(m.cx, m.side), ty(m.cy) - 4),
                    text_anchor="middle", fill="#f8fafc", font_size="9.5px", font_weight="bold",
                    font_family="Segoe UI, Microsoft YaHei, sans-serif"
                ))
                dwg.add(dwg.text(
                    "nRF52840", insert=(tx(m.cx, m.side), ty(m.cy) + 9),
                    text_anchor="middle", fill="#bbf7d0", font_size="8.5px",
                    font_family="Segoe UI, Microsoft YaHei, sans-serif"
                ))
                # USB-C port indicator at top edge
                dwg.add(dwg.rect(
                    (tx(m.cx - 4.5, m.side), ty(CASE_Y_MIN) - 4), (9.0 * scale, 5), rx=1.5,
                    fill="#94a3b8"
                ))
                dwg.add(dwg.text(
                    "USB-C", insert=(tx(m.cx, m.side), ty(CASE_Y_MIN) - 7),
                    text_anchor="middle", fill="#cbd5e1", font_size="8.5px", font_family="Segoe UI, sans-serif"
                ))
            elif m.kind == "ec11":
                dwg.add(dwg.text(
                    "EC11", insert=(tx(m.cx, m.side), ty(m.cy) - 2),
                    text_anchor="middle", fill="#f8fafc", font_size="10px", font_weight="bold",
                    font_family="Segoe UI, Microsoft YaHei, sans-serif"
                ))
                dwg.add(dwg.text(
                    "Ø20旋钮", insert=(tx(m.cx, m.side), ty(m.cy) + 10),
                    text_anchor="middle", fill="#e9d5ff", font_size="8.5px",
                    font_family="Segoe UI, Microsoft YaHei, sans-serif"
                ))
            elif m.kind == "nameplate":
                dwg.add(dwg.text(
                    "FORGE-75", insert=(tx(m.cx, m.side), ty(m.cy) - 1),
                    text_anchor="middle", fill="#fde047", font_size="10.5px", font_weight="bold",
                    font_family="Segoe UI, Microsoft YaHei, sans-serif"
                ))
                dwg.add(dwg.text(
                    "60×16 黄铜铭牌", insert=(tx(m.cx, m.side), ty(m.cy) + 10),
                    text_anchor="middle", fill="#fcd34d", font_size="8px",
                    font_family="Segoe UI, Microsoft YaHei, sans-serif"
                ))
            elif m.kind == "roller_slot":
                dwg.add(dwg.text(
                    "滚轮", insert=(tx(m.cx, m.side), ty(m.cy) - 2),
                    text_anchor="middle", fill="#fbcfe8", font_size="9.5px", font_weight="bold",
                    font_family="Segoe UI, Microsoft YaHei, sans-serif"
                ))
                dwg.add(dwg.text(
                    "Ø24槽", insert=(tx(m.cx, m.side), ty(m.cy) + 10),
                    text_anchor="middle", fill="#f9a8d4", font_size="8px",
                    font_family="Segoe UI, Microsoft YaHei, sans-serif"
                ))
            elif m.kind == "switch":
                dwg.add(dwg.text(
                    "开关", insert=(tx(m.cx, m.side), ty(CASE_Y_MIN) - 7),
                    text_anchor="middle", fill="#fbbf24", font_size="8px",
                    font_family="Segoe UI, Microsoft YaHei, sans-serif"
                ))
            elif m.kind == "reset":
                dwg.add(dwg.text(
                    "RST", insert=(tx(m.cx, m.side), ty(CASE_Y_MIN) - 7),
                    text_anchor="middle", fill="#fde047", font_size="8px",
                    font_family="Segoe UI, sans-serif"
                ))

        # Embedded Neodymium Magnets (3 pairs)
        for mg in mags:
            mx = tx(mg.cx - mg.w / 2.0, mg.side)
            my = ty(mg.cy - mg.h / 2.0)
            col = "#ef4444" if mg.polarity == "N" else "#3b82f6"
            dwg.add(dwg.rect(
                (mx, my), (mg.w * scale, mg.h * scale), rx=1.5,
                fill=col, fill_opacity=0.9, stroke="#ffffff", stroke_width=0.7
            ))

        # M2 Mounting Holes (Ø2.2mm drill + Ø3.5mm standoff keepout ring)
        for h in holes:
            hx, hy = tx(h.cx, h.side), ty(h.cy)
            dwg.add(dwg.circle(
                (hx, hy), r=(M2_STANDOFF_OD / 2.0) * scale,
                fill="none", stroke="#facc15", stroke_width=0.9, stroke_dasharray="2,2"
            ))
            dwg.add(dwg.circle(
                (hx, hy), r=(h.dia / 2.0) * scale,
                fill="#0f172a", stroke="#fde047", stroke_width=1.2
            ))

    # View 1: Merged 16U Verification View
    merged_origin_x = (svg_w - (CASE_X_MAX - CASE_X_MIN) * scale) / 2.0
    draw_keyboard_view(
        merged_origin_x, top_view_y, split_offset_mm=0.0,
        title="视图 1：严格 16U 无缝拼合核对图（中缝双边各留 0.25mm 公差，跨缝轴距严格 = 19.050mm）"
    )

    # View 2: Split Exploded View
    draw_keyboard_view(
        merged_origin_x, split_view_y, split_offset_mm=18.0,
        title="视图 2：左右分体拉开结构图（绿色虚线=PCB板框 | 粉色=2U钢板卫星轴南走线开孔 | 蓝条=上灯位RGB | 红蓝块=中框10×3×2钕磁铁 | 黄圈=M2铜柱）"
    )

    # Legend footer
    leg_y = svg_h - 32
    dwg.add(dwg.text(
        "图例：蓝框=左壳体  青绿框=右壳体  黄绿虚线=PCB轮廓  粉框=2U钢板卫星轴(南走钢丝)  青点=上灯位SK6812  红/蓝条=钕磁铁(N/S)  黄圈=M2螺丝孔(Ø2.2/Ø3.5)  橙虚线=下腔304065电池(65×40)",
        insert=(margin_x, leg_y), fill="#94a3b8", font_size="11.5px", font_family="Segoe UI, Microsoft YaHei, sans-serif"
    ))

    dwg.save()
    return DIR_CASE / "step1_layout_preview.svg"


# ==============================================================================
# 5. Automated Geometric Collision & Clearance Audit
# ==============================================================================
def box_gap(ax1, ay1, ax2, ay2, bx1, by1, bx2, by2) -> float:
    """Positive = minimum separation distance (mm); negative = overlap depth."""
    dx = max(bx1 - ax2, ax1 - bx2)
    dy = max(by1 - ay2, ay1 - by2)
    if dx >= 0 and dy >= 0:
        return math.hypot(dx, dy)
    return max(dx, dy)


def run_geometric_audit(
    keys: List[KeyDef], mods: List[ModuleBox], holes: List[HoleDef], mags: List[MagnetDef]
) -> dict:
    errors = []
    warnings = []
    checks = []

    # Check 1: Every row sums to EXACTLY 16.000U (304.800mm)
    for r in range(6):
        r_keys = [k for k in keys if k.row == r]
        total_u = sum(k.w_u for k in r_keys)
        if abs(total_u - 16.0) > 1e-6:
            errors.append(f"Row {r} total width = {total_u}U != 16.0U")
        else:
            checks.append(f"Row {r} width = {total_u:.2f}U ({total_u * U:.2f}mm) PASS")

    # Check 2: Merged pitch across EVERY split seam pair == exact 19.050mm (or (w1+w2)/2 * U)
    for r in range(6):
        l_last = [k for k in keys if k.row == r and k.side == "L"][-1]
        r_first = [k for k in keys if k.row == r and k.side == "R"][0]
        expected_dx = (l_last.w_u + r_first.w_u) / 2.0 * U
        actual_dx = r_first.cx - l_last.cx
        err = abs(actual_dx - expected_dx)
        if err > 1e-4:
            errors.append(f"Row {r} cross-seam pitch {l_last.label}/{r_first.label}: err={err:.4f}mm")
        else:
            checks.append(f"Cross-seam {l_last.label}/{r_first.label}: dx={actual_dx:.3f}mm (exact 0.000mm err) PASS")

    # Check 3: Forehead module-to-module pairwise clearance (exclude under-PCB batteries)
    fh_mods = [m for m in mods if m.kind != "battery"]
    min_mod_gap = 999.0
    min_mod_pair = ""
    for i in range(len(fh_mods)):
        for j in range(i + 1, len(fh_mods)):
            a, b = fh_mods[i], fh_mods[j]
            if a.side != b.side:
                continue
            # Allow roller_slot / roller_enc / roller_sw to sit closely as one assembly
            if {a.kind, b.kind}.issubset({"roller_slot", "roller_enc", "roller_sw"}):
                continue
            aw = max(a.w, a.radius * 2.0)
            ah = max(a.h, a.radius * 2.0)
            bw = max(b.w, b.radius * 2.0)
            bh = max(b.h, b.radius * 2.0)
            gap = box_gap(
                a.cx - aw / 2, a.cy - ah / 2, a.cx + aw / 2, a.cy + ah / 2,
                b.cx - bw / 2, b.cy - bh / 2, b.cx + bw / 2, b.cy + bh / 2,
            )
            if gap < min_mod_gap:
                min_mod_gap = gap
                min_mod_pair = f"{a.mod_id} <-> {b.mod_id}"
            if gap < 0.5:
                errors.append(f"Forehead module collision/tight gap: {a.mod_id} <-> {b.mod_id} ({gap:.2f}mm)")
    checks.append(f"Forehead module min clearance: {min_mod_gap:.2f}mm ({min_mod_pair}) {'PASS' if min_mod_gap >= 0.5 else 'FAIL'}")

    # Check 4: M2 Standoff keepout (OD 3.5mm) vs all switches, stabilizers, and forehead modules
    min_hole_gap = 999.0
    min_hole_pair = ""
    for h in holes:
        hr = M2_STANDOFF_OD / 2.0
        # vs keys/stabs
        for k in keys:
            if k.side != h.side:
                continue
            kw = (STAB_2U_OFFSET_X + STAB_HOUSING_W / 2.0) * 2.0 if k.stab else SWITCH_CUTOUT
            kh = (STAB_TOP_EXT + STAB_BOT_EXT) if k.stab else SWITCH_CUTOUT
            gap = box_gap(
                h.cx - hr, h.cy - hr, h.cx + hr, h.cy + hr,
                k.cx - kw / 2, k.cy - kh / 2, k.cx + kw / 2, k.cy + kh / 2,
            )
            if gap < min_hole_gap:
                min_hole_gap = gap
                min_hole_pair = f"{h.hole_id} <-> {k.label}"
            if gap < 0.8:
                errors.append(f"M2 hole too close to switch/stab: {h.hole_id} <-> {k.label} ({gap:.2f}mm)")
        # vs forehead modules
        for m in fh_mods:
            if m.side != h.side:
                continue
            mw = max(m.w, m.radius * 2.0)
            mh = max(m.h, m.radius * 2.0)
            gap = box_gap(
                h.cx - hr, h.cy - hr, h.cx + hr, h.cy + hr,
                m.cx - mw / 2, m.cy - mh / 2, m.cx + mw / 2, m.cy + mh / 2,
            )
            if gap < min_hole_gap:
                min_hole_gap = gap
                min_hole_pair = f"{h.hole_id} <-> {m.mod_id}"
            if gap < 0.8:
                errors.append(f"M2 hole too close to module: {h.hole_id} <-> {m.mod_id} ({gap:.2f}mm)")
    checks.append(f"M2 standoff (OD {M2_STANDOFF_OD}mm) min clearance: {min_hole_gap:.2f}mm ({min_hole_pair}) {'PASS' if min_hole_gap >= 0.8 else 'FAIL'}")

    # Check 5: All stabilized keys clearance to inner split seam
    seam_map = {0: 7.00 * U, 1: 7.00 * U, 2: 6.50 * U, 3: 6.75 * U, 4: 7.25 * U, 5: 7.25 * U}
    for k in keys:
        if not k.stab:
            continue
        sx = seam_map[k.row]
        half_span = STAB_2U_OFFSET_X + STAB_HOUSING_W / 2.0
        if k.side == "L":
            clr = (sx - SEAM_HALF_GAP) - (k.cx + half_span)
        else:
            clr = (k.cx - half_span) - (sx + SEAM_HALF_GAP)
        checks.append(f"2U Stab {k.label} seam clearance: {clr:.2f}mm {'PASS' if clr >= 2.0 else 'WARN'}")
        if clr < 2.0:
            errors.append(f"Stabilizer {k.label} too close to seam ({clr:.2f}mm)")

    # Check 6: Forehead modules inside forehead seam & top/bottom bounds
    for m in fh_mods:
        mw = max(m.w, m.radius * 2.0)
        mh = max(m.h, m.radius * 2.0)
        x1, x2 = m.cx - mw / 2, m.cx + mw / 2
        y1, y2 = m.cy - mh / 2, m.cy + mh / 2
        if m.side == "L" and x2 > (7.00 * U - SEAM_HALF_GAP - 2.0):
            errors.append(f"{m.mod_id} overflows Left forehead seam! x2={x2:.2f}")
        if m.side == "R" and x1 < (7.00 * U + SEAM_HALF_GAP + 2.0):
            errors.append(f"{m.mod_id} overflows Right forehead seam! x1={x1:.2f}")
        if y2 > FOREHEAD_Y_BOT + 0.5:
            errors.append(f"{m.mod_id} encroaches F-row! y2={y2:.2f} > {FOREHEAD_Y_BOT}")

    return {"passed": len(errors) == 0, "errors": errors, "warnings": warnings, "checks": checks}


def write_docs(summary: dict, audit: dict):
    (DIR_DOCS / "coordinates.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    sp = summary["spec"]
    md = [
        "# Step 1: Split75-ChocV2 精准坐标与几何核对报告",
        "",
        "## 1. 关键尺寸汇总",
        f"- **拼合外轮廓**：`{sp['merged_case_width_mm']} mm × {sp['merged_case_depth_mm']} mm`（严格 `16.00U` 键区 `304.80 × 114.30 mm` + `{sp['forehead_depth_mm']} mm` 统一额头）",
        f"- **中缝公差**：左右每侧内缩 `{sp['seam_half_gap_mm']} mm`（总拼缝 `0.50 mm`，推拢后跨缝轴距严格 `19.050 mm`）",
        f"- **总键数**：`{sp['total_key_count']}` 键（左半边 `{sp['left_key_count']}` 键 + 右半边 `{sp['right_key_count']}` 键），外加 2 颗编码器按压开关（左滚轮中键 + 右 EC11 按键）",
        f"- **2U 矮轴钢板卫星轴（共 5 组，南侧走钢丝避让上灯位 RGB）**：`{', '.join(sp['stabilized_keys'])}`",
        f"- **定位板轴孔**：`{sp['switch_cutout_mm']} × {sp['switch_cutout_mm']} mm`（1.2mm FR4，适配凯华 Choc V2 PG1353）",
        "",
        "## 2. 自动化防干涉与间隙审计结果",
        f"- **审计结论**：**{'全部通过 (PASS)' if audit['passed'] else '存在冲突 (FAIL)'}**",
        "",
    ]
    for c in audit["checks"]:
        md.append(f"- {c}")
    if audit["errors"]:
        md.append("\n### 错误列表")
        for e in audit["errors"]:
            md.append(f"- ❌ {e}")

    md.extend([
        "",
        "## 3. 额头功能模块精准坐标（以 Esc 左上角为原点 `0, 0`，`+X` 向右，`+Y` 向下）",
        "| ID | 模块名称 | 归属 | 中心 X (mm) | 中心 Y (mm) | 尺寸 W×H (mm) | 备注 |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :--- |",
    ])
    for m in summary["modules"]:
        r_str = f" (Ø{m['radius']*2:.0f}旋钮)" if m["radius"] > 0 else ""
        md.append(f"| `{m['mod_id']}` | {m['label']} | {m['side']} | `{m['cx']:.2f}` | `{m['cy']:.2f}` | `{m['w']:.1f} × {m['h']:.1f}`{r_str} | {m['note']} |")

    md.extend([
        "",
        "## 4. 中缝嵌入式钕磁铁坐标（`10×3×2 mm`，置于下层 3mm 亚克力中框）",
        "| ID | 归属 | 磁极朝向中缝 | 中心 X (mm) | 中心 Y (mm) |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ])
    for mg in summary["magnets"]:
        md.append(f"| `{mg['mag_id']}` | {mg['side']} | `{mg['polarity']}` | `{mg['cx']:.2f}` | `{mg['cy']:.2f}` |")

    (DIR_DOCS / "coordinates_summary.md").write_text("\n".join(md), encoding="utf-8")


def main():
    keys = build_keys()
    mods = build_forehead_modules()
    holes = build_mounting_holes()
    mags = build_magnets()

    erg_path = generate_ergogen_yaml(keys)
    pcb_l = export_pcb_dxf("L", mods, holes)
    pcb_r = export_pcb_dxf("R", mods, holes)
    plt_l = export_plate_dxf("L", keys, holes)
    plt_r = export_plate_dxf("R", keys, holes)
    mrg = export_merged_check_dxf(keys, mods, holes, mags)
    svg = export_blueprint_svg(keys, mods, holes, mags)

    audit = run_geometric_audit(keys, mods, holes, mags)
    summary = export_summary_dict()
    write_docs(summary, audit)

    print("Generated files:")
    for p in (erg_path, pcb_l, pcb_r, plt_l, plt_r, mrg, svg):
        print(f"  - {p.relative_to(ROOT)}")
    print("\nGeometric Audit:")
    for c in audit["checks"]:
        print(f"  [OK] {c}")
    if audit["errors"]:
        print("ERRORS:")
        for e in audit["errors"]:
            print(f"  [ERR] {e}")
        raise SystemExit(1)
    print("\nALL CHECKS PASSED (0 collisions).")


if __name__ == "__main__":
    main()
