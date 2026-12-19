"""
Generate Production-Ready Engraving Vector (DXF + SVG) and 3D Preview STL
for the FORGE-75 Custom Brass Nameplate:
  - Dimensions: 60.0 x 16.0 x 3.0 mm
  - Corners: C2.5 x 45 deg mecha chamfer (parallel to 45 deg Iron Warriors hazard stripes!)
  - Top rim bevel: C0.4 x 45 deg specular chamfer
  - Surface process: Stonewashed / Bead-blasted H59/H62 Brass + Matte Black Enamel recessed fill
  - Layout:
      * Left (0..15.5 mm): 45 deg Iron Warriors hazard stripes
      * Main upper-middle (17.5..46.0 mm): 'FORGE-75' sized cleanly (>= 3.0 mm gap to emblem!)
      * Top-right (49.0..57.5 mm): Tactical viewfinder + stepped true-split 75% crest + 'MK.I'
      * Bottom strip (17.5..57.5 mm): 'FORGED BY HAND // 16U SPLIT' + chamfered '1/1' badge
  - Rear mounting: One recessed Ø6.2 x 2.0 mm magnet pocket on right half (matches push-to-tilt!)
"""

import struct
from pathlib import Path
from typing import List, Tuple

import ezdxf
import svgwrite

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "hardware" / "case" / "nameplate"
OUT_DIR.mkdir(parents=True, exist_ok=True)

W = 60.0
H = 16.0
THICK = 3.0
CHAMFER = 2.5


def chamfer_rect_pts(x0: float, y0: float, w: float, h: float, c: float) -> List[Tuple[float, float]]:
    return [
        (x0 + c, y0),
        (x0 + w - c, y0),
        (x0 + w, y0 + c),
        (x0 + w, y0 + h - c),
        (x0 + w - c, y0 + h),
        (x0 + c, y0 + h),
        (x0, y0 + h - c),
        (x0, y0 + c),
    ]


def clip_poly_to_rect(poly: List[Tuple[float, float]], xmin: float, ymin: float, xmax: float, ymax: float):
    """Sutherland-Hodgman polygon clip against axis-aligned rectangle."""
    def clip_edge(pts, inside_fn, intersect_fn):
        if not pts:
            return []
        out = []
        prev = pts[-1]
        for curr in pts:
            if inside_fn(curr):
                if not inside_fn(prev):
                    out.append(intersect_fn(prev, curr))
                out.append(curr)
            elif inside_fn(prev):
                out.append(intersect_fn(prev, curr))
            prev = curr
        return out

    def ix_x(a, b, x):
        t = (x - a[0]) / (b[0] - a[0])
        return (x, a[1] + t * (b[1] - a[1]))

    def ix_y(a, b, y):
        t = (y - a[1]) / (b[1] - a[1])
        return (a[0] + t * (b[0] - a[0]), y)

    p = list(poly)
    p = clip_edge(p, lambda pt: pt[0] >= xmin, lambda a, b: ix_x(a, b, xmin))
    p = clip_edge(p, lambda pt: pt[0] <= xmax, lambda a, b: ix_x(a, b, xmax))
    p = clip_edge(p, lambda pt: pt[1] >= ymin, lambda a, b: ix_y(a, b, ymin))
    p = clip_edge(p, lambda pt: pt[1] <= ymax, lambda a, b: ix_y(a, b, ymax))
    return p


def clip_poly_chamfer_left(poly: List[Tuple[float, float]], c: float, h: float):
    """Clip against the two left 45-degree corner chamfers: x + y >= c and x + (h - y) >= c."""
    def clip_halfplane(pts, fn):
        if not pts:
            return []
        out = []
        prev = pts[-1]
        fp = fn(prev)
        for curr in pts:
            fc = fn(curr)
            if fc >= 0:
                if fp < 0:
                    t = fp / (fp - fc)
                    out.append((prev[0] + t * (curr[0] - prev[0]), prev[1] + t * (curr[1] - prev[1])))
                out.append(curr)
            elif fp >= 0:
                t = fp / (fp - fc)
                out.append((prev[0] + t * (curr[0] - prev[0]), prev[1] + t * (curr[1] - prev[1])))
            prev, fp = curr, fc
        return out

    p = clip_halfplane(poly, lambda pt: pt[0] + pt[1] - c)
    p = clip_halfplane(p, lambda pt: pt[0] + (h - pt[1]) - c)
    return p


