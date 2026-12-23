"""Layer 0: Single Source of Truth for SPINE-75 (Split75-ChocV2) Mechanical Geometry.

Pure Python stdlib only — zero file I/O, zero third-party CAD dependencies.
Coordinate convention (Internal / SVG / Layout):
  - Origin (0, 0) = top-left corner of the 16U x 6U key grid (top-left edge of Esc).
  - +X = right (0 .. 304.80 mm)
  - +Y = down  (0 .. 114.30 mm for 6 key rows; Forehead sits at negative Y: -36.5 .. -2.5 mm)
When exporting to DXF / KiCad (Cartesian +Y up), Y is cleanly inverted: y_dxf = -y_layout.
All units are millimeters (mm) unless suffixed with `_u`.
"""

from dataclasses import dataclass, asdict
from typing import List, Tuple

# ==============================================================================
# Core Mechanical Constants (mm)
# ==============================================================================
U = 19.05
TOTAL_WIDTH_U = 16.0
KEY_GRID_W = TOTAL_WIDTH_U * U          # 304.80 mm
KEY_GRID_H = 6.0 * U                    # 114.30 mm

# Case outer margins & forehead dimensions
BEZEL_L = 7.5                           # Left outer acrylic wall (room for M2 standoffs)
BEZEL_R = 7.5                           # Right outer acrylic wall
BEZEL_B = 7.5                           # Bottom outer acrylic wall
BEZEL_T = 6.0                           # Top outer bezel above forehead internal zone
FOREHEAD_H = 34.0                       # Internal forehead depth (fits 30deg 1.3" OLED + Ø24mm wheel + SuperMini)
FOREHEAD_GAP = 2.5                      # Bridge strip between forehead and F-row
OUTER_CHAMFER = 3.0                     # Unified C3.0 x 45 deg mecha chamfer on all 4 outer corners

# Derived global bounding box (merged 16U)
CASE_X_MIN = -BEZEL_L                   # -7.50 mm
CASE_X_MAX = KEY_GRID_W + BEZEL_R       # 312.30 mm  -> Total merged width = 319.80 mm
FOREHEAD_Y_BOT = -FOREHEAD_GAP          # -2.50 mm
FOREHEAD_Y_TOP = FOREHEAD_Y_BOT - FOREHEAD_H  # -36.50 mm
CASE_Y_MIN = FOREHEAD_Y_TOP - BEZEL_T   # -42.50 mm
CASE_Y_MAX = KEY_GRID_H + BEZEL_B       # 121.80 mm  -> Total merged depth = 164.30 mm

# Inner interlocking split seam clearance (per side)
# 0.25 mm per half = 0.50 mm total gap between left/right PCBs & plates
# Keeps merged keycap pitch across seam at exact 19.05 mm!
SEAM_HALF_GAP = 0.25

# ==============================================================================
# Gate #2 Tunable Parameters: Switch & 2U Plate-Mount Stabilizer Cutouts
# (Edit ONLY this section when 2U low-profile stabilizer model is locked,
#  then run: python scripts/build.py plate)
# ==============================================================================
SWITCH_CUTOUT = 14.00                   # 14.0 x 14.0 mm (+ corner relief notches) for Choc V2 (13.95±0.05mm) on 1.2mm FR4
STAB_2U_OFFSET_X = 11.938               # Standard MX 2U stabilizer stem offset (±11.938 mm)
# Standard MX plate-mount stabilizer cutout (wire on SOUTH/+Y side to avoid north-facing RGB!)
STAB_HOUSING_W = 6.75                   # Width of each stabilizer pocket
STAB_HOUSING_H = 14.00                  # Main height of stabilizer pocket
STAB_TOP_EXT = 6.75                     # Distance from center toward North (-Y)
STAB_BOT_EXT = 7.25                     # Distance from center toward South (+Y, wire side)
STAB_WIRE_NOTCH_W = 3.20                # Small wire slot clearance
STAB_WIRE_NOTCH_H = 1.50

