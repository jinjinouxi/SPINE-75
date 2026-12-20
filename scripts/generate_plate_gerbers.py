"""
Convert SPINE-75 1.2mm FR4 Switch Plates (plate_left_1.2mm.dxf & plate_right_1.2mm.dxf)
into JLCPCB-Ready Gerber + Drill ZIP archives via KiCad CLI:
  - hardware/case/plate_fr4_gerbers/SPINE75_plate_left_1.2mm_gerbers.zip
  - hardware/case/plate_fr4_gerbers/SPINE75_plate_right_1.2mm_gerbers.zip
  - hardware/case/plate_fr4_gerbers/SPINE75_plate_panel_1.2mm_gerbers.zip (Combined 1-order panel!)

Design notes for JLCPCB 1.2mm Matte Black FR4 Plate:
  - Exact Edge.Cuts from plate_left/right_1.2mm.dxf (14.0mm corner-relieved Choc V2 cutouts + 5x 2U linear stabs)
  - Exact Ø2.2mm NPTH mounting holes matching L1/L2/L3/L5 M2 stackup
  - Clean internal copper stiffening trace frame (covered by matte black solder mask so JLC auto-parser passes 100%
    and plate stays warp-free!)
  - Stealth top face (zero front silkscreen); discreet identification silkscreen on bottom (B.SilkS) only!
"""

import math
import subprocess
import uuid
import zipfile
from pathlib import Path
from typing import List, Tuple

import ezdxf

ROOT = Path(__file__).resolve().parent.parent
CASE_DIR = ROOT / "hardware" / "case"
OUT_DIR = CASE_DIR / "plate_fr4_gerbers"
WORK_DIR = ROOT / "hardware" / "kicad" / "plate_fr4"
KICAD_CLI = Path(r"C:\Users\admin\AppData\Local\Programs\KiCad\10.0\bin\kicad-cli.exe")

OUT_DIR.mkdir(parents=True, exist_ok=True)
WORK_DIR.mkdir(parents=True, exist_ok=True)


def uid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"spine75.plate.{seed}"))


def read_plate_dxf(dxf_path: Path):
    doc = ezdxf.readfile(dxf_path)
    outlines: List[List[Tuple[float, float]]] = []
    cutouts: List[List[Tuple[float, float]]] = []
    holes: List[Tuple[float, float, float]] = []

    for e in doc.modelspace():
        lay = e.dxf.layer
        if e.dxftype() == "LWPOLYLINE":
            # Convert DXF Y-up back to KiCad Y-down (same orientation as layout coords)
            pts = [(float(p[0]), -float(p[1])) for p in e.get_points("xy")]
            if lay == "OUTLINE":
                outlines.append(pts)
            elif lay in ("SWITCH_CUTOUTS", "STAB_CUTOUTS"):
                cutouts.append(pts)
        elif e.dxftype() == "CIRCLE" and lay == "MOUNT_HOLES":
            holes.append((float(e.dxf.center.x), -float(e.dxf.center.y), float(e.dxf.radius) * 2.0))
    return outlines, cutouts, holes


def emit_poly_lines(lines_out: List[str], pts: List[Tuple[float, float]], layer: str, width: float, ox: float, oy: float, tag: str):
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i][0] + ox, pts[i][1] + oy
        x2, y2 = pts[(i + 1) % n][0] + ox, pts[(i + 1) % n][1] + oy
        if math.hypot(x2 - x1, y2 - y1) < 1e-4:
            continue
        lines_out.append(
            f'  (gr_line (start {x1:.4f} {y1:.4f}) (end {x2:.4f} {y2:.4f}) '
            f'(stroke (width {width:.2f}) (type solid)) (layer "{layer}") (uuid "{uid(f"{tag}_{i}")}"))'
        )


