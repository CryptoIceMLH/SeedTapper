"""
Beautiful PIL Widget System - Recreates Kivy's professional look
Using PIL for custom graphics with rounded corners, gradients, shadows
"""

from PIL import Image, ImageDraw, ImageFont
from typing import Tuple, Optional, Callable

# Font cache - load once, reuse everywhere
_font_cache = {}

FONT_PATHS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
]

def get_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """Get a cached font at the given size. Falls back gracefully."""
    key = (size, bold)
    if key in _font_cache:
        return _font_cache[key]

    # Pick which paths to try based on bold flag
    if bold:
        paths = [p for p in FONT_PATHS if "Bold" in p] + [p for p in FONT_PATHS if "Bold" not in p]
    else:
        paths = [p for p in FONT_PATHS if "Bold" not in p] + [p for p in FONT_PATHS if "Bold" in p]

    for path in paths:
        try:
            font = ImageFont.truetype(path, size)
            _font_cache[key] = font
            return font
        except (IOError, OSError):
            continue

    # Last resort - PIL default (bitmap font, ignores size)
    font = ImageFont.load_default()
    _font_cache[key] = font
    return font


class Color:
    """Color management"""
    def __init__(self, hex_color: str):
        self.hex = hex_color.lstrip('#')
        self.rgb = tuple(int(self.hex[i:i+2], 16) for i in (0, 2, 4))

    def with_alpha(self, alpha: int = 255):
        return self.rgb + (alpha,)


class Widget:
    """Base widget class"""
    def __init__(self, x: int, y: int, width: int, height: int):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.visible = True
        self.disabled = False

    def render(self, canvas: Image.Image):
        """Override in subclasses"""
        pass

    def handle_touch(self, touch_x: int, touch_y: int) -> bool:
        """Check if touch is within widget bounds"""
        return (self.x <= touch_x <= self.x + self.width and
                self.y <= touch_y <= self.y + self.height and
                self.visible and not self.disabled)


class Label(Widget):
    """Text label with custom fonts and colors"""
    def __init__(self, x: int, y: int, width: int, height: int,
                 text: str = "", color: Color = Color("#FFFFFF"),
                 font_size: int = 16, halign: str = "center", valign: str = "middle",
                 bold: bool = False):
        super().__init__(x, y, width, height)
        self.text = text
        self.color = color
        self.font_size = font_size
        self.halign = halign
        self.valign = valign
        self.bold = bold

    def render(self, canvas: Image.Image):
        if not self.visible or not self.text:
            return

        draw = ImageDraw.Draw(canvas)
        font = get_font(self.font_size, self.bold)

        # Calculate text position
        bbox = draw.textbbox((0, 0), self.text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]

        # Horizontal alignment
        if self.halign == "center":
            text_x = self.x + (self.width - text_width) // 2
        elif self.halign == "right":
            text_x = self.x + self.width - text_width
        else:  # left
            text_x = self.x

        # Vertical alignment
        if self.valign == "middle":
            text_y = self.y + (self.height - text_height) // 2
        elif self.valign == "bottom":
            text_y = self.y + self.height - text_height
        else:  # top
            text_y = self.y

        draw.text((text_x, text_y), self.text, fill=self.color.rgb, font=font)


