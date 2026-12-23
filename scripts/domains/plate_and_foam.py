"""Domain 2 (Gate #2 — 2U Stabilizer Lock): 1.2mm FR4 Switch Plates + Gerbers + 2.0mm Poron Foam.

Decoupled from: PCB, Acrylic Case, 3D Forehead STL, Brand Nameplate, ZMK Firmware.
When the 2U low-profile plate-mount stabilizer model is finalized:
  1. Update `STAB_*` constants in `scripts/spec/layout.py`
  2. Run: `python scripts/build.py plate`

Outputs:
  - hardware/case/plate_left_1.2mm.dxf
  - hardware/case/plate_right_1.2mm.dxf
  - hardware/case/foam_poron_2mm.dxf
  - hardware/kicad/plate_fr4/SPINE75_plate_{left,right}_1.2mm.kicad_pcb
  - hardware/case/plate_fr4_gerbers/SPINE75_plate_{left,right}_1.2mm_gerbers.zip
"""

import math
import subprocess
import sys
import tempfile
import uuid
import zipfile
from pathlib import Path
from typing import List, Tuple

import ezdxf

_SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from spec.layout import (
    FOREHEAD_Y_BOT,
    HoleDef,
    KeyDef,
    build_keys,
    build_mounting_holes,
    get_pcb_outline,
    get_plate_outline,
    stabilized_2u_plate_cutout_polys,
    switch_rect_pts,
)
from spec.paths import (
    DIR_CASE,
    DIR_KICAD_PLATE,
    DIR_PLATE_GERBERS,
    ROOT,
    find_kicad_cli,
)


def _to_dxf(pts: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    return [(round(x, 4), round(-y, 4)) for x, y in pts]


def _add_closed_poly(msp, pts: List[Tuple[float, float]], layer: str):
    msp.add_lwpolyline(_to_dxf(pts), close=True, dxfattribs={"layer": layer})


def _uid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"spine75.plate.{seed}"))


# ==============================================================================
# 1. Plate DXFs (1.2mm FR4) & 2.0mm Poron Foam DXF
# ==============================================================================
def export_plate_dxf(side: str, keys: List[KeyDef], holes: List[HoleDef]) -> Path:
    DIR_CASE.mkdir(parents=True, exist_ok=True)
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    msp = doc.modelspace()
    doc.layers.add("OUTLINE", color=7)
    doc.layers.add("SWITCH_CUTOUTS", color=1)
    doc.layers.add("STAB_CUTOUTS", color=6)
    doc.layers.add("MOUNT_HOLES", color=3)

    _add_closed_poly(msp, get_plate_outline(side), "OUTLINE")

    for k in keys:
        if k.side != side:
            continue
        if k.stab:
            for poly in stabilized_2u_plate_cutout_polys(k.cx, k.cy):
                _add_closed_poly(msp, poly, "STAB_CUTOUTS")
        else:
            _add_closed_poly(msp, switch_rect_pts(k.cx, k.cy), "SWITCH_CUTOUTS")

    for h in holes:
        if h.side == side and h.cy >= FOREHEAD_Y_BOT + 1.0:
            msp.add_circle((round(h.cx, 4), round(-h.cy, 4)), radius=h.dia / 2.0, dxfattribs={"layer": "MOUNT_HOLES"})

    out_path = DIR_CASE / f"plate_{'left' if side == 'L' else 'right'}_1.2mm.dxf"
    doc.saveas(out_path)
    return out_path


def generate_poron_foam_dxf(keys: List[KeyDef]) -> Path:
    DIR_CASE.mkdir(parents=True, exist_ok=True)
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    msp = doc.modelspace()
    doc.layers.add("FOAM_OUTLINE", color=7)
    doc.layers.add("SWITCH_CUTOUTS", color=1)
    doc.layers.add("STAB_CUTOUTS", color=6)

    for side in ("L", "R"):
        pcb_pts = get_pcb_outline(side)
        foam_pts = [(x, max(-1.0, min(115.0, y))) for (x, y) in pcb_pts]
        _add_closed_poly(msp, foam_pts, "FOAM_OUTLINE")

    for k in keys:
        if k.stab:
            for poly in stabilized_2u_plate_cutout_polys(k.cx, k.cy):
                _add_closed_poly(msp, poly, "STAB_CUTOUTS")
        else:
            _add_closed_poly(msp, switch_rect_pts(k.cx, k.cy, size=14.0, corner_relief=0.0), "SWITCH_CUTOUTS")

    out_path = DIR_CASE / "foam_poron_2mm.dxf"
    doc.saveas(out_path)
    return out_path


