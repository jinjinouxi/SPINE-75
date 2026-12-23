"""Layer 0: Single Source of Truth for SPINE-75 Electrical Pinout, Netlist & MCU Footprint Geometry.

Shared verbatim by:
  - Domain 6 (PCB KiCad schematic/footprint/PCB generator)
  - Domain 7 (ZMK firmware pinout verifier & DTS generator)

MCU: SuperMini nRF52840 (nice!nano v2 compatible) x 2
  - Left Half  = Central (USB-C + BLE 5-channel host + 1.3" SH1106/CH1116 OLED + Mouse Scroll Wheel + 37 keys)
  - Right Half = Peripheral (BLE split slave + EC11 Rotary Encoder + 49 keys)
Both halves use 19 / 21 GPIOs (18 edge pins + 1 mid-board pin P1.01), leaving P1.02 & P1.07 spare!
"""

from typing import List, Tuple

# Physical pad number mapping on SuperMini_nRF52840 footprint (1..29)
SUPERMINI_PADS = {
    "P0.06": 1,  "P0.08": 2,  "GND1": 3,  "GND2": 4,
    "P0.17": 5,  "P0.20": 6,  "P0.22": 7, "P0.24": 8,
    "P1.00": 9,  "P0.11": 10, "P1.04": 11, "P1.06": 12,
    "P0.09": 13, "P0.10": 14, "P1.11": 15, "P1.13": 16,
    "P1.15": 17, "P0.02": 18, "P0.29": 19, "P0.31": 20,
    "VCC":   21, "RST":   22, "GND3":  23, "RAW":   24,
    "P1.01": 25, "P1.02": 26, "P1.07": 27, "B+":    28, "B-": 29,
}

# ==============================================================================
# Gate #1 Tunable Parameters: SuperMini_nRF52840 Physical Pad Coordinates (mm)
# Format: (pad_num_str, x_mm, y_mm, pad_dia_mm, drill_mm, shape)
# When DZQJ ProMicro nRF52840 arrives, caliper-measure pads 25..29 (P1.01/1.02/1.07
# and B+/B-), update ONLY the 5 extra-pad entries below, then run:
#   python scripts/build.py pcb
# ==============================================================================
SUPERMINI_EDGE_LEFT_PADS: List[Tuple[str, float, float, float, float, str]] = [
    (str(i + 1), -7.62, -13.97 + i * 2.54, 1.75, 1.05, "rect" if i == 0 else "circle")
    for i in range(12)
]
SUPERMINI_EDGE_RIGHT_PADS: List[Tuple[str, float, float, float, float, str]] = [
    (str(24 - i), +7.62, -13.97 + i * 2.54, 1.75, 1.05, "rect" if (24 - i) == 24 else "circle")
    for i in range(12)
]
SUPERMINI_EXTRA_PADS: List[Tuple[str, float, float, float, float, str]] = [
    # Mid-board pads (P1.01=25, P1.02=26, P1.07=27) — VERIFY WITH CALIPER AT GATE #1
    ("25", -2.54, +11.43, 1.70, 1.00, "circle"),  # P1.01
    ("26",  0.00, +11.43, 1.70, 1.00, "circle"),  # P1.02
    ("27", +2.54, +11.43, 1.70, 1.00, "circle"),  # P1.07
    # Battery pads (B+=28, B-=29) — VERIFY WITH CALIPER AT GATE #1
    ("28", +2.54, -10.16, 1.75, 1.00, "rect"),    # B+
    ("29", -2.54, -10.16, 1.75, 1.00, "circle"),  # B-
]
SUPERMINI_ALL_PADS: List[Tuple[str, float, float, float, float, str]] = (
    SUPERMINI_EDGE_LEFT_PADS + SUPERMINI_EDGE_RIGHT_PADS + SUPERMINI_EXTRA_PADS
)

# ZMK devicetree macro equivalents for nice_nano_v2
ZMK_GPIO = {
    "P0.06": "&gpio0 6",  "P0.08": "&gpio0 8",  "P0.17": "&gpio0 17", "P0.20": "&gpio0 20",
    "P0.22": "&gpio0 22", "P0.24": "&gpio0 24", "P1.00": "&gpio1 0",  "P0.11": "&gpio0 11",
    "P1.04": "&gpio1 4",  "P1.06": "&gpio1 6",  "P0.09": "&gpio0 9",  "P0.10": "&gpio0 10",
    "P1.11": "&gpio1 11", "P1.13": "&gpio1 13", "P1.15": "&gpio1 15", "P0.02": "&gpio0 2",
    "P0.29": "&gpio0 29", "P0.31": "&gpio0 31", "P1.01": "&gpio1 1",  "P1.02": "&gpio1 2",
    "P1.07": "&gpio1 7",
}

LEFT_PINOUT = {
    "ROW0": "P0.22",
    "ROW1": "P0.24",
    "ROW2": "P1.00",
    "ROW3": "P0.11",
    "ROW4": "P1.04",
    "ROW5": "P1.06",
    "COL0": "P0.31",
    "COL1": "P0.29",
    "COL2": "P0.02",
    "COL3": "P1.15",
    "COL4": "P1.13",
    "COL5": "P1.11",
    "COL6": "P0.10",
    "RGB_DIN":    "P0.06",  # High-speed SPI3 MOSI (via 330R series resistor)
    "RGB_PWR_EN": "P0.08",  # Active-High -> 2N7002 Gate -> AO3401A Gate (cuts B+ to LEDs)
    "OLED_SDA":   "P0.17",  # I2C0 SDA (4.7k pull-up to VCC)
    "OLED_SCL":   "P0.20",  # I2C0 SCL (4.7k pull-up to VCC)
    "ENC_A":      "P0.09",  # Left Mouse Scroll Encoder A (NFC1 as GPIO)
    "ENC_B":      "P1.01",  # Left Mouse Scroll Encoder B (SuperMini mid-board pad)
}

RIGHT_PINOUT = {
    "ROW0": "P0.22",
    "ROW1": "P0.24",
    "ROW2": "P1.00",
    "ROW3": "P0.11",
    "ROW4": "P1.04",
    "ROW5": "P1.06",
    "COL0": "P0.31",
    "COL1": "P0.29",
    "COL2": "P0.02",
    "COL3": "P1.15",
    "COL4": "P1.13",
    "COL5": "P1.11",
    "COL6": "P0.10",
    "COL7": "P0.09",        # NFC1 as GPIO
    "COL8": "P0.17",        # Extra column for 9-wide right matrix
    "RGB_DIN":    "P0.06",  # High-speed SPI3 MOSI (via 330R series resistor)
    "RGB_PWR_EN": "P0.08",  # Active-High -> 2N7002 Gate -> AO3401A Gate
    "ENC_A":      "P0.20",  # Right EC11 Rotary Encoder A
    "ENC_B":      "P1.01",  # Right EC11 Rotary Encoder B (SuperMini mid-board pad)
}

# Encoder push-switch matrix assignments (use spare slots in Row 5)
LEFT_ENC_SW_RC = (5, 5)
RIGHT_ENC_SW_RC = (5, 8)

# Per-key RGB chain lengths (37 Left + 49 Right = 86 pure per-key SK6812MINI-E)
LEFT_LED_COUNT = 37
RIGHT_LED_COUNT = 49
