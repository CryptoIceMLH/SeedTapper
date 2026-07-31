"""
UR Decoder - Parse and decode Uniform Resource QR codes.

Handles both single-part and multi-part (animated) UR QR codes.
Used for scanning wallet descriptors from Sparrow, BlueWallet, etc.

UR format:
    Single:  ur:<type>/<bytewords_payload>
    Multi:   ur:<type>/<seq_num>-<seq_total>/<bytewords_payload>

Supported types:
    - crypto-output: Single output descriptor (BIP-380)
    - crypto-account: Full account with multiple descriptors
    - bytes: Raw bytes (generic)
"""

from .bytewords import decode_minimal, BYTEWORDS, _MINIMAL_LOOKUP
from .cbor_lite import decode_cbor
from .fountain import FountainDecoder

# Sanity check bytewords table at import time
assert len(BYTEWORDS) == 256 and len(_MINIMAL_LOOKUP) == 256, \
    f"Bytewords table wrong size: {len(BYTEWORDS)} words, {len(_MINIMAL_LOOKUP)} pairs"
assert _MINIMAL_LOOKUP.get('ae') == 0, "Bytewords[0] wrong: 'able' should map ae->0"
assert _MINIMAL_LOOKUP.get('zm') == 255, "Bytewords[255] wrong: 'zoom' should map zm->255"


class URType:
    """Known UR types."""
    CRYPTO_OUTPUT = "crypto-output"
    CRYPTO_ACCOUNT = "crypto-account"
    CRYPTO_PSBT = "crypto-psbt"
    BYTES = "bytes"


class URResult:
    """Result of UR decoding."""
    def __init__(self):
        self.success = False
        self.ur_type = None
        self.payload_bytes = None  # Raw decoded bytes
        self.cbor_data = None      # Decoded CBOR structure
        self.descriptor = None     # Wallet descriptor string (if applicable)
        self.error = None
        self.original_ur_text = None  # Original UR string for QR regeneration


