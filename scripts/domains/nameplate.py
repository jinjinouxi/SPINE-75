"""
Generate Production-Ready Laser Engraving Vectors (DXF + 1:1 mm SVG),
3D CNC/Reference STL, and Standalone Brand Vector Logos for:

  SPINE-75 American Cherry Wood Magnetic Nameplate (V4-C Final)
  - Dimensions: 60.0 x 16.0 x 3.0 mm (C2.5 x 45 deg mecha chamfer; top rim micro-bevel C0.4 x 45 deg)
  - Rear mounting: Shallow CO2 laser-engraved Ø6.2 x 1.0 mm pocket at (X=46.0, Y=8.0 mm) for Ø6 x 1.0 mm N52 magnet (zero burn-through on 3.0 mm wood; pairs with right-forehead Ø6x2 mm N52 magnet!)
  - Laser Layers (CO2 laser dual-power workflow on 3.0 mm American Cherry Wood):
      * CUT_OUTER          : 60.0 x 16.0 mm C2.5 chamfered cut contour (100% cut power)
      * ENGRAVE_SHALLOW    : ~15% power score/line — inner frame, divider, V4-C logo-tethered orb-web
      * ENGRAVE_DEEP       : ~75% power fill — outlined V2-B Macracantha spider, sheared SPINE-75,
                             MK.I, MACRACANTHA // 16U SPLIT, and inverted 1/1 bespoke stamp
      * REAR_MAGNET_POCKET : Backside CO2 laser shallow-engrave Ø6.2 x 1.0 mm pocket for Ø6x1.0mm magnet
  - All typography and spider artwork are 100% converted to closed vector polylines/paths
    (zero font dependency for LightBurn / RDWorks / AutoCAD / CorelDRAW).
"""

import math
import struct
from pathlib import Path
from typing import Dict, List, Tuple

import ezdxf
import numpy as np
import svgwrite
from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from PIL import Image, ImageFilter

import sys
_SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from spec.layout import (
    NAMEPLATE_W as W,
    NAMEPLATE_H as H,
    NAMEPLATE_THICK as THICK,
    NAMEPLATE_CHAMFER as CHAMFER,
)
from spec.paths import ROOT, DIR_BRAND as BRAND_DIR, DIR_NAMEPLATE as OUT_DIR

OUT_DIR.mkdir(parents=True, exist_ok=True)
BRAND_DIR.mkdir(parents=True, exist_ok=True)
T_MARGIN = 0.85
C_INNER = CHAMFER - 0.35  # 2.15 mm
DIV_X = 22.0
SPIDER_CX = 11.425
SPIDER_H = 12.6

# High-res mask scale for exact spider boundary sealing & web clipping
MASK_S = 40.0  # 40 px / mm -> 2400 x 640
MW, MH = int(W * MASK_S), int(H * MASK_S)


# ==============================================================================
# 1. Pure-NumPy Sub-Pixel Marching Squares + RDP Contour Vectorizer
# ==============================================================================
def _rdp(pts: List[Tuple[float, float]], eps: float) -> List[Tuple[float, float]]:
    """Iterative Ramer-Douglas-Peucker simplification for an open polyline."""
    if len(pts) <= 2:
        return pts
    keep = np.zeros(len(pts), dtype=bool)
    keep[0] = True
    keep[-1] = True
    stack = [(0, len(pts) - 1)]
    eps2 = eps * eps
    while stack:
        i0, i1 = stack.pop()
        if i1 <= i0 + 1:
            continue
        x0, y0 = pts[i0]
        x1, y1 = pts[i1]
        dx, dy = x1 - x0, y1 - y0
        seg_len2 = dx * dx + dy * dy
        max_d2 = -1.0
        idx = -1
        for k in range(i0 + 1, i1):
            px, py = pts[k]
            if seg_len2 < 1e-12:
                d2 = (px - x0) ** 2 + (py - y0) ** 2
            else:
                t = ((px - x0) * dx + (py - y0) * dy) / seg_len2
                t = max(0.0, min(1.0, t))
                qx, qy = x0 + t * dx, y0 + t * dy
                d2 = (px - qx) ** 2 + (py - qy) ** 2
            if d2 > max_d2:
                max_d2 = d2
                idx = k
        if max_d2 > eps2 and idx != -1:
            keep[idx] = True
            stack.append((i0, idx))
            stack.append((idx, i1))
    return [pts[i] for i in range(len(pts)) if keep[i]]


def simplify_closed_loop(pts: List[Tuple[float, float]], eps: float) -> List[Tuple[float, float]]:
    """RDP simplification for a closed polygon loop (splits at farthest antipodal vertices)."""
    if len(pts) <= 4:
        return pts
    arr = np.asarray(pts, dtype=np.float64)
    # Pick start vertex farthest from centroid for deterministic corner preservation
    c = arr.mean(axis=0)
    i0 = int(np.argmax(np.sum((arr - c) ** 2, axis=1)))
    # Pick antipodal vertex farthest from pts[i0]
    i1 = int(np.argmax(np.sum((arr - arr[i0]) ** 2, axis=1)))
    if i0 == i1:
        return pts
    if i0 > i1:
        i0, i1 = i1, i0
    seg1 = _rdp(pts[i0 : i1 + 1], eps)
    seg2 = _rdp(pts[i1:] + pts[: i0 + 1], eps)
    merged = seg1[:-1] + seg2[:-1]
    return merged if len(merged) >= 3 else pts


