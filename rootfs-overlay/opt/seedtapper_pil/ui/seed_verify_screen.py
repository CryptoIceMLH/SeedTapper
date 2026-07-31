"""
Seed Verification Screen - Step 2: Display decoded QR + word list for verification
Shows regenerated QR code (format-correct), detected format, word count, and all words
"""

from .app import Screen
from .widgets import Label, Button, Color, get_font
from config import COLOR_PRIMARY, COLOR_TEXT, DISPLAY_WIDTH, DISPLAY_HEIGHT
from PIL import Image, ImageDraw
from qr.seedqr import SeedQRType

try:
    from qr.seedqr import encode_for_format
    import qrcode
    HAS_QRCODE = True
except ImportError:
    HAS_QRCODE = False


class SeedVerifyScreen(Screen):
    """Step 2: Verify decoded seed - QR preview + word grid"""

    def __init__(self):
        super().__init__()
        self.seed_result = None
        self.qr_image = None
        self.fingerprint = None
        self._create_ui()

    def _create_ui(self):
        # Title
        self.widgets.append(Label(
            x=0, y=10, width=DISPLAY_WIDTH, height=50,
            text="Verify Seed",
            color=Color(COLOR_PRIMARY),
            font_size=48, halign="center", bold=True
        ))

        # Format + word count on one line (left: format, right: word count)
        self.format_label = Label(
            x=40, y=65, width=DISPLAY_WIDTH // 2 - 40, height=35,
            text="",
            color=Color("#AAAAAA"),
            font_size=28, halign="left"
        )
        self.widgets.append(self.format_label)

        self.word_count_label = Label(
            x=DISPLAY_WIDTH // 2, y=65, width=DISPLAY_WIDTH // 2 - 40, height=35,
            text="",
            color=Color(COLOR_PRIMARY),
            font_size=28, halign="right", bold=True
        )
        self.widgets.append(self.word_count_label)

        # Fingerprint label
        self.fp_label = Label(
            x=40, y=540, width=DISPLAY_WIDTH - 80, height=25,
            text="",
            color=Color("#FFD700"),
            font_size=20, halign="left"
        )
        self.widgets.append(self.fp_label)

        # Instruction
        self.instruction_label = Label(
            x=0, y=570, width=DISPLAY_WIDTH, height=30,
            text="Verify QR and words are correct before continuing",
            color=Color("#888888"),
            font_size=22, halign="center"
        )
        self.widgets.append(self.instruction_label)

        # Bottom buttons
        btn_y = DISPLAY_HEIGHT - 65

        self.widgets.append(Button(
            x=30, y=btn_y, width=150, height=55,
            text="< Home",
            bg_color=Color("#808080"),
            font_size=28, corner_radius=8,
            on_press=lambda: self.goto_screen('home')
        ))

        self.widgets.append(Button(
            x=200, y=btn_y, width=180, height=55,
            text="Rescan",
            bg_color=Color("#606060"),
            font_size=28, corner_radius=8,
            on_press=lambda: self.goto_screen('qr_scanner')
        ))

        self.widgets.append(Button(
            x=DISPLAY_WIDTH - 300, y=btn_y, width=270, height=55,
            text="Continue >>",
            bg_color=Color("#28a745"),
            font_size=32, corner_radius=8,
            on_press=lambda: self._proceed()
        ))

    def set_seed_data(self, seed_result):
        """Set decoded seed data from QR scanner or text entry"""
        self.seed_result = seed_result
        # Derive fingerprint
        self.fingerprint = None
        if seed_result and seed_result.is_valid:
            try:
                from qr.fingerprint import get_fingerprint
                self.fingerprint = get_fingerprint(seed_result.words)
            except Exception:
                pass
        self._update_display()

    def _update_display(self):
        if not self.seed_result or not self.seed_result.is_valid:
            self.format_label.text = "No valid seed data"
            self.word_count_label.text = ""
            self.qr_image = None
            self.fp_label.text = ""
            return

        format_names = {
            SeedQRType.STANDARD: "Standard SeedQR",
            SeedQRType.COMPACT: "Compact SeedQR",
            SeedQRType.MNEMONIC: "Mnemonic Phrase"
        }
        fmt = format_names.get(self.seed_result.format, "Unknown")
        self.format_label.text = f"Format: {fmt}"
        self.word_count_label.text = f"{self.seed_result.word_count} Word Seed"

        # Show fingerprint
        if self.fingerprint:
            self.fp_label.text = f"Wallet Fingerprint: {self.fingerprint}"
        else:
            self.fp_label.text = "Fingerprint: (embit not available)"

        # Generate format-correct QR preview (photocopier fix)
        self._generate_qr_image()

    def _generate_qr_image(self):
        """Generate QR code image using the SAME format as scanned (not always Standard)"""
        if not self.seed_result or not self.seed_result.is_valid or not HAS_QRCODE:
            self.qr_image = None
            return

        try:
            # encode_for_format preserves Compact vs Standard format
            data, qr_size = encode_for_format(
                self.seed_result.words, self.seed_result.format
            )

            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10, border=2
            )
            qr.add_data(data)
            qr.make(fit=True)
            self.qr_image = qr.make_image(fill_color="black", back_color="white")
        except Exception as e:
            self.qr_image = None
            self.instruction_label.text = f"QR generation error: {str(e)[:60]}"

    def render(self, canvas: Image.Image):
        super().render(canvas)

        if not self.seed_result or not self.seed_result.is_valid:
            return

        draw = ImageDraw.Draw(canvas)
        words = self.seed_result.words
        word_count = len(words)
        is_24 = word_count > 12

        # --- Left side: QR code preview ---
        # QR gets ~55% of width, words get ~45%
        qr_display_size = 340 if is_24 else 380
        qr_x = 40
        qr_y = 115

        if self.qr_image:
            qr_resized = self.qr_image.resize(
                (qr_display_size, qr_display_size), Image.Resampling.NEAREST
            )
            if qr_resized.mode != 'RGB':
                qr_resized = qr_resized.convert('RGB')
            canvas.paste(qr_resized, (qr_x, qr_y))

            # Orange border around QR
            draw.rectangle(
                [qr_x - 4, qr_y - 4,
                 qr_x + qr_display_size + 4, qr_y + qr_display_size + 4],
                outline=(247, 147, 26), width=3
            )
        else:
            # Placeholder if QR generation failed
            draw.rectangle(
                [qr_x, qr_y, qr_x + qr_display_size, qr_y + qr_display_size],
                outline=(100, 100, 100), width=2
            )
            font = get_font(24)
            draw.text((qr_x + 60, qr_y + qr_display_size // 2 - 12), "QR Preview",
                      fill=(100, 100, 100), font=font)

        # QR size label under QR
        if self.seed_result:
            fmt = self.seed_result.format
            if fmt == SeedQRType.COMPACT:
                size_text = f"{'21x21' if word_count <= 12 else '25x25'} modules"
            else:
                size_text = f"{'25x25' if word_count <= 12 else '29x29'} modules"
            font_small = get_font(20)
            text_w = draw.textlength(size_text, font=font_small)
            draw.text(
                (qr_x + (qr_display_size - text_w) // 2, qr_y + qr_display_size + 10),
                size_text, fill=(150, 150, 150), font=font_small
            )

        # --- Right side: Word grid ---
        # Word grid starts right of QR, compact sizing
        grid_left = qr_x + qr_display_size + 30
        grid_top = 115
        grid_right = DISPLAY_WIDTH - 20
        grid_bottom = 555

        if is_24:
            # 24 words: 3 columns x 8 rows, small font
            cols = 3
            rows = 8
            font_num = get_font(13, bold=True)
            font_word = get_font(15, bold=True)
        else:
            # 12 words: 2 columns x 6 rows, medium font
            cols = 2
            rows = 6
            font_num = get_font(15, bold=True)
            font_word = get_font(18, bold=True)

        col_w = (grid_right - grid_left) // cols
        row_h = (grid_bottom - grid_top) // rows

        for i, word in enumerate(words):
            col = i // rows
            row = i % rows

            x = grid_left + col * col_w
            y = grid_top + row * row_h

            # Number
            num_text = f"{i + 1}."
            draw.text((x + 2, y + 3), num_text, fill=(150, 150, 150), font=font_num)

            # Word
            num_offset = 28 if is_24 else 32
            draw.text((x + num_offset, y + 2), word, fill=(255, 255, 255), font=font_word)

            # Subtle separator line
            if row < rows - 1:
                draw.line([(x + 2, y + row_h - 1), (x + col_w - 5, y + row_h - 1)],
                          fill=(40, 40, 40), width=1)

    def _proceed(self):
        """Go to mode select after verification."""
        if not (self.seed_result and self.seed_result.is_valid):
            return
        mode_select = self.manager.screens.get('mode_select')
        if mode_select:
            mode_select.set_seed_data(self.seed_result, self.fingerprint)
        self.goto_screen('mode_select')

    def goto_screen(self, screen_name: str):
        if self.manager:
            self.manager.goto(screen_name)