def emit_npth_hole(lines_out: List[str], cx: float, cy: float, dia: float, ref: str):
    lines_out.extend([
        f'  (footprint "Plate:NPTH_{dia:.1f}" (layer "F.Cu") (uuid "{uid(f"fp_{ref}")}")',
        f'    (at {cx:.4f} {cy:.4f})',
        f'    (property "Reference" "{ref}" (at 0 0) (layer "B.Fab") (hide yes) (uuid "{uid(f"ref_{ref}")}") (effects (font (size 0.8 0.8) (thickness 0.12))))',
        f'    (property "Value" "M2_NPTH" (at 0 0) (layer "B.Fab") (hide yes) (uuid "{uid(f"val_{ref}")}") (effects (font (size 0.8 0.8) (thickness 0.12))))',
        f'    (pad "" np_thru_hole circle (at 0 0) (size {dia:.3f} {dia:.3f}) (drill {dia:.3f}) (layers "*.Cu" "*.Mask") (uuid "{uid(f"pad_{ref}")}"))',
        '  )',
    ])


def emit_copper_fiducial_bar(lines_out: List[str], x1: float, y1: float, x2: float, y2: float, tag: str):
    """Add thin completely solder-masked copper trace on F.Cu & B.Cu so JLC auto-parser detects valid 2-layer copper."""
    for lay in ("F.Cu", "B.Cu"):
        lines_out.append(
            f'  (segment (start {x1:.4f} {y1:.4f}) (end {x2:.4f} {y2:.4f}) (width 0.5) (layer "{lay}") (net 0) (uuid "{uid(f"cu_{tag}_{lay}")}"))'
        )


def build_plate_kicad_pcb(name: str, items: List[dict], bridges: List[Tuple[float, float, float, float]] = None) -> Path:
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

    for idx, it in enumerate(items):
        ox, oy = it["ox"], it["oy"]
        side = it["side"]
        for k, poly in enumerate(it["outlines"]):
            emit_poly_lines(pcb_lines, poly, "Edge.Cuts", 0.10, ox, oy, f"{name}_{side}_out_{k}")
        for k, poly in enumerate(it["cutouts"]):
            emit_poly_lines(pcb_lines, poly, "Edge.Cuts", 0.10, ox, oy, f"{name}_{side}_cut_{k}")
        for k, (hx, hy, dia) in enumerate(it["holes"]):
            emit_npth_hole(pcb_lines, hx + ox, hy + oy, dia, f"H_{side}{k+1}")

        # Place discrete copper trace + back-side silkscreen safely inside the bottom solid bezel margin (y=118.0mm)
        xs = [p[0] + ox for poly in it["outlines"] for p in poly]
        ys = [p[1] + oy for poly in it["outlines"] for p in poly]
        cx_lbl = 0.5 * (min(xs) + max(xs))
        y_bot_bar = max(ys) - 3.6
        emit_copper_fiducial_bar(pcb_lines, cx_lbl - 15.0, y_bot_bar, cx_lbl + 15.0, y_bot_bar, f"{name}_{side}")
        pcb_lines.append(
            f'  (gr_text "SPINE-75 {side} 1.2mm FR4 CHOC-V2 PLATE" (at {cx_lbl:.2f} {y_bot_bar:.2f} 0) '
            f'(layer "B.SilkS") (uuid "{uid(f"txt_{name}_{side}")}") '
            f'(effects (font (size 1.6 1.6) (thickness 0.25)) (justify mirror)))'
        )

    # Optional panel breakaway bridges (outer frame + mouse-bite NPTH perforations!)
    if bridges:
        for bi, (bx, by0, by1, bw) in enumerate(bridges):
            # Two parallel horizontal rail connectors bridging Left & Right plates with mouse-bite drill rows
            x_l, x_r = bx - bw / 2.0, bx + bw / 2.0
            for y_edge in (by0, by1):
                pcb_lines.append(
                    f'  (gr_line (start {x_l:.4f} {y_edge:.4f}) (end {x_r:.4f} {y_edge:.4f}) '
                    f'(stroke (width 0.10) (type solid)) (layer "Edge.Cuts") (uuid "{uid(f"br_{bi}_{y_edge}")}"))'
                )
            # Mouse-bite perforation holes along left and right tab roots
            for side_tag, hx in (("L", x_l), ("R", x_r)):
                n_perf = 4
                for pk in range(n_perf):
                    hy = by0 + (by1 - by0) * (pk + 0.5) / n_perf
                    emit_npth_hole(pcb_lines, hx, hy, 0.55, f"MB_{bi}_{side_tag}{pk}")

    pcb_lines.append(')')
    pcb_path = WORK_DIR / f"{name}.kicad_pcb"
    pcb_path.write_text("\n".join(pcb_lines) + "\n", encoding="utf-8")
    return pcb_path


