"""
SeedQR - Detection, decoding, and encoding of SeedSigner QR formats
Supports both Standard SeedQR (numeric) and CompactSeedQR (binary)

Based on SeedSigner specification:
https://github.com/SeedSigner/seedsigner/blob/main/docs/seed_qr/README.md
"""

import re

# BIP-39 English wordlist (2048 words)
# This is embedded to avoid external dependencies
BIP39_WORDLIST = None  # Loaded lazily


def _load_wordlist():
    """Load BIP-39 English wordlist"""
    global BIP39_WORDLIST
    if BIP39_WORDLIST is not None:
        return BIP39_WORDLIST

    # Try to load from embit if available
    try:
        from embit import bip39
        BIP39_WORDLIST = list(bip39.WORDLIST)
        return BIP39_WORDLIST
    except ImportError:
        pass

    # Fallback: try to load from file
    try:
        wordlist_paths = [
            '/opt/seedtapper_pil/data/english.txt',
            '/usr/share/seedtapper/english.txt',
        ]
        for path in wordlist_paths:
            try:
                with open(path, 'r') as f:
                    BIP39_WORDLIST = [word.strip() for word in f.readlines()]
                    if len(BIP39_WORDLIST) == 2048:
                        return BIP39_WORDLIST
            except:
                continue
    except:
        pass

    raise RuntimeError("Could not load BIP-39 wordlist. Install embit or provide english.txt")


class SeedQRType:
    """SeedQR format types"""
    STANDARD = "standard"      # Numeric digit stream (48 or 96 digits)
    COMPACT = "compact"        # Binary bytes (16 or 32 bytes)
    MNEMONIC = "mnemonic"      # Space-separated words
    UNKNOWN = "unknown"


class SeedQRResult:
    """Result of SeedQR parsing"""
    def __init__(self):
        self.success = False
        self.format = SeedQRType.UNKNOWN
        self.words = []           # List of seed words
        self.word_count = 0       # 12 or 24
        self.raw_data = None      # Original QR data
        self.error = None         # Error message if failed

    @property
    def is_valid(self):
        return self.success and self.word_count in (12, 24)

    @property
    def first_word(self):
        return self.words[0] if self.words else None

    @property
    def last_word(self):
        return self.words[-1] if self.words else None


def detect_format(data):
    """
    Detect SeedQR format from raw QR data

    Args:
        data: Raw QR data (bytes or str)

    Returns:
        SeedQRType constant
    """
    # Handle bytes input
    if isinstance(data, bytes):
        # CompactSeedQR: exactly 16 bytes (12-word) or 32 bytes (24-word)
        if len(data) == 16 or len(data) == 32:
            # Try to decode as UTF-8 to check if it's actually text
            try:
                text = data.decode('utf-8')
                # If it decodes cleanly and matches other formats, it's not Compact
                if re.match(r'^\d{48}$', text) or re.match(r'^\d{96}$', text):
                    return SeedQRType.STANDARD
                # Check if it's space-separated words
                words = text.strip().split()
                if len(words) in (12, 24):
                    return SeedQRType.MNEMONIC
            except UnicodeDecodeError:
                # Can't decode as UTF-8, so it's binary = CompactSeedQR
                return SeedQRType.COMPACT

            # If we get here with 16 or 32 bytes that decoded as UTF-8 but
            # didn't match other formats, assume Compact
            return SeedQRType.COMPACT

        # Try to decode as UTF-8 for other lengths
        try:
            data = data.decode('utf-8')
        except UnicodeDecodeError:
            return SeedQRType.UNKNOWN

    # Now data is a string
    data = str(data).strip()

    # Standard SeedQR: exactly 48 or 96 numeric digits
    if re.match(r'^\d{48}$', data) or re.match(r'^\d{96}$', data):
        return SeedQRType.STANDARD

    # Mnemonic: space-separated words (12 or 24)
    words = data.split()
    if len(words) in (12, 24):
        return SeedQRType.MNEMONIC

    return SeedQRType.UNKNOWN


