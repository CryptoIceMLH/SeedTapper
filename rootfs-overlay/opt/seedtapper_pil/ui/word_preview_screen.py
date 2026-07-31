"""
Word Preview Screen - Preview word/back-side layout for engraving on plate back
Dark plate preview on left, hold-to-confirm button on right.
"""

from .app import Screen
from .widgets import Label, Button, Color, get_font
from config import (COLOR_PRIMARY, COLOR_TEXT, DISPLAY_WIDTH, DISPLAY_HEIGHT,
                    QR_EDGE_MARGIN_MM, PLATE_SIZE_MM, MATERIALS)
from PIL import Image, ImageDraw, ImageFont
import threading


def render_word_layout(words, size_px=400):
    """
    Render seed words as a 2-column numbered layout bitmap.
    Returns a square PIL Image (mode '1') ready for laser engraving.

    Layout:
      1. word      7. word
      2. word      8. word
      ...          ...
      6. word     12. word

    Args:
        words: List of 12 or 24 BIP-39 words
        size_px: Output image size in pixels (square)

    Returns:
        PIL Image (mode 'L' - grayscale, black text on white background)
    """
    word_count = len(words)
    rows = word_count // 2
    cols = 2

    # Create white background
    img = Image.new('L', (size_px, size_px), 255)
    draw = ImageDraw.Draw(img)

    # Calculate font size to fit
    # Each row needs: number + ". " + word (max ~10 chars total)
    # Available height per row (with margins)
    margin = int(size_px * 0.05)  # 5% margin
    usable_height = size_px - 2 * margin
    usable_width = size_px - 2 * margin
    col_width = usable_width // 2
    row_height = usable_height // rows

    # Font size = roughly 60% of row height for readability
    font_size = max(8, int(row_height * 0.78))

    # Try to load a good font
    font = None
    font_paths = [
        '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',
        '/usr/share/fonts/TTF/DejaVuSans.ttf',
        '/usr/share/fonts/dejavu/DejaVuSans.ttf',
    ]
    for path in font_paths:
        try:
            font = ImageFont.truetype(path, font_size)
            break
        except (OSError, IOError):
            continue

    if font is None:
        # Fallback to default font
        font = ImageFont.load_default()

    # Render words in 2 columns
    for idx, word in enumerate(words):
        col = 0 if idx < rows else 1
        row = idx if idx < rows else idx - rows

        x = margin + col * col_width
        y = margin + row * row_height

        # Format: "1. word" with left-aligned number
        num = idx + 1
        label = f"{num:2d}. {word}"

        draw.text((x, y), label, fill=0, font=font)

    return img


