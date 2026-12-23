"""Layer 0: Central Repository Paths & External Toolchain Discovery (Pure Stdlib)."""

import os
import shutil
from pathlib import Path
from typing import Optional

# Repository root: <repo>/scripts/spec/paths.py -> parents[2]
ROOT = Path(__file__).resolve().parents[2]

# Top-level domain output directories
DIR_BOM = ROOT / "bom"
DIR_CONFIG = ROOT / "config"
DIR_SHIELD = DIR_CONFIG / "boards" / "shields" / "split75"
DIR_WORKFLOWS = ROOT / ".github" / "workflows"
DIR_DOCS = ROOT / "docs"
DIR_BRAND = DIR_DOCS / "brand"
DIR_ERGOGEN = ROOT / "ergogen"

DIR_HARDWARE = ROOT / "hardware"
DIR_CASE = DIR_HARDWARE / "case"
DIR_ACRYLIC = DIR_CASE / "acrylic"
DIR_3D = DIR_CASE / "3d_print"
DIR_NAMEPLATE = DIR_CASE / "nameplate"
DIR_PLATE_GERBERS = DIR_CASE / "plate_fr4_gerbers"

DIR_KICAD = DIR_HARDWARE / "kicad"
DIR_KICAD_PLATE = DIR_KICAD / "plate_fr4"
DIR_KICAD_PANEL = DIR_KICAD / "split75_panel"
DIR_KICAD_PROD = DIR_KICAD / "production"

_KICAD_WINDOWS_DEFAULTS = [
    Path(r"C:\Users\admin\AppData\Local\Programs\KiCad\10.0\bin"),
    Path(r"C:\Program Files\KiCad\10.0\bin"),
    Path(r"C:\Program Files\KiCad\9.0\bin"),
    Path(r"C:\Program Files\KiCad\8.0\bin"),
]


def find_kicad_bin_dir() -> Optional[Path]:
    """Locate KiCad bin directory via env KICAD_BIN_DIR, PATH, or standard install paths."""
    env_dir = os.environ.get("KICAD_BIN_DIR")
    if env_dir:
        p = Path(env_dir)
        if (p / "kicad-cli.exe").exists() or (p / "kicad-cli").exists():
            return p

    cli_on_path = shutil.which("kicad-cli")
    if cli_on_path:
        return Path(cli_on_path).resolve().parent

    for cand in _KICAD_WINDOWS_DEFAULTS:
        if (cand / "kicad-cli.exe").exists():
            return cand
    return None


def find_kicad_cli() -> Path:
    """Return path to `kicad-cli` executable (raises clear error if missing)."""
    bin_dir = find_kicad_bin_dir()
    if bin_dir is not None:
        for name in ("kicad-cli.exe", "kicad-cli"):
            exe = bin_dir / name
            if exe.exists():
                return exe
    raise FileNotFoundError(
        "kicad-cli not found. Install KiCad 10 or set environment variable KICAD_BIN_DIR."
    )


def find_kicad_python() -> Path:
    """Return path to KiCad's bundled Python (with native `pcbnew`)."""
    bin_dir = find_kicad_bin_dir()
    if bin_dir is not None:
        for name in ("python.exe", "python3", "python"):
            exe = bin_dir / name
            if exe.exists():
                return exe
    raise FileNotFoundError(
        "KiCad bundled Python not found. Install KiCad 10 or set KICAD_BIN_DIR."
    )