def decode_standard(data):
    """
    Decode Standard SeedQR (numeric digit stream)

    Args:
        data: String of 48 or 96 digits

    Returns:
        SeedQRResult with decoded words
    """
    result = SeedQRResult()
    result.format = SeedQRType.STANDARD
    result.raw_data = data

    # Handle bytes
    if isinstance(data, bytes):
        try:
            data = data.decode('utf-8')
        except UnicodeDecodeError:
            result.error = "Invalid UTF-8 data for Standard SeedQR"
            return result

    data = str(data).strip()

    # Validate format
    if not re.match(r'^\d{48}$', data) and not re.match(r'^\d{96}$', data):
        result.error = f"Invalid Standard SeedQR length: {len(data)} (expected 48 or 96)"
        return result

    try:
        wordlist = _load_wordlist()

        # Parse 4-digit indices
        num_words = len(data) // 4
        words = []

        for i in range(num_words):
            index_str = data[i*4:(i+1)*4]
            index = int(index_str)

            if index < 0 or index >= 2048:
                result.error = f"Invalid word index: {index}"
                return result

            words.append(wordlist[index])

        result.words = words
        result.word_count = len(words)
        result.success = True

    except Exception as e:
        result.error = f"Decode error: {str(e)}"

    return result


def decode_compact(data):
    """
    Decode CompactSeedQR (binary bytes)

    Args:
        data: 16 bytes (12-word) or 32 bytes (24-word)

    Returns:
        SeedQRResult with decoded words
    """
    result = SeedQRResult()
    result.format = SeedQRType.COMPACT
    result.raw_data = data

    # Must be bytes
    if not isinstance(data, bytes):
        result.error = "CompactSeedQR requires bytes input"
        return result

    if len(data) not in (16, 32):
        result.error = f"Invalid CompactSeedQR length: {len(data)} (expected 16 or 32)"
        return result

    try:
        # Try embit first (handles checksum calculation)
        try:
            from embit import bip39
            mnemonic = bip39.mnemonic_from_bytes(data)
            result.words = mnemonic.split()
            result.word_count = len(result.words)
            result.success = True
            return result
        except ImportError:
            pass

        # Manual decoding fallback
        wordlist = _load_wordlist()

        # Convert bytes to bitstream
        bitstream = ""
        for b in data:
            bitstream += bin(b).lstrip('0b').zfill(8)

        # 12-word: 128 bits entropy + 4 bit checksum = 132 bits = 12 * 11
        # 24-word: 256 bits entropy + 8 bit checksum = 264 bits = 24 * 11
        # CompactSeedQR stores entropy only, checksum is calculated

        if len(data) == 16:
            # 12-word: 128 bits, need to add 4-bit checksum
            import hashlib
            checksum = hashlib.sha256(data).digest()[0]
            checksum_bits = bin(checksum).lstrip('0b').zfill(8)[:4]
            bitstream += checksum_bits
            expected_words = 12
        else:
            # 24-word: 256 bits, need to add 8-bit checksum
            import hashlib
            checksum = hashlib.sha256(data).digest()[0]
            checksum_bits = bin(checksum).lstrip('0b').zfill(8)
            bitstream += checksum_bits
            expected_words = 24

        # Extract 11-bit word indices
        words = []
        for i in range(expected_words):
            index_bits = bitstream[i*11:(i+1)*11]
            index = int(index_bits, 2)

            if index >= 2048:
                result.error = f"Invalid word index from bitstream: {index}"
                return result

            words.append(wordlist[index])

        result.words = words
        result.word_count = len(words)
        result.success = True

    except Exception as e:
        result.error = f"Decode error: {str(e)}"

    return result