# ==============================================================================
# Shared Mechanical Interface Contracts (Cross-Domain Tolerances & Dimensions)
# ==============================================================================
# M2 Mounting Hardware & SLA Compensation
M2_HOLE_DIA = 2.20                      # M2 screw clearance hole
M2_STANDOFF_OD = 3.50                   # Brass/nylon standoff OD keepout
SLA_INSERT_BORE_DIA = 3.76              # M2x3.5x3mm knurled insert bore (compensated -0.12mm SLA UV light bleed)

# Neodymium Bar Magnets (embedded in lower 3mm acrylic middle frame along seam)
MAGNET_LEN = 10.0                       # Along vertical seam (Y)
MAGNET_W = 3.0                          # Perpendicular to seam (X)
MAGNET_THICK = 2.0                      # Thickness (Z)

# Interchangeable Cherry Wood Nameplate Contract (shared by nameplate.py & forehead_stl.py)
NAMEPLATE_W = 60.0                      # Physical wood plate width (forehead pocket = 60.4mm)
NAMEPLATE_H = 16.0                      # Physical wood plate height (forehead pocket = 16.4mm)
NAMEPLATE_THICK = 3.0                   # 3.0 mm American Cherry Wood
NAMEPLATE_CHAMFER = 2.5                 # C2.5 x 45 deg mecha chamfer
NAMEPLATE_MAG_POCKET_DIA = 6.2          # Rear shallow laser pocket for Ø6x1mm N52 magnet

# Forehead Functional Feature Contracts
EC11_WELL_DIA = 23.4                    # Right forehead knob well for Ø21x17mm silver aluminum knob
B3_LOWER_SLOT_Y0 = 102.4                # L2A lower latch keeper channel Y start
B3_LOWER_SLOT_Y1 = 112.6                # L2A lower latch keeper channel Y end
B3_CAM_LOCK_ANGLE_DEG = 22.0            # Rear bayonet cam-lock angle (O-ring preloaded, zero wall clash)

# ==============================================================================
# Split Seam Breakpoints (in U from x=0)
# ==============================================================================
# Forehead, Row 0 (F6/F7), Row 1 (6/7): 7.00U
# Row 2 (T/Y): 6.50U
# Row 3 (G/H): 6.75U
# Row 4 (B/N), Row 5 (LSpace/RSpace): 7.25U
SEAM_STEPS_U = [
    ("forehead_r0_r1", 7.00, CASE_Y_MIN, 2.0 * U),
    ("r2",             6.50, 2.0 * U,    3.0 * U),
    ("r3",             6.75, 3.0 * U,    4.0 * U),
    ("r4_r5",          7.25, 4.0 * U,    CASE_Y_MAX),
]


@dataclass
class KeyDef:
    key_id: str
    label: str
    side: str          # 'L' or 'R'
    row: int           # 0..5
    col_idx: int       # sequential index within side+row
    x_u: float         # left edge in U
    y_u: float         # top edge in U (== row)
    w_u: float         # width in U
    h_u: float = 1.0
    stab: bool = False # True for 2U MX plate-mount stabilizer (>= 2.0U)

    @property
    def cx(self) -> float:
        return (self.x_u + self.w_u / 2.0) * U

    @property
    def cy(self) -> float:
        return (self.y_u + self.h_u / 2.0) * U

    @property
    def x_left(self) -> float:
        return self.x_u * U

    @property
    def x_right(self) -> float:
        return (self.x_u + self.w_u) * U

    @property
    def y_top(self) -> float:
        return self.y_u * U

    @property
    def y_bot(self) -> float:
        return (self.y_u + self.h_u) * U


@dataclass
class ModuleBox:
    mod_id: str
    label: str
    side: str          # 'L' or 'R'
    kind: str          # 'oled' | 'roller_slot' | 'roller_enc' | 'roller_sw' | 'ec11' | 'mcu' | 'switch' | 'reset' | 'battery' | 'nameplate'
    cx: float
    cy: float
    w: float
    h: float
    note: str = ""
    radius: float = 0.0 # Optional circular clearance radius (e.g. EC11 Ø23.4mm well)


@dataclass
class HoleDef:
    hole_id: str
    side: str
    cx: float
    cy: float
    dia: float
    purpose: str       # 'case_m2' | 'hood_m2'


@dataclass
class MagnetDef:
    mag_id: str
    side: str
    cx: float
    cy: float
    w: float           # X size (3.0mm)
    h: float           # Y size (10.0mm)
    polarity: str      # 'N' or 'S' facing seam


