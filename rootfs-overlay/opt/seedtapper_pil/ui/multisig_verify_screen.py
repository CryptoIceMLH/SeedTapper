"""
Multisig Verification Screen - Shows scanned seed + wallet descriptor for review.
Step 2 of multisig flow: seed already scanned, descriptor scanned (or pending).
"""

from .app import Screen
from .widgets import Label, Button, Color, get_font
from config import COLOR_PRIMARY, COLOR_TEXT, DISPLAY_WIDTH, DISPLAY_HEIGHT
from PIL import Image, ImageDraw


class MultisigVerifyScreen(Screen):
    """Verify seed + descriptor before proceeding to engrave options."""

    def __init__(self):
        super().__init__()
        self.seed_result = None
        self.descriptor_result = None  # URResult from qr_scanner
        self.fingerprint = None
        self._create_ui()

    def set_seed_data(self, seed_result):
        """Set seed data from QR scanner."""
        self.seed_result = seed_result
        # Derive fingerprint
        if seed_result and seed_result.is_valid:
            try:
                from qr.fingerprint import get_fingerprint
                self.fingerprint = get_fingerprint(seed_result.words)
            except Exception:
                self.fingerprint = None
        self._update_display()

    def set_descriptor_data(self, ur_result):
        """Set descriptor data from UR scanner."""
        self.descriptor_result = ur_result
        self._update_display()

    def _create_ui(self):
        # Title
        self.widgets.append(Label(
            x=0, y=10, width=DISPLAY_WIDTH, height=50,
            text="Multisig Verification",
            color=Color(COLOR_PRIMARY),
            font_size=44, halign="center", bold=True
        ))

        # Seed info section
        self.seed_label = Label(
            x=40, y=70, width=DISPLAY_WIDTH - 80, height=35,
            text="Seed: not scanned",
            color=Color("#AAAAAA"),
            font_size=28, halign="left"
        )
        self.widgets.append(self.seed_label)

        # Fingerprint
        self.fp_label = Label(
            x=40, y=105, width=DISPLAY_WIDTH - 80, height=30,
            text="",
            color=Color("#FFD700"),
            font_size=26, halign="left"
        )
        self.widgets.append(self.fp_label)

        # Seed words preview (first 4 + last word)
        self.words_preview_label = Label(
            x=40, y=138, width=DISPLAY_WIDTH - 80, height=28,
            text="",
            color=Color("#888888"),
            font_size=22, halign="left"
        )
        self.widgets.append(self.words_preview_label)

        # Separator
        self.widgets.append(Label(
            x=40, y=175, width=DISPLAY_WIDTH - 80, height=2,
            text="", color=Color("#333333")
        ))

        # Descriptor info section
        self.desc_status_label = Label(
            x=40, y=190, width=DISPLAY_WIDTH - 80, height=35,
            text="Descriptor: not scanned",
            color=Color("#AAAAAA"),
            font_size=28, halign="left"
        )
        self.widgets.append(self.desc_status_label)

        # Descriptor preview (first 100 chars)
        self.desc_preview_label = Label(
            x=40, y=230, width=DISPLAY_WIDTH - 80, height=80,
            text="",
            color=Color("#00CCFF"),
            font_size=24, halign="left"
        )
        self.widgets.append(self.desc_preview_label)

        # Descriptor type
        self.desc_type_label = Label(
            x=40, y=315, width=DISPLAY_WIDTH - 80, height=30,
            text="",
            color=Color("#888888"),
            font_size=24, halign="left"
        )
        self.widgets.append(self.desc_type_label)

        # Big centered action buttons
        big_btn_w = 700
        big_btn_x = (DISPLAY_WIDTH - big_btn_w) // 2

        # Scan Descriptor button (visible when seed scanned but no descriptor)
        self.scan_desc_btn = Button(
            x=big_btn_x, y=380, width=big_btn_w, height=100,
            text="Scan Descriptor QR >>",
            bg_color=Color("#2196F3"),
            font_size=38, corner_radius=12,
            on_press=lambda: self._go_scan_descriptor()
        )
        self.widgets.append(self.scan_desc_btn)

        # Continue button (visible when both scanned, same position)
        self.continue_btn = Button(
            x=big_btn_x, y=380, width=big_btn_w, height=100,
            text="Continue >>",
            bg_color=Color("#28a745"),
            font_size=38, corner_radius=12,
            on_press=lambda: self._proceed()
        )
        self.continue_btn.visible = False
        self.widgets.append(self.continue_btn)

        # Status / instruction
        self.status_label = Label(
            x=0, y=570, width=DISPLAY_WIDTH, height=30,
            text="Scan seed QR first, then wallet descriptor",
            color=Color("#888888"),
            font_size=22, halign="center"
        )
        self.widgets.append(self.status_label)

        # Bottom buttons
        btn_y = DISPLAY_HEIGHT - 65

        self.widgets.append(Button(
            x=30, y=btn_y, width=150, height=55,
            text="< Back",
            bg_color=Color("#808080"),
            font_size=28, corner_radius=8,
            on_press=lambda: self.goto_screen('mode_select')
        ))

    def _update_display(self):
        """Update all labels based on current data."""
        # Seed section
        if self.seed_result and self.seed_result.is_valid:
            from qr.seedqr import SeedQRType
            format_names = {
                SeedQRType.STANDARD: "Standard",
                SeedQRType.COMPACT: "Compact",
                SeedQRType.MNEMONIC: "Mnemonic"
            }
            fmt = format_names.get(self.seed_result.format, "Unknown")
            self.seed_label.text = f"Seed: {self.seed_result.word_count}-word {fmt} SeedQR"
            self.seed_label.color = Color("#00FF00")

            if self.fingerprint:
                self.fp_label.text = f"Fingerprint: {self.fingerprint}"
            else:
                self.fp_label.text = "Fingerprint: (derivation unavailable)"

            words = self.seed_result.words
            if len(words) >= 5:
                preview = f"Words: {words[0]} {words[1]} {words[2]} {words[3]} ... {words[-1]}"
            else:
                preview = f"Words: {' '.join(words)}"
            self.words_preview_label.text = preview
        else:
            self.seed_label.text = "Seed: not scanned"
            self.seed_label.color = Color("#FF4444")
            self.fp_label.text = ""
            self.words_preview_label.text = ""

        # Descriptor section
        if self.descriptor_result and self.descriptor_result.success:
            self.desc_status_label.text = "Descriptor: scanned"
            self.desc_status_label.color = Color("#00FF00")

            if self.descriptor_result.descriptor:
                desc = self.descriptor_result.descriptor
                # Show first ~100 chars
                if len(desc) > 100:
                    self.desc_preview_label.text = desc[:100] + "..."
                else:
                    self.desc_preview_label.text = desc
            else:
                self.desc_preview_label.text = f"({len(self.descriptor_result.payload_bytes or b'')} bytes)"

            UR_TYPE_NAMES = {
                'crypto-output': 'Wallet Output Descriptor',
                'crypto-account': 'Account Descriptor',
                'crypto-psbt': 'Partially Signed Transaction',
                'bytes': 'Raw Data',
            }
            friendly = UR_TYPE_NAMES.get(self.descriptor_result.ur_type,
                                          self.descriptor_result.ur_type)
            self.desc_type_label.text = f"Type: {friendly}"
        else:
            self.desc_status_label.text = "Descriptor: not scanned"
            self.desc_status_label.color = Color("#AAAAAA")
            self.desc_preview_label.text = ""
            self.desc_type_label.text = ""

        # Button visibility
        has_seed = self.seed_result and self.seed_result.is_valid
        has_desc = self.descriptor_result and self.descriptor_result.success

        self.scan_desc_btn.visible = has_seed and not has_desc
        self.continue_btn.visible = has_seed and has_desc

        if has_seed and has_desc:
            self.status_label.text = "Seed + descriptor verified — continue to engrave options"
            self.status_label.color = Color("#00FF00")
        elif has_seed:
            self.status_label.text = "Seed verified — now scan wallet descriptor QR"
            self.status_label.color = Color("#FFFF00")
        else:
            self.status_label.text = "Scan seed QR first, then wallet descriptor"
            self.status_label.color = Color("#888888")

    def on_enter(self):
        self._update_display()

    def _go_scan_descriptor(self):
        """Go to QR scanner in descriptor mode."""
        if self.manager:
            scanner = self.manager.screens.get('qr_scanner')
            if scanner:
                scanner.set_scan_mode('descriptor')
            self.goto_screen('qr_scanner')

    def _proceed(self):
        """Proceed to keyboard (notes) -> engrave options."""
        if not (self.seed_result and self.descriptor_result):
            return

        # Go to keyboard for notes entry
        if self.manager:
            keyboard = self.manager.screens.get('keyboard')
            if keyboard:
                keyboard.set_initial_text("")
                keyboard.set_callback(self._on_notes_complete)
            self.goto_screen('keyboard')

    def _on_notes_complete(self, notes):
        """Callback from keyboard screen."""
        if notes is None:
            # Cancelled — go back to this screen
            self.goto_screen('multisig_verify')
            return

        # Pass all data to engrave options
        if self.manager:
            engrave_options = self.manager.screens.get('engrave_options')
            if engrave_options:
                engrave_options.set_seed_data(self.seed_result)
                engrave_options.set_pipeline_extras(
                    fingerprint=self.fingerprint,
                    notes=notes
                )
                # Store descriptor for back-side layout
                if hasattr(engrave_options, 'set_descriptor_data'):
                    engrave_options.set_descriptor_data(self.descriptor_result)
            self.goto_screen('engrave_options')

    def goto_screen(self, screen_name):
        if self.manager:
            self.manager.goto(screen_name)
