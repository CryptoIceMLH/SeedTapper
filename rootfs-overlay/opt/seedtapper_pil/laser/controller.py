"""
Laser Controller - Commarker B4 Fiber Laser via galvoplotter
Controls BJJCZ LMC fiber laser controller through USB
Supports both real hardware and mock mode for development
Multi-pass deep engraving with hatch angle rotation
"""
import time
import os
import math

# Patch ctypes.util.find_library for minimal buildroot systems
# Without ldconfig/ld/gcc, find_library("usb-1.0") returns None even though
# libusb-1.0.so exists in /usr/lib/. This makes PyUSB fail with "No backend".
import ctypes.util
_orig_find_library = ctypes.util.find_library
def _patched_find_library(name):
    result = _orig_find_library(name)
    if result:
        return result
    # Fallback: check common paths directly
    for prefix in ('/usr/lib', '/lib', '/usr/local/lib'):
        for pattern in (f'lib{name}.so', f'{name}.so'):
            path = os.path.join(prefix, pattern)
            if os.path.exists(path):
                return path
    return None
ctypes.util.find_library = _patched_find_library


# Hatch angle rotation for multi-pass deep engraving
# Each pass uses the next angle to create flat-bottomed trenches
HATCH_ANGLES = [0, 45, 90, 135]


