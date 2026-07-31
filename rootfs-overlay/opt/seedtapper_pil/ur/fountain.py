"""
Fountain code decoder for multi-part UR (BCR-2020-005).
Implements the Luby Transform fountain code subset used by UR.

Simple (non-rateless) multi-part mode only:
UR multi-part frames use sequential parts, not full fountain codes.
Each frame carries one fragment. We just need to collect all unique fragments.
"""

import hashlib


class FountainDecoder:
    """
    Collects multi-part UR fragments and reassembles them.

    UR multi-part format:
        ur:<type>/<seq_num>-<seq_total>/<bytewords_payload>

    Each fragment is XOR'd with its part index for fountain coding.
    In practice, the simple sequential mode just needs all parts collected.
    """

    def __init__(self):
        self.seq_total = 0
        self.parts = {}  # seq_num -> raw_payload_bytes
        self.message_len = 0
        self.checksum = 0
        self.result = None

    @property
    def is_complete(self):
        """True when all parts have been received."""
        if self.seq_total == 0:
            return False
        return len(self.parts) >= self.seq_total

    @property
    def progress(self):
        """Returns (received, total) tuple."""
        return (len(self.parts), self.seq_total)

    @property
    def progress_pct(self):
        """Returns percentage 0-100."""
        if self.seq_total == 0:
            return 0
        return int(len(self.parts) / self.seq_total * 100)

    def receive_part(self, seq_num, seq_total, payload_bytes):
        """
        Receive a decoded fragment.

        Args:
            seq_num: 1-based sequence number
            seq_total: total number of parts
            payload_bytes: decoded bytewords payload for this part

        Returns:
            True if this was a new part, False if duplicate
        """
        if self.seq_total == 0:
            self.seq_total = seq_total
        elif self.seq_total != seq_total:
            raise ValueError(
                f"Inconsistent seq_total: expected {self.seq_total}, got {seq_total}"
            )

        if seq_num in self.parts:
            return False  # Duplicate

        self.parts[seq_num] = payload_bytes
        return True

    def get_message(self):
        """
        Reassemble the complete message from all parts.
        Returns bytes or None if not complete.
        """
        if not self.is_complete:
            return None

        if self.result is not None:
            return self.result

        # Concatenate parts in order
        ordered = []
        for i in range(1, self.seq_total + 1):
            if i not in self.parts:
                return None
            ordered.append(self.parts[i])

        self.result = b''.join(ordered)
        return self.result

    def reset(self):
        """Reset decoder for a new UR message."""
        self.seq_total = 0
        self.parts = {}
        self.message_len = 0
        self.checksum = 0
        self.result = None
