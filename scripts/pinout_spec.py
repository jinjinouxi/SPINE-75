"""
Single Source of Truth for Split75-ChocV2 (FORGE-75) Electrical Pinout & Netlist.
Shared verbatim by KiCad 10 schematic/PCB generator (Step 3) and ZMK firmware (Step 4).

MCU: SuperMini nRF52840 (nice!nano v2 compatible) × 2
  - Left Half  = Central (USB-C + BLE 5-channel host + 1.3" SH1106 OLED + Mouse Scroll Wheel + 37 keys)
  - Right Half = Peripheral (BLE split slave + EC11 Rotary Encoder + 49 keys)
Both halves use 19 / 21 GPIOs (18 edge pins + 1 mid-board pin P1.01), leaving P1.02 & P1.07 spare!
"""

# Physical pad number mapping on SuperMini_nRF52840 footprint (1..29)
# Left edge top->bottom (USB-C at top):
#   1: P0.06 (TX/D1)   2: P0.08 (RX/D0)   3: GND   4: GND
#   5: P0.17 (D2/SDA)  6: P0.20 (D3/SCL)  7: P0.22 (D4)  8: P0.24 (D5)
#   9: P1.00 (D6)     10: P0.11 (D7)     11: P1.04 (D8) 12: P1.06 (D9)
# Right edge bottom->top (counter-clockwise DIP numbering):
#  13: P0.09 (D10/NFC1) 14: P0.10 (D16/NFC2) 15: P1.11 (D14) 16: P1.13 (D15)
#  17: P1.15 (D18/A0)   18: P0.02 (D19/A1)   19: P0.29 (D20/A2) 20: P0.31 (D21/A3)
#  21: VCC (3.3V)       22: RST              23: GND          24: RAW (VBUS 5V)
# Extra SuperMini mid-board pads & battery pads:
#  25: P1.01  26: P1.02  27: P1.07  28: B+ (LiPo/Charger 3.7-4.2V)  29: B- (GND)

SUPERMINI_PADS = {
    "P0.06": 1,  "P0.08": 2,  "GND1": 3,  "GND2": 4,
    "P0.17": 5,  "P0.20": 6,  "P0.22": 7, "P0.24": 8,
    "P1.00": 9,  "P0.11": 10, "P1.04": 11, "P1.06": 12,
    "P0.09": 13, "P0.10": 14, "P1.11": 15, "P1.13": 16,
    "P1.15": 17, "P0.02": 18, "P0.29": 19, "P0.31": 20,
    "VCC":   21, "RST":   22, "GND3":  23, "RAW":   24,
    "P1.01": 25, "P1.02": 26, "P1.07": 27, "B+":    28, "B-": 29,
}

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

# Encoder push-switch matrix assignments (use spare slots in Row 5!)
# Left Row 5 has 5 keys (COL0..COL4) -> Mouse middle-click uses (ROW5, COL5)!
LEFT_ENC_SW_RC = (5, 5)
# Right Row 5 has 7 keys (COL0..COL6) -> EC11 push-switch uses (ROW5, COL8)!
RIGHT_ENC_SW_RC = (5, 8)
