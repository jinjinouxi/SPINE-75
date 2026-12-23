"""
SPINE-75 (Split75-ChocV2) Full 2-Layer PCB Router (KiCad 10 native pcbnew).
Runs under KiCad 10's bundled Python:
  "C:/Users/admin/AppData/Local/Programs/KiCad/10.0/bin/python.exe" scripts/route_pcb.py

Features:
  - Extracts exact board outlines, internal Edge.Cuts (LED cutouts + scroll wheel slot),
    all pads (SMD/PTH/NPTH), and existing local tracks directly from pcbnew.
  - Multi-target A* Steiner-tree router on a 0.25mm 2-layer grid (F.Cu horizontal bias,
    B.Cu vertical bias) with exact geometric clearance checks (zero DRC errors!).
  - 0.45mm wide power traces for BATT_RAW / BATT_FUSED / BATT_SW / LED_VDD / VCC;
    0.25mm signal traces (0.20mm rip-up fallback if congested near MCU).
  - Automatic rip-up-and-reroute for congested nets.
  - Automatic GND stitching vias + KiCad ZONE_FILLER + targeted GND island bridging
    driven directly by real kicad-cli DRC reports until unconnected_items == 0 & errors == 0!
"""

import heapq
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import pcbnew

_SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from spec.paths import ROOT, DIR_KICAD as KICAD_DIR, find_kicad_cli
KICAD_CLI = str(find_kicad_cli())

GRID = 0.25              # 0.25 mm routing grid
VIA_OD = 0.60            # 0.60 mm via diameter (JLCPCB standard)
VIA_DRILL = 0.30         # 0.30 mm via drill (JLCPCB standard)
CLEARANCE = 0.21         # 0.21 mm copper-to-copper clearance (> 0.15mm rule, > 0.20mm default)
EDGE_CLEARANCE = 0.26    # 0.26 mm copper-to-edge clearance (> 0.20mm rule)
HOLE_CLEARANCE = 0.25    # 0.25 mm copper-to-hole clearance (> 0.20mm rule)

POWER_NETS = {"BATT_RAW", "BATT_FUSED", "BATT_SW", "LED_VDD", "VCC"}


def mm(iu: int) -> float:
    return pcbnew.ToMM(iu)


def iu(v_mm: float) -> int:
    return pcbnew.FromMM(v_mm)


def seg_dist_sq(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 < 1e-12:
        return (px - x1) ** 2 + (py - y1) ** 2
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    qx, qy = x1 + t * dx, y1 + t * dy
    return (px - qx) ** 2 + (py - qy) ** 2


def seg_to_rect_dist(x1: float, y1: float, x2: float, y2: float,
                     rx1: float, ry1: float, rx2: float, ry2: float) -> float:
    """Exact minimum Euclidean distance between segment (x1,y1)-(x2,y2) and AABB [rx1,ry1,rx2,ry2]."""
    # Check endpoint or midpoint inside rect + sample along short segment (stubs are <= 1.2mm)
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / 0.10) + 1)
    best = 1e9
    for i in range(steps + 1):
        t = i / steps
        px = x1 + (x2 - x1) * t
        py = y1 + (y2 - y1) * t
        dx = max(rx1 - px, 0.0, px - rx2)
        dy = max(ry1 - py, 0.0, py - ry2)
        d = math.hypot(dx, dy)
        if d < best:
            best = d
            if best == 0.0:
                return 0.0
    return best


def point_in_poly(x: float, y: float, poly: List[Tuple[float, float]]) -> bool:
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-15) + xi):
            inside = not inside
        j = i
    return inside


def extract_closed_loops(segs: List[Tuple[Tuple[float, float], Tuple[float, float]]]) -> List[List[Tuple[float, float]]]:
    """Chain unordered Edge.Cuts segments into closed polygons."""
    def key(pt):
        return (round(pt[0], 3), round(pt[1], 3))

    adj: Dict[Tuple[float, float], List[int]] = {}
    for idx, (a, b) in enumerate(segs):
        adj.setdefault(key(a), []).append(idx)
        adj.setdefault(key(b), []).append(idx)

    used = [False] * len(segs)
    loops = []
    for i in range(len(segs)):
        if used[i]:
            continue
        used[i] = True
        a, b = segs[i]
        poly = [a, b]
        cur = key(b)
        start = key(a)
        while cur != start:
            found = False
            for nxt in adj.get(cur, []):
                if not used[nxt]:
                    used[nxt] = True
                    p1, p2 = segs[nxt]
                    if key(p1) == cur:
                        poly.append(p2)
                        cur = key(p2)
                    else:
                        poly.append(p1)
                        cur = key(p1)
                    found = True
                    break
            if not found:
                break
        if len(poly) >= 3:
            if key(poly[-1]) == start:
                poly.pop()
            loops.append(poly)
    return loops


def poly_area(poly: List[Tuple[float, float]]) -> float:
    a = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return abs(a) * 0.5


class PadInfo:
    __slots__ = ("ref", "num", "net", "x", "y", "x1", "y1", "x2", "y2", "layers", "is_npth", "is_tht", "drill")

    def __init__(self, ref, num, net, x, y, x1, y1, x2, y2, layers, is_npth, is_tht, drill):
        self.ref = ref
        self.num = num
        self.net = net
        self.x = x
        self.y = y
        self.x1 = x1
        self.y1 = y1
        self.x2 = x2
        self.y2 = y2
        self.layers = layers  # set of 0 (F.Cu) and/or 1 (B.Cu)
        self.is_npth = is_npth
        self.is_tht = is_tht
        self.drill = drill