def generate_hazard_stripes() -> List[List[Tuple[float, float]]]:
    """45-degree Iron Warriors diagonal brass bars inside x in [0, 15.4], y in [0, 16]."""
    bars = []
    pitch = 5.4
    bar_w = 2.7
    for ox in [-18.0 + i * pitch for i in range(10)]:
        raw = [(ox, H), (ox + bar_w, H), (ox + bar_w + H, 0.0), (ox + H, 0.0)]
        clipped = clip_poly_to_rect(raw, 0.0, 0.0, 15.4, H)
        clipped = clip_poly_chamfer_left(clipped, CHAMFER, H)
        if len(clipped) >= 3:
            bars.append(clipped)
    return bars


def export_nameplate_dxf():
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    msp = doc.modelspace()

    doc.layers.add("OUTLINE_C25", color=7)         # 60x16mm C2.5 chamfered outer contour
    doc.layers.add("BRASS_RAISED_HAZARD", color=2) # Raised bare brass 45deg stripes (black paint fills between)
    doc.layers.add("BRASS_RAISED_ART", color=2)    # Raised bare brass text/crest/1-1 badge
    doc.layers.add("REAR_MAGNET_POCKET", color=1)  # Backside Ø6.2 x 2.0mm magnet recess (at X=46mm, Y=8mm)
    doc.layers.add("NOTES", color=3)

    # Outer C2.5 chamfered contour (Cartesian +Y up: y_dxf = H - y_top)
    def dxf_pts(pts):
        return [(round(x, 4), round(H - y, 4)) for x, y in pts]

    outer = chamfer_rect_pts(0, 0, W, H, CHAMFER)
    msp.add_lwpolyline(dxf_pts(outer), close=True, dxfattribs={"layer": "OUTLINE_C25"})

    # Hazard stripe bars
    for bar in generate_hazard_stripes():
        msp.add_lwpolyline(dxf_pts(bar), close=True, dxfattribs={"layer": "BRASS_RAISED_HAZARD"})

    # Divider line between hazard stripes & main field
    msp.add_line((15.4, 0.0), (15.4, H), dxfattribs={"layer": "BRASS_RAISED_ART"})

    # Main title placeholder text (Factory: replace with Smiley Sans Oblique outlined curves, Cap H = 5.6mm)
    # Placed at x=17.8..44.5mm -> leaves >= 3.8mm clean breathing space before MK.I crest at x=48.5mm!
    t_main = msp.add_text("FORGE-75", dxfattribs={"height": 5.6, "layer": "BRASS_RAISED_ART", "oblique": 10.0})
    t_main.set_placement((17.8, H - 8.6))

    # Top-right freestyle stepped true-split keyboard emblem (x: 48.5..57.5, y: 1.8..9.4)
    # Tactical corner brackets
    bx, by, bw, bh = 48.5, 1.8, 9.0, 7.6
    bl = 1.2
    for seg in [
        [(bx, by + bl), (bx, by), (bx + bl, by)],
        [(bx + bw - bl, by), (bx + bw, by), (bx + bw, by + bl)],
        [(bx + bw, by + bh - bl), (bx + bw, by + bh), (bx + bw - bl, by + bh)],
        [(bx + bl, by + bh), (bx, by + bh), (bx, by + bh - bl)],
    ]:
        msp.add_lwpolyline(dxf_pts(seg), close=False, dxfattribs={"layer": "BRASS_RAISED_ART"})

    # Mini stepped left & right split halves inside bracket
    left_ic = [(50.0, 3.1), (52.4, 3.1), (52.4, 4.6), (51.8, 4.6), (51.8, 5.9), (52.3, 5.9), (52.3, 7.5), (50.0, 7.5)]
    right_ic = [(53.4, 3.1), (56.0, 3.1), (56.0, 7.5), (53.2, 7.5), (53.2, 5.9), (52.7, 5.9), (52.7, 4.6), (53.4, 4.6)]
    msp.add_lwpolyline(dxf_pts(left_ic), close=True, dxfattribs={"layer": "BRASS_RAISED_ART"})
    msp.add_lwpolyline(dxf_pts(right_ic), close=True, dxfattribs={"layer": "BRASS_RAISED_ART"})

    # Horizontal divider above bottom micro-spec strip
    msp.add_line((17.2, H - 10.6), (57.6, H - 10.6), dxfattribs={"layer": "BRASS_RAISED_ART"})

    # Bottom micro-spec text
    t_sub = msp.add_text("FORGED BY HAND // 16U SPLIT", dxfattribs={"height": 1.65, "layer": "BRASS_RAISED_ART"})
    t_sub.set_placement((17.4, H - 13.7))

    # Chamfered 1/1 bespoke one-of-one stamp at far right (x: 49.4..57.6, y: 11.4..14.6)
    badge = [(50.2, 11.4), (57.6, 11.4), (57.6, 13.8), (56.8, 14.6), (49.4, 14.6), (49.4, 12.2)]
    msp.add_lwpolyline(dxf_pts(badge), close=True, dxfattribs={"layer": "BRASS_RAISED_ART"})
    t_one = msp.add_text("1/1", dxfattribs={"height": 2.0, "layer": "BRASS_RAISED_ART"})
    t_one.set_placement((51.5, H - 13.8))

    # Backside magnet pocket (on RIGHT side at X=46mm for left-push-to-tilt release!)
    msp.add_circle((46.0, H / 2.0), radius=3.1, dxfattribs={"layer": "REAR_MAGNET_POCKET"})

    out_path = OUT_DIR / "FORGE75_brass_60x16x3mm.dxf"
    doc.saveas(out_path)
    return out_path


