#!/usr/bin/env python3
"""
SeedTapper v2.3 - Air-gapped Bitcoin seed engraving device
PIL UI Main Entry Point — Production (no logging, no disk writes)
"""

import sys
import os
import time
import select

# Add current directory to path
sys.path.insert(0, os.path.dirname(__file__))

from ui.app import ScreenManager
from ui.home_screen import HomeScreen
from ui.qr_builder_screen import QRBuilderScreen
from ui.text_entry_screen import TextEntryScreen
from ui.settings_screen import SettingsScreen
from ui.preview_screen import PreviewScreen
from ui.engraving_screen import EngravingScreen
from ui.qr_scanner_screen import QRScannerScreen
from ui.engrave_options_screen import EngraveOptionsScreen
from ui.preflight_screen import PreflightScreen
from camera.camera_controller import CameraController

# Graceful fallback if optional screens are missing
try:
    from ui.seed_verify_screen import SeedVerifyScreen
    SEED_VERIFY_AVAILABLE = True
except ImportError:
    SEED_VERIFY_AVAILABLE = False

try:
    from ui.word_preview_screen import WordPreviewScreen
    WORD_PREVIEW_AVAILABLE = True
except ImportError:
    WORD_PREVIEW_AVAILABLE = False

try:
    from ui.keyboard_screen import KeyboardScreen
    KEYBOARD_AVAILABLE = True
except ImportError:
    KEYBOARD_AVAILABLE = False

try:
    from ui.multisig_verify_screen import MultisigVerifyScreen
    MULTISIG_AVAILABLE = True
except ImportError:
    MULTISIG_AVAILABLE = False

try:
    from ui.mode_select_screen import ModeSelectScreen
    MODE_SELECT_AVAILABLE = True
except ImportError:
    MODE_SELECT_AVAILABLE = False

try:
    import evdev
    EVDEV_AVAILABLE = True
except ImportError:
    EVDEV_AVAILABLE = False


def find_touchscreen():
    """Find touchscreen input device - specifically Goodix for Touch Display 2"""
    if not EVDEV_AVAILABLE:
        return None

    try:
        devices = [evdev.InputDevice(path) for path in evdev.list_devices()]

        # Priority 1: Look for Goodix touchscreen (official Touch Display 2)
        for device in devices:
            if "Goodix" in device.name or "goodix" in device.name.lower():
                return device

        # Priority 2: Look for any touchscreen by name
        for device in devices:
            name_lower = device.name.lower()
            if "touch" in name_lower or "capacitive" in name_lower:
                return device

        # Priority 3: Check capabilities for touchscreen (ABS + KEY)
        for device in devices:
            caps = device.capabilities(verbose=False)
            has_abs = evdev.ecodes.EV_ABS in caps
            has_key = evdev.ecodes.EV_KEY in caps
            if has_abs and has_key:
                return device

        # Priority 4: Fallback - any device with ABS positioning
        for device in devices:
            caps = device.capabilities(verbose=False)
            if evdev.ecodes.EV_ABS in caps:
                return device

        return None
    except Exception:
        return None


def main():
    """Main application entry point"""
    # Find touchscreen FIRST so we can show status on screen
    touchscreen = find_touchscreen()
    touch_status = "OK" if touchscreen else "NO DEVICE"

    # Initialize camera controller
    camera = CameraController()

    # Initialize shared laser controller (single USB connection for all screens)
    try:
        from laser.controller import LaserController
        laser = LaserController()
    except Exception:
        laser = None

    # Create screen manager with rotation
    # App renders 1280x720 landscape, rotates 90° CW to 720x1280 for framebuffer
    manager = ScreenManager(width=1280, height=720, rotate_display=90)

    # Add all screens with touch status and shared laser
    manager.add_screen('home', HomeScreen(touch_status=touch_status, laser=laser))
    manager.add_screen('qr_scanner', QRScannerScreen(camera))
    if SEED_VERIFY_AVAILABLE:
        manager.add_screen('seed_verify', SeedVerifyScreen())
    manager.add_screen('qr_builder', QRBuilderScreen())
    manager.add_screen('text_entry', TextEntryScreen())
    manager.add_screen('engrave_options', EngraveOptionsScreen())
    manager.add_screen('preflight', PreflightScreen())
    manager.add_screen('settings', SettingsScreen(laser=laser))
    manager.add_screen('preview', PreviewScreen(laser=laser))
    manager.add_screen('engraving', EngravingScreen(laser=laser))
    if WORD_PREVIEW_AVAILABLE:
        manager.add_screen('word_preview', WordPreviewScreen(laser=laser))
    if KEYBOARD_AVAILABLE:
        manager.add_screen('keyboard', KeyboardScreen())
    if MULTISIG_AVAILABLE:
        manager.add_screen('multisig_verify', MultisigVerifyScreen())
    if MODE_SELECT_AVAILABLE:
        manager.add_screen('mode_select', ModeSelectScreen())

    # Run app
    manager.run()

    # Notify user: system is running from RAM, SD card can be removed
    try:
        home = manager.screens.get('home')
        if home and hasattr(home, 'sd_notice'):
            home.sd_notice.text = "SD card can now be removed safely"
            manager.render()
    except Exception:
        pass

    # Touch event loop with non-blocking event polling
    try:
        if touchscreen:
            touch_x = 0
            touch_y = 0
            touch_down_time = 0
            touch_is_down = False

            while True:
                # Poll for touch events with timeout (33ms = ~30 FPS)
                r, w, x = select.select([touchscreen.fd], [], [], 0.033)

                if r:
                    try:
                        for event in touchscreen.read():
                            if event.type == evdev.ecodes.EV_ABS:
                                if event.code == evdev.ecodes.ABS_X:
                                    touch_x = event.value
                                elif event.code == evdev.ecodes.ABS_Y:
                                    touch_y = event.value

                            elif event.type == evdev.ecodes.EV_KEY:
                                if event.code == evdev.ecodes.BTN_TOUCH:
                                    if event.value == 1:
                                        touch_down_time = time.time()
                                        touch_is_down = True
                                    elif event.value == 0:
                                        touch_is_down = False
                                        touch_down_time = 0
                                        manager.handle_touch(touch_x, touch_y)

                    except BlockingIOError:
                        pass

                # Update hold state while finger is down (for hold-to-confirm)
                if touch_is_down and touch_down_time > 0:
                    hold_duration = time.time() - touch_down_time
                    manager.update_hold(touch_x, touch_y, hold_duration)

                # Continuous rendering for screens that need it (e.g., camera preview)
                if manager.current_screen and getattr(manager.current_screen, 'needs_continuous_rendering', False):
                    manager.render()
        else:
            # No touch input - run continuous rendering loop
            target_fps = 30
            frame_time = 1.0 / target_fps

            while True:
                start = time.time()
                manager.render()
                elapsed = time.time() - start
                sleep_time = max(0, frame_time - elapsed)
                time.sleep(sleep_time)

    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