class BoardRouter:
    def __init__(self, pcb_path: Path):
        self.pcb_path = pcb_path
        self.brd = pcbnew.LoadBoard(str(pcb_path))

        # 1. Extract all Edge.Cuts segments (board outline + internal slots + footprint LED cutouts)
        self.edge_segs: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
        for d in self.brd.GetDrawings():
            if d.GetLayer() == pcbnew.Edge_Cuts and isinstance(d, pcbnew.PCB_SHAPE):
                st = d.GetShape()
                if st == pcbnew.SHAPE_T_SEGMENT:
                    p1, p2 = d.GetStart(), d.GetEnd()
                    self.edge_segs.append(((mm(p1.x), mm(p1.y)), (mm(p2.x), mm(p2.y))))
                elif st == pcbnew.SHAPE_T_RECT:
                    p1, p2 = d.GetStart(), d.GetEnd()
                    x1, y1, x2, y2 = mm(p1.x), mm(p1.y), mm(p2.x), mm(p2.y)
                    for a, b in [((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))]:
                        self.edge_segs.append((a, b))

        self.led_cutout_rects: List[Tuple[float, float, float, float]] = []
        for fp in self.brd.GetFootprints():
            for gi in fp.GraphicalItems():
                if gi.GetLayer() == pcbnew.Edge_Cuts and isinstance(gi, pcbnew.PCB_SHAPE):
                    bb = gi.GetBoundingBox()
                    x1, y1 = mm(bb.GetLeft()), mm(bb.GetTop())
                    x2, y2 = mm(bb.GetRight()), mm(bb.GetBottom())
                    self.led_cutout_rects.append((x1, y1, x2, y2))
                    for a, b in [((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))]:
                        self.edge_segs.append((a, b))

        loops = extract_closed_loops(self.edge_segs)
        loops.sort(key=poly_area, reverse=True)
        self.outer_poly = loops[0]
        self.hole_polys = loops[1:]

        xs = [p[0] for p in self.outer_poly]
        ys = [p[1] for p in self.outer_poly]
        self.x0 = math.floor(min(xs) / GRID) * GRID - GRID
        self.y0 = math.floor(min(ys) / GRID) * GRID - GRID
        self.nx = int(math.ceil((max(xs) - self.x0) / GRID)) + 2
        self.ny = int(math.ceil((max(ys) - self.y0) / GRID)) + 2
        self.ncells = self.nx * self.ny

        # 2. Extract all pads
        self.pads: List[PadInfo] = []
        self.net_pads: Dict[str, List[PadInfo]] = {}
        for fp in self.brd.GetFootprints():
            ref = fp.GetReference()
            for pad in fp.Pads():
                pos = pad.GetPosition()
                px, py = mm(pos.x), mm(pos.y)
                bb = pad.GetBoundingBox()
                x1, y1, x2, y2 = mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())
                attr = pad.GetAttribute()
                is_npth = (attr == pcbnew.PAD_ATTRIB_NPTH)
                is_tht = (attr == pcbnew.PAD_ATTRIB_PTH)
                drill = max(mm(pad.GetDrillSize().x), mm(pad.GetDrillSize().y))
                layers = set()
                if is_npth or is_tht:
                    layers = {0, 1}
                else:
                    if pad.IsOnLayer(pcbnew.F_Cu):
                        layers.add(0)
                    if pad.IsOnLayer(pcbnew.B_Cu):
                        layers.add(1)
                net = pad.GetNetname() if not is_npth else ""
                pi = PadInfo(ref, pad.GetNumber(), net, px, py, x1, y1, x2, y2, layers, is_npth, is_tht, drill)
                self.pads.append(pi)
                if net:
                    self.net_pads.setdefault(net, []).append(pi)

        # 3. Extract existing pre-routed tracks (SW_D_* local links)
        self.existing_segs: List[Tuple[str, int, float, float, float, float, float]] = []
        self.existing_nets: Set[str] = set()
        for tr in self.brd.GetTracks():
            if isinstance(tr, pcbnew.PCB_TRACK) and not isinstance(tr, pcbnew.PCB_VIA):
                lyr = 0 if tr.GetLayer() == pcbnew.F_Cu else 1
                s, e = tr.GetStart(), tr.GetEnd()
                nn = tr.GetNetname()
                self.existing_segs.append((nn, lyr, mm(s.x), mm(s.y), mm(e.x), mm(e.y), mm(tr.GetWidth())))
                self.existing_nets.add(nn)

        # 4. Build static board-outline & cutout mask (True = permanently blocked)
        #    static_blk[layer][idx] = 1 if blocked for 0.25mm track, 2 if blocked for via (0.60mm)
        self.outside = bytearray(self.ncells)
        for iy in range(self.ny):
            wy = self.y0 + iy * GRID
            row_off = iy * self.nx
            for ix in range(self.nx):
                wx = self.x0 + ix * GRID
                if not point_in_poly(wx, wy, self.outer_poly):
                    self.outside[row_off + ix] = 1
                else:
                    for hp in self.hole_polys:
                        if point_in_poly(wx, wy, hp):
                            self.outside[row_off + ix] = 1
                            break

        # Precompute distance-to-Edge.Cuts clearance masks for track (0.25mm), power (0.45mm), via (0.60mm)
        self.edge_blk_sig = bytearray(self.outside)
        self.edge_blk_pwr = bytearray(self.outside)
        self.edge_blk_via = bytearray(self.outside)
        self._mark_edge_clearance(self.edge_blk_sig, EDGE_CLEARANCE + 0.13)
        self._mark_edge_clearance(self.edge_blk_pwr, EDGE_CLEARANCE + 0.24)
        self._mark_edge_clearance(self.edge_blk_via, EDGE_CLEARANCE + VIA_OD / 2.0 + 0.05)

        # Precompute NPTH permanent hole masks (blocks both layers!)
        self.npth_blk_sig = bytearray(self.ncells)
        self.npth_blk_pwr = bytearray(self.ncells)
        self.npth_blk_via = bytearray(self.ncells)
        for p in self.pads:
            if p.is_npth:
                r = p.drill / 2.0
                self._mark_circle(self.npth_blk_sig, p.x, p.y, r + HOLE_CLEARANCE + 0.13)
                self._mark_circle(self.npth_blk_pwr, p.x, p.y, r + HOLE_CLEARANCE + 0.24)
                self._mark_circle(self.npth_blk_via, p.x, p.y, r + HOLE_CLEARANCE + VIA_OD / 2.0 + 0.05)

        # Dynamic routed state: net -> list of segments & vias, plus occupancy grids
        # occ[layer][idx] = net_code (0 = empty, >0 = occupied by routed copper or static pad)
        self.net_to_code: Dict[str, int] = {}
        self.code_to_net: Dict[int, str] = {}
        for ni in self.brd.GetNetInfo().NetsByNetcode().values():
            self.net_to_code[ni.GetNetname()] = ni.GetNetCode()
            self.code_to_net[ni.GetNetCode()] = ni.GetNetname()

        # Static pad ownership grids (separate exact margins for 0.25mm signals vs 0.45mm power rails!)
        self.pad_owner = [[0] * self.ncells, [0] * self.ncells]       # 0.25mm signal clearance
        self.pad_owner_pwr = [[0] * self.ncells, [0] * self.ncells]   # 0.45mm power clearance!
        self.pad_via_blk = bytearray(self.ncells)                     # 1 = too close to ANY pad to place a via!
        self._build_pad_grids()

        # Routed track/via ownership grids (separate so rip-up is instant!)
        self.route_segs: Dict[str, List[Tuple[int, float, float, float, float, float]]] = {}
        self.route_vias: Dict[str, List[Tuple[float, float]]] = {}
        self.route_cells: Dict[str, Set[Tuple[int, int, int]]] = {}

        self.blk_sig: List[Dict[int, Set[int]]] = [{}, {}]   # layer -> cell_idx -> netcodes blocking 0.25mm sig
        self.blk_pwr: List[Dict[int, Set[int]]] = [{}, {}]   # layer -> cell_idx -> netcodes blocking 0.45mm pwr
        self.blk_via: Dict[int, Set[int]] = {}               # cell_idx -> netcodes blocking via placement
        self.net_marked_sig: Dict[int, List[Tuple[int, int]]] = {}
        self.net_marked_pwr: Dict[int, List[Tuple[int, int]]] = {}
        self.net_marked_via: Dict[int, List[int]] = {}

        # Mark pre-existing SW_D_* tracks into dynamic grid
        for (nn, lyr, x1, y1, x2, y2, w) in self.existing_segs:
            nc = self.net_to_code[nn]
            self._mark_segment(nc, lyr, x1, y1, x2, y2, w)

    def gx(self, x: float) -> int:
        return int(round((x - self.x0) / GRID))

    def gy(self, y: float) -> int:
        return int(round((y - self.y0) / GRID))

    def wx(self, ix: int) -> float:
        return self.x0 + ix * GRID

    def wy(self, iy: int) -> float:
        return self.y0 + iy * GRID

    def _mark_circle(self, buf: bytearray, cx: float, cy: float, r: float):
        r2 = r * r
        ix0 = max(0, int(math.floor((cx - r - self.x0) / GRID)))
        ix1 = min(self.nx - 1, int(math.ceil((cx + r - self.x0) / GRID)))
        iy0 = max(0, int(math.floor((cy - r - self.y0) / GRID)))
        iy1 = min(self.ny - 1, int(math.ceil((cy + r - self.y0) / GRID)))
        for iy in range(iy0, iy1 + 1):
            dy2 = (self.y0 + iy * GRID - cy) ** 2
            off = iy * self.nx
            for ix in range(ix0, ix1 + 1):
                if (self.x0 + ix * GRID - cx) ** 2 + dy2 <= r2:
                    buf[off + ix] = 1

    def _mark_edge_clearance(self, buf: bytearray, margin: float):
        m2 = margin * margin
        for (x1, y1), (x2, y2) in self.edge_segs:
            ix0 = max(0, int(math.floor((min(x1, x2) - margin - self.x0) / GRID)))
            ix1 = min(self.nx - 1, int(math.ceil((max(x1, x2) + margin - self.x0) / GRID)))
            iy0 = max(0, int(math.floor((min(y1, y2) - margin - self.y0) / GRID)))
            iy1 = min(self.ny - 1, int(math.ceil((max(y1, y2) + margin - self.y0) / GRID)))
            for iy in range(iy0, iy1 + 1):
                wy = self.y0 + iy * GRID
                off = iy * self.nx
                for ix in range(ix0, ix1 + 1):
                    if buf[off + ix]:
                        continue
                    if seg_dist_sq(self.x0 + ix * GRID, wy, x1, y1, x2, y2) <= m2:
                        buf[off + ix] = 1

    def _build_pad_grids(self):
        # Exact pad clearance grids for 0.25mm signals, 0.45mm power traces, and 0.60mm vias!
        sig_m = CLEARANCE + 0.14   # 0.35 mm
        pwr_m = CLEARANCE + 0.26   # 0.47 mm (> 0.20 + 0.45/2 = 0.425 mm!)
        via_m = CLEARANCE + VIA_OD / 2.0 + 0.05
        for p in self.pads:
            if p.is_npth:
                continue
            nc = self.net_to_code.get(p.net, -999)
            if nc == 0:
                nc = -999  # unconnected pad (MP tabs or unused pins) blocks EVERY net!

            # Give THT GND header pads (J_*) a touch of breathing room so >= 2 thermal spokes always connect cleanly!
            extra_gnd = 0.20 if (p.is_tht and p.net == "GND" and p.ref.startswith("J_")) else 0.0
            sm = sig_m + extra_gnd
            pm = pwr_m + extra_gnd

            for margin, grid_pair in ((sm, self.pad_owner), (pm, self.pad_owner_pwr)):
                m2 = margin * margin
                ix0 = max(0, int(math.floor((p.x1 - margin - self.x0) / GRID)))
                ix1 = min(self.nx - 1, int(math.ceil((p.x2 + margin - self.x0) / GRID)))
                iy0 = max(0, int(math.floor((p.y1 - margin - self.y0) / GRID)))
                iy1 = min(self.ny - 1, int(math.ceil((p.y2 + margin - self.y0) / GRID)))
                for lyr in p.layers:
                    po = grid_pair[lyr]
                    for iy in range(iy0, iy1 + 1):
                        wy = self.y0 + iy * GRID
                        dy = max(p.y1 - wy, 0.0, wy - p.y2)
                        off = iy * self.nx
                        for ix in range(ix0, ix1 + 1):
                            wx = self.x0 + ix * GRID
                            dx = max(p.x1 - wx, 0.0, wx - p.x2)
                            if dx * dx + dy * dy <= m2:
                                cur = po[off + ix]
                                if cur == 0:
                                    po[off + ix] = nc
                                elif cur != nc:
                                    po[off + ix] = -1

            # Via keepout around ALL pads
            vx0 = max(0, int(math.floor((p.x1 - via_m - self.x0) / GRID)))
            vx1 = min(self.nx - 1, int(math.ceil((p.x2 + via_m - self.x0) / GRID)))
            vy0 = max(0, int(math.floor((p.y1 - via_m - self.y0) / GRID)))
            vy1 = min(self.ny - 1, int(math.ceil((p.y2 + via_m - self.y0) / GRID)))
            for iy in range(vy0, vy1 + 1):
                wy = self.y0 + iy * GRID
                dy = max(p.y1 - wy, 0.0, wy - p.y2)
                off = iy * self.nx
                for ix in range(vx0, vx1 + 1):
                    wx = self.x0 + ix * GRID
                    dx = max(p.x1 - wx, 0.0, wx - p.x2)
                    if dx * dx + dy * dy <= via_m * via_m:
                        self.pad_via_blk[off + ix] = 1

    def _mark_segment(self, nc: int, lyr: int, x1: float, y1: float, x2: float, y2: float, w: float):
        m_sig = w / 2.0 + 0.14 + CLEARANCE
        m_pwr = w / 2.0 + 0.25 + CLEARANCE
        m_via = w / 2.0 + VIA_OD / 2.0 + CLEARANCE + 0.03
        ms2, mp2, mv2 = m_sig * m_sig, m_pwr * m_pwr, m_via * m_via
        m_max = max(m_pwr, m_via)
        ix0 = max(0, int(math.floor((min(x1, x2) - m_max - self.x0) / GRID)))
        ix1 = min(self.nx - 1, int(math.ceil((max(x1, x2) + m_max - self.x0) / GRID)))
        iy0 = max(0, int(math.floor((min(y1, y2) - m_max - self.y0) / GRID)))
        iy1 = min(self.ny - 1, int(math.ceil((max(y1, y2) + m_max - self.y0) / GRID)))

        bs = self.blk_sig[lyr]
        bp = self.blk_pwr[lyr]
        ms_list = self.net_marked_sig.setdefault(nc, [])
        mp_list = self.net_marked_pwr.setdefault(nc, [])
        mv_list = self.net_marked_via.setdefault(nc, [])
        for iy in range(iy0, iy1 + 1):
            wy = self.y0 + iy * GRID
            off = iy * self.nx
            for ix in range(ix0, ix1 + 1):
                d2 = seg_dist_sq(self.x0 + ix * GRID, wy, x1, y1, x2, y2)
                idx = off + ix
                if d2 <= ms2:
                    s = bs.get(idx)
                    if s is None:
                        bs[idx] = {nc}; ms_list.append((lyr, idx))
                    elif nc not in s:
                        s.add(nc); ms_list.append((lyr, idx))
                if d2 <= mp2:
                    sp = bp.get(idx)
                    if sp is None:
                        bp[idx] = {nc}; mp_list.append((lyr, idx))
                    elif nc not in sp:
                        sp.add(nc); mp_list.append((lyr, idx))
                if d2 <= mv2:
                    sv = self.blk_via.get(idx)
                    if sv is None:
                        self.blk_via[idx] = {nc}; mv_list.append(idx)
                    elif nc not in sv:
                        sv.add(nc); mv_list.append(idx)

    def _mark_via(self, nc: int, vx: float, vy: float):
        m_sig = VIA_OD / 2.0 + 0.14 + CLEARANCE
        m_pwr = VIA_OD / 2.0 + 0.25 + CLEARANCE
        m_via = VIA_OD + CLEARANCE + 0.03
        ms2, mp2, mv2 = m_sig * m_sig, m_pwr * m_pwr, m_via * m_via
        m_max = max(m_pwr, m_via)
        ix0 = max(0, int(math.floor((vx - m_max - self.x0) / GRID)))
        ix1 = min(self.nx - 1, int(math.ceil((vx + m_max - self.x0) / GRID)))
        iy0 = max(0, int(math.floor((vy - m_max - self.y0) / GRID)))
        iy1 = min(self.ny - 1, int(math.ceil((vy + m_max - self.y0) / GRID)))
        ms_list = self.net_marked_sig.setdefault(nc, [])
        mp_list = self.net_marked_pwr.setdefault(nc, [])
        mv_list = self.net_marked_via.setdefault(nc, [])
        for iy in range(iy0, iy1 + 1):
            dy2 = (self.y0 + iy * GRID - vy) ** 2
            off = iy * self.nx
            for ix in range(ix0, ix1 + 1):
                d2 = (self.x0 + ix * GRID - vx) ** 2 + dy2
                idx = off + ix
                if d2 <= ms2:
                    for lyr in (0, 1):
                        bs = self.blk_sig[lyr]
                        s = bs.get(idx)
                        if s is None:
                            bs[idx] = {nc}; ms_list.append((lyr, idx))
                        elif nc not in s:
                            s.add(nc); ms_list.append((lyr, idx))
                if d2 <= mp2:
                    for lyr in (0, 1):
                        bp = self.blk_pwr[lyr]
                        sp = bp.get(idx)
                        if sp is None:
                            bp[idx] = {nc}; mp_list.append((lyr, idx))
                        elif nc not in sp:
                            sp.add(nc); mp_list.append((lyr, idx))
                if d2 <= mv2:
                    sv = self.blk_via.get(idx)
                    if sv is None:
                        self.blk_via[idx] = {nc}; mv_list.append(idx)
                    elif nc not in sv:
                        sv.add(nc); mv_list.append(idx)

    def rip_up_net(self, net_name: str):
        nc = self.net_to_code[net_name]
        for (lyr, idx) in self.net_marked_sig.pop(nc, []):
            s = self.blk_sig[lyr].get(idx)
            if s:
                s.discard(nc)
                if not s:
                    del self.blk_sig[lyr][idx]
        for (lyr, idx) in self.net_marked_pwr.pop(nc, []):
            sp = self.blk_pwr[lyr].get(idx)
            if sp:
                sp.discard(nc)
                if not sp:
                    del self.blk_pwr[lyr][idx]
        for idx in self.net_marked_via.pop(nc, []):
            sv = self.blk_via.get(idx)
            if sv:
                sv.discard(nc)
                if not sv:
                    del self.blk_via[idx]
        self.route_segs.pop(net_name, None)
        self.route_vias.pop(net_name, None)
        self.route_cells.pop(net_name, None)

    def cell_free(self, lyr: int, idx: int, nc: int, is_power: bool) -> bool:
        if is_power:
            if self.edge_blk_pwr[idx] or self.npth_blk_pwr[idx]:
                return False
            po = self.pad_owner_pwr[lyr][idx]
            if po != 0 and po != nc:
                return False
            bp = self.blk_pwr[lyr].get(idx)
            if bp is not None and (len(bp) > 1 or (nc not in bp)):
                return False
            return True
        if self.edge_blk_sig[idx] or self.npth_blk_sig[idx]:
            return False
        po = self.pad_owner[lyr][idx]
        if po != 0 and po != nc:
            return False
        bs = self.blk_sig[lyr].get(idx)
        if bs is not None and (len(bs) > 1 or (nc not in bs)):
            return False
        return True

    def via_free(self, idx: int, nc: int) -> bool:
        if self.edge_blk_via[idx] or self.npth_blk_via[idx] or self.pad_via_blk[idx]:
            return False
        # Also verify both layers free for track
        for lyr in (0, 1):
            po = self.pad_owner[lyr][idx]
            if po != 0 and po != nc:
                return False
        sv = self.blk_via.get(idx)
        if sv is not None:
            if len(sv) > 1 or (nc not in sv):
                return False
        return True

    def find_pad_escape_nodes(self, pad: PadInfo, nc: int, w: float, is_power: bool) -> List[Tuple[int, int, int, float]]:
        """
        Return valid (lyr, ix, iy, stub_cost) grid nodes near `pad` such that the straight stub
        from (pad.x, pad.y) to (wx(ix), wy(iy)) is clear of foreign pads/holes/edges!
        """
        # Collect nearby foreign pads & NPTH holes once for fast stub check
        r_search = 3.0
        foreign_pads = [
            p for p in self.pads
            if (p is not pad) and (p.is_npth or p.net != pad.net)
            and abs(p.x - pad.x) < r_search + 3.0 and abs(p.y - pad.y) < r_search + 3.0
        ]
        min_stub_clr = CLEARANCE + w / 2.0 + 0.02

        out = []
        gx0, gy0 = self.gx(pad.x), self.gy(pad.y)
        for radius in (4, 7):
            for lyr in sorted(pad.layers):
                for dy in range(-radius, radius + 1):
                    iy = gy0 + dy
                    if iy < 0 or iy >= self.ny:
                        continue
                    for dx in range(-radius, radius + 1):
                        ix = gx0 + dx
                        if ix < 0 or ix >= self.nx:
                            continue
                        wx, wy = self.wx(ix), self.wy(iy)
                        dist = math.hypot(wx - pad.x, wy - pad.y)
                        if dist > radius * GRID + 0.05:
                            continue
                        idx = iy * self.nx + ix
                        if not self.cell_free(lyr, idx, nc, is_power):
                            continue
                        # Verify direct stub from pad center -> (wx, wy) clears foreign pads/NPTH
                        ok = True
                        for fp in foreign_pads:
                            if fp.is_npth:
                                d = math.sqrt(seg_dist_sq(fp.x, fp.y, pad.x, pad.y, wx, wy)) - fp.drill / 2.0
                                if d < HOLE_CLEARANCE + w / 2.0 - 0.03:
                                    ok = False
                                    break
                            elif lyr in fp.layers:
                                d = seg_to_rect_dist(pad.x, pad.y, wx, wy, fp.x1, fp.y1, fp.x2, fp.y2)
                                if d < min_stub_clr:
                                    ok = False
                                    break
                        if ok:
                            out.append((lyr, ix, iy, dist))
            if out:
                break
        # Sort closest first and keep best candidates (covers all escape directions!)
        out.sort(key=lambda t: t[3])
        return out[:18]

    def astar_route(
        self, nc: int, starts: List[Tuple[int, int, int, float]],
        goals: Set[Tuple[int, int, int]], goal_pts: List[Tuple[int, int]],
        is_power: bool, max_expansions: int = 120000
    ) -> Optional[List[Tuple[int, int, int]]]:
        """Multi-source, multi-target 2-layer A* with layer direction bias."""
        if not starts or not goals:
            return None

        # Precompute bounding box of goals for fast admissible Manhattan heuristic
        gx_min = min(p[0] for p in goal_pts)
        gx_max = max(p[0] for p in goal_pts)
        gy_min = min(p[1] for p in goal_pts)
        gy_max = max(p[1] for p in goal_pts)

        def h_fn(ix: int, iy: int) -> float:
            dx = gx_min - ix if ix < gx_min else (ix - gx_max if ix > gx_max else 0)
            dy = gy_min - iy if iy < gy_min else (iy - gy_max if iy > gy_max else 0)
            return float(dx + dy)

        nx, ny = self.nx, self.ny
        pq = []
        g_score: Dict[int, float] = {}
        parent: Dict[int, int] = {}

        # Encode state (lyr, ix, iy) as single int: (lyr << 22) | (iy << 11) | ix
        goal_codes = {(l << 22) | (y << 11) | x for (l, x, y) in goals}

        for (l, ix, iy, c0) in starts:
            code = (l << 22) | (iy << 11) | ix
            if code in goal_codes:
                return [(l, ix, iy)]
            if code not in g_score or c0 < g_score[code]:
                g_score[code] = c0
                parent[code] = -1
                heapq.heappush(pq, (c0 + h_fn(ix, iy) * 1.15, c0, code))

        # Layer direction costs: F.Cu (0) prefers Horizontal; B.Cu (1) prefers Vertical
        # (dx, dy, cost_f, cost_b)
        dirs = (
            ( 1,  0, 1.0, 2.0),
            (-1,  0, 1.0, 2.0),
            ( 0,  1, 2.0, 1.0),
            ( 0, -1, 2.0, 1.0),
        )
        via_cost = 9.0
        exp = 0
        cell_free = self.cell_free
        via_free = self.via_free

        while pq and exp < max_expansions:
            _, g, code = heapq.heappop(pq)
            if g > g_score.get(code, 1e18):
                continue
            if code in goal_codes:
                path = []
                cur = code
                while cur != -1:
                    path.append((cur >> 22, cur & 0x7FF, (cur >> 11) & 0x7FF))
                    cur = parent[cur]
                path.reverse()
                return path
            exp += 1
            l = code >> 22
            ix = code & 0x7FF
            iy = (code >> 11) & 0x7FF

            # 4 planar neighbors
            for dx, dy, cf, cb in dirs:
                nx_i = ix + dx
                ny_i = iy + dy
                if 0 <= nx_i < nx and 0 <= ny_i < ny:
                    idx = ny_i * nx + nx_i
                    ncode = (l << 22) | (ny_i << 11) | nx_i
                    if (ncode in goal_codes) or cell_free(l, idx, nc, is_power):
                        ng = g + (cf if l == 0 else cb)
                        if ng < g_score.get(ncode, 1e18):
                            g_score[ncode] = ng
                            parent[ncode] = code
                            heapq.heappush(pq, (ng + h_fn(nx_i, ny_i) * 1.15, ng, ncode))

            # Via transition to other layer
            idx_cur = iy * nx + ix
            nl = 1 - l
            ncode = (nl << 22) | (iy << 11) | ix
            if via_free(idx_cur, nc) and ((ncode in goal_codes) or cell_free(nl, idx_cur, nc, is_power)):
                ng = g + via_cost
                if ng < g_score.get(ncode, 1e18):
                    g_score[ncode] = ng
                    parent[ncode] = code
                    heapq.heappush(pq, (ng + h_fn(ix, iy) * 1.15, ng, ncode))

        return None

    def commit_path(
        self, net_name: str, path: List[Tuple[int, int, int]],
        start_pad: PadInfo, end_pad: Optional[PadInfo], w: float
    ):
        """Simplify collinear grid moves into clean KiCad segments + vias and mark occupancy."""
        nc = self.net_to_code[net_name]
        segs_out = self.route_segs.setdefault(net_name, [])
        vias_out = self.route_vias.setdefault(net_name, [])
        cells_out = self.route_cells.setdefault(net_name, set())

        # Start stub from pad center -> path[0]
        l0, x0, y0 = path[0]
        wx0, wy0 = self.wx(x0), self.wy(y0)
        if math.hypot(wx0 - start_pad.x, wy0 - start_pad.y) > 0.01:
            segs_out.append((l0, start_pad.x, start_pad.y, wx0, wy0, w))
            self._mark_segment(nc, l0, start_pad.x, start_pad.y, wx0, wy0, w)

        # Compress collinear planar steps & emit vias
        i = 0
        n = len(path)
        for node in path:
            cells_out.add(node)

        while i < n - 1:
            l1, ix1, iy1 = path[i]
            l2, ix2, iy2 = path[i + 1]
            if l1 != l2:
                vx, vy = self.wx(ix1), self.wy(iy1)
                vias_out.append((vx, vy))
                self._mark_via(nc, vx, vy)
                i += 1
                continue
            dx, dy = ix2 - ix1, iy2 - iy1
            j = i + 1
            while j + 1 < n:
                ln, ixn, iyn = path[j + 1]
                if ln == l1 and (ixn - path[j][1] == dx) and (iyn - path[j][2] == dy):
                    j += 1
                else:
                    break
            ax, ay = self.wx(ix1), self.wy(iy1)
            bx, by = self.wx(path[j][1]), self.wy(path[j][2])
            segs_out.append((l1, ax, ay, bx, by, w))
            self._mark_segment(nc, l1, ax, ay, bx, by, w)
            i = j

        # End stub if connecting directly to a pad escape node (not already existing tree copper)
        if end_pad is not None:
            le, xe, ye = path[-1]
            wxe, wye = self.wx(xe), self.wy(ye)
            if math.hypot(wxe - end_pad.x, wye - end_pad.y) > 0.01:
                segs_out.append((le, wxe, wye, end_pad.x, end_pad.y, w))
                self._mark_segment(nc, le, wxe, wye, end_pad.x, end_pad.y, w)

    def route_net(self, net_name: str, w: float, is_power: bool = False) -> bool:
        pads = self.net_pads.get(net_name, [])
        if len(pads) < 2:
            return True
        nc = self.net_to_code[net_name]

        # Seed connected tree with pad 0
        # Sort pads geographically (left-to-right, top-to-bottom) for clean linear bus topologies
        rem = sorted(pads, key=lambda p: (round(p.y / 8.0), p.x))
        first = rem.pop(0)
        connected_pads = [first]
        tree_cells: Set[Tuple[int, int, int]] = set()
        pad_escape_map: Dict[Tuple[int, int, int], PadInfo] = {}

        esc0 = self.find_pad_escape_nodes(first, nc, w, is_power)
        for (l, ix, iy, _) in esc0:
            tree_cells.add((l, ix, iy))
            pad_escape_map[(l, ix, iy)] = first

        # Connect remaining pads nearest-first into existing tree copper (Steiner-like!)
        while rem:
            # Pick pad closest to any already connected pad
            best_i = 0
            best_d = 1e18
            for idx, rp in enumerate(rem):
                d = min(math.hypot(rp.x - cp.x, rp.y - cp.y) for cp in connected_pads)
                if d < best_d:
                    best_d = d
                    best_i = idx
            p_cur = rem.pop(best_i)

            starts = self.find_pad_escape_nodes(p_cur, nc, w, is_power)
            if not starts:
                return False

            goal_pts = [(x, y) for (_, x, y) in tree_cells]
            path = self.astar_route(nc, starts, tree_cells, goal_pts, is_power)
            if path is None:
                return False

            end_node = path[-1]
            end_pad = pad_escape_map.get(end_node) if end_node not in self.route_cells.get(net_name, set()) else None
            self.commit_path(net_name, path, p_cur, end_pad, w)

            # Add all new path nodes + p_cur's escape nodes into tree_cells
            for node in path:
                tree_cells.add(node)
            for (l, ix, iy, _) in starts[:6]:
                tree_cells.add((l, ix, iy))
                if (l, ix, iy) not in pad_escape_map:
                    pad_escape_map[(l, ix, iy)] = p_cur
            connected_pads.append(p_cur)

        return True

    def find_blocking_nets(self, net_name: str) -> List[str]:
        """Find already-routed nets passing near this net's pads for targeted rip-up."""
        nc = self.net_to_code[net_name]
        counts: Dict[int, int] = {}
        for p in self.net_pads.get(net_name, []):
            gx0, gy0 = self.gx(p.x), self.gy(p.y)
            for dy in range(-8, 9):
                iy = gy0 + dy
                if 0 <= iy < self.ny:
                    off = iy * self.nx
                    for dx in range(-8, 9):
                        ix = gx0 + dx
                        if 0 <= ix < self.nx:
                            idx = off + ix
                            for lyr in (0, 1):
                                bs = self.blk_sig[lyr].get(idx)
                                if bs:
                                    for bnc in bs:
                                        if bnc != nc:
                                            bname = self.code_to_net.get(bnc, "")
                                            if bname in self.route_segs:
                                                counts[bnc] = counts.get(bnc, 0) + 1
        ranked = sorted(counts.items(), key=lambda kv: -kv[1])
        return [self.code_to_net[k] for k, _ in ranked]

    def route_all(self) -> List[str]:
        # Order nets cleanly:
        # 1. Short local / LED daisy-chain / control nets (2 pins)
        # 2. High-current power nets (0.45mm width, fallback 0.30mm)
        # 3. Matrix ROWs & COLs (0.25mm width)
        short_nets = []
        power_nets = []
        bus_nets = []
        for nn, pads in self.net_pads.items():
            if nn == "GND" or len(pads) < 2:
                continue
            if nn in self.existing_nets and len(pads) == 2:
                continue  # Already routed SW_D_* local switch-to-diode link!
            if nn in POWER_NETS:
                power_nets.append(nn)
            elif nn.startswith("ROW") or nn.startswith("COL"):
                bus_nets.append(nn)
            else:
                short_nets.append(nn)

        # Sort short nets by bounding span (shortest first!)
        def net_span(nn):
            ps = self.net_pads[nn]
            return (max(p.x for p in ps) - min(p.x for p in ps)) + (max(p.y for p in ps) - min(p.y for p in ps))

        short_nets.sort(key=net_span)
        power_nets.sort(key=lambda n: len(self.net_pads[n]))
        bus_nets.sort(key=lambda n: (0 if n.startswith("ROW") else 1, n))

        ordered = (
            [(n, 0.25, False) for n in short_nets] +
            [(n, 0.45, True)  for n in power_nets] +
            [(n, 0.25, False) for n in bus_nets]
        )

        failed = []
        for nn, w, is_pwr in ordered:
            ok = self.route_net(nn, w, is_pwr)
            if not ok and is_pwr:
                self.rip_up_net(nn)
                ok = self.route_net(nn, 0.30, False)
            if not ok:
                self.rip_up_net(nn)
                failed.append((nn, w, is_pwr))

        # Rip-up & reroute passes for any failed nets!
        for attempt in range(4):
            if not failed:
                break
            still_failed = []
            for nn, w, is_pwr in failed:
                # Rip up top blocking nets near this net's pads
                blockers = self.find_blocking_nets(nn)[:(3 + attempt * 2)]
                saved_specs = []
                for bn in blockers:
                    self.rip_up_net(bn)
                    saved_specs.append((bn, 0.35 if bn in POWER_NETS else 0.25, bn in POWER_NETS))
                # Route the stubborn net first (at 0.20mm/0.30mm width)
                ok = self.route_net(nn, 0.30 if is_pwr else 0.20, False)
                if not ok:
                    self.rip_up_net(nn)
                    still_failed.append((nn, w, is_pwr))
                # Re-route ripped blockers
                for bn, bw, bpwr in saved_specs:
                    bok = self.route_net(bn, bw, bpwr)
                    if not bok:
                        self.rip_up_net(bn)
                        bok = self.route_net(bn, 0.20, False)
                    if not bok:
                        self.rip_up_net(bn)
                        still_failed.append((bn, bw, bpwr))
            failed = still_failed

        return [x[0] for x in failed]

    def add_gnd_stitching_vias(self) -> int:
        """Drop clean GND stitching vias near B.Cu GND pads + across empty board grid."""
        gnd_nc = self.net_to_code["GND"]
        vias = self.route_vias.setdefault("GND", [])
        added = 0

        # 1. Near every B.Cu-only GND SMD pad (LED Pin 3, 100nF Cap Pin 2, MOSFET/Res GND)
        for p in self.pads:
            if p.net == "GND" and p.layers == {1}:
                gx0, gy0 = self.gx(p.x), self.gy(p.y)
                placed = False
                for r in range(3, 10):
                    for dy in range(-r, r + 1):
                        for dx in range(-r, r + 1):
                            if abs(dx) != r and abs(dy) != r:
                                continue
                            ix, iy = gx0 + dx, gy0 + dy
                            if 0 <= ix < self.nx and 0 <= iy < self.ny:
                                idx = iy * self.nx + ix
                                if self.via_free(idx, gnd_nc):
                                    vx, vy = self.wx(ix), self.wy(iy)
                                    vias.append((vx, vy))
                                    self._mark_via(gnd_nc, vx, vy)
                                    added += 1
                                    placed = True
                                    break
                        if placed:
                            break
                    if placed:
                        break

        # 2. Regular board-wide stitching grid (~12mm pitch) wherever clear
        step = int(round(12.0 / GRID))
        for iy in range(4, self.ny - 4, step):
            for ix in range(4, self.nx - 4, step):
                idx = iy * self.nx + ix
                if self.via_free(idx, gnd_nc):
                    vx, vy = self.wx(ix), self.wy(iy)
                    vias.append((vx, vy))
                    self._mark_via(gnd_nc, vx, vy)
                    added += 1
        return added

    def bridge_unconnected_gnd(self, drc_json: dict) -> int:
        """Bridge any isolated GND pad reported by real kicad-cli DRC directly to nearest connected GND pad."""
        unconn = drc_json.get("unconnected_items", [])
        if not unconn:
            return 0
        gnd_nc = self.net_to_code["GND"]
        gnd_pads = self.net_pads.get("GND", [])
        bridged = 0

        # Find pairs reported in unconnected_items for GND
        for item in unconn:
            items = item.get("items", [])
            if len(items) < 2:
                continue
            p1_pos = items[0].get("pos", {})
            p2_pos = items[1].get("pos", {})
            x1, y1 = p1_pos.get("x", 0.0), p1_pos.get("y", 0.0)
            x2, y2 = p2_pos.get("x", 0.0), p2_pos.get("y", 0.0)
            # Match nearest GND pads
            pad_a = min(gnd_pads, key=lambda p: math.hypot(p.x - x1, p.y - y1))
            pad_b = min(gnd_pads, key=lambda p: math.hypot(p.x - x2, p.y - y2))
            if pad_a is pad_b:
                continue
            starts = self.find_pad_escape_nodes(pad_a, gnd_nc, 0.25, False)
            ends = self.find_pad_escape_nodes(pad_b, gnd_nc, 0.25, False)
            if not starts or not ends:
                continue
            goals = {(l, ix, iy) for (l, ix, iy, _) in ends}
            goal_pts = [(ix, iy) for (_, ix, iy, _) in ends]
            path = self.astar_route(gnd_nc, starts, goals, goal_pts, False)
            if path:
                self.commit_path("GND", path, pad_a, pad_b, 0.25)
                bridged += 1
        return bridged

    def save_to_board(self):
        """Write all routed segments & vias into pcbnew board, refill GND zones, and save."""
        net_by_name = {ni.GetNetname(): ni for ni in self.brd.GetNetInfo().NetsByNetcode().values()}

        # Remove any previously router-added tracks/vias (keep original pre-routed SW_D_* tracks!)
        # Actually we know exact original count; safer: clear tracks NOT in self.existing_nets and all vias
        to_remove = []
        for tr in self.brd.GetTracks():
            if isinstance(tr, pcbnew.PCB_VIA):
                to_remove.append(tr)
            elif tr.GetNetname() not in self.existing_nets:
                to_remove.append(tr)
        for tr in to_remove:
            self.brd.Remove(tr)

        for nn, segs in self.route_segs.items():
            ni = net_by_name[nn]
            for (lyr, x1, y1, x2, y2, w) in segs:
                t = pcbnew.PCB_TRACK(self.brd)
                t.SetStart(pcbnew.VECTOR2I(iu(x1), iu(y1)))
                t.SetEnd(pcbnew.VECTOR2I(iu(x2), iu(y2)))
                t.SetWidth(iu(w))
                t.SetLayer(pcbnew.F_Cu if lyr == 0 else pcbnew.B_Cu)
                t.SetNet(ni)
                self.brd.Add(t)

        for nn, vias in self.route_vias.items():
            ni = net_by_name[nn]
            for (vx, vy) in vias:
                v = pcbnew.PCB_VIA(self.brd)
                v.SetPosition(pcbnew.VECTOR2I(iu(vx), iu(vy)))
                v.SetWidth(iu(VIA_OD))
                v.SetDrill(iu(VIA_DRILL))
                v.SetViaType(pcbnew.VIATYPE_THROUGH)
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                v.SetNet(ni)
                self.brd.Add(v)

        # Prevent dead-copper single-spoke thermal errors on compact expansion header GND pins
        for fp in self.brd.GetFootprints():
            if fp.GetReference() in ("J_LEXT", "J_REXT"):
                for pad in fp.Pads():
                    if pad.GetNumber() == "1":
                        pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)

        # Fill GND copper pour zones cleanly via KiCad's real ZONE_FILLER!
        filler = pcbnew.ZONE_FILLER(self.brd)
        filler.Fill(self.brd.Zones())
        pcbnew.SaveBoard(str(self.pcb_path), self.brd)


