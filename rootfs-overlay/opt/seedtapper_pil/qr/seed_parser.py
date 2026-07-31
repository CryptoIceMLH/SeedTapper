"""
Seed Parser - Convert SeedSigner QR codes to QR grid
Handles Compact SeedQR, Standard, Mnemonic, and UR formats
"""

try:
    from .ur_decoder import is_ur_frame, create_decoder
    UR_AVAILABLE = True
except ImportError:
    UR_AVAILABLE = False


class SeedParser:
    """
    Parse SeedSigner QR code formats and convert to grid representation

    Supported formats:
    - Compact SeedQR: Binary encoding of entropy (most common)
    - Standard: 4-digit numeric indices
    - Mnemonic: Text-based seed words
    - UR (Uniform Resources): Animated QR for wallet descriptors
    """

    @staticmethod
    def parse_qr_data(qr_string):
        """
        Parse QR code data and determine format

        Args:
            qr_string: Raw QR code data as string

        Returns:
            dict with:
                - format: 'compact_seedqr', 'standard', 'mnemonic', or 'ur'
                - words: List of seed words (if applicable)
                - descriptor: Wallet descriptor string (if UR)
                - grid_size: 21 or 25 (for seed QR)
        """
        # Check for UR format
        if isinstance(qr_string, str) and qr_string.lower().startswith("ur:"):
            if UR_AVAILABLE:
                decoder = create_decoder()
                if decoder.receive(qr_string):
                    if decoder.is_complete:
                        result = decoder.decode()
                        if result.success:
                            return {
                                'format': 'ur',
                                'ur_type': result.ur_type,
                                'descriptor': result.descriptor,
                                'payload_bytes': result.payload_bytes,
                            }
                        else:
                            return {
                                'format': 'ur',
                                'error': result.error
                            }
                    else:
                        # Multi-part UR — needs more frames
                        return {
                            'format': 'ur',
                            'error': 'Multi-part UR detected — use animated QR scanner',
                            'is_multipart': True,
                        }
            return {
                'format': 'ur',
                'error': 'UR format requires animated QR scanner'
            }

        # Text format (space-separated words)
        if isinstance(qr_string, str):
            words = qr_string.split()
            if len(words) in [12, 24]:
                return {
                    'format': 'mnemonic',
                    'words': words,
                    'grid_size': 21 if len(words) == 12 else 25
                }

        return {
            'format': 'unknown',
            'error': f'Unrecognized QR format: {str(qr_string)[:50]}'
        }

    @staticmethod
    def words_to_grid(words, grid_size=25):
        """
        Convert seed words to QR grid pattern

        Args:
            words: List of 12 or 24 BIP39 words
            grid_size: 21 (12 words) or 25 (24 words)

        Returns:
            QRGrid object with encoded data
        """
        from .grid import QRGrid
        qr_grid = QRGrid(size=grid_size)
        return qr_grid

    @staticmethod
    def entropy_to_grid(entropy_bytes, grid_size=25):
        """
        Convert raw entropy to QR grid pattern

        Args:
            entropy_bytes: Raw entropy as bytes (16 or 32 bytes)
            grid_size: 21 (128-bit) or 25 (256-bit)

        Returns:
            QRGrid object with encoded data
        """
        from .grid import QRGrid
        qr_grid = QRGrid(size=grid_size)
        return qr_grid
