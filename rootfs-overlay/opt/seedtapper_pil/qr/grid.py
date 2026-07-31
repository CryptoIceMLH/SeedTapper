"""
QR Grid data structure with SeedSigner-style templates
"""


class QRGrid:
    """
    Represents a QR code grid that can be manually edited
    """

    def __init__(self, size=25):
        """
        Initialize QR grid
        Args:
            size: 21 or 25 (for 12/24 word seeds)
        """
        if size not in [21, 25, 29]:
            raise ValueError("QR grid size must be 21, 25, or 29")

        self.size = size
        self.grid = [[0] * size for _ in range(size)]  # 0=white (untouched), 1=black (LASER)
        self.template_mask = [[0] * size for _ in range(size)]  # Marks non-editable squares

        # Initialize with QR code template (position markers, etc.)
        self._apply_template()

    def _apply_template(self):
        """
        Apply QR code template with fixed/locked patterns
        Based on user's template images (no timing patterns - just position markers)
        """
        # Three corner position markers (7x7 each)
        self._draw_position_marker(0, 0)  # Top-left
        self._draw_position_marker(0, self.size - 7)  # Top-right
        self._draw_position_marker(self.size - 7, 0)  # Bottom-left

        # Alignment marker (lower-right) - for 25x25 and 29x29
        if self.size == 25:
            # 5x5 alignment marker at position (16, 16)
            self._draw_alignment_marker(16, 16)
        elif self.size == 29:
            # 5x5 alignment marker at position (22, 22)
            self._draw_alignment_marker(22, 22)

    def _draw_position_marker(self, row, col):
        """
        Draw a 7x7 position detection pattern (corner markers)

        Pattern:
        ███████
        █     █
        █ ███ █
        █ ███ █
        █ ███ █
        █     █
        ███████
        """
        for i in range(7):
            for j in range(7):
                self.template_mask[row + i][col + j] = 1  # Lock all squares

                # Outer ring (black)
                if i == 0 or i == 6 or j == 0 or j == 6:
                    self.grid[row + i][col + j] = 1
                # White ring
                elif i == 1 or i == 5 or j == 1 or j == 5:
                    self.grid[row + i][col + j] = 0
                # Inner 3x3 square (black)
                else:
                    self.grid[row + i][col + j] = 1

    def _draw_alignment_marker(self, row, col):
        """
        Draw a 5x5 alignment marker (lower-right on 25x25 grids only)
        Position: (16, 16) for 25x25

        Pattern:
        █████
        █   █
        █ █ █
        █   █
        █████
        """
        for i in range(5):
            for j in range(5):
                self.template_mask[row + i][col + j] = 1  # Lock all squares

                # Outer ring (black)
                if i == 0 or i == 4 or j == 0 or j == 4:
                    self.grid[row + i][col + j] = 1
                # White ring
                elif i == 1 or i == 3 or j == 1 or j == 3:
                    self.grid[row + i][col + j] = 0
                # Center dot (black)
                elif i == 2 and j == 2:
                    self.grid[row + i][col + j] = 1

    def toggle_square(self, row, col):
        """
        Toggle square at position (only if not a template square)
        Args:
            row: Row index (0 to size-1)
            col: Column index (0 to size-1)
        Returns:
            bool: True if toggled, False if locked (template square)
        """
        if 0 <= row < self.size and 0 <= col < self.size:
            # Check if this is a template square (locked)
            if self.template_mask[row][col] == 1:
                return False  # Can't edit template squares
            self.grid[row][col] = 1 - self.grid[row][col]
            return True
        return False

    def set_square(self, row, col, value):
        """
        Set square to specific value
        Args:
            row: Row index
            col: Column index
            value: 0 (white) or 1 (black)
        """
        if 0 <= row < self.size and 0 <= col < self.size:
            self.grid[row][col] = 1 if value else 0

    def get_square(self, row, col):
        """Get value of square at position"""
        if 0 <= row < self.size and 0 <= col < self.size:
            return int(self.grid[row][col])
        return 0

    def clear(self):
        """Clear entire grid and reapply template"""
        self.grid = [[0] * self.size for _ in range(self.size)]
        self.template_mask = [[0] * self.size for _ in range(self.size)]
        self._apply_template()

    def is_template_square(self, row, col):
        """Check if a square is part of the template (non-editable)"""
        if 0 <= row < self.size and 0 <= col < self.size:
            return bool(self.template_mask[row][col])
        return False

    def get_filled_count(self):
        """Return count of filled (black) squares"""
        return sum(sum(row) for row in self.grid)

    def get_total_squares(self):
        """Return total number of squares"""
        return self.size * self.size

    def to_array(self):
        """Return list representation (copy)"""
        return [row[:] for row in self.grid]

    def from_array(self, array):
        """Load from list array"""
        if len(array) == self.size and all(len(row) == self.size for row in array):
            self.grid = [row[:] for row in array]
        else:
            raise ValueError(f"Array must be {self.size}x{self.size}")