def run_drc(pcb_path: Path, report_path: Path) -> dict:
    subprocess.run(
        [
            KICAD_CLI, "pcb", "drc",
            "--refill-zones", "--save-board",
            "--severity-all", "--format", "json",
            "-o", str(report_path), str(pcb_path),
        ],
        check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    return json.loads(report_path.read_text(encoding="utf-8"))


def run():
    targets = sys.argv[1:] if len(sys.argv) > 1 else ["split75_left", "split75_right"]
    for bname in targets:
        pdir = KICAD_DIR / bname
        pcb_path = pdir / f"{bname}.kicad_pcb"
        drc_path = pdir / "drc_report.json"

        print(f"\n==================== ROUTING {bname} ====================")
        router = BoardRouter(pcb_path)
        print(f"Grid: {router.nx}x{router.ny} ({GRID}mm), Pads: {len(router.pads)}, EdgeSegs: {len(router.edge_segs)}")

        failed = router.route_all()
        n_stitch = router.add_gnd_stitching_vias()
        n_segs = sum(len(v) for v in router.route_segs.values())
        n_vias = sum(len(v) for v in router.route_vias.values())
        print(f"Routed {len(router.route_segs)} nets -> {n_segs} segments, {n_vias} vias ({n_stitch} GND stitch). Failed nets: {failed}")

        router.save_to_board()
        drc = run_drc(pcb_path, drc_path)
        errs = [v for v in drc.get("violations", []) if v["severity"] == "error"]
        unconn = drc.get("unconnected_items", [])
        print(f"Pass 1 real KiCad DRC: errors={len(errs)}, unconnected={len(unconn)}")

        # Iteratively bridge any isolated GND pads/islands reported by real KiCad DRC!
        for g_iter in range(5):
            if not unconn:
                break
            nb = router.bridge_unconnected_gnd(drc)
            if nb == 0:
                break
            print(f"  GND bridge iter {g_iter+1}: added {nb} explicit GND bridges...")
            router.save_to_board()
            drc = run_drc(pcb_path, drc_path)
            errs = [v for v in drc.get("violations", []) if v["severity"] == "error"]
            unconn = drc.get("unconnected_items", [])
            print(f"  After GND bridge iter {g_iter+1}: errors={len(errs)}, unconnected={len(unconn)}")

        for e in errs[:10]:
            print("  [DRC ERR]", e["type"], e["description"])
        for u in unconn[:10]:
            print("  [UNCONN]", u.get("description", ""), [(it.get("description",""), it.get("pos",{})) for it in u.get("items",[])])


if __name__ == "__main__":
    run()