def build_keys() -> List[KeyDef]:
    """Generate all 86 keys (37 Left + 49 Right) for locked 16U Split75 layout."""
    raw_rows = [
        # Row 0: Compact F-row (no gaps), split 7.0U | 9.0U
        (
            [("Esc", 1, False), ("F1", 1, False), ("F2", 1, False), ("F3", 1, False),
             ("F4", 1, False), ("F5", 1, False), ("F6", 1, False)],
            [("F7", 1, False), ("F8", 1, False), ("F9", 1, False), ("F10", 1, False),
             ("F11", 1, False), ("F12", 1, False), ("PrtSc", 1, False), ("Ins", 1, False), ("Del", 1, False)],
        ),
        # Row 1: Numbers, split 7.0U | 9.0U
        (
            [("`~", 1, False), ("1", 1, False), ("2", 1, False), ("3", 1, False),
             ("4", 1, False), ("5", 1, False), ("6", 1, False)],
            [("7", 1, False), ("8", 1, False), ("9", 1, False), ("0", 1, False),
             ("-", 1, False), ("=", 1, False), ("Backspace", 2.0, True), ("Home", 1, False)],
        ),
        # Row 2: QWERTY, split 6.5U | 9.5U
        (
            [("Tab", 1.5, False), ("Q", 1, False), ("W", 1, False), ("E", 1, False),
             ("R", 1, False), ("T", 1, False)],
            [("Y", 1, False), ("U", 1, False), ("I", 1, False), ("O", 1, False),
             ("P", 1, False), ("[", 1, False), ("]", 1, False), ("\\", 1.5, False), ("PgUp", 1, False)],
        ),
        # Row 3: ASDF, split 6.75U | 9.25U
        (
            [("Caps", 1.75, False), ("A", 1, False), ("S", 1, False), ("D", 1, False),
             ("F", 1, False), ("G", 1, False)],
            [("H", 1, False), ("J", 1, False), ("K", 1, False), ("L", 1, False),
             (";", 1, False), ("'", 1, False), ("Enter", 2.25, True), ("PgDn", 1, False)],
        ),
        # Row 4: ZXCV, split 7.25U | 8.75U
        (
            [("LShift", 2.25, True), ("Z", 1, False), ("X", 1, False), ("C", 1, False),
             ("V", 1, False), ("B", 1, False)],
            [("N", 1, False), ("M", 1, False), (",", 1, False), (".", 1, False),
             ("/", 1, False), ("RShift", 1.75, False), ("Up", 1, False), ("End", 1, False)],
        ),
        # Row 5: Bottom Row (Option 2 Locked: Ctrl|Win|Alt|Fn|2.25U | 2.75U|RAlt|RFn|RCtrl|<-|v|->)
        (
            [("LCtrl", 1.25, False), ("LWin", 1.25, False), ("LAlt", 1.25, False),
             ("LFn", 1.25, False), ("LSpace", 2.25, True)],
            [("RSpace", 2.75, True), ("RAlt", 1, False), ("RFn", 1, False), ("RCtrl", 1, False),
             ("Left", 1, False), ("Down", 1, False), ("Right", 1, False)],
        ),
    ]

    keys: List[KeyDef] = []
    for r_idx, (left_list, right_list) in enumerate(raw_rows):
        cur_u = 0.0
        for c_idx, (lbl, w_u, stab) in enumerate(left_list):
            keys.append(KeyDef(
                key_id=f"L_R{r_idx}_C{c_idx}",
                label=lbl, side="L", row=r_idx, col_idx=c_idx,
                x_u=cur_u, y_u=float(r_idx), w_u=float(w_u), stab=stab
            ))
            cur_u += w_u
        for c_idx, (lbl, w_u, stab) in enumerate(right_list):
            keys.append(KeyDef(
                key_id=f"R_R{r_idx}_C{c_idx}",
                label=lbl, side="R", row=r_idx, col_idx=c_idx,
                x_u=cur_u, y_u=float(r_idx), w_u=float(w_u), stab=stab
            ))
            cur_u += w_u
    return keys