class Button(Widget):
    """Beautiful button with rounded corners and Bitcoin orange color"""
    def __init__(self, x: int, y: int, width: int, height: int,
                 text: str = "", bg_color: Color = Color("#F7931A"),
                 text_color: Color = Color("#FFFFFF"),
                 font_size: int = 16, corner_radius: int = 5,
                 on_press: Optional[Callable] = None):
        super().__init__(x, y, width, height)
        self.text = text
        self.bg_color = bg_color
        self.text_color = text_color
        self.font_size = font_size
        self.corner_radius = corner_radius
        self.on_press = on_press
        self.pressed = False

    def render(self, canvas: Image.Image):
        if not self.visible:
            return

        draw = ImageDraw.Draw(canvas)
        r = self.corner_radius

        # Determine button color (darker when pressed or disabled)
        if self.disabled:
            bg = tuple(int(c * 0.5) for c in self.bg_color.rgb)
        elif self.pressed:
            bg = tuple(int(c * 0.8) for c in self.bg_color.rgb)
        else:
            bg = self.bg_color.rgb

        # Draw rounded rectangle
        draw.rectangle([self.x + r, self.y, self.x + self.width - r, self.y + self.height], fill=bg)
        draw.rectangle([self.x, self.y + r, self.x + self.width, self.y + self.height - r], fill=bg)

        # Corner circles
        draw.ellipse([self.x, self.y, self.x + 2*r, self.y + 2*r], fill=bg)
        draw.ellipse([self.x + self.width - 2*r, self.y, self.x + self.width, self.y + 2*r], fill=bg)
        draw.ellipse([self.x, self.y + self.height - 2*r, self.x + 2*r, self.y + self.height], fill=bg)
        draw.ellipse([self.x + self.width - 2*r, self.y + self.height - 2*r,
                      self.x + self.width, self.y + self.height], fill=bg)

        # Draw text
        font = get_font(self.font_size, bold=True)

        bbox = draw.textbbox((0, 0), self.text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]

        text_x = self.x + (self.width - text_width) // 2
        text_y = self.y + (self.height - text_height) // 2

        draw.text((text_x, text_y), self.text, fill=self.text_color.rgb, font=font)

    def handle_press(self):
        """Handle button press event"""
        if not self.disabled and self.on_press:
            self.on_press()


