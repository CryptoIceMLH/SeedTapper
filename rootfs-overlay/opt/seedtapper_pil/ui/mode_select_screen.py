"""
Mode Select Screen - Step 2b: Choose Single QR or Multisig after seed verification.
"""

from .app import Screen
from .widgets import Label, Button, Color, get_font
from config import COLOR_PRIMARY, COLOR_TEXT, DISPLAY_WIDTH, DISPLAY_HEIGHT

try:
    from qr.seedqr import SeedQRType
    HAS_SEEDQR = True
except ImportError:
    HAS_SEEDQR = False


class ModeSelectScreen(Screen):
    """After seed verification, choose Single QR or Multisig."""

    def __init__(self):
        super().__init__()
        self.seed_result = None
        self.fingerprint = None
        self._create_ui()

    def set_seed_data(self, seed_result, fingerprint=None):
        """Set seed data from seed_verify screen."""
        self.seed_result = seed_result
        self.fingerprint = fingerprint

    def _create_ui(self):
        # Title
        self.widgets.append(Label(
            x=0, y=15, width=DISPLAY_WIDTH, height=50,
            text="Engrave Mode",
            color=Color(COLOR_PRIMARY),
            font_size=48, halign="center", bold=True
        ))

        # Seed info
        self.seed_label = Label(
            x=40, y=80, width=DISPLAY_WIDTH - 80, height=30,
            text="",
            color=Color("#00CC00"),
            font_size=22, halign="center"
        )
        self.widgets.append(self.seed_label)

        # Fingerprint
        self.fp_label = Label(
            x=40, y=115, width=DISPLAY_WIDTH - 80, height=30,
            text="",
            color=Color("#FFD700"),
            font_size=22, halign="center"
        )
        self.widgets.append(self.fp_label)

        # --- Two big buttons ---
        btn_w = 700
        btn_h = 120
        btn_x = (DISPLAY_WIDTH - btn_w) // 2

        # Single QR button
        self.widgets.append(Button(
            x=btn_x, y=200, width=btn_w, height=btn_h,
            text="SINGLE QR",
            bg_color=Color(COLOR_PRIMARY),
            font_size=38, corner_radius=12,
            on_press=lambda: self._go_single()
        ))

        # Single QR subtitle
        self.widgets.append(Label(
            x=btn_x, y=325, width=btn_w, height=25,
            text="Standard seed backup",
            color=Color("#888888"),
            font_size=20, halign="center"
        ))

        # Multisig button
        self.widgets.append(Button(
            x=btn_x, y=380, width=btn_w, height=btn_h,
            text="MULTISIG",
            bg_color=Color("#2196F3"),
            font_size=38, corner_radius=12,
            on_press=lambda: self._go_multisig()
        ))

        # Multisig subtitle
        self.widgets.append(Label(
            x=btn_x, y=505, width=btn_w, height=25,
            text="Scan wallet descriptor QR for multisig setup",
            color=Color("#888888"),
            font_size=20, halign="center"
        ))

        # Bottom buttons
        btn_y = DISPLAY_HEIGHT - 65

        self.widgets.append(Button(
            x=30, y=btn_y, width=150, height=55,
            text="< Home",
            bg_color=Color("#808080"),
            font_size=28, corner_radius=8,
            on_press=lambda: self.goto_screen('home')
        ))

        self.widgets.append(Button(
            x=200, y=btn_y, width=180, height=55,
            text="Rescan",
            bg_color=Color("#606060"),
            font_size=28, corner_radius=8,
            on_press=lambda: self.goto_screen('qr_scanner')
        ))

    def on_enter(self):
        # Update seed info
        if self.seed_result and HAS_SEEDQR:
            format_names = {
                SeedQRType.STANDARD: "Standard",
                SeedQRType.COMPACT: "Compact",
                SeedQRType.MNEMONIC: "Mnemonic"
            }
            fmt = format_names.get(self.seed_result.format, "Unknown")
            wc = self.seed_result.word_count
            self.seed_label.text = f"{wc}-word {fmt} SeedQR verified"
        elif self.seed_result:
            self.seed_label.text = f"{self.seed_result.word_count}-word seed verified"
        else:
            self.seed_label.text = ""

        if self.fingerprint:
            self.fp_label.text = f"Fingerprint: {self.fingerprint}"
        else:
            self.fp_label.text = ""

    def _go_single(self):
        """Single QR path: notes → engrave options."""
        if not (self.seed_result and self.seed_result.is_valid):
            return
        keyboard = self.manager.screens.get('keyboard')
        if keyboard:
            keyboard.set_initial_text("")
            keyboard.set_callback(self._on_notes_complete)
            self.goto_screen('keyboard')
        else:
            self._on_notes_complete("")

    def _on_notes_complete(self, notes):
        """Callback from keyboard screen."""
        if notes is None:
            self.goto_screen('mode_select')
            return
        engrave_options = self.manager.screens.get('engrave_options')
        if engrave_options:
            engrave_options.set_seed_data(self.seed_result)
            engrave_options.set_pipeline_extras(
                fingerprint=self.fingerprint,
                notes=notes
            )
        self.goto_screen('engrave_options')

    def _go_multisig(self):
        """Multisig path: multisig_verify → scan descriptor → notes → engrave."""
        if not (self.seed_result and self.seed_result.is_valid):
            return
        multisig = self.manager.screens.get('multisig_verify')
        if multisig:
            multisig.set_seed_data(self.seed_result)
        self.goto_screen('multisig_verify')

    def goto_screen(self, screen_name: str):
        if self.manager:
            self.manager.goto(screen_name)
