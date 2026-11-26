"""
Chicken2Road Zero-Manual-Touch Autonomous Bot (Single-File Edition)
Uses mss, OpenCV (cv2), NumPy, and PyAutoGUI.

Features:
- Interactive calibration overlay with draggable GO and CASH OUT dots + 3x loupe
- Frame-by-frame chicken auto-detection (handles camera scrolling seamlessly)
- Dynamic next-lane tracking box anchored relative to chicken position
- Full-window background vehicle detection & trajectory tracking
- Safe-gap trigger: clicks GO only after a car enters and clears the next-lane box
- Debounce & post-click cooldown to prevent duplicate GO clicks
- 0 to 10 jump counter -> CASH OUT -> 5s wait -> reset & repeat
- Live debug preview HUD + global ESC emergency stop hotkey
"""

import argparse
import base64
import ctypes
import json
import math
import os
import threading
import time

# Must run BEFORE importing cv2/mss/pyautogui/tkinter so coordinates are 1:1 physical pixels
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import tkinter as tk
from dataclasses import asdict, dataclass, field
from typing import List, Optional, Tuple

import cv2
import mss
import numpy as np
import pyautogui

# Configure PyAutoGUI for responsive input
pyautogui.PAUSE = 0.01
pyautogui.FAILSAFE = False  # Global ESC listener handles emergency stop

CONFIG_FILE = "config.json"

# Embedded clean chicken template (PNG base64) so this script is 100% standalone
_CHICKEN_TEMPLATE_B64 = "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"


# ==============================================================================
# Configuration
# ==============================================================================

@dataclass
class BotConfig:
    go_button: List[int] = field(default_factory=lambda: [909, 538])
    cashout_button: List[int] = field(default_factory=lambda: [776, 538])

    # Lane & Tracking Box Geometry
    lane_spacing: int = 107
    box_width: int = 70
    box_height: int = 90
    box_y_offset: int = -95

    # Autonomous Logic & Timers
    jump_target: int = 3
    post_click_cooldown: float = 0.75
    debounce_duration: float = 0.45
    cashout_wait: float = 3.0
    wait_for_win_banner: bool = True # Optional: click GO early once WIN! banner is detected after cashout
    win_settle_delay: float = 0.35   # Delay after WIN! banner appears before clicking GO
    clear_lane_timeout: float = 2.5  # Trigger GO if lane stays empty for 2.5s (0.0 = strict wait)
    warmup_frames: int = 2           # Stationary frames after cooldown before arming box

    # Vision & Detection Thresholds
    chicken_confidence: float = 0.50
    car_min_contour_area: int = 100
    car_diff_threshold: int = 16
    motion_history: int = 30

    # Capture
    monitor_index: int = 1
    preview_scale: float = 0.5
    auto_place_buttons: bool = True
    auto_scale_geometry: bool = True
    preview_scale: float = 0.5
    auto_place_buttons: bool = True

    def save(self, filepath: str = CONFIG_FILE) -> None:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(asdict(self), f, indent=4)
        print(f"[Config] Saved to {filepath}")

    @classmethod
    def load(cls, filepath: str = CONFIG_FILE) -> "BotConfig":
        if not os.path.exists(filepath):
            cfg = cls()
            cfg.save(filepath)
            return cfg
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
        except Exception as e:
            print(f"[Config] Error loading {filepath}: {e}. Using defaults.")
            return cls()


# ==============================================================================
# Interactive Calibration Overlay
# ==============================================================================

