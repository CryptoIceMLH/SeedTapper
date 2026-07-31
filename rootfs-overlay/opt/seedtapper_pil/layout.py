"""
Layout Engine - v2.3
Generates back-side bitmap images for laser engraving.
Handles single seed and multisig layouts with dynamic sizing.
"""

import math
from PIL import Image, ImageDraw, ImageFont
from config import (QR_EDGE_MARGIN_MM, PLATE_PRESETS,
                    MULTISIG_WORDS_MIN_MM, MULTISIG_WORDS_WARN_MM,
                    MULTISIG_DESC_ONLY_MIN_MM, SINGLE_24W_WARN_MM)


# Font helpers
def _get_font(size, bold=False):
    """Load DejaVu font at given size."""
    paths = [
        '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf' if not bold
        else '/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
        '/usr/share/fonts/TTF/DejaVuSans.ttf',
        '/usr/share/fonts/dejavu/DejaVuSans.ttf',
    ]
    for path in paths:
        try:
            return ImageFont.truetype(path, size)
        except (OSError, IOError):
            continue
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Back side layout calculations
# ---------------------------------------------------------------------------

MANDATORY_OVERHEAD_MM = 8.0  # FP row (4) + sep (0.5) + QR meta row (3) + sep (0.5)


def calculate_back_layout(plate_mm, word_count, qr_format, qr_grid_size,
                          include_words=True, is_multisig=False,
                          descriptor_text=None):
    """
    Calculate back-side layout dimensions.

    Returns dict with:
        engravable_mm: total engravable size (plate - margins)
        content_height_mm: height available for words/descriptor QR
        content_width_mm: width available
        word_columns: number of word columns (2 or 3)
        word_rows: rows per column
        word_row_height_mm: height per word row
        desc_qr_size_mm: descriptor QR size (multisig only, 0 otherwise)
        word_area_width_mm: width for word area
        warning: warning message or None
        blocked: True if layout is impossible
    """
    margin = QR_EDGE_MARGIN_MM
    engravable = plate_mm - 2 * margin
    content_height = engravable - MANDATORY_OVERHEAD_MM
    content_width = engravable

    result = {
        'engravable_mm': engravable,
        'content_height_mm': content_height,
        'content_width_mm': content_width,
        'word_columns': 0,
        'word_rows': 0,
        'word_row_height_mm': 0,
        'desc_qr_size_mm': 0,
        'word_area_width_mm': content_width,
        'warning': None,
        'blocked': False,
    }

    if is_multisig and include_words:
        # Check plate minimum
        if plate_mm < MULTISIG_WORDS_MIN_MM:
            result['blocked'] = True
            result['warning'] = (
                f"Plate too small for descriptor QR + words "
                f"(need {MULTISIG_WORDS_MIN_MM}mm+, have {plate_mm}mm)"
            )
            return result

        # Descriptor QR: as large as possible (square, limited by height)
        # Words: single column beside it
        gap = 2.0
        desc_qr = content_height
        word_width = content_width - desc_qr - gap

        # If words don't fit beside full-height QR, shrink QR
        min_word_col_mm = 12.0
        if word_width < min_word_col_mm:
            desc_qr = content_width - min_word_col_mm - gap
            word_width = min_word_col_mm

        result['desc_qr_size_mm'] = desc_qr
        result['word_area_width_mm'] = word_width

        columns = 1
        rows_per_col = word_count
        row_height = content_height / rows_per_col

        result['word_columns'] = columns
        result['word_rows'] = rows_per_col
        result['word_row_height_mm'] = row_height

    elif is_multisig and not include_words:
        # Descriptor QR fills full content area
        if plate_mm < MULTISIG_DESC_ONLY_MIN_MM:
            result['blocked'] = True
            result['warning'] = (
                f"Plate too small for descriptor QR "
                f"(need {MULTISIG_DESC_ONLY_MIN_MM}mm+, have {plate_mm}mm)"
            )
            return result
        desc_qr = min(content_height, content_width)
        result['desc_qr_size_mm'] = desc_qr
        result['word_area_width_mm'] = 0

    elif include_words:
        # Single seed: words fill full width
        # 12 words: always 2 columns (wider cols = bigger font, tighter rows)
        # 24 words: 3 columns when width allows (reduces rows from 12 to 8)
        columns = 3 if (word_count > 12 and content_width >= 40) else 2
        rows_per_col = math.ceil(word_count / columns)
        row_height = content_height / rows_per_col

        result['word_columns'] = columns
        result['word_rows'] = rows_per_col
        result['word_row_height_mm'] = row_height

        if word_count == 24 and plate_mm < SINGLE_24W_WARN_MM:
            result['warning'] = "Tight fit — 24 words on small plate"

    return result