# ==============================================================================
# 2. JLCPCB-Ready 1.2mm Matte-Black FR4 Plate Gerber + Drill Exporter
# ==============================================================================
def _read_plate_dxf(dxf_path: Path):
    doc = ezdxf.readfile(dxf_path)
    outlines: List[List[Tuple[float, float]]] = []
    cutouts: List[List[Tuple[float, float]]] = []
    holes: List[Tuple[float, float, float]] = []

    for e in doc.modelspace():
        lay = e.dxf.layer
        if e.dxftype() == "LWPOLYLINE":
            pts = [(float(p[0]), -float(p[1])) for p in e.get_points("xy")]
            if lay == "OUTLINE":
                outlines.append(pts)
            elif lay in ("SWITCH_CUTOUTS", "STAB_CUTOUTS"):
                cutouts.append(pts)
        elif e.dxftype() == "CIRCLE" and lay == "MOUNT_HOLES":
            holes.append((float(e.dxf.center.x), -float(e.dxf.center.y), float(e.dxf.radius) * 2.0))
    return outlines, cutouts, holes


def _emit_poly_lines(lines_out: List[str], pts: List[Tuple[float, float]], layer: str, width: float, ox: float, oy: float, tag: str):
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i][0] + ox, pts[i][1] + oy
        x2, y2 = pts[(i + 1) % n][0] + ox, pts[(i + 1) % n][1] + oy
        if math.hypot(x2 - x1, y2 - y1) < 1e-4:
            continue
        lines_out.append(
            f'  (gr_line (start {x1:.4f} {y1:.4f}) (end {x2:.4f} {y2:.4f}) '
            f'(stroke (width {width:.2f}) (type solid)) (layer "{layer}") (uuid "{_uid(f"{tag}_{i}")}"))'
        )


def _emit_npth_hole(lines_out: List[str], cx: float, cy: float, dia: float, ref: str):
    lines_out.extend([
        f'  (footprint "Plate:NPTH_{dia:.1f}" (layer "F.Cu") (uuid "{_uid(f"fp_{ref}")}")',
        f'    (at {cx:.4f} {cy:.4f})',
        f'    (property "Reference" "{ref}" (at 0 0) (layer "B.Fab") (hide yes) (uuid "{_uid(f"ref_{ref}")}") (effects (font (size 0.8 0.8) (thickness 0.12))))',
        f'    (property "Value" "M2_NPTH" (at 0 0) (layer "B.Fab") (hide yes) (uuid "{_uid(f"val_{ref}")}") (effects (font (size 0.8 0.8) (thickness 0.12))))',
        f'    (pad "" np_thru_hole circle (at 0 0) (size {dia:.3f} {dia:.3f}) (drill {dia:.3f}) (layers "*.Cu" "*.Mask") (uuid "{_uid(f"pad_{ref}")}"))',
        '  )',
    ])


def _emit_copper_fiducial_bar(lines_out: List[str], x1: float, y1: float, x2: float, y2: float, tag: str):
    for lay in ("F.Cu", "B.Cu"):
        lines_out.append(
            f'  (segment (start {x1:.4f} {y1:.4f}) (end {x2:.4f} {y2:.4f}) (width 0.5) (layer "{lay}") (net 0) (uuid "{_uid(f"cu_{tag}_{lay}")}"))'
        )


def _build_plate_kicad_pcb(name: str, items: List[dict]) -> Path:
    DIR_KICAD_PLATE.mkdir(parents=True, exist_ok=True)
    pcb_lines = [
        '(kicad_pcb (version 20240108) (generator "spine75_plate_gen")',
        '  (general (thickness 1.2) (legacy_teardrops no))',
        '  (paper "A3")',
        '  (layers',
        '    (0 "F.Cu" signal)',
        '    (31 "B.Cu" signal)',
        '    (36 "B.SilkS" user "B.Silkscreen")',
        '    (37 "F.SilkS" user "F.Silkscreen")',
        '    (38 "B.Mask" user)',
        '    (39 "F.Mask" user)',
        '    (44 "Edge.Cuts" user)',
        '    (48 "B.Fab" user)',
        '    (49 "F.Fab" user)',
        '  )',
        '  (setup (pad_to_mask_clearance 0.05) (pcbplotparams (layerselection 0x00010fc_ffffffff) (plot_on_all_layers_selection 0x0000000_00000000)))',
        '  (net 0 "")',
    ]

    for it in items:
        ox, oy = it["ox"], it["oy"]
        side = it["side"]
        for k, poly in enumerate(it["outlines"]):
            _emit_poly_lines(pcb_lines, poly, "Edge.Cuts", 0.10, ox, oy, f"{name}_{side}_out_{k}")
        for k, poly in enumerate(it["cutouts"]):
            _emit_poly_lines(pcb_lines, poly, "Edge.Cuts", 0.10, ox, oy, f"{name}_{side}_cut_{k}")
        for k, (hx, hy, dia) in enumerate(it["holes"]):
            _emit_npth_hole(pcb_lines, hx + ox, hy + oy, dia, f"H_{side}{k+1}")

        xs = [p[0] + ox for poly in it["outlines"] for p in poly]
        ys = [p[1] + oy for poly in it["outlines"] for p in poly]
        cx_lbl = 0.5 * (min(xs) + max(xs))
        y_bot_bar = max(ys) - 3.6
        _emit_copper_fiducial_bar(pcb_lines, cx_lbl - 15.0, y_bot_bar, cx_lbl + 15.0, y_bot_bar, f"{name}_{side}")
        pcb_lines.append(
            f'  (gr_text "SPINE-75 {side} 1.2mm FR4 CHOC-V2 PLATE" (at {cx_lbl:.2f} {y_bot_bar:.2f} 0) '
            f'(layer "B.SilkS") (uuid "{_uid(f"txt_{name}_{side}")}") '
            f'(effects (font (size 1.6 1.6) (thickness 0.25)) (justify mirror)))'
        )

    pcb_lines.append(')')
    pcb_path = DIR_KICAD_PLATE / f"{name}.kicad_pcb"
    pcb_path.write_text("\n".join(pcb_lines) + "\n", encoding="utf-8")
    return pcb_path


