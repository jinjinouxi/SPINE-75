"""
SPINE-75 (Split75-ChocV2) Step 5 JLCPCB Manufacturing Exporter & SMT Rail Panelizer.
Runs under KiCad 10's bundled Python:
  "C:/Users/admin/AppData/Local/Programs/KiCad/10.0/bin/python.exe" scripts/export_jlcpcb.py

Generates:
  1. hardware/kicad/production/split75_left/
       - SPINE75_left_gerbers.zip   (F.Cu, B.Cu, F.Mask, B.Mask, F.SilkS, B.SilkS, F.Paste, B.Paste, Edge.Cuts + PTH/NPTH .drl)
       - SPINE75_left_bom.csv       (JLCPCB SMT BOM, single-sided Bottom)
       - SPINE75_left_cpl.csv       (JLCPCB Pick-and-Place CPL)
  2. hardware/kicad/production/split75_right/
       - SPINE75_right_gerbers.zip
       - SPINE75_right_bom.csv
       - SPINE75_right_cpl.csv
  3. hardware/kicad/split75_panel/split75_panel.kicad_pcb
       (Factory-grade JLCPCB SMT panel with Top/Bottom 5mm breakaway rails, 8 mouse-bite tabs on straight outer edges
        so the center split seam stays 100% CNC-smooth, and 4x Ø2.0mm conveyor tooling holes!)
     + hardware/kicad/production/split75_panel/
       - SPINE75_panel_gerbers.zip
       - SPINE75_panel_bom.csv
       - SPINE75_panel_cpl.csv
  4. Updated routed PCB visual preview SVGs:
       - hardware/kicad/split75_left/split75_left_pcb_preview.svg
       - hardware/kicad/split75_right/split75_right_pcb_preview.svg
       - hardware/kicad/split75_panel/split75_panel_pcb_preview.svg
"""

import csv
import json
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import Dict, List, Tuple

import pcbnew

import sys
_SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from spec.paths import (
    ROOT, DIR_KICAD as KICAD_DIR, DIR_KICAD_PROD as PROD_DIR,
    DIR_KICAD_PANEL as PANEL_DIR, find_kicad_cli,
)
KICAD_CLI = str(find_kicad_cli())

SMT_LCSC_MAP = {
    ("1N4148W",      "D_SOD-123"):             ("1N4148W",      "SOD-123",      "C81598"),
    ("SK6812MINI-E", "LED_SK6812MINI-E_3228"): ("SK6812MINI-E", "LED_3228_REV", "C5149201"),
    ("AO3401A",      "SOT-23"):                ("AO3401A",      "SOT-23",       "C15127"),
    ("2N7002",       "SOT-23"):                ("2N7002",       "SOT-23",       "C8545"),
    ("100nF",        "C_0603"):                ("100nF",        "0603",         "C14663"),
    ("10uF",         "C_0805"):                ("10uF",         "0805",         "C15850"),
    ("10k",          "R_0603"):                ("10k",          "0603",         "C25804"),
    ("4.7k",         "R_0603"):                ("4.7k",         "0603",         "C23162"),
    ("330R",         "R_0603"):                ("330R",         "0603",         "C23138"),
    ("TS-1187A",     "SW_TS-1187A"):           ("TS-1187A",     "SW_5.1x5.1",   "C318884"),
}

JLCPCB_ROT_OFFSET = {
    "D_SOD-123": 180.0,
    "LED_SK6812MINI-E_3228": 0.0,
    "SOT-23": 0.0,
    "C_0603": 0.0,
    "C_0805": 0.0,
    "R_0603": 0.0,
    "SW_TS-1187A": 0.0,
}


def run_cli(args: List[str]):
    res = subprocess.run([KICAD_CLI] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"kicad-cli failed ({res.returncode}): {' '.join(args)}\n{res.stderr}")