# ---------------------------------------------------------------------------
# Back side image generation
# ---------------------------------------------------------------------------

def generate_back_side_image(plate_mm, fingerprint, notes, qr_format,
                             qr_grid_size, word_count, words=None,
                             include_words=True, dpi=300):
    """
    Generate back-side bitmap for single seed engraving.

    Layout:
        Row 1: FP: XXXXXXXX  |  Notes: user text
        Row 2: 21x21 CompactSeedQR - 12 words
        ---
        Content: seed words (optional)

    Args:
        plate_mm: plate size in mm
        fingerprint: 8-char hex string
        notes: user-typed notes string
        qr_format: e.g. "CompactSeedQR" or "StandardSeedQR"
        qr_grid_size: 21, 25, or 29
        word_count: 12 or 24
        words: list of seed words (required if include_words=True)
        include_words: whether to engrave words
        dpi: pixels per mm for image resolution

    Returns:
        PIL Image (mode 'L', grayscale, black text on white)
    """
    layout = calculate_back_layout(plate_mm, word_count, qr_format,
                                   qr_grid_size, include_words)

    engravable = layout['engravable_mm']
    img_size = int(engravable * dpi / 25.4)  # Convert mm to pixels at DPI

    # Use a reasonable pixel size: ~8 px/mm
    px_per_mm = img_size / engravable
    img = Image.new('L', (img_size, img_size), 255)
    draw = ImageDraw.Draw(img)

    # --- Row 1: Fingerprint + Notes (4mm tall) ---
    row1_h = int(4.0 * px_per_mm)
    fp_font = _get_font(int(row1_h * 0.8), bold=True)
    notes_font = _get_font(int(row1_h * 0.65))

    fp_text = f"FP: {fingerprint}" if fingerprint else "FP: unknown"
    fp_bbox = draw.textbbox((0, 0), fp_text, font=fp_font)
    fp_y = (row1_h - (fp_bbox[3] - fp_bbox[1])) // 2
    draw.text((int(1 * px_per_mm), fp_y), fp_text, fill=0, font=fp_font)

    if notes:
        notes_display = notes[:30]  # Truncate if too long
        notes_str = f"Notes: {notes_display}"
        bbox = draw.textbbox((0, 0), notes_str, font=notes_font)
        tw = bbox[2] - bbox[0]
        notes_x = img_size - tw - int(1 * px_per_mm)
        notes_y = (row1_h - (bbox[3] - bbox[1])) // 2
        draw.text((notes_x, notes_y), notes_str, fill=0, font=notes_font)

    # Separator line
    sep1_y = int(4.0 * px_per_mm)
    draw.line([(0, sep1_y), (img_size, sep1_y)], fill=0, width=max(1, int(0.1 * px_per_mm)))

    # --- Row 2: QR format meta (3.5mm tall) ---
    sep2_y = int(7.5 * px_per_mm)
    row2_h = sep2_y - sep1_y
    meta_font = _get_font(int(row2_h * 0.75))
    meta_text = f"{qr_grid_size}x{qr_grid_size} {qr_format} - {word_count} words"
    meta_bbox = draw.textbbox((0, 0), meta_text, font=meta_font)
    meta_y = sep1_y + (row2_h - (meta_bbox[3] - meta_bbox[1])) // 2
    draw.text((int(1 * px_per_mm), meta_y), meta_text, fill=0, font=meta_font)

    # Separator line
    draw.line([(0, sep2_y), (img_size, sep2_y)], fill=0, width=max(1, int(0.1 * px_per_mm)))

    # --- Content area: words ---
    if include_words and words:
        content_y = int(8.0 * px_per_mm)
        content_h = img_size - content_y
        content_w = img_size

        columns = layout['word_columns']
        rows_per_col = layout['word_rows']
        col_width = content_w // columns
        row_height = content_h // rows_per_col

        # Font must fit both vertically (row height) and horizontally (column width)
        max_font_from_height = int(row_height * 0.75)
        padding = int(2 * px_per_mm)

        # Measure widest possible label to check column fit
        test_font = _get_font(max_font_from_height, bold=True)
        widest_label = f"{word_count:2d}. abandonment"
        bbox = draw.textbbox((0, 0), widest_label, font=test_font)
        label_width = bbox[2] - bbox[0]

        if label_width > col_width - padding:
            scale = (col_width - padding) / label_width
            word_font_size = max(8, int(max_font_from_height * scale))
        else:
            word_font_size = max_font_from_height

        word_font = _get_font(word_font_size, bold=True)

        for idx, word in enumerate(words[:word_count]):
            col = idx // rows_per_col
            row = idx % rows_per_col
            x = col * col_width + int(1 * px_per_mm)
            y = content_y + row * row_height + int(row_height * 0.15)

            label = f"{idx + 1:2d}. {word}"
            draw.text((x, y), label, fill=0, font=word_font)

    return img


