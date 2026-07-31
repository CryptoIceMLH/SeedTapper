"""
Configuration - Display settings, colors, laser parameters, camera
"""

# Display settings
DISPLAY_WIDTH = 1280
DISPLAY_HEIGHT = 720
DISPLAY_DPI = 144

# Color scheme - Bitcoin theme
COLOR_BACKGROUND = "#000000"  # Black
COLOR_PRIMARY = "#F7931A"  # Bitcoin orange
COLOR_TEXT = "#FFFFFF"  # White
COLOR_SECONDARY = "#1A1A1A"  # Dark gray background
COLOR_GRID = "#333333"  # Dark gray for grid lines

# QR Code settings
QR_GRID_21 = 21
QR_GRID_25 = 25
QR_GRID_29 = 29
QR_SECTION_SIZE = 5  # 5x5 squares visible at a time
QR_SIZE_MM = 25  # Legacy default (used as fallback only)
QR_EDGE_MARGIN_MM = 2  # Margin from plate edge to QR edge

# Plate size presets (mm, square plates)
# QR fills the plate: qr_size = plate_size - 2 * margin
PLATE_SIZE_MM = 56  # Default plate size
PLATE_PRESETS = [41.5, 56, 66, 85, 100]

# Plate size restrictions (v2.0)
MULTISIG_WORDS_MIN_MM = 85      # Hard minimum for multisig descriptor QR + words on back
MULTISIG_WORDS_WARN_MM = 85     # Same as min (no warn tier, it's 85 or blocked)
MULTISIG_DESC_ONLY_MIN_MM = 56  # Minimum for descriptor QR only (no words) on back
SINGLE_24W_WARN_MM = 56         # Below this, warn about tight 24-word single seed layout
MIN_QR_MODULE_MM = 0.4          # Minimum QR module size for reliable scanning
MIN_TEXT_ROW_MM = 2.5           # Minimum text row height for readability

# Work area
WORK_AREA_MM = 134  # Commarker B4 110mm lens (134mm real galvo range)

# Camera settings
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480
CAMERA_SHARPNESS = 1.5
CAMERA_CONTRAST = 1.1
CAMERA_BRIGHTNESS = 0.0  # EV compensation (-2.0 to +2.0)

# Scanner defaults
SCANNER_BOX_SIZE = 500  # Detection box size in pixels (400-800 range)

# Engrave defaults
DEFAULT_PASSES = 50
DEFAULT_HATCH_MM = 0.04

# Material presets (power%, speed mm/s, frequency kHz, passes, hatch_mm)
# ComMarker B4 20W fiber laser - deep engrave settings
MATERIALS = {
    "stainless_steel": {
        "name": "Stainless Steel",
        "power": 90,
        "speed": 600,
        "freq": 20,
        "passes": 20,
        "hatch_mm": 0.04
    },
    "aluminum": {
        "name": "Aluminum",
        "power": 95,
        "speed": 500,
        "freq": 25,
        "passes": 30,
        "hatch_mm": 0.03
    },
    "brass": {
        "name": "Brass",
        "power": 95,
        "speed": 400,
        "freq": 20,
        "passes": 30,
        "hatch_mm": 0.03
    },
    "titanium": {
        "name": "Titanium",
        "power": 100,
        "speed": 400,
        "freq": 20,
        "passes": 50,
        "hatch_mm": 0.04
    },
}