def build_forehead_modules() -> List[ModuleBox]:
    """Exact placement of all Forehead & Under-PCB modules in mm."""
    fh_cy = (FOREHEAD_Y_TOP + FOREHEAD_Y_BOT) / 2.0  # -19.50 mm

    return [
        # --- LEFT FOREHEAD (x: 0 .. 133.10 mm, y: -36.50 .. -2.50 mm) ---
        ModuleBox(
            "L_ROLLER_SLOT", "鼠标滚轮沉槽", "L", "roller_slot",
            cx=26.0, cy=fh_cy, w=9.5, h=26.0,
            note="PCB through-slot for Ø24mm mouse wheel (lower arc drops into cavity)"
        ),
        ModuleBox(
            "L_ROLLER_ENC", "鼠标编码器", "L", "roller_enc",
            cx=16.5, cy=fh_cy, w=6.5, h=11.0,
            note="Kailh/TTC 9mm or 11mm mouse encoder (1.75mm hex shaft)"
        ),
        ModuleBox(
            "L_ROLLER_SW", "中键微动", "L", "roller_sw",
            cx=36.0, cy=fh_cy + 1.5, w=6.5, h=12.8,
            note="Mouse wheel middle-click microswitch"
        ),
        ModuleBox(
            "L_PWR_SW", "左电源开关", "L", "switch",
            cx=46.5, cy=CASE_Y_MIN + 3.0, w=8.7, h=4.4,
            note="SK12D07VG4 2.0mm-pitch 90-deg side slide switch (4mm handle) accessible from top edge"
        ),
        ModuleBox(
            "L_MCU", "左 SuperMini nRF52840", "L", "mcu",
            cx=62.5, cy=CASE_Y_MIN + 33.3 / 2.0 + 0.5, w=18.0, h=33.3,
            note="Central MCU, USB-C flush at top edge (y=-42.5mm)"
        ),
        ModuleBox(
            "L_RST_SW", "左复位", "L", "reset",
            cx=76.5, cy=CASE_Y_MIN + 4.0, w=4.5, h=4.5,
            note="Tactile reset switch (double-tap for UF2 bootloader)"
        ),
        ModuleBox(
            "L_OLED", "1.3\" SH1106 OLED (30°)", "L", "oled",
            cx=103.0, cy=fh_cy, w=35.4, h=29.0,
            note="Active display 29.4x14.7mm inside 3D-printed 30deg forehead hood; 4-pin I2C header below"
        ),

        # --- RIGHT FOREHEAD (x: 133.60 .. 304.80 mm, y: -36.50 .. -2.50 mm) ---
        ModuleBox(
            "R_NAMEPLATE", "SPINE-75 磁吸铭牌 (60×16)", "R", "nameplate",
            cx=180.0, cy=fh_cy, w=NAMEPLATE_W, h=NAMEPLATE_H,
            note="60x16x3mm cherry wood / brass interchangeable magnetic seesaw nameplate (C2.5 chamfers, rear Ø6.2 magnet)"
        ),
        ModuleBox(
            "R_MCU", "右 SuperMini nRF52840", "R", "mcu",
            cx=228.0, cy=CASE_Y_MIN + 33.3 / 2.0 + 0.5, w=18.0, h=33.3,
            note="Peripheral MCU, USB-C flush at top edge (y=-42.5mm)"
        ),
        ModuleBox(
            "R_PWR_SW", "右电源开关", "R", "switch",
            cx=245.5, cy=CASE_Y_MIN + 3.0, w=8.6, h=4.5,
            note="Right power slide switch accessible from top edge"
        ),
        ModuleBox(
            "R_RST_SW", "右复位", "R", "reset",
            cx=256.5, cy=CASE_Y_MIN + 4.0, w=4.5, h=4.5,
            note="Right tactile reset switch"
        ),
        ModuleBox(
            "R_EC11", "EC11 旋钮 (Ø21银)", "R", "ec11",
            cx=282.0, cy=fh_cy, w=14.0, h=14.0, radius=EC11_WELL_DIA / 2.0,
            note="EC11 15mm D-shaft encoder + Ø21x17mm solid silver knurled aluminum knob (Ø23.4mm well)"
        ),

        # --- UNDER-PCB LiPo BATTERY ZONES (305080: 3x50x80mm ~2000mAh w/ PCM) ---
        ModuleBox(
            "L_BATT", "左 305080 电池 (80×50×3)", "L", "battery",
            cx=62.0, cy=57.0, w=82.0, h=52.0,
            note="3.7V 305080 (3x50x80mm w/ PCM + PH2.0 plug) in 6.0mm L2 cavity + 0.3~0.5mm PP/PET anti-puncture sheet"
        ),
        ModuleBox(
            "R_BATT", "右 305080 电池 (80×50×3)", "R", "battery",
            cx=222.0, cy=57.0, w=82.0, h=52.0,
            note="3.7V 305080 (3x50x80mm w/ PCM + PH2.0 plug) in 6.0mm L2 cavity + 0.3~0.5mm PP/PET anti-puncture sheet"
        ),
    ]