class Slider(Widget):
    """Horizontal slider with draggable thumb and value display"""
    def __init__(self, x: int, y: int, width: int, height: int,
                 min_val: float = 0, max_val: float = 100, value: float = 50,
                 step: float = 1, label: str = "", suffix: str = "",
                 track_color: Color = Color("#444444"),
                 fill_color: Color = Color("#F7931A"),
                 thumb_color: Color = Color("#FFFFFF"),
                 label_color: Color = Color("#CCCCCC"),
                 on_change: Optional[Callable] = None,
                 track_h: int = 8, thumb_r: int = 14):
        super().__init__(x, y, width, height)
        self.min_val = min_val
        self.max_val = max_val
        self.value = value
        self.step = step
        self.label = label
        self.suffix = suffix
        self.track_color = track_color
        self.fill_color = fill_color
        self.thumb_color = thumb_color
        self.label_color = label_color
        self.on_change = on_change
        self.track_h = track_h
        self.thumb_r = thumb_r
        self._dragging = False

    @property
    def _track_y(self):
        """Y position of track center"""
        return self.y + self.height // 2 + 8  # offset for label above

    @property
    def _track_left(self):
        return self.x + 10

    @property
    def _track_right(self):
        return self.x + self.width - 10

    @property
    def _track_width(self):
        return self._track_right - self._track_left

    @property
    def _thumb_x(self):
        """X position of thumb based on current value"""
        if self.max_val == self.min_val:
            return self._track_left
        ratio = (self.value - self.min_val) / (self.max_val - self.min_val)
        return int(self._track_left + ratio * self._track_width)

    def render(self, canvas: Image.Image):
        if not self.visible:
            return

        draw = ImageDraw.Draw(canvas)

        # Draw label and value text
        font = get_font(20)
        font_sm = get_font(22, bold=True)

        # Format value - show int if step >= 1, else 1 decimal
        if self.step >= 1:
            val_str = f"{int(self.value)}{self.suffix}"
        else:
            val_str = f"{self.value:.1f}{self.suffix}"

        label_text = f"{self.label}: {val_str}" if self.label else val_str
        draw.text((self.x + 10, self.y + 2), label_text, fill=self.label_color.rgb, font=font_sm)

        # Draw track background
        track_y = self._track_y
        track_h = self.track_h
        draw.rounded_rectangle(
            [self._track_left, track_y - track_h // 2,
             self._track_right, track_y + track_h // 2],
            radius=track_h // 2, fill=self.track_color.rgb
        )

        # Draw filled portion
        thumb_x = self._thumb_x
        if thumb_x > self._track_left:
            draw.rounded_rectangle(
                [self._track_left, track_y - track_h // 2,
                 thumb_x, track_y + track_h // 2],
                radius=track_h // 2, fill=self.fill_color.rgb
            )

        # Draw thumb
        thumb_r = self.thumb_r
        draw.ellipse(
            [thumb_x - thumb_r, track_y - thumb_r,
             thumb_x + thumb_r, track_y + thumb_r],
            fill=self.thumb_color.rgb
        )
        # Inner circle for depth
        draw.ellipse(
            [thumb_x - thumb_r + 3, track_y - thumb_r + 3,
             thumb_x + thumb_r - 3, track_y + thumb_r - 3],
            fill=self.fill_color.rgb
        )

    def handle_touch(self, touch_x: int, touch_y: int) -> bool:
        """Handle touch - update value based on x position"""
        if not self.visible or self.disabled:
            return False

        # Check if touch is within slider area (generous vertical hit area)
        if (self._track_left - 20 <= touch_x <= self._track_right + 20 and
                self.y <= touch_y <= self.y + self.height):

            # Map touch x to value
            ratio = (touch_x - self._track_left) / self._track_width
            ratio = max(0.0, min(1.0, ratio))
            raw_val = self.min_val + ratio * (self.max_val - self.min_val)

            # Snap to step
            if self.step > 0:
                raw_val = round(raw_val / self.step) * self.step

            raw_val = max(self.min_val, min(self.max_val, raw_val))

            if raw_val != self.value:
                self.value = raw_val
                if self.on_change:
                    self.on_change(self.value)

            return True

        return False

    def set_value(self, val: float):
        """Programmatically set value"""
        val = max(self.min_val, min(self.max_val, val))
        if self.step > 0:
            val = round(val / self.step) * self.step
        self.value = val
        if self.on_change:
            self.on_change(self.value)


class SpinBox(Widget):
    """Numeric control with [-] and [+] buttons and value display."""

    def __init__(self, x: int, y: int, width: int, height: int,
                 min_val: float = 0, max_val: float = 100, value: float = 50,
                 step: float = 1, label: str = "", suffix: str = "",
                 label_color: Color = Color("#CCCCCC"),
                 value_color: Color = Color("#FFFFFF"),
                 btn_color: Color = Color("#F7931A"),
                 on_change: Optional[Callable] = None,
                 decimals: int = 0):
        super().__init__(x, y, width, height)
        self.min_val = min_val
        self.max_val = max_val
        self.value = value
        self.step = step
        self.label = label
        self.suffix = suffix
        self.label_color = label_color
        self.value_color = value_color
        self.btn_color = btn_color
        self.on_change = on_change
        self.decimals = decimals

    def _format_value(self):
        if self.decimals > 0:
            return f"{self.value:.{self.decimals}f}{self.suffix}"
        return f"{int(self.value)}{self.suffix}"

    def render(self, canvas: Image.Image):
        if not self.visible:
            return

        draw = ImageDraw.Draw(canvas)

        btn_w = max(50, self.height)
        minus_x = self.x + self.width - 2 * btn_w - 6
        plus_x = self.x + self.width - btn_w
        label_w = minus_x - self.x - 6

        # Label + value area
        draw.rounded_rectangle(
            [self.x, self.y, self.x + label_w, self.y + self.height],
            radius=6, fill=(30, 30, 35)
        )

        font = get_font(max(16, self.height - 16), bold=True)
        val_str = self._format_value()
        display = f"{self.label}: {val_str}" if self.label else val_str
        bbox = draw.textbbox((0, 0), display, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        draw.text(
            (self.x + 12, self.y + (self.height - th) // 2),
            display, fill=self.value_color.rgb, font=font
        )

        # [-] button
        at_min = self.value <= self.min_val
        minus_fill = (60, 60, 65) if at_min else self.btn_color.rgb
        draw.rounded_rectangle(
            [minus_x, self.y, minus_x + btn_w - 3, self.y + self.height],
            radius=6, fill=minus_fill
        )
        btn_font = get_font(max(20, self.height - 8), bold=True)
        bbox = draw.textbbox((0, 0), "-", font=btn_font)
        bw = bbox[2] - bbox[0]
        bh = bbox[3] - bbox[1]
        draw.text(
            (minus_x + (btn_w - 3 - bw) // 2, self.y + (self.height - bh) // 2),
            "-", fill=(255, 255, 255) if not at_min else (100, 100, 100), font=btn_font
        )

        # [+] button
        at_max = self.value >= self.max_val
        plus_fill = (60, 60, 65) if at_max else self.btn_color.rgb
        draw.rounded_rectangle(
            [plus_x, self.y, plus_x + btn_w, self.y + self.height],
            radius=6, fill=plus_fill
        )
        bbox = draw.textbbox((0, 0), "+", font=btn_font)
        bw = bbox[2] - bbox[0]
        bh = bbox[3] - bbox[1]
        draw.text(
            (plus_x + (btn_w - bw) // 2, self.y + (self.height - bh) // 2),
            "+", fill=(255, 255, 255) if not at_max else (100, 100, 100), font=btn_font
        )

    def handle_touch(self, touch_x: int, touch_y: int) -> bool:
        if not self.visible or self.disabled:
            return False

        if not (self.y <= touch_y <= self.y + self.height):
            return False

        btn_w = max(50, self.height)
        minus_x = self.x + self.width - 2 * btn_w - 6
        plus_x = self.x + self.width - btn_w

        if minus_x <= touch_x <= minus_x + btn_w:
            self._decrement()
            return True
        elif plus_x <= touch_x <= plus_x + btn_w:
            self._increment()
            return True

        return False

    def _increment(self):
        new_val = min(self.max_val, self.value + self.step)
        new_val = round(new_val / self.step) * self.step
        new_val = min(self.max_val, new_val)
        if new_val != self.value:
            self.value = new_val
            if self.on_change:
                self.on_change(self.value)

    def _decrement(self):
        new_val = max(self.min_val, self.value - self.step)
        new_val = round(new_val / self.step) * self.step
        new_val = max(self.min_val, new_val)
        if new_val != self.value:
            self.value = new_val
            if self.on_change:
                self.on_change(self.value)

    def set_value(self, val: float):
        val = max(self.min_val, min(self.max_val, val))
        if self.step > 0:
            val = round(val / self.step) * self.step
        self.value = val


class Checkbox(Widget):
    """Tappable checkbox with label text"""
    def __init__(self, x: int, y: int, width: int, height: int,
                 text: str = "", checked: bool = False,
                 font_size: int = 24, box_size: int = 36,
                 on_change: Optional[Callable] = None):
        super().__init__(x, y, width, height)
        self.text = text
        self.checked = checked
        self.font_size = font_size
        self.on_change = on_change
        self.box_size = box_size

    def render(self, canvas: Image.Image):
        if not self.visible:
            return
        draw = ImageDraw.Draw(canvas)
        bx = self.x + 10
        by = self.y + (self.height - self.box_size) // 2
        bs = self.box_size

        # Background fill when checked
        if self.checked:
            draw.rounded_rectangle(
                [bx, by, bx + bs, by + bs],
                radius=6, fill=(30, 100, 30), outline=(0, 255, 0), width=3
            )
        else:
            draw.rounded_rectangle(
                [bx, by, bx + bs, by + bs],
                radius=6, outline=(150, 150, 150), width=3
            )

        if self.checked:
            # Scaled checkmark
            cx1 = bx + int(bs * 0.22)
            cy1 = by + int(bs * 0.50)
            cx2 = bx + int(bs * 0.42)
            cy2 = by + int(bs * 0.78)
            cx3 = bx + int(bs * 0.78)
            cy3 = by + int(bs * 0.28)
            lw = max(3, bs // 10)
            draw.line([(cx1, cy1), (cx2, cy2)], fill=(0, 255, 0), width=lw)
            draw.line([(cx2, cy2), (cx3, cy3)], fill=(0, 255, 0), width=lw)

        font = get_font(self.font_size)
        text_x = bx + bs + 18
        text_y = self.y + (self.height - self.font_size) // 2
        text_color = (255, 255, 255) if self.checked else (180, 180, 180)
        draw.text((text_x, text_y), self.text, fill=text_color, font=font)

    def handle_press(self):
        self.checked = not self.checked
        if self.on_change:
            self.on_change(self.checked)


class ConfirmDialog(Widget):
    """Modal confirmation dialog overlay"""
    def __init__(self, width: int = 600, height: int = 300,
                 title: str = "Confirm", message: str = "",
                 confirm_text: str = "Yes", cancel_text: str = "No",
                 on_confirm: Optional[Callable] = None,
                 on_cancel: Optional[Callable] = None,
                 canvas_width: int = 1280, canvas_height: int = 720):
        # Center on canvas
        x = (canvas_width - width) // 2
        y = (canvas_height - height) // 2
        super().__init__(x, y, width, height)
        self.title = title
        self.message = message
        self.confirm_text = confirm_text
        self.cancel_text = cancel_text
        self.on_confirm = on_confirm
        self.on_cancel = on_cancel
        self.canvas_width = canvas_width
        self.canvas_height = canvas_height
        self.visible = False  # Hidden by default

        # Create buttons
        btn_w = 180
        btn_h = 55
        btn_y = self.y + self.height - btn_h - 25
        gap = 40
        btn_x_cancel = self.x + (self.width // 2) - btn_w - gap // 2
        btn_x_confirm = self.x + (self.width // 2) + gap // 2

        self.cancel_btn = Button(
            btn_x_cancel, btn_y, btn_w, btn_h,
            text=cancel_text,
            bg_color=Color("#555555"),
            font_size=22,
            on_press=self._do_cancel
        )
        self.confirm_btn = Button(
            btn_x_confirm, btn_y, btn_w, btn_h,
            text=confirm_text,
            bg_color=Color("#F7931A"),
            font_size=22,
            on_press=self._do_confirm
        )

    def show(self, message: str = None, title: str = None):
        """Show the dialog"""
        if message:
            self.message = message
        if title:
            self.title = title
        self.visible = True

    def hide(self):
        """Hide the dialog"""
        self.visible = False

    def _do_confirm(self):
        self.hide()
        if self.on_confirm:
            self.on_confirm()

    def _do_cancel(self):
        self.hide()
        if self.on_cancel:
            self.on_cancel()

    def render(self, canvas: Image.Image):
        if not self.visible:
            return

        draw = ImageDraw.Draw(canvas)

        # Darken background with a simple filled rectangle (no RGBA compositing)
        draw.rectangle(
            [0, 0, self.canvas_width, self.canvas_height],
            fill=(15, 15, 15)
        )

        # Dialog background
        r = 12
        bg = (30, 30, 30)
        draw.rounded_rectangle(
            [self.x, self.y, self.x + self.width, self.y + self.height],
            radius=r, fill=bg, outline=(80, 80, 80), width=2
        )

        # Title
        title_font = get_font(28, bold=True)
        bbox = draw.textbbox((0, 0), self.title, font=title_font)
        tw = bbox[2] - bbox[0]
        draw.text(
            (self.x + (self.width - tw) // 2, self.y + 20),
            self.title, fill=(247, 147, 26), font=title_font
        )

        # Message (multi-line support)
        msg_font = get_font(22)
        lines = self.message.split('\n')
        line_y = self.y + 70
        for line in lines:
            bbox = draw.textbbox((0, 0), line, font=msg_font)
            lw = bbox[2] - bbox[0]
            draw.text(
                (self.x + (self.width - lw) // 2, line_y),
                line, fill=(220, 220, 220), font=msg_font
            )
            line_y += 30

        # Render buttons
        self.cancel_btn.render(canvas)
        self.confirm_btn.render(canvas)

    def handle_touch(self, touch_x: int, touch_y: int) -> bool:
        """Handle touch - check buttons, consume all touches when visible"""
        if not self.visible:
            return False

        # Check confirm button
        if self.confirm_btn.handle_touch(touch_x, touch_y):
            self.confirm_btn.handle_press()
            return True

        # Check cancel button
        if self.cancel_btn.handle_touch(touch_x, touch_y):
            self.cancel_btn.handle_press()
            return True

        # Tapping outside dialog = cancel (dismiss)
        self._do_cancel()
        return True


class BoxLayout(Widget):
    """Container that lays out widgets vertically or horizontally"""
    def __init__(self, x: int, y: int, width: int, height: int,
                 orientation: str = "vertical", spacing: int = 5, padding: int = 0):
        super().__init__(x, y, width, height)
        self.orientation = orientation
        self.spacing = spacing
        self.padding = padding
        self.children = []

    def add_widget(self, widget: Widget, size_hint: float = 1.0):
        """Add a widget with size hint (proportion of available space)"""
        self.children.append((widget, size_hint))
        self._relayout()

    def _relayout(self):
        """Recalculate positions and sizes of child widgets"""
        if not self.children:
            return

        # Calculate total size hints
        total_hints = sum(hint for _, hint in self.children)

        # Available space
        if self.orientation == "vertical":
            available = self.height - 2 * self.padding - (len(self.children) - 1) * self.spacing
            current_pos = self.y + self.padding

            for widget, hint in self.children:
                widget_height = int(available * (hint / total_hints))
                widget.x = self.x + self.padding
                widget.y = current_pos
                widget.width = self.width - 2 * self.padding
                widget.height = widget_height
                current_pos += widget_height + self.spacing

        else:  # horizontal
            available = self.width - 2 * self.padding - (len(self.children) - 1) * self.spacing
            current_pos = self.x + self.padding

            for widget, hint in self.children:
                widget_width = int(available * (hint / total_hints))
                widget.x = current_pos
                widget.y = self.y + self.padding
                widget.width = widget_width
                widget.height = self.height - 2 * self.padding
                current_pos += widget_width + self.spacing

    def render(self, canvas: Image.Image):
        """Render all children"""
        if not self.visible:
            return

        for widget, _ in self.children:
            widget.render(canvas)


class GridLayout(Widget):
    """Grid layout for organizing widgets in rows and columns"""
    def __init__(self, x: int, y: int, width: int, height: int,
                 rows: int = 1, cols: int = 1, spacing: int = 2):
        super().__init__(x, y, width, height)
        self.rows = rows
        self.cols = cols
        self.spacing = spacing
        self.children = []

    def add_widget(self, widget: Widget):
        self.children.append(widget)
        self._relayout()

    def clear_widgets(self):
        self.children = []

    def _relayout(self):
        """Position widgets in grid"""
        if not self.children:
            return

        cell_width = (self.width - (self.cols - 1) * self.spacing) // self.cols
        cell_height = (self.height - (self.rows - 1) * self.spacing) // self.rows

        for i, widget in enumerate(self.children):
            row = i // self.cols
            col = i % self.cols

            widget.x = self.x + col * (cell_width + self.spacing)
            widget.y = self.y + row * (cell_height + self.spacing)
            widget.width = cell_width
            widget.height = cell_height

    def render(self, canvas: Image.Image):
        if not self.visible:
            return

        for widget in self.children:
            widget.render(canvas)