def _export_gerber_zip(kicad_cli: Path, pcb_path: Path, zip_path: Path) -> int:
    DIR_PLATE_GERBERS.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"gerbers_{pcb_path.stem}_") as tmp_dir:
        gdir = Path(tmp_dir)
        subprocess.run([
            str(kicad_cli), "pcb", "export", "gerbers",
            "--output", str(gdir),
            "--layers", "F.Cu,B.Cu,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts",
            str(pcb_path),
        ], check=True, capture_output=True, text=True)

        subprocess.run([
            str(kicad_cli), "pcb", "export", "drill",
            "--output", str(gdir) + "\\",
            "--format", "excellon",
            "--drill-origin", "absolute",
            "--excellon-units", "mm",
            str(pcb_path),
        ], check=True, capture_output=True, text=True)

        svg_path = DIR_KICAD_PLATE / f"{pcb_path.stem}_preview.svg"
        subprocess.run([
            str(kicad_cli), "pcb", "export", "svg",
            "--output", str(svg_path),
            "--layers", "Edge.Cuts,B.SilkS",
            "--page-size-mode", "2",
            str(pcb_path),
        ], check=True, capture_output=True, text=True)

        files = sorted(f for f in gdir.glob("*") if f.is_file())
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in files:
                zf.write(f, f.name)
        return len(files)


def run():
    keys = build_keys()
    holes = build_mounting_holes()

    plt_l = export_plate_dxf("L", keys, holes)
    plt_r = export_plate_dxf("R", keys, holes)
    foam = generate_poron_foam_dxf(keys)

    kicad_cli = find_kicad_cli()
    l_out, l_cut, l_hol = _read_plate_dxf(plt_l)
    r_out, r_cut, r_hol = _read_plate_dxf(plt_r)

    pcb_l = _build_plate_kicad_pcb(
        "SPINE75_plate_left_1.2mm",
        [{"side": "LEFT", "outlines": l_out, "cutouts": l_cut, "holes": l_hol, "ox": 30.0, "oy": 30.0}],
    )
    zip_l = DIR_PLATE_GERBERS / "SPINE75_plate_left_1.2mm_gerbers.zip"
    n_l = _export_gerber_zip(kicad_cli, pcb_l, zip_l)

    r_min_x = min(p[0] for poly in r_out for p in poly)
    pcb_r = _build_plate_kicad_pcb(
        "SPINE75_plate_right_1.2mm",
        [{"side": "RIGHT", "outlines": r_out, "cutouts": r_cut, "holes": r_hol, "ox": 30.0 - r_min_x, "oy": 30.0}],
    )
    zip_r = DIR_PLATE_GERBERS / "SPINE75_plate_right_1.2mm_gerbers.zip"
    n_r = _export_gerber_zip(kicad_cli, pcb_r, zip_r)

    print("[Domain 2: Plate & Foam]")
    print(f"  - {plt_l.relative_to(ROOT)} ({len(l_cut)} cutouts, {len(l_hol)} holes)")
    print(f"  - {plt_r.relative_to(ROOT)} ({len(r_cut)} cutouts, {len(r_hol)} holes)")
    print(f"  - {foam.relative_to(ROOT)}")
    print(f"  - {zip_l.relative_to(ROOT)} ({n_l} files, {zip_l.stat().st_size:,} bytes)")
    print(f"  - {zip_r.relative_to(ROOT)} ({n_r} files, {zip_r.stat().st_size:,} bytes)")


if __name__ == "__main__":
    run()