def build_mounting_holes() -> List[HoleDef]:
    """M2 standoff/screw holes (Ø2.2mm) around outer acrylic bezel + forehead hood anchors."""
    x_l_edge = CASE_X_MIN + 3.75        # -3.75 mm
    x_r_edge = CASE_X_MAX - 3.75        # 308.55 mm
    y_t_edge = CASE_Y_MIN + 3.00        # -39.50 mm
    y_b_edge = CASE_Y_MAX - 3.75        # 118.05 mm

    return [
        # --- LEFT HALF CASE M2 HOLES ---
        HoleDef("L_M2_TL", "L", x_l_edge, y_t_edge, M2_HOLE_DIA, "case_m2"),
        HoleDef("L_M2_TM", "L", 82.0,     y_t_edge, M2_HOLE_DIA, "case_m2"),
        HoleDef("L_M2_TR", "L", 128.0,    y_t_edge, M2_HOLE_DIA, "case_m2"),
        HoleDef("L_M2_PL", "L", x_l_edge, 2.0,      M2_HOLE_DIA, "case_m2"),
        HoleDef("L_M2_ML", "L", x_l_edge, 57.15,    M2_HOLE_DIA, "case_m2"),
        HoleDef("L_M2_BL", "L", x_l_edge, y_b_edge, M2_HOLE_DIA, "case_m2"),
        HoleDef("L_M2_BM", "L", 66.0,     y_b_edge, M2_HOLE_DIA, "case_m2"),
        HoleDef("L_M2_BR", "L", 132.0,    y_b_edge, M2_HOLE_DIA, "case_m2"),
        HoleDef("L_HOOD_FL", "L", 7.0,   FOREHEAD_Y_BOT - 3.5, M2_HOLE_DIA, "hood_m2"),
        HoleDef("L_HOOD_FR", "L", 127.0, FOREHEAD_Y_BOT - 3.5, M2_HOLE_DIA, "hood_m2"),

        # --- RIGHT HALF CASE M2 HOLES ---
        HoleDef("R_M2_TL", "R", 139.0,    y_t_edge, M2_HOLE_DIA, "case_m2"),
        HoleDef("R_M2_TM", "R", 213.0,    y_t_edge, M2_HOLE_DIA, "case_m2"),
        HoleDef("R_M2_TR", "R", x_r_edge, y_t_edge, M2_HOLE_DIA, "case_m2"),
        HoleDef("R_M2_PR", "R", x_r_edge, 2.0,      M2_HOLE_DIA, "case_m2"),
        HoleDef("R_M2_MR", "R", x_r_edge, 57.15,    M2_HOLE_DIA, "case_m2"),
        HoleDef("R_M2_BL", "R", 144.0,    y_b_edge, M2_HOLE_DIA, "case_m2"),
        HoleDef("R_M2_BM", "R", 228.0,    y_b_edge, M2_HOLE_DIA, "case_m2"),
        HoleDef("R_M2_BR", "R", x_r_edge, y_b_edge, M2_HOLE_DIA, "case_m2"),
        HoleDef("R_HOOD_FL", "R", 140.0, FOREHEAD_Y_BOT - 3.5, M2_HOLE_DIA, "hood_m2"),
        HoleDef("R_HOOD_FR", "R", 299.0, FOREHEAD_Y_BOT - 3.5, M2_HOLE_DIA, "hood_m2"),
    ]