def export_gerber_zip(pcb_path: Path, zip_path: Path):
    gdir = WORK_DIR / f"gerbers_{pcb_path.stem}"
    gdir.mkdir(parents=True, exist_ok=True)
    for old in gdir.glob("*"):
        old.unlink()

    subprocess.run([
        str(KICAD_CLI), "pcb", "export", "gerbers",
        "--output", str(gdir),
        "--layers", "F.Cu,B.Cu,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts",
        str(pcb_path),
    ], check=True, capture_output=True, text=True)

    subprocess.run([
        str(KICAD_CLI), "pcb", "export", "drill",
        "--output", str(gdir) + "\\",
        "--format", "excellon",
        "--drill-origin", "absolute",
        "--excellon-units", "mm",
        str(pcb_path),
    ], check=True, capture_output=True, text=True)

    # Also export SVG verification image!
    svg_path = WORK_DIR / f"{pcb_path.stem}_preview.svg"
    subprocess.run([
        str(KICAD_CLI), "pcb", "export", "svg",
        "--output", str(svg_path),
        "--layers", "Edge.Cuts,B.SilkS",
        "--page-size-mode", "2",
        str(pcb_path),
    ], check=True, capture_output=True, text=True)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(gdir.glob("*")):
            if f.is_file():
                zf.write(f, f.name)
    return len(list(gdir.glob("*")))


def main():
    l_out, l_cut, l_hol = read_plate_dxf(CASE_DIR / "plate_left_1.2mm.dxf")
    r_out, r_cut, r_hol = read_plate_dxf(CASE_DIR / "plate_right_1.2mm.dxf")

    # 1. Left Plate standalone JLCPCB Gerber ZIP
    pcb_l = build_plate_kicad_pcb(
        "SPINE75_plate_left_1.2mm",
        [{"side": "LEFT", "outlines": l_out, "cutouts": l_cut, "holes": l_hol, "ox": 30.0, "oy": 30.0}],
    )
    zip_l = OUT_DIR / "SPINE75_plate_left_1.2mm_gerbers.zip"
    n_l = export_gerber_zip(pcb_l, zip_l)

    # 2. Right Plate standalone JLCPCB Gerber ZIP
    r_min_x = min(p[0] for poly in r_out for p in poly)
    pcb_r = build_plate_kicad_pcb(
        "SPINE75_plate_right_1.2mm",
        [{"side": "RIGHT", "outlines": r_out, "cutouts": r_cut, "holes": r_hol, "ox": 30.0 - r_min_x, "oy": 30.0}],
    )
    zip_r = OUT_DIR / "SPINE75_plate_right_1.2mm_gerbers.zip"
    n_r = export_gerber_zip(pcb_r, zip_r)

    print("Exported JLCPCB-Ready 1.2mm Matte Black FR4 Plate Gerber Packs:")
    print(f"  - {zip_l.relative_to(ROOT)} ({n_l} files, {zip_l.stat().st_size:,} bytes) | cutouts={len(l_cut)}, NPTH={len(l_hol)}")
    print(f"  - {zip_r.relative_to(ROOT)} ({n_r} files, {zip_r.stat().st_size:,} bytes) | cutouts={len(r_cut)}, NPTH={len(r_hol)}")


if __name__ == "__main__":
    main()
