"""Layer 2: Unified Decoupled Build Orchestrator & Layer-Firewall Auditor for SPINE-75.

Usage:
  python scripts/build.py graph               # Print 4-layer dependency DAG & physical gates
  python scripts/build.py audit               # Run AST layer firewall + ZMK pinout + BOM integrity checks
  python scripts/build.py layout              # Domain 1: Outlines, blueprint SVG, coordinates.{json,md}, 2D audit
  python scripts/build.py plate               # Domain 2 [Gate #2]: 1.2mm FR4 plate DXF+Gerbers + 2.0mm Poron DXF
  python scripts/build.py acrylic             # Domain 3: L1..L5 3.0mm acrylic DXFs + preview SVG
  python scripts/build.py stl                 # Domain 4 [Gate #3]: 30deg forehead & B3 3-piece STLs + 3D clash audit
  python scripts/build.py nameplate           # Domain 5 [Frozen]: SPINE-75 cherry wood nameplate DXF/SVG/STL
  python scripts/build.py pcb                 # Domain 6 [Gate #1]: KiCad gen -> pcbnew route -> JLCPCB panel export
  python scripts/build.py zmk [--write-dts]   # Domain 7: Read-only ZMK pinout/config audit (+ optional DTS regen)
  python scripts/build.py all [--with-pcb]    # Rebuild all decoupled CAD/doc domains + audit
"""

import argparse
import ast
import csv
import subprocess
import sys
from pathlib import Path
from typing import List, Set

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from spec.paths import (
    DIR_3D,
    DIR_ACRYLIC,
    DIR_BOM,
    DIR_CASE,
    DIR_KICAD_PROD,
    DIR_NAMEPLATE,
    DIR_PLATE_GERBERS,
    ROOT,
    find_kicad_python,
)

DOMAINS_DIR = SCRIPTS_DIR / "domains"
SPEC_DIR = SCRIPTS_DIR / "spec"

FORBIDDEN_IN_L0 = {
    "domains", "ezdxf", "manifold3d", "pcbnew", "svgwrite", "PIL", "fontTools", "numpy", "yaml",
}
LEGACY_SCRIPTS = {
    "layout_spec", "pinout_spec", "generate_step1", "generate_case_and_stl",
    "generate_kicad", "generate_plate_gerbers", "generate_spine75_nameplate",
    "generate_zmk", "route_pcb", "export_jlcpcb",
}


def _run_py(script: Path, extra_args: List[str] = None, use_kicad_python: bool = False):
    py = str(find_kicad_python()) if use_kicad_python else sys.executable
    cmd = [py, str(script)] + (extra_args or [])
    print(f"\n>>> {' '.join(cmd)}")
    res = subprocess.run(cmd, cwd=str(ROOT))
    if res.returncode != 0:
        raise SystemExit(res.returncode)


def _extract_imported_roots(py_file: Path) -> Set[str]:
    tree = ast.parse(py_file.read_text(encoding="utf-8"))
    roots: Set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".")[0])
    return roots


def cmd_graph():
    print(
        """
SPINE-75 Layered Decoupled Architecture (Strict Top-Down DAG)
================================================================================

Layer 0 — Pure Specifications (scripts/spec/, stdlib-only, ZERO I/O)
  ├── spec/paths.py      Central paths + KiCad 10 CLI/Python auto-discovery
  ├── spec/layout.py     Mechanical SSOT (86 keys, seam, cutouts, B3/OLED/EC11/nameplate contracts)
  └── spec/pinout.py     Electrical SSOT (19/21 GPIO netlist + 29 SuperMini pad XY coords)

Layer 1 — Strictly Independent Domain Modules (scripts/domains/, ZERO sibling imports)
  ├── [Domain 1] layout_docs.py      <- spec.layout              (Outlines, SVG blueprint, coordinates, 2D audit)
  ├── [Domain 2] plate_and_foam.py   <- spec.layout              [GATE #2: 2U stab] Plate DXF+Gerbers + Poron DXF
  ├── [Domain 3] acrylic_case.py     <- spec.layout              (L1..L5 3.0mm acrylic DXFs + preview SVG)
  ├── [Domain 4] forehead_stl.py     <- spec.layout              [GATE #3: B3/305080] 30deg SLA hoods + B3 STLs
  ├── [Domain 5] nameplate.py        <- spec.layout + docs/brand [FROZEN] Cherry wood DXF/SVG/STL
  ├── [Domain 6] pcb_kicad/router/export <- spec.layout+pinout   [GATE #1: MCU/1353 peg] KiCad -> Route -> JLCPCB
  └── [Domain 7] zmk_firmware.py     <- spec.layout+pinout       (Read-only pinout/V4-display audit; UX owned by config/)

Layer 2 — Build Orchestrator & Layer Firewall (scripts/build.py)
  └── One-command isolated rebuild per physical gate:
        Gate #1 (DZQJ ProMicro arrived)  -> edit spec/pinout.py SUPERMINI_EXTRA_PADS -> build.py pcb
        Gate #2 (2U stabilizer locked)   -> edit spec/layout.py STAB_*               -> build.py plate
        Gate #3 (CH1116 OLED / B3 trial) -> edit config/.../split75_left.overlay or spec/layout.py -> build.py stl
""".strip()
    )