def build_magnets() -> List[MagnetDef]:
    """3 pairs of 10x3x2mm neodymium bar magnets along inner split seam."""
    recess = 0.6
    pairs = [
        ("MAG1_FH",   7.00 * U, (FOREHEAD_Y_TOP + FOREHEAD_Y_BOT) / 2.0, "N", "S"),
        ("MAG2_R01",  7.00 * U, 1.00 * U,                                "S", "N"),
        ("MAG3_R45",  7.25 * U, 5.00 * U,                                "N", "S"),
    ]
    mags: List[MagnetDef] = []
    for name, seam_x, cy, pol_l, pol_r in pairs:
        mags.append(MagnetDef(
            f"{name}_L", "L",
            cx=seam_x - SEAM_HALF_GAP - recess - MAGNET_W / 2.0,
            cy=cy, w=MAGNET_W, h=MAGNET_LEN, polarity=pol_l
        ))
        mags.append(MagnetDef(
            f"{name}_R", "R",
            cx=seam_x + SEAM_HALF_GAP + recess + MAGNET_W / 2.0,
            cy=cy, w=MAGNET_W, h=MAGNET_LEN, polarity=pol_r
        ))
    return mags


def get_seam_polyline(dx: float) -> List[Tuple[float, float]]:
    """Ordered seam vertices from top (CASE_Y_MIN) to bottom (CASE_Y_MAX)."""
    x_700 = 7.00 * U + dx
    x_650 = 6.50 * U + dx
    x_675 = 6.75 * U + dx
    x_725 = 7.25 * U + dx
    return [
        (x_700, CASE_Y_MIN),
        (x_700, 2.0 * U),
        (x_650, 2.0 * U),
        (x_650, 3.0 * U),
        (x_675, 3.0 * U),
        (x_675, 4.0 * U),
        (x_725, 4.0 * U),
        (x_725, CASE_Y_MAX),
    ]


def get_case_outline(side: str, outer_chamfer: float = OUTER_CHAMFER) -> List[Tuple[float, float]]:
    """Outer acrylic case contour (closed polygon vertices, in layout mm)."""
    c = outer_chamfer
    if side == "L":
        seam = get_seam_polyline(-SEAM_HALF_GAP)
        return [
            (CASE_X_MIN + c, CASE_Y_MIN),
        ] + seam + [
            (CASE_X_MIN + c, CASE_Y_MAX),
            (CASE_X_MIN, CASE_Y_MAX - c),
            (CASE_X_MIN, CASE_Y_MIN + c),
        ]
    else:
        seam = get_seam_polyline(+SEAM_HALF_GAP)
        return seam + [
            (CASE_X_MAX - c, CASE_Y_MAX),
            (CASE_X_MAX, CASE_Y_MAX - c),
            (CASE_X_MAX, CASE_Y_MIN + c),
            (CASE_X_MAX - c, CASE_Y_MIN),
        ]


def get_pcb_outline(side: str) -> List[Tuple[float, float]]:
    """PCB outline sitting inside the outer acrylic frame."""
    inset_outer = 5.5
    pcb_y_top = CASE_Y_MIN + 0.5
    pcb_y_bot = KEY_GRID_H + 1.0

    def clamp_seam(dx: float) -> List[Tuple[float, float]]:
        pts = get_seam_polyline(dx)
        pts[0] = (pts[0][0], pcb_y_top)
        pts[-1] = (pts[-1][0], pcb_y_bot)
        return pts

    if side == "L":
        pcb_x_min = CASE_X_MIN + inset_outer
        seam = clamp_seam(-SEAM_HALF_GAP)
        return [(pcb_x_min, pcb_y_top)] + seam + [(pcb_x_min, pcb_y_bot)]
    else:
        pcb_x_max = CASE_X_MAX - inset_outer
        seam = clamp_seam(+SEAM_HALF_GAP)
        return seam + [(pcb_x_max, pcb_y_bot), (pcb_x_max, pcb_y_top)]