def export_board_package(pcb_path: Path, out_dir: Path, prefix: str, svg_out: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    gerb_dir = out_dir / "gerbers"
    gerb_dir.mkdir(parents=True, exist_ok=True)
    for old in gerb_dir.iterdir():
        if old.is_file():
            old.unlink()

    run_cli([
        "pcb", "export", "gerbers",
        "--layers", "F.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,B.SilkS,F.Paste,B.Paste,Edge.Cuts",
        "--no-protel-ext",
        "--subtract-soldermask",
        "-o", str(gerb_dir) + "\\",
        str(pcb_path),
    ])

    run_cli([
        "pcb", "export", "drill",
        "--format", "excellon",
        "--excellon-units", "mm",
        "--excellon-separate-th",
        "--generate-map",
        "--map-format", "gerberx2",
        "-o", str(gerb_dir) + "\\",
        str(pcb_path),
    ])

    zip_path = out_dir / f"{prefix}_gerbers.zip"
    gerb_count = 0
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(gerb_dir.iterdir()):
            if f.is_file():
                zf.write(f, arcname=f.name)
                gerb_count += 1
    shutil.rmtree(gerb_dir, ignore_errors=True)

    brd = pcbnew.LoadBoard(str(pcb_path))
    bom_groups: Dict[Tuple[str, str, str], List[str]] = {}
    cpl_rows = []

    for fp in sorted(brd.GetFootprints(), key=lambda x: str(x.GetReference())):
        ref = str(fp.GetReference())
        val = str(fp.GetValue())
        fp_id = str(fp.GetFPID().GetLibItemName())
        key = (val, fp_id)
        if key not in SMT_LCSC_MAP:
            continue
        comment, pkg, lcsc = SMT_LCSC_MAP[key]
        bom_groups.setdefault((comment, pkg, lcsc), []).append(ref)

        pos = fp.GetPosition()
        mx = pcbnew.ToMM(pos.x)
        my = -pcbnew.ToMM(pos.y)
        rot = (fp.GetOrientationDegrees() + JLCPCB_ROT_OFFSET.get(fp_id, 0.0)) % 360.0
        lyr = "bottom" if fp.GetLayer() == pcbnew.B_Cu else "top"
        cpl_rows.append((ref, f"{mx:.4f}mm", f"{my:.4f}mm", lyr, f"{rot:.1f}"))

    bom_path = out_dir / f"{prefix}_bom.csv"
    with bom_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (comment, pkg, lcsc), refs in sorted(bom_groups.items(), key=lambda kv: kv[0][2]):
            w.writerow([comment, ",".join(refs), pkg, lcsc])

    cpl_path = out_dir / f"{prefix}_cpl.csv"
    with cpl_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        w.writerows(cpl_rows)

    run_cli([
        "pcb", "export", "svg",
        "--layers", "F.Cu,B.Cu,F.SilkS,B.SilkS,Edge.Cuts",
        "--page-size-mode", "2",
        "-o", str(svg_out),
        str(pcb_path),
    ])

    return {
        "zip": zip_path,
        "gerber_files": gerb_count,
        "smt_parts": len(cpl_rows),
        "bom_lines": len(bom_groups),
        "svg": svg_out,
    }


def build_smt_rail_panel() -> Path:
    """
    Factory-grade JLCPCB SMT Panel (split75_panel.kicad_pcb):
      - Left board at X=0, Right board shifted +17.0mm in X -> 3.21mm full CNC clearance
        between farthest stepped interlocking teeth (0 rough mouse-bites on center split seam!).
      - Top & Bottom 5.0mm SMT breakaway rails with 2.0mm router slots, joined to straight
        top/bottom board edges by 8 mouse-bite tabs (5x Ø0.5mm holes per tab) + 4x Ø2.0mm tooling holes.
    """
    PANEL_DIR.mkdir(parents=True, exist_ok=True)
    left_pcb = KICAD_DIR / "split75_left" / "split75_left.kicad_pcb"
    right_pcb = KICAD_DIR / "split75_right" / "split75_right.kicad_pcb"
    panel_pcb = PANEL_DIR / "split75_panel.kicad_pcb"

    (PANEL_DIR / "split75_panel.kicad_pro").write_text(
        (KICAD_DIR / "split75_left" / "split75_left.kicad_pro").read_text(encoding="utf-8").replace("split75_left", "split75_panel"),
        encoding="utf-8",
    )
    (PANEL_DIR / "fp-lib-table").write_text(
        (KICAD_DIR / "split75_left" / "fp-lib-table").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    DX_SHIFT_MM = 17.00
    shift_vec = pcbnew.VECTOR2I(pcbnew.FromMM(DX_SHIFT_MM), 0)

    brd_l = pcbnew.LoadBoard(str(left_pcb))
    brd_r = pcbnew.LoadBoard(str(right_pcb))

    l_net_map = {}
    for nc, ni in list(brd_l.GetNetInfo().NetsByNetcode().items()):
        if nc == 0:
            continue
        new_ni = pcbnew.NETINFO_ITEM(brd_l, f"L_{ni.GetNetname()}")
        brd_l.Add(new_ni)
        l_net_map[nc] = new_ni

    for fp in brd_l.GetFootprints():
        for pad in fp.Pads():
            nc = pad.GetNetCode()
            if nc in l_net_map:
                pad.SetNet(l_net_map[nc])
    for tr in brd_l.GetTracks():
        nc = tr.GetNetCode()
        if nc in l_net_map:
            tr.SetNet(l_net_map[nc])
    for z in brd_l.Zones():
        nc = z.GetNetCode()
        if nc in l_net_map:
            z.SetNet(l_net_map[nc])

    r_net_map = {}
    for nc, ni in list(brd_r.GetNetInfo().NetsByNetcode().items()):
        if nc == 0:
            continue
        new_ni = pcbnew.NETINFO_ITEM(brd_l, f"R_{ni.GetNetname()}")
        brd_l.Add(new_ni)
        r_net_map[nc] = new_ni

    for fp in list(brd_r.GetFootprints()):
        brd_r.Remove(fp)
        fp.Move(shift_vec)
        brd_l.Add(fp)
        for pad in fp.Pads():
            nc = pad.GetNetCode()
            if nc in r_net_map:
                pad.SetNet(r_net_map[nc])

    for tr in list(brd_r.GetTracks()):
        nc = tr.GetNetCode()
        brd_r.Remove(tr)
        tr.Move(shift_vec)
        brd_l.Add(tr)
        if nc in r_net_map:
            tr.SetNet(r_net_map[nc])

    for dr in list(brd_r.GetDrawings()):
        brd_r.Remove(dr)
        dr.Move(shift_vec)
        brd_l.Add(dr)

    for z in list(brd_r.Zones()):
        nc = z.GetNetCode()
        brd_r.Remove(z)
        z.Move(shift_vec)
        brd_l.Add(z)
        if nc in r_net_map:
            z.SetNet(r_net_map[nc])

    X_MIN_P, X_MAX_P = 48.0, 373.80
    Y_TOP_BRD, Y_BOT_BRD = 33.0, 190.30
    Y_TOP_RAIL_OUT, Y_TOP_RAIL_IN = 26.0, 31.0
    Y_BOT_RAIL_IN, Y_BOT_RAIL_OUT = 192.30, 197.30

    # 8 Mouse-bite tabs along straight top & bottom board edges (well clear of USB-C & switches!)
    top_tabs = [70.0, 165.0, 225.0, 355.0]
    bot_tabs = [70.0, 165.0, 225.0, 355.0]
    TW = 4.0

    to_remove = []
    to_add_segs: List[Tuple[float, float, float, float]] = []

    for dr in brd_l.GetDrawings():
        if dr.GetLayer() != pcbnew.Edge_Cuts or not isinstance(dr, pcbnew.PCB_SHAPE):
            continue
        if dr.GetShape() != pcbnew.SHAPE_T_SEGMENT:
            continue
        x1, y1 = pcbnew.ToMM(dr.GetStart().x), pcbnew.ToMM(dr.GetStart().y)
        x2, y2 = pcbnew.ToMM(dr.GetEnd().x), pcbnew.ToMM(dr.GetEnd().y)
        if abs(y1 - y2) > 0.05:
            continue
        xa, xb = min(x1, x2), max(x1, x2)
        tab_list = top_tabs if abs(y1 - Y_TOP_BRD) < 0.05 else (bot_tabs if abs(y1 - Y_BOT_BRD) < 0.05 else [])
        cuts = [(xc - TW / 2.0, xc + TW / 2.0) for xc in tab_list if xa < xc - TW / 2.0 and xb > xc + TW / 2.0]
        if cuts:
            to_remove.append(dr)
            cuts.sort()
            cur = xa
            for (c0, c1) in cuts:
                to_add_segs.append((cur, y1, c0, y1))
                cur = c1
            to_add_segs.append((cur, y1, xb, y1))

    for dr in to_remove:
        brd_l.Remove(dr)

    # Top Rail outer perimeter + segmented inner edge + vertical tab bridges
    to_add_segs.append((X_MIN_P, Y_TOP_RAIL_OUT, X_MAX_P, Y_TOP_RAIL_OUT))
    to_add_segs.append((X_MIN_P, Y_TOP_RAIL_OUT, X_MIN_P, Y_TOP_RAIL_IN))
    to_add_segs.append((X_MAX_P, Y_TOP_RAIL_OUT, X_MAX_P, Y_TOP_RAIL_IN))
    cur = X_MIN_P
    for xc in sorted(top_tabs):
        to_add_segs.append((cur, Y_TOP_RAIL_IN, xc - TW / 2.0, Y_TOP_RAIL_IN))
        to_add_segs.append((xc - TW / 2.0, Y_TOP_RAIL_IN, xc - TW / 2.0, Y_TOP_BRD))
        to_add_segs.append((xc + TW / 2.0, Y_TOP_RAIL_IN, xc + TW / 2.0, Y_TOP_BRD))
        cur = xc + TW / 2.0
    to_add_segs.append((cur, Y_TOP_RAIL_IN, X_MAX_P, Y_TOP_RAIL_IN))

    # Bottom Rail outer perimeter + segmented inner edge + vertical tab bridges
    to_add_segs.append((X_MIN_P, Y_BOT_RAIL_OUT, X_MAX_P, Y_BOT_RAIL_OUT))
    to_add_segs.append((X_MIN_P, Y_BOT_RAIL_IN, X_MIN_P, Y_BOT_RAIL_OUT))
    to_add_segs.append((X_MAX_P, Y_BOT_RAIL_IN, X_MAX_P, Y_BOT_RAIL_OUT))
    cur = X_MIN_P
    for xc in sorted(bot_tabs):
        to_add_segs.append((cur, Y_BOT_RAIL_IN, xc - TW / 2.0, Y_BOT_RAIL_IN))
        to_add_segs.append((xc - TW / 2.0, Y_BOT_BRD, xc - TW / 2.0, Y_BOT_RAIL_IN))
        to_add_segs.append((xc + TW / 2.0, Y_BOT_BRD, xc + TW / 2.0, Y_BOT_RAIL_IN))
        cur = xc + TW / 2.0
    to_add_segs.append((cur, Y_BOT_RAIL_IN, X_MAX_P, Y_BOT_RAIL_IN))

    for (x1, y1, x2, y2) in to_add_segs:
        seg = pcbnew.PCB_SHAPE(brd_l)
        seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
        seg.SetLayer(pcbnew.Edge_Cuts)
        seg.SetWidth(pcbnew.FromMM(0.10))
        seg.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(x1), pcbnew.FromMM(y1)))
        seg.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(x2), pcbnew.FromMM(y2)))
        brd_l.Add(seg)

    mb_fp = pcbnew.FOOTPRINT(brd_l)
    mb_fp.SetReference("PANEL_RAILS")
    mb_fp.SetValue("JLCPCB_SMT_Rails")
    mb_fp.SetAttributes(pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    mb_fp.SetPosition(pcbnew.VECTOR2I(0, 0))

    def add_npth(x_mm: float, y_mm: float, dia_mm: float):
        pad = pcbnew.PAD(mb_fp)
        pad.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
        pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
        pad.SetSize(pcbnew.VECTOR2I(pcbnew.FromMM(dia_mm), pcbnew.FromMM(dia_mm)))
        pad.SetDrillSize(pcbnew.VECTOR2I(pcbnew.FromMM(dia_mm), pcbnew.FromMM(dia_mm)))
        pad.SetLayerSet(pad.UnplatedHoleMask())
        pad.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x_mm), pcbnew.FromMM(y_mm)))
        mb_fp.Add(pad)

    for xc in top_tabs:
        for k in range(-2, 3):
            add_npth(xc + k * 0.80, Y_TOP_BRD - 0.15, 0.50)
    for xc in bot_tabs:
        for k in range(-2, 3):
            add_npth(xc + k * 0.80, Y_BOT_BRD + 0.15, 0.50)
    for tx, ty in [
        (X_MIN_P + 4.0, Y_TOP_RAIL_OUT + 2.5), (X_MAX_P - 4.0, Y_TOP_RAIL_OUT + 2.5),
        (X_MIN_P + 4.0, Y_BOT_RAIL_IN + 2.5),  (X_MAX_P - 4.0, Y_BOT_RAIL_IN + 2.5),
    ]:
        add_npth(tx, ty, 2.00)
    brd_l.Add(mb_fp)

    filler = pcbnew.ZONE_FILLER(brd_l)
    filler.Fill(brd_l.Zones())
    pcbnew.SaveBoard(str(panel_pcb), brd_l)
    return panel_pcb


