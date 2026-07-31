"""
ZBar QR Scanner - ctypes wrapper around libzbar.so.0
Replaces the broken zbar Python C extension (which silently fails under Python 3.13)
Uses the same approach as pyzbar: direct ctypes calls to the working libzbar shared library.

v2.0c: Persistent scanner instance reused across scan calls for animated QR support.
"""
import ctypes
import ctypes.util


# zbar symbol types
ZBAR_NONE = 0
ZBAR_QRCODE = 64

# zbar config
ZBAR_CFG_ENABLE = 0
ZBAR_CFG_BINARY = 4  # Don't convert binary data to text (required for CompactSeedQR)
ZBAR_CFG_POSITION = 5  # Enable position tracking for frame-to-frame hints

# Y800 fourcc: zbar_fourcc('Y','8','0','0') = little-endian
# 'Y'=0x59, '8'=0x38, '0'=0x30, '0'=0x30
# = 0x59 | (0x38<<8) | (0x30<<16) | (0x30<<24) = 0x30303859
Y800_FOURCC = 0x30303859


class ZBarScanner:
    """
    Minimal ctypes wrapper around libzbar for QR code scanning.
    Uses a persistent scanner instance for frame-to-frame position hints.
    """

    def __init__(self):
        self._lib = None
        self._scanner = None  # Persistent scanner instance
        self._self_test_passed = False
        self._load_library()
        self._create_scanner()
        self._run_self_test()

    def _load_library(self):
        """Load libzbar shared library"""
        lib_names = [
            'libzbar.so.0',
            'libzbar.so',
        ]

        found = ctypes.util.find_library('zbar')
        if found:
            lib_names.insert(0, found)

        for name in lib_names:
            try:
                self._lib = ctypes.cdll.LoadLibrary(name)
                break
            except OSError:
                continue

        if self._lib is None:
            raise RuntimeError("Could not load libzbar.so.0 - is zbar installed?")

        self._setup_functions()

    def _setup_functions(self):
        """Define ctypes function signatures matching the zbar C API exactly.
        Key: use c_ulong for 'unsigned long' params (8 bytes on LP64/aarch64)."""
        lib = self._lib

        # Scanner lifecycle
        lib.zbar_image_scanner_create.restype = ctypes.c_void_p
        lib.zbar_image_scanner_create.argtypes = []

        lib.zbar_image_scanner_destroy.restype = None
        lib.zbar_image_scanner_destroy.argtypes = [ctypes.c_void_p]

        # int zbar_image_scanner_set_config(scanner, symbology, config, value)
        lib.zbar_image_scanner_set_config.restype = ctypes.c_int
        lib.zbar_image_scanner_set_config.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int
        ]

        # Image lifecycle
        lib.zbar_image_create.restype = ctypes.c_void_p
        lib.zbar_image_create.argtypes = []

        lib.zbar_image_destroy.restype = None
        lib.zbar_image_destroy.argtypes = [ctypes.c_void_p]

        # void zbar_image_set_format(image, unsigned long format)
        lib.zbar_image_set_format.restype = None
        lib.zbar_image_set_format.argtypes = [ctypes.c_void_p, ctypes.c_ulong]

        # void zbar_image_set_size(image, unsigned width, unsigned height)
        lib.zbar_image_set_size.restype = None
        lib.zbar_image_set_size.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint]

        # void zbar_image_set_data(image, const void *data, unsigned long length, cleanup)
        lib.zbar_image_set_data.restype = None
        lib.zbar_image_set_data.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p
        ]

        # int zbar_scan_image(scanner, image)
        lib.zbar_scan_image.restype = ctypes.c_int
        lib.zbar_scan_image.argtypes = [ctypes.c_void_p, ctypes.c_void_p]

        # Symbol iteration
        lib.zbar_image_first_symbol.restype = ctypes.c_void_p
        lib.zbar_image_first_symbol.argtypes = [ctypes.c_void_p]

        lib.zbar_symbol_next.restype = ctypes.c_void_p
        lib.zbar_symbol_next.argtypes = [ctypes.c_void_p]

        lib.zbar_symbol_get_type.restype = ctypes.c_int
        lib.zbar_symbol_get_type.argtypes = [ctypes.c_void_p]

        # Use POINTER(c_char) not c_char_p -- c_char_p truncates at null bytes
        lib.zbar_symbol_get_data.restype = ctypes.POINTER(ctypes.c_char)
        lib.zbar_symbol_get_data.argtypes = [ctypes.c_void_p]

        lib.zbar_symbol_get_data_length.restype = ctypes.c_uint
        lib.zbar_symbol_get_data_length.argtypes = [ctypes.c_void_p]

    def _create_scanner(self):
        """Create persistent scanner instance with QR config."""
        if not self._lib:
            return
        self._scanner = self._lib.zbar_image_scanner_create()
        if not self._scanner:
            return
        # Enable all symbologies, filter for QR in results
        self._lib.zbar_image_scanner_set_config(self._scanner, 0, ZBAR_CFG_ENABLE, 1)
        # Enable binary mode for CompactSeedQR
        self._lib.zbar_image_scanner_set_config(self._scanner, ZBAR_QRCODE, ZBAR_CFG_BINARY, 1)
        # Enable position tracking for frame-to-frame hints
        self._lib.zbar_image_scanner_set_config(self._scanner, ZBAR_QRCODE, ZBAR_CFG_POSITION, 1)

    def _run_self_test(self):
        """Generate a QR code in memory and try to scan it.
        This validates the entire ctypes pipeline independent of camera."""
        try:
            import qrcode
            from PIL import Image

            # Generate a known QR code
            test_data = "0000111122223333444455556666777788889999000011112222"  # 48-digit SeedQR
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10, border=4
            )
            qr.add_data(test_data)
            qr.make(fit=True)
            qr_img = qr.make_image(fill_color="black", back_color="white")
            pil_img = qr_img.convert('L')

            result = self.scan(pil_img)

            if result is not None:
                decoded = result.decode('utf-8', errors='replace')
                if decoded == test_data:
                    self._self_test_passed = True

        except ImportError:
            pass
        except Exception:
            pass

    def scan(self, pil_image):
        """
        Scan a PIL Image for QR codes using persistent scanner.

        The persistent scanner maintains internal state between frames:
        - Symbol position cache for faster relocation across frames
        - Adaptive density scanning based on previous success

        Args:
            pil_image: PIL Image (any mode - will be converted to grayscale)

        Returns:
            bytes: QR code data, or None if no QR found
        """
        if self._lib is None or self._scanner is None:
            return None

        # Convert to grayscale
        if pil_image.mode != 'L':
            gray = pil_image.convert('L')
        else:
            gray = pil_image

        width, height = gray.size
        raw_data = gray.tobytes()

        image = None

        try:
            # Create image (scanner is persistent, only image is per-call)
            image = self._lib.zbar_image_create()
            if not image:
                return None

            self._lib.zbar_image_set_format(image, Y800_FOURCC)
            self._lib.zbar_image_set_size(image, width, height)

            # Use from_buffer_copy to ensure data stays alive and properly aligned
            c_data = (ctypes.c_ubyte * len(raw_data)).from_buffer_copy(raw_data)
            self._lib.zbar_image_set_data(
                image,
                ctypes.cast(c_data, ctypes.c_void_p),
                len(raw_data),
                None
            )

            # Scan using persistent scanner
            n = self._lib.zbar_scan_image(self._scanner, image)

            if n <= 0:
                return None

            # Get first QR symbol
            symbol = self._lib.zbar_image_first_symbol(image)
            while symbol:
                sym_type = self._lib.zbar_symbol_get_type(symbol)
                if sym_type == ZBAR_QRCODE:
                    data_len = self._lib.zbar_symbol_get_data_length(symbol)
                    data_ptr = self._lib.zbar_symbol_get_data(symbol)

                    if data_ptr and data_len > 0:
                        result = bytes(data_ptr[:data_len])
                        return result

                symbol = self._lib.zbar_symbol_next(symbol)

            return None

        except Exception:
            return None

        finally:
            if image:
                self._lib.zbar_image_destroy(image)

    def close(self):
        """Destroy persistent scanner on shutdown."""
        if self._scanner and self._lib:
            self._lib.zbar_image_scanner_destroy(self._scanner)
            self._scanner = None