def get_plate_outline(side: str, outer_chamfer: float = OUTER_CHAMFER) -> List[Tuple[float, float]]:
    """1.2mm FR4 Switch Plate outline (covers 6 key rows + outer M2 clamping tabs)."""
    y_top = FOREHEAD_Y_BOT
    c = outer_chamfer

    def plate_seam(dx: float) -> List[Tuple[float, float]]:
        pts = get_seam_polyline(dx)
        pts[0] = (pts[0][0], y_top)
        return pts

    if side == "L":
        seam = plate_seam(-SEAM_HALF_GAP)
        return [(CASE_X_MIN, y_top)] + seam + [
            (CASE_X_MIN + c, CASE_Y_MAX),
            (CASE_X_MIN, CASE_Y_MAX - c),
        ]
    else:
        seam = plate_seam(+SEAM_HALF_GAP)
        return seam + [
            (CASE_X_MAX - c, CASE_Y_MAX),
            (CASE_X_MAX, CASE_Y_MAX - c),
            (CASE_X_MAX, y_top),
        ]


# ==============================================================================
# Shared Switch & 2U Plate-Mount Stabilizer Cutout Primitives (Pure Geometry)
# ==============================================================================
def switch_rect_pts(cx: float, cy: float, size: float = SWITCH_CUTOUT, corner_relief: float = 0.35) -> List[Tuple[float, float]]:
    """14.00 x 14.00 mm Choc V2 switch cutout with optional 0.35mm CNC dogbone reliefs."""
    h = size / 2.0
    if corner_relief <= 0.0:
        return [
            (cx - h, cy - h),
            (cx + h, cy - h),
            (cx + h, cy + h),
            (cx - h, cy + h),
        ]
    r = corner_relief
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
    """Unified closed polygon for a 1.2mm FR4 plate cutout of a 2U MX plate-mount stabilizer (south wire)."""
    sw = SWITCH_CUTOUT / 2.0
    sx_in = STAB_2U_OFFSET_X - STAB_HOUSING_W / 2.0
    sx_out = STAB_2U_OFFSET_X + STAB_HOUSING_W / 2.0
    y_st_n = -STAB_TOP_EXT
    y_st_s = +STAB_BOT_EXT
    y_wire_n = +4.20
    y_wire_s = +7.00

    pts = [
        (cx - sx_out, cy + y_st_n),
        (cx - sx_in,  cy + y_st_n),
        (cx - sx_in,  cy + y_wire_n),
        (cx - sw,     cy + y_wire_n),
        (cx - sw,     cy - sw),
        (cx + sw,     cy - sw),
        (cx + sw,     cy + y_wire_n),
        (cx + sx_in,  cy + y_wire_n),
        (cx + sx_in,  cy + y_st_n),
        (cx + sx_out, cy + y_st_n),
        (cx + sx_out, cy + y_st_s),
        (cx + sx_in,  cy + y_st_s),
        (cx + sx_in,  cy + y_wire_s),
        (cx - sx_in,  cy + y_wire_s),
        (cx - sx_in,  cy + y_st_s),
        (cx - sx_out, cy + y_st_s),
    ]
    return [pts]


def export_summary_dict() -> dict:
    keys = build_keys()
    mods = build_forehead_modules()
    holes = build_mounting_holes()
    mags = build_magnets()
    return {
        "spec": {
            "name": "Split75-ChocV2",
            "pitch_mm": U,
            "total_width_u": TOTAL_WIDTH_U,
            "merged_case_width_mm": round(CASE_X_MAX - CASE_X_MIN, 3),
            "merged_case_depth_mm": round(CASE_Y_MAX - CASE_Y_MIN, 3),
            "forehead_depth_mm": FOREHEAD_H,
            "seam_half_gap_mm": SEAM_HALF_GAP,
            "switch_cutout_mm": SWITCH_CUTOUT,
            "left_key_count": sum(1 for k in keys if k.side == "L"),
            "right_key_count": sum(1 for k in keys if k.side == "R"),
            "total_key_count": len(keys),
            "stabilized_keys": [k.label for k in keys if k.stab],
        },
        "keys": [
            {
                **asdict(k),
                "cx_mm": round(k.cx, 4),
                "cy_mm": round(k.cy, 4),
                "cy_dxf_mm": round(-k.cy, 4),
            }
            for k in keys
        ],
        "modules": [asdict(m) for m in mods],
        "mounting_holes": [asdict(h) for h in holes],
        "magnets": [asdict(mg) for mg in mags],
    }