def decode_mnemonic(data):
    """
    Decode mnemonic word list

    Args:
        data: Space-separated words (12 or 24)

    Returns:
        SeedQRResult with validated words
    """
    result = SeedQRResult()
    result.format = SeedQRType.MNEMONIC
    result.raw_data = data

    # Handle bytes
    if isinstance(data, bytes):
        try:
            data = data.decode('utf-8')
        except UnicodeDecodeError:
            result.error = "Invalid UTF-8 data"
            return result

    words = str(data).strip().split()

    if len(words) not in (12, 24):
        result.error = f"Invalid word count: {len(words)} (expected 12 or 24)"
        return result

    try:
        wordlist = _load_wordlist()
        wordlist_set = set(wordlist)

        # Validate all words are in BIP-39 list
        for word in words:
            if word.lower() not in wordlist_set and word not in wordlist_set:
                result.error = f"Invalid BIP-39 word: {word}"
                return result

        result.words = words
        result.word_count = len(words)
        result.success = True

    except Exception as e:
        result.error = f"Validation error: {str(e)}"

    return result


def decode(data):
    """
    Auto-detect format and decode SeedQR data

    Args:
        data: Raw QR data (bytes or str)

    Returns:
        SeedQRResult
    """
    format_type = detect_format(data)

    if format_type == SeedQRType.STANDARD:
        return decode_standard(data)
    elif format_type == SeedQRType.COMPACT:
        return decode_compact(data)
    elif format_type == SeedQRType.MNEMONIC:
        return decode_mnemonic(data)
    else:
        result = SeedQRResult()
        result.error = "Unknown or invalid SeedQR format"
        result.raw_data = data
        return result


def encode_standard(words):
    """
    Encode seed words to Standard SeedQR format

    Args:
        words: List of 12 or 24 BIP-39 words

    Returns:
        String of numeric digits (48 or 96)
    """
    if len(words) not in (12, 24):
        raise ValueError(f"Expected 12 or 24 words, got {len(words)}")

    wordlist = _load_wordlist()

    digit_stream = ""
    for word in words:
        try:
            index = wordlist.index(word.lower())
        except ValueError:
            try:
                index = wordlist.index(word)
            except ValueError:
                raise ValueError(f"Invalid BIP-39 word: {word}")

        digit_stream += str(index).zfill(4)

    return digit_stream


def encode_compact(words):
    """
    Encode seed words to CompactSeedQR format

    Args:
        words: List of 12 or 24 BIP-39 words

    Returns:
        Bytes (16 for 12-word, 32 for 24-word)
    """
    if len(words) not in (12, 24):
        raise ValueError(f"Expected 12 or 24 words, got {len(words)}")

    # Try embit first
    try:
        from embit import bip39
        mnemonic = " ".join(words)
        return bip39.mnemonic_to_bytes(mnemonic)
    except ImportError:
        pass

    # Manual encoding fallback
    wordlist = _load_wordlist()

    binary_str = ""
    for word in words:
        try:
            index = wordlist.index(word.lower())
        except ValueError:
            try:
                index = wordlist.index(word)
            except ValueError:
                raise ValueError(f"Invalid BIP-39 word: {word}")

        # Convert to 11-bit binary
        binary_str += bin(index).lstrip('0b').zfill(11)

    # Remove checksum bits
    if len(words) == 12:
        binary_str = binary_str[:-4]  # Remove 4 checksum bits
    else:
        binary_str = binary_str[:-8]  # Remove 8 checksum bits

    # Convert to bytes
    as_bytes = bytearray()
    for i in range(0, len(binary_str), 8):
        byte_str = binary_str[i:i+8]
        if len(byte_str) == 8:
            as_bytes.append(int(byte_str, 2))

    return bytes(as_bytes)


def encode_for_format(words, format_type):
    """
    Re-encode words in the specified format (photocopier mode).

    Args:
        words: List of 12 or 24 BIP-39 words
        format_type: SeedQRType.COMPACT or SeedQRType.STANDARD

    Returns:
        (data, qr_size) tuple where data is bytes (compact) or str (standard),
        and qr_size is the expected QR module count (21, 25, or 29)
    """
    word_count = len(words)
    if format_type == SeedQRType.COMPACT:
        data = encode_compact(words)
        qr_size = 21 if word_count == 12 else 25
    else:
        data = encode_standard(words)
        qr_size = 25 if word_count == 12 else 29
    return data, qr_size