class WordPreviewScreen(Screen):
    """Preview word layout before engraving on plate back"""

    def __init__(self, laser=None):
        super().__init__()
        self.words = []
        self.word_image = None  # PIL Image of rendered word layout
        self.laser = laser
        self.seed_result = None
        self.engrave_mode = None
        self.guide_light_active = False
        self.guide_light_thread = None
        # Hold-to-confirm state
        self.hold_active = False
        self.hold_progress = 0.0
        self.hold_confirmed = False
        self.hold_duration_required = 3.0
        self._create_ui()

    def set_words(self, words):
        """Set seed words and render layout"""
        self.words = list(words)
        self._render_word_image()

    def set_back_image(self, pil_image):
        """Set pre-rendered back side image (from layout.py generate_back_side_image)."""
        self.word_image = pil_image  # Reuse same field — render() already displays it
        self.words = []  # Clear words since we're using the pre-rendered image

    def set_pipeline_data(self, seed_result, engrave_mode):
        """Set pipeline data from preflight screen"""
        self.seed_result = seed_result
        self.engrave_mode = engrave_mode

    def _render_word_image(self):
        """Generate the word layout bitmap"""
        if not self.words:
            self.word_image = None
            return

        # Render at moderate resolution for laser engraving
        # 200px for 25mm plate = 8px/mm = ~200 DPI
        self.word_image = render_word_layout(self.words, size_px=200)

    def _create_ui(self):
        # Title
        self.title_label = Label(
            x=0, y=8, width=DISPLAY_WIDTH, height=42,
            text="Engrave Words - Preview",
            color=Color(COLOR_PRIMARY),
            font_size=40, halign="center", bold=True
        )
        self.widgets.append(self.title_label)

        # Info line (dimensions, module size)
        self.info_label = Label(
            x=20, y=50, width=DISPLAY_WIDTH - 40, height=25,
            text="",
            color=Color("#AAAAAA"),
            font_size=20, halign="center"
        )
        self.widgets.append(self.info_label)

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
        btn_y = DISPLAY_HEIGHT - 60

        self.widgets.append(Button(
            x=20, y=btn_y, width=140, height=50,
            text="< Back",
            bg_color=Color("#808080"),
            font_size=26, corner_radius=8,
            on_press=lambda: self._go_back()
        ))

        # Bottom-center: Guide Light toggle button
        self.guide_btn = Button(
            x=200, y=btn_y, width=250, height=50,
            text="Guide Light",
            bg_color=Color("#FF9800"),
            font_size=28, corner_radius=8,
            on_press=lambda: self._toggle_guide_light()
        )
        self.widgets.append(self.guide_btn)

        # Hold-to-confirm button is drawn manually in render() (right side, big square)

    def on_enter(self):
        self._stop_guide_light()
        self._update_displays()
        # Reset hold state
        self.hold_active = False
        self.hold_progress = 0.0
        self.hold_confirmed = False
        self.needs_continuous_rendering = True

    def on_leave(self):
        self.needs_continuous_rendering = False
        self._stop_guide_light()

    def _update_displays(self):
        """Update title, dimensions, settings display"""
        settings = self._get_settings()
        plate_mm = settings.get('plate_size_mm', PLATE_SIZE_MM)
        qr_mm = plate_mm - 2 * QR_EDGE_MARGIN_MM

        # Title
        if self.engrave_mode == 'back':
            self.title_label.text = "Engrave Back - Preview"
        else:
            self.title_label.text = "Engrave Words - Preview"

        # Info line
        if self.engrave_mode == 'back' and self.word_image:
            self.info_label.text = (
                f"Back side metadata  |  "
                f"Plate: {int(plate_mm)}mm x {int(plate_mm)}mm"
            )
        elif self.words:
            word_count = len(self.words)
            self.info_label.text = (
                f"{word_count} words  |  2 columns x {word_count // 2} rows  |  "
                f"Plate: {int(plate_mm)}mm x {int(plate_mm)}mm"
            )

        # Settings summary
        mat_name = MATERIALS.get(settings.get('material', ''), {}).get('name', 'Custom')
        passes = settings.get('passes', 1)
        hatch = settings.get('hatch_mm', 0.04)
        self.settings_label.text = (
            f"{mat_name}  |  {passes}x passes  |  "
            f"{settings['power']}% @ {settings['speed']}mm/s  |  "
            f"{hatch:.3f}mm hatch"
        )

    def _get_plate_size(self):
        """Get engravable size from settings (plate - margins)"""
        if self.manager:
            settings_screen = self.manager.screens.get('settings')
            if settings_screen:
                plate = settings_screen.get_settings().get('plate_size_mm', PLATE_SIZE_MM)
                return plate - 2 * QR_EDGE_MARGIN_MM
        return PLATE_SIZE_MM - 2 * QR_EDGE_MARGIN_MM

    def _get_settings(self):
        if self.manager:
            settings_screen = self.manager.screens.get('settings')
            if settings_screen:
                return settings_screen.get_settings()
        return {'power': 55, 'speed': 1500, 'freq': 30,
                'passes': 1, 'hatch_mm': 0.04,
                'plate_size_mm': PLATE_SIZE_MM}

    # --- Guide Light ---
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
            # Sync work area calibration from settings to laser
            if self.laser and self.manager:
                ss = self.manager.screens.get('settings')
                if ss:
                    self.laser.work_area_mm = ss.get_settings().get('work_area_mm', 134)
            qr_size = self._get_plate_size()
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
        engrave_screen.set_bitmap_data(self.word_image, settings)
        self.goto_screen('engraving')

    # --- Render ---
    def render(self, canvas: Image.Image):
        super().render(canvas)
        draw = ImageDraw.Draw(canvas)

        # Left side: plate preview (dark plate with inverted word image)
        self._render_plate_preview(draw, canvas)

        # Right side: hold-to-confirm button
        self._render_hold_button(draw)

    def _render_plate_preview(self, draw, canvas):
        """Draw a dark plate with word/back image on it"""
        plate_x = 30
        plate_y = 105
        plate_max_w = 820
        plate_max_h = 470

        settings = self._get_settings()
        plate_mm = settings.get('plate_size_mm', PLATE_SIZE_MM)

        plate_px = min(plate_max_w, plate_max_h)
        cx = plate_x + (plate_max_w - plate_px) // 2
        cy = plate_y + (plate_max_h - plate_px) // 2

        # Dark metallic plate background
        draw.rounded_rectangle(
            [cx, cy, cx + plate_px, cy + plate_px],
            radius=6, fill=(45, 45, 50), outline=(80, 80, 85), width=2
        )

        margin_frac = QR_EDGE_MARGIN_MM / plate_mm
        margin_px = int(plate_px * margin_frac)
        engrave_px = plate_px - 2 * margin_px

        if self.word_image:
            self._paste_word_on_plate(canvas, draw,
                                       cx + margin_px, cy + margin_px,
                                       engrave_px, engrave_px)

        label_font = get_font(16)
        draw.text((cx + 4, cy + plate_px + 4),
                  f"{int(plate_mm)}mm x {int(plate_mm)}mm plate",
                  fill=(100, 100, 100), font=label_font)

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

    def _go_back(self):
        """Go back to preflight (pipeline) or home"""
        if self.manager:
            if self.engrave_mode:
                self.goto_screen('preflight')
            else:
                self.goto_screen('home')

    def goto_screen(self, screen_name: str):
        if self.manager:
            self.manager.goto(screen_name)