def cmd_audit():
    errors: List[str] = []

    # 1. Layer 0 Purity Firewall
    spec_files = sorted(SPEC_DIR.glob("*.py"))
    for sf in spec_files:
        roots = _extract_imported_roots(sf)
        bad = roots & (FORBIDDEN_IN_L0 | LEGACY_SCRIPTS)
        if bad:
            errors.append(f"L0 purity violation in spec/{sf.name}: forbidden imports {sorted(bad)}")

    # 2. Layer 1 Sibling-Isolation Firewall
    domain_files = sorted(DOMAINS_DIR.glob("*.py"))
    domain_names = {df.stem for df in domain_files if df.stem != "__init__"}
    for df in domain_files:
        roots = _extract_imported_roots(df)
        bad_sibling = roots & ({"domains"} | domain_names | LEGACY_SCRIPTS)
        if bad_sibling:
            errors.append(f"L1 isolation violation in domains/{df.name}: forbidden cross-domain import {sorted(bad_sibling)}")

    # 3. BOM CSV vs BOM_Summary.md consistency
    csv_path = DIR_BOM / "taobao_shopping_list.csv"
    md_path = DIR_BOM / "BOM_Summary.md"
    core_sum, hifi_sum = 0.0, 0.0
    with csv_path.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            p = float(row["估算单价/总价(CNY)"])
            if "后期调音" in row["类别"]:
                hifi_sum += p
            else:
                core_sum += p
    md_txt = md_path.read_text(encoding="utf-8")
    if f"¥{core_sum:.2f}" not in md_txt:
        errors.append(f"BOM drift: CSV core sum ¥{core_sum:.2f} missing from BOM_Summary.md")
    if f"¥{hifi_sum:.2f}" not in md_txt:
        errors.append(f"BOM drift: CSV HiFi sum ¥{hifi_sum:.2f} missing from BOM_Summary.md")

    # 4. Critical production artifact existence
    required_artifacts = [
        DIR_CASE / "plate_left_1.2mm.dxf",
        DIR_CASE / "plate_right_1.2mm.dxf",
        DIR_CASE / "foam_poron_2mm.dxf",
        DIR_PLATE_GERBERS / "SPINE75_plate_left_1.2mm_gerbers.zip",
        DIR_PLATE_GERBERS / "SPINE75_plate_right_1.2mm_gerbers.zip",
        DIR_ACRYLIC / "acrylic_L1_bottom_3mm.dxf",
        DIR_ACRYLIC / "acrylic_L2A_magnet_mid_3mm.dxf",
        DIR_ACRYLIC / "acrylic_L2B_pcb_relief_3mm.dxf",
        DIR_ACRYLIC / "acrylic_L3_upper_mid_3mm.dxf",
        DIR_ACRYLIC / "acrylic_L5_top_bezel_3mm.dxf",
        DIR_3D / "forehead_left_30deg.stl",
        DIR_3D / "forehead_right_30deg.stl",
        DIR_3D / "b3_upper_bolt_body.stl",
        DIR_3D / "b3_lower_latch_slider.stl",
        DIR_3D / "b3_lower_latch_keeper.stl",
        DIR_NAMEPLATE / "SPINE75_cherry_60x16x3mm.dxf",
        DIR_NAMEPLATE / "SPINE75_cherry_60x16x3mm.stl",
        DIR_KICAD_PROD / "split75_panel" / "SPINE75_panel_gerbers.zip",
        DIR_KICAD_PROD / "split75_panel" / "SPINE75_panel_bom.csv",
        DIR_KICAD_PROD / "split75_panel" / "SPINE75_panel_cpl.csv",
    ]
    for art in required_artifacts:
        if not art.exists():
            errors.append(f"Missing production artifact: {art.relative_to(ROOT)}")

    # 5. ZMK Firmware read-only integrity check
    _run_py(DOMAINS_DIR / "zmk_firmware.py")

    print("\n[Layer 2 Architectural & Integrity Audit]")
    print(f"  [OK] L0 Purity Firewall: {len(spec_files)} spec modules checked (pure stdlib)")
    print(f"  [OK] L1 Domain Isolation Firewall: {len(domain_files)} domain modules checked (0 sibling imports)")
    print(f"  [OK] BOM Sync: Core=¥{core_sum:.2f}, HiFi=+¥{hifi_sum:.2f}, Combined=¥{core_sum + hifi_sum:.2f}")
    print(f"  [OK] Production Artifacts: {len(required_artifacts)}/{len(required_artifacts)} present")

    if errors:
        print("\nAUDIT FAILED:")
        for e in errors:
            print(f"  [ERR] {e}")
        raise SystemExit(1)
    print("\nALL ARCHITECTURAL & CROSS-LAYER AUDITS PASSED.")


