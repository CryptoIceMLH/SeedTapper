"""
QR Builder Screen - Section-based grid editor with 21/25/29 support
"""

from .app import Screen
from .widgets import Label, Button, Color, get_font
from config import COLOR_PRIMARY, COLOR_TEXT, DISPLAY_WIDTH, DISPLAY_HEIGHT
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from qr.grid import QRGrid
from PIL import Image, ImageDraw


class QRBuilderScreen(Screen):
    def __init__(self):
        super().__init__()

        self.qr_grid = QRGrid(size=25)
        self.current_section = [0, 0]
        self.section_size = 5
        self._loaded_words = None  # Stored words for re-encoding on size change

        # Grid area (90px squares: 5*90=450px from y=110 to y=560)
        self.grid_start_x = 25
        self.grid_start_y = 110
        self.square_size = 90
        self.label_offset = 30

        # Preview (right side)
        self.preview_x = 780
        self.preview_y = 110
        self.preview_size = 260

        self._create_ui()

    def _create_ui(self):
        padding = 15

        # Title
        title = Label(
            x=padding, y=10,
            width=DISPLAY_WIDTH - 2 * padding, height=50,
            text="Build QR Code",
            color=Color(COLOR_PRIMARY),
            font_size=48, halign="center", valign="middle", bold=True
        )
        self.widgets.append(title)

        # Section info
        self.section_label = Label(
            x=padding, y=68,
            width=500, height=35,
            text="Section 1",
            color=Color(COLOR_TEXT),
            font_size=26, halign="left"
        )
        self.widgets.append(self.section_label)

        # Size toggle button (21/25/29) - bigger
        self.size_btn = Button(
            x=1050, y=10, width=200, height=55,
            text=f"{self.qr_grid.size}x{self.qr_grid.size}",
            bg_color=Color("#4488FF"),
            font_size=32, corner_radius=8,
            on_press=lambda: self._toggle_size()
        )
        self.widgets.append(self.size_btn)

        # Navigation D-pad - positioned BELOW preview box
        # Preview occupies x=780 to 1040, y=110 to 370
        # D-pad sits below at y=420-600, centered at x=910
        nav_btn_size = 90
        nav_center_x = 910
        nav_center_y = 465

        up_btn = Button(
            x=nav_center_x - nav_btn_size // 2,
            y=nav_center_y - nav_btn_size - 8,
            width=nav_btn_size, height=nav_btn_size,
            text="UP", bg_color=Color(COLOR_PRIMARY),
            font_size=26, corner_radius=8,
            on_press=lambda: self._navigate_section('up')
        )
        self.widgets.append(up_btn)

        down_btn = Button(
            x=nav_center_x - nav_btn_size // 2,
            y=nav_center_y + 8,
            width=nav_btn_size, height=nav_btn_size,
            text="DN", bg_color=Color(COLOR_PRIMARY),
            font_size=26, corner_radius=8,
            on_press=lambda: self._navigate_section('down')
        )
        self.widgets.append(down_btn)

        left_btn = Button(
            x=nav_center_x - nav_btn_size - nav_btn_size // 2 - 8,
            y=nav_center_y - nav_btn_size // 2,
            width=nav_btn_size, height=nav_btn_size,
            text="LT", bg_color=Color(COLOR_PRIMARY),
            font_size=26, corner_radius=8,
            on_press=lambda: self._navigate_section('left')
        )
        self.widgets.append(left_btn)

        right_btn = Button(
            x=nav_center_x + nav_btn_size // 2 + 8,
            y=nav_center_y - nav_btn_size // 2,
            width=nav_btn_size, height=nav_btn_size,
            text="RT", bg_color=Color(COLOR_PRIMARY),
            font_size=26, corner_radius=8,
            on_press=lambda: self._navigate_section('right')
        )
        self.widgets.append(right_btn)

        # Bottom action buttons - bigger
        btn_y = DISPLAY_HEIGHT - 60

        # Back button (left)
        back_btn = Button(
            x=15, y=btn_y, width=160, height=55,
            text="< Back",
            bg_color=Color("#808080"),
            font_size=30, corner_radius=8,
            on_press=lambda: self.goto_screen('home')
        )
        self.widgets.append(back_btn)

        # Clear button (middle)
        clear_btn = Button(
            x=780, y=btn_y, width=150, height=55,
            text="Clear",
            bg_color=Color("#DD0000"),
            font_size=30, corner_radius=8,
            on_press=lambda: self.qr_grid.clear()
        )
        self.widgets.append(clear_btn)

        # Preview button (right)
        preview_btn = Button(
            x=950, y=btn_y, width=200, height=55,
            text="Preview",
            bg_color=Color("#FF9800"),
            font_size=30, corner_radius=8,
            on_press=lambda: self._go_to_preview()
        )
        self.widgets.append(preview_btn)

    def render(self, canvas: Image.Image):
        super().render(canvas)

        draw = ImageDraw.Draw(canvas)

        # Update section label
        section_row, section_col = self.current_section
        sections_per_row = (self.qr_grid.size + self.section_size - 1) // self.section_size
        sections_total = sections_per_row ** 2
        section_num = section_row * sections_per_row + section_col + 1
        self.section_label.text = f"Section {section_num}/{sections_total} ({self.qr_grid.size}x{self.qr_grid.size})"

        self._draw_grid_section(draw)
        self._draw_preview(draw, canvas)

    def _draw_grid_section(self, draw: ImageDraw.Draw):
        section_row, section_col = self.current_section
        start_row = section_row * self.section_size
        start_col = section_col * self.section_size

        font = get_font(20)

        # Column numbers
        for j in range(self.section_size):
            col = start_col + j
            if col < self.qr_grid.size:
                x = self.grid_start_x + self.label_offset + j * self.square_size + self.square_size // 2 - 8
                draw.text((x, self.grid_start_y - 25), str(col + 1), fill=(200, 200, 200), font=font)

        # Grid squares with row labels
        for i in range(self.section_size):
            row = start_row + i
            if row >= self.qr_grid.size:
                continue

            # Row label
            row_letter = chr(ord('A') + row) if row < 26 else str(row)
            draw.text(
                (self.grid_start_x, self.grid_start_y + i * self.square_size + self.square_size // 2 - 10),
                row_letter, fill=(200, 200, 200), font=font
            )

            for j in range(self.section_size):
                col = start_col + j
                if col >= self.qr_grid.size:
                    continue

                x = self.grid_start_x + self.label_offset + j * self.square_size
                y = self.grid_start_y + i * self.square_size
                is_filled = self.qr_grid.get_square(row, col)
                is_template = self.qr_grid.is_template_square(row, col)

                if is_template:
                    color = (80, 80, 80) if is_filled else (40, 40, 40)
                else:
                    color = (247, 147, 26) if is_filled else (50, 50, 50)

                draw.rectangle(
                    [x, y, x + self.square_size - 2, y + self.square_size - 2],
                    fill=color, outline=(100, 100, 100)
                )

    def _draw_preview(self, draw: ImageDraw.Draw, canvas: Image.Image):
        font = get_font(20)
        draw.text((self.preview_x + self.preview_size // 2 - 30, self.preview_y - 30),
                 'Preview', fill=(200, 200, 200), font=font)

        # Border
        draw.rectangle(
            [self.preview_x, self.preview_y,
             self.preview_x + self.preview_size, self.preview_y + self.preview_size],
            outline=(200, 200, 200), width=2
        )

        # Build tiny QR image and scale to fill preview perfectly
        qr_size = self.qr_grid.size
        qr_img = Image.new('RGB', (qr_size, qr_size), (255, 255, 255))
        for i in range(qr_size):
            for j in range(qr_size):
                if self.qr_grid.get_square(i, j):
                    qr_img.putpixel((j, i), (0, 0, 0))

        # Scale to preview_size with NEAREST for crisp pixels
        scaled = qr_img.resize((self.preview_size, self.preview_size), Image.Resampling.NEAREST)
        canvas.paste(scaled, (self.preview_x, self.preview_y))

        # Highlight current section
        section_row, section_col = self.current_section
        scale = self.preview_size / qr_size
        sx = int(self.preview_x + section_col * self.section_size * scale)
        sy = int(self.preview_y + section_row * self.section_size * scale)
        sw = int(self.section_size * scale)
        draw.rectangle([sx, sy, sx + sw, sy + sw], outline=(247, 147, 26), width=3)

    def handle_touch(self, x: int, y: int):
        # Check grid squares
        section_row, section_col = self.current_section
        start_row = section_row * self.section_size
        start_col = section_col * self.section_size

        for i in range(self.section_size):
            for j in range(self.section_size):
                row = start_row + i
                col = start_col + j
                if row >= self.qr_grid.size or col >= self.qr_grid.size:
                    continue

                square_x = self.grid_start_x + self.label_offset + j * self.square_size
                square_y = self.grid_start_y + i * self.square_size

                if (square_x <= x <= square_x + self.square_size and
                        square_y <= y <= square_y + self.square_size):
                    if not self.qr_grid.is_template_square(row, col):
                        self.qr_grid.toggle_square(row, col)
                    return

        super().handle_touch(x, y)

    def _navigate_section(self, direction: str):
        sections_per_row = (self.qr_grid.size + self.section_size - 1) // self.section_size
        if direction == 'up' and self.current_section[0] > 0:
            self.current_section[0] -= 1
        elif direction == 'down' and self.current_section[0] < sections_per_row - 1:
            self.current_section[0] += 1
        elif direction == 'left' and self.current_section[1] > 0:
            self.current_section[1] -= 1
        elif direction == 'right' and self.current_section[1] < sections_per_row - 1:
            self.current_section[1] += 1

    def _toggle_size(self):
        """Cycle through 21 -> 25 -> 29 -> 21"""
        sizes = [21, 25, 29]
        current_idx = sizes.index(self.qr_grid.size) if self.qr_grid.size in sizes else 0
        new_size = sizes[(current_idx + 1) % len(sizes)]
        try:
            self.qr_grid = QRGrid(size=new_size)
            self.current_section = [0, 0]
            self.size_btn.text = f"{new_size}x{new_size}"

            # Re-encode stored words into the new grid size
            if self._loaded_words:
                self._encode_words_to_grid(self._loaded_words)
        except Exception:
            pass

    def _go_to_preview(self):
        """Go to preview screen with current QR grid"""
        if self.manager:
            preview = self.manager.screens.get('preview')
            if preview:
                preview.set_qr_data(self.qr_grid)
            self.goto_screen('preview')

    def _encode_words_to_grid(self, words):
        """Encode seed words into the current QR grid using qrcode library"""
        try:
            from qr.seedqr import encode_standard
            digit_stream = encode_standard(words)

            import qrcode
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=1, border=0
            )
            qr.add_data(digit_stream)
            qr.make(fit=True)

            matrix = qr.get_matrix()
            for i, row in enumerate(matrix):
                for j, cell in enumerate(row):
                    if i < self.qr_grid.size and j < self.qr_grid.size:
                        self.qr_grid.set_square(i, j, 1 if cell else 0)
        except Exception:
            pass

    def load_from_words(self, words):
        """Load QR grid from seed words"""
        try:
            self._loaded_words = list(words)

            # Set grid size based on word count
            if len(words) <= 12:
                new_size = 25  # 12-word Standard SeedQR = 25x25
            else:
                new_size = 29  # 24-word Standard SeedQR = 29x29

            self.qr_grid = QRGrid(size=new_size)
            self.current_section = [0, 0]
            self.size_btn.text = f"{new_size}x{new_size}"

            self._encode_words_to_grid(words)

        except Exception:
            pass

    def goto_screen(self, screen_name: str):
        if self.manager:
            self.manager.goto(screen_name)