class LaserController:
    """
    Commarker B4 20W Fiber Laser Controller
    - 110x110mm or 200x200mm work area (switchable lens)
    - BJJCZ LMC controller board
    - Galvo mirror system (up to 15,000 mm/s)
    - USB connection via galvoplotter library
    - Multi-pass deep engraving with rotating hatch angles
    """

    def __init__(self, config_file=None, work_area_mm=134):
        self.connected = False
        self.mock_mode = True
        self.controller = None
        self.abort_requested = False
        self.work_area_mm = work_area_mm

        # Coordinate conversion: galvoplotter uses hex coords
        self.COORD_MIN = 0x0000
        self.COORD_MAX = 0xFFFF
        self.COORD_CENTER = 0x8000

        # Find config file
        if config_file is None:
            path = "/opt/seedtapper_pil/laser/commarker_b4.json"
            if os.path.exists(path):
                config_file = path

        try:
            from galvo.controller import GalvoController

            if config_file and not os.path.exists(config_file):
                config_file = None

            self.controller = GalvoController(config_file)

            # Single USB probe - bypass galvoplotter's 10-retry connect_if_needed() loop
            # USBConnection.open() is a single attempt: >= 0 success, < 0 failure
            try:
                from galvo.usb_connection import USBConnection
                conn = USBConnection()
                result = conn.open(self.controller._machine_index)
                if result >= 0:
                    self.controller.connection = conn
                    self.connected = True
                    self.mock_mode = False
                    self.controller.init_laser()
                else:
                    self.controller = None
            except Exception:
                self.controller = None

        except ImportError:
            pass
        except Exception:
            pass

    def mm_to_hex(self, x_mm, y_mm):
        """Convert millimeter coordinates to hexadecimal galvo coordinates"""
        half_area = self.work_area_mm / 2.0
        x_mm = max(-half_area, min(half_area, x_mm))
        y_mm = max(-half_area, min(half_area, y_mm))
        x_hex = int(self.COORD_CENTER + (-x_mm / half_area) * (self.COORD_CENTER - self.COORD_MIN))
        y_hex = int(self.COORD_CENTER + (y_mm / half_area) * (self.COORD_CENTER - self.COORD_MIN))
        return (x_hex, y_hex)

    def get_status(self):
        """Get laser connection status"""
        if self.mock_mode:
            return f"Mock Mode ({self.work_area_mm}x{self.work_area_mm}mm)"
        elif self.connected:
            return f"Connected - Commarker B4 ({self.work_area_mm}x{self.work_area_mm}mm)"
        else:
            return "Not Connected"

    def abort(self):
        """Emergency stop - abort current operation"""
        self.abort_requested = True
        if not self.mock_mode and self.controller:
            try:
                self.controller.abort()
            except:
                pass
    def reset_abort(self):
        """Reset abort flag for next operation"""
        self.abort_requested = False

    # ------------------------------------------------------------------
    # Fill helpers for hatch angle rotation
    # ------------------------------------------------------------------

    def _fill_square_lines(self, x_mm, y_mm, square_size, hatch_mm, angle_deg):
        """
        Generate fill lines for a square at a given hatch angle.

        Returns list of (start_mm, end_mm) tuples where each is (x, y).
        Lines are in serpentine order (alternating direction).

        Args:
            x_mm, y_mm: Top-left corner of square in mm
            square_size: Side length in mm
            hatch_mm: Spacing between parallel lines
            angle_deg: Hatch angle in degrees (0, 45, 90, 135)
        """
        lines = []

        if angle_deg == 0:
            # Horizontal lines: left-right, stepping down
            num_lines = max(3, int(math.ceil(square_size / hatch_mm)))
            for i in range(num_lines):
                t = i / max(1, num_lines - 1)
                y_line = y_mm - t * square_size
                if i % 2 == 0:
                    lines.append(((x_mm, y_line), (x_mm + square_size, y_line)))
                else:
                    lines.append(((x_mm + square_size, y_line), (x_mm, y_line)))

        elif angle_deg == 90:
            # Vertical lines: top-bottom, stepping right
            num_lines = max(3, int(math.ceil(square_size / hatch_mm)))
            for i in range(num_lines):
                t = i / max(1, num_lines - 1)
                x_line = x_mm + t * square_size
                if i % 2 == 0:
                    lines.append(((x_line, y_mm), (x_line, y_mm - square_size)))
                else:
                    lines.append(((x_line, y_mm - square_size), (x_line, y_mm)))

        elif angle_deg == 45:
            # Diagonal lines from bottom-left to top-right
            # Lines perpendicular spacing = hatch_mm
            # Need to cover the square diagonal = square_size * sqrt(2)
            diag = square_size * math.sqrt(2)
            num_lines = max(3, int(math.ceil(diag / hatch_mm)))
            cx = x_mm + square_size / 2.0
            cy = y_mm - square_size / 2.0

            for i in range(num_lines):
                t = i / max(1, num_lines - 1)
                # Offset along perpendicular direction (135 degrees)
                offset = -diag / 2.0 + t * diag
                # Line goes from lower-left to upper-right (45 degrees)
                # Perpendicular offset is in the 135-degree direction
                ox = offset * math.cos(math.radians(135))
                oy = offset * math.sin(math.radians(135))
                # Line endpoints extending far enough to cross the square
                x1 = cx + ox - diag * math.cos(math.radians(45))
                y1 = cy + oy - diag * math.sin(math.radians(45))
                x2 = cx + ox + diag * math.cos(math.radians(45))
                y2 = cy + oy + diag * math.sin(math.radians(45))
                # Clip to square bounds
                clipped = self._clip_line_to_square(x1, y1, x2, y2, x_mm, y_mm, square_size)
                if clipped:
                    if i % 2 == 0:
                        lines.append(clipped)
                    else:
                        lines.append((clipped[1], clipped[0]))

        elif angle_deg == 135:
            # Diagonal lines from top-left to bottom-right
            diag = square_size * math.sqrt(2)
            num_lines = max(3, int(math.ceil(diag / hatch_mm)))
            cx = x_mm + square_size / 2.0
            cy = y_mm - square_size / 2.0

            for i in range(num_lines):
                t = i / max(1, num_lines - 1)
                offset = -diag / 2.0 + t * diag
                # Perpendicular to 135 is 45 degrees
                ox = offset * math.cos(math.radians(45))
                oy = offset * math.sin(math.radians(45))
                # Line goes in 135-degree direction
                x1 = cx + ox - diag * math.cos(math.radians(135))
                y1 = cy + oy - diag * math.sin(math.radians(135))
                x2 = cx + ox + diag * math.cos(math.radians(135))
                y2 = cy + oy + diag * math.sin(math.radians(135))
                clipped = self._clip_line_to_square(x1, y1, x2, y2, x_mm, y_mm, square_size)
                if clipped:
                    if i % 2 == 0:
                        lines.append(clipped)
                    else:
                        lines.append((clipped[1], clipped[0]))

        else:
            # Fallback: horizontal
            return self._fill_square_lines(x_mm, y_mm, square_size, hatch_mm, 0)

        return lines

    def _clip_line_to_square(self, x1, y1, x2, y2, sq_x, sq_y, sq_size):
        """
        Clip a line segment to a square boundary using Cohen-Sutherland.
        Square: left=sq_x, right=sq_x+sq_size, top=sq_y, bottom=sq_y-sq_size

        Returns ((x1,y1),(x2,y2)) clipped or None if fully outside.
        """
        xmin = sq_x
        xmax = sq_x + sq_size
        ymin = sq_y - sq_size
        ymax = sq_y

        def outcode(x, y):
            code = 0
            if x < xmin: code |= 1
            elif x > xmax: code |= 2
            if y < ymin: code |= 4
            elif y > ymax: code |= 8
            return code

        code1 = outcode(x1, y1)
        code2 = outcode(x2, y2)

        for _ in range(20):  # max iterations
            if (code1 | code2) == 0:
                return ((x1, y1), (x2, y2))
            if (code1 & code2) != 0:
                return None

            code_out = code1 if code1 else code2
            if code_out & 8:  # above
                x = x1 + (x2 - x1) * (ymax - y1) / (y2 - y1) if y2 != y1 else x1
                y = ymax
            elif code_out & 4:  # below
                x = x1 + (x2 - x1) * (ymin - y1) / (y2 - y1) if y2 != y1 else x1
                y = ymin
            elif code_out & 2:  # right
                y = y1 + (y2 - y1) * (xmax - x1) / (x2 - x1) if x2 != x1 else y1
                x = xmax
            elif code_out & 1:  # left
                y = y1 + (y2 - y1) * (xmin - x1) / (x2 - x1) if x2 != x1 else y1
                x = xmin

            if code_out == code1:
                x1, y1 = x, y
                code1 = outcode(x1, y1)
            else:
                x2, y2 = x, y
                code2 = outcode(x2, y2)

        return None

    # ------------------------------------------------------------------
    # Preview
    # ------------------------------------------------------------------

    def preview_work_area(self, size_mm=25, x_offset_mm=0, y_offset_mm=0):
        """Preview the work area boundary box with guide light"""
        if self.mock_mode:
            offset_str = f" offset({x_offset_mm},{y_offset_mm})" if x_offset_mm or y_offset_mm else ""
            print(f"[MOCK] Previewing work area: {size_mm}mm boundary box{offset_str}")
            time.sleep(1)
            return {
                "status": "success",
                "message": f"Mock work area preview ({size_mm}mm)"
            }

        try:
            half_size = size_mm / 2.0
            corners = [
                self.mm_to_hex(-half_size + x_offset_mm, -half_size + y_offset_mm),
                self.mm_to_hex(half_size + x_offset_mm, -half_size + y_offset_mm),
                self.mm_to_hex(half_size + x_offset_mm, half_size + y_offset_mm),
                self.mm_to_hex(-half_size + x_offset_mm, half_size + y_offset_mm),
                self.mm_to_hex(-half_size + x_offset_mm, -half_size + y_offset_mm),
            ]

            # Loop boundary trace until abort - galvos move at thousands of mm/s
            # so a single trace is invisible. Continuous looping creates a persistent
            # visible square outline (like a laser show effect).
            with self.controller.lighting() as c:
                while not self.abort_requested:
                    for x, y in corners:
                        c.light(x, y)

            return {
                "status": "success",
                "message": f"Guide light stopped ({size_mm}mm)"
            }

        except Exception as e:
            return {
                "status": "error",
                "message": f"Preview failed: {str(e)}"
            }

    # ------------------------------------------------------------------
    # Test Pattern
    # ------------------------------------------------------------------

    def engrave_test_pattern(self, settings, size_mm=50):
        """Engrave a test pattern (boundary box + X + crosshair)"""
        if self.mock_mode:
            print(f"[MOCK] Engraving test pattern: {size_mm}mm, "
                  f"Power:{settings['power']}%, Speed:{settings['speed']}mm/s, "
                  f"Freq:{settings['freq']}kHz")
            time.sleep(2)
            return {
                "status": "success",
                "message": f"Mock engraving complete ({size_mm}mm pattern)"
            }

        try:
            self.controller.set(
                power=settings['power'],
                frequency=settings['freq'],
                mark_speed=settings['speed']
            )

            half_size = size_mm / 2.0
            corners = [
                self.mm_to_hex(-half_size, -half_size),
                self.mm_to_hex(half_size, -half_size),
                self.mm_to_hex(half_size, half_size),
                self.mm_to_hex(-half_size, half_size),
                self.mm_to_hex(-half_size, -half_size),
            ]

            with self.controller.marking() as c:
                c.goto(*corners[0])
                for x, y in corners[1:]:
                    c.mark(x, y)

                c.goto(*corners[0])
                c.mark(*corners[2])
                c.goto(*corners[1])
                c.mark(*corners[3])

                crosshair_size = 2.5
                c.goto(*self.mm_to_hex(-crosshair_size, 0))
                c.mark(*self.mm_to_hex(crosshair_size, 0))
                c.goto(*self.mm_to_hex(0, -crosshair_size))
                c.mark(*self.mm_to_hex(0, crosshair_size))

            self.controller.wait_for_machine_idle()

            return {
                "status": "success",
                "message": f"Test pattern engraved ({size_mm}mm)"
            }

        except Exception as e:
            return {
                "status": "error",
                "message": f"Engraving failed: {str(e)}"
            }

    # ------------------------------------------------------------------
    # Bitmap Engraving (multi-pass)
    # ------------------------------------------------------------------

    def engrave_bitmap(self, image, settings, size_mm=25, progress_callback=None,
                       x_offset_mm=0, y_offset_mm=0):
        """
        Engrave a PIL Image as raster bitmap (for text/word engraving)
        Supports multi-pass for deep engraving.
        Progress is synced to actual hardware execution via batched marking.
        """
        width, height = image.size
        passes = settings.get('passes', 1)
        batch_size = 21  # Rows per batch before syncing with hardware

        if self.mock_mode:
            bw = image.convert('1')
            filled = sum(1 for y in range(height) for x in range(width) if bw.getpixel((x, y)) == 0)
            total = width * height
            offset_str = f" offset({x_offset_mm},{y_offset_mm})" if x_offset_mm or y_offset_mm else ""
            print(f"[MOCK] Engraving bitmap: {width}x{height}px, "
                  f"{filled}/{total} filled, {size_mm}mm{offset_str}")
            print(f"[MOCK] Settings: Power:{settings['power']}%, "
                  f"Speed:{settings['speed']}mm/s, Freq:{settings['freq']}kHz, "
                  f"Passes:{passes}")

            total_rows = passes * height
            for p in range(passes):
                for row in range(height):
                    if self.abort_requested:
                        return {"status": "aborted", "message": "Engraving aborted by user"}
                    done = p * height + row + 1
                    pct = int(done / total_rows * 100)
                    if progress_callback and row % 10 == 0:
                        progress_callback(pct, f"Pass {p+1}/{passes} - Row {row+1}/{height}")
                    time.sleep(3.0 / total_rows)

            return {
                "status": "success",
                "message": f"Mock bitmap engraving complete ({passes} passes)"
            }

        try:
            self.controller.set(
                power=settings['power'],
                frequency=settings['freq'],
                mark_speed=settings['speed']
            )

            bw = image.convert('1')
            pixel_mm = size_mm / max(width, height)
            half_size = size_mm / 2.0
            img_x_offset = (size_mm - width * pixel_mm) / 2.0
            img_y_offset = (size_mm - height * pixel_mm) / 2.0

            total_rows = passes * height

            for p in range(passes):
                if self.abort_requested:
                    return {"status": "aborted", "message": "Engraving aborted by user"}

                for row in range(height):
                    if self.abort_requested:
                        return {"status": "aborted", "message": "Engraving aborted by user"}

                    y_mm = half_size - img_y_offset - (row * pixel_mm) + y_offset_mm

                    with self.controller.marking() as c:
                        col = 0
                        while col < width:
                            if bw.getpixel((col, row)) != 0:
                                col += 1
                                continue

                            run_start = col
                            while col < width and bw.getpixel((col, row)) == 0:
                                col += 1
                            run_end = col

                            x_start_mm = -half_size + img_x_offset + (run_start * pixel_mm) + x_offset_mm
                            x_end_mm = -half_size + img_x_offset + (run_end * pixel_mm) + x_offset_mm

                            start_hex = self.mm_to_hex(x_start_mm, y_mm)
                            end_hex = self.mm_to_hex(x_end_mm, y_mm)

                            c.goto(*start_hex)
                            c.mark(*end_hex)

                    # Sync with hardware after each batch of rows
                    if (row + 1) % batch_size == 0 or row == height - 1:
                        self.controller.wait_for_machine_idle()
                        done = p * height + row + 1
                        pct = int(done / total_rows * 100)
                        if progress_callback:
                            progress_callback(pct, f"Pass {p+1}/{passes} - Row {row+1}/{height}")

            return {
                "status": "success",
                "message": f"Bitmap engraved ({passes} passes, {size_mm}mm)"
            }

        except Exception as e:
            return {
                "status": "error",
                "message": f"Bitmap engraving failed: {str(e)}"
            }

    # ------------------------------------------------------------------
    # QR Code Engraving (multi-pass with hatch angle rotation)
    # ------------------------------------------------------------------

    def engrave_qr_code(self, qr_grid, settings, size_mm=25,
                        x_offset_mm=0, y_offset_mm=0, progress_callback=None):
        """
        Engrave a QR code with multi-pass deep engraving and hatch angle rotation.

        Each pass uses a different hatch angle (0, 45, 90, 135) cycling
        to create flat-bottomed trenches for permanent QR codes.
        Progress is synced to actual hardware execution via batched marking.
        """
        passes = settings.get('passes', 1)
        hatch_mm = settings.get('hatch_mm', None)
        batch_size = 21  # Rows per batch before syncing with hardware

        if self.mock_mode:
            filled_count = sum(
                1 for row in range(qr_grid.size)
                for col in range(qr_grid.size)
                if qr_grid.get_square(row, col) == 1
            )
            offset_str = f" offset({x_offset_mm},{y_offset_mm})" if x_offset_mm or y_offset_mm else ""
            print(f"[MOCK] Engraving QR code: {qr_grid.size}x{qr_grid.size}, "
                  f"{filled_count} filled squares, {size_mm}mm{offset_str}")
            print(f"[MOCK] Settings: Power:{settings['power']}%, "
                  f"Speed:{settings['speed']}mm/s, Freq:{settings['freq']}kHz, "
                  f"Passes:{passes}, Hatch:{hatch_mm}mm")

            total_rows = passes * qr_grid.size
            for p in range(passes):
                angle = HATCH_ANGLES[p % len(HATCH_ANGLES)]
                for row in range(qr_grid.size):
                    if self.abort_requested:
                        return {"status": "aborted", "message": "Engraving aborted by user"}
                    done = p * qr_grid.size + row + 1
                    pct = int(done / total_rows * 100)
                    if progress_callback and row % 3 == 0:
                        progress_callback(pct, f"Pass {p+1}/{passes} ({angle}°) - Row {row+1}/{qr_grid.size}")
                    time.sleep(3.0 / total_rows)

            return {
                "status": "success",
                "message": f"Mock QR engraving complete ({passes} passes)"
            }

        try:
            self.controller.set(
                power=settings['power'],
                frequency=settings['freq'],
                mark_speed=settings['speed']
            )

            square_size = size_mm / qr_grid.size
            half_size = size_mm / 2.0

            # Default hatch spacing if not provided (backwards compat)
            if hatch_mm is None:
                hatch_mm = square_size / max(3, int(square_size * 2))

            total_rows = passes * qr_grid.size

            for p in range(passes):
                if self.abort_requested:
                    return {"status": "aborted", "message": "Engraving aborted by user"}

                angle = HATCH_ANGLES[p % len(HATCH_ANGLES)]

                for row in range(qr_grid.size):
                    if self.abort_requested:
                        return {"status": "aborted", "message": "Engraving aborted by user"}

                    with self.controller.marking() as c:
                        for col in range(qr_grid.size):
                            if qr_grid.get_square(row, col) == 1:
                                x_mm = -half_size + (col * square_size) + x_offset_mm
                                y_mm = half_size - (row * square_size) + y_offset_mm

                                fill_lines = self._fill_square_lines(
                                    x_mm, y_mm, square_size, hatch_mm, angle
                                )

                                for (sx, sy), (ex, ey) in fill_lines:
                                    start_hex = self.mm_to_hex(sx, sy)
                                    end_hex = self.mm_to_hex(ex, ey)
                                    c.goto(*start_hex)
                                    c.mark(*end_hex)

                    # Sync with hardware after each batch of rows
                    if (row + 1) % batch_size == 0 or row == qr_grid.size - 1:
                        self.controller.wait_for_machine_idle()
                        done = p * qr_grid.size + row + 1
                        pct = int(done / total_rows * 100)
                        if progress_callback:
                            progress_callback(pct, f"Pass {p+1}/{passes} ({angle}°) - Row {row+1}/{qr_grid.size}")

            return {
                "status": "success",
                "message": f"QR code engraved ({passes} passes, {size_mm}mm)"
            }

        except Exception as e:
            return {
                "status": "error",
                "message": f"QR engraving failed: {str(e)}"
            }