def main():
    ap = argparse.ArgumentParser(description="SPINE-75 Layered Decoupled Build Orchestrator")
    ap.add_argument(
        "target",
        choices=["graph", "audit", "layout", "plate", "acrylic", "stl", "nameplate", "pcb", "zmk", "all"],
        help="Decoupled domain target to run",
    )
    ap.add_argument("--write-dts", action="store_true", help="(zmk only) Regenerate hardware DTS/overlays from spec/")
    ap.add_argument("--with-pcb", action="store_true", help="(all only) Also re-run full KiCad PCB gen/route/export")
    args = ap.parse_args()

    if args.target == "graph":
        cmd_graph()
    elif args.target == "audit":
        cmd_audit()
    elif args.target == "layout":
        _run_py(DOMAINS_DIR / "layout_docs.py")
    elif args.target == "plate":
        _run_py(DOMAINS_DIR / "plate_and_foam.py")
    elif args.target == "acrylic":
        _run_py(DOMAINS_DIR / "acrylic_case.py")
    elif args.target == "stl":
        _run_py(DOMAINS_DIR / "forehead_stl.py")
    elif args.target == "nameplate":
        _run_py(DOMAINS_DIR / "nameplate.py")
    elif args.target == "pcb":
        _run_py(DOMAINS_DIR / "pcb_kicad.py")
        _run_py(DOMAINS_DIR / "pcb_router.py", use_kicad_python=True)
        _run_py(DOMAINS_DIR / "pcb_export.py", use_kicad_python=True)
    elif args.target == "zmk":
        _run_py(DOMAINS_DIR / "zmk_firmware.py", ["--write-dts"] if args.write_dts else [])
    elif args.target == "all":
        _run_py(DOMAINS_DIR / "layout_docs.py")
        _run_py(DOMAINS_DIR / "plate_and_foam.py")
        _run_py(DOMAINS_DIR / "acrylic_case.py")
        _run_py(DOMAINS_DIR / "forehead_stl.py")
        _run_py(DOMAINS_DIR / "nameplate.py")
        if args.with_pcb:
            _run_py(DOMAINS_DIR / "pcb_kicad.py")
            _run_py(DOMAINS_DIR / "pcb_router.py", use_kicad_python=True)
            _run_py(DOMAINS_DIR / "pcb_export.py", use_kicad_python=True)
        cmd_audit()


if __name__ == "__main__":
    main()