class CalibrationOverlay:
    """Interactive overlay with two draggable dots for GO and CASH OUT buttons."""

    DOT_RADIUS = 22
    HANDLE_HIT_RADIUS = 30

    def __init__(self, cfg: BotConfig, static_image: Optional[np.ndarray] = None):
        self.cfg = cfg
        self.static_image = static_image
        self.go_pos = list(self.cfg.go_button)
        self.cashout_pos = list(self.cfg.cashout_button)
        self.dragging_dot: Optional[str] = None
        self.hover_dot: Optional[str] = None
        self.window_name = "Chicken2Road - Interactive Calibration Overlay"
        self.saved = False
        self.scale = 1.0

    @staticmethod
    def _largest_button_center(mask: np.ndarray, min_y: int) -> Optional[Tuple[int, int]]:
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        best_area = 0.0
        best_center = None
        for cnt in contours:
            x, y, bw, bh = cv2.boundingRect(cnt)
            if y < min_y or bw < 60 or bh < 30:
                continue
            aspect = bw / float(bh)
            if not (0.8 <= aspect <= 5.5):
                continue
            area = cv2.contourArea(cnt)
            if area > best_area:
                best_area = area
                best_center = (x + bw // 2, y + bh // 2)
        return best_center

    @classmethod
    def auto_detect_buttons(cls, img: np.ndarray) -> Tuple[Optional[Tuple[int, int]], Optional[Tuple[int, int]]]:
        h, _ = img.shape[:2]
        min_y = int(h * 0.70)
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

        # Green GO/PLAY button & Yellow/Gold CASH OUT button
        green_mask = cv2.inRange(hsv, np.array([35, 90, 90]), np.array([85, 255, 255]))
        yellow_mask = cv2.inRange(hsv, np.array([15, 110, 140]), np.array([35, 255, 255]))

        go_center = cls._largest_button_center(green_mask, min_y)
        cash_center = cls._largest_button_center(yellow_mask, min_y)
        return go_center, cash_center

    @staticmethod
    def detect_win_banner(img: np.ndarray) -> Tuple[bool, Optional[Tuple[int, int, int, int]]]:
        """Detect the post-cashout 'WIN!' popup (yellow pill above green amount box)."""
        h, w = img.shape[:2]
        x1, y1, x2, y2 = int(w * 0.25), int(h * 0.15), int(w * 0.75), int(h * 0.55)
        roi = img[y1:y2, x1:x2]
        if roi.size == 0:
            return False, None

        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        yellow = cv2.inRange(hsv, np.array([18, 130, 160]), np.array([36, 255, 255]))
        green = cv2.inRange(hsv, np.array([35, 60, 60]), np.array([85, 255, 255]))

        yc, _ = cv2.findContours(yellow, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        gc, _ = cv2.findContours(green, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        yellow_boxes = []
        for c in yc:
            if cv2.contourArea(c) < (w * h) * 0.001:
                continue
            yx, yy, yw, yh = cv2.boundingRect(c)
            aspect = yw / float(max(1, yh))
            if 1.8 <= aspect <= 6.0 and 0.04 * w <= yw <= 0.25 * w:
                yellow_boxes.append((yx, yy, yw, yh))

        for c in gc:
            if cv2.contourArea(c) < (w * h) * 0.004:
                continue
            gx, gy, gw, gh = cv2.boundingRect(c)
            aspect = gw / float(max(1, gh))
            if not (1.5 <= aspect <= 5.5 and 0.08 * w <= gw <= 0.40 * w):
                continue
            gcx = gx + gw * 0.5
            for yx, yy, yw, yh in yellow_boxes:
                ycx = yx + yw * 0.5
                if (gw > yw * 1.2
                        and abs(ycx - gcx) <= gw * 0.25
                        and (gy - yh * 0.8) <= yy <= (gy + gh * 0.35)):
                    bx = x1 + gx
                    by = y1 + min(yy, gy)
                    bh = max(yy + yh, gy + gh) - min(yy, gy)
                    return True, (bx, by, gw, bh)

        return False, None

    def _mouse_callback(self, event, x, y, flags, param):
        rx = int(x / self.scale)
        ry = int(y / self.scale)
        dist_go = math.hypot(rx - self.go_pos[0], ry - self.go_pos[1])
        dist_cash = math.hypot(rx - self.cashout_pos[0], ry - self.cashout_pos[1])

        if dist_go <= self.HANDLE_HIT_RADIUS:
            self.hover_dot = "go"
        elif dist_cash <= self.HANDLE_HIT_RADIUS:
            self.hover_dot = "cashout"
        else:
            self.hover_dot = None

        if event == cv2.EVENT_LBUTTONDOWN:
            if dist_go <= self.HANDLE_HIT_RADIUS:
                self.dragging_dot = "go"
            elif dist_cash <= self.HANDLE_HIT_RADIUS:
                self.dragging_dot = "cashout"
            elif dist_go < dist_cash and dist_go < 150:
                self.go_pos = [rx, ry]
                self.dragging_dot = "go"
            elif dist_cash <= dist_go and dist_cash < 150:
                self.cashout_pos = [rx, ry]
                self.dragging_dot = "cashout"
        elif event == cv2.EVENT_MOUSEMOVE:
            if self.dragging_dot == "go":
                self.go_pos = [rx, ry]
            elif self.dragging_dot == "cashout":
                self.cashout_pos = [rx, ry]
        elif event == cv2.EVENT_LBUTTONUP:
            self.dragging_dot = None

    def _draw_magnifier(self, canvas: np.ndarray, base_img: np.ndarray, tx: int, ty: int):
        h, w = base_img.shape[:2]
        r = 30
        x1, y1 = max(0, tx - r), max(0, ty - r)
        x2, y2 = min(w, tx + r), min(h, ty + r)
        crop = base_img[y1:y2, x1:x2]
        if crop.size == 0:
            return
        zoom_size = 120
        zoomed = cv2.resize(crop, (zoom_size, zoom_size), interpolation=cv2.INTER_NEAREST)
        lx = 20 if tx > w // 2 else w - zoom_size - 20
        ly = 100
        cv2.rectangle(canvas, (lx - 4, ly - 4), (lx + zoom_size + 4, ly + zoom_size + 4), (0, 0, 0), -1)
        canvas[ly:ly + zoom_size, lx:lx + zoom_size] = zoomed
        cv2.rectangle(canvas, (lx, ly), (lx + zoom_size, ly + zoom_size), (0, 255, 255), 2)
        cx, cy = lx + zoom_size // 2, ly + zoom_size // 2
        cv2.line(canvas, (cx - 10, cy), (cx + 10, cy), (0, 0, 255), 2)
        cv2.line(canvas, (cx, cy - 10), (cx, cy + 10), (0, 0, 255), 2)
        cv2.putText(canvas, f"Zoom: ({tx}, {ty})", (lx, ly - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1, cv2.LINE_AA)

    def _draw_dot(self, canvas: np.ndarray, x: int, y: int, label: str,
                  color: Tuple[int, int, int], is_hover: bool, is_drag: bool):
        radius = self.DOT_RADIUS + (4 if is_hover or is_drag else 0)
        bright = tuple(min(255, int(c * 1.2)) for c in color)
        cv2.circle(canvas, (x, y), radius + 3, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.circle(canvas, (x, y), radius, bright, -1, cv2.LINE_AA)
        cv2.circle(canvas, (x, y), radius, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.circle(canvas, (x, y), 3, (0, 0, 0), -1, cv2.LINE_AA)
        cv2.line(canvas, (x - radius + 4, y), (x + radius - 4, y), (255, 255, 255), 1, cv2.LINE_AA)
        cv2.line(canvas, (x, y - radius + 4), (x, y + radius - 4), (255, 255, 255), 1, cv2.LINE_AA)

        tag = f"{label} [{x}, {y}]"
        (tw, th), _ = cv2.getTextSize(tag, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)
        tx, ty = x - tw // 2, y - radius - 10
        cv2.rectangle(canvas, (tx - 6, ty - th - 4), (tx + tw + 6, ty + 4), (20, 20, 20), -1)
        cv2.rectangle(canvas, (tx - 6, ty - th - 4), (tx + tw + 6, ty + 4), color, 1)
        cv2.putText(canvas, tag, (tx, ty), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)

    def _grab_clean_screen(self) -> np.ndarray:
        if self.static_image is not None:
            return self.static_image.copy()
        with mss.MSS() as sct:
            mon = sct.monitors[self.cfg.monitor_index]
            return np.array(sct.grab(mon))[:, :, :3]

    def run(self) -> Tuple[List[int], List[int]]:
        # Grab clean screenshot BEFORE opening the calibration window (prevents hall-of-mirrors)
        base_bg = self._grab_clean_screen()
        h, w = base_bg.shape[:2]
        self.scale = 0.85 if w >= 1600 else 1.0

        go_auto, cash_auto = self.auto_detect_buttons(base_bg)
        if go_auto:
            self.go_pos = list(go_auto)
            print(f"[Calibration] Auto-placed GO dot at {self.go_pos}")
        if cash_auto:
            self.cashout_pos = list(cash_auto)
            print(f"[Calibration] Auto-placed CASH OUT dot at {self.cashout_pos}")

        cv2.namedWindow(self.window_name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(self.window_name, int(w * self.scale), int(h * self.scale))
        cv2.setMouseCallback(self.window_name, self._mouse_callback)

        print("\n[Calibration] Drag GREEN -> GO | Drag YELLOW -> CASH OUT | [ENTER/S] Save | [A] Auto | [N] New Screenshot | [ESC] Exit")

        while True:
            canvas = base_bg.copy()
            cv2.rectangle(canvas, (0, 0), (w, 54), (18, 18, 18), -1)
            cv2.line(canvas, (0, 54), (w, 54), (50, 200, 50), 2)
            cv2.putText(canvas, "CHICKEN2ROAD - CALIBRATION OVERLAY", (15, 22),
                        cv2.FONT_HERSHEY_DUPLEX, 0.65, (0, 255, 255), 1, cv2.LINE_AA)
            cv2.putText(canvas, "Drag GREEN -> GO | Drag YELLOW -> CASH OUT | [ENTER/S] Save | [A] Auto | [N] Refresh | [ESC] Exit",
                        (15, 44), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (220, 220, 220), 1, cv2.LINE_AA)

            self._draw_dot(canvas, self.go_pos[0], self.go_pos[1], "GO BUTTON",
                           (40, 210, 40), self.hover_dot == "go", self.dragging_dot == "go")
            self._draw_dot(canvas, self.cashout_pos[0], self.cashout_pos[1], "CASH OUT",
                           (30, 180, 245), self.hover_dot == "cashout", self.dragging_dot == "cashout")

            active = None
            if self.dragging_dot == "go" or (self.hover_dot == "go" and not self.dragging_dot):
                active = self.go_pos
            elif self.dragging_dot == "cashout" or (self.hover_dot == "cashout" and not self.dragging_dot):
                active = self.cashout_pos
            if active:
                self._draw_magnifier(canvas, base_bg, active[0], active[1])

            if self.scale != 1.0:
                display = cv2.resize(canvas, (int(w * self.scale), int(h * self.scale)), interpolation=cv2.INTER_AREA)
            else:
                display = canvas

            cv2.imshow(self.window_name, display)
            key = cv2.waitKey(20) & 0xFF

            if key in (13, ord("s"), ord("S")):
                self.cfg.go_button = [int(self.go_pos[0]), int(self.go_pos[1])]
                self.cfg.cashout_button = [int(self.cashout_pos[0]), int(self.cashout_pos[1])]
                self.cfg.save()
                self.saved = True
                break
            elif key in (ord("a"), ord("A")):
                g, c = self.auto_detect_buttons(base_bg)
                if g:
                    self.go_pos = list(g)
                if c:
                    self.cashout_pos = list(c)
            elif key in (ord("n"), ord("N")):
                cv2.destroyWindow(self.window_name)
                time.sleep(0.3)
                base_bg = self._grab_clean_screen()
                cv2.namedWindow(self.window_name, cv2.WINDOW_NORMAL)
                cv2.resizeWindow(self.window_name, int(w * self.scale), int(h * self.scale))
                cv2.setMouseCallback(self.window_name, self._mouse_callback)
            elif key in (ord("r"), ord("R")):
                self.go_pos, self.cashout_pos = [909, 538], [776, 538]
            elif key == 27:
                break

        cv2.destroyWindow(self.window_name)
        return self.go_pos, self.cashout_pos


# ==============================================================================
# Vision: Chicken Detector, Vehicle Detector & Next-Lane Tracker
# ==============================================================================

@dataclass
class ChickenDetection:
    found: bool
    bbox: Tuple[int, int, int, int] = (0, 0, 0, 0)
    center: Tuple[int, int] = (0, 0)
    confidence: float = 0.0


@dataclass
class Vehicle:
    bbox: Tuple[int, int, int, int]
    center: Tuple[int, int]
    area: float
    velocity: Tuple[float, float] = (0.0, 0.0)


class ChickenDetector:
    """Multi-scale template matching + HSV color fallback for frame-by-frame chicken tracking."""

    def __init__(self, cfg: BotConfig):
        self.cfg = cfg
        self.template = self._decode_embedded_template()
        self.best_scale: float = 1.0
        self._tmpl_cache = {}
        self.last_detection: Optional[ChickenDetection] = None
        self.last_seen_time: float = 0.0

    @staticmethod
    def _decode_embedded_template() -> Optional[np.ndarray]:
        if _CHICKEN_TEMPLATE_B64 and _CHICKEN_TEMPLATE_B64 != "__TEMPLATE_B64__":
            raw = base64.b64decode(_CHICKEN_TEMPLATE_B64)
            arr = np.frombuffer(raw, dtype=np.uint8)
            return cv2.imdecode(arr, cv2.IMREAD_COLOR)
        return None

    def _get_half_template(self, scale: float) -> np.ndarray:
        key = round(scale, 2)
        if key not in self._tmpl_cache:
            self._tmpl_cache[key] = cv2.resize(
                self.template, None, fx=key * 0.5, fy=key * 0.5, interpolation=cv2.INTER_AREA
            )
        return self._tmpl_cache[key]

    def _match_at_scale(self, roi_half: np.ndarray, scale: float, y_offset: int = 0) -> Tuple[float, Tuple[int, int, int, int]]:
        tmpl = self._get_half_template(scale)
        th, tw = tmpl.shape[:2]
        if th >= roi_half.shape[0] or tw >= roi_half.shape[1]:
            return 0.0, (0, 0, 0, 0)
        res = cv2.matchTemplate(roi_half, tmpl, cv2.TM_CCOEFF_NORMED)
        _, val, _, loc = cv2.minMaxLoc(res)
        return float(val), (loc[0] * 2, loc[1] * 2 + y_offset, tw * 2, th * 2)

    def detect(self, frame: np.ndarray) -> ChickenDetection:
        h, _ = frame.shape[:2]
        y1, y2 = int(h * 0.12), int(h * 0.92)
        roi = frame[y1:y2, :]

        if self.template is None:
            return self._detect_by_color(roi, y_offset=y1)

        roi_half = cv2.resize(roi, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)

        # Fast path: match inside road corridor at 0.5x resolution at cached best scale
        best_score, best_box = self._match_at_scale(roi_half, self.best_scale, y_offset=y1)

        # Multi-scale sweep if needed (supports 1024px, 1920px, browser zoom, etc.)
        if best_score < self.cfg.chicken_confidence:
            for s in (1.0, 1.2, 1.35, 1.5, 1.7, 1.85, 2.0, 0.85, 0.75):
                if abs(s - self.best_scale) < 0.05:
                    continue
                s_val, s_box = self._match_at_scale(roi_half, s, y_offset=y1)
                if s_val > best_score:
                    best_score = s_val
                    best_box = s_box
                    self.best_scale = s
                    if best_score >= self.cfg.chicken_confidence:
                        break

        if best_score < self.cfg.chicken_confidence:
            color_det = self._detect_by_color(roi, y_offset=y1)
            if color_det.found and color_det.confidence > best_score:
                self.last_detection = color_det
                self.last_seen_time = time.time()
                return color_det

        if best_score >= self.cfg.chicken_confidence:
            x, y, bw, bh = best_box
            det = ChickenDetection(
                found=True,
                bbox=(x, y, bw, bh),
                center=(x + bw // 2, y + bh // 2),
                confidence=float(best_score),
            )
            self.last_detection = det
            self.last_seen_time = time.time()
            return det

        if self.last_detection is not None and (time.time() - self.last_seen_time) < 0.35:
            return self.last_detection

        return ChickenDetection(found=False, confidence=float(best_score))

    def _detect_by_color(self, frame: np.ndarray, y_offset: int = 0) -> ChickenDetection:
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        r1 = cv2.inRange(hsv, np.array([0, 150, 100]), np.array([10, 255, 255]))
        r2 = cv2.inRange(hsv, np.array([170, 150, 100]), np.array([180, 255, 255]))
        comb = cv2.dilate(r1 | r2, np.ones((9, 9), np.uint8))
        white = cv2.inRange(hsv, np.array([0, 0, 210]), np.array([180, 45, 255]))
        combined = cv2.bitwise_and(white, white, mask=comb)

        contours, _ = cv2.findContours(combined, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in contours:
            if 300 < cv2.contourArea(cnt) < 15000:
                x, y, w, h = cv2.boundingRect(cnt)
                xe, ye = max(0, x - 10), max(0, y - 15) + y_offset
                we, he = w + 20, h + 25
                return ChickenDetection(found=True, bbox=(xe, ye, we, he),
                                        center=(xe + we // 2, ye + he // 2), confidence=0.75)
        return ChickenDetection(found=False)


class VehicleDetector:
    """MOG2 background subtraction + frame diff contour tracker with chicken exclusion."""

    def __init__(self, cfg: BotConfig):
        self.cfg = cfg
        self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=cfg.motion_history, varThreshold=cfg.car_diff_threshold, detectShadows=False
        )
        self.prev_gray: Optional[np.ndarray] = None
        self.prev_vehicles: List[Vehicle] = []
        self.kernel_close = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        self.kernel_dilate = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))

    def reset(self):
        self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=self.cfg.motion_history, varThreshold=self.cfg.car_diff_threshold, detectShadows=False
        )
        self.prev_gray = None
        self.prev_vehicles = []

    def detect(self, frame: np.ndarray, exclude_bbox: Optional[Tuple[int, int, int, int]] = None) -> List[Vehicle]:
        h_frame, w_frame = frame.shape[:2]
        gray = cv2.GaussianBlur(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (5, 5), 0)
        fg_mask = self.bg_subtractor.apply(gray)

        if self.prev_gray is not None:
            diff = cv2.absdiff(gray, self.prev_gray)
            _, diff_thresh = cv2.threshold(diff, self.cfg.car_diff_threshold, 255, cv2.THRESH_BINARY)
            mask = cv2.bitwise_or(fg_mask, diff_thresh)
        else:
            mask = fg_mask
        self.prev_gray = gray

        # Ignore top header / live-wins banner (top 14%) and bottom controls bar (bottom 18%)
        mask[:int(h_frame * 0.14), :] = 0
        mask[int(h_frame * 0.82):, :] = 0

        if exclude_bbox is not None and exclude_bbox[2] > 0:
            ex, ey, ew, eh = exclude_bbox
            pad = 16
            mask[max(0, ey - pad):min(h_frame, ey + eh + pad),
                 max(0, ex - pad):min(w_frame, ex + ew + pad)] = 0

        cleaned = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, self.kernel_close)
        cleaned = cv2.dilate(cleaned, self.kernel_dilate, iterations=2)

        contours, _ = cv2.findContours(cleaned, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        vehicles: List[Vehicle] = []

        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < self.cfg.car_min_contour_area:
                continue
            x, y, w, h = cv2.boundingRect(cnt)
            # Filter out camera-scroll wide bands or full-screen artifacts
            if w > w_frame * 0.25 or h > h_frame * 0.65:
                continue

            cx, cy = x + w // 2, y + h // 2
            vx, vy, min_dist = 0.0, 0.0, 90.0
            for pv in self.prev_vehicles:
                dist = math.hypot(cx - pv.center[0], cy - pv.center[1])
                if dist < min_dist:
                    min_dist = dist
                    vx, vy = float(cx - pv.center[0]), float(cy - pv.center[1])

            vehicles.append(Vehicle(bbox=(x, y, w, h), center=(cx, cy), area=area, velocity=(vx, vy)))

        self.prev_vehicles = vehicles
        return vehicles


class LaneTracker:
    """Spawns next-lane tracking box and triggers GO only after a car enters and clears it."""

    STATE_WAITING = "WAITING_FOR_CAR"
    STATE_CAR_INSIDE = "CAR_INSIDE"
    STATE_CAR_CLEARED = "CAR_CLEARED"
    STATE_WARMUP = "WARMUP"

    def __init__(self, cfg: BotConfig):
        self.cfg = cfg
        self.state = self.STATE_WAITING
        self.car_has_entered = False
        self.inside_frames = 0
        self.clear_frames = 0
        self.warmup_remaining = 0
        self.box_coords: Tuple[int, int, int, int] = (0, 0, 0, 0)
        self.lane_empty_start_time: float = time.time()

    def update_box_position(self, chicken: ChickenDetection, frame_shape: Tuple[int, ...]) -> Tuple[int, int, int, int]:
        if not chicken.found:
            return self.box_coords
        h, w = frame_shape[:2]
        cx, cy = chicken.center
        cw = chicken.bbox[2]

        if self.cfg.auto_scale_geometry and cw > 20:
            # Verified proportions: 1.33*cw hits next manhole center; box spans approach + manhole landing spot
            spacing = int(cw * 1.33)
            bw = int(cw * 0.78)
            bh = int(cw * 1.45)
            y_off = -int(cw * 0.25)
        else:
            spacing = self.cfg.lane_spacing
            bw = self.cfg.box_width
            bh = self.cfg.box_height
            y_off = self.cfg.box_y_offset

        bx = max(0, min(w - bw, int(cx + spacing - bw // 2)))
        by = max(0, min(h - bh, int(cy + y_off - bh // 2)))
        self.box_coords = (bx, by, int(bw), int(bh))
        return self.box_coords

    @staticmethod
    def intersects(b1: Tuple[int, int, int, int], b2: Tuple[int, int, int, int]) -> bool:
        x1, y1, w1, h1 = b1
        x2, y2, w2, h2 = b2
        return not (x1 + w1 < x2 or x1 > x2 + w2 or y1 + h1 < y2 or y1 > y2 + h2)

    def process_vehicles(self, vehicles: List[Vehicle]) -> str:
        if self.box_coords[2] <= 0:
            return self.state

        # Let background model settle for a few frames after camera scroll
        if self.warmup_remaining > 0:
            self.warmup_remaining -= 1
            self.car_has_entered = False
            self.inside_frames = 0
            self.clear_frames = 0
            self.state = self.STATE_WARMUP
            return self.state

        if any(self.intersects(self.box_coords, v.bbox) for v in vehicles):
            self.inside_frames += 1
            self.clear_frames = 0
            if self.inside_frames >= 1:
                self.car_has_entered = True
            self.state = self.STATE_CAR_INSIDE
            self.lane_empty_start_time = time.time()
            return self.state

        self.inside_frames = 0
        if self.car_has_entered:
            # Instant trigger on the very first frame the car clears the box
            self.state = self.STATE_CAR_CLEARED
            self.car_has_entered = False
            self.clear_frames = 0
            print("[LaneTracker] Car entered and CLEARED next-lane box -> INSTANT GO!")
            return "TRIGGER_GO"

        if self.cfg.clear_lane_timeout > 0 and (time.time() - self.lane_empty_start_time) >= self.cfg.clear_lane_timeout:
            self.lane_empty_start_time = time.time()
            return "TRIGGER_GO"

        self.state = self.STATE_WAITING
        return self.state

    def reset_for_next_jump(self, warmup_frames: int = 0):
        self.state = self.STATE_WARMUP if warmup_frames > 0 else self.STATE_WAITING
        self.car_has_entered = False
        self.inside_frames = 0
        self.clear_frames = 0
        self.warmup_remaining = warmup_frames
        self.lane_empty_start_time = time.time()


# ==============================================================================
# Autonomous Controller & State Machine
# ==============================================================================

class BotState:
    TRACKING = "TRACKING_LANE"
    COOLDOWN = "POST_JUMP_COOLDOWN"
    CASHING_OUT = "CASHING_OUT"
    ROUND_WAIT = "WAITING_NEXT_ROUND"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED_EMERGENCY"


class BotController:
    """Manages 0-10 jump cycle, debounce, cooldowns, CASH OUT, 5s reset, and ESC stop."""

    def __init__(self, cfg: BotConfig, lane_tracker: LaneTracker, vehicle_detector: VehicleDetector):
        self.cfg = cfg
        self.lane_tracker = lane_tracker
        self.vehicle_detector = vehicle_detector

        self.jump_count = 0
        self.cycle_count = 0
        self.state = BotState.TRACKING
        self.last_click_time = 0.0
        self.cooldown_until = 0.0
        self.round_wait_until = 0.0
        self.win_banner_seen = False
        self.win_banner_seen_at = 0.0
        self.is_paused = False
        self.emergency_stopped = False

        self.last_click_action = ""
        self.last_click_display_time = 0.0

    @staticmethod
    def is_esc_pressed() -> bool:
        try:
            return bool(ctypes.windll.user32.GetAsyncKeyState(0x1B) & 0x8000)
        except Exception:
            return False

    def toggle_pause(self) -> bool:
        self.is_paused = not self.is_paused
        print(f"\n[Controller] Bot {'PAUSED' if self.is_paused else 'RESUMED'}.")
        return self.is_paused

    def trigger_emergency_stop(self):
        self.emergency_stopped = True
        self.state = BotState.STOPPED
        print("\n[EMERGENCY STOP] ESC pressed! Bot halted immediately.")

    @staticmethod
    def _real_click(x: int, y: int) -> None:
        """Perform an ultra-fast physical-pixel left click on Windows."""
        try:
            ctypes.windll.user32.SetCursorPos(int(x), int(y))
            time.sleep(0.005)
            ctypes.windll.user32.mouse_event(0x0002, 0, 0, 0, 0)  # LEFTDOWN
            time.sleep(0.015)
            ctypes.windll.user32.mouse_event(0x0004, 0, 0, 0, 0)  # LEFTUP
        except Exception:
            pyautogui.click(int(x), int(y))

    def click_go(self) -> bool:
        now = time.time()
        if (now - self.last_click_time) < self.cfg.debounce_duration:
            return False

        gx, gy = self.cfg.go_button
        print(f"[Controller] -> CLICK GO ({gx}, {gy}) | Jump {self.jump_count + 1}/{self.cfg.jump_target}")
        self._real_click(gx, gy)

        self.last_click_time = now
        self.jump_count += 1
        self.last_click_action = f"GO (Jump {self.jump_count}/{self.cfg.jump_target})"
        self.last_click_display_time = now

        if self.jump_count >= self.cfg.jump_target:
            # Wait for the final jump to land so CASH OUT unlocks before clicking it
            self.state = BotState.CASHING_OUT
            self.cooldown_until = now + self.cfg.post_click_cooldown
            return True

        self.state = BotState.COOLDOWN
        self.cooldown_until = now + self.cfg.post_click_cooldown
        return True

    def click_cashout(self) -> bool:
        now = time.time()
        cx, cy = self.cfg.cashout_button
        print(f"\n[CASH OUT] Clicking ({cx}, {cy}) after {self.jump_count} jumps. Waiting {self.cfg.cashout_wait}s to replay...")
        self._real_click(cx, cy)

        self.last_click_time = now
        self.cycle_count += 1
        self.last_click_action = f"CASH OUT! (Cycle {self.cycle_count})"
        self.last_click_display_time = now
        self.state = BotState.ROUND_WAIT
        self.win_banner_seen = False
        self.win_banner_seen_at = 0.0
        self.round_wait_until = now + self.cfg.cashout_wait
        return True

    def _reset_for_new_round(self) -> None:
        self.jump_count = 0
        self.win_banner_seen = False
        self.win_banner_seen_at = 0.0
        self.vehicle_detector.reset()
        self.lane_tracker.reset_for_next_jump(warmup_frames=self.cfg.warmup_frames)
        self.state = BotState.TRACKING

    def update(self, trigger_signal: str, win_detected: bool = False) -> str:
        if self.is_esc_pressed():
            self.trigger_emergency_stop()
            return self.state
        if self.emergency_stopped:
            return BotState.STOPPED
        if self.is_paused:
            self.state = BotState.PAUSED
            return self.state

        now = time.time()
        if self.state == BotState.CASHING_OUT:
            if now >= self.cooldown_until:
                self.click_cashout()
            return self.state

        if self.state == BotState.ROUND_WAIT:
            if self.cfg.wait_for_win_banner and win_detected:
                if not self.win_banner_seen:
                    self.win_banner_seen = True
                    self.win_banner_seen_at = now
                    print(f"[CASH OUT] WIN! text detected -> clicking GO in {self.cfg.win_settle_delay:.2f}s...")
                if (now - self.win_banner_seen_at) >= self.cfg.win_settle_delay:
                    self._reset_for_new_round()
                    print(f"[Controller] WIN! settled -> Replay Cycle {self.cycle_count + 1} (Jump 0/{self.cfg.jump_target}).")
            elif self.cfg.wait_for_win_banner and self.win_banner_seen:
                self._reset_for_new_round()
                print(f"[Controller] WIN! cleared -> Replay Cycle {self.cycle_count + 1} (Jump 0/{self.cfg.jump_target}).")
            elif now >= self.round_wait_until:
                self._reset_for_new_round()
                print(f"[Controller] {self.cfg.cashout_wait:.1f}s wait done -> Replay Cycle {self.cycle_count + 1} (Jump 0/{self.cfg.jump_target}).")
            return self.state

        if self.state == BotState.COOLDOWN:
            if now >= self.cooldown_until:
                self.vehicle_detector.reset()
                self.lane_tracker.reset_for_next_jump(warmup_frames=self.cfg.warmup_frames)
                self.state = BotState.TRACKING
            return self.state

        if self.state == BotState.TRACKING and trigger_signal == "TRIGGER_GO":
            if self.jump_count < self.cfg.jump_target:
                self.click_go()
            else:
                self.click_cashout()
        return self.state


# ==============================================================================
# Live Debug Preview Window
# ==============================================================================

class DebugPreview:
    """Renders live chicken anchor, next-lane box, detected cars, targets, and HUD."""

    def __init__(self, cfg: BotConfig, window_name: str = "Chicken2Road - Live Debug Preview"):
        self.cfg = cfg
        self.window_name = window_name
        self.prev_time = time.time()
        self.fps = 0.0
        cv2.namedWindow(self.window_name, cv2.WINDOW_NORMAL)
        self._window_sized = False

    def render(self, frame: np.ndarray, chicken: ChickenDetection, vehicles: List[Vehicle],
               lane_tracker: LaneTracker, controller: BotController) -> int:
        canvas = frame.copy()
        now = time.time()
        dt = now - self.prev_time
        self.prev_time = now
        if dt > 0:
            self.fps = 0.9 * self.fps + 0.1 * (1.0 / dt) if self.fps > 0 else (1.0 / dt)

        # Button targets
        gx, gy = self.cfg.go_button
        cx, cy = self.cfg.cashout_button
        cv2.circle(canvas, (gx, gy), 14, (50, 220, 50), 2, cv2.LINE_AA)
        cv2.putText(canvas, "GO", (gx - 10, gy - 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (50, 220, 50), 1, cv2.LINE_AA)
        cv2.circle(canvas, (cx, cy), 14, (30, 180, 245), 2, cv2.LINE_AA)
        cv2.putText(canvas, "CASHOUT", (cx - 25, cy - 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (30, 180, 245), 1, cv2.LINE_AA)

        # Detected vehicles
        for v in vehicles:
            vx, vy, vw, vh = v.bbox
            cv2.rectangle(canvas, (vx, vy), (vx + vw, vy + vh), (230, 50, 230), 2)
            cv2.circle(canvas, v.center, 3, (40, 40, 255), -1)
            if abs(v.velocity[0]) > 1 or abs(v.velocity[1]) > 1:
                end_pt = (int(v.center[0] + v.velocity[0] * 2.5), int(v.center[1] + v.velocity[1] * 2.5))
                cv2.arrowedLine(canvas, v.center, end_pt, (0, 165, 255), 2, tipLength=0.3)

        # Chicken anchor
        if chicken.found:
            ch_x, ch_y, ch_w, ch_h = chicken.bbox
            cv2.rectangle(canvas, (ch_x, ch_y), (ch_x + ch_w, ch_y + ch_h), (255, 255, 0), 2)
            px, py = chicken.center
            cv2.line(canvas, (px - 8, py), (px + 8, py), (255, 255, 0), 2)
            cv2.line(canvas, (px, py - 8), (px, py + 8), (255, 255, 0), 2)
            cv2.putText(canvas, f"Chicken ({chicken.confidence:.2f})", (ch_x, max(14, ch_y - 6)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 0), 1, cv2.LINE_AA)

        # Next-lane box
        bx, by, bw, bh = lane_tracker.box_coords
        if bw > 0 and bh > 0:
            if controller.state == BotState.COOLDOWN:
                bcol, blbl = (30, 180, 245), "COOLDOWN"
            elif lane_tracker.state == LaneTracker.STATE_CAR_INSIDE:
                bcol, blbl = (40, 40, 255), "CAR IN BOX!"
            elif lane_tracker.state == LaneTracker.STATE_CAR_CLEARED:
                bcol, blbl = (50, 220, 50), "CAR CLEARED -> GO!"
            else:
                bcol, blbl = (255, 180, 0), "WAITING FOR CAR"

            overlay = canvas.copy()
            cv2.rectangle(overlay, (bx, by), (bx + bw, by + bh), bcol, -1)
            cv2.addWeighted(overlay, 0.18, canvas, 0.82, 0, canvas)
            cv2.rectangle(canvas, (bx, by), (bx + bw, by + bh), bcol, 2)
            if chicken.found:
                cv2.arrowedLine(canvas, chicken.center, (bx + bw // 2, by + bh // 2), bcol, 1, tipLength=0.15)
            cv2.putText(canvas, f"NEXT: {blbl}", (bx - 10, max(16, by - 8)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.42, bcol, 1, cv2.LINE_AA)

        # HUD panel
        hx, hy, hw, hh = 15, 15, 420, 130
        roi = canvas[hy:hy + hh, hx:hx + hw]
        cv2.addWeighted(np.zeros_like(roi), 0.85, roi, 0.15, 0, roi)
        canvas[hy:hy + hh, hx:hx + hw] = roi
        cv2.rectangle(canvas, (hx, hy), (hx + hw, hy + hh), (80, 80, 80), 1)
        cv2.putText(canvas, "CHICKEN2ROAD AUTONOMOUS BOT", (hx + 10, hy + 20),
                    cv2.FONT_HERSHEY_DUPLEX, 0.52, (0, 255, 255), 1, cv2.LINE_AA)

        state_str = controller.state
        if controller.state == BotState.ROUND_WAIT:
            if controller.win_banner_seen:
                state_str = "WIN! DETECTED -> GO"
            else:
                state_str = f"WAIT WIN! ({max(0.0, controller.round_wait_until - now):.1f}s)"
        elif controller.state == BotState.COOLDOWN:
            state_str = f"COOLDOWN ({max(0.0, controller.cooldown_until - now):.1f}s)"
        cv2.putText(canvas, f"State: {state_str}", (hx + 10, hy + 42),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (50, 220, 50), 1, cv2.LINE_AA)

        cv2.putText(canvas, f"Jump: {controller.jump_count}/{self.cfg.jump_target} | Cycles: {controller.cycle_count} | FPS: {self.fps:.1f}",
                    (hx + 10, hy + 64), cv2.FONT_HERSHEY_SIMPLEX, 0.43, (255, 255, 255), 1, cv2.LINE_AA)

        fill_w = int((min(controller.jump_count, self.cfg.jump_target) / float(self.cfg.jump_target)) * 260)
        cv2.rectangle(canvas, (hx + 10, hy + 72), (hx + 270, hy + 82), (50, 50, 50), -1)
        if fill_w > 0:
            cv2.rectangle(canvas, (hx + 10, hy + 72), (hx + 10 + fill_w, hy + 82), (50, 220, 50), -1)
        cv2.putText(canvas, "[ESC] STOP | [P] Pause | [C] Calibrate | [+/-] Spacing | [Q] Quit",
                    (hx + 10, hy + 110), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (0, 200, 255), 1, cv2.LINE_AA)

        h, w = canvas.shape[:2]
        scale = getattr(self.cfg, "preview_scale", 0.5)
        dw, dh = max(320, int(w * scale)), max(180, int(h * scale))
        if not self._window_sized:
            cv2.resizeWindow(self.window_name, dw, dh)
            cv2.moveWindow(self.window_name, 10, 10)
            self._window_sized = True
        display = cv2.resize(canvas, (dw, dh), interpolation=cv2.INTER_AREA) if scale != 1.0 else canvas
        cv2.imshow(self.window_name, display)
        return cv2.waitKey(1) & 0xFF

    def close(self):
        try:
            cv2.destroyWindow(self.window_name)
        except Exception:
            pass


# ==============================================================================
# Main Loop & CLI
# ==============================================================================

def run_bot(cfg: BotConfig, enable_preview: bool = True):
    sct = mss.MSS()
    monitor = sct.monitors[cfg.monitor_index]

    # Auto-place GO and CASH OUT buttons on clean frame before opening preview
    if cfg.auto_place_buttons:
        init_frame = np.array(sct.grab(monitor))[:, :, :3]
        go_auto, cash_auto = CalibrationOverlay.auto_detect_buttons(init_frame)
        updated = False
        if go_auto:
            cfg.go_button = list(go_auto)
            updated = True
        if cash_auto:
            cfg.cashout_button = list(cash_auto)
            updated = True
        if updated:
            cfg.save()
            print(f"[Auto-Place] GO={cfg.go_button}, CASH OUT={cfg.cashout_button}")

    chicken_det = ChickenDetector(cfg)
    vehicle_det = VehicleDetector(cfg)
    lane_tracker = LaneTracker(cfg)
    controller = BotController(cfg, lane_tracker, vehicle_det)
    preview = DebugPreview(cfg) if enable_preview else None

    print(f"[Bot] Running | Jumps/Round: {cfg.jump_target} | GO: {cfg.go_button} | CASH OUT: {cfg.cashout_button}")
    print("[Bot] Hotkeys: [ESC] Emergency Stop | [P] Pause | [C] Calibrate | [Q] Quit")

    refreshed_split_buttons = False
    lost_round_since = 0.0

    try:
        while True:
            if BotController.is_esc_pressed():
                controller.trigger_emergency_stop()
                break

            frame = np.array(sct.grab(monitor))[:, :, :3]
            chicken = chicken_det.detect(frame)
            if chicken.found:
                lane_tracker.update_box_position(chicken, frame.shape)

            # ── Jump 0 = PLAY/GO button click (no car-clearing needed) ──
            if controller.jump_count == 0 and controller.state == BotState.TRACKING:
                if cfg.auto_place_buttons:
                    go_auto, _ = CalibrationOverlay.auto_detect_buttons(frame)
                    if go_auto:
                        cfg.go_button = list(go_auto)
                print(f"[Replay] Clicking GO at {cfg.go_button} -> starting round!")
                controller.click_go()
                refreshed_split_buttons = False
                lost_round_since = 0.0
                vehicles = []
                signal = ""
                prev_state = controller.state
                if controller.state == BotState.STOPPED:
                    break
            else:
                # Normal car-clearing logic for Jump 1+
                win_detected = False
                if controller.state == BotState.TRACKING:
                    vehicles = vehicle_det.detect(frame, exclude_bbox=chicken.bbox if chicken.found else None)
                    signal = lane_tracker.process_vehicles(vehicles)
                else:
                    vehicles = []
                    signal = ""
                    if controller.state == BotState.ROUND_WAIT and cfg.wait_for_win_banner:
                        win_detected, _ = CalibrationOverlay.detect_win_banner(frame)

                # Refresh CASH OUT coords right before clicking it
                if cfg.auto_place_buttons and controller.state == BotState.CASHING_OUT:
                    _, cash_auto = CalibrationOverlay.auto_detect_buttons(frame)
                    if cash_auto:
                        cfg.cashout_button = list(cash_auto)

                prev_state = controller.state
                if controller.update(signal, win_detected=win_detected) == BotState.STOPPED:
                    break

                # Sync split buttons after Jump 1, and detect mid-round loss (CASH OUT gone, PLAY back)
                if cfg.auto_place_buttons and controller.state == BotState.TRACKING and controller.jump_count > 0:
                    go_auto, cash_auto = CalibrationOverlay.auto_detect_buttons(frame)
                    if cash_auto is not None:
                        lost_round_since = 0.0
                        if not refreshed_split_buttons:
                            if go_auto:
                                cfg.go_button = list(go_auto)
                            cfg.cashout_button = list(cash_auto)
                            cfg.save()
                            print(f"[Auto-Place Post-Play] GO={cfg.go_button}, CASH OUT={cfg.cashout_button}")
                            refreshed_split_buttons = True
                    elif go_auto is not None:
                        if not refreshed_split_buttons:
                            controller.jump_count = 0
                            cfg.go_button = list(go_auto)
                        else:
                            now_loss = time.time()
                            if lost_round_since == 0.0:
                                lost_round_since = now_loss
                            elif (now_loss - lost_round_since) >= 1.0:
                                print("[Round Ended/Lost] CASH OUT disappeared -> resetting to Jump 0 to replay.")
                                controller._reset_for_new_round()
                                cfg.go_button = list(go_auto)
                                refreshed_split_buttons = False
                                lost_round_since = 0.0
                else:
                    lost_round_since = 0.0

            if preview is not None:
                key = preview.render(frame, chicken, vehicles, lane_tracker, controller)
                if key == 27:
                    controller.trigger_emergency_stop()
                    break
                elif key in (ord("p"), ord("P"), 32):
                    controller.toggle_pause()
                elif key in (ord("c"), ord("C")):
                    cv2.destroyAllWindows()
                    CalibrationOverlay(cfg).run()
                    preview = DebugPreview(cfg)
                elif key in (ord("+"), ord("=")):
                    cfg.lane_spacing += 2
                elif key in (ord("-"), ord("_")):
                    cfg.lane_spacing = max(20, cfg.lane_spacing - 2)
                elif key in (ord("q"), ord("Q")):
                    break

            time.sleep(0.005)
    except KeyboardInterrupt:
        pass
    finally:
        sct.close()
        if preview is not None:
            preview.close()
        cv2.destroyAllWindows()
        print(f"[Bot] Stopped. Cycles: {controller.cycle_count}, Last round jumps: {controller.jump_count}")


def run_self_test(cfg: BotConfig, image_path: Optional[str] = None):
    """Verify chicken detection, next-lane box, vehicle clearing trigger, and 10-jump cycle."""
    if image_path and os.path.exists(image_path):
        frame = cv2.imread(image_path)
        ch_det = ChickenDetector(cfg)
        lt = LaneTracker(cfg)
        chicken = ch_det.detect(frame)
        box = lt.update_box_position(chicken, frame.shape)
        print(f"[Test] Chicken: found={chicken.found}, center={chicken.center}, conf={chicken.confidence:.3f}")
        print(f"[Test] Next-Lane Box: {box}")
        assert chicken.found, "Chicken should be detected in test image"

        bx, by, bw, bh = box
        car = [Vehicle(bbox=(bx + 5, by + 10, 40, 60), center=(bx + 25, by + 40), area=1500)]
        lt.process_vehicles(car)
        lt.process_vehicles(car)
        assert lt.state == LaneTracker.STATE_CAR_INSIDE
        sig = lt.process_vehicles([])
        assert sig == "TRIGGER_GO"
        print("[Test] Vehicle enter -> instant clear -> TRIGGER_GO verified.")

    # Controller 10-jump + CASH OUT + 3s replay reset test
    test_cfg = BotConfig(jump_target=10, post_click_cooldown=0.01, debounce_duration=0.01, cashout_wait=0.1)
    lt2 = LaneTracker(test_cfg)
    vd2 = VehicleDetector(test_cfg)
    ctrl = BotController(test_cfg, lt2, vd2)
    actions = []
    def mock_go():
        actions.append("GO")
        ctrl.jump_count += 1
        if ctrl.jump_count >= test_cfg.jump_target:
            ctrl.state = BotState.CASHING_OUT
            ctrl.cooldown_until = time.time() + test_cfg.post_click_cooldown
    ctrl.click_go = mock_go
    ctrl.click_cashout = lambda: actions.append("CASHOUT") or setattr(ctrl, "state", BotState.ROUND_WAIT) or setattr(ctrl, "round_wait_until", time.time() + test_cfg.cashout_wait)

    for _ in range(10):
        ctrl.state = BotState.TRACKING
        ctrl.update("TRIGGER_GO")
    assert ctrl.jump_count == 10
    assert ctrl.state == BotState.CASHING_OUT
    ctrl.cooldown_until = time.time() - 0.01
    ctrl.update("")
    assert actions[-1] == "CASHOUT"
    assert ctrl.state == BotState.ROUND_WAIT
    time.sleep(0.15)
    ctrl.update("")
    assert ctrl.jump_count == 0 and ctrl.state == BotState.TRACKING

    # WIN! banner detection -> immediate settle -> TRACKING test
    test_cfg_win = BotConfig(jump_target=10, post_click_cooldown=0.01, debounce_duration=0.01,
                             cashout_wait=5.0, win_settle_delay=0.05)
    ctrl_win = BotController(test_cfg_win, LaneTracker(test_cfg_win), VehicleDetector(test_cfg_win))
    ctrl_win.jump_count = 10
    ctrl_win.state = BotState.ROUND_WAIT
    ctrl_win.round_wait_until = time.time() + test_cfg_win.cashout_wait
    ctrl_win.update("", win_detected=True)
    assert ctrl_win.win_banner_seen and ctrl_win.state == BotState.ROUND_WAIT
    time.sleep(0.06)
    ctrl_win.update("", win_detected=True)
    assert ctrl_win.jump_count == 0 and ctrl_win.state == BotState.TRACKING
    print("[Test] 10-jump -> settle -> CASHOUT -> WIN! detect -> replay cycle verified. All tests PASSED!")


# ==============================================================================
# Floating Start / Stop GUI for Live Website Play
# ==============================================================================

class BotControlGUI:
    """Compact always-on-top Start/Stop control panel for playing on the live website."""

    def __init__(self, cfg: BotConfig):
        self.cfg = cfg
        self.running = False
        self.show_preview = False
        self.worker_thread: Optional[threading.Thread] = None

        self.status_text = "STOPPED"
        self.jump_text = f"0 / {cfg.jump_target}"
        self.cycle_text = "0"
        self.box_text = "IDLE"
        self.chicken_text = "IDLE"

        self.root = tk.Tk()
        self.root.title("Chicken2Road Bot")
        self.root.attributes("-topmost", True)
        self.root.resizable(False, False)
        self.root.configure(bg="#141821")
        self.root.geometry("380x220+20+90")

        # Header
        tk.Label(
            self.root, text="CHICKEN2ROAD AUTO BOT", bg="#141821", fg="#22d3ee",
            font=("Segoe UI", 10, "bold")
        ).pack(pady=(8, 2))

        # Status & Jump info
        self.lbl_status = tk.Label(
            self.root, text="State: STOPPED | Box: IDLE", bg="#141821", fg="#e2e8f0",
            font=("Segoe UI", 9)
        )
        self.lbl_status.pack()

        self.lbl_jumps = tk.Label(
            self.root, text=f"Jumps: 0 / {cfg.jump_target} | Cycles: 0", bg="#141821", fg="#4ade80",
            font=("Segoe UI", 9, "bold")
        )
        self.lbl_jumps.pack(pady=(0, 8))

        # Start / Stop Buttons
        btn_frame = tk.Frame(self.root, bg="#141821")
        btn_frame.pack(fill="x", padx=14)

        self.btn_start = tk.Button(
            btn_frame, text="▶ START BOT", command=self.start_bot,
            bg="#22c55e", fg="#052e16", activebackground="#16a34a",
            font=("Segoe UI", 10, "bold"), relief="flat", cursor="hand2", height=2
        )
        self.btn_start.pack(side="left", expand=True, fill="x", padx=(0, 6))

        self.btn_stop = tk.Button(
            btn_frame, text="■ STOP (ESC)", command=self.stop_bot, state="disabled",
            bg="#ef4444", fg="#ffffff", activebackground="#dc2626",
            font=("Segoe UI", 10, "bold"), relief="flat", cursor="hand2", height=2
        )
        self.btn_stop.pack(side="left", expand=True, fill="x", padx=(6, 0))

        # Utility row
        util_frame = tk.Frame(self.root, bg="#141821")
        util_frame.pack(fill="x", padx=14, pady=(8, 6))

        self.btn_debug = tk.Button(
            util_frame, text="👁 Debug Box: OFF", command=self.toggle_debug,
            bg="#252d3d", fg="#cbd5e1", font=("Segoe UI", 8), relief="flat", cursor="hand2"
        )
        self.btn_debug.pack(side="left", expand=True, fill="x", padx=(0, 4))

        self.btn_calib = tk.Button(
            util_frame, text="🎯 Calibrate", command=self.open_calibration,
            bg="#252d3d", fg="#cbd5e1", font=("Segoe UI", 8), relief="flat", cursor="hand2"
        )
        self.btn_calib.pack(side="left", expand=True, fill="x", padx=(4, 0))

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self._poll_ui()

    def toggle_debug(self):
        self.show_preview = not self.show_preview
        self.btn_debug.config(text=f"👁 Debug Box: {'ON' if self.show_preview else 'OFF'}")

    def open_calibration(self):
        was_running = self.running
        if was_running:
            self.stop_bot()
            time.sleep(0.2)
        self.root.withdraw()
        time.sleep(0.2)
        CalibrationOverlay(self.cfg).run()
        self.root.deiconify()

    def start_bot(self):
        if self.running:
            return
        self.running = True
        self.btn_start.config(state="disabled")
        self.btn_stop.config(state="normal")
        self.worker_thread = threading.Thread(target=self._bot_loop, daemon=True)
        self.worker_thread.start()

    def stop_bot(self):
        self.running = False
        self.status_text = "STOPPED"
        self.box_text = "IDLE"
        self.btn_start.config(state="normal")
        self.btn_stop.config(state="disabled")

    def _bot_loop(self):
        with mss.MSS() as sct:
            monitor = sct.monitors[self.cfg.monitor_index]

            # Auto-place GO & CASH OUT on the live Chrome window
            if self.cfg.auto_place_buttons:
                init_frame = np.array(sct.grab(monitor))[:, :, :3]
                go_auto, cash_auto = CalibrationOverlay.auto_detect_buttons(init_frame)
                updated = False
                if go_auto:
                    self.cfg.go_button = list(go_auto)
                    updated = True
                if cash_auto:
                    self.cfg.cashout_button = list(cash_auto)
                    updated = True
                if updated:
                    self.cfg.save()
                    print(f"[Auto-Place] GO={self.cfg.go_button}, CASH OUT={self.cfg.cashout_button}")

            chicken_det = ChickenDetector(self.cfg)
            vehicle_det = VehicleDetector(self.cfg)
            lane_tracker = LaneTracker(self.cfg)
            controller = BotController(self.cfg, lane_tracker, vehicle_det)
            preview = None
            refreshed_split_buttons = False
            last_play_scan = 0.0
            lost_round_since = 0.0

            try:
                while self.running:
                    if BotController.is_esc_pressed():
                        controller.trigger_emergency_stop()
                        self.running = False
                        break

                    frame = np.array(sct.grab(monitor))[:, :, :3]
                    chicken = chicken_det.detect(frame)
                    if chicken.found:
                        lane_tracker.update_box_position(chicken, frame.shape)

                    # ── Jump 0 = PLAY button click (no car-clearing needed) ──
                    now_t = time.time()
                    if controller.jump_count == 0 and controller.state == BotState.TRACKING:
                        # Scan for PLAY button every 0.25s
                        if (now_t - last_play_scan) >= 0.25:
                            last_play_scan = now_t
                            go_auto, _ = CalibrationOverlay.auto_detect_buttons(frame)
                            if go_auto:
                                self.cfg.go_button = list(go_auto)
                                # Click PLAY directly – starts the round
                                print(f"[Replay] PLAY button found at {self.cfg.go_button} -> clicking to start round!")
                                controller.click_go()
                                refreshed_split_buttons = False
                        vehicles = []
                        signal = ""
                        prev_state = controller.state
                        state = controller.state
                    else:
                        # Normal car-clearing logic for Jump 1+
                        win_detected = False
                        if controller.state == BotState.TRACKING:
                            vehicles = vehicle_det.detect(frame, exclude_bbox=chicken.bbox if chicken.found else None)
                            signal = lane_tracker.process_vehicles(vehicles)
                        else:
                            vehicles = []
                            signal = ""
                            if controller.state == BotState.ROUND_WAIT and self.cfg.wait_for_win_banner:
                                win_detected, _ = CalibrationOverlay.detect_win_banner(frame)

                        # Refresh CASH OUT coords right before clicking it (in case button shifted)
                        if self.cfg.auto_place_buttons and controller.state == BotState.CASHING_OUT:
                            _, cash_auto = CalibrationOverlay.auto_detect_buttons(frame)
                            if cash_auto:
                                self.cfg.cashout_button = list(cash_auto)

                        prev_state = controller.state
                        state = controller.update(signal, win_detected=win_detected)

                    # Re-detect PLAY button when round wait finishes to start replay cleanly
                    if self.cfg.auto_place_buttons and prev_state == BotState.ROUND_WAIT and state == BotState.TRACKING:
                        go_auto, _ = CalibrationOverlay.auto_detect_buttons(frame)
                        if go_auto:
                            self.cfg.go_button = list(go_auto)
                            print(f"[Replay] PLAY button locked at {self.cfg.go_button}")

                    # After Jump 1 (PLAY splits into CASH OUT + GO), verify round started & sync BOTH buttons,
                    # and detect mid-round loss (CASH OUT disappears while PLAY is visible).
                    if controller.jump_count == 0:
                        refreshed_split_buttons = False
                        lost_round_since = 0.0
                    elif self.cfg.auto_place_buttons and state == BotState.TRACKING:
                        go_auto, cash_auto = CalibrationOverlay.auto_detect_buttons(frame)
                        if cash_auto is not None:
                            lost_round_since = 0.0
                            if not refreshed_split_buttons:
                                if go_auto:
                                    self.cfg.go_button = list(go_auto)
                                self.cfg.cashout_button = list(cash_auto)
                                self.cfg.save()
                                print(f"[Auto-Place Post-Play] GO={self.cfg.go_button}, CASH OUT={self.cfg.cashout_button}")
                                refreshed_split_buttons = True
                        elif go_auto is not None:
                            if not refreshed_split_buttons:
                                # PLAY click did not register yet (e.g. popup was still closing); self-heal and retry PLAY
                                print("[Replay] Round did not start after Jump 1 click -> resetting to Jump 0 to retry PLAY.")
                                controller.jump_count = 0
                                self.cfg.go_button = list(go_auto)
                            else:
                                if lost_round_since == 0.0:
                                    lost_round_since = now_t
                                elif (now_t - lost_round_since) >= 1.0:
                                    print("[Round Ended/Lost] CASH OUT disappeared -> resetting to Jump 0 to replay.")
                                    controller._reset_for_new_round()
                                    state = controller.state
                                    self.cfg.go_button = list(go_auto)
                                    refreshed_split_buttons = False
                                    lost_round_since = 0.0
                    else:
                        lost_round_since = 0.0

                    self.status_text = state
                    self.box_text = f"{lane_tracker.state} (V:{len(vehicles)})"
                    self.chicken_text = f"OK ({chicken.confidence:.2f})" if chicken.found else "SEARCHING"
                    self.jump_text = f"{controller.jump_count} / {self.cfg.jump_target}"
                    self.cycle_text = str(controller.cycle_count)

                    if state == BotState.STOPPED:
                        self.running = False
                        break

                    if self.show_preview:
                        if preview is None:
                            preview = DebugPreview(self.cfg)
                        key = preview.render(frame, chicken, vehicles, lane_tracker, controller)
                        if key == 27 or key in (ord("q"), ord("Q")):
                            self.show_preview = False
                            preview.close()
                            preview = None
                    elif preview is not None:
                        preview.close()
                        preview = None

                    time.sleep(0.001)
            finally:
                if preview is not None:
                    preview.close()
                cv2.destroyAllWindows()

    def _poll_ui(self):
        if not self.running and str(self.btn_stop["state"]) == "normal":
            self.stop_bot()
        self.lbl_status.config(text=f"State: {self.status_text} | Box: {self.box_text}")
        self.lbl_jumps.config(text=f"Jumps: {self.jump_text} | Cycles: {self.cycle_text} | {self.status_text}")
        self.root.after(80, self._poll_ui)

    def on_close(self):
        self.running = False
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    parser = argparse.ArgumentParser(description="Chicken2Road Autonomous Bot (Single-File)")
    parser.add_argument("--calibrate", action="store_true", help="Run interactive calibration overlay")
    parser.add_argument("--no-gui", action="store_true", help="Run CLI loop without Start/Stop floating bar")
    parser.add_argument("--no-preview", action="store_true", help="Run without live debug preview window (with --no-gui)")
    parser.add_argument("--test", action="store_true", help="Run offline self-test suite")
    parser.add_argument("--test-image", type=str, default=None, help="Optional image for detection test")
    args = parser.parse_args()

    cfg = BotConfig.load()
    if args.test:
        run_self_test(cfg, args.test_image)
        return

    if args.calibrate:
        CalibrationOverlay(cfg).run()
        return

    if args.no_gui:
        run_bot(cfg, enable_preview=not args.no_preview)
    else:
        BotControlGUI(cfg).run()


if __name__ == "__main__":
    main()
