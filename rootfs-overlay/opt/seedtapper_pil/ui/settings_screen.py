"""
Settings Screen - Material presets, laser params, plate size, calibration tools
SpinBox controls for precise value adjustment. No depth slider.
"""

from .app import Screen
from .widgets import Label, Button, Slider, SpinBox, Checkbox, Color, get_font
from config import (COLOR_PRIMARY, COLOR_TEXT, DISPLAY_WIDTH, DISPLAY_HEIGHT,
                    MATERIALS, WORK_AREA_MM, PLATE_SIZE_MM, PLATE_PRESETS,
                    QR_EDGE_MARGIN_MM, DEFAULT_PASSES, DEFAULT_HATCH_MM)
from PIL import Image, ImageDraw
import threading

# Lens display: internal calibrated values -> marketed lens names
LENS_DISPLAY = {134: "110mm Lens", 244: "220mm Lens"}


class SettingsScreen(Screen):
    def __init__(self, laser=None):
        super().__init__()
        self.laser = laser
        self.selected_material = 'titanium'

        # Current settings (start with steel defaults)
        mat = MATERIALS[self.selected_material]
        self.power = mat['power']
        self.speed = mat['speed']
        self.freq = mat['freq']
        self.passes = mat.get('passes', DEFAULT_PASSES)
        self.hatch_mm = mat.get('hatch_mm', DEFAULT_HATCH_MM)
        self.plate_size_mm = PLATE_SIZE_MM
        self.work_area_mm = WORK_AREA_MM

        self.controls = {}  # SpinBox controls
        self.sliders = {}   # Plate size slider only
        self.material_buttons = {}
        self.plate_buttons = {}

        # Calibration tool state
        self.glasses_checked = False
        self.operation_running = False
        self.operation_thread = None

        self._create_ui()

    @property
    def qr_size_mm(self):
        """QR size auto-derives from plate size minus edge margin"""
        return self.plate_size_mm - (2 * QR_EDGE_MARGIN_MM)

    def _create_ui(self):
        padding = 15
        ctrl_x = 30
        ctrl_w = DISPLAY_WIDTH - 60
        ctrl_h = 44

        # Title
        self.widgets.append(Label(
            x=padding, y=3,
            width=DISPLAY_WIDTH - 2 * padding, height=35,
            text="Laser Settings",
            color=Color(COLOR_PRIMARY),
            font_size=36, halign="center", valign="middle", bold=True
        ))

        # Material preset buttons (4 materials, wider)
        materials = [
            ('stainless_steel', 'Steel'),
            ('aluminum', 'Alum'),
            ('brass', 'Brass'),
            ('titanium', 'Titan'),
        ]

        btn_w = 280
        btn_h = 38
        start_x = 30
        mat_y = 40

        for idx, (mat_id, mat_name) in enumerate(materials):
            x = start_x + idx * (btn_w + 12)
            is_selected = mat_id == self.selected_material
            btn = Button(
                x=x, y=mat_y, width=btn_w, height=btn_h,
                text=mat_name,
                bg_color=Color(COLOR_PRIMARY) if is_selected else Color("#404040"),
                font_size=22, corner_radius=8,
                on_press=lambda m=mat_id: self._select_material(m)
            )
            self.material_buttons[mat_id] = btn
            self.widgets.append(btn)

        # --- SpinBox controls ---
        y_pos = 84
        spin_sp = 50

        # Power
        self.controls['power'] = SpinBox(
            x=ctrl_x, y=y_pos, width=ctrl_w, height=ctrl_h,
            min_val=0, max_val=100, value=self.power,
            step=5, label="Power", suffix="%",
            on_change=lambda v: self._update_setting('power', v)
        )
        self.widgets.append(self.controls['power'])

        # Speed (B4 20W: up to 15000 mm/s)
        self.controls['speed'] = SpinBox(
            x=ctrl_x, y=y_pos + spin_sp, width=ctrl_w, height=ctrl_h,
            min_val=100, max_val=15000, value=self.speed,
            step=100, label="Speed", suffix="mm/s",
            on_change=lambda v: self._update_setting('speed', v)
        )
        self.widgets.append(self.controls['speed'])

        # Frequency (B4 20W: 20-60 kHz)
        self.controls['freq'] = SpinBox(
            x=ctrl_x, y=y_pos + spin_sp * 2, width=ctrl_w, height=ctrl_h,
            min_val=20, max_val=60, value=self.freq,
            step=2, label="Frequency", suffix="kHz",
            on_change=lambda v: self._update_setting('freq', v)
        )
        self.widgets.append(self.controls['freq'])

        # Passes
        self.controls['passes'] = SpinBox(
            x=ctrl_x, y=y_pos + spin_sp * 3, width=ctrl_w, height=ctrl_h,
            min_val=1, max_val=100, value=self.passes,
            step=1, label="Passes", suffix="x",
            on_change=lambda v: self._update_setting('passes', v)
        )
        self.widgets.append(self.controls['passes'])

        # Hatch spacing (decimals=3 for 0.040mm display)
        self.controls['hatch'] = SpinBox(
            x=ctrl_x, y=y_pos + spin_sp * 4, width=ctrl_w, height=ctrl_h,
            min_val=0.010, max_val=0.100, value=self.hatch_mm,
            step=0.005, label="Hatch", suffix="mm",
            on_change=lambda v: self._update_setting('hatch', v),
            decimals=3
        )
        self.widgets.append(self.controls['hatch'])

        # --- Plate Size Section ---
        plate_section_y = y_pos + spin_sp * 5 + 6

        self.widgets.append(Label(
            x=ctrl_x, y=plate_section_y,
            width=170, height=28,
            text="Plate Size:",
            color=Color("#AAAAAA"),
            font_size=22, halign="left", valign="middle"
        ))

        # Plate preset buttons
        plate_btn_w = 130
        plate_btn_h = 38
        plate_start_x = 195

        for idx, size in enumerate(PLATE_PRESETS):
            x = plate_start_x + idx * (plate_btn_w + 8)
            size_label = f"{int(size)}mm" if size == int(size) else f"{size}mm"
            is_selected = abs(size - self.plate_size_mm) < 0.5
            btn = Button(
                x=x, y=plate_section_y, width=plate_btn_w, height=plate_btn_h,
                text=size_label,
                bg_color=Color(COLOR_PRIMARY) if is_selected else Color("#404040"),
                font_size=22, corner_radius=8,
                on_press=lambda s=size: self._select_plate_size(s)
            )
            self.plate_buttons[size] = btn
            self.widgets.append(btn)

        # Plate size slider (fine-tuning)
        self.sliders['plate_size'] = Slider(
            x=ctrl_x, y=plate_section_y + 44, width=ctrl_w, height=55,
            min_val=30, max_val=100, value=self.plate_size_mm,
            step=0.5, label="Plate", suffix="mm",
            on_change=lambda v: self._update_setting('plate_size', v),
            track_h=12, thumb_r=18
        )
        self.widgets.append(self.sliders['plate_size'])

        # Work Area toggle + QR info on same line
        info_y = plate_section_y + 96

        self.qr_info_label = Label(
            x=ctrl_x, y=info_y,
            width=ctrl_w - 380, height=30,
            text="", color=Color("#00CC00"),
            font_size=20, halign="left", valign="middle", bold=True
        )
        self.widgets.append(self.qr_info_label)

        self.work_area_btn = Button(
            x=ctrl_x + ctrl_w - 360, y=info_y,
            width=360, height=36,
            text=f"Lens: {LENS_DISPLAY.get(self.work_area_mm, str(self.work_area_mm) + 'mm')}",
            bg_color=Color("#4488FF"),
            font_size=20, corner_radius=8,
            on_press=lambda: self._toggle_work_area()
        )
        self.widgets.append(self.work_area_btn)

        # --- Calibration Tools ---
        cal_y = info_y + 42

        self.glasses_cb = Checkbox(
            x=ctrl_x, y=cal_y, width=350, height=40,
            text="Safety Glasses ON",
            checked=False, font_size=22, box_size=34,
            on_change=lambda v: self._on_glasses_change(v)
        )
        self.widgets.append(self.glasses_cb)

        self.preview_btn = Button(
            x=ctrl_x + 380, y=cal_y, width=260, height=40,
            text="Preview Area",
            bg_color=Color("#FF9800"),
            font_size=22, corner_radius=8,
            on_press=lambda: self._toggle_preview_area()
        )
        self.widgets.append(self.preview_btn)

        self.test_btn = Button(
            x=ctrl_x + 660, y=cal_y, width=260, height=40,
            text="Test Pattern",
            bg_color=Color("#404040"),
            font_size=22, corner_radius=8,
            on_press=lambda: self._run_test_pattern()
        )
        self.test_btn.disabled = True
        self.widgets.append(self.test_btn)

        # Calibration status label
        self.cal_status_label = Label(
            x=ctrl_x + 940, y=cal_y,
            width=300, height=40,
            text="", color=Color("#00FF00"),
            font_size=18, halign="left", valign="middle"
        )
        self.widgets.append(self.cal_status_label)

        # Settings summary (bottom area)
        self.summary_label = Label(
            x=ctrl_x, y=DISPLAY_HEIGHT - 88, width=ctrl_w, height=25,
            text="", color=Color("#AAAAAA"),
            font_size=18, halign="left", valign="middle"
        )
        self.widgets.append(self.summary_label)

        # Bottom buttons
        btn_y_bottom = DISPLAY_HEIGHT - 55

        self.widgets.append(Button(
            x=30, y=btn_y_bottom, width=150, height=48,
            text="< Back",
            bg_color=Color("#808080"),
            font_size=30, corner_radius=8,
            on_press=lambda: self.goto_screen('home')
        ))

        self.widgets.append(Button(
            x=1100, y=btn_y_bottom, width=150, height=48,
            text="Save",
            bg_color=Color("#28a745"),
            font_size=30, corner_radius=8,
            on_press=lambda: self._save_settings()
        ))

        # Initial display update
        self._update_all_displays()

    def _select_material(self, material_id: str):
        """Select material preset - update all controls"""
        self.selected_material = material_id
        mat = MATERIALS.get(material_id, MATERIALS['stainless_steel'])

        self.power = mat['power']
        self.speed = mat['speed']
        self.freq = mat['freq']
        self.passes = mat.get('passes', DEFAULT_PASSES)
        self.hatch_mm = mat.get('hatch_mm', DEFAULT_HATCH_MM)

        self.controls['power'].set_value(self.power)
        self.controls['speed'].set_value(self.speed)
        self.controls['freq'].set_value(self.freq)
        self.controls['passes'].set_value(self.passes)
        self.controls['hatch'].set_value(self.hatch_mm)

        for mat_id, btn in self.material_buttons.items():
            btn.bg_color = Color(COLOR_PRIMARY) if mat_id == material_id else Color("#404040")

        self._update_all_displays()

    def _select_plate_size(self, size_mm: float):
        """Select plate size preset"""
        self.plate_size_mm = size_mm
        self.sliders['plate_size'].set_value(size_mm)
        self._update_plate_highlights()
        self._update_all_displays()

    def _update_plate_highlights(self):
        for preset_size, btn in self.plate_buttons.items():
            btn.bg_color = Color(COLOR_PRIMARY) if abs(preset_size - self.plate_size_mm) < 0.5 else Color("#404040")

    def _update_setting(self, setting: str, value: float):
        """Called when a SpinBox or slider changes"""
        if setting == 'power':
            self.power = int(value)
        elif setting == 'speed':
            self.speed = int(value)
        elif setting == 'freq':
            self.freq = int(value)
        elif setting == 'passes':
            self.passes = int(value)
        elif setting == 'hatch':
            self.hatch_mm = round(value, 3)
        elif setting == 'plate_size':
            self.plate_size_mm = value
            self._update_plate_highlights()
        self._update_all_displays()

    def _toggle_work_area(self):
        self.work_area_mm = 244 if self.work_area_mm == 134 else 134
        self.work_area_btn.text = f"Lens: {LENS_DISPLAY.get(self.work_area_mm, str(self.work_area_mm) + 'mm')}"
        self._update_all_displays()

    def _update_all_displays(self):
        """Refresh all computed display labels"""
        qr_mm = self.qr_size_mm
        plate_str = f"{int(self.plate_size_mm)}mm" if self.plate_size_mm == int(self.plate_size_mm) else f"{self.plate_size_mm}mm"

        # QR derived size
        self.qr_info_label.text = f"QR area: {qr_mm:.1f}mm  ({QR_EDGE_MARGIN_MM}mm margin)  |  Plate: {plate_str}"

        # Summary
        mat_name = MATERIALS.get(self.selected_material, {}).get('name', 'Custom')
        self.summary_label.text = (
            f"{mat_name}  |  "
            f"{self.power}% @ {self.speed}mm/s  |  "
            f"{self.freq}kHz  |  "
            f"{self.passes}x passes  |  "
            f"{self.hatch_mm:.3f}mm hatch  |  "
            f"Lens: {LENS_DISPLAY.get(self.work_area_mm, str(self.work_area_mm) + 'mm')}"
        )

    # --- Calibration tools ---
    def _on_glasses_change(self, checked):
        self.glasses_checked = checked
        self.test_btn.disabled = not checked
        self.test_btn.bg_color = Color("#DD0000") if checked else Color("#404040")

    def _toggle_preview_area(self):
        """Toggle guide light preview (no glasses needed)"""
        if self.operation_running:
            # Stop it
            if self.laser:
                self.laser.abort()
            return

        if not self.laser:
            self.cal_status_label.text = "No laser"
            self.cal_status_label.color = Color("#FF0000")
            return

        self.operation_running = True
        self.preview_btn.text = "STOP Preview"
        self.preview_btn.bg_color = Color("#F44336")
        self.cal_status_label.text = "Guide ON"
        self.cal_status_label.color = Color("#00FF00")
        self.laser.reset_abort()

        def _run():
            self.laser.work_area_mm = self.work_area_mm
            qr_size = self.plate_size_mm - 2 * QR_EDGE_MARGIN_MM
            self.laser.preview_work_area(size_mm=qr_size)
            self.operation_running = False
            self.preview_btn.text = "Preview Area"
            self.preview_btn.bg_color = Color("#FF9800")
            self.cal_status_label.text = "Stopped"

        self.operation_thread = threading.Thread(target=_run, daemon=True)
        self.operation_thread.start()

    def _run_test_pattern(self):
        """Engrave test pattern (requires glasses checkbox)"""
        if not self.glasses_checked or self.operation_running:
            return

        if not self.laser:
            self.cal_status_label.text = "No laser"
            self.cal_status_label.color = Color("#FF0000")
            return

        self.operation_running = True
        self.test_btn.text = "Engraving..."
        self.cal_status_label.text = "Test pattern..."
        self.cal_status_label.color = Color("#FFA500")
        self.laser.reset_abort()

        def _run():
            self.laser.work_area_mm = self.work_area_mm
            qr_size = self.plate_size_mm - 2 * QR_EDGE_MARGIN_MM
            settings = self.get_settings()
            result = self.laser.engrave_test_pattern(settings, size_mm=qr_size)
            self.operation_running = False
            self.test_btn.text = "Test Pattern"
            if result.get('status') == 'success':
                self.cal_status_label.text = "Done"
                self.cal_status_label.color = Color("#00FF00")
            else:
                self.cal_status_label.text = result.get('message', 'Error')[:30]
                self.cal_status_label.color = Color("#FF0000")

        self.operation_thread = threading.Thread(target=_run, daemon=True)
        self.operation_thread.start()

    def on_enter(self):
        """Reset calibration state on screen entry"""
        self.glasses_checked = False
        self.glasses_cb.checked = False
        self.test_btn.disabled = True
        self.test_btn.bg_color = Color("#404040")
        self.cal_status_label.text = ""

    def on_leave(self):
        """Stop any running operation on screen exit"""
        if self.operation_running and self.laser:
            self.laser.abort()
        self.operation_running = False

    def get_settings(self):
        """Return current settings dict"""
        return {
            'material': self.selected_material,
            'power': self.power,
            'speed': self.speed,
            'freq': self.freq,
            'passes': self.passes,
            'hatch_mm': self.hatch_mm,
            'qr_size_mm': self.qr_size_mm,
            'plate_size_mm': self.plate_size_mm,
            'work_area_mm': self.work_area_mm
        }

    def handle_touch(self, x: int, y: int):
        """Handle touch - check SpinBoxes, sliders, then buttons"""
        for ctrl in self.controls.values():
            if ctrl.handle_touch(x, y):
                return
        for slider in self.sliders.values():
            if slider.handle_touch(x, y):
                return
        super().handle_touch(x, y)

    def _save_settings(self):
        """Save settings and go back"""
        self.goto_screen('home')

    def goto_screen(self, screen_name: str):
        if self.manager:
            self.manager.goto(screen_name)