def polygon_signed_area(pts: List[Tuple[float, float]]) -> float:
    a = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return 0.5 * a


def trace_contours_marching_squares(
    field: np.ndarray,
    level: float = 0.5,
    rdp_eps: float = 0.55,
    min_area: float = 6.0,
) -> List[List[Tuple[float, float]]]:
    """
    Sub-pixel Marching Squares contour extraction on a 2D float scalar field.
    Returns closed loops in pixel coordinates (x=col, y=row), with interior on the right.
    """
    # Pad by 1 zero pixel on all sides so every contour is strictly closed
    F = np.pad(field.astype(np.float32), 1, mode="constant", constant_values=0.0)
    rows, cols = F.shape

    tl = F[:-1, :-1] >= level
    tr = F[:-1, 1:] >= level
    br = F[1:, 1:] >= level
    bl = F[1:, :-1] >= level
    cases = tl.astype(np.uint8) | (tr.astype(np.uint8) << 1) | (br.astype(np.uint8) << 2) | (bl.astype(np.uint8) << 3)

    active_r, active_c = np.where((cases > 0) & (cases < 15))

    def interp(v1: float, v2: float) -> float:
        denom = v2 - v1
        if abs(denom) < 1e-8:
            return 0.5
        return float(np.clip((level - v1) / denom, 0.0, 1.0))

    # Map directed edge-key -> next edge-key, and edge-key -> (x, y) in unpadded image coords
    next_edge: Dict[Tuple[str, int, int], Tuple[str, int, int]] = {}
    edge_pos: Dict[Tuple[str, int, int], Tuple[float, float]] = {}

    def get_edge(r: int, c: int, side: str) -> Tuple[str, int, int]:
        if side == "T":
            key = ("H", r, c)
            if key not in edge_pos:
                t = interp(F[r, c], F[r, c + 1])
                edge_pos[key] = (c - 1.0 + t, r - 1.0)
            return key
        if side == "B":
            key = ("H", r + 1, c)
            if key not in edge_pos:
                t = interp(F[r + 1, c], F[r + 1, c + 1])
                edge_pos[key] = (c - 1.0 + t, r)
            return key
        if side == "L":
            key = ("V", r, c)
            if key not in edge_pos:
                t = interp(F[r, c], F[r + 1, c])
                edge_pos[key] = (c - 1.0, r - 1.0 + t)
            return key
        # "R"
        key = ("V", r, c + 1)
        if key not in edge_pos:
            t = interp(F[r, c + 1], F[r + 1, c + 1])
            edge_pos[key] = (float(c), r - 1.0 + t)
        return key

    simple_table = {
        1: [("T", "L")],
        2: [("R", "T")],
        3: [("R", "L")],
        4: [("B", "R")],
        6: [("B", "T")],
        7: [("B", "L")],
        8: [("L", "B")],
        9: [("T", "B")],
        11: [("R", "B")],
        12: [("L", "R")],
        13: [("T", "R")],
        14: [("L", "T")],
    }

    for r, c in zip(active_r.tolist(), active_c.tolist()):
        idx = int(cases[r, c])
        if idx == 5:
            vc = 0.25 * (F[r, c] + F[r, c + 1] + F[r + 1, c + 1] + F[r + 1, c])
            segs = [("T", "R"), ("B", "L")] if vc >= level else [("T", "L"), ("B", "R")]
        elif idx == 10:
            vc = 0.25 * (F[r, c] + F[r, c + 1] + F[r + 1, c + 1] + F[r + 1, c])
            segs = [("R", "B"), ("L", "T")] if vc >= level else [("R", "T"), ("L", "B")]
        else:
            segs = simple_table[idx]
        for s_in, s_out in segs:
            k_in = get_edge(r, c, s_in)
            k_out = get_edge(r, c, s_out)
            next_edge[k_in] = k_out

    visited = set()
    loops: List[List[Tuple[float, float]]] = []
    for start_key in list(next_edge.keys()):
        if start_key in visited:
            continue
        chain = []
        curr = start_key
        while curr is not None and curr not in visited:
            visited.add(curr)
            chain.append(edge_pos[curr])
            curr = next_edge.get(curr)
            if curr == start_key:
                break
        if len(chain) >= 3 and abs(polygon_signed_area(chain)) >= min_area:
            simp = simplify_closed_loop(chain, eps=rdp_eps)
            if len(simp) >= 3 and abs(polygon_signed_area(simp)) >= min_area:
                loops.append(simp)
    return loops


def load_symmetric_logo_field(img_path: Path) -> np.ndarray:
    """Load gold-on-charcoal master logo, threshold cleanly, crop, and mirror L/R symmetrically."""
    im = Image.open(img_path).convert("RGB")
    arr = np.array(im, dtype=np.float32)
    field = np.clip((arr[:, :, 0] - 48.0) / 135.0, 0.0, 1.0)
    ys, xs = np.where(field > 0.35)
    y0, y1, x0, x1 = int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())
    crop = field[y0 : y1 + 1, x0 : x1 + 1].copy()
    cw = crop.shape[1]
    half = cw // 2
    crop[:, cw - half :] = crop[:, :half][:, ::-1]
    return crop