def generate_multisig_back_image(plate_mm, fingerprint, notes, qr_format,
                                  qr_grid_size, word_count, words=None,
                                  include_words=True, descriptor_qr_image=None,
                                  dpi=300):
    """
    Generate back-side bitmap for multisig engraving.

    Layout:
        Row 1: FP: XXXXXXXX  |  Notes: Multisig 2of3
        Row 2: 21x21 CompactSeedQR - 12 words
        ---
        Content: [Descriptor QR left] | [Words right] (if include_words)
                 [Descriptor QR centered]              (if not)

    Args:
        Same as generate_back_side_image, plus:
        descriptor_qr_image: PIL Image of the wallet descriptor QR code

    Returns:
        PIL Image (mode 'L', grayscale)
    """
    layout = calculate_back_layout(plate_mm, word_count, qr_format,
                                   qr_grid_size, include_words,
                                   is_multisig=True)

    if layout['blocked']:
        # Shouldn't reach here — UI should prevent it
        return None

    engravable = layout['engravable_mm']
    img_size = int(engravable * dpi / 25.4)
    px_per_mm = img_size / engravable
    img = Image.new('L', (img_size, img_size), 255)
    draw = ImageDraw.Draw(img)

    # --- Row 1: Fingerprint + Notes ---
    row1_h = int(4.0 * px_per_mm)
    fp_font = _get_font(int(row1_h * 0.8), bold=True)
    notes_font = _get_font(int(row1_h * 0.65))

    fp_text = f"FP: {fingerprint}" if fingerprint else "FP: unknown"
    fp_bbox = draw.textbbox((0, 0), fp_text, font=fp_font)
    fp_y = (row1_h - (fp_bbox[3] - fp_bbox[1])) // 2
    draw.text((int(1 * px_per_mm), fp_y), fp_text, fill=0, font=fp_font)

    if notes:
        notes_display = notes[:30]
        notes_str = f"Notes: {notes_display}"
        bbox = draw.textbbox((0, 0), notes_str, font=notes_font)
        tw = bbox[2] - bbox[0]
        notes_x = img_size - tw - int(1 * px_per_mm)
        notes_y = (row1_h - (bbox[3] - bbox[1])) // 2
        draw.text((notes_x, notes_y), notes_str, fill=0, font=notes_font)

    # Separator
    sep1_y = int(4.0 * px_per_mm)
    draw.line([(0, sep1_y), (img_size, sep1_y)], fill=0, width=max(1, int(0.1 * px_per_mm)))

    # --- Row 2: QR meta ---
    sep2_y = int(7.5 * px_per_mm)
    row2_h = sep2_y - sep1_y
    meta_font = _get_font(int(row2_h * 0.75))
    meta_text = f"{qr_grid_size}x{qr_grid_size} {qr_format} - {word_count} words"
    meta_bbox = draw.textbbox((0, 0), meta_text, font=meta_font)
    meta_y = sep1_y + (row2_h - (meta_bbox[3] - meta_bbox[1])) // 2
    draw.text((int(1 * px_per_mm), meta_y), meta_text, fill=0, font=meta_font)

    # Separator
    draw.line([(0, sep2_y), (img_size, sep2_y)], fill=0, width=max(1, int(0.1 * px_per_mm)))

    # --- Content area ---
    content_y = int(8.0 * px_per_mm)
    content_h = img_size - content_y
    content_w = img_size

    desc_qr_px = int(layout['desc_qr_size_mm'] * px_per_mm)

    if include_words and words:
        # Left: descriptor QR, Right: words
        gap_px = int(2.0 * px_per_mm)

        # Paste descriptor QR (left side, with small margin)
        qr_margin = int(0.5 * px_per_mm)
        if descriptor_qr_image and desc_qr_px > 0:
            qr_resized = descriptor_qr_image.resize((desc_qr_px, desc_qr_px),
                                                      Image.Resampling.NEAREST)
            if qr_resized.mode != 'L':
                qr_resized = qr_resized.convert('L')
            # Center vertically in content area
            qr_y = content_y + (content_h - desc_qr_px) // 2
            img.paste(qr_resized, (qr_margin, qr_y))

        # Right: words
        word_x_start = desc_qr_px + gap_px
        word_area_w = content_w - word_x_start

        columns = layout['word_columns']
        rows_per_col = layout['word_rows']
        col_width = word_area_w // columns
        row_height = content_h // rows_per_col

        # Font must fit both vertically (row height) and horizontally (column width)
        max_font_from_height = int(row_height * 0.75)
        padding = int(2 * px_per_mm)

        test_font = _get_font(max_font_from_height, bold=True)
        widest_label = f"{word_count:2d}. abandonment"
        bbox = draw.textbbox((0, 0), widest_label, font=test_font)
        label_width = bbox[2] - bbox[0]

        if label_width > col_width - padding:
            scale = (col_width - padding) / label_width
            word_font_size = max(8, int(max_font_from_height * scale))
        else:
            word_font_size = max_font_from_height

        word_font = _get_font(word_font_size, bold=True)

        for idx, word in enumerate(words[:word_count]):
            col = idx // rows_per_col
            row = idx % rows_per_col
            x = word_x_start + col * col_width + int(0.5 * px_per_mm)
            y = content_y + row * row_height + int(row_height * 0.15)

            label = f"{idx + 1:2d}. {word}"
            draw.text((x, y), label, fill=0, font=word_font)
    else:
        # Descriptor QR only — centered in content area
        if descriptor_qr_image and desc_qr_px > 0:
            qr_resized = descriptor_qr_image.resize((desc_qr_px, desc_qr_px),
                                                      Image.Resampling.NEAREST)
            if qr_resized.mode != 'L':
                qr_resized = qr_resized.convert('L')
            qr_x = (content_w - desc_qr_px) // 2
            qr_y = content_y + (content_h - desc_qr_px) // 2
            img.paste(qr_resized, (qr_x, qr_y))

    return img


