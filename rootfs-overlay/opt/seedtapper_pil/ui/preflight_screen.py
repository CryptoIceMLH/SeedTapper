"""
Pre-Flight Checklist Screen - Step 4: Safety checks before engraving
All checkboxes must be tapped before Continue is enabled.
v2.0: Uses generate_back_side_image() for back side bitmap in "both" mode.
"""

from .app import Screen
from .widgets import Label, Button, Checkbox, Color, get_font
from config import (COLOR_PRIMARY, COLOR_TEXT, DISPLAY_WIDTH, DISPLAY_HEIGHT,
                    QR_EDGE_MARGIN_MM, PLATE_SIZE_MM)
from layout import calculate_layout


class PreflightScreen(Screen):
    """Step 4: Safety checklist"""

    def __init__(self):
        super().__init__()
        self.seed_result = None
        self.engrave_mode = None
        self.checkboxes = []
        # v2.0 pipeline data
        self.fingerprint = None
        self.notes = None
        self.qr_format = None
        self.qr_grid_size = 25
        self.include_words = True
        self.descriptor_result = None
        self._create_ui()

    def set_engrave_data(self, seed_result, engrave_mode):
        self.seed_result = seed_result
        self.engrave_mode = engrave_mode

    def set_pipeline_extras(self, fingerprint=None, notes=None,
                            qr_format=None, qr_grid_size=25,
                            include_words=True, descriptor_result=None):
        """Set v2.0 pipeline data from engrave_options."""
        self.fingerprint = fingerprint
        self.notes = notes
        self.qr_format = qr_format
        self.qr_grid_size = qr_grid_size
        self.include_words = include_words
        self.descriptor_result = descriptor_result

    def _get_plate_size(self):
        if self.manager:
            settings_screen = self.manager.screens.get('settings')
            if settings_screen:
                return settings_screen.plate_size_mm
        return PLATE_SIZE_MM

    def _get_qr_grid_size(self):
        """Determine QR grid size from seed format + word count"""
        if self.qr_grid_size:
            return self.qr_grid_size
        if not self.seed_result:
            return 25
        wc = self.seed_result.word_count
        try:
            from qr.seedqr import SeedQRType
            if self.seed_result.format == SeedQRType.COMPACT:
                return 21 if wc <= 12 else 25
            else:
                return 25 if wc <= 12 else 29
        except ImportError:
            return 25 if wc <= 12 else 29

    def _create_ui(self):
        # Title
        self.widgets.append(Label(
            x=0, y=20, width=DISPLAY_WIDTH, height=50,
            text="Pre-Flight Checklist",
            color=Color(COLOR_PRIMARY),
            font_size=48, halign="center", bold=True
        ))

        self.widgets.append(Label(
            x=0, y=75, width=DISPLAY_WIDTH, height=30,
            text="Confirm all items before proceeding",
            color=Color("#AAAAAA"),
            font_size=24, halign="center"
        ))

        # Layout info label (shows what will happen)
        self.layout_label = Label(
            x=0, y=110, width=DISPLAY_WIDTH, height=25,
            text="",
            color=Color("#00CC00"),
            font_size=20, halign="center"
        )
        self.widgets.append(self.layout_label)

        # Checkboxes - BIG tappable rows across the screen
        cb_x = 60
        cb_w = DISPLAY_WIDTH - 120
        cb_h = 85
        cb_start_y = 145
        cb_gap = 10

        checks = [
            "Laser connected and powered on",
            "Material loaded and positioned",
            "Safety glasses ON",
            "Work area clear of obstructions",
        ]

        self.checkboxes = []
        for i, text in enumerate(checks):
            cb = Checkbox(
                x=cb_x, y=cb_start_y + i * (cb_h + cb_gap),
                width=cb_w, height=cb_h,
                text=text, font_size=34, box_size=55,
                on_change=lambda val: self._update_continue_btn()
            )
            self.checkboxes.append(cb)
            self.widgets.append(cb)

        # Continue button (disabled until all checked) - big and centered
        self.continue_btn = Button(
            x=(DISPLAY_WIDTH - 500) // 2, y=545,
            width=500, height=65,
            text="CONTINUE >>",
            bg_color=Color(COLOR_PRIMARY),
            font_size=36, corner_radius=12,
            on_press=lambda: self._on_continue()
        )
        self.continue_btn.disabled = True
        self.widgets.append(self.continue_btn)

        # Status label
        self.status_label = Label(
            x=0, y=618, width=DISPLAY_WIDTH, height=25,
            text="Check all items to continue",
            color=Color("#FF4444"),
            font_size=22, halign="center"
        )
        self.widgets.append(self.status_label)

        # Back button
        self.widgets.append(Button(
            x=30, y=DISPLAY_HEIGHT - 65, width=150, height=50,
            text="< Back",
            bg_color=Color("#808080"),
            font_size=28, corner_radius=8,
            on_press=lambda: self.goto_screen('engrave_options')
        ))

    def on_enter(self):
        # Reset checkboxes each time we enter
        for cb in self.checkboxes:
            cb.checked = False
        self.continue_btn.disabled = True
        self.status_label.text = "Check all items to continue"
        self.status_label.color = Color("#FF4444")

        # Show layout info
        self._update_layout_label()

    def _update_layout_label(self):
        """Show what will be engraved and how"""
        if not self.seed_result or not self.engrave_mode:
            self.layout_label.text = ""
            return

        plate_mm = self._get_plate_size()
        qr_grid = self._get_qr_grid_size()
        wc = self.seed_result.word_count

        if self.engrave_mode == 'qr':
            qr_mm = plate_mm - 2 * QR_EDGE_MARGIN_MM
            self.layout_label.text = (
                f"QR Code: {qr_grid}x{qr_grid} at {qr_mm:.0f}mm on {int(plate_mm)}mm plate"
            )
        elif self.engrave_mode == 'words':
            self.layout_label.text = (
                f"Word List: {wc} words on {int(plate_mm)}mm plate"
            )
        elif self.engrave_mode == 'both':
            layout = calculate_layout(plate_mm, qr_grid, wc, 'both')
            self.layout_label.text = (
                f"Front: QR {qr_grid}x{qr_grid}  |  Back: Metadata  |  "
                f"{int(plate_mm)}mm plate (flip between sides)"
            )
        elif self.engrave_mode == 'back':
            self.layout_label.text = f"Back: Metadata on {int(plate_mm)}mm plate"

    def _update_continue_btn(self):
        all_checked = all(cb.checked for cb in self.checkboxes)
        self.continue_btn.disabled = not all_checked
        if all_checked:
            self.status_label.text = "All checks passed - ready to proceed"
            self.status_label.color = Color("#00FF00")
        else:
            self.status_label.text = "Check all items to continue"
            self.status_label.color = Color("#FF4444")

    def _on_continue(self):
        if not all(cb.checked for cb in self.checkboxes):
            return
        self._setup_and_navigate()

    def _setup_and_navigate(self):
        """Build QR/word data in correct format and navigate to preview"""
        if self.engrave_mode == 'qr':
            self._setup_qr_preview()
        elif self.engrave_mode == 'words':
            self._setup_word_preview()
        elif self.engrave_mode == 'both':
            self._setup_both_preview()
        elif self.engrave_mode == 'back':
            self._setup_back_preview()

    def _build_qr_grid(self):
        """Build a QRGrid from seed data in the correct format. Returns (grid, qr_size) or (None, 0)."""
        try:
            from qr.seedqr import encode_for_format
            from qr.grid import QRGrid
            import qrcode

            data, qr_size = encode_for_format(
                self.seed_result.words, self.seed_result.format
            )

            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=1, border=0
            )
            qr.add_data(data)
            qr.make(fit=True)
            matrix = qr.get_matrix()

            grid = QRGrid(size=qr_size)
            for i, row in enumerate(matrix):
                for j, cell in enumerate(row):
                    if i < qr_size and j < qr_size:
                        grid.set_square(i, j, 1 if cell else 0)

            return grid, qr_size
        except Exception as e:
            self.status_label.text = f"Error: {str(e)[:60]}"
            self.status_label.color = Color("#FF0000")
            return None, 0

    def _build_back_side_image(self):
        """Build v2.0 back side bitmap using layout.py."""
        try:
            plate_mm = self._get_plate_size()
            qr_format = self.qr_format or "SeedQR"
            qr_grid = self._get_qr_grid_size()
            wc = self.seed_result.word_count
            words = self.seed_result.words if self.include_words else None

            # Multisig: use generate_multisig_back_image with descriptor QR
            if self.descriptor_result and self.descriptor_result.success:
                from layout import generate_multisig_back_image
                desc_qr_img = self._generate_descriptor_qr()
                return generate_multisig_back_image(
                    plate_mm=plate_mm,
                    fingerprint=self.fingerprint or "unknown",
                    notes=self.notes or "",
                    qr_format=qr_format,
                    qr_grid_size=qr_grid,
                    word_count=wc,
                    words=words,
                    include_words=self.include_words,
                    descriptor_qr_image=desc_qr_img
                )

            # Single seed: standard back side
            from layout import generate_back_side_image
            return generate_back_side_image(
                plate_mm=plate_mm,
                fingerprint=self.fingerprint or "unknown",
                notes=self.notes or "",
                qr_format=qr_format,
                qr_grid_size=qr_grid,
                word_count=wc,
                words=words,
                include_words=self.include_words
            )
        except Exception as e:
            self.status_label.text = f"Back side error: {str(e)[:60]}"
            self.status_label.color = Color("#FF0000")
            # Fallback to legacy word layout
            return self._build_word_image()

    def _generate_descriptor_qr(self):
        """Generate QR code image from wallet descriptor data."""
        try:
            import qrcode

            # Priority 1: Original UR text (preserves exact scanned format)
            qr_data = None
            if hasattr(self.descriptor_result, 'original_ur_text') and self.descriptor_result.original_ur_text:
                qr_data = self.descriptor_result.original_ur_text

            # Priority 2: Text descriptor if available
            elif self.descriptor_result.descriptor:
                qr_data = self.descriptor_result.descriptor

            # Priority 3: Raw payload bytes as base64
            elif self.descriptor_result.payload_bytes:
                import base64
                qr_data = base64.b64encode(self.descriptor_result.payload_bytes).decode('ascii')

            if not qr_data:
                return None

            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=1, border=0
            )
            qr.add_data(qr_data)
            qr.make(fit=True)
            return qr.make_image(fill_color="black", back_color="white").convert('L')
        except Exception:
            return None

    def _build_word_image(self):
        """Build word bitmap from seed words (legacy fallback). Returns PIL Image or None."""
        try:
            from .word_preview_screen import render_word_layout
            return render_word_layout(self.seed_result.words, size_px=200)
        except Exception as e:
            self.status_label.text = f"Error: {str(e)[:60]}"
            self.status_label.color = Color("#FF0000")
            return None

    def _setup_qr_preview(self):
        """Build format-correct QR and go to preview"""
        grid, qr_size = self._build_qr_grid()
        if not grid:
            return

        preview = self.manager.screens.get('preview')
        if preview:
            preview.set_qr_data(grid)
            preview.set_pipeline_data(self.seed_result, self.engrave_mode)
        self.goto_screen('preview')

    def _setup_word_preview(self):
        """Build word bitmap and go to word preview"""
        word_preview = self.manager.screens.get('word_preview')
        if word_preview:
            word_preview.set_words(self.seed_result.words)
            word_preview.set_pipeline_data(self.seed_result, self.engrave_mode)
        self.goto_screen('word_preview')

    def _setup_both_preview(self):
        """Build QR for front, back side image, and go to preview."""
        grid, qr_size = self._build_qr_grid()
        if not grid:
            return

        # v2.0: generate back side image with fingerprint + notes + QR meta + optional words
        back_image = self._build_back_side_image()

        plate_mm = self._get_plate_size()
        qr_grid_size = self._get_qr_grid_size()
        wc = self.seed_result.word_count
        layout = calculate_layout(plate_mm, qr_grid_size, wc, 'both')

        preview = self.manager.screens.get('preview')
        if preview:
            preview.set_qr_data(grid)
            preview.set_pipeline_data(self.seed_result, self.engrave_mode)
            preview.set_both_data(grid, back_image, layout)
        self.goto_screen('preview')

    def _setup_back_preview(self):
        """Build v2.0 metadata back-side image and go to word_preview."""
        back_image = self._build_back_side_image()
        word_preview = self.manager.screens.get('word_preview')
        if word_preview:
            if hasattr(word_preview, 'set_back_image'):
                word_preview.set_back_image(back_image)
            else:
                word_preview.set_words(self.seed_result.words)
            word_preview.set_pipeline_data(self.seed_result, self.engrave_mode)
        self.goto_screen('word_preview')

    def goto_screen(self, screen_name: str):
        if self.manager:
            self.manager.goto(screen_name)
