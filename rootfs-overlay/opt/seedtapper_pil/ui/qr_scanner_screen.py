"""
QR Scanner Screen - Live camera with full-frame QR detection and freeze-on-detect
Supports Standard SeedQR, CompactSeedQR, mnemonic, and UR (animated QR) formats
"""

from .app import Screen
from .widgets import Label, Button, Slider, Color, get_font
from config import (COLOR_PRIMARY, COLOR_TEXT, DISPLAY_WIDTH, DISPLAY_HEIGHT,
                    CAMERA_BRIGHTNESS)
from PIL import Image, ImageDraw
try:
    from qr.seedqr import decode as decode_seedqr, SeedQRType
    SEEDQR_AVAILABLE = True
except ImportError:
    SEEDQR_AVAILABLE = False

try:
    from qr.ur_decoder import is_ur_frame, create_decoder
    UR_AVAILABLE = True
except ImportError:
    UR_AVAILABLE = False

import threading
import time


class QRScannerScreen(Screen):
    """QR Scanner with live preview, freeze-on-detect, UR multi-frame, brightness slider"""

    # Scan modes
    MODE_SEED = 'seed'            # Scanning for seed QR (single frame)
    MODE_DESCRIPTOR = 'descriptor'  # Scanning for wallet descriptor (may be animated UR)

    def __init__(self, camera_controller):
        super().__init__()
        self.camera = camera_controller
        self.scanning = False
        self.qr_data = None
        self.seed_result = None
        self.scan_thread = None
        self.last_frame = None
        self.needs_continuous_rendering = True
        self.qr_detected = False

        # Scan mode (set externally before entering screen)
        self.scan_mode = self.MODE_SEED
        self._mode_override = None  # Set by set_scan_mode(), consumed by on_enter()

        # Freeze state
        self.frozen = False
        self.frozen_frame = None
        self.frozen_result = None
        self.frozen_format = ""
        self.frozen_word_count = 0

        # UR decoder state
        self.ur_decoder = None
        self.ur_result = None  # Decoded UR result when complete
        self.ur_progress_text = ""

        self.scan_start_time = 0
        self.fps = 0.0
        self.frame_times = []

        self._create_ui()

    def set_scan_mode(self, mode):
        """Set scan mode before entering this screen. Consumed by on_enter()."""
        self._mode_override = mode

    def _create_ui(self):
        padding = 15

        # Camera preview position: centered, pushed to top
        # 640x480 camera centered in 1280 = x=320, y=10
        self._cam_x = (DISPLAY_WIDTH - 640) // 2   # 320
        self._cam_y = 10
        self._cam_w = 640
        self._cam_h = 480

        # Brightness slider (below camera, left side)
        self.brightness_slider = Slider(
            x=20, y=500, width=500, height=50,
            min_val=-2.0, max_val=2.0, value=CAMERA_BRIGHTNESS,
            step=0.2, label="Brightness", suffix="EV",
            on_change=self._on_brightness_change
        )
        self.widgets.append(self.brightness_slider)

        # Stats label (scan performance info)
        self.stats_label = Label(
            x=padding, y=555,
            width=DISPLAY_WIDTH - 2 * padding, height=25,
            text="",
            color=Color("#FFFF00"),
            font_size=20, halign="center"
        )
        self.widgets.append(self.stats_label)

        # Status label
        self.status_label = Label(
            x=padding, y=585,
            width=DISPLAY_WIDTH - 2 * padding, height=35,
            text="Position QR code in camera view...",
            color=Color(COLOR_TEXT),
            font_size=28, halign="center"
        )
        self.widgets.append(self.status_label)

        # UR progress label (shown during multi-frame scanning)
        self.ur_label = Label(
            x=padding, y=618,
            width=DISPLAY_WIDTH - 2 * padding, height=30,
            text="",
            color=Color("#00CCFF"),
            font_size=24, halign="center", bold=True
        )
        self.widgets.append(self.ur_label)

        # Bottom buttons
        btn_y = DISPLAY_HEIGHT - 60

        back_btn = Button(
            x=30, y=btn_y, width=150, height=50,
            text="< Back",
            bg_color=Color("#808080"),
            font_size=32, corner_radius=8,
            on_press=lambda: self._stop_and_go_back()
        )
        self.widgets.append(back_btn)

        manual_btn = Button(
            x=1100, y=btn_y, width=150, height=50,
            text="Manual",
            bg_color=Color(COLOR_PRIMARY),
            font_size=28, corner_radius=8,
            on_press=lambda: self._go_to_manual_entry()
        )
        self.widgets.append(manual_btn)

        # Freeze overlay buttons (hidden by default)
        # Big Rescan on LEFT of camera
        self.rescan_btn = Button(
            x=20, y=160, width=280, height=200,
            text="Rescan",
            bg_color=Color("#FF9800"),
            font_size=38, corner_radius=12,
            on_press=lambda: self._unfreeze()
        )
        self.rescan_btn.visible = False
        self.widgets.append(self.rescan_btn)

        # Big Verify on RIGHT of camera
        self.verify_btn = Button(
            x=DISPLAY_WIDTH - 300, y=160, width=280, height=200,
            text="Verify >>",
            bg_color=Color("#28a745"),
            font_size=38, corner_radius=12,
            on_press=lambda: self._go_to_verification()
        )
        self.verify_btn.visible = False
        self.widgets.append(self.verify_btn)

    def _on_brightness_change(self, value):
        self.camera.set_brightness(value)

    def on_enter(self):
        # Reset scan mode: use override if set, otherwise default to seed mode
        if self._mode_override is not None:
            self.scan_mode = self._mode_override
            self._mode_override = None
        else:
            self.scan_mode = self.MODE_SEED

        self.frozen = False
        self.frozen_frame = None
        self.verify_btn.visible = False
        self.rescan_btn.visible = False
        self.frame_times = []
        self.scan_start_time = time.time()
        self.ur_decoder = None
        self.ur_result = None
        self.ur_label.text = ""

        # Update UI labels based on scan mode
        if self.scan_mode == self.MODE_DESCRIPTOR:
            self.status_label.text = "Scan wallet descriptor QR (hold steady for animated)..."
            self.verify_btn.text = "Continue >>"
        else:
            self.status_label.text = "Position QR code in camera view..."
            self.verify_btn.text = "Verify >>"

        if not self.camera.is_available():
            self.status_label.text = "ERROR: Camera not available"
            return

        try:
            self.camera.start()
            self.scanning = True
            self.qr_data = None
            self.scan_thread = threading.Thread(target=self._scan_loop, daemon=True)
            self.scan_thread.start()
        except Exception as e:
            self.status_label.text = f"Camera error: {str(e)}"
            self.scanning = False

    def on_exit(self):
        self.scanning = False
        if self.scan_thread:
            self.scan_thread.join(timeout=1.0)
        try:
            self.camera.stop()
        except:
            pass

    def _update_fps(self):
        now = time.time()
        self.frame_times.append(now)
        if len(self.frame_times) > 20:
            self.frame_times = self.frame_times[-20:]
        if len(self.frame_times) >= 2:
            elapsed = self.frame_times[-1] - self.frame_times[0]
            if elapsed > 0:
                self.fps = (len(self.frame_times) - 1) / elapsed

    def _scan_loop(self):
        """Background: grab frames and scan full frame for QR codes"""
        time.sleep(0.5)
        wait_count = 0

        while self.scanning:
            if self.frozen:
                time.sleep(0.1)
                continue

            try:
                if not self.camera.is_streaming():
                    if self.camera._restarting:
                        self.status_label.text = "Adjusting brightness..."
                        time.sleep(0.2)
                        continue
                    err = self.camera.last_error or "Process died"
                    self.status_label.text = f"Camera stream failed: {err[:60]}"
                    time.sleep(2)
                    try:
                        self.camera.start()
                        wait_count = 0
                        continue
                    except Exception as e:
                        self.status_label.text = f"Camera restart failed: {str(e)[:60]}"
                        time.sleep(3)
                        continue

                frame = self.camera.get_latest_frame()

                if frame is None:
                    wait_count += 1
                    if wait_count > 30:
                        err = self.camera.last_error or "No frames"
                        self.status_label.text = f"No frames from camera: {err[:60]}"
                    else:
                        self.status_label.text = "Waiting for camera stream..."
                    time.sleep(0.1)
                    continue

                wait_count = 0
                self.last_frame = frame
                self._update_fps()

                # Scan full frame - no crop box, just like SeedSigner
                qr_data = self.camera.scan_region(frame, None)

                frame_num = self.camera.frame_count
                cap_ms = self.camera.last_capture_ms
                scan_ms = self.camera.last_scan_ms

                cam_w, cam_h = self.camera.preview_size
                self.stats_label.text = f"F#{frame_num} | {self.fps:.1f} fps | scan={scan_ms}ms | {cam_w}x{cam_h}"

                if qr_data:
                    self.qr_data = qr_data
                    self.qr_detected = True

                    # Check for UR frame first
                    qr_text = qr_data if isinstance(qr_data, str) else qr_data.decode('utf-8', errors='replace')

                    if UR_AVAILABLE and is_ur_frame(qr_text):
                        self._handle_ur_frame(qr_text, frame, frame_num, cap_ms, scan_ms)
                        time.sleep(0.02)
                        continue

                    # Not UR — handle based on mode
                    if self.scan_mode == self.MODE_DESCRIPTOR:
                        # Validate: must look like a wallet descriptor
                        if self._is_valid_descriptor_text(qr_text):
                            self._handle_descriptor_text(qr_text, frame, frame_num, cap_ms, scan_ms)
                        else:
                            self.status_label.text = f"Not a descriptor QR (len={len(qr_data)})"
                            time.sleep(0.5)
                        continue

                    # Seed mode: standard SeedQR handling
                    if SEEDQR_AVAILABLE:
                        result = decode_seedqr(qr_data)

                        if result.is_valid:
                            self.seed_result = result
                            format_name = {
                                SeedQRType.STANDARD: "Standard",
                                SeedQRType.COMPACT: "Compact",
                                SeedQRType.MNEMONIC: "Mnemonic"
                            }.get(result.format, "Unknown")

                            self.frozen = True
                            self.frozen_frame = frame
                            self.frozen_result = result
                            self.frozen_format = format_name
                            self.frozen_word_count = result.word_count

                            self.status_label.text = f"{result.word_count}-word {format_name} SeedQR detected!"
                            self.verify_btn.visible = True
                            self.rescan_btn.visible = True
                            continue
                        else:
                            self.status_label.text = f"QR found - not valid SeedQR (len={len(qr_data)})"
                            self.qr_detected = False
                            time.sleep(0.3)
                    else:
                        self.status_label.text = f"QR detected (no SeedQR decoder) len={len(qr_data)}"
                        time.sleep(0.5)
                else:
                    self.qr_detected = False
                    if not self.frozen:
                        if self.ur_decoder and self.ur_decoder.progress[1] > 0:
                            recv, total = self.ur_decoder.progress
                            self.status_label.text = f"Scanning UR... {recv}/{total} frames | {self.fps:.1f} fps"
                        else:
                            self.status_label.text = f"Scanning... | {self.fps:.1f} fps"

                time.sleep(0.02)

            except Exception as e:
                self.status_label.text = f"Scan error: {str(e)[:50]}"
                time.sleep(0.5)

    def _handle_ur_frame(self, qr_text, frame, frame_num, cap_ms, scan_ms):
        """Handle a UR-encoded QR frame (may be part of animated sequence)."""
        # Initialize decoder on first UR frame
        if self.ur_decoder is None:
            self.ur_decoder = create_decoder()

        new_part = self.ur_decoder.receive(qr_text)
        recv, total = self.ur_decoder.progress
        pct = self.ur_decoder.progress_pct

        if self.ur_decoder.is_complete:
            # All parts received — decode and freeze
            self.ur_result = self.ur_decoder.decode()
            self.ur_label.text = ""

            if self.ur_result.success:
                self.frozen = True
                self.frozen_frame = frame
                UR_FRIENDLY_NAMES = {
                    'crypto-output': 'Multisig Descriptor',
                    'crypto-account': 'Account Descriptor',
                    'crypto-psbt': 'Transaction (PSBT)',
                    'bytes': 'Data',
                }
                self.frozen_format = UR_FRIENDLY_NAMES.get(
                    self.ur_result.ur_type, f"UR ({self.ur_result.ur_type})"
                )
                self.frozen_word_count = 0

                desc_preview = ""
                if self.ur_result.descriptor:
                    desc_preview = self.ur_result.descriptor[:60]
                self.status_label.text = f"UR decoded! {desc_preview}"
                self.verify_btn.visible = True
                self.rescan_btn.visible = True
            else:
                self.status_label.text = f"UR decode failed: {self.ur_result.error}"
                self.ur_decoder = None  # Reset for retry
        else:
            # Still collecting parts
            self.status_label.text = f"Scanning UR: Frame {recv}/{total} ({pct}%)"
            self.ur_label.text = f"Keep QR animation in view... {recv}/{total} parts received"

    def _is_valid_descriptor_text(self, text):
        """Check if text looks like a wallet output descriptor."""
        if len(text) < 20:
            return False
        descriptor_markers = ['wsh(', 'wpkh(', 'sh(', 'pkh(', 'tr(', 'xpub', 'tpub', 'xprv']
        return any(marker in text.lower() for marker in descriptor_markers)

    def _handle_descriptor_text(self, qr_text, frame, frame_num, cap_ms, scan_ms):
        """Handle a non-UR QR in descriptor mode (raw descriptor text)."""
        # Store as a simple text descriptor result
        from ur.ur_decoder import URResult
        self.ur_result = URResult()
        self.ur_result.success = True
        self.ur_result.ur_type = "text"
        self.ur_result.descriptor = qr_text

        self.frozen = True
        self.frozen_frame = frame
        self.frozen_format = "Text Descriptor"
        self.frozen_word_count = 0
        self.status_label.text = f"Descriptor QR detected! ({len(qr_text)} chars)"
        self.verify_btn.visible = True
        self.rescan_btn.visible = True

    def _unfreeze(self):
        self.frozen = False
        self.frozen_frame = None
        self.frozen_result = None
        self.ur_result = None
        self.ur_decoder = None
        self.verify_btn.visible = False
        self.rescan_btn.visible = False
        self.ur_label.text = ""
        self.status_label.text = "Scanning..."

    def render(self, canvas: Image.Image):
        super().render(canvas)
        draw = ImageDraw.Draw(canvas)

        # Camera preview - 640x480 centered at top
        preview_x = self._cam_x
        preview_y = self._cam_y
        preview_width = self._cam_w
        preview_height = self._cam_h

        frame_to_show = self.frozen_frame if self.frozen else self.last_frame

        if frame_to_show:
            try:
                frame_resized = frame_to_show.resize((preview_width, preview_height))
                canvas.paste(frame_resized, (preview_x, preview_y))

                # Orange border
                draw.rectangle(
                    [preview_x - 2, preview_y - 2,
                     preview_x + preview_width + 2, preview_y + preview_height + 2],
                    outline=(247, 147, 26), width=3
                )

                center_x = preview_x + preview_width // 2
                center_y = preview_y + preview_height // 2

                if not self.frozen:
                    # Crosshair
                    ch_size = 50
                    draw.line(
                        [(center_x - ch_size, center_y), (center_x + ch_size, center_y)],
                        fill=(247, 147, 26), width=3
                    )
                    draw.line(
                        [(center_x, center_y - ch_size), (center_x, center_y + ch_size)],
                        fill=(247, 147, 26), width=3
                    )

                    # Pulsing scan indicator (border color)
                    pulse = (self.camera.frame_count % 4) < 2
                    if self.qr_detected:
                        indicator_color = (255, 255, 0)
                    elif self.ur_decoder and self.ur_decoder.progress[1] > 0:
                        # UR in progress — cyan pulsing
                        indicator_color = (0, 200, 255) if pulse else (0, 140, 200)
                    else:
                        indicator_color = (50, 255, 50) if pulse else (0, 180, 0)

                    # Thin scanning border inside the preview
                    draw.rectangle(
                        [preview_x + 5, preview_y + 5,
                         preview_x + preview_width - 5, preview_y + preview_height - 5],
                        outline=indicator_color, width=2
                    )

                    # UR progress bar overlay at bottom of camera
                    if self.ur_decoder and self.ur_decoder.progress[1] > 0:
                        recv, total = self.ur_decoder.progress
                        pct = recv / total
                        bar_y = preview_y + preview_height - 15
                        bar_w = int(preview_width * pct)
                        draw.rectangle(
                            [preview_x, bar_y, preview_x + preview_width, bar_y + 15],
                            fill=(0, 0, 0)
                        )
                        draw.rectangle(
                            [preview_x, bar_y, preview_x + bar_w, bar_y + 15],
                            fill=(0, 200, 255)
                        )
                        bar_font = get_font(12, bold=True)
                        draw.text((preview_x + 5, bar_y + 1),
                                  f"UR {recv}/{total}", fill=(255, 255, 255), font=bar_font)

                else:
                    # FROZEN: draw overlay banner at bottom of camera
                    banner_y = preview_y + preview_height - 60
                    draw.rectangle(
                        [preview_x, banner_y, preview_x + preview_width, banner_y + 60],
                        fill=(0, 0, 0)
                    )
                    font = get_font(32, bold=True)
                    if self.frozen_word_count > 0:
                        text = f"{self.frozen_word_count}-word {self.frozen_format} SeedQR"
                    else:
                        text = f"{self.frozen_format} detected"
                    bbox = draw.textbbox((0, 0), text, font=font)
                    tw = bbox[2] - bbox[0]
                    draw.text(
                        (preview_x + (preview_width - tw) // 2, banner_y + 12),
                        text, fill=(0, 255, 0), font=font
                    )

            except Exception:
                draw.text((DISPLAY_WIDTH // 2 - 100, DISPLAY_HEIGHT // 2),
                         "Preview Error", fill=(255, 255, 255))

        elif not self.camera.is_available():
            draw.text((DISPLAY_WIDTH // 2 - 100, DISPLAY_HEIGHT // 2),
                     "Camera not available", fill=(255, 255, 255))

    def handle_touch(self, x: int, y: int):
        if self.brightness_slider.handle_touch(x, y):
            return
        super().handle_touch(x, y)

    def _stop_and_go_back(self):
        self.scanning = False
        if self.scan_mode == self.MODE_DESCRIPTOR:
            self.goto_screen('multisig_verify')
        else:
            self.goto_screen('home')

    def _go_to_manual_entry(self):
        self.scanning = False
        self.goto_screen('text_entry')

    def _go_to_verification(self):
        """Navigate to verification or back to multisig flow."""
        self.scanning = False

        if self.scan_mode == self.MODE_DESCRIPTOR and self.ur_result:
            # Descriptor scan complete — return to multisig flow
            if self.manager:
                multisig_screen = self.manager.screens.get('multisig_verify')
                if multisig_screen:
                    multisig_screen.set_descriptor_data(self.ur_result)
                self.goto_screen('multisig_verify')
            return

        if self.manager and self.frozen_result:
            verify_screen = self.manager.screens.get('seed_verify')
            if verify_screen:
                verify_screen.set_seed_data(self.frozen_result)
            self.goto_screen('seed_verify')

    def goto_screen(self, screen_name: str):
        if self.manager:
            self.manager.goto(screen_name)
