"""Turns 21 hand landmarks into a cursor, pinches and held poses. No camera, no UI."""
from __future__ import annotations

import math
from dataclasses import dataclass

from . import config as C

WRIST, THUMB_TIP, INDEX_MCP, INDEX_TIP, MIDDLE_MCP, PINKY_MCP = 0, 4, 5, 8, 9, 17
FINGERS = {"index": (5, 6, 8), "middle": (9, 10, 12), "ring": (13, 14, 16), "pinky": (17, 18, 20)}


def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def hand_size(pts):
    # The larger of palm length and palm width, so tilting the hand matters less.
    return max(_dist(pts[WRIST], pts[MIDDLE_MCP]), 1.4 * _dist(pts[INDEX_MCP], pts[PINKY_MCP]), 1e-6)


def pinch_ratio(pts):
    return _dist(pts[THUMB_TIP], pts[INDEX_TIP]) / hand_size(pts)


def _reach(pts):
    """How far each fingertip reaches from the wrist, compared with its middle joint."""
    wrist = pts[WRIST]
    return {n: _dist(pts[tip], wrist) / max(_dist(pts[pip], wrist), 1e-6) for n, (_, pip, tip) in FINGERS.items()}


def _fingers(pts):
    """Which fingers are clearly straight, and which are curled in. In between is neither."""
    reach = _reach(pts)
    return {n for n, r in reach.items() if r > 1.15}, {n for n, r in reach.items() if r < 1.0}


SIGNS = {("index",): "one", ("index", "middle"): "peace", ("index", "middle", "ring"): "three",
         ("index", "pinky"): "rock"}


def classify_pose(pts):
    """Signs that are held: 'one', 'peace', 'three', 'rock', 'thumb', 'fist' or None. pts are (x, y) in pixels."""
    size = hand_size(pts)
    straight, curled = _fingers(pts)
    # Every finger must be clearly up or clearly down, and the thumb must not be pinching.
    if len(straight) + len(curled) == 4 and pinch_ratio(pts) > C.PINCH_UP:
        sign = SIGNS.get(tuple(n for n in FINGERS if n in straight))
        if sign:
            return sign
    # In a pinch the index tip reaches forward; in a fist it is tucked at its knuckle.
    if len(curled) == 4 and _dist(pts[INDEX_TIP], pts[INDEX_MCP]) < 0.45 * size:
        thumb = pts[THUMB_TIP]
        if _dist(thumb, pts[INDEX_MCP]) < 0.6 * size:
            return "fist"
        # Thumbs up: the thumb is clearly the highest point (y grows downwards).
        if thumb[1] < min(p[1] for i, p in enumerate(pts) if i not in (3, 4)) - 0.25 * size:
            return "thumb"
    return None


class HandPicker:
    """Stays with one hand when two are visible, so a resting hand never takes over."""

    def __init__(self):
        self.spot, self.seen, self.other_since = None, 0.0, None

    def pick(self, hands, t):
        """hands: list of 21-point lists in 0..1. Returns the one to follow, or None."""
        if self.spot is not None and t - self.seen > C.HAND_SWITCH:
            self.spot = None
        if not hands:
            return None
        if self.spot is None:
            chosen = min(hands, key=lambda h: h[INDEX_TIP][1])      # the raised hand
        else:
            chosen = min(hands, key=lambda h: _dist(h[MIDDLE_MCP], self.spot))
            if _dist(chosen[MIDDLE_MCP], self.spot) > 0.3:
                return None         # only the other hand is visible: wait before switching
            chosen = self._maybe_switch(chosen, hands, t)
        self.spot, self.seen = chosen[MIDDLE_MCP], t
        return chosen

    def _maybe_switch(self, chosen, hands, t):
        """Change over if this hand was put down while another one is raised."""
        bottom = C.ACTIVE_AREA[3]
        raised = [h for h in hands if h is not chosen and h[INDEX_TIP][1] < bottom]
        if chosen[INDEX_TIP][1] <= bottom + 0.02 or not raised:
            self.other_since = None
        elif self.other_since is None:
            self.other_since = t
        elif t - self.other_since > C.HAND_SWITCH:
            self.other_since = None
            return raised[0]
        return chosen