def export_standalone_logo_svg(img_path: Path, out_svg: Path, title: str, fill_color: str = "#111827") -> int:
    """Vectorize a master logo JPG into a clean 1000x1000 scalable SVG (<path fill-rule='evenodd'>)."""
    crop = load_symmetric_logo_field(img_path)
    loops = trace_contours_marching_squares(crop, level=0.48, rdp_eps=0.55, min_area=12.0)

    ch, cw = crop.shape
    canvas = 1000.0
    margin = 70.0
    scale = min((canvas - 2 * margin) / cw, (canvas - 2 * margin) / ch)
    ox = (canvas - cw * scale) * 0.5
    oy = (canvas - ch * scale) * 0.5

    d_parts = []
    for lp in loops:
        coords = [(ox + x * scale, oy + y * scale) for x, y in lp]
        seg = f"M {coords[0][0]:.2f},{coords[0][1]:.2f} " + " ".join(
            f"L {x:.2f},{y:.2f}" for x, y in coords[1:]
        ) + " Z"
        d_parts.append(seg)

    dwg = svgwrite.Drawing(
        str(out_svg),
        size=("1000px", "1000px"),
        viewBox="0 0 1000 1000",
    )
    dwg.set_desc(title=title)
    dwg.add(dwg.path(d=" ".join(d_parts), fill=fill_color, fill_rule="evenodd"))
    dwg.save()
    return len(loops)


# ==============================================================================
# 2. Exact TrueType Font Outliner via fontTools (Zero Font Dependency!)
# ==============================================================================
class FlattenPolyPen(BasePen):
    """Flattens TrueType quadratic & cubic glyph outlines into crisp closed polygons."""

    def __init__(self, glyphSet, curve_steps: int = 10):
        super().__init__(glyphSet)
        self.curve_steps = curve_steps
        self.contours: List[List[Tuple[float, float]]] = []
        self._curr: List[Tuple[float, float]] = []

    def _moveTo(self, pt):
        if len(self._curr) >= 3:
            self.contours.append(self._curr)
        self._curr = [(float(pt[0]), float(pt[1]))]

    def _lineTo(self, pt):
        p = (float(pt[0]), float(pt[1]))
        if not self._curr or (abs(p[0] - self._curr[-1][0]) > 1e-6 or abs(p[1] - self._curr[-1][1]) > 1e-6):
            self._curr.append(p)

    def _qCurveToOne(self, pt1, pt2):
        p0 = self._curr[-1]
        p1 = (float(pt1[0]), float(pt1[1]))
        p2 = (float(pt2[0]), float(pt2[1]))
        for i in range(1, self.curve_steps + 1):
            t = i / self.curve_steps
            mt = 1.0 - t
            qx = mt * mt * p0[0] + 2.0 * mt * t * p1[0] + t * t * p2[0]
            qy = mt * mt * p0[1] + 2.0 * mt * t * p1[1] + t * t * p2[1]
            self._curr.append((qx, qy))

    def _curveToOne(self, pt1, pt2, pt3):
        p0 = self._curr[-1]
        p1 = (float(pt1[0]), float(pt1[1]))
        p2 = (float(pt2[0]), float(pt2[1]))
        p3 = (float(pt3[0]), float(pt3[1]))
        for i in range(1, self.curve_steps + 1):
            t = i / self.curve_steps
            mt = 1.0 - t
            qx = (mt ** 3) * p0[0] + 3 * (mt ** 2) * t * p1[0] + 3 * mt * (t ** 2) * p2[0] + (t ** 3) * p3[0]
            qy = (mt ** 3) * p0[1] + 3 * (mt ** 2) * t * p1[1] + 3 * mt * (t ** 2) * p2[1] + (t ** 3) * p3[1]
            self._curr.append((qx, qy))

    def _closePath(self):
        if len(self._curr) >= 3:
            if abs(self._curr[0][0] - self._curr[-1][0]) < 1e-6 and abs(self._curr[0][1] - self._curr[-1][1]) < 1e-6:
                self._curr.pop()
            if len(self._curr) >= 3:
                self.contours.append(self._curr)
        self._curr = []

    def _endPath(self):
        self._closePath()


def outline_text_mm(
    font_path: str,
    text: str,
    size_mm: float,
    x0_mm: float,
    y0_mm: float,
    asc_mm: float,
    shear: float = 0.0,
    shear_yc_mm: float = 5.6,
    rdp_eps_mm: float = 0.008,
) -> List[List[Tuple[float, float]]]:
    """
    Convert a string into exact closed vector polygons in top-down plate mm coordinates,
    matching PIL's (x0, y0) placement & optional forward italic shear.
    """
    tt = TTFont(font_path)
    upem = float(tt["head"].unitsPerEm)
    cmap = tt.getBestCmap()
    glyph_set = tt.getGlyphSet()
    hmtx = tt["hmtx"].metrics
    scale = size_mm / upem
    y_base = y0_mm + asc_mm

    all_polys: List[List[Tuple[float, float]]] = []
    cursor_u = 0.0
    for ch in text:
        gname = cmap.get(ord(ch))
        if gname is None:
            continue
        pen = FlattenPolyPen(glyph_set, curve_steps=10)
        glyph_set[gname].draw(pen)
        for cont in pen.contours:
            pts = []
            for gx, gy in cont:
                x = x0_mm + (cursor_u + gx) * scale
                y = y_base - gy * scale
                if abs(shear) > 1e-9:
                    x = x - shear * (y - shear_yc_mm)
                pts.append((x, y))
            pts = simplify_closed_loop(pts, eps=rdp_eps_mm)
            if len(pts) >= 3:
                all_polys.append(pts)
        cursor_u += float(hmtx[gname][0])
    tt.close()
    return all_polys