def export_nameplate_svg():
    """High-res visual proof SVG (10 px/mm -> 600 x 160 px artwork inside 680 x 240 canvas)."""
    s = 10.0
    ox, oy = 40.0, 42.0
    dwg = svgwrite.Drawing(
        str(OUT_DIR / "FORGE75_brass_60x16x3mm.svg"),
        size=("680px", "240px"),
        viewBox="0 0 680 240",
    )
    dwg.add(dwg.rect((0, 0), (680, 240), fill="#0f172a"))
    dwg.add(dwg.text(
        "FORGE-75 专属黄铜铭牌加工矢量图 (60.0 × 16.0 × 3.0 mm · C2.5×45° 机甲斜切 · 石洗/喷砂黄铜 + 哑光黑烤漆填底)",
        insert=(40, 26), fill="#f8fafc", font_size="12px", font_weight="bold", font_family="Segoe UI, Microsoft YaHei, sans-serif"
    ))

    # Clip path for outer C2.5 contour
    outer_px = [(ox + x * s, oy + y * s) for x, y in chamfer_rect_pts(0, 0, W, H, CHAMFER)]
    cp = dwg.defs.add(dwg.clipPath(id="plate_clip"))
    cp.add(dwg.polygon(outer_px))

    grp = dwg.add(dwg.g(clip_path="url(#plate_clip)"))
    # Matte black recessed enamel fill
    grp.add(dwg.rect((ox, oy), (W * s, H * s), fill="#16181c"))

    # Raised brass 45deg hazard stripes
    for bar in generate_hazard_stripes():
        pts = [(ox + x * s, oy + y * s) for x, y in bar]
        grp.add(dwg.polygon(pts, fill="#e0b354"))

    # Brass divider
    grp.add(dwg.line((ox + 15.4 * s, oy), (ox + 15.4 * s, oy + H * s), stroke="#e0b354", stroke_width=2.5))

    # Main Title: FORGE-75 (Resized cleanly so right edge ends around x=44.8mm -> 3.7mm breathing room to emblem!)
    title_g = grp.add(dwg.g(transform=f"translate({ox + 17.6 * s}, {oy + 8.7 * s}) skewX(-9) scale(0.84, 1.04)"))
    title_g.add(dwg.text(
        "FORGE-75", insert=(0, 0), fill="#f0c86e",
        font_size="64px", font_weight="900", letter_spacing="2px",
        font_family="Smiley Sans, Segoe UI, Impact, sans-serif"
    ))

    # Top-right freestyle tactical stepped split-keyboard emblem (x: 48.5..57.5)
    bx, by, bw, bh = 48.5, 1.8, 9.0, 7.6
    bl = 1.2
    for seg in [
        [(bx, by + bl), (bx, by), (bx + bl, by)],
        [(bx + bw - bl, by), (bx + bw, by), (bx + bw, by + bl)],
        [(bx + bw, by + bh - bl), (bx + bw, by + bh), (bx + bw - bl, by + bh)],
        [(bx + bl, by + bh), (bx, by + bh), (bx, by + bh - bl)],
    ]:
        grp.add(dwg.polyline([(ox + x * s, oy + y * s) for x, y in seg], fill="none", stroke="#9ca3af", stroke_width=1.6))

    left_ic = [(50.0, 3.0), (52.4, 3.0), (52.4, 4.5), (51.8, 4.5), (51.8, 5.8), (52.3, 5.8), (52.3, 7.3), (50.0, 7.3)]
    right_ic = [(53.4, 3.0), (56.0, 3.0), (56.0, 7.3), (53.2, 7.3), (53.2, 5.8), (52.7, 5.8), (52.7, 4.5), (53.4, 4.5)]
    grp.add(dwg.polygon([(ox + x * s, oy + y * s) for x, y in left_ic], fill="none", stroke="#f0c86e", stroke_width=2.2, stroke_linejoin="round"))
    grp.add(dwg.polygon([(ox + x * s, oy + y * s) for x, y in right_ic], fill="#e0b354", fill_opacity=0.35, stroke="#e0b354", stroke_width=2.2, stroke_linejoin="round"))
    grp.add(dwg.text("MK.I", insert=(ox + 53.0 * s, oy + 8.9 * s), text_anchor="middle", fill="#cbd5e1", font_size="10px", font_weight="bold", font_family="monospace"))

    # Bottom divider & micro-spec
    grp.add(dwg.line((ox + 17.2 * s, oy + 10.6 * s), (ox + 57.6 * s, oy + 10.6 * s), stroke="#64748b", stroke_width=1.2))
    grp.add(dwg.text(
        "FORGED BY HAND // 16U SPLIT", insert=(ox + 17.4 * s, oy + 13.7 * s),
        fill="#cbd5e1", font_size="15px", font_weight="600", letter_spacing="1.4px", font_family="monospace"
    ))

    # Chamfered 1/1 badge
    badge = [(50.2, 11.4), (57.6, 11.4), (57.6, 13.8), (56.8, 14.6), (49.4, 14.6), (49.4, 12.2)]
    grp.add(dwg.polygon([(ox + x * s, oy + y * s) for x, y in badge], fill="#e0b354"))
    grp.add(dwg.text("1/1", insert=(ox + 53.5 * s, oy + 13.8 * s), text_anchor="middle", fill="#141518", font_size="18px", font_weight="900", font_family="monospace"))

    # Outer raised brass C0.4 bevel frame
    dwg.add(dwg.polygon(outer_px, fill="none", stroke="#e0b354", stroke_width=3.2))

    # Dimension footer
    dwg.add(dwg.text(
        "加工备注：H59/H62 黄铜 3.0mm 厚 | 四角 C2.5×45° + 顶面四周 C0.4×45° 倒角 | 凹槽深 0.25~0.35mm 填哑光黑烤漆 | 表面石洗或喷砂 | 背面 X=46mm 处铣 Ø6.2×2.0mm 磁铁沉孔",
        insert=(40, 224), fill="#94a3b8", font_size="10.5px", font_family="Segoe UI, Microsoft YaHei, sans-serif"
    ))

    dwg.save()
    return OUT_DIR / "FORGE75_brass_60x16x3mm.svg"