class OneEuro:
    """Smooths a value: steady when slow, responsive when fast (Casiez et al., 2012)."""

    def __init__(self, min_cutoff=C.MIN_CUTOFF, beta=C.BETA, d_cutoff=1.0):
        self.min_cutoff, self.beta, self.d_cutoff = min_cutoff, beta, d_cutoff
        self.x = self.t = None
        self.dx = 0.0

    @staticmethod
    def _alpha(cutoff, dt):
        r = 2 * math.pi * cutoff * dt
        return r / (r + 1)

    def __call__(self, x, t):
        if self.x is None or t <= self.t:
            self.x, self.t = x, t
            return x
        dt = t - self.t
        self.dx += self._alpha(self.d_cutoff, dt) * ((x - self.x) / dt - self.dx)
        self.x += self._alpha(self.min_cutoff + self.beta * abs(self.dx), dt) * (x - self.x)
        self.t = t
        return self.x


@dataclass
class HandState:
    present: bool = False
    pos: tuple = (0.5, 0.5)     # cursor, 0..1 across the play area
    pinching: bool = False
    event: str | None = None    # 'down', 'up' or 'cancel', on the frame it happens
    pose: str | None = None     # sign being held
    progress: float = 0.0       # 0..1 of the hold
    fired: str | None = None    # sign whose hold just completed


class GestureEngine:
    def __init__(self):
        self.pinching = False
        self._reset_tracking()

    def _reset_tracking(self):
        self.fx, self.fy = OneEuro(), OneEuro()
        self.close_frames = 0
        self.pose = None
        self.pose_since = self.pose_seen = 0.0
        self.pose_fired = False
        self.last_seen = None
        self.pos = (0.5, 0.5)

    def update(self, landmarks, aspect, t):
        """landmarks: 21 (x, y) in 0..1 of the mirrored image, or None. aspect: width/height."""
        if landmarks is None:
            return self._no_hand(t)
        self.last_seen = t
        pts = [(x * aspect, y) for x, y in landmarks]
        self._move_cursor(landmarks, t)
        pose = classify_pose(pts)
        event = self._update_pinch(pinch_ratio(pts), pose, t)
        progress, fired = self._update_hold(None if self.pinching else pose, t)
        return HandState(True, self.pos, self.pinching, event, self.pose, progress, fired)

    def _no_hand(self, t):
        if self.last_seen is not None and t - self.last_seen <= C.LOST_GRACE:
            return HandState(True, self.pos, self.pinching)
        state = HandState(False, self.pos, False, "up" if self.pinching else None)
        self.pinching = False
        self._reset_tracking()
        return state

    def _move_cursor(self, lm, t):
        # Midway between thumb and index: where a pinch closes, so it barely jumps.
        x = (lm[THUMB_TIP][0] + lm[INDEX_TIP][0]) / 2
        y = (lm[THUMB_TIP][1] + lm[INDEX_TIP][1]) / 2
        left, top, right, bottom = C.ACTIVE_AREA
        x = min(max((x - left) / (right - left), 0.0), 1.0)
        y = min(max((y - top) / (bottom - top), 0.0), 1.0)
        self.pos = (self.fx(x, t), self.fy(y, t))

    def _update_pinch(self, ratio, pose, t):
        if self.pinching:
            if pose == "fist" and t - self.pinch_start < C.FIST_CANCEL_WINDOW:
                self.pinching = False
                return "cancel"
            if ratio > C.PINCH_UP:
                self.pinching = False
                return "up"
            return None
        self.close_frames = self.close_frames + 1 if ratio < C.PINCH_DOWN and pose != "fist" else 0
        if self.close_frames >= C.PINCH_FRAMES:
            self.close_frames = 0
            self.pinching, self.pinch_start = True, t
            return "down"
        return None

    def _update_hold(self, pose, t):
        if pose is not None and pose == self.pose:
            self.pose_seen = t
        elif self.pose is None or t - self.pose_seen > C.HOLD_GRACE or self.pinching:
            self.pose, self.pose_since, self.pose_seen, self.pose_fired = pose, t, t, False
        if self.pose is None or self.pose_fired:
            return 0.0, None
        progress = min((t - self.pose_since) / C.LONG_HOLD.get(self.pose, C.HOLD_SECONDS), 1.0)
        if progress >= 1.0 and pose == self.pose:
            self.pose_fired = True      # must let go before it can fire again
            return 1.0, self.pose
        return progress, None
