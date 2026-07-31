"""
Main Application - PIL-based screen manager with framebuffer rendering
"""

from PIL import Image
import os
import mmap
import fcntl
import struct
from typing import Dict, Optional


class ScreenManager:
    """Manages multiple screens and transitions between them"""
    def __init__(self, width: int = 1280, height: int = 800, rotate_display: int = 90):
        self.width = width
        self.height = height
        self.rotate_display = rotate_display
        self.screens: Dict[str, 'Screen'] = {}
        self.current_screen: Optional['Screen'] = None
        self.framebuffer = None
        self.fb_mmap = None
        self.fb_width = width
        self.fb_height = height
        self.fb_bpp = 32

        # Create canvas for rendering (in logical orientation - landscape)
        self.canvas = Image.new('RGB', (width, height), color=(0, 0, 0))

        # Open and configure framebuffer
        try:
            self.framebuffer = open('/dev/fb0', 'r+b', buffering=0)
            self._init_framebuffer()
        except Exception:
            pass  # Running without framebuffer (preview mode)

    def _init_framebuffer(self):
        """Initialize framebuffer with proper settings"""
        if not self.framebuffer:
            return

        try:
            FBIOGET_VSCREENINFO = 0x4600
            fb_info = bytearray(160)
            fcntl.ioctl(self.framebuffer, FBIOGET_VSCREENINFO, fb_info)

            xres, yres, xres_virtual, yres_virtual = struct.unpack_from('IIII', fb_info, 0)
            bpp = struct.unpack_from('I', fb_info, 24)[0]

            self.fb_width = xres
            self.fb_height = yres
            self.fb_bpp = bpp

            # Memory map the framebuffer
            fb_size = self.fb_width * self.fb_height * (self.fb_bpp // 8)
            self.fb_mmap = mmap.mmap(self.framebuffer.fileno(), fb_size)

            # Clear framebuffer (fill with black)
            self.fb_mmap.seek(0)
            self.fb_mmap.write(b'\x00' * fb_size)

        except Exception:
            self.fb_mmap = None

    def add_screen(self, name: str, screen: 'Screen'):
        """Add a screen to the manager"""
        screen.manager = self
        screen.name = name
        self.screens[name] = screen

    def goto(self, screen_name: str):
        """Switch to a different screen"""
        if screen_name in self.screens:
            if self.current_screen:
                self.current_screen.on_leave()

            self.current_screen = self.screens[screen_name]
            self.current_screen.on_enter()
            self.render()

    def _render_to_canvas(self):
        """Render current screen to canvas (without writing to framebuffer)"""
        if not self.current_screen:
            return

        self.canvas.paste((0, 0, 0), (0, 0, self.width, self.height))
        self.current_screen.render(self.canvas)

    def _write_to_framebuffer(self):
        """Write canvas to framebuffer"""
        if not self.fb_mmap:
            return

        try:
            output_image = self.canvas
            if self.rotate_display == 90:
                output_image = self.canvas.transpose(Image.ROTATE_270)
            elif self.rotate_display == 270:
                output_image = self.canvas.transpose(Image.ROTATE_90)
            elif self.rotate_display == 180:
                output_image = self.canvas.transpose(Image.ROTATE_180)

            if self.fb_bpp == 32:
                r, g, b = output_image.split()
                a = Image.new('L', output_image.size, 255)
                img_bgra = Image.merge('RGBA', (b, g, r, a))
                raw_data = img_bgra.tobytes()
            elif self.fb_bpp == 24:
                r, g, b = output_image.split()
                img_bgr = Image.merge('RGB', (b, g, r))
                raw_data = img_bgr.tobytes()
            elif self.fb_bpp == 16:
                raw_data = output_image.convert('RGB').tobytes()
            else:
                raw_data = output_image.convert('RGB').tobytes()

            self.fb_mmap.seek(0)
            self.fb_mmap.write(raw_data)

        except Exception:
            pass

    def render(self):
        """Render current screen to canvas and framebuffer"""
        self._render_to_canvas()
        self._write_to_framebuffer()

    def handle_touch(self, x: int, y: int):
        """Handle touch event"""
        if not self.current_screen:
            return

        self.current_screen.handle_touch(x, y)
        self._render_to_canvas()

        # Draw touch feedback AFTER rendering (so it's visible)
        from PIL import ImageDraw
        draw = ImageDraw.Draw(self.canvas)
        draw.ellipse((x-20, y-20, x+20, y+20), fill=(255, 0, 0))

        self._write_to_framebuffer()

    def update_hold(self, x: int, y: int, duration: float):
        """Update hold state for hold-to-confirm widgets during continuous touch"""
        if self.current_screen and hasattr(self.current_screen, 'update_hold'):
            self.current_screen.update_hold(x, y, duration)
            self._render_to_canvas()
            self._write_to_framebuffer()

    def run(self):
        """Main application loop"""
        if self.screens:
            first_screen = list(self.screens.keys())[0]
            self.goto(first_screen)


class Screen:
    """Base screen class"""
    def __init__(self):
        self.manager: Optional[ScreenManager] = None
        self.name: str = ""
        self.widgets = []
        self.needs_continuous_rendering = False

    def on_enter(self):
        """Called when screen is entered"""
        pass

    def on_leave(self):
        """Called when screen is left"""
        pass

    def render(self, canvas: Image.Image):
        """Render all widgets to canvas"""
        for widget in self.widgets:
            widget.render(canvas)

    def handle_touch(self, x: int, y: int):
        """Handle touch event - check all widgets"""
        for widget in reversed(self.widgets):
            if hasattr(widget, 'handle_touch'):
                if widget.handle_touch(x, y):
                    if hasattr(widget, 'handle_press'):
                        widget.handle_press()
                    break

    def update_hold(self, x: int, y: int, duration: float):
        """Override in screens that need hold-to-confirm"""
        pass

    def goto_screen(self, screen_name: str):
        """Navigate to another screen"""
        if self.manager:
            self.manager.goto(screen_name)