def run():
    print("=== 1. Building Factory-Grade 5mm-Rail JLCPCB SMT Panel (Left + Right) ===")
    panel_pcb = build_smt_rail_panel()
    panel_drc = PANEL_DIR / "drc_report.json"
    subprocess.run(
        [KICAD_CLI, "pcb", "drc", "--refill-zones", "--save-board", "--severity-all", "--format", "json",
         "-o", str(panel_drc), str(panel_pcb)],
        check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    drc_p = json.loads(panel_drc.read_text(encoding="utf-8"))
    p_errs = [v for v in drc_p.get("violations", []) if v["severity"] == "error"]
    p_un = drc_p.get("unconnected_items", [])
    print(f"Panel real KiCad DRC: errors={len(p_errs)}, unconnected={len(p_un)}")
    for e in p_errs[:10]:
        print("  [PANEL ERR]", e["type"], e["description"])

    print("\n=== 2. Exporting JLCPCB Gerbers, Drills, SMT BOM, CPL & Visual SVGs ===")
    jobs = [
        ("split75_left",  KICAD_DIR / "split75_left" / "split75_left.kicad_pcb",   PROD_DIR / "split75_left",  "SPINE75_left",  KICAD_DIR / "split75_left" / "split75_left_pcb_preview.svg"),
        ("split75_right", KICAD_DIR / "split75_right" / "split75_right.kicad_pcb", PROD_DIR / "split75_right", "SPINE75_right", KICAD_DIR / "split75_right" / "split75_right_pcb_preview.svg"),
        ("split75_panel", panel_pcb,                                               PROD_DIR / "split75_panel", "SPINE75_panel", PANEL_DIR / "split75_panel_pcb_preview.svg"),
    ]
    for label, pcb_p, out_d, pref, svg_p in jobs:
        res = export_board_package(pcb_p, out_d, pref, svg_p)
        print(f"  [{label}] ZIP={res['zip'].relative_to(ROOT)} ({res['gerber_files']} files), SMT={res['smt_parts']} parts ({res['bom_lines']} BOM lines), SVG={res['svg'].relative_to(ROOT)}")

    final_cpl = ROOT / "bom" / "jlcpcb_smt_cpl_final.csv"
    final_cpl.write_text((PROD_DIR / "split75_panel" / "SPINE75_panel_cpl.csv").read_text(encoding="utf-8"), encoding="utf-8")
    print(f"\nSynced final panel CPL -> {final_cpl.relative_to(ROOT)}")


if __name__ == "__main__":
    run()
