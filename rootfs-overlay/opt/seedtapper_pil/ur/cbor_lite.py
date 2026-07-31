"""
Minimal CBOR decoder - enough to decode UR payloads (crypto-output, crypto-account).
Only supports the subset needed for wallet descriptors.

Spec: RFC 8949 (CBOR)
"""

import struct


def decode_cbor(data):
    """
    Decode a CBOR-encoded bytes object.
    Returns the decoded Python object.
    """
    result, _ = _decode_item(data, 0)
    return result


def _decode_item(data, offset):
    """Decode one CBOR item at offset. Returns (value, new_offset)."""
    if offset >= len(data):
        raise ValueError("CBOR: unexpected end of data")

    initial = data[offset]
    major = (initial >> 5) & 0x07
    info = initial & 0x1F
    offset += 1

    # Decode the argument (length/value)
    arg, offset = _decode_arg(data, offset, info)

    if major == 0:
        # Unsigned integer
        return arg, offset

    elif major == 1:
        # Negative integer
        return -1 - arg, offset

    elif major == 2:
        # Byte string
        return data[offset:offset + arg], offset + arg

    elif major == 3:
        # Text string
        return data[offset:offset + arg].decode('utf-8'), offset + arg

    elif major == 4:
        # Array
        items = []
        for _ in range(arg):
            item, offset = _decode_item(data, offset)
            items.append(item)
        return items, offset

    elif major == 5:
        # Map
        result = {}
        for _ in range(arg):
            key, offset = _decode_item(data, offset)
            val, offset = _decode_item(data, offset)
            result[key] = val
        return result, offset

    elif major == 6:
        # Tag (semantic tag wrapping another item)
        value, offset = _decode_item(data, offset)
        return {'tag': arg, 'value': value}, offset

    elif major == 7:
        # Simple values / float
        if info == 20:
            return False, offset - 1 + 1
        elif info == 21:
            return True, offset - 1 + 1
        elif info == 22:
            return None, offset - 1 + 1
        elif info == 25:
            # float16 - skip
            return 0.0, offset + 2
        elif info == 26:
            val = struct.unpack('>f', data[offset:offset+4])[0]
            return val, offset + 4
        elif info == 27:
            val = struct.unpack('>d', data[offset:offset+8])[0]
            return val, offset + 8
        else:
            return arg, offset

    raise ValueError(f"CBOR: unsupported major type {major}")


def _decode_arg(data, offset, info):
    """Decode the argument value based on additional info."""
    if info < 24:
        return info, offset
    elif info == 24:
        return data[offset], offset + 1
    elif info == 25:
        return struct.unpack('>H', data[offset:offset+2])[0], offset + 2
    elif info == 26:
        return struct.unpack('>I', data[offset:offset+4])[0], offset + 4
    elif info == 27:
        return struct.unpack('>Q', data[offset:offset+8])[0], offset + 8
    elif info == 31:
        # Indefinite length - return 0, handled by caller
        return 0, offset
    else:
        raise ValueError(f"CBOR: invalid additional info {info}")
