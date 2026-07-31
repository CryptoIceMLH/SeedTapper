"""
Home Screen - Icon-based 2x3 grid layout for 1280x720 display
"""

from .app import Screen
from .widgets import Label, Button, Color, get_font
from config import COLOR_PRIMARY, COLOR_TEXT, DISPLAY_WIDTH, DISPLAY_HEIGHT
from PIL import Image, ImageDraw
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


class HomeScreen(Screen):
    def __init__(self, touch_status="UNKNOWN", laser=None):
        super().__init__()
        self.laser = laser
        self.touch_status = touch_status
        self.touch_count = 0
        self._create_ui()

    def _create_ui(self):
        """Create icon-based 2x3 grid UI for 1280x720 display"""

        # Title
        title = Label(
            x=0, y=10,
            width=DISPLAY_WIDTH, height=60,
            text="SeedTapper v2.3",
            color=Color(COLOR_PRIMARY),
            font_size=52, halign="center", valign="middle",
            bold=True
        )
        self.widgets.append(title)

        # Subtitle
        subtitle = Label(
            x=0, y=65,
            width=DISPLAY_WIDTH, height=30,
            text="Air-gapped Bitcoin Laser Seed Engraver",
            color=Color("#AAAAAA"),
            font_size=24, halign="center", valign="middle"
        )
        self.widgets.append(subtitle)

        # Status bar (slim, below subtitle)
        # Touch status
        touch_color = "#00FF00" if self.touch_status == "OK" else "#FF0000"
        self.touch_indicator = Label(
            x=20, y=100, width=200, height=25,
            text=f"Touch: {self.touch_status}",
            color=Color(touch_color),
            font_size=18, halign="left", valign="middle"
        )
        self.widgets.append(self.touch_indicator)

        # Camera status
        try:
            from camera.camera_controller import CameraController
            camera_test = CameraController()
            cam_ok = camera_test.is_available()
            camera_status = "OK" if cam_ok else "NOT FOUND"
            camera_color = "#00FF00" if cam_ok else "#FF0000"
        except Exception:
            camera_status = "ERROR"
            camera_color = "#FF0000"

        self.camera_indicator = Label(
            x=240, y=100, width=220, height=25,
            text=f"Camera: {camera_status}",
            color=Color(camera_color),
            font_size=18, halign="left", valign="middle"
        )
        self.widgets.append(self.camera_indicator)

        # Laser status
        self.laser_indicator = Label(
            x=480, y=100, width=280, height=25,
            text="Laser: NOT CONNECTED",
            color=Color("#FF0000"),
            font_size=18, halign="left", valign="middle"
        )
        self.widgets.append(self.laser_indicator)

        # SD removal notice (set by main.py after boot completes)
        self.sd_notice = Label(
            x=780, y=100, width=480, height=25,
            text="",
            color=Color("#00FF00"),
            font_size=18, halign="right", valign="middle"
        )
        self.widgets.append(self.sd_notice)

        # --- Button Grid: 3 top row + 2 bottom row ---
        grid_top = 140
        grid_bottom = 690
        grid_left = 60
        grid_right = DISPLAY_WIDTH - 60
        gap_x = 30
        gap_y = 20

        total_h = grid_bottom - grid_top
        btn_h = (total_h - gap_y) // 2

        # Top row: 3 buttons (primary actions)
        top_cols = 3
        top_btn_w = (grid_right - grid_left - (top_cols - 1) * gap_x) // top_cols

        top_buttons = [
            ("SCAN QR",      "qr_scanner",  COLOR_PRIMARY),
            ("BUILD QR",     "qr_builder",  COLOR_PRIMARY),
            ("ENTER WORDS",  "text_entry",   COLOR_PRIMARY),
        ]

        for idx, (label, screen_name, color) in enumerate(top_buttons):
            x = grid_left + idx * (top_btn_w + gap_x)
            y = grid_top

            btn = Button(
                x=x, y=y, width=top_btn_w, height=btn_h,
                text=label,
                bg_color=Color(color),
                font_size=38,
                corner_radius=12,
                on_press=lambda s=screen_name: self.goto_screen(s)
            )
            self.widgets.append(btn)

        # Bottom row: 1 button (centered)
        bot_btn_w = 600
        bot_x = grid_left + (grid_right - grid_left - bot_btn_w) // 2

        btn = Button(
            x=bot_x, y=grid_top + btn_h + gap_y,
            width=bot_btn_w, height=btn_h,
            text="SETTINGS",
            bg_color=Color("#555555"),
            font_size=38,
            corner_radius=12,
            on_press=lambda: self.goto_screen('settings')
        )
        self.widgets.append(btn)

        # Status label at very bottom
        self.status_label = Label(
            x=0, y=695, width=DISPLAY_WIDTH, height=25,
            text="",
            color=Color("#666666"),
            font_size=16, halign="center", valign="middle"
        )
        self.widgets.append(self.status_label)

    def handle_touch(self, x: int, y: int):
        """Handle touch event and update counter"""
        self.touch_count += 1
        if self.touch_indicator:
            self.touch_indicator.text = f"Touch: {self.touch_status} ({self.touch_count})"
        super().handle_touch(x, y)

    def goto_screen(self, screen_name: str):
        """Navigate to another screen"""
        if self.manager:
            self.manager.goto(screen_name)

    def on_enter(self):
        """Update status when entering screen"""
        if self.laser:
            status = self.laser.get_status()
            if "Mock" in status:
                self.laser_indicator.text = "Laser: MOCK MODE"
                self.laser_indicator.color = Color("#FFA500")
            elif "Connected" in status:
                self.laser_indicator.text = "Laser: CONNECTED"
                self.laser_indicator.color = Color("#00FF00")
            else:
                self.laser_indicator.text = "Laser: NOT CONNECTED"
                self.laser_indicator.color = Color("#FF0000")
        else:
            self.laser_indicator.text = "Laser: NOT CONNECTED"
            self.laser_indicator.color = Color("#FF0000")

        # Update camera status
        try:
            from camera.camera_controller import CameraController
            camera_test = CameraController()
            if camera_test.is_available():
                self.camera_indicator.text = "Camera: OK"
                self.camera_indicator.color = Color("#00FF00")
            else:
                self.camera_indicator.text = "Camera: NOT FOUND"
                self.camera_indicator.color = Color("#FF0000")
        except Exception:
            self.camera_indicator.text = "Camera: ERROR"
            self.camera_indicator.color = Color("#FF0000")

        # Clear stored descriptor data from previous sessions
        if self.manager:
            for name in ('multisig_verify', 'engrave_options', 'preflight'):
                screen = self.manager.screens.get(name)
                if screen and hasattr(screen, 'descriptor_result'):
                    screen.descriptor_result = None
