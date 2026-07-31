"""
Keyboard Screen - On-screen QWERTY keyboard for free-form notes input.
Used after seed verification to enter notes for the back side of the plate.
Supports uppercase/lowercase, numbers, common symbols.
"""

from .app import Screen
from .widgets import Label, Button, Color, get_font
from config import COLOR_PRIMARY, COLOR_TEXT, DISPLAY_WIDTH, DISPLAY_HEIGHT
from PIL import Image, ImageDraw


class KeyboardScreen(Screen):
    """Full QWERTY keyboard for typing free-form notes text."""

    def __init__(self):
        super().__init__()
        self.text = ""
        self.max_length = 40  # Max notes length
        self.shift_active = False
        self.numbers_active = False
        self.callback = None  # Called with text on OK, None on Cancel

        # Keyboard layouts
        self.alpha_rows = [
            ['q', 'w', 'e', 'r', 't', 'y', 'u', 'i', 'o', 'p'],
            ['a', 's', 'd', 'f', 'g', 'h', 'j', 'k', 'l'],
            ['z', 'x', 'c', 'v', 'b', 'n', 'm']
        ]
        self.number_rows = [
            ['1', '2', '3', '4', '5', '6', '7', '8', '9', '0'],
            ['-', '/', ':', ';', '(', ')', '$', '&', '@'],
            ['.', ',', '?', '!', '#', '%', '+', '=']
        ]

        self.key_width = 108
        self.key_height = 72
        self.keyboard_start_y = 280

        self._create_ui()

    def set_callback(self, callback):
        """Set callback function: called with text (OK) or None (Cancel)."""
        self.callback = callback

    def set_initial_text(self, text=""):
        """Pre-fill the text field."""
        self.text = text[:self.max_length]

    def _create_ui(self):
        padding = 15

        # Title
        self.title_label = Label(
            x=padding, y=10,
            width=DISPLAY_WIDTH - 2 * padding, height=45,
            text="Enter Notes",
            color=Color(COLOR_PRIMARY),
            font_size=38, halign="center", valign="middle", bold=True
        )
        self.widgets.append(self.title_label)

        # Subtitle
        self.subtitle_label = Label(
            x=padding, y=55,
            width=DISPLAY_WIDTH - 2 * padding, height=30,
            text="Notes will be engraved on the back of the plate",
            color=Color("#AAAAAA"),
            font_size=22, halign="center"
        )
        self.widgets.append(self.subtitle_label)

        # Text display field (large)
        self.text_label = Label(
            x=40, y=100,
            width=DISPLAY_WIDTH - 80, height=55,
            text="_",
            color=Color(COLOR_TEXT),
            font_size=36, halign="left", valign="middle", bold=True
        )
        self.widgets.append(self.text_label)

        # Character count
        self.count_label = Label(
            x=DISPLAY_WIDTH - 150, y=160,
            width=120, height=25,
            text="0/40",
            color=Color("#888888"),
            font_size=18, halign="right"
        )
        self.widgets.append(self.count_label)

        # Bottom action buttons
        btn_y = DISPLAY_HEIGHT - 70

        # Cancel
        cancel_btn = Button(
            x=20, y=btn_y, width=160, height=60,
            text="Cancel",
            bg_color=Color("#808080"),
            font_size=28, corner_radius=8,
            on_press=lambda: self._handle_cancel()
        )
        self.widgets.append(cancel_btn)

        # Clear
        clear_btn = Button(
            x=200, y=btn_y, width=140, height=60,
            text="Clear",
            bg_color=Color("#DD0000"),
            font_size=28, corner_radius=8,
            on_press=lambda: self._handle_clear()
        )
        self.widgets.append(clear_btn)

        # Space bar
        self.space_btn = Button(
            x=360, y=btn_y, width=400, height=60,
            text="SPACE",
            bg_color=Color("#555555"),
            font_size=26, corner_radius=8,
            on_press=lambda: self._handle_key(' ')
        )
        self.widgets.append(self.space_btn)

        # DEL
        del_btn = Button(
            x=780, y=btn_y, width=120, height=60,
            text="DEL",
            bg_color=Color("#AA4400"),
            font_size=28, corner_radius=8,
            on_press=lambda: self._handle_backspace()
        )
        self.widgets.append(del_btn)

        # OK
        ok_btn = Button(
            x=920, y=btn_y, width=340, height=60,
            text="OK >>",
            bg_color=Color("#28a745"),
            font_size=32, corner_radius=8,
            on_press=lambda: self._handle_ok()
        )
        self.widgets.append(ok_btn)

    def on_enter(self):
        self.shift_active = False
        self.numbers_active = False

    def render(self, canvas: Image.Image):
        # Update text display
        display = self.text + "_" if len(self.text) < self.max_length else self.text
        self.text_label.text = display
        self.count_label.text = f"{len(self.text)}/{self.max_length}"

        super().render(canvas)

        draw = ImageDraw.Draw(canvas)

        # Text field background box
        draw.rounded_rectangle(
            [35, 95, DISPLAY_WIDTH - 35, 160],
            radius=8, fill=(20, 20, 30), outline=(100, 100, 120), width=2
        )
        # Re-render text on top of background
        text_font = get_font(34, bold=True)
        draw.text((50, 108), display, fill=(255, 255, 255), font=text_font)

        # Separator
        draw.line([(15, 190), (DISPLAY_WIDTH - 15, 190)], fill=(60, 60, 60), width=2)

        # Mode toggle buttons (shift + 123)
        self._draw_mode_buttons(draw)

        # Draw keyboard
        self._draw_keyboard(draw)

    def _draw_mode_buttons(self, draw):
        """Draw SHIFT and 123 toggle buttons above keyboard."""
        mode_y = 200
        mode_h = 50
        font = get_font(22, bold=True)

        # SHIFT button
        shift_color = (40, 167, 69) if self.shift_active else (55, 55, 55)
        draw.rounded_rectangle([20, mode_y, 200, mode_y + mode_h],
                               radius=6, fill=shift_color, outline=(100, 100, 100))
        draw.text((65, mode_y + 12), "SHIFT", fill=(255, 255, 255), font=font)

        # 123 / ABC toggle
        num_color = (40, 167, 69) if self.numbers_active else (55, 55, 55)
        num_text = "ABC" if self.numbers_active else "123"
        draw.rounded_rectangle([220, mode_y, 400, mode_y + mode_h],
                               radius=6, fill=num_color, outline=(100, 100, 100))
        draw.text((275, mode_y + 12), num_text, fill=(255, 255, 255), font=font)

    def _draw_keyboard(self, draw):
        """Draw the current keyboard layout."""
        rows = self.number_rows if self.numbers_active else self.alpha_rows
        key_font = get_font(30, bold=True)

        for row_idx, row in enumerate(rows):
            keys_in_row = len(row)
            row_width = keys_in_row * self.key_width
            start_x = (DISPLAY_WIDTH - row_width) // 2
            y = self.keyboard_start_y + row_idx * (self.key_height + 6)

            for key_idx, key in enumerate(row):
                x = start_x + key_idx * self.key_width

                draw.rounded_rectangle(
                    [x + 3, y + 3, x + self.key_width - 3, y + self.key_height - 3],
                    radius=8, fill=(55, 55, 55), outline=(100, 100, 100), width=1
                )

                display_char = key.upper() if (self.shift_active and not self.numbers_active) else key
                bbox = draw.textbbox((0, 0), display_char, font=key_font)
                tw = bbox[2] - bbox[0]
                th = bbox[3] - bbox[1]
                text_x = x + (self.key_width - tw) // 2
                text_y = y + (self.key_height - th) // 2
                draw.text((text_x, text_y), display_char, fill=(255, 255, 255), font=key_font)

    def handle_touch(self, x, y):
        # Check mode buttons
        mode_y = 200
        mode_h = 50
        if mode_y <= y <= mode_y + mode_h:
            if 20 <= x <= 200:
                self.shift_active = not self.shift_active
                return
            if 220 <= x <= 400:
                self.numbers_active = not self.numbers_active
                return

        # Check keyboard keys
        rows = self.number_rows if self.numbers_active else self.alpha_rows
        for row_idx, row in enumerate(rows):
            keys_in_row = len(row)
            row_width = keys_in_row * self.key_width
            start_x = (DISPLAY_WIDTH - row_width) // 2
            key_y = self.keyboard_start_y + row_idx * (self.key_height + 6)

            for key_idx, key in enumerate(row):
                key_x = start_x + key_idx * self.key_width
                if (key_x <= x <= key_x + self.key_width and
                        key_y <= y <= key_y + self.key_height):
                    char = key.upper() if (self.shift_active and not self.numbers_active) else key
                    self._handle_key(char)
                    return

        # Check widget buttons (Cancel, Clear, Space, DEL, OK)
        super().handle_touch(x, y)

    def _handle_key(self, char):
        """Add a character to the text."""
        if len(self.text) < self.max_length:
            self.text += char

    def _handle_backspace(self):
        """Delete last character."""
        if self.text:
            self.text = self.text[:-1]

    def _handle_clear(self):
        """Clear all text."""
        self.text = ""

    def _handle_ok(self):
        """Confirm and return text."""
        if self.callback:
            self.callback(self.text.strip())
        elif self.manager:
            # Store notes in pipeline and proceed
            self.goto_screen('engrave_options')

    def _handle_cancel(self):
        """Cancel and return None."""
        if self.callback:
            self.callback(None)
        elif self.manager:
            self.goto_screen('seed_verify')

    def goto_screen(self, screen_name):
        if self.manager:
            self.manager.goto(screen_name)
