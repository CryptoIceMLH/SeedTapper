"""
Preview Screen - Shows exactly what the laser will engrave on the plate.
Dark plate background with actual QR grid / word bitmap rendered on it.
Big square hold-to-confirm button on right side.
"""

from .app import Screen
from .widgets import Label, Button, Color, get_font
from config import (COLOR_PRIMARY, COLOR_TEXT, DISPLAY_WIDTH, DISPLAY_HEIGHT,
                    QR_EDGE_MARGIN_MM, PLATE_SIZE_MM, MATERIALS)
from PIL import Image, ImageDraw
import time
import threading


class PreviewScreen(Screen):
    def __init__(self, laser=None):
        super().__init__()
        self.qr_data = None
        self.seed_result = None
        self.engrave_mode = None
        self.laser = laser
        # Both mode data
        self.word_image = None
        self.layout_info = None
        # Hold-to-confirm state
        self.hold_active = False
        self.hold_progress = 0.0
        self.hold_confirmed = False
        self.hold_duration_required = 3.0
        self.guide_light_active = False
        self.guide_light_thread = None
        self._create_ui()

    def set_qr_data(self, qr_grid):
        self.qr_data = qr_grid

    def set_pipeline_data(self, seed_result, engrave_mode):
        self.seed_result = seed_result
        self.engrave_mode = engrave_mode
        if engrave_mode != 'both':
            self.word_image = None
            self.layout_info = None

    def set_both_data(self, qr_grid, word_image, layout_info):
        self.qr_data = qr_grid
        self.word_image = word_image
        self.layout_info = layout_info

    def _create_ui(self):
        # Title
        self.title_label = Label(
            x=0, y=8, width=DISPLAY_WIDTH, height=42,
            text="Preview",
            color=Color(COLOR_PRIMARY),
            font_size=40, halign="center", bold=True
        )
        self.widgets.append(self.title_label)

        # Info line (dimensions, module size)
        self.dim_label = Label(
            x=20, y=50, width=DISPLAY_WIDTH - 40, height=25,
            text="",
            color=Color("#AAAAAA"),
            font_size=20, halign="center"
        )
        self.widgets.append(self.dim_label)

        # Settings line
        self.settings_label = Label(
            x=20, y=75, width=DISPLAY_WIDTH - 40, height=22,
            text="",
            color=Color("#777777"),
            font_size=18, halign="center"
        )
        self.widgets.append(self.settings_label)

        # Status label (for guide light feedback etc)
        self.status_label = Label(
            x=20, y=570, width=700, height=25,
            text="",
            color=Color("#00FF00"),
            font_size=20, halign="left"
        )
        self.widgets.append(self.status_label)

        # Bottom-left: Back button
        self.widgets.append(Button(
            x=20, y=DISPLAY_HEIGHT - 60, width=140, height=50,
            text="< Back",
            bg_color=Color("#808080"),
            font_size=26, corner_radius=8,
            on_press=lambda: self.goto_screen('preflight')
        ))

        # Bottom-center: Guide Light toggle button
        self.guide_btn = Button(
            x=200, y=DISPLAY_HEIGHT - 60, width=250, height=50,
            text="Guide Light",
            bg_color=Color("#FF9800"),
            font_size=28, corner_radius=8,
            on_press=lambda: self._toggle_guide_light()
        )
        self.widgets.append(self.guide_btn)

        # Hold-to-confirm button is drawn manually in render() (right side, big square)

    def on_enter(self):
        self._update_displays()
        self.hold_active = False
        self.hold_progress = 0.0
        self.hold_confirmed = False
        self.needs_continuous_rendering = True
        self._stop_guide_light()

    def on_leave(self):
        self.needs_continuous_rendering = False
        self._stop_guide_light()

    def _get_settings(self):
        if self.manager:
            settings_screen = self.manager.screens.get('settings')
            if settings_screen:
                return settings_screen.get_settings()
        return {'power': 55, 'speed': 1500, 'freq': 30,
                'passes': 1, 'hatch_mm': 0.04,
                'plate_size_mm': PLATE_SIZE_MM}

    def _update_displays(self):
        """Update title, dimensions, settings display"""
        settings = self._get_settings()
        plate_mm = settings.get('plate_size_mm', 56)
        qr_mm = plate_mm - 2 * QR_EDGE_MARGIN_MM
        plate_str = f"{int(plate_mm)}mm" if plate_mm == int(plate_mm) else f"{plate_mm}mm"

        # Title
        if self.engrave_mode == 'both' and self.layout_info:
            self.title_label.text = "Preview: Front & Back"
        elif self.engrave_mode == 'words':
            self.title_label.text = "Preview: Word List"
        else:
            self.title_label.text = "Preview: QR Code"

        # Dimensions
        if self.engrave_mode == 'both' and self.layout_info:
            layout = self.layout_info
            if self.qr_data:
                mod = layout['module_mm']
                self.dim_label.text = (
                    f"Front: {self.qr_data.size}x{self.qr_data.size} QR ({layout['qr_size_mm']:.0f}mm)  |  "
                    f"Back: Metadata ({layout['word_size_mm']:.0f}mm)  |  "
                    f"{plate_str} plate  |  Module: {mod:.2f}mm"
                )
            else:
                self.dim_label.text = f"Front & Back on {plate_str} plate"
        elif self.qr_data:
            module_mm = qr_mm / self.qr_data.size
            self.dim_label.text = (
                f"{self.qr_data.size}x{self.qr_data.size} QR at {qr_mm:.0f}mm on {plate_str} plate  |  "
                f"Module: {module_mm:.2f}mm"
            )
        else:
            self.dim_label.text = f"Plate: {plate_str}"

        # Settings summary
        mat_name = MATERIALS.get(settings.get('material', ''), {}).get('name', 'Custom')
        passes = settings.get('passes', 1)
        hatch = settings.get('hatch_mm', 0.04)
        self.settings_label.text = (
            f"{mat_name}  |  {passes}x passes  |  "
            f"{settings['power']}% @ {settings['speed']}mm/s  |  "
            f"{hatch:.3f}mm hatch"
        )

    def _toggle_guide_light(self):
        """Toggle guide light on/off"""
        if self.guide_light_active:
            self._stop_guide_light()
        else:
            self._start_guide_light()

    def _start_guide_light(self):
        """Start guide light in background thread"""
        if not self.laser:
            self.status_label.text = "Laser not connected"
            self.status_label.color = Color("#FF0000")
            return

        self.guide_light_active = True
        self.guide_btn.text = "STOP Guide"
        self.guide_btn.bg_color = Color("#F44336")
        self.status_label.text = "Guide light ON - press again to stop"
        self.status_label.color = Color("#00FF00")
        self.laser.reset_abort()

        def _run():
            settings = self._get_settings()
            # Sync work area calibration from settings to laser
            if self.laser:
                self.laser.work_area_mm = settings.get('work_area_mm', 134)
            plate = settings.get('plate_size_mm', PLATE_SIZE_MM)
            qr_size = plate - 2 * QR_EDGE_MARGIN_MM

            if self.engrave_mode == 'both' and self.layout_info:
                layout = self.layout_info
                self.laser.preview_work_area(
                    size_mm=layout['qr_size_mm'],
                    x_offset_mm=layout.get('qr_x_offset', 0),
                    y_offset_mm=layout.get('qr_y_offset', 0)
                )
            else:
                self.laser.preview_work_area(size_mm=qr_size)

            self.guide_light_active = False
            self.guide_btn.text = "Guide Light"
            self.guide_btn.bg_color = Color("#FF9800")
            self.status_label.text = "Guide light stopped"

        self.guide_light_thread = threading.Thread(target=_run, daemon=True)
        self.guide_light_thread.start()

    def _stop_guide_light(self):
        """Stop guide light"""
        if self.guide_light_active and self.laser:
            self.laser.abort()
        self.guide_light_active = False
        self.guide_btn.text = "Guide Light"
        self.guide_btn.bg_color = Color("#FF9800")

    # --- Hold-to-confirm ---
    def update_hold(self, x, y, duration):
        """Called while finger is held down"""
        # Hold button area (right side, big square)
        btn_x = 880
        btn_y = 105
        btn_w = 370
        btn_h = 470

        if btn_x <= x <= btn_x + btn_w and btn_y <= y <= btn_y + btn_h:
            self.hold_active = True
            self.hold_progress = min(1.0, duration / self.hold_duration_required)
            if self.hold_progress >= 1.0 and not self.hold_confirmed:
                self.hold_confirmed = True
                self._do_engrave()
        else:
            self.hold_active = False
            self.hold_progress = 0.0

    def handle_touch(self, x, y):
        """On release, reset hold"""
        self.hold_active = False
        self.hold_progress = 0.0
        super().handle_touch(x, y)

    def _do_engrave(self):
        """Hold confirmed - stop guide light and go to engraving"""
        self._stop_guide_light()
        if not self.manager:
            return

        engrave_screen = self.manager.screens.get('engraving')
        if not engrave_screen:
            return

        settings = self._get_settings()

        if self.engrave_mode == 'both' and self.layout_info:
            engrave_screen.set_both_engrave_data(
                self.qr_data, self.word_image, self.layout_info, settings
            )
        elif self.engrave_mode == 'qr' and self.qr_data:
            engrave_screen.set_engrave_data(self.qr_data, settings)
        elif self.engrave_mode == 'words' and self.word_image:
            engrave_screen.set_bitmap_data(self.word_image, settings)
        elif self.qr_data:
            engrave_screen.set_engrave_data(self.qr_data, settings)

        self.goto_screen('engraving')

    # --- Render ---
    def render(self, canvas: Image.Image):
        super().render(canvas)
        draw = ImageDraw.Draw(canvas)

        # Left side: plate preview (actual engrave output on dark plate)
        self._render_plate_preview(draw, canvas)

        # Right side: hold-to-confirm button
        self._render_hold_button(draw)

    def _render_plate_preview(self, draw, canvas):
        """Draw the plate with actual engrave content on dark background"""
        plate_x = 30
        plate_y = 105
        plate_max_w = 820
        plate_max_h = 470

        settings = self._get_settings()
        plate_mm = settings.get('plate_size_mm', 56)

        if self.engrave_mode == 'both' and self.layout_info:
            layout = self.layout_info
            if layout['mode'] == 'side_by_side':
                self._render_plate_side_by_side(draw, canvas, plate_x, plate_y,
                                                 plate_max_w, plate_max_h, layout, plate_mm)
            else:
                self._render_plate_front_back(draw, canvas, plate_x, plate_y,
                                               plate_max_w, plate_max_h, layout, plate_mm)
        else:
            self._render_plate_single(draw, canvas, plate_x, plate_y,
                                       plate_max_w, plate_max_h, plate_mm)

    def _render_plate_single(self, draw, canvas, px, py, max_w, max_h, plate_mm):
        """Single QR or word bitmap on a dark plate"""
        plate_px = min(max_w, max_h)
        plate_x = px + (max_w - plate_px) // 2
        plate_y = py + (max_h - plate_px) // 2

        # Dark metallic plate background
        draw.rounded_rectangle(
            [plate_x, plate_y, plate_x + plate_px, plate_y + plate_px],
            radius=6, fill=(45, 45, 50), outline=(80, 80, 85), width=2
        )

        margin_frac = QR_EDGE_MARGIN_MM / plate_mm
        margin_px = int(plate_px * margin_frac)
        engrave_px = plate_px - 2 * margin_px

        # Draw QR grid (light marks on dark plate)
        if self.qr_data and self.engrave_mode != 'words':
            sq = engrave_px // self.qr_data.size
            grid_total = sq * self.qr_data.size
            gx = plate_x + margin_px + (engrave_px - grid_total) // 2
            gy = plate_y + margin_px + (engrave_px - grid_total) // 2

            for i in range(self.qr_data.size):
                for j in range(self.qr_data.size):
                    if self.qr_data.get_square(i, j):
                        x = gx + j * sq
                        y = gy + i * sq
                        draw.rectangle([x, y, x + sq - 1, y + sq - 1],
                                       fill=(220, 220, 225))

        # Draw word bitmap
        elif self.word_image and self.engrave_mode == 'words':
            self._paste_word_on_plate(canvas, draw, plate_x + margin_px,
                                       plate_y + margin_px, engrave_px, engrave_px)

        label_font = get_font(16)
        draw.text((plate_x + 4, plate_y + plate_px + 4),
                  f"{int(plate_mm)}mm x {int(plate_mm)}mm plate",
                  fill=(100, 100, 100), font=label_font)

    def _render_plate_side_by_side(self, draw, canvas, px, py, max_w, max_h,
                                    layout, plate_mm):
        """Both side-by-side: QR left, words right, on one dark plate"""
        plate_px = min(max_w, max_h)
        plate_x = px + (max_w - plate_px) // 2
        plate_y = py + (max_h - plate_px) // 2

        draw.rounded_rectangle(
            [plate_x, plate_y, plate_x + plate_px, plate_y + plate_px],
            radius=6, fill=(45, 45, 50), outline=(80, 80, 85), width=2
        )

        margin_frac = QR_EDGE_MARGIN_MM / plate_mm
        margin_px = int(plate_px * margin_frac)
        usable_px = plate_px - 2 * margin_px

        usable_mm = plate_mm - 2 * QR_EDGE_MARGIN_MM
        qr_frac = layout['qr_size_mm'] / usable_mm
        gap_frac = 3.0 / usable_mm
        qr_w = int(usable_px * qr_frac)
        gap_w = int(usable_px * gap_frac)
        word_w = usable_px - qr_w - gap_w

        qr_x = plate_x + margin_px
        qr_y = plate_y + margin_px
        qr_h = usable_px

        if self.qr_data:
            sq = min(qr_w, qr_h) // self.qr_data.size
            grid_total = sq * self.qr_data.size
            gx = qr_x + (qr_w - grid_total) // 2
            gy = qr_y + (qr_h - grid_total) // 2

            for i in range(self.qr_data.size):
                for j in range(self.qr_data.size):
                    if self.qr_data.get_square(i, j):
                        x = gx + j * sq
                        y = gy + i * sq
                        draw.rectangle([x, y, x + sq - 1, y + sq - 1],
                                       fill=(220, 220, 225))

        # Divider
        div_x = qr_x + qr_w + gap_w // 2
        draw.line([(div_x, plate_y + margin_px + 5),
                   (div_x, plate_y + plate_px - margin_px - 5)],
                  fill=(70, 70, 75), width=1)

        word_x = qr_x + qr_w + gap_w
        word_y = plate_y + margin_px

        if self.word_image:
            self._paste_word_on_plate(canvas, draw, word_x, word_y, word_w, qr_h)

        label_font = get_font(14, bold=True)
        draw.text((qr_x + qr_w // 2 - 20, plate_y + plate_px + 4),
                  f"QR {layout['qr_size_mm']:.0f}mm",
                  fill=(247, 147, 26), font=label_font)
        draw.text((word_x + word_w // 2 - 30, plate_y + plate_px + 4),
                  f"Meta {layout['word_size_mm']:.0f}mm",
                  fill=(33, 150, 243), font=label_font)

        plate_font = get_font(14)
        draw.text((plate_x + 4, plate_y + plate_px + 22),
                  f"{int(plate_mm)}mm plate",
                  fill=(100, 100, 100), font=plate_font)

    def _render_plate_front_back(self, draw, canvas, px, py, max_w, max_h,
                                  layout, plate_mm):
        """Both front/back: two dark plates with arrow between"""
        plate_px = min((max_w - 60) // 2, max_h)
        total_w = plate_px * 2 + 50
        start_x = px + (max_w - total_w) // 2
        start_y = py + (max_h - plate_px) // 2

        margin_frac = QR_EDGE_MARGIN_MM / plate_mm
        margin_px_val = int(plate_px * margin_frac)
        engrave_px = plate_px - 2 * margin_px_val

        # Front plate (QR)
        front_x = start_x
        front_y = start_y

        draw.rounded_rectangle(
            [front_x, front_y, front_x + plate_px, front_y + plate_px],
            radius=6, fill=(45, 45, 50), outline=(247, 147, 26), width=2
        )

        if self.qr_data:
            sq = engrave_px // self.qr_data.size
            grid_total = sq * self.qr_data.size
            gx = front_x + margin_px_val + (engrave_px - grid_total) // 2
            gy = front_y + margin_px_val + (engrave_px - grid_total) // 2

            for i in range(self.qr_data.size):
                for j in range(self.qr_data.size):
                    if self.qr_data.get_square(i, j):
                        x = gx + j * sq
                        y = gy + i * sq
                        draw.rectangle([x, y, x + sq - 1, y + sq - 1],
                                       fill=(220, 220, 225))

        front_label = get_font(18, bold=True)
        draw.text((front_x + plate_px // 2 - 25, front_y + plate_px + 5),
                  "FRONT", fill=(247, 147, 26), font=front_label)

        # Arrow
        arrow_x = start_x + plate_px + 8
        arrow_y = start_y + plate_px // 2
        arrow_font = get_font(30, bold=True)
        draw.text((arrow_x, arrow_y - 25), ">>", fill=(100, 100, 100), font=arrow_font)
        flip_font = get_font(14)
        draw.text((arrow_x + 2, arrow_y + 8), "FLIP", fill=(100, 100, 100), font=flip_font)

        # Back plate (Words)
        back_x = start_x + plate_px + 50
        back_y = start_y

        draw.rounded_rectangle(
            [back_x, back_y, back_x + plate_px, back_y + plate_px],
            radius=6, fill=(45, 45, 50), outline=(33, 150, 243), width=2
        )

        if self.word_image:
            self._paste_word_on_plate(canvas, draw,
                                       back_x + margin_px_val, back_y + margin_px_val,
                                       engrave_px, engrave_px)

        back_label = get_font(18, bold=True)
        draw.text((back_x + plate_px // 2 - 35, back_y + plate_px + 5),
                  "BACK (Meta)", fill=(33, 150, 243), font=back_label)

        plate_font = get_font(14)
        draw.text((start_x, start_y + plate_px + 28),
                  f"{int(plate_mm)}mm plate - flip between sides",
                  fill=(100, 100, 100), font=plate_font)

    def _paste_word_on_plate(self, canvas, draw, x, y, w, h):
        """Paste word bitmap inverted (light marks on dark plate)"""
        if not self.word_image:
            return
        try:
            word_resized = self.word_image.resize((w, h), Image.Resampling.LANCZOS)

            # Invert for dark plate: black text -> light marks, white bg -> dark plate
            if word_resized.mode in ('L', '1'):
                if word_resized.mode == '1':
                    word_resized = word_resized.convert('L')
                # pixel < 128 = text (dark) -> make light (220)
                # pixel >= 128 = background (white) -> make dark (45)
                inv = Image.eval(word_resized, lambda px: 220 if px < 128 else 45)
                inv_rgb = Image.merge('RGB', (inv, inv, inv))
                canvas.paste(inv_rgb, (x, y))
            else:
                word_rgb = word_resized.convert('RGB')
                canvas.paste(word_rgb, (x, y))
        except Exception:
            font = get_font(16)
            draw.text((x + 10, y + h // 2 - 8), "Word Layout",
                      fill=(180, 180, 180), font=font)

    def _render_hold_button(self, draw):
        """Big square hold-to-confirm button on right side"""
        btn_x = 880
        btn_y = 105
        btn_w = 370
        btn_h = 470

        if self.hold_confirmed:
            draw.rounded_rectangle(
                [btn_x, btn_y, btn_x + btn_w, btn_y + btn_h],
                radius=12, fill=(30, 120, 50)
            )
            font = get_font(36, bold=True)
            draw.text((btn_x + btn_w // 2 - 100, btn_y + btn_h // 2 - 20),
                      "CONFIRMED", fill=(255, 255, 255), font=font)

        elif self.hold_active and self.hold_progress > 0:
            # Red bg with green filling from bottom
            draw.rounded_rectangle(
                [btn_x, btn_y, btn_x + btn_w, btn_y + btn_h],
                radius=12, fill=(120, 20, 20), outline=(255, 60, 60), width=3
            )

            fill_h = int(btn_h * self.hold_progress)
            if fill_h > 0:
                fill_y = btn_y + btn_h - fill_h
                draw.rounded_rectangle(
                    [btn_x + 3, fill_y, btn_x + btn_w - 3, btn_y + btn_h - 3],
                    radius=10, fill=(30, 140, 50)
                )

            pct = int(self.hold_progress * 100)
            pct_font = get_font(60, bold=True)
            pct_text = f"{pct}%"
            bbox = draw.textbbox((0, 0), pct_text, font=pct_font)
            tw = bbox[2] - bbox[0]
            draw.text((btn_x + btn_w // 2 - tw // 2, btn_y + btn_h // 2 - 60),
                      pct_text, fill=(255, 255, 255), font=pct_font)

            warn_font = get_font(22, bold=True)
            draw.text((btn_x + btn_w // 2 - 85, btn_y + btn_h // 2 + 20),
                      "LASER WILL", fill=(255, 200, 200), font=warn_font)
            draw.text((btn_x + btn_w // 2 - 40, btn_y + btn_h // 2 + 50),
                      "FIRE", fill=(255, 200, 200), font=warn_font)

        else:
            # Idle - big red button
            draw.rounded_rectangle(
                [btn_x, btn_y, btn_x + btn_w, btn_y + btn_h],
                radius=12, fill=(160, 20, 20), outline=(200, 40, 40), width=3
            )

            icon_font = get_font(60, bold=True)
            draw.text((btn_x + btn_w // 2 - 30, btn_y + 60),
                      "!!", fill=(255, 100, 100), font=icon_font)

            title_font = get_font(28, bold=True)
            draw.text((btn_x + btn_w // 2 - 55, btn_y + 170),
                      "HOLD", fill=(255, 255, 255), font=title_font)
            draw.text((btn_x + btn_w // 2 - 80, btn_y + 210),
                      "3 SECONDS", fill=(255, 255, 255), font=title_font)
            draw.text((btn_x + btn_w // 2 - 95, btn_y + 260),
                      "TO ENGRAVE", fill=(255, 200, 200), font=get_font(24, bold=True))

            sub_font = get_font(16)
            draw.text((btn_x + btn_w // 2 - 70, btn_y + btn_h - 80),
                      "Laser will fire after", fill=(180, 120, 120), font=sub_font)
            draw.text((btn_x + btn_w // 2 - 55, btn_y + btn_h - 58),
                      "hold is complete", fill=(180, 120, 120), font=sub_font)

    def goto_screen(self, screen_name: str):
        if self.manager:
            self.manager.goto(screen_name)
