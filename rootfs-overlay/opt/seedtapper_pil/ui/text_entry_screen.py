"""
Text Entry Screen - Word-by-word BIP-39 seed phrase entry
Guided entry: Word 1 of 12/24 with numbered grid display
BIP-39 autocomplete suggestions as you type
"""

from .app import Screen
from .widgets import Label, Button, Color, get_font
from config import COLOR_PRIMARY, COLOR_TEXT, COLOR_SECONDARY, DISPLAY_WIDTH, DISPLAY_HEIGHT
from PIL import Image, ImageDraw


class TextEntryScreen(Screen):
    def __init__(self):
        super().__init__()
        self.word_count = 12  # 12 or 24
        self.words = []  # List of entered words
        self.current_index = 0  # Which word slot we're on (0-based)
        self.entered_text = ""  # Current typing buffer
        self.error_msg = ""  # Validation message

        # Load BIP-39 wordlist once
        self._bip39_words = []
        self._bip39_set = set()
        try:
            from qr.seedqr import _load_wordlist
            self._bip39_words = sorted(_load_wordlist())
            self._bip39_set = set(self._bip39_words)
        except Exception:
            pass

        # Autocomplete state
        self._suggestions = []  # Current matching words
        self._suggestion_rects = []  # Touch targets for suggestions
        self._max_suggestions = 6  # Max shown at once

        # QWERTY keyboard layout (lowercase for BIP-39)
        self.keyboard_rows = [
            ['q', 'w', 'e', 'r', 't', 'y', 'u', 'i', 'o', 'p'],
            ['a', 's', 'd', 'f', 'g', 'h', 'j', 'k', 'l'],
            ['z', 'x', 'c', 'v', 'b', 'n', 'm']
        ]

        self.key_width = 108
        self.key_height = 72
        self.keyboard_start_y = 380

        # Word grid tap targets (built each render)
        self.word_grid_rects = []

        self._create_ui()

    def _create_ui(self):
        padding = 15

        # Title
        self.title_label = Label(
            x=padding, y=8,
            width=400, height=45,
            text="Enter Seed Words",
            color=Color(COLOR_PRIMARY),
            font_size=38, halign="left", valign="middle", bold=True
        )
        self.widgets.append(self.title_label)

        # 12 Words button
        self.btn_12 = Button(
            x=680, y=8, width=150, height=45,
            text="12 Words",
            bg_color=Color("#28a745"),
            font_size=26, corner_radius=8,
            on_press=lambda: self._set_word_count(12)
        )
        self.widgets.append(self.btn_12)

        # 24 Words button
        self.btn_24 = Button(
            x=845, y=8, width=150, height=45,
            text="24 Words",
            bg_color=Color("#555555"),
            font_size=26, corner_radius=8,
            on_press=lambda: self._set_word_count(24)
        )
        self.widgets.append(self.btn_24)

        # Progress label
        self.progress_label = Label(
            x=1020, y=8,
            width=240, height=45,
            text="0 / 12",
            color=Color("#AAAAAA"),
            font_size=28, halign="right", valign="middle"
        )
        self.widgets.append(self.progress_label)

        # Current word prompt: "Word 3 of 12:"
        self.prompt_label = Label(
            x=30, y=250,
            width=320, height=40,
            text="Word 1 of 12:",
            color=Color(COLOR_PRIMARY),
            font_size=34, halign="left", valign="middle", bold=True
        )
        self.widgets.append(self.prompt_label)

        # Current typed text (large)
        self.typed_label = Label(
            x=360, y=245,
            width=500, height=48,
            text="_",
            color=Color(COLOR_TEXT),
            font_size=44, halign="left", valign="middle", bold=True
        )
        self.widgets.append(self.typed_label)

        # Error/info message
        self.error_label = Label(
            x=30, y=295,
            width=DISPLAY_WIDTH - 60, height=30,
            text="",
            color=Color("#FF4444"),
            font_size=22, halign="center", valign="middle"
        )
        self.widgets.append(self.error_label)

        # Bottom buttons
        btn_y = DISPLAY_HEIGHT - 62

        back_btn = Button(
            x=15, y=btn_y, width=140, height=52,
            text="< Back",
            bg_color=Color("#808080"),
            font_size=28, corner_radius=8,
            on_press=lambda: self.goto_screen('home')
        )
        self.widgets.append(back_btn)

        clear_btn = Button(
            x=170, y=btn_y, width=120, height=52,
            text="Clear",
            bg_color=Color("#DD0000"),
            font_size=26, corner_radius=8,
            on_press=lambda: self._clear_all()
        )
        self.widgets.append(clear_btn)

        # DEL button
        del_btn = Button(
            x=305, y=btn_y, width=100, height=52,
            text="DEL",
            bg_color=Color("#AA4400"),
            font_size=28, corner_radius=8,
            on_press=lambda: self._handle_backspace()
        )
        self.widgets.append(del_btn)

        # NEXT button (confirms current word, moves to next)
        self.next_btn = Button(
            x=880, y=btn_y, width=180, height=52,
            text="NEXT >>",
            bg_color=Color("#28a745"),
            font_size=30, corner_radius=8,
            on_press=lambda: self._handle_next()
        )
        self.widgets.append(self.next_btn)

        # Continue button (hidden until all words entered)
        self.continue_btn = Button(
            x=880, y=btn_y, width=380, height=52,
            text="Continue >>",
            bg_color=Color("#28a745"),
            font_size=30, corner_radius=8,
            on_press=lambda: self._handle_done()
        )
        self.continue_btn.visible = False
        self.widgets.append(self.continue_btn)

    def on_enter(self):
        """Reset state when entering screen fresh"""
        if not self.words:
            self.current_index = 0
            self.entered_text = ""
            self.error_msg = ""

    def _set_word_count(self, count):
        """Switch between 12 and 24 word mode"""
        if count == self.word_count:
            return
        self.word_count = count
        if len(self.words) > count:
            self.words = self.words[:count]
        self.current_index = min(self.current_index, len(self.words))
        self.entered_text = ""
        self.error_msg = ""

    def _update_suggestions(self):
        """Update autocomplete suggestions based on current typed text"""
        if not self.entered_text or not self._bip39_words:
            self._suggestions = []
            return

        prefix = self.entered_text.lower()
        matches = [w for w in self._bip39_words if w.startswith(prefix)]

        # If exact match exists, put it first
        self._suggestions = matches[:self._max_suggestions]

    def _accept_word(self, word):
        """Accept a word (from suggestion tap or NEXT button)"""
        word = word.lower().strip()
        if not word:
            return

        if self.current_index < len(self.words):
            self.words[self.current_index] = word
        else:
            self.words.append(word)

        self.entered_text = ""
        self.error_msg = ""
        self._suggestions = []

        # Move to next slot
        if self.current_index < self.word_count - 1:
            self.current_index += 1

    def render(self, canvas: Image.Image):
        # Update 12/24 button colors
        if self.word_count == 12:
            self.btn_12.bg_color = Color("#28a745")
            self.btn_24.bg_color = Color("#555555")
        else:
            self.btn_12.bg_color = Color("#555555")
            self.btn_24.bg_color = Color("#28a745")

        # Update progress
        self.progress_label.text = f"{len(self.words)} / {self.word_count}"

        # Update prompt
        display_index = self.current_index + 1
        self.prompt_label.text = f"Word {display_index} of {self.word_count}:"

        # Update typed text
        self.typed_label.text = (self.entered_text + "_") if self.entered_text else "_"

        # Update error
        self.error_label.text = self.error_msg

        # Show Continue button only when all words filled
        all_done = len(self.words) >= self.word_count
        self.continue_btn.visible = all_done
        self.next_btn.visible = not all_done

        # Update suggestions
        self._update_suggestions()

        # Render widgets
        super().render(canvas)

        draw = ImageDraw.Draw(canvas)

        # Draw word grid
        self._draw_word_grid(draw)

        # Draw separator
        draw.line([(15, 238), (DISPLAY_WIDTH - 15, 238)], fill=(60, 60, 60), width=2)

        # Draw autocomplete suggestion bar
        self._draw_suggestions(draw)

        # Draw keyboard
        self._draw_keyboard(draw)

    def _draw_word_grid(self, draw: ImageDraw.Draw):
        """Draw numbered word grid showing all slots"""
        self.word_grid_rects = []

        grid_y = 58
        cols = 4
        col_width = (DISPLAY_WIDTH - 40) // cols

        if self.word_count == 12:
            row_height = 38
        else:
            row_height = 28  # Tighter for 24 words

        num_font = get_font(20)
        word_font = get_font(22, bold=True)
        empty_font = get_font(20)

        for idx in range(self.word_count):
            col = idx % cols
            row = idx // cols
            x = 20 + col * col_width
            y = grid_y + row * row_height

            self.word_grid_rects.append((x, y, col_width - 10, row_height - 2, idx))

            is_current = (idx == self.current_index)

            # Highlight current slot
            if is_current:
                draw.rounded_rectangle(
                    [x - 2, y - 1, x + col_width - 12, y + row_height - 3],
                    radius=4, fill=(40, 40, 20), outline=(247, 147, 26), width=2
                )

            # Word number
            num_text = f"{idx + 1}."
            num_color = (247, 147, 26) if is_current else (120, 120, 120)
            draw.text((x + 4, y + 2), num_text, fill=num_color, font=num_font)

            # Word or placeholder
            if idx < len(self.words):
                word = self.words[idx]
                word_color = (247, 200, 80) if is_current else (255, 255, 255)
                draw.text((x + 40, y + 1), word, fill=word_color, font=word_font)
            elif is_current and self.entered_text:
                draw.text((x + 40, y + 1), self.entered_text + "_",
                         fill=(247, 147, 26), font=word_font)
            else:
                draw.text((x + 40, y + 3), "___", fill=(60, 60, 60), font=empty_font)

    def _draw_suggestions(self, draw: ImageDraw.Draw):
        """Draw autocomplete suggestion bar between input and keyboard"""
        self._suggestion_rects = []

        if not self._suggestions:
            return

        bar_y = 330
        bar_height = 44
        padding = 15
        font = get_font(26, bold=True)

        # Draw suggestion background bar
        draw.rectangle(
            [0, bar_y, DISPLAY_WIDTH, bar_y + bar_height],
            fill=(25, 25, 35)
        )

        # Calculate button positions
        x = padding
        for word in self._suggestions:
            # Measure text width
            bbox = draw.textbbox((0, 0), word, font=font)
            tw = bbox[2] - bbox[0]
            btn_w = tw + 30  # padding

            if x + btn_w > DISPLAY_WIDTH - padding:
                break  # Don't overflow

            # Draw suggestion pill
            is_exact = (word == self.entered_text.lower())
            if is_exact:
                pill_color = (40, 167, 69)  # Green for exact match
                text_color = (255, 255, 255)
            else:
                pill_color = (55, 55, 70)
                text_color = (200, 200, 200)

            draw.rounded_rectangle(
                [x, bar_y + 4, x + btn_w, bar_y + bar_height - 4],
                radius=6, fill=pill_color, outline=(100, 100, 120), width=1
            )
            draw.text((x + 15, bar_y + 8), word, fill=text_color, font=font)

            self._suggestion_rects.append((x, bar_y, btn_w, bar_height, word))
            x += btn_w + 8

        # Show match count if more results
        if len(self._suggestions) < len([w for w in self._bip39_words if w.startswith(self.entered_text.lower())]):
            count_font = get_font(18)
            total = len([w for w in self._bip39_words if w.startswith(self.entered_text.lower())])
            count_text = f"+{total - len(self._suggestions)} more"
            draw.text((x + 5, bar_y + 12), count_text, fill=(120, 120, 140), font=count_font)

    def _draw_keyboard(self, draw: ImageDraw.Draw):
        """Draw QWERTY keyboard"""
        key_font = get_font(30, bold=True)

        for row_idx, row in enumerate(self.keyboard_rows):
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

                display_char = key.upper()
                bbox = draw.textbbox((0, 0), display_char, font=key_font)
                tw = bbox[2] - bbox[0]
                th = bbox[3] - bbox[1]
                text_x = x + (self.key_width - tw) // 2
                text_y = y + (self.key_height - th) // 2
                draw.text((text_x, text_y), display_char, fill=(255, 255, 255), font=key_font)

    def handle_touch(self, x: int, y: int):
        """Handle touches on keyboard, suggestions, word grid, and buttons"""
        # Check suggestion taps first
        for sx, sy, sw, sh, word in self._suggestion_rects:
            if sx <= x <= sx + sw and sy <= y <= sy + sh:
                self._accept_word(word)
                return

        # Check word grid taps (to select/edit a word)
        for gx, gy, gw, gh, idx in self.word_grid_rects:
            if gx <= x <= gx + gw and gy <= y <= gy + gh:
                self._tap_word_slot(idx)
                return

        # Check keyboard
        for row_idx, row in enumerate(self.keyboard_rows):
            keys_in_row = len(row)
            row_width = keys_in_row * self.key_width
            start_x = (DISPLAY_WIDTH - row_width) // 2
            key_y = self.keyboard_start_y + row_idx * (self.key_height + 6)

            for key_idx, key in enumerate(row):
                key_x = start_x + key_idx * self.key_width

                if (key_x <= x <= key_x + self.key_width and
                        key_y <= y <= key_y + self.key_height):
                    self.entered_text += key
                    self.error_msg = ""
                    return

        # Check widget buttons
        super().handle_touch(x, y)

    def _tap_word_slot(self, idx):
        """Tap a word slot to jump to it for editing"""
        if idx < len(self.words):
            # Put existing word back for editing
            self.entered_text = self.words[idx]
            self.current_index = idx
            self.error_msg = ""
        elif idx == len(self.words):
            # Tap next empty slot
            self.current_index = idx
            self.entered_text = ""
            self.error_msg = ""

    def _handle_backspace(self):
        """Delete last character or go back to previous word"""
        if self.entered_text:
            self.entered_text = self.entered_text[:-1]
        elif self.current_index > 0 and self.current_index <= len(self.words):
            self.current_index -= 1
            if self.current_index < len(self.words):
                self.entered_text = self.words.pop(self.current_index)
        self.error_msg = ""

    def _handle_next(self):
        """Confirm current word and move to next slot"""
        if not self.entered_text:
            return

        word = self.entered_text.lower().strip()
        if not word:
            return

        # Validate against BIP-39 wordlist
        if self._bip39_set and word not in self._bip39_set:
            # Check if there's exactly one match - auto-complete it
            matches = [w for w in self._bip39_words if w.startswith(word)]
            if len(matches) == 1:
                word = matches[0]
            else:
                self.error_msg = f'"{word}" is not a BIP-39 word'
                return

        self._accept_word(word)

    def _clear_all(self):
        """Clear all entered words"""
        self.words = []
        self.current_index = 0
        self.entered_text = ""
        self.error_msg = ""

    def _validate_words(self):
        """Validate BIP-39 words. Returns True if valid."""
        if len(self.words) < self.word_count:
            self.error_msg = f"Need {self.word_count} words, have {len(self.words)}"
            return False

        if self._bip39_set:
            invalid = []
            for i, w in enumerate(self.words[:self.word_count]):
                if w.lower() not in self._bip39_set:
                    invalid.append(f"#{i+1}")
            if invalid:
                self.error_msg = f"Invalid BIP-39: words {', '.join(invalid[:4])}"
                return False

        return True

    def _handle_done(self):
        """Words done - build SeedQRResult and go to seed_verify"""
        if not self._validate_words():
            return

        if self.manager:
            from qr.seedqr import SeedQRResult, SeedQRType
            # Manual entry defaults to Standard format
            result = SeedQRResult()
            result.success = True
            result.format = SeedQRType.STANDARD
            result.words = self.words[:self.word_count]
            result.word_count = len(result.words)
            result.raw_data = None
            seed_verify = self.manager.screens.get('seed_verify')
            if seed_verify:
                seed_verify.set_seed_data(result)
            self.goto_screen('seed_verify')

    def goto_screen(self, screen_name: str):
        if self.manager:
            self.manager.goto(screen_name)
