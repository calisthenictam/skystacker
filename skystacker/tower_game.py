"""Tower drop: put brick on brick. Lined up exactly gives the most points, and a crooked tower falls over.
No camera, no window."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .puzzle_game import CELL, FALL_SPEED
from .robot_arm import Robot
from .scoring import rate

BASE_X, SUPPLY_X = 1.38, 0.55       # middle of the plate, and where new bricks appear
WIDTH, MIN_WIDTH = 0.30, 0.18
SHRINK_EVERY, SHRINK = 5, 0.9       # bricks get narrower as the tower grows
LIVES = 3
VISIBLE = 4                         # floors kept in view; above that the camera and the arm climb along
PALETTE = "RYBGO"
COLLAPSE_SECONDS = 2.2              # time to watch it fall before the round ends; taller towers get more
METRES = 3                          # what one floor counts for in the height display
SET_AFTER = 12                      # floors this far down are set firm and no longer affect the balance
WIND_FROM, WIND_STEP, WIND_MAX = 8, 0.003, 0.05     # sway of the top: first floor, growth per floor, limit
GOALS = [(8, "Above the rooftops"), (16, "In the clouds"), (28, "Above the clouds"), (42, "Edge of space")]
GOAL_EVERY = 14                     # after the last named goal
GOAL_BONUS = 250


@dataclass
class Slab:
    x: float
    y: float
    width: float
    color: str
    angle: float = 0.0              # degrees; these four only matter once the tower falls
    vx: float = 0.0
    vy: float = 0.0
    spin: float = 0.0


class TowerGame(Robot):
    def __init__(self):
        super().__init__()
        self.stack = []
        self.lives, self.score, self.streak, self.best_streak = LIVES, 0, 0, 0
        self.sink = 0.0                 # how far camera and arm have climbed
        self.view = 0.0                 # camera moving back down during a collapse
        self.base_x = BASE_X
        self.clock = 0.0
        self.sway = 0.0                 # sideways movement of the top right now
        self.goals = 0
        self.news = None                # (title, bonus, extra life) of the latest height goal
        self.falling = None
        self.hit = "miss"               # what the falling brick will do: 'land', 'knock' or 'miss'
        self.collapsed = None           # seconds since the tower started to fall
        self.count = 0
        self.praise = None
        self.height = 0                 # final height, set when the round ends
        self._deal()

    def _deal(self):
        width = max(WIDTH * SHRINK ** (len(self.stack) // SHRINK_EVERY), MIN_WIDTH)
        self.blocks = [Slab(SUPPLY_X, CELL / 2, width, PALETTE[self.count % len(PALETTE)])]
        self.count += 1

    @property
    def done(self):
        return self.lives == 0 or (self.collapsed or 0) > self.fall_time

    @property
    def fall_time(self):
        return COLLAPSE_SECONDS + min(2.0, self.sink * 0.4)

    @property
    def next_goal(self):
        """(floor, name) of the next height goal. It never ends."""
        if self.goals < len(GOALS):
            return GOALS[self.goals]
        return GOALS[-1][0] + (self.goals - len(GOALS) + 1) * GOAL_EVERY, "Deeper into space"

    @property
    def lean(self):
        """(stability 1..0, direction). At every joint, the weight above must stay over the contact area."""
        worst, side = 1.0, 0
        weight = moment = 0.0
        for i in range(len(self.stack) - 1, max(-1, len(self.stack) - 1 - SET_AFTER), -1):
            s = self.stack[i]
            weight += s.width
            moment += s.width * s.x
            x, half = (self.stack[i - 1].x, self.stack[i - 1].width / 2) if i else (self.base_x, WIDTH / 2)
            left, right = max(x - half, s.x - s.width / 2), min(x + half, s.x + s.width / 2)
            off = moment / weight - (left + right) / 2
            stable = 1 - abs(off) / max((right - left) / 2, 1e-6)
            if stable < worst:
                worst, side = stable, (1 if off > 0 else -1)
        return max(worst, 0.0), side

    @property
    def top_x(self):
        return (self.stack[-1].x if self.stack else self.base_x) + self.sway

    def sway_at(self, y):
        """The tower bends: nothing at the bottom of the view, everything at the top."""
        return self.sway * min(max(y / self.landing_y, 0.0), 1.0) ** 1.5

    @property
    def landing_y(self):
        return (len(self.stack) + 0.5) * CELL - self.sink

    def reachable(self):
        x, y = self.tip
        return next((b for b in self.blocks if abs(b.x - x) <= b.width / 2 + 0.03 and abs(b.y - y) <= 0.11), None)

    def _grab(self):
        if not self.done and self.collapsed is None:
            self.held = self.reachable()

    def _release(self):
        b, self.held = self.held, None
        if b.x < (SUPPLY_X + BASE_X) / 2:
            b.x, b.y = SUPPLY_X, CELL / 2       # not over the tower: put it back
            return
        self.blocks = []
        self.falling = b
        below, off = self.stack[-1].width if self.stack else WIDTH, abs(b.x - self.top_x)
        # Its middle must be above the brick below. If it only catches the edge, it takes the tower with it.
        self.hit = "land" if off < below / 2 else "knock" if self.stack and off < (below + b.width) / 2 else "miss"

    def _move_blocks(self, dt):
        if self.held:
            self.held.x, self.held.y = self.tip[0], max(self.tip[1], self.landing_y if self._over_tower() else CELL / 2)
        if self.collapsed is not None:
            self._fall_apart(dt)
            return
        goal = max(0, len(self.stack) - VISIBLE) * CELL
        self.sink = min(goal, self.sink + 0.5 * dt)
        self._blow(dt)
        self._follow_sideways(dt)
        for i, s in enumerate(self.stack):
            s.y = (i + 0.5) * CELL - self.sink
        if self.falling:
            self.falling.y -= FALL_SPEED * dt
            if self.hit != "miss" and self.falling.y <= self.landing_y:
                self._settle() if self.hit == "land" else self._knock()
            elif self.falling.y < -3 * CELL:
                self._miss()

    def _blow(self, dt):
        """Wind for tall towers, plus a wobble when the balance is poor."""
        self.clock += dt
        wind = min(max(len(self.stack) - WIND_FROM, 0) * WIND_STEP, WIND_MAX)
        shaky = max(0.0, 0.5 - self.lean[0]) * 0.05 if self.stack else 0.0
        self.sway = wind * math.sin(self.clock * 1.4) + shaky * math.sin(self.clock * 7)

    def _follow_sideways(self, dt):
        """A tower that wanders off is brought back into reach, but never while you are aiming."""
        if self.held or self.falling or not self.stack:
            return
        step = min(max(BASE_X - self.stack[-1].x, -0.15 * dt), 0.15 * dt)
        self.base_x += step
        for s in self.stack:
            s.x += step

    def _over_tower(self):
        """A held brick rests on the tower instead of going through it."""
        return abs(self.tip[0] - self.top_x) < self.held.width

    def _settle(self):
        b, self.falling = self.falling, None
        word, points, self.streak = rate(b.x - self.top_x, self.streak)
        if word == "Perfect!":
            b.x = self.top_x            # click exactly into line
        b.x -= self.sway                # stored as if the air were still
        self.best_streak = max(self.best_streak, self.streak)
        self.score += points
        b.y = self.landing_y
        self.stack.append(b)
        self.praise = (word, points, b.x, b.y)
        stable, side = self.lean
        if stable <= 0:
            self._collapse(side)
        else:
            self._check_goal()
            self._deal()

    def _check_goal(self):
        floor, name = self.next_goal
        if len(self.stack) >= floor:
            self.goals += 1
            bonus, extra = GOAL_BONUS * self.goals, self.lives < LIVES
            self.score += bonus
            self.lives += extra
            self.news = (name, bonus, extra)

    def _knock(self):
        b, self.falling = self.falling, None
        side = 1 if b.x > self.top_x else -1
        self.stack.append(b)
        self._collapse(side)

    def _collapse(self, side):
        """The higher a brick is, the further it is thrown."""
        self.collapsed, self.streak, self.blocks = 0.0, 0, []
        self.height = len(self.stack) - 1       # the brick that brought it down does not count
        rng = random.Random(len(self.stack))
        for s in self.stack:
            s.x += self.sway_at(s.y)
            s.vx = side * (0.15 + 0.9 * min(s.y + self.sink, 0.9)) * rng.uniform(0.7, 1.3)
            s.vy = rng.uniform(0.0, 0.5)
            s.spin = -side * rng.uniform(60, 240)
        self.praise = ("It fell!", 0, self.top_x, self.stack[-1].y)

    def _fall_apart(self, dt):
        self.collapsed += dt
        for s in self.stack:
            s.vy -= 4.0 * dt
            s.x += s.vx * dt
            s.y += s.vy * dt
            s.angle += s.spin * dt
            turned = math.radians(s.angle)
            ground = abs(math.sin(turned)) * s.width / 2 + abs(math.cos(turned)) * CELL / 2
            if s.y < ground - self.sink:
                s.y, s.vy = ground - self.sink, abs(s.vy) * 0.3 if abs(s.vy) > 0.4 else 0.0
                s.vx *= 0.8
                flat = round(s.angle / 90) * 90     # come to rest on a side
                s.spin = (flat - s.angle) * 8
        top = max(s.y for s in self.stack)
        self.view = min(self.view, max(top - 4 * CELL, -self.sink))     # the camera follows the floors down

    def _miss(self):
        b, self.falling = self.falling, None
        self.lives, self.streak = self.lives - 1, 0
        self.praise = ("Missed", 0, b.x, CELL)
        self.height = len(self.stack)
        if not self.done:
            self._deal()
