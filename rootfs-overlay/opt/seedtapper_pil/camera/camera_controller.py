"""
Camera Controller - Pi 5 libcamera streaming via rpicam-vid
Continuous MJPEG stream for fast QR scanning (15-20fps vs 4fps with rpicam-still)
"""
import time
import io
import threading


class CameraController:
    """
    Camera interface for Raspberry Pi 5 with Camera Module 2 (IMX219)
    Uses rpicam-vid for continuous MJPEG streaming (not one-shot rpicam-still)
    Uses libzbar via ctypes for QR code detection (not the broken zbar C extension)
    """

    def __init__(self):
        self.camera = None
        self.preview_size = (640, 480)  # VGA 4:3, works with zbar 0.23
        self.camera_available = False

        # Camera tuning parameters
        self.brightness = 0.0  # EV compensation (-2.0 to +2.0)
        self.sharpness = 1.5
        self.contrast = 1.1

        # Streaming state
        self._video_proc = None
        self._reader_thread = None
        self._latest_frame = None
        self._frame_lock = threading.Lock()
        self._proc_lock = threading.Lock()  # Prevents concurrent start/stop
        self._running = False
        self._restarting = False  # Flag so scan loop doesn't fight restarts

        # Brightness debounce
        self._pending_brightness = None
        self._brightness_timer = None

        # Debug/stats
        self.frame_count = 0
        self.last_error = None
        self.last_capture_ms = 0
        self.last_scan_ms = 0

        # QR scanner (ctypes wrapper around libzbar)
        self._qr_scanner = None

        # Try to import libraries
        try:
            from PIL import Image
            import subprocess

            # Check if rpicam-vid command exists
            if subprocess.run(['which', 'rpicam-vid'], capture_output=True).returncode == 0:
                self.Image = Image
                self.subprocess = subprocess
                self.camera_available = True

                # Load ctypes zbar scanner
                try:
                    from qr.zbar_scanner import ZBarScanner
                    self._qr_scanner = ZBarScanner()
                except Exception:
                    self.camera_available = False
            else:
                self.camera_available = False
        except ImportError:
            self.camera_available = False

    def start(self):
        """Start continuous MJPEG stream from rpicam-vid"""
        if not self.camera_available:
            raise RuntimeError("Camera libraries not available")

        with self._proc_lock:
            self._start_locked()

    def _start_locked(self):
        """Internal start - must be called with _proc_lock held"""
        # Kill any existing process
        self._stop_process_locked()

        ev_rounded = round(self.brightness, 1)

        cmd = [
            'rpicam-vid',
            '--width', str(self.preview_size[0]),
            '--height', str(self.preview_size[1]),
            '--codec', 'mjpeg',
            '--quality', '90',
            '--framerate', '12',  # SeedSigner uses 12fps for QR scanning
            '--timeout', '0',
            '--nopreview',
            '--sharpness', str(self.sharpness),
            '--contrast', str(self.contrast),
            '--denoise', 'cdn_off',
            '--ev', str(ev_rounded),
            '-o', '-'
        ]

        # IMPORTANT: stderr=DEVNULL to prevent pipe deadlock.
        # rpicam-vid writes heavy libcamera debug output to stderr.
        # If piped but not drained, the 64KB pipe buffer fills up,
        # blocking rpicam-vid from writing stdout (MJPEG frames).
        self._video_proc = self.subprocess.Popen(
            cmd,
            stdout=self.subprocess.PIPE,
            stderr=self.subprocess.DEVNULL,
            bufsize=0
        )

        # Check if process died immediately
        time.sleep(0.5)
        ret = self._video_proc.poll()
        if ret is not None:
            self.last_error = f"rpicam-vid exited immediately (code {ret})"
            self._video_proc = None
            raise RuntimeError(self.last_error)

        self._running = True
        self.camera = True
        self.frame_count = 0
        self.last_error = None

        # Start reader thread to continuously grab frames from the pipe
        self._reader_thread = threading.Thread(target=self._frame_reader, daemon=True)
        self._reader_thread.start()

    def stop(self):
        """Stop camera stream"""
        with self._proc_lock:
            self._running = False
            self._stop_process_locked()
            self.camera = None

    def _stop_process_locked(self):
        """Kill rpicam-vid process if running. Must hold _proc_lock."""
        if self._video_proc:
            try:
                self._video_proc.terminate()
                self._video_proc.wait(timeout=2)
            except Exception:
                try:
                    self._video_proc.kill()
                except Exception:
                    pass
            self._video_proc = None

    def _frame_reader(self):
        """
        Background thread: read MJPEG frames from rpicam-vid stdout.
        MJPEG = sequence of JPEG images. Each starts with FF D8, ends with FF D9.
        We read in chunks and extract complete JPEG frames.
        """
        buf = bytearray()
        CHUNK_SIZE = 32768  # 32KB chunks for 512x384 MJPEG

        while self._running and self._video_proc:
            try:
                chunk = self._video_proc.stdout.read(CHUNK_SIZE)
                if not chunk:
                    if self._running and not self._restarting:
                        self.last_error = "rpicam-vid stream ended unexpectedly"
                    break

                buf.extend(chunk)

                # Extract complete JPEG frames from buffer
                while True:
                    # Find SOI marker (FF D8)
                    soi = buf.find(b'\xff\xd8')
                    if soi < 0:
                        buf.clear()
                        break

                    # Discard anything before SOI
                    if soi > 0:
                        del buf[:soi]

                    # Find EOI marker (FF D9) after SOI
                    eoi = buf.find(b'\xff\xd9', 2)
                    if eoi < 0:
                        break

                    # Extract complete JPEG frame (including EOI marker)
                    frame_data = bytes(buf[:eoi + 2])
                    del buf[:eoi + 2]

                    # Decode JPEG to PIL Image
                    t0 = time.time()
                    try:
                        img = self.Image.open(io.BytesIO(frame_data))
                        img.load()  # Force decode
                        self.last_capture_ms = int((time.time() - t0) * 1000)

                        with self._frame_lock:
                            self._latest_frame = img
                            self.frame_count += 1
                    except Exception as e:
                        self.last_error = f"JPEG decode: {e}"

            except Exception as e:
                if self._running and not self._restarting:
                    self.last_error = f"Reader: {e}"
                break

    def get_latest_frame(self):
        """
        Get the most recent frame (non-blocking).
        Returns: PIL Image or None if no frame available yet.
        """
        with self._frame_lock:
            return self._latest_frame

    def capture_frame(self):
        """
        Get latest frame (compatibility with old interface).
        Returns: PIL Image or None
        """
        frame = self.get_latest_frame()
        if frame is None:
            raise RuntimeError("No frame available")
        return frame

    def scan_region(self, frame, crop_box=None):
        """
        Scan a region of the frame for QR codes using libzbar (ctypes).

        Args:
            frame: PIL Image (full camera frame)
            crop_box: Optional (left, top, right, bottom) tuple in camera pixel coords.
                      If None, scans full frame.

        Returns: QR data as bytes, or None if no QR found
        """
        if frame is None or self._qr_scanner is None:
            return None

        t0 = time.time()

        try:
            # Crop to detection box if specified
            if crop_box:
                region = frame.crop(crop_box)
            else:
                region = frame

            # Scan using ctypes zbar wrapper
            result = self._qr_scanner.scan(region)
            self.last_scan_ms = int((time.time() - t0) * 1000)
            return result

        except Exception as e:
            self.last_error = str(e)
            self.last_scan_ms = int((time.time() - t0) * 1000)

        return None

    def capture_and_scan(self, crop_box=None):
        """
        Get latest frame and scan for QR (compatibility wrapper).
        Returns: (PIL Image, bytes|None)
        """
        frame = self.get_latest_frame()
        if frame is None:
            return None, None

        qr_data = self.scan_region(frame, crop_box)
        return frame, qr_data

    def set_brightness(self, ev_value: float):
        """Set brightness via EV compensation (-2.0 to +2.0) with debounce"""
        new_val = round(max(-2.0, min(2.0, ev_value)), 1)
        if new_val == round(self.brightness, 1):
            return  # No meaningful change

        self.brightness = new_val

        # Debounce: cancel any pending restart, schedule a new one in 0.4s
        # This prevents restarting rpicam-vid on every pixel of slider drag
        if self._brightness_timer:
            self._brightness_timer.cancel()

        if self._running:
            self._brightness_timer = threading.Timer(0.4, self._apply_brightness)
            self._brightness_timer.daemon = True
            self._brightness_timer.start()

    def _apply_brightness(self):
        """Actually restart stream with new brightness (called after debounce)"""
        self._brightness_timer = None
        if self._running:
            self._restart_stream()

    def _restart_stream(self):
        """Restart rpicam-vid with updated parameters"""
        with self._proc_lock:
            if not self._running:
                return
            self._restarting = True
            self._running = False
            self._stop_process_locked()
            time.sleep(0.3)  # Brief pause for camera release
            try:
                self._start_locked()
            finally:
                self._restarting = False

    def set_sharpness(self, value: float):
        """Set sharpness (0.0 to 16.0, default 1.5)"""
        self.sharpness = max(0.0, min(16.0, value))

    def set_contrast(self, value: float):
        """Set contrast (0.0 to 32.0, default 1.1)"""
        self.contrast = max(0.0, min(32.0, value))

    def is_available(self):
        """Check if camera hardware and libraries are available"""
        return self.camera_available

    def is_streaming(self):
        """Check if rpicam-vid process is alive and producing frames"""
        if self._restarting:
            return True  # Don't report dead during brightness restart
        if not self._running or not self._video_proc:
            return False
        return self._video_proc.poll() is None

    def scan_qr(self, return_bytes=True):
        """Legacy: scan QR from latest frame (full frame)"""
        frame = self.get_latest_frame()
        if frame is None:
            return None
        return self.scan_region(frame)