# ==============================================================================
# 3. SPINE-75 V4-C Geometry Builders (Outer Cut, Deep Fill, Shallow Clipped Web)
# ==============================================================================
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


def point_in_spider_bay_mm(x: float, y: float) -> bool:
    if x < T_MARGIN or x > DIV_X or y < T_MARGIN or y > (H - T_MARGIN):
        return False
    # TL chamfer: (x - T_MARGIN) + (y - T_MARGIN) >= C_INNER
    if (x - T_MARGIN) + (y - T_MARGIN) < C_INNER:
        return False
    # BL chamfer: (x - T_MARGIN) + (H - T_MARGIN - y) >= C_INNER
    if (x - T_MARGIN) + ((H - T_MARGIN) - y) < C_INNER:
        return False
    return True


def ray_to_bay_wall_mm(ox: float, oy: float, deg: float) -> Tuple[Tuple[float, float], float]:
    rad = math.radians(deg)
    dx, dy = math.cos(rad), math.sin(rad)
    best_t = 1e9
    if abs(dx) > 1e-9:
        for xb in (T_MARGIN, DIV_X):
            t = (xb - ox) / dx
            if t > 1e-5:
                best_t = min(best_t, t)
    if abs(dy) > 1e-9:
        for yb in (T_MARGIN, H - T_MARGIN):
            t = (yb - oy) / dy
            if t > 1e-5:
                best_t = min(best_t, t)
    if abs(dx + dy) > 1e-9:
        t = (2.0 * T_MARGIN + C_INNER - ox - oy) / (dx + dy)
        if t > 1e-5:
            best_t = min(best_t, t)
    if abs(dx - dy) > 1e-9:
        t = (2.0 * T_MARGIN + C_INNER - H - ox + oy) / (dx - dy)
        if t > 1e-5:
            best_t = min(best_t, t)
    return (ox + dx * best_t, oy + dy * best_t), best_t


