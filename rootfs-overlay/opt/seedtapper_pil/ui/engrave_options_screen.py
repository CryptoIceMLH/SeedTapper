"""
Engrave Options Screen - Step 3: Choose FRONT (QR) or BACK (Metadata)
v2.0c: Clean 2-button layout inspired by v1.5, with v2.0 pipeline extras.
"""

from .app import Screen
from .widgets import Label, Button, Color, get_font
from config import (COLOR_PRIMARY, COLOR_TEXT, DISPLAY_WIDTH, DISPLAY_HEIGHT,
                    QR_EDGE_MARGIN_MM, MATERIALS)
from layout import calculate_layout
from PIL import Image, ImageDraw

try:
    from qr.seedqr import SeedQRType
    HAS_SEEDQR = True
except ImportError:
    HAS_SEEDQR = False


class EngraveOptionsScreen(Screen):
    """Step 3: Choose FRONT (QR Code) or BACK (Metadata) engrave."""

    def __init__(self):
        super().__init__()
        self.seed_result = None
        self.engrave_mode = None
        self.qr_grid_size = 25
        # v2.0 pipeline data
        self.fingerprint = None
        self.notes = None
        self.include_words = True
        self.descriptor_result = None
        self._create_ui()

    def set_seed_data(self, seed_result):
        self.seed_result = seed_result
        self._detect_grid_size()

    def set_pipeline_extras(self, fingerprint=None, notes=None):
        """Set v2.0 pipeline data from keyboard/fingerprint screens."""
        self.fingerprint = fingerprint
        self.notes = notes

    def set_descriptor_data(self, ur_result):
        """Set wallet descriptor data for multisig mode."""
        self.descriptor_result = ur_result

    def _detect_grid_size(self):
        """Determine QR grid size from format + word count"""
        if not self.seed_result:
            self.qr_grid_size = 25
            return
        wc = self.seed_result.word_count
        if HAS_SEEDQR and hasattr(self.seed_result, 'format'):
            if self.seed_result.format == SeedQRType.COMPACT:
                self.qr_grid_size = 21 if wc <= 12 else 25
            else:
                self.qr_grid_size = 25 if wc <= 12 else 29
        else:
            self.qr_grid_size = 25 if wc <= 12 else 29

    def _get_plate_size(self):
        if self.manager:
            settings_screen = self.manager.screens.get('settings')
            if settings_screen:
                return settings_screen.plate_size_mm
        from config import PLATE_SIZE_MM
        return PLATE_SIZE_MM

    def _get_settings_summary(self):
        """Build a string showing current laser/plate settings"""
        if self.manager:
            settings_screen = self.manager.screens.get('settings')
            if settings_screen:
                s = settings_screen.get_settings()
                mat_name = MATERIALS.get(s['material'], {}).get('name', 'Custom')
                plate = s['plate_size_mm']
                plate_str = f"{int(plate)}mm" if plate == int(plate) else f"{plate}mm"
                return (
                    f"Material: {mat_name}  |  Power: {s['power']}%  |  "
                    f"Speed: {s['speed']}mm/s  |  Plate: {plate_str}"
                )
        return "Settings: default"

    def _get_qr_format_name(self):
        """Get human-readable QR format name."""
        if self.seed_result and HAS_SEEDQR and hasattr(self.seed_result, 'format'):
            names = {
                SeedQRType.STANDARD: "StandardSeedQR",
                SeedQRType.COMPACT: "CompactSeedQR",
                SeedQRType.MNEMONIC: "Mnemonic"
            }
            return names.get(self.seed_result.format, "SeedQR")
        return "SeedQR"

    def _create_ui(self):
        # Title
        self.widgets.append(Label(
            x=0, y=15, width=DISPLAY_WIDTH, height=50,
            text="What to Engrave?",
            color=Color(COLOR_PRIMARY),
            font_size=48, halign="center", bold=True
        ))

        # Settings summary line
        self.settings_label = Label(
            x=40, y=70, width=DISPLAY_WIDTH - 80, height=30,
            text="",
            color=Color("#AAAAAA"),
            font_size=22, halign="center"
        )
        self.widgets.append(self.settings_label)

        # Seed format info line
        self.format_label = Label(
            x=40, y=105, width=DISPLAY_WIDTH - 80, height=30,
            text="",
            color=Color("#00CC00"),
            font_size=22, halign="center"
        )
        self.widgets.append(self.format_label)

        # Fingerprint display
        self.fp_label = Label(
            x=40, y=140, width=DISPLAY_WIDTH - 80, height=25,
            text="",
            color=Color("#FFD700"),
            font_size=22, halign="center"
        )
        self.widgets.append(self.fp_label)

        # Notes display
        self.notes_label = Label(
            x=40, y=170, width=DISPLAY_WIDTH - 80, height=25,
            text="",
            color=Color("#AAAAAA"),
            font_size=20, halign="center"
        )
        self.widgets.append(self.notes_label)

        # Descriptor info (for multisig)
        self.descriptor_label = Label(
            x=40, y=195, width=DISPLAY_WIDTH - 80, height=25,
            text="",
            color=Color("#00CCFF"),
            font_size=20, halign="center"
        )
        self.widgets.append(self.descriptor_label)

        # --- Two big buttons ---
        btn_w = 700
        btn_h = 100
        btn_x = (DISPLAY_WIDTH - btn_w) // 2

        # ENGRAVE FRONT button (orange)
        self.widgets.append(Button(
            x=btn_x, y=240, width=btn_w, height=btn_h,
            text="ENGRAVE FRONT - QR Code",
            bg_color=Color(COLOR_PRIMARY),
            font_size=38, corner_radius=12,
            on_press=lambda: self._proceed('qr')
        ))

        # ENGRAVE BACK button (blue)
        self.widgets.append(Button(
            x=btn_x, y=365, width=btn_w, height=btn_h,
            text="ENGRAVE BACK - Metadata",
            bg_color=Color("#2196F3"),
            font_size=38, corner_radius=12,
            on_press=lambda: self._proceed('back')
        ))

        # --- Include Words toggle ---
        toggle_y = 490
        self.widgets.append(Label(
            x=100, y=toggle_y, width=400, height=50,
            text="Include Words on Back:",
            color=Color("#FFFFFF"),
            font_size=28, halign="right"
        ))

        self.words_toggle_btn = Button(
            x=530, y=toggle_y, width=180, height=50,
            text="YES",
            bg_color=Color("#28a745"),
            font_size=32, corner_radius=8,
            on_press=lambda: self._toggle_words()
        )
        self.widgets.append(self.words_toggle_btn)

        # Back-content hint
        self.layout_desc = Label(
            x=40, y=545, width=DISPLAY_WIDTH - 80, height=25,
            text="Back includes: fingerprint, notes, QR format info, seed words",
            color=Color("#888888"),
            font_size=18, halign="center"
        )
        self.widgets.append(self.layout_desc)

        # Bottom buttons
        btn_y = DISPLAY_HEIGHT - 65

        self.widgets.append(Button(
            x=30, y=btn_y, width=150, height=55,
            text="< Back",
            bg_color=Color("#808080"),
            font_size=28, corner_radius=8,
            on_press=lambda: self.goto_screen('mode_select')
        ))

        self.widgets.append(Button(
            x=DISPLAY_WIDTH - 230, y=btn_y, width=200, height=55,
            text="Settings",
            bg_color=Color("#555555"),
            font_size=28, corner_radius=8,
            on_press=lambda: self.goto_screen('settings')
        ))

    def _toggle_words(self):
        """Toggle include_words on/off."""
        self.include_words = not self.include_words
        if self.include_words:
            self.words_toggle_btn.text = "YES"
            self.words_toggle_btn.bg_color = Color("#28a745")
        else:
            self.words_toggle_btn.text = "NO"
            self.words_toggle_btn.bg_color = Color("#808080")
        self._update_layout_desc()

    def _update_layout_desc(self):
        """Update layout description based on toggle state."""
        parts = ["fingerprint", "notes", "QR format info"]
        if self.include_words:
            parts.append("seed words")
        self.layout_desc.text = "Back includes: " + ", ".join(parts)

    def on_enter(self):
        # Update settings summary
        self.settings_label.text = self._get_settings_summary()

        # Update seed/format info
        if self.seed_result and HAS_SEEDQR:
            format_names = {
                SeedQRType.STANDARD: "Standard",
                SeedQRType.COMPACT: "Compact",
                SeedQRType.MNEMONIC: "Mnemonic"
            }
            fmt = format_names.get(self.seed_result.format, "Unknown")
            wc = self.seed_result.word_count
            modules = f"{self.qr_grid_size}x{self.qr_grid_size}"
            self.format_label.text = (
                f"{fmt} SeedQR  |  {wc} words  |  {modules} modules"
            )
        else:
            self.format_label.text = ""

        # Show fingerprint if available
        if self.fingerprint:
            self.fp_label.text = f"Wallet Fingerprint: {self.fingerprint}"
        else:
            self.fp_label.text = ""

        # Show notes if set
        if self.notes:
            display_notes = self.notes if len(self.notes) <= 60 else self.notes[:57] + "..."
            self.notes_label.text = f"Notes: {display_notes}"
        else:
            self.notes_label.text = ""

        # Show descriptor info if multisig
        if self.descriptor_result and self.descriptor_result.success:
            UR_TYPE_NAMES = {
                'crypto-output': 'Wallet Output Descriptor',
                'crypto-account': 'Account Descriptor',
                'crypto-psbt': 'Partially Signed Transaction',
                'bytes': 'Raw Data',
            }
            friendly = UR_TYPE_NAMES.get(self.descriptor_result.ur_type,
                                          self.descriptor_result.ur_type)
            self.descriptor_label.text = f"Descriptor: {friendly} (scanned)"
        else:
            self.descriptor_label.text = ""

        # Update layout description
        self._update_layout_desc()

    def _proceed(self, mode):
        self.engrave_mode = mode
        preflight = self.manager.screens.get('preflight')
        if preflight:
            preflight.set_engrave_data(self.seed_result, mode)
            # Pass v2.0 pipeline data
            if hasattr(preflight, 'set_pipeline_extras'):
                preflight.set_pipeline_extras(
                    fingerprint=self.fingerprint,
                    notes=self.notes,
                    qr_format=self._get_qr_format_name(),
                    qr_grid_size=self.qr_grid_size,
                    include_words=self.include_words,
                    descriptor_result=self.descriptor_result
                )
        self.goto_screen('preflight')

    def goto_screen(self, screen_name: str):
        if self.manager:
            self.manager.goto(screen_name)
