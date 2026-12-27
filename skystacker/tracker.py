"""Webcam + MediaPipe on a background thread, so the UI never waits for the camera."""
from __future__ import annotations

import hashlib
import sys
import time
import urllib.request

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from . import config as C
from .gestures import INDEX_TIP, THUMB_TIP, GestureEngine, HandPicker

BONES = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11),
         (11, 12), (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)]


def load_model() -> bytes:
    if C.MODEL_PATH.exists():
        return C.MODEL_PATH.read_bytes()
    with urllib.request.urlopen(C.MODEL_URL, timeout=60) as r:
        data = r.read()
    if hashlib.sha256(data).hexdigest() != C.MODEL_SHA256:
        raise RuntimeError("The downloaded hand model is damaged. Please try again.")
    C.MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    C.MODEL_PATH.write_bytes(data)
    return data


class HandDetector:
    def __init__(self):
        # Passing bytes instead of a path avoids trouble with special characters in folders.
        self.landmarker = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_buffer=load_model()),
            running_mode=vision.RunningMode.VIDEO, num_hands=2,
            min_hand_detection_confidence=0.6, min_tracking_confidence=0.6))
        self.last_ms = -1
        self.picker = HandPicker()

    def detect(self, rgb, t):
        ms = max(int(t * 1000), self.last_ms + 1)   # timestamps must always increase
        self.last_ms = ms
        result = self.landmarker.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), ms)
        return self.picker.pick([[(p.x, p.y) for p in hand] for hand in result.hand_landmarks], t)

    def close(self):
        self.landmarker.close()


def draw_hand(rgb, landmarks, pinching):
    h, w = rgb.shape[:2]
    left, top, right, bottom = C.ACTIVE_AREA
    cv2.rectangle(rgb, (int(left * w), int(top * h)), (int(right * w), int(bottom * h)), (150, 160, 175), 1)
    if landmarks:
        pts = [(int(x * w), int(y * h)) for x, y in landmarks]
        for a, b in BONES:
            cv2.line(rgb, pts[a], pts[b], (240, 240, 240), 2, cv2.LINE_AA)
        for i in (THUMB_TIP, INDEX_TIP):
            cv2.circle(rgb, pts[i], 8, (60, 220, 130) if pinching else (255, 190, 60), -1, cv2.LINE_AA)


class Tracker(QThread):
    """Keeps trying: if a camera is missing or busy, it reports that and looks again."""
    updated = Signal(object, QImage)
    failed = Signal(str)

    def __init__(self, camera=0):
        super().__init__()
        self.camera = camera
        self.dark = False               # the camera works but its picture is black
        self._switch = False

    def next_camera(self):
        self._switch = True

    def _try_open(self, camera):
        backends = [cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY] if sys.platform == "win32" else [cv2.CAP_ANY]
        for backend in backends:
            cap = cv2.VideoCapture(camera, backend)
            if cap.isOpened():
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, C.CAM_WIDTH)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, C.CAM_HEIGHT)
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                if cap.read()[0]:
                    return cap
            cap.release()
        return None

    def _open(self):
        """The chosen camera first, then the others."""
        choices = [self.camera]
        if isinstance(self.camera, int):
            choices += [i for i in range(3) if i != self.camera]
        for camera in choices:
            cap = self._try_open(camera)
            if cap:
                self.camera = camera
                return cap
        raise RuntimeError("No camera found. Close AirShot, Teams, Zoom and other camera apps, "
                           "and check Windows Settings > Privacy > Camera.")

    def run(self):
        detector = None
        try:
            detector = HandDetector()
            while not self.isInterruptionRequested():
                try:
                    self._watch(detector)
                except RuntimeError as e:
                    self.failed.emit(str(e))
                    for _ in range(20):             # try again in two seconds
                        if self.isInterruptionRequested() or self._switch:
                            break
                        self.msleep(100)
        except Exception as e:
            self.failed.emit(f"Hand tracking could not start: {e}")
        finally:
            if detector:
                detector.close()

    def _watch(self, detector):
        if self._switch:
            self._switch = False
            if isinstance(self.camera, int):
                self.camera = (self.camera + 1) % 3
        cap = self._open()
        try:
            engine, misses = GestureEngine(), 0
            while not self.isInterruptionRequested() and not self._switch:
                ok, frame = cap.read()
                if not ok:
                    misses += 1
                    if misses > 60:
                        raise RuntimeError("The camera stopped sending pictures.")
                    self.msleep(30)
                    continue
                misses = 0
                rgb = cv2.cvtColor(cv2.flip(frame, 1), cv2.COLOR_BGR2RGB)
                self.dark = float(rgb[::16, ::16].mean()) < 12
                t = time.monotonic()
                landmarks = detector.detect(rgb, t)
                h, w = rgb.shape[:2]
                state = engine.update(landmarks, w / h, t)
                draw_hand(rgb, landmarks, state.pinching)
                self.updated.emit(state, QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy())
        finally:
            cap.release()

    def stop(self):
        self.requestInterruption()
        self.wait(4000)