def build_sealed_spider_mask(v2b_crop: np.ndarray) -> np.ndarray:
    """
    Reproduce the exact V4-C sealed spider silhouette mask (40 px/mm) so analytical web vectors
    clip flush against the deep-engraved outer edges with zero speckles inside carapace/leg armpits.
    """
    target_h = int(SPIDER_H * MASK_S)
    target_w = int(round(target_h * (v2b_crop.shape[1] / v2b_crop.shape[0])))
    v2b_im = Image.fromarray((v2b_crop * 255).astype(np.uint8), mode="L").resize(
        (target_w, target_h), Image.Resampling.LANCZOS
    )
    v2b_u8 = np.clip((np.array(v2b_im, dtype=np.float32) - 95.0) * 2.6, 0, 255).astype(np.uint8)
    sp_only = Image.new("L", (MW, MH), 0)
    vx_pos = int(round(SPIDER_CX * MASK_S - target_w / 2.0))
    vy_pos = int(round(8.0 * MASK_S - target_h / 2.0))
    sp_only.paste(Image.fromarray(v2b_u8, mode="L"), (vx_pos, vy_pos))

    sp_arr = (np.array(sp_only, dtype=np.float32) > 90).astype(np.uint8) * 255
    half_im = Image.fromarray(sp_arr, mode="L").resize((MW // 2, MH // 2), Image.Resampling.BILINEAR)
    closed = half_im.filter(ImageFilter.MaxFilter(23)).filter(ImageFilter.MinFilter(23))
    comb = np.maximum(np.array(half_im, dtype=np.uint8), np.array(closed, dtype=np.uint8))
    mask_full = Image.fromarray(comb, mode="L").resize((MW, MH), Image.Resampling.BILINEAR)
    return np.array(mask_full, dtype=np.float32) > 127.0


def build_v4c_raw_web_curves_mm() -> List[List[Tuple[float, float]]]:
    """Generate analytical V4-C spiderweb spokes + concave quadratic silk strands in mm."""
    cx, cy = SPIDER_CX, 9.25
    curves: List[List[Tuple[float, float]]] = []

    def sample_line(p1, p2, step_mm=0.025):
        dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        n = max(4, int(math.ceil(dist / step_mm)))
        return [(p1[0] + (p2[0] - p1[0]) * i / n, p1[1] + (p2[1] - p1[1]) * i / n) for i in range(n + 1)]

    def sample_concave(p1, p2, origin, sag=0.19, step_mm=0.025):
        mx, my = 0.5 * (p1[0] + p2[0]), 0.5 * (p1[1] + p2[1])
        ctrl = (mx + (origin[0] - mx) * sag, my + (origin[1] - my) * sag)
        approx_len = math.hypot(ctrl[0] - p1[0], ctrl[1] - p1[1]) + math.hypot(p2[0] - ctrl[0], p2[1] - ctrl[1])
        n = max(12, int(math.ceil(approx_len / step_mm)))
        pts = []
        for i in range(n + 1):
            t = i / n
            mt = 1.0 - t
            qx = mt * mt * p1[0] + 2.0 * mt * t * ctrl[0] + t * t * p2[0]
            qy = mt * mt * p1[1] + 2.0 * mt * t * ctrl[1] + t * t * p2[1]
            pts.append((qx, qy))
        return pts

    # Verified V4-C anatomical anchor nodes on right half (dx_mm, y_mm, outward deg)
    right_anchors = [
        (3.88,  3.75, -34.0),  # Horn outer elbow
        (3.28,  6.85, -17.0),  # Horn base / shoulder
        (3.20,  8.95,  +1.0),  # Leg 1 outer bend
        (3.30, 12.25, +16.5),  # Leg 3 outer arch
        (1.85, 13.65, +31.0),  # Leg 4 bottom claw
    ]

    tier_dists = [
        (1.65, 1.65, 1.65, 1.65, 1.75),
        (3.75, 3.85, 3.90, 3.80, 3.85),
        (6.10, 6.25, 6.35, 6.20, 6.10),
    ]

    for side in (-1.0, +1.0):
        tethers = []
        for dx_mm, y_mm, deg_r in right_anchors:
            ax = SPIDER_CX + side * dx_mm
            ay = y_mm
            deg = deg_r if side > 0 else (180.0 - deg_r)
            p_end, _ = ray_to_bay_wall_mm(ax, ay, deg)
            curves.append(sample_line((ax, ay), p_end))
            tethers.append(((ax, ay), p_end, deg))

        for dists in tier_dists:
            pts = []
            for ((ax, ay), _, deg), d_mm in zip(tethers, dists):
                rad = math.radians(deg)
                pts.append((ax + math.cos(rad) * d_mm, ay + math.sin(rad) * d_mm))
            for i in range(len(pts) - 1):
                curves.append(sample_concave(pts[i], pts[i + 1], (cx, cy), sag=0.19))

    # V4-C signature bridges meeting at exact spiderweb knots:
    # 1) Horn-to-horn inner catenary bridge
    curves.append(sample_concave((SPIDER_CX - 3.88, 3.75), (SPIDER_CX + 3.88, 3.75), (cx, 9.10), sag=0.22))

    # 2) Upper canopy arc meeting Tier-1's exact knot (d=1.65mm) on both horn-elbow tethers
    d_top = 1.65
    p_top_L = (SPIDER_CX - 3.88 + math.cos(math.radians(214.0)) * d_top, 3.75 + math.sin(math.radians(214.0)) * d_top)
    p_top_R = (SPIDER_CX + 3.88 + math.cos(math.radians(-34.0)) * d_top, 3.75 + math.sin(math.radians(-34.0)) * d_top)
    curves.append(sample_concave(p_top_L, p_top_R, (cx, 9.10), sag=0.17))

    # 3) Bottom claw anchor silk meeting Tier-1's exact knot (d=1.75mm) on both Leg-4 tethers
    d_bot = 1.75
    p_bot_L = (SPIDER_CX - 1.85 + math.cos(math.radians(149.0)) * d_bot, 13.65 + math.sin(math.radians(149.0)) * d_bot)
    p_bot_R = (SPIDER_CX + 1.85 + math.cos(math.radians(31.0)) * d_bot, 13.65 + math.sin(math.radians(31.0)) * d_bot)
    curves.append(sample_concave(p_bot_L, p_bot_R, (cx, 9.25), sag=0.13))

    return curves


def clip_web_curves_mm(
    raw_curves: List[List[Tuple[float, float]]],
    seal_mask: np.ndarray,
) -> List[List[Tuple[float, float]]]:
    """Clip sampled web polylines strictly inside bay wall & outside sealed spider silhouette."""

    def is_visible(x: float, y: float) -> bool:
        if not point_in_spider_bay_mm(x, y):
            return False
        px = int(round(x * MASK_S))
        py = int(round(y * MASK_S))
        if px < 0 or px >= MW or py < 0 or py >= MH:
            return False
        return not bool(seal_mask[py, px])

    def bisect_edge(p_in: Tuple[float, float], p_out: Tuple[float, float]) -> Tuple[float, float]:
        lo, hi = 0.0, 1.0
        for _ in range(8):
            mid = 0.5 * (lo + hi)
            mx = p_in[0] + (p_out[0] - p_in[0]) * mid
            my = p_in[1] + (p_out[1] - p_in[1]) * mid
            if is_visible(mx, my):
                lo = mid
            else:
                hi = mid
        return (p_in[0] + (p_out[0] - p_in[0]) * lo, p_in[1] + (p_out[1] - p_in[1]) * lo)

    clipped: List[List[Tuple[float, float]]] = []
    for curve in raw_curves:
        vis = [is_visible(x, y) for x, y in curve]
        seg: List[Tuple[float, float]] = []
        for i in range(len(curve)):
            if vis[i]:
                if i > 0 and not vis[i - 1]:
                    seg = [bisect_edge(curve[i], curve[i - 1]), curve[i]]
                else:
                    seg.append(curve[i])
            else:
                if i > 0 and vis[i - 1]:
                    seg.append(bisect_edge(curve[i - 1], curve[i]))
                    if len(seg) >= 2:
                        simp = _rdp(seg, eps=0.008)
                        if math.hypot(simp[-1][0] - simp[0][0], simp[-1][1] - simp[0][1]) >= 0.08 or len(simp) > 2:
                            clipped.append(simp)
                    seg = []
        if len(seg) >= 2:
            simp = _rdp(seg, eps=0.008)
            if math.hypot(simp[-1][0] - simp[0][0], simp[-1][1] - simp[0][1]) >= 0.08 or len(simp) > 2:
                clipped.append(simp)
    return clipped


def build_all_nameplate_geometry():
    """Build exact millimeter geometry for all SPINE-75 V4-C layers."""
    v2b_crop = load_symmetric_logo_field(BRAND_DIR / "macracantha_v2b_heavy_armor.jpg")
    seal_mask = build_sealed_spider_mask(v2b_crop)

    # 1. Outer cut contour (60 x 16 mm, C2.5)
    cut_outer = chamfer_rect_pts(0.0, 0.0, W, H, CHAMFER)

    # 2. Shallow engrave layer (~15% power): inner hairline frame + divider + V4-C clipped spiderweb
    inner_frame = chamfer_rect_pts(T_MARGIN, T_MARGIN, W - 2 * T_MARGIN, H - 2 * T_MARGIN, C_INNER)
    divider_line = [(DIV_X, T_MARGIN), (DIV_X, H - T_MARGIN)]
    web_polylines = clip_web_curves_mm(build_v4c_raw_web_curves_mm(), seal_mask)

    # 3. Deep engrave layer (~75% power): closed vector polygons (fill-rule evenodd)
    # 3a. V2-B Spider traced contours mapped exactly to (SPIDER_CX, 8.0), height = 12.6 mm
    ch, cw = v2b_crop.shape
    target_h = SPIDER_H
    target_w = target_h * (cw / ch)
    vx0 = SPIDER_CX - target_w * 0.5
    vy0 = 8.0 - target_h * 0.5
    sp_loops_px = trace_contours_marching_squares(v2b_crop, level=0.48, rdp_eps=0.55, min_area=12.0)
    spider_polys = [
        [(vx0 + x * (target_w / cw), vy0 + y * (target_h / ch)) for x, y in lp]
        for lp in sp_loops_px
    ]

    # 3b. Typography outlined straight from TrueType fonts (zero font dependency!)
    text_polys: List[List[Tuple[float, float]]] = []
    # SPINE-75 (Impact 7.9mm, forward shear +0.16 around yc=5.6mm)
    text_polys += outline_text_mm(
        "C:/Windows/Fonts/impact.ttf", "SPINE-75",
        size_mm=7.9, x0_mm=25.6, y0_mm=1.80, asc_mm=7.975,
        shear=0.16, shear_yc_mm=5.6,
    )
    # Horizontal accent bar below SPINE-75
    text_polys.append([(24.4, 10.35), (49.2, 10.35), (49.2, 10.75), (24.4, 10.75)])
    # MK.I + underline
    text_polys += outline_text_mm(
        "C:/Windows/Fonts/consolab.ttf", "MK.I",
        size_mm=1.65, x0_mm=53.4, y0_mm=2.25, asc_mm=1.250,
    )
    text_polys.append([(53.2, 4.15), (57.4, 4.15), (57.4, 4.42), (53.2, 4.42)])
    # Bottom sub-line
    text_polys += outline_text_mm(
        "C:/Windows/Fonts/consolab.ttf", "MACRACANTHA // 16U SPLIT",
        size_mm=1.72, x0_mm=24.4, y0_mm=11.75, asc_mm=1.275,
    )
    # Chamfered inverted 1/1 bespoke stamp (outer filled polygon + inner 1/1 cutouts!)
    badge_outer = [
        (51.1, 10.95), (57.8, 10.95),
        (57.8, 13.45), (56.9, 14.35),
        (50.2, 14.35), (50.2, 11.85),
    ]
    badge_polys = [badge_outer] + outline_text_mm(
        "C:/Windows/Fonts/arialbd.ttf", "1/1",
        size_mm=2.45, x0_mm=52.3, y0_mm=11.25, asc_mm=2.225,
    )

    return {
        "cut_outer": cut_outer,
        "inner_frame": inner_frame,
        "divider_line": divider_line,
        "web_polylines": web_polylines,
        "spider_polys": spider_polys,
        "text_polys": text_polys,
        "badge_polys": badge_polys,
    }


# ==============================================================================
# 4. Exporters: Layered DXF, 1:1 mm Laser SVG, and Watertight 3D STL
# ==============================================================================
def export_spine75_dxf(geom: dict) -> Path:
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    msp = doc.modelspace()

    doc.layers.add("CUT_OUTER", color=1)           # Red: 60x16mm C2.5 cut outline
    doc.layers.add("ENGRAVE_SHALLOW", color=5)     # Blue: ~15% power shallow line score (frame + divider + V4-C web)
    doc.layers.add("ENGRAVE_DEEP", color=7)        # Black/White: ~75% power deep fill (outlined spider + text + 1/1)
    doc.layers.add("REAR_MAGNET_POCKET", color=4)  # Cyan: backside Ø6.2 x 2.0mm magnet counterbore at (46, 8)
    doc.layers.add("NOTES", color=8)

    def to_dxf(pts: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
        return [(round(x, 4), round(H - y, 4)) for x, y in pts]

    # 1. CUT_OUTER
    msp.add_lwpolyline(to_dxf(geom["cut_outer"]), close=True, dxfattribs={"layer": "CUT_OUTER"})

    # 2. ENGRAVE_SHALLOW
    msp.add_lwpolyline(to_dxf(geom["inner_frame"]), close=True, dxfattribs={"layer": "ENGRAVE_SHALLOW"})
    p0, p1 = to_dxf(geom["divider_line"])
    msp.add_line(p0, p1, dxfattribs={"layer": "ENGRAVE_SHALLOW"})
    for pl in geom["web_polylines"]:
        msp.add_lwpolyline(to_dxf(pl), close=False, dxfattribs={"layer": "ENGRAVE_SHALLOW"})

    # 3. ENGRAVE_DEEP (100% closed vector polylines — LightBurn/RDWorks Fill mode auto-handles evenodd holes!)
    for poly in geom["spider_polys"] + geom["text_polys"] + geom["badge_polys"]:
        msp.add_lwpolyline(to_dxf(poly), close=True, dxfattribs={"layer": "ENGRAVE_DEEP"})

    # 4. REAR_MAGNET_POCKET (backside Ø6.2mm at X=46.0, Y=8.0 -> Cartesian (46.0, 8.0))
    msp.add_circle((46.0, H / 2.0), radius=3.1, dxfattribs={"layer": "REAR_MAGNET_POCKET"})

    # 5. NOTES (placed cleanly below plate at y = -4..-8mm)
    notes = [
        "SPINE-75 AMERICAN CHERRY WOOD MAGNETIC NAMEPLATE (V4-C FINAL) | 60.0 x 16.0 x 3.0 mm | C2.5 x 45 deg",
        "CUT_OUTER (Red): Laser cut 3.0mm Cherry Wood | ENGRAVE_SHALLOW (Blue): ~15% line score | ENGRAVE_DEEP (White): ~75% fill",
        "REAR_MAGNET_POCKET (Cyan): Backside CO2 laser shallow-engrave Dia 6.2 x Depth 1.0mm at (X=46.0, Y=8.0mm) for Dia 6x1.0mm magnet",
    ]
    for idx, line in enumerate(notes):
        t = msp.add_text(line, dxfattribs={"height": 1.1, "layer": "NOTES"})
        t.set_placement((0.0, -3.5 - idx * 2.0))

    out_path = OUT_DIR / "SPINE75_cherry_60x16x3mm.dxf"
    doc.saveas(out_path)
    return out_path


def export_spine75_svg(geom: dict) -> Path:
    """
    Export true 1:1 physical-millimeter layered laser SVG (60mm x 16mm, viewBox 0 0 60 16).
    Direct import into LightBurn / CorelDRAW / Illustrator preserves exact 1:1 mm scale & layers!
    """
    out_path = OUT_DIR / "SPINE75_cherry_60x16x3mm.svg"
    dwg = svgwrite.Drawing(
        str(out_path),
        size=(f"{W}mm", f"{H}mm"),
        viewBox=f"0 0 {W} {H}",
    )
    dwg.set_desc(
        title="SPINE-75 Cherry Wood Nameplate V4-C (60.0x16.0x3.0mm, 1:1 mm Laser Vector)",
        desc="Layers: CUT_OUTER (#ef4444), ENGRAVE_SHALLOW (#2563eb, 15% line), ENGRAVE_DEEP (#111827, 75% fill), REAR_MAGNET_POCKET (#0891b2 dashed)",
    )

    def polys_to_path_d(polys: List[List[Tuple[float, float]]]) -> str:
        parts = []
        for lp in polys:
            parts.append(
                f"M {lp[0][0]:.3f},{lp[0][1]:.3f} "
                + " ".join(f"L {x:.3f},{y:.3f}" for x, y in lp[1:])
                + " Z"
            )
        return " ".join(parts)

    # Layer 1: ENGRAVE_DEEP (filled dark paths with evenodd rule for armor cutouts & inverted 1/1)
    g_deep = dwg.add(dwg.g(id="ENGRAVE_DEEP", fill="#111827", stroke="none"))
    g_deep.add(dwg.path(d=polys_to_path_d(geom["spider_polys"]), fill_rule="evenodd"))
    g_deep.add(dwg.path(d=polys_to_path_d(geom["text_polys"]), fill_rule="evenodd"))
    g_deep.add(dwg.path(d=polys_to_path_d(geom["badge_polys"]), fill_rule="evenodd"))

    # Layer 2: ENGRAVE_SHALLOW (fine line score)
    g_sh = dwg.add(
        dwg.g(
            id="ENGRAVE_SHALLOW",
            fill="none",
            stroke="#2563eb",
            stroke_linecap="round",
            stroke_linejoin="round",
        )
    )
    g_sh.add(dwg.polygon([(round(x, 3), round(y, 3)) for x, y in geom["inner_frame"]], stroke_width="0.20"))
    (dx0, dy0), (dx1, dy1) = geom["divider_line"]
    g_sh.add(dwg.line((round(dx0, 3), round(dy0, 3)), (round(dx1, 3), round(dy1, 3)), stroke_width="0.20"))
    for pl in geom["web_polylines"]:
        g_sh.add(dwg.polyline([(round(x, 3), round(y, 3)) for x, y in pl], stroke_width="0.14"))

    # Layer 3: CUT_OUTER (red cut contour)
    g_cut = dwg.add(dwg.g(id="CUT_OUTER", fill="none", stroke="#ef4444", stroke_width="0.15"))
    g_cut.add(dwg.polygon([(round(x, 3), round(y, 3)) for x, y in geom["cut_outer"]]))

    # Layer 4: REAR_MAGNET_POCKET (reference only — do not front-laser-cut!)
    g_mag = dwg.add(
        dwg.g(
            id="REAR_MAGNET_POCKET",
            fill="none",
            stroke="#0891b2",
            stroke_width="0.12",
            stroke_dasharray="0.6,0.4",
        )
    )
    g_mag.add(dwg.circle(center=(46.0, H / 2.0), r=3.1))

    dwg.save()
    return out_path


def export_spine75_stl() -> Path:
    """
    Generate watertight CNC-grade binary STL of the 60.0 x 16.0 x 3.0 mm cherry wood nameplate:
      - C2.5 x 45 deg mecha corners
      - C0.4 x 45 deg top edge micro-chamfer
      - Watertight Ø6.2 x 1.0 mm rear shallow magnet recess at (X=46.0, Y=8.0, Z=0..1.0mm) for Ø6x1.0mm N52 magnet
    100% drop-in compatible with forehead_right_30deg.stl magnetic seesaw pocket!
    """
    pts_bot = chamfer_rect_pts(0.0, 0.0, W, H, CHAMFER)
    b = 0.4
    pts_top = chamfer_rect_pts(b, b, W - 2 * b, H - 2 * b, CHAMFER - b * 0.414)
    z0, z1, z2 = 0.0, THICK - b, THICK

    mx, my, mr, mdepth = 46.0, H / 2.0, 3.1, 1.0
    n_seg = 48
    tris = []
    n = len(pts_bot)
    cx, cy = W / 2.0, H / 2.0

    def ang(p):
        return math.atan2(p[1] - my, p[0] - mx)

    def circle_pt(theta):
        return (mx + mr * math.cos(theta), my + mr * math.sin(theta))

    # 1. Bottom face with exact Ø6.2mm circular cutout + inner magnet pocket cylinder & ceiling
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

        tris.append(((p2[0], p2[1], z0), (p1[0], p1[1], z0), (c_pts[0][0], c_pts[0][1], z0)))
        for k in range(steps):
            ck, ck1 = c_pts[k], c_pts[k + 1]
            tris.append(((p2[0], p2[1], z0), (ck[0], ck[1], z0), (ck1[0], ck1[1], z0)))
            v00, v10 = (ck1[0], ck1[1], z0), (ck[0], ck[1], z0)
            v11, v01 = (ck[0], ck[1], mdepth), (ck1[0], ck1[1], mdepth)
            tris.append((v00, v10, v11))
            tris.append((v00, v11, v01))
            tris.append(((mx, my, mdepth), (ck1[0], ck1[1], mdepth), (ck[0], ck[1], mdepth)))

    # 2. Outer vertical side wall (z0 -> z1)
    for i in range(n):
        p1, p2 = pts_bot[i], pts_bot[(i + 1) % n]
        tris.append(((p1[0], p1[1], z0), (p2[0], p2[1], z0), (p2[0], p2[1], z1)))
        tris.append(((p1[0], p1[1], z0), (p2[0], p2[1], z1), (p1[0], p1[1], z1)))

    # 3. Top C0.4 bevel skirt (z1 -> z2)
    for i in range(n):
        b1, b2 = pts_bot[i], pts_bot[(i + 1) % n]
        t1, t2 = pts_top[i], pts_top[(i + 1) % n]
        tris.append(((b1[0], b1[1], z1), (b2[0], b2[1], z1), (t2[0], t2[1], z2)))
        tris.append(((b1[0], b1[1], z1), (t2[0], t2[1], z2), (t1[0], t1[1], z2)))

    # 4. Top face (z = z2)
    for i in range(n):
        p1, p2 = pts_top[i], pts_top[(i + 1) % n]
        tris.append(((cx, cy, z2), (p1[0], p1[1], z2), (p2[0], p2[1], z2)))

    out_path = OUT_DIR / "SPINE75_cherry_60x16x3mm.stl"
    with open(out_path, "wb") as f:
        header = b"SPINE-75 Cherry Nameplate 60x16x3mm C2.5+C0.4+RearMagnet".ljust(80, b"\x00")
        f.write(header)
        f.write(struct.pack("<I", len(tris)))
        for v1, v2, v3 in tris:
            ux, uy, uz = v2[0] - v1[0], v2[1] - v1[1], v2[2] - v1[2]
            vx, vy, vz = v3[0] - v1[0], v3[1] - v1[1], v3[2] - v1[2]
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            mag = (nx * nx + ny * ny + nz * nz) ** 0.5 or 1.0
            f.write(struct.pack("<12fH", nx / mag, ny / mag, nz / mag, *v1, *v2, *v3, 0))
    return out_path


def run():
    n_v2a = export_standalone_logo_svg(
        BRAND_DIR / "macracantha_v2a_sym.jpg",
        BRAND_DIR / "macracantha_v2a_sym.svg",
        "Macracantha arcuata Mecha Crest V2-A (Laser Symmetric)",
    )
    n_v2b = export_standalone_logo_svg(
        BRAND_DIR / "macracantha_v2b_heavy_armor.jpg",
        BRAND_DIR / "macracantha_v2b_heavy_armor.svg",
        "Macracantha arcuata Mecha Crest V2-B (Heavy Armor)",
    )

    geom = build_all_nameplate_geometry()
    p_dxf = export_spine75_dxf(geom)
    p_svg = export_spine75_svg(geom)
    p_stl = export_spine75_stl()

    print("Brand SVG logos exported:")
    print(f"  - {BRAND_DIR / 'macracantha_v2a_sym.svg'} ({n_v2a} closed vector paths)")
    print(f"  - {BRAND_DIR / 'macracantha_v2b_heavy_armor.svg'} ({n_v2b} closed vector paths)")
    print("SPINE-75 V4-C Cherry Nameplate production files exported:")
    print(f"  - {p_dxf}")
    print(f"  - {p_svg}")
    print(f"  - {p_stl}")
    print(
        f"Vector stats: spider_contours={len(geom['spider_polys'])}, "
        f"text_contours={len(geom['text_polys'])}, "
        f"badge_contours={len(geom['badge_polys'])}, "
        f"web_polylines={len(geom['web_polylines'])}"
    )


if __name__ == "__main__":
    run()
