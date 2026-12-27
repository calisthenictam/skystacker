"""A simulated two-joint arm with a gripper. Pure maths: no camera, no window. The games build on Robot."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

UPPER, FORE = 1.0, 0.85             # link lengths in metres
SHOULDER = (0.0, 0.35)              # joint position; the platform is y = 0
MAX_SPEED = 2.5                     # joint speed limit in rad/s, like a real motor


def forward(q1, q2):
    """Joint angles -> elbow and gripper position."""
    ex, ey = SHOULDER[0] + UPPER * math.cos(q1), SHOULDER[1] + UPPER * math.sin(q1)
    return (ex, ey), (ex + FORE * math.cos(q1 + q2), ey + FORE * math.sin(q1 + q2))


def inverse(x, y):
    """Gripper position -> joint angles, elbow up. Unreachable points go to the nearest reachable one."""
    dx, dy = x - SHOULDER[0], y - SHOULDER[1]
    r = min(max(math.hypot(dx, dy), abs(UPPER - FORE) + 0.02), UPPER + FORE - 0.001)
    c2 = (r * r - UPPER ** 2 - FORE ** 2) / (2 * UPPER * FORE)
    q2 = -math.acos(min(max(c2, -1.0), 1.0))
    q1 = math.atan2(dy, dx) - math.atan2(FORE * math.sin(q2), UPPER + FORE * math.cos(q2))
    return q1, q2


@dataclass
class Robot:
    q: tuple = field(default_factory=lambda: inverse(0.8, 0.9))
    target: tuple = (0.8, 0.9)
    closed: bool = False
    held: object = None             # the brick in the gripper
    blocks: list = field(default_factory=list)
    x_range: tuple = (0.3, 1.75)    # area the hand can command
    y_range: tuple = (0.06, 1.0)

    @property
    def tip(self):
        return forward(*self.q)[1]

    def command(self, pos, closed):
        """pos: cursor 0..1 from the gesture engine, or None when no hand is visible."""
        if pos is None:
            self.target = self.tip      # hand lost: stop where we are, keep the grip
            return
        (left, right), (low, high) = self.x_range, self.y_range
        self.target = (left + pos[0] * (right - left), high - pos[1] * (high - low))
        if closed and not self.closed:
            self._grab()
        elif not closed and self.held:
            self._release()
        self.closed = closed

    def step(self, dt):
        limit = MAX_SPEED * dt
        self.q = tuple(a + min(max(b - a, -limit), limit) for a, b in zip(self.q, inverse(*self.target)))
        self._move_blocks(dt)

    # Each game decides what these do.
    def _grab(self): ...
    def _release(self): ...
    def _move_blocks(self, dt): ...