class URDecoder:
    """
    Stateful UR decoder that accumulates multi-part frames.

    Usage:
        decoder = URDecoder()
        for qr_text in scanned_frames:
            if decoder.receive(qr_text):
                if decoder.is_complete:
                    result = decoder.decode()
                    break
    """

    def __init__(self):
        self.ur_type = None
        self.fountain = FountainDecoder()
        self._single_payload = None  # For single-part UR
        self._message_len = 0   # From CBOR multi-part header
        self._checksum = 0      # CRC-32 from CBOR multi-part header
        self.last_error = None   # Last error for debugging
        self._received_frames = {}  # Store original QR text by part index

    @property
    def is_complete(self):
        """True when all parts received (or single-part)."""
        if self._single_payload is not None:
            return True
        return self.fountain.is_complete

    @property
    def progress(self):
        """Returns (received, total) tuple."""
        if self._single_payload is not None:
            return (1, 1)
        return self.fountain.progress

    @property
    def progress_pct(self):
        """Returns percentage 0-100."""
        if self._single_payload is not None:
            return 100
        return self.fountain.progress_pct

    @staticmethod
    def is_ur(text):
        """Check if a string looks like a UR QR code."""
        if isinstance(text, bytes):
            try:
                text = text.decode('utf-8')
            except UnicodeDecodeError:
                return False
        return text.lower().startswith('ur:')

    def receive(self, qr_text):
        """
        Process one QR frame.

        Args:
            qr_text: Raw QR code text (e.g., "ur:crypto-output/1-3/...")

        Returns:
            True if this was a valid UR frame (new data received),
            False if invalid or duplicate.
        """
        if isinstance(qr_text, bytes):
            try:
                qr_text = qr_text.decode('utf-8')
            except UnicodeDecodeError:
                return False

        qr_text = qr_text.strip()

        # Must start with "ur:"
        if not qr_text.lower().startswith('ur:'):
            return False

        # Strip "ur:" prefix
        remainder = qr_text[3:]

        # Split by "/"
        parts = remainder.split('/')

        if len(parts) < 2:
            return False

        # First part is the type
        ur_type = parts[0].lower()
        if self.ur_type is None:
            self.ur_type = ur_type
        elif self.ur_type != ur_type:
            return False  # Mixed types

        if len(parts) == 2:
            # Single-part: ur:<type>/<payload>
            try:
                self._single_payload = decode_minimal(parts[1])
                self._received_frames[1] = qr_text
                return True
            except Exception as e:
                self.last_error = f"Single-part decode: {type(e).__name__}: {e}"
                return False

        elif len(parts) == 3:
            # Multi-part: ur:<type>/<seq>-<total>/<bytewords_of_CBOR>
            # Payload is CBOR array: [seqNum, seqLen, messageLen, checksum, data]
            seq_parts = parts[1].split('-')
            if len(seq_parts) != 2:
                return False

            try:
                int(seq_parts[0])
                int(seq_parts[1])
            except ValueError:
                return False

            try:
                raw_cbor = decode_minimal(parts[2])
                # CBOR decode: expect [seqNum, seqLen, messageLen, checksum, data]
                cbor_array = decode_cbor(raw_cbor)
                if isinstance(cbor_array, list) and len(cbor_array) >= 5:
                    cbor_seq_num = cbor_array[0]
                    cbor_seq_len = cbor_array[1]
                    self._message_len = cbor_array[2]
                    self._checksum = cbor_array[3]
                    fragment_data = cbor_array[4]
                    if isinstance(fragment_data, (memoryview, bytearray)):
                        fragment_data = bytes(fragment_data)
                    # Map cycling seq_num to sequential part (1-based).
                    # Sparrow cycles: seq_num increments beyond seq_len,
                    # but fragment data for N is same as N % seq_len.
                    if cbor_seq_len > 0:
                        mapped_seq = (cbor_seq_num % cbor_seq_len) + 1
                    else:
                        mapped_seq = 1
                    # Store original QR text (first capture wins)
                    if mapped_seq not in self._received_frames:
                        self._received_frames[mapped_seq] = qr_text
                    return self.fountain.receive_part(
                        mapped_seq, cbor_seq_len, fragment_data
                    )
                else:
                    # Not CBOR-wrapped — try raw payload (legacy format)
                    url_seq = int(seq_parts[0])
                    url_total = int(seq_parts[1])
                    if url_seq < 1 or url_total < 1 or url_seq > url_total:
                        return False
                    return self.fountain.receive_part(
                        url_seq, url_total, raw_cbor
                    )
            except Exception as e:
                self.last_error = f"Multi-part decode: {type(e).__name__}: {e}"
                return False

        return False

    def decode(self):
        """
        Decode the complete UR message.

        Returns:
            URResult with decoded data
        """
        result = URResult()
        result.ur_type = self.ur_type

        try:
            # Get raw payload
            if self._single_payload is not None:
                raw = self._single_payload
            else:
                raw = self.fountain.get_message()

            if raw is None:
                result.error = "Incomplete UR message"
                return result

            # Trim to original message length if known (multi-part padding)
            if self._message_len > 0 and len(raw) > self._message_len:
                raw = raw[:self._message_len]

            result.payload_bytes = raw

            # Try CBOR decode
            try:
                result.cbor_data = decode_cbor(raw)
            except Exception:
                # Not all UR types use CBOR (e.g., bytes type)
                pass

            # Extract descriptor string based on type
            if self.ur_type in (URType.CRYPTO_OUTPUT, URType.CRYPTO_ACCOUNT):
                result.descriptor = self._extract_descriptor(result.cbor_data, raw)
            elif self.ur_type == URType.BYTES:
                # Raw bytes - try to decode as UTF-8 descriptor text
                try:
                    result.descriptor = raw.decode('utf-8')
                except UnicodeDecodeError:
                    pass

            result.success = True

            # Store original UR text for QR regeneration (e.g., descriptor on back plate)
            if self._single_payload is not None:
                result.original_ur_text = self._received_frames.get(1)
            else:
                # Multi-part: can't encode as single QR, but store first frame
                result.original_ur_text = self._received_frames.get(1)

        except Exception as e:
            result.error = str(e)

        return result

    def _extract_descriptor(self, cbor_data, raw_bytes):
        """
        Extract wallet descriptor string from CBOR data.
        Handles crypto-output and crypto-account formats.
        """
        if cbor_data is None:
            # Fallback: try raw bytes as UTF-8
            try:
                return raw_bytes.decode('utf-8')
            except UnicodeDecodeError:
                return None

        # crypto-account wraps descriptors in a tagged structure
        # crypto-output has the descriptor directly
        # Try to find descriptor text in the CBOR tree
        return self._find_descriptor_text(cbor_data)

    def _find_descriptor_text(self, obj):
        """Recursively search CBOR structure for a descriptor string."""
        if isinstance(obj, str):
            # Check if it looks like a descriptor
            if any(prefix in obj for prefix in ['wsh(', 'wpkh(', 'sh(', 'pkh(', 'tr(']):
                return obj
            return None

        if isinstance(obj, bytes):
            try:
                text = obj.decode('utf-8')
                if any(prefix in text for prefix in ['wsh(', 'wpkh(', 'sh(', 'pkh(', 'tr(']):
                    return text
            except UnicodeDecodeError:
                pass
            return None

        if isinstance(obj, dict):
            # Tagged CBOR
            if 'tag' in obj and 'value' in obj:
                return self._find_descriptor_text(obj['value'])
            # Regular map
            for val in obj.values():
                found = self._find_descriptor_text(val)
                if found:
                    return found

        if isinstance(obj, list):
            for item in obj:
                found = self._find_descriptor_text(item)
                if found:
                    return found

        return None

    def reset(self):
        """Reset for a new UR scan."""
        self.ur_type = None
        self.fountain = FountainDecoder()
        self._single_payload = None
        self._message_len = 0
        self._checksum = 0
        self.last_error = None
        self._received_frames = {}
