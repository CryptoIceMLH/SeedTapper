"""
Bytewords encoding/decoding for UR (Blockchain Commons BCR-2020-012).
Minimal style: 2-letter abbreviations used in UR QR payloads.
"""

import struct
import zlib

# The 256 Bytewords (index = byte value) — official BCR-2020-012 table
BYTEWORDS = [
    "able", "acid", "also", "apex", "aqua", "arch", "atom", "aunt",  # 0x00
    "away", "axis", "back", "bald", "barn", "belt", "beta", "bias",  # 0x08
    "blue", "body", "brag", "brew", "bulb", "buzz", "calm", "cash",  # 0x10
    "cats", "chef", "city", "claw", "code", "cola", "cook", "cost",  # 0x18
    "crux", "curl", "cusp", "cyan", "dark", "data", "days", "deli",  # 0x20
    "dice", "diet", "door", "down", "draw", "drop", "drum", "dull",  # 0x28
    "duty", "each", "easy", "echo", "edge", "epic", "even", "exam",  # 0x30
    "exit", "eyes", "fact", "fair", "fern", "figs", "film", "fish",  # 0x38
    "fizz", "flap", "flew", "flux", "foxy", "free", "frog", "fuel",  # 0x40
    "fund", "gala", "game", "gear", "gems", "gift", "girl", "glow",  # 0x48
    "good", "gray", "grim", "guru", "gush", "gyro", "half", "hang",  # 0x50
    "hard", "hawk", "heat", "help", "high", "hill", "holy", "hope",  # 0x58
    "horn", "huts", "iced", "idea", "idle", "inch", "inky", "into",  # 0x60
    "iris", "iron", "item", "jade", "jazz", "join", "jolt", "jowl",  # 0x68
    "judo", "jugs", "jump", "junk", "jury", "keep", "keno", "kept",  # 0x70
    "keys", "kick", "kiln", "king", "kite", "kiwi", "knob", "lamb",  # 0x78
    "lava", "lazy", "leaf", "legs", "liar", "limp", "lion", "list",  # 0x80
    "logo", "loud", "love", "luau", "luck", "lung", "main", "many",  # 0x88
    "math", "maze", "memo", "menu", "meow", "mild", "mint", "miss",  # 0x90
    "monk", "nail", "navy", "need", "news", "next", "noon", "note",  # 0x98
    "numb", "obey", "oboe", "omit", "onyx", "open", "oval", "owls",  # 0xA0
    "paid", "part", "peck", "play", "plus", "poem", "pool", "pose",  # 0xA8
    "puff", "puma", "purr", "quad", "quiz", "race", "ramp", "real",  # 0xB0
    "redo", "rich", "road", "rock", "roof", "ruby", "ruin", "runs",  # 0xB8
    "rust", "safe", "saga", "scar", "sets", "silk", "skew", "slot",  # 0xC0
    "soap", "solo", "song", "stub", "surf", "swan", "taco", "task",  # 0xC8
    "taxi", "tent", "tied", "time", "tiny", "toil", "tomb", "toys",  # 0xD0
    "trip", "tuna", "twin", "ugly", "undo", "unit", "urge", "user",  # 0xD8
    "vast", "very", "veto", "vial", "vibe", "view", "visa", "void",  # 0xE0
    "vows", "wall", "wand", "warm", "wasp", "wave", "waxy", "webs",  # 0xE8
    "what", "when", "whiz", "wolf", "work", "yank", "yawn", "yell",  # 0xF0
    "yoga", "yurt", "zaps", "zero", "zest", "zinc", "zone", "zoom",  # 0xF8
]

# Build reverse lookup: first+last char -> byte value (minimal encoding)
_MINIMAL_LOOKUP = {}
for i, word in enumerate(BYTEWORDS):
    _MINIMAL_LOOKUP[word[0] + word[-1]] = i

# Full word lookup
_WORD_LOOKUP = {}
for i, word in enumerate(BYTEWORDS):
    _WORD_LOOKUP[word] = i


def _crc32_bytes(data):
    """CRC-32 as 4 big-endian bytes, per BCR-2020-012."""
    crc = zlib.crc32(data) & 0xFFFFFFFF
    return struct.pack('>I', crc)


def decode_minimal(encoded):
    """
    Decode bytewords minimal encoding (2-letter per byte, used in UR QR payloads).
    Returns bytes.
    """
    encoded = encoded.lower()
    if len(encoded) % 2 != 0:
        raise ValueError(f"Invalid minimal bytewords length: {len(encoded)}")

    result = bytearray()
    for i in range(0, len(encoded), 2):
        pair = encoded[i:i+2]
        if pair not in _MINIMAL_LOOKUP:
            raise ValueError(f"Invalid bytewords pair: {pair}")
        result.append(_MINIMAL_LOOKUP[pair])

    # Last 4 bytes are checksum
    if len(result) < 5:
        raise ValueError("Bytewords data too short for checksum")

    payload = bytes(result[:-4])
    checksum = bytes(result[-4:])

    expected = _crc32_bytes(payload)
    if checksum != expected:
        raise ValueError("Bytewords checksum mismatch")

    return payload