# ---------------------------------------------------------------------------
# Legacy layout calculation (v1.x compat — used by preflight/preview)
# ---------------------------------------------------------------------------

def calculate_layout(plate_mm, qr_grid_size, word_count, engrave_mode):
    """
    Calculate layout for engraving on a plate.
    v2.0: Front is always QR, back is always metadata.
    Kept for pipeline compatibility.
    """
    margin = QR_EDGE_MARGIN_MM
    usable = plate_mm - 2 * margin

    if engrave_mode == 'qr':
        qr_mm = usable
        module_mm = qr_mm / qr_grid_size
        return {
            'mode': 'qr_only',
            'qr_size_mm': qr_mm,
            'qr_x_offset': 0,
            'qr_y_offset': 0,
            'word_size_mm': 0,
            'word_x_offset': 0,
            'word_y_offset': 0,
            'module_mm': module_mm,
            'description': f"QR {qr_grid_size}x{qr_grid_size} at {qr_mm:.1f}mm (module {module_mm:.2f}mm)",
            'fits': True,
        }

    if engrave_mode == 'words':
        return {
            'mode': 'words_only',
            'qr_size_mm': 0,
            'qr_x_offset': 0,
            'qr_y_offset': 0,
            'word_size_mm': usable,
            'word_x_offset': 0,
            'word_y_offset': 0,
            'module_mm': 0,
            'description': f"{word_count} words at {usable:.1f}mm",
            'fits': True,
        }

    # BOTH mode: v2.0 uses front/back for all plates
    qr_mm = usable
    module_mm = qr_mm / qr_grid_size
    return {
        'mode': 'front_back',
        'qr_size_mm': qr_mm,
        'qr_x_offset': 0,
        'qr_y_offset': 0,
        'word_size_mm': usable,
        'word_x_offset': 0,
        'word_y_offset': 0,
        'module_mm': module_mm,
        'description': (
            f"Front & Back on {plate_mm}mm plate\n"
            f"Front: QR {qr_mm:.1f}mm  |  Back: Metadata {usable:.1f}mm\n"
            f"Module: {module_mm:.2f}mm  (flip plate between)"
        ),
        'fits': True,
    }