def export_nameplate_stl():
    """
    Generate exact CNC-grade watertight binary STL of the 60x16x3.0mm C2.5-chamfered
    brass nameplate with:
      - C0.4 x 45 deg top specular bevel
      - Real Ø6.2 x 2.0 mm rear cylindrical magnet counterbore at (X=46.0, Y=8.0, Z=0..2.0mm)
        (matches right-side push-to-tilt magnet on forehead_right_30deg.stl!)
    """
    import math

    pts_bot = chamfer_rect_pts(0, 0, W, H, CHAMFER)
    b = 0.4
    pts_top = chamfer_rect_pts(b, b, W - 2 * b, H - 2 * b, CHAMFER - b * 0.414)
    z0, z1, z2 = 0.0, THICK - b, THICK

    # Rear magnet pocket specs
    mx, my, mr, mdepth = 46.0, H / 2.0, 3.1, 2.0
    n_seg = 48

    tris = []
    n = len(pts_bot)
    cx, cy = W / 2.0, H / 2.0

    # --- 1. Bottom face with exact Ø6.2mm circular cutout (star-triangulated around magnet center) ---
    # Each outer edge (p_i -> p_{i+1}) sweeps a monotonic CCW angle around (mx, my).
    def ang(p):
        return math.atan2(p[1] - my, p[0] - mx)

    def circle_pt(theta):
        return (mx + mr * math.cos(theta), my + mr * math.sin(theta))

    # Build ordered ring of circle vertices aligned with every outer vertex ray + intermediate steps
    for i in range(n):
        p1 = pts_bot[i]
        p2 = pts_bot[(i + 1) % n]
        a1 = ang(p1)
        a2 = ang(p2)
        while a2 <= a1:
            a2 += 2.0 * math.pi
        steps = max(4, int(round((a2 - a1) / (2.0 * math.pi) * n_seg)))
        thetas = [a1 + (a2 - a1) * k / steps for k in range(steps + 1)]
        c_pts = [circle_pt(t) for t in thetas]

        # Exact CW (-Z normal) bottom face triangulation twinning outer side wall (p1->p2) & hole wall (ck1->ck):
        tris.append(((p2[0], p2[1], z0), (p1[0], p1[1], z0), (c_pts[0][0], c_pts[0][1], z0)))
        for k in range(steps):
            ck = c_pts[k]
            ck1 = c_pts[k + 1]
            tris.append(((p2[0], p2[1], z0), (ck[0], ck[1], z0), (ck1[0], ck1[1], z0)))

            # Inner vertical cylinder wall of magnet pocket (z0 -> mdepth, inward normal toward (mx,my)!)
            # Moving CW around hole (ck1 -> ck) then up (+Z) produces inward normal!
            v00 = (ck1[0], ck1[1], z0)
            v10 = (ck[0],  ck[1],  z0)
            v11 = (ck[0],  ck[1],  mdepth)
            v01 = (ck1[0], ck1[1], mdepth)
            tris.append((v00, v10, v11))
            tris.append((v00, v11, v01))

            # Ceiling of magnet pocket (z = mdepth, normal -Z facing downward into hole!)
            tris.append(((mx, my, mdepth), (ck1[0], ck1[1], mdepth), (ck[0], ck[1], mdepth)))

    # --- 2. Outer vertical side wall (z0 -> z1) ---
    for i in range(n):
        p1 = pts_bot[i]
        p2 = pts_bot[(i + 1) % n]
        v00, v10 = (p1[0], p1[1], z0), (p2[0], p2[1], z0)
        v11, v01 = (p2[0], p2[1], z1), (p1[0], p1[1], z1)
        tris.append((v00, v10, v11))
        tris.append((v00, v11, v01))

    # --- 3. Top C0.4 bevel skirt (z1 -> z2) ---
    for i in range(n):
        b1, b2 = pts_bot[i], pts_bot[(i + 1) % n]
        t1, t2 = pts_top[i], pts_top[(i + 1) % n]
        v00, v10 = (b1[0], b1[1], z1), (b2[0], b2[1], z1)
        v11, v01 = (t2[0], t2[1], z2), (t1[0], t1[1], z2)
        tris.append((v00, v10, v11))
        tris.append((v00, v11, v01))

    # --- 4. Top face (z = z2, normal +Z -> CCW) ---
    for i in range(n):
        p1 = pts_top[i]
        p2 = pts_top[(i + 1) % n]
        tris.append(((cx, cy, z2), (p1[0], p1[1], z2), (p2[0], p2[1], z2)))

    out_path = OUT_DIR / "FORGE75_brass_60x16x3mm.stl"
    with open(out_path, "wb") as f:
        header = b"FORGE-75 Brass Nameplate 60x16x3mm C2.5+C0.4+RearMagnet".ljust(80, b"\x00")
        f.write(header)
        f.write(struct.pack("<I", len(tris)))
        for v1, v2, v3 in tris:
            ux, uy, uz = v2[0] - v1[0], v2[1] - v1[1], v2[2] - v1[2]
            vx, vy, vz = v3[0] - v1[0], v3[1] - v1[1], v3[2] - v1[2]
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            mag = (nx * nx + ny * ny + nz * nz) ** 0.5 or 1.0
            f.write(struct.pack("<12fH", nx / mag, ny / mag, nz / mag, *v1, *v2, *v3, 0))
    return out_path


if __name__ == "__main__":
    p1 = export_nameplate_dxf()
    p2 = export_nameplate_svg()
    p3 = export_nameplate_stl()
    print(f"Nameplate generated:\n  - {p1}\n  - {p2}\n  - {p3}")
