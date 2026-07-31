"""
Engraving Screen - Auto-starts on enter, progress bar, elapsed time, STOP, completion
Supports single QR, single bitmap (words), and Both mode (sequential QR then words).
For front/back Both mode, prompts user to flip plate between QR and word engraving.
"""

from .app import Screen
from .widgets import Label, Button, Color, get_font
from config import (COLOR_PRIMARY, COLOR_TEXT, DISPLAY_WIDTH, DISPLAY_HEIGHT,
                    QR_EDGE_MARGIN_MM, PLATE_SIZE_MM)
from PIL import Image, ImageDraw
import threading
import time


class EngravingScreen(Screen):
    def __init__(self, laser=None):
        super().__init__()
        self.progress = 0
        self.status_message = "Waiting..."
        self.laser = laser
        self.qr_data = None
        self.bitmap_data = None  # PIL Image for word engraving
        self.engrave_mode = "qr"  # "qr", "bitmap", or "both"
        self.settings = None
        self.engraving = False
        self.engrave_complete = False
        self.engrave_thread = None
        self.start_time = 0
        self.elapsed_seconds = 0
        # Both mode state
        self.layout_info = None
        self.both_phase = 'qr'  # 'qr', 'waiting_flip', 'words', 'done'
        self.word_image_both = None
        # Hold-to-stop state (1 second hold to kill laser)
        self.stop_hold_active = False
        self.stop_hold_progress = 0.0
        self.stop_hold_confirmed = False
        self.stop_hold_duration = 1.0  # 1 second to abort
        self._create_ui()

    def set_engrave_data(self, qr_grid, settings):
        """Set QR data and settings for engraving"""
        self.qr_data = qr_grid
        self.bitmap_data = None
        self.engrave_mode = "qr"
        self.settings = settings
        self.layout_info = None
        self.progress = 0
        self.engrave_complete = False
        self.status_message = "Ready to engrave"

    def set_bitmap_data(self, image, settings):
        """Set bitmap image and settings for word engraving"""
        self.bitmap_data = image
        self.qr_data = None
        self.engrave_mode = "bitmap"
        self.settings = settings
        self.layout_info = None
        self.progress = 0
        self.engrave_complete = False
        self.status_message = "Ready to engrave words"

    def set_both_engrave_data(self, qr_grid, word_image, layout_info, settings):
        """Set data for Both mode (QR + words with layout)"""
        self.qr_data = qr_grid
        self.word_image_both = word_image
        self.bitmap_data = None
        self.engrave_mode = "both"
        self.settings = settings
        self.layout_info = layout_info
        self.both_phase = 'qr'
        self.progress = 0
        self.engrave_complete = False
        self.status_message = "Ready to engrave QR + Words"

    def _create_ui(self):
        padding = 15

        # Title
        self.title_label = Label(
            x=padding, y=15,
            width=DISPLAY_WIDTH - 2 * padding, height=50,
            text="Engraving in Progress...",
            color=Color(COLOR_PRIMARY),
            font_size=44, halign="center", valign="middle", bold=True
        )
        self.widgets.append(self.title_label)

        # Phase label (for Both mode)
        self.phase_label = Label(
            x=padding, y=65,
            width=DISPLAY_WIDTH - 2 * padding, height=30,
            text="",
            color=Color("#AAAAAA"),
            font_size=22, halign="center"
        )
        self.widgets.append(self.phase_label)

        # Status message
        self.status_label = Label(
            x=padding, y=430,
            width=DISPLAY_WIDTH - 2 * padding, height=40,
            text=self.status_message,
            color=Color(COLOR_TEXT),
            font_size=30, halign="center"
        )
        self.widgets.append(self.status_label)

        # Row progress label
        self.row_label = Label(
            x=padding, y=470,
            width=DISPLAY_WIDTH - 2 * padding, height=30,
            text="",
            color=Color("#888888"),
            font_size=22, halign="center"
        )
        self.widgets.append(self.row_label)

        # Elapsed time label
        self.elapsed_label = Label(
            x=padding, y=370,
            width=DISPLAY_WIDTH - 2 * padding, height=40,
            text="",
            color=Color("#AAAAAA"),
            font_size=30, halign="center"
        )
        self.widgets.append(self.elapsed_label)

        # STOP button area (drawn custom in render with hold-to-confirm)
        # Position: x=340, y=520, w=600, h=100
        self.stop_btn_visible = False

        # "FLIP PLATE" button (only visible in front/back Both mode between phases)
        self.flip_btn = Button(
            x=290, y=520, width=700, height=100,
            text="PLATE FLIPPED - ENGRAVE BACK >>",
            bg_color=Color("#2196F3"),
            font_size=36, corner_radius=15,
            on_press=lambda: self._continue_after_flip()
        )
        self.flip_btn.visible = False
        self.widgets.append(self.flip_btn)

        # Completion buttons (hidden until done)
        self.home_btn = Button(
            x=200, y=520, width=380, height=80,
            text="Home",
            bg_color=Color("#555555"),
            font_size=36, corner_radius=12,
            on_press=lambda: self.goto_screen('home')
        )
        self.home_btn.visible = False
        self.widgets.append(self.home_btn)

        self.another_btn = Button(
            x=620, y=520, width=460, height=80,
            text="Engrave Another",
            bg_color=Color("#28a745"),
            font_size=36, corner_radius=12,
            on_press=lambda: self.goto_screen('home')
        )
        self.another_btn.visible = False
        self.widgets.append(self.another_btn)

    def on_enter(self):
        """Auto-start engraving (user already confirmed via hold-to-confirm)"""
        self.engrave_complete = False
        self.progress = 0
        self.start_time = time.time()
        self.elapsed_seconds = 0
        self.needs_continuous_rendering = True

        # Reset hold-to-stop state
        self.stop_hold_active = False
        self.stop_hold_progress = 0.0
        self.stop_hold_confirmed = False

        # Show engraving state
        self.stop_btn_visible = True
        self.flip_btn.visible = False
        self.home_btn.visible = False
        self.another_btn.visible = False
        self.phase_label.text = ""

        if self.engrave_mode == "both":
            self._start_both_engrave()
        elif self.engrave_mode == "bitmap" and self.bitmap_data and self.settings:
            self.title_label.text = "Engraving Words..."
            self.title_label.color = Color(COLOR_PRIMARY)
            self._show_settings_status()
            self.row_label.text = "Starting..."
            self._start_engrave()
        elif self.qr_data and self.settings:
            self.title_label.text = "Engraving QR Code..."
            self.title_label.color = Color(COLOR_PRIMARY)
            self._show_settings_status()
            self.row_label.text = "Starting..."
            self._start_engrave()
        else:
            self.title_label.text = "No Data"
            self.title_label.color = Color("#FF0000")
            self.status_message = "No data to engrave"
            self.stop_btn_visible = False

    def on_leave(self):
        self.engraving = False
        self.needs_continuous_rendering = False

    def _get_qr_size_mm(self):
        """Get QR engrave size from settings (plate - margins)"""
        if self.settings:
            plate = self.settings.get('plate_size_mm', PLATE_SIZE_MM)
            return plate - 2 * QR_EDGE_MARGIN_MM
        return PLATE_SIZE_MM - 2 * QR_EDGE_MARGIN_MM

    def _show_settings_status(self):
        """Show power/speed/size/passes in status"""
        qr_size_mm = self._get_qr_size_mm()
        power = self.settings.get('power', 55)
        speed = self.settings.get('speed', 1500)
        passes = self.settings.get('passes', 1)
        self.status_message = f"Power: {power}% | Speed: {speed} | Size: {qr_size_mm:.0f}mm | {passes}x passes"

    def _start_both_engrave(self):
        """Start Both mode - QR first, then words"""
        self.both_phase = 'qr'

        self.title_label.text = "Engraving QR (Front Side)..."
        self.phase_label.text = "Phase 1/2: Engraving QR Code on front..."

        self.title_label.color = Color(COLOR_PRIMARY)
        self._show_settings_status()
        self.row_label.text = "Starting QR..."
        self._start_engrave()

    def _start_engrave(self):
        """Start engraving in background thread"""
        self.engraving = True
        self.engrave_thread = threading.Thread(target=self._engrave_loop, daemon=True)
        self.engrave_thread.start()

    def _engrave_loop(self):
        """Background thread: run the engrave operation"""
        if not self.laser:
            self.status_message = "Laser not connected"
            self.engrave_complete = True
            return

        self.laser.reset_abort()
        # Sync work area calibration from settings to laser
        if self.settings:
            self.laser.work_area_mm = self.settings.get('work_area_mm', 134)
        self.status_message = "Engraving..."

        def _progress_cb(pct, msg):
            self.progress = pct
            self.row_label.text = msg

        result = None

        if self.engrave_mode == "both":
            result = self._engrave_both_phase(_progress_cb)
        elif self.engrave_mode == "bitmap" and self.bitmap_data:
            qr_size_mm = self._get_qr_size_mm()
            result = self.laser.engrave_bitmap(
                self.bitmap_data, self.settings,
                size_mm=qr_size_mm, progress_callback=_progress_cb
            )
        elif self.qr_data:
            qr_size_mm = self._get_qr_size_mm()
            result = self.laser.engrave_qr_code(
                self.qr_data, self.settings,
                size_mm=qr_size_mm, progress_callback=_progress_cb
            )

        self.engraving = False

        if not result:
            self.status_message = "No data to engrave"
            self.engrave_complete = True
            return

        self.elapsed_seconds = time.time() - self.start_time

        if result.get('status') == 'success':
            self._handle_engrave_success()
        elif result.get('status') == 'aborted':
            self._handle_engrave_aborted()
        elif result.get('status') == 'waiting_flip':
            # Front/back Both mode: QR done, waiting for plate flip
            self._handle_waiting_flip()
        else:
            self._handle_engrave_error(result)

    def _engrave_both_phase(self, progress_cb):
        """Execute current phase of Both mode engraving"""
        layout = self.layout_info

        if self.both_phase == 'qr':
            # Engrave QR code (with offset for side-by-side)
            qr_size = layout['qr_size_mm'] if layout else self._get_qr_size_mm()
            x_off = layout['qr_x_offset'] if layout else 0
            y_off = layout['qr_y_offset'] if layout else 0

            result = self.laser.engrave_qr_code(
                self.qr_data, self.settings,
                size_mm=qr_size,
                x_offset_mm=x_off,
                y_offset_mm=y_off,
                progress_callback=progress_cb
            )

            if result.get('status') != 'success':
                return result

            # Front/back: signal that user needs to flip plate
            return {"status": "waiting_flip", "message": "QR done - flip plate for back side"}

        elif self.both_phase == 'words':
            return self._engrave_words_phase(progress_cb)

        return {"status": "error", "message": "Unknown both phase"}

    def _engrave_words_phase(self, progress_cb):
        """Engrave the word bitmap"""
        if not self.word_image_both:
            return {"status": "error", "message": "No word image available"}

        layout = self.layout_info
        word_size = layout['word_size_mm'] if layout else self._get_qr_size_mm()
        x_off = layout['word_x_offset'] if layout else 0
        y_off = layout['word_y_offset'] if layout else 0

        return self.laser.engrave_bitmap(
            self.word_image_both, self.settings,
            size_mm=word_size,
            x_offset_mm=x_off,
            y_offset_mm=y_off,
            progress_callback=progress_cb
        )

    def _handle_engrave_success(self):
        """Engraving completed successfully"""
        self.progress = 100
        elapsed_str = self._format_elapsed(self.elapsed_seconds)
        if self.engrave_mode == 'both':
            self.status_message = f"Front + Back Complete! ({elapsed_str})"
            self.title_label.text = "Both Sides Complete!"
            self.phase_label.text = "Front (QR) + Back (Metadata) engraved successfully"
        else:
            self.status_message = f"Engraving Complete! ({elapsed_str})"
            self.title_label.text = "Engraving Complete!"
            self.phase_label.text = ""
        self.title_label.color = Color("#28a745")
        self.engrave_complete = True
        self.stop_btn_visible = False
        self.flip_btn.visible = False
        self.home_btn.visible = True
        self.another_btn.visible = True

    def _handle_engrave_aborted(self):
        """Engraving was aborted by user"""
        self.status_message = "Engraving ABORTED by user"
        self.engrave_complete = True
        self.title_label.text = "Engraving Aborted"
        self.title_label.color = Color("#FF0000")
        self.phase_label.text = ""
        self.stop_btn_visible = False
        self.flip_btn.visible = False
        self.home_btn.visible = True
        self.another_btn.visible = True

    def _handle_waiting_flip(self):
        """QR side done on front/back mode - wait for user to flip plate"""
        self.both_phase = 'waiting_flip'
        self.progress = 50  # Half done
        elapsed_str = self._format_elapsed(time.time() - self.start_time)
        self.title_label.text = "Flip Plate Over"
        self.title_label.color = Color("#2196F3")
        self.phase_label.text = f"QR engraved on front ({elapsed_str}) - flip plate to engrave metadata on back"
        self.status_message = "Flip the plate over, then press the button below"
        self.row_label.text = ""
        # Show flip button, hide stop button
        self.stop_btn_visible = False
        self.flip_btn.visible = True

    def _continue_after_flip(self):
        """User pressed "plate flipped" button - continue with word engraving"""
        self.flip_btn.visible = False
        self.stop_btn_visible = True
        self.both_phase = 'words'
        self.title_label.text = "Engraving Metadata (Back Side)..."
        self.title_label.color = Color(COLOR_PRIMARY)
        self.phase_label.text = "Phase 2/2: Engraving metadata on back..."
        self.progress = 0
        self.row_label.text = "Starting back side..."
        self.status_message = "Engraving metadata..."
        self._start_engrave()

    def _handle_engrave_error(self, result):
        """Engraving encountered an error"""
        self.status_message = f"Error: {result.get('message', 'Unknown error')}"
        self.engrave_complete = True
        self.title_label.text = "Engraving Failed"
        self.title_label.color = Color("#FF0000")
        self.phase_label.text = ""
        self.stop_btn_visible = False
        self.flip_btn.visible = False
        self.home_btn.visible = True
        self.another_btn.visible = True

    def _format_elapsed(self, seconds):
        """Format elapsed seconds as MM:SS"""
        m = int(seconds) // 60
        s = int(seconds) % 60
        return f"{m}:{s:02d}"

    def render(self, canvas: Image.Image):
        self.status_label.text = self.status_message

        # Update elapsed time while engraving
        if self.engraving and self.start_time > 0:
            self.elapsed_seconds = time.time() - self.start_time
        if self.elapsed_seconds > 0:
            self.elapsed_label.text = f"Elapsed: {self._format_elapsed(self.elapsed_seconds)}"

        super().render(canvas)

        draw = ImageDraw.Draw(canvas)
        bar_x = 150
        bar_y = 200
        bar_width = DISPLAY_WIDTH - 300
        bar_height = 70

        # Background
        draw.rounded_rectangle(
            [bar_x, bar_y, bar_x + bar_width, bar_y + bar_height],
            radius=10, fill=(40, 40, 40), outline=(150, 150, 150), width=2
        )

        # Progress fill
        fill_width = int(bar_width * (self.progress / 100))
        if fill_width > 0:
            if self.engrave_complete:
                fill_color = (40, 167, 69)  # Green
            elif self.both_phase == 'waiting_flip':
                fill_color = (33, 150, 243)  # Blue
            else:
                fill_color = (247, 147, 26)  # Orange
            draw.rounded_rectangle(
                [bar_x, bar_y, bar_x + fill_width, bar_y + bar_height],
                radius=10, fill=fill_color
            )

        # Percentage text
        font = get_font(36, bold=True)
        progress_text = f"{int(self.progress)}%"
        bbox = draw.textbbox((0, 0), progress_text, font=font)
        tw = bbox[2] - bbox[0]
        draw.text(
            (bar_x + bar_width // 2 - tw // 2, bar_y + bar_height // 2 - 18),
            progress_text, fill=(255, 255, 255), font=font
        )

        # Info below progress bar
        if self.settings:
            info_font = get_font(22)
            if self.engrave_mode == "both" and self.layout_info:
                layout = self.layout_info
                passes = self.settings.get('passes', 1)
                info_text = (
                    f"Front: {layout['qr_size_mm']:.0f}mm QR  |  "
                    f"Back: {layout['word_size_mm']:.0f}mm Meta  |  "
                    f"{self.settings.get('power', 55)}%  |  "
                    f"{passes}x passes"
                )
            elif self.engrave_mode == "bitmap" and self.bitmap_data:
                w, h = self.bitmap_data.size
                qr_size_mm = self._get_qr_size_mm()
                passes = self.settings.get('passes', 1)
                info_text = (
                    f"Words {w}x{h}px  |  "
                    f"{qr_size_mm:.0f}mm  |  "
                    f"{self.settings.get('power', 55)}%  |  "
                    f"{passes}x passes"
                )
            elif self.qr_data:
                qr_size_mm = self._get_qr_size_mm()
                passes = self.settings.get('passes', 1)
                hatch = self.settings.get('hatch_mm', 0.04)
                info_text = (
                    f"{self.qr_data.size}x{self.qr_data.size} QR  |  "
                    f"{qr_size_mm:.0f}mm  |  "
                    f"{self.settings.get('power', 55)}%  |  "
                    f"{passes}x passes  |  "
                    f"{hatch:.3f}mm hatch"
                )
            else:
                info_text = ""

            if info_text:
                bbox = draw.textbbox((0, 0), info_text, font=info_font)
                tw = bbox[2] - bbox[0]
                draw.text(
                    (DISPLAY_WIDTH // 2 - tw // 2, bar_y + bar_height + 20),
                    info_text, fill=(150, 150, 150), font=info_font
                )

        # Draw hold-to-stop button (custom rendered)
        if self.stop_btn_visible:
            stop_x, stop_y, stop_w, stop_h = 340, 520, 600, 100

            if self.stop_hold_confirmed:
                # Confirmed - solid red with STOPPING text
                draw.rounded_rectangle(
                    [stop_x, stop_y, stop_x + stop_w, stop_y + stop_h],
                    radius=15, fill=(180, 0, 0)
                )
                sfont = get_font(40, bold=True)
                draw.text((stop_x + 190, stop_y + 28), "STOPPING...",
                          fill=(255, 255, 255), font=sfont)
            elif self.stop_hold_active and self.stop_hold_progress > 0:
                # Holding - show progress fill
                draw.rounded_rectangle(
                    [stop_x, stop_y, stop_x + stop_w, stop_y + stop_h],
                    radius=15, fill=(80, 0, 0)
                )
                fill_w = int(stop_w * self.stop_hold_progress)
                if fill_w > 0:
                    draw.rounded_rectangle(
                        [stop_x, stop_y, stop_x + fill_w, stop_y + stop_h],
                        radius=15, fill=(220, 0, 0)
                    )
                sfont = get_font(40, bold=True)
                pct = int(self.stop_hold_progress * 100)
                draw.text((stop_x + 150, stop_y + 28), f"STOPPING {pct}%...",
                          fill=(255, 255, 255), font=sfont)
            else:
                # Idle - red button with hold instruction
                draw.rounded_rectangle(
                    [stop_x, stop_y, stop_x + stop_w, stop_y + stop_h],
                    radius=15, fill=(200, 0, 0), outline=(255, 60, 60), width=2
                )
                sfont = get_font(40, bold=True)
                draw.text((stop_x + 80, stop_y + 10), "HOLD TO STOP",
                          fill=(255, 255, 255), font=sfont)
                sfont_small = get_font(22)
                draw.text((stop_x + 190, stop_y + 65), "Hold 1 sec to abort",
                          fill=(255, 200, 200), font=sfont_small)

        # Draw flip plate instruction when waiting
        if self.both_phase == 'waiting_flip':
            flip_font = get_font(28, bold=True)
            draw.text(
                (DISPLAY_WIDTH // 2 - 180, bar_y + bar_height + 55),
                "FLIP PLATE OVER FOR BACK SIDE",
                fill=(33, 150, 243), font=flip_font
            )

    def update_hold(self, x, y, duration):
        """Hold-to-stop: 1 second hold on STOP button kills the laser"""
        if not self.stop_btn_visible or self.stop_hold_confirmed:
            return

        # STOP button area
        btn_x, btn_y, btn_w, btn_h = 340, 520, 600, 100

        if btn_x <= x <= btn_x + btn_w and btn_y <= y <= btn_y + btn_h:
            self.stop_hold_active = True
            self.stop_hold_progress = min(1.0, duration / self.stop_hold_duration)
            if self.stop_hold_progress >= 1.0 and not self.stop_hold_confirmed:
                self.stop_hold_confirmed = True
                self._abort_engraving()
        else:
            self.stop_hold_active = False
            self.stop_hold_progress = 0.0

    def handle_touch(self, x, y):
        """Reset hold state on new touch"""
        self.stop_hold_active = False
        self.stop_hold_progress = 0.0
        super().handle_touch(x, y)

    def _abort_engraving(self):
        """Emergency STOP"""
        self.engraving = False
        if self.laser:
            self.laser.abort()
        self.status_message = "STOPPING..."

    def set_progress(self, percent: int, message: str = None):
        self.progress = percent
        if message:
            self.status_message = message

    def goto_screen(self, screen_name: str):
        if self.manager:
            self.manager.goto(screen_name)
