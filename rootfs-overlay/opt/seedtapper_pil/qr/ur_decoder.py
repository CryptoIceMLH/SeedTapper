"""
QR UR Decoder - Wrapper for the UR library, used by the QR scanner.
Provides a simple interface for detecting and decoding animated UR QR codes.
"""

import sys
import os

# Ensure the ur package is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from ur.ur_decoder import URDecoder, URResult, URType


def is_ur_frame(qr_text):
    """Check if a QR scan result is a UR frame."""
    return URDecoder.is_ur(qr_text)


def create_decoder():
    """Create a new URDecoder instance for multi-frame scanning."""
    return URDecoder()
