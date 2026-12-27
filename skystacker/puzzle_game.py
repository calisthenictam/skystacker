"""Picture puzzle: copy the picture with the given bricks. No camera, no window."""
from __future__ import annotations

import random
from dataclasses import dataclass

from .robot_arm import Robot
from .scoring import rate

CELL = 0.135                                # brick height and width of one column, in metres
COLUMNS = 5
ZONES = {"supply": 0.30, "build": 1.05}     # left edge of each area
MAX_ROWS = 7
FALL_SPEED = 2.5

COLORS = {"R": "#ff3b30", "O": "#ff9500", "Y": "#ffd60a", "G": "#30c759", "B": "#0a84ff", "W": "#d5dae3"}

# One brick is "colour width column row"; row 0 is the ground. Add your own levels here.
LEVELS = [
    ("Tower", "R2 1 0, Y2 1 1, B2 1 2"),
    ("Stairs", "G2 0 0, G1 2 0, Y2 0 1, R1 0 2"),
    ("Gate", "B1 0 0, B1 3 0, B1 0 1, B1 3 1, R2 0 2, R2 2 2, Y2 1 3"),
    ("House", "O1 0 0, W2 1 0, O1 3 0, O2 0 1, O2 2 1, R2 0 2, R2 2 2, R2 1 3"),
    ("Robot", "W1 0 0, W1 3 0, B2 0 1, B2 2 1, Y1 0 2, B2 1 2, Y1 3 2, G2 1 3, R1 1 4"),
]


@dataclass
class Brick:
    color: str
    width: int
    zone: str = "supply"
    col: int = 0
    row: int = 0
    x: float = 0.0
    y: float = 0.0
    points: int = 0

    @property
    def slot(self):
        return self.zone, self.col, self.row

    def home(self):
        """Centre of the slot the brick belongs in."""
        return ZONES[self.zone] + (self.col + self.width / 2) * CELL, (self.row + 0.5) * CELL

    def overlaps(self, zone, col, width):
        return self.zone == zone and self.col < col + width and col < self.col + self.width


def parse(text):
    """'R2 1 0' -> ('R', 2, 1, 0): colour, width, column, row."""
    out = []
    for part in text.split(","):
        kind, col, row = part.split()
        out.append((kind[0], int(kind[1]), int(col), int(row)))
    return out


class PuzzleGame(Robot):
    def __init__(self, level=0, seed=None):
        super().__init__()
        self.level = level
        self.name, text = LEVELS[level]
        self.goal = parse(text)
        self.moves, self.time, self.started = 0, 0.0, False
        self.history = []
        self.streak = 0
        self.shift = 0                  # where on the plate the picture is being built
        self.praise = None              # (word, points, x, y) of the latest drop, for the screen
        self._deal(random.Random(seed))

    def _deal(self, rng):
        """Stack the given bricks so that the ones needed first lie on top."""
        for row in sorted({g[3] for g in self.goal}, reverse=True):
            group = [g for g in self.goal if g[3] == row]
            rng.shuffle(group)
            for color, width, _, _ in group:
                b = Brick(color, width)
                b.col = min(range(COLUMNS - width + 1), key=lambda c: (self._height("supply", c, width), c))
                b.row = self._height("supply", b.col, width)
                b.x, b.y = b.home()
                self.blocks.append(b)

    def _height(self, zone, col, width):
        return max([b.row + 1 for b in self.blocks if b is not self.held and b.overlaps(zone, col, width)], default=0)

    def is_free(self, b):
        return not any(o.row > b.row and o.overlaps(b.zone, b.col, b.width) for o in self.blocks if o is not b)

    def reachable(self):
        """The brick the gripper would take right now, or None."""
        x, y = self.tip
        near = [b for b in self.blocks if self.is_free(b)
                and abs(b.x - x) <= b.width * CELL / 2 + 0.03 and abs(b.y - y) <= 0.11]
        return min(near, key=lambda b: (b.x - x) ** 2 + (b.y - y) ** 2, default=None)

    def landing(self):
        """Slot where the held brick would land: it snaps to the nearest column."""
        b = self.held
        options = [(zone, c) for zone in ZONES for c in range(COLUMNS - b.width + 1)
                   if self._height(zone, c, b.width) < MAX_ROWS]
        zone, col = min(options, key=lambda o: abs(ZONES[o[0]] + (o[1] + b.width / 2) * CELL - b.x))
        return zone, col, self._height(zone, col, b.width)

    def _grab(self):
        if not self.done:
            self.held = self.reachable()
            self.started = self.started or self.held is not None

    def _release(self):
        b, slot = self.held, self.landing()
        moved = slot != b.slot
        if moved:
            self.history.append((b, b.slot, b.points))
            self.moves += 1
        b.zone, b.col, b.row = slot
        self.held = None
        if not moved:
            return
        b.points = 0
        if b.zone == "build":           # points for a straight drop; right or wrong shows at the end
            x, y = b.home()
            word, b.points, self.streak = rate(b.x - x, self.streak)
            self.praise = (word, b.points, x, y)
        self.shift = self.match()[1]

    def wrong_bricks(self):
        """Bricks on the plate that do not fit the picture."""
        fits = self._shifted(self.shift)
        return [b for b in self.blocks if b.zone == "build" and b is not self.held
                and (b.color, b.width, b.col, b.row) not in fits]

    @property
    def used(self):
        return sum(b.zone == "build" and b is not self.held for b in self.blocks)

    @property
    def failed(self):
        """Every brick is used, but the picture is not right."""
        return self.held is None and not self.done and self.used == len(self.blocks)

    @property
    def score(self):
        return sum(b.points for b in self.blocks)

    def undo(self):
        if self.history and not self.held and not self.done:
            b, (b.zone, b.col, b.row), b.points = self.history.pop()
            self.streak = 0
            self.shift = self.match()[1]
            b.x, b.y = b.home()

    def _move_blocks(self, dt):
        if self.started and not self.done:
            self.time += dt
        for b in self.blocks:
            if b is self.held:
                b.x, b.y = self.tip[0], max(self.tip[1], CELL / 2)
            else:
                x, y = b.home()
                b.x += (x - b.x) * min(1.0, 15 * dt)        # slide into the column
                b.y = max(b.y - FALL_SPEED * dt, y)

    def _shifted(self, shift):
        return {(color, width, col + shift, row) for color, width, col, row in self.goal}

    def match(self):
        """(bricks in the right place, sideways shift). The picture may stand anywhere on the plate."""
        built = {(b.color, b.width, b.col, b.row) for b in self.blocks if b.zone == "build" and b is not self.held}
        span = max(col + width for _, width, col, _ in self.goal)
        shifts = range(COLUMNS - span + 1)
        best = max(shifts, key=lambda s: (len(built & self._shifted(s)), s == self.shift, -s))
        return len(built & self._shifted(best)), best

    @property
    def correct(self):
        return self.match()[0]

    @property
    def done(self):
        return self.held is None and self.correct == len(self.goal)
