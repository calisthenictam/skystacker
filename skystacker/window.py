"""The game window: menu, both games and the robot arm. Steered by the hand in front of the camera."""
from __future__ import annotations

import math
import sys
import time

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QApplication, QWidget

from .puzzle_game import CELL, COLORS, COLUMNS, LEVELS, ZONES, PuzzleGame, parse
from .robot_arm import SHOULDER, forward
from .scoring import PERFECT
from .scenery import Scenery
from .tower_game import LIVES, METRES, SUPPLY_X, WIDTH, TowerGame
from .tracker import Tracker

WHITE, LINE = QColor("white"), QColor("#5a606b")
GREEN, RED = QColor("#30c759"), QColor("#ff3b30")


class GameWindow(QWidget):
    """mode: 'menu', 'puzzle' or 'tower'. level=None opens the menu."""

    def __init__(self, tracker, level=None):
        super().__init__()
        self.setWindowTitle("SkyStacker")
        self.resize(1100, 680)
        self.setMouseTracking(True)
        self.setMinimumSize(900, 660)
        self.hint = False
        self.mode, self.best = "menu", 0
        self.scenery = Scenery()
        self.news_seen, self.news_since = None, 0.0
        self.spot = QPointF(-100, -100)         # hand or mouse in the menu
        self.praise_seen, self.praise_since = None, 0.0
        self.robot = PuzzleGame(0)
        if level is not None:
            self.open_level(level)
        self.cam, self.error, self.hand_seen, self.pinching = None, "", False, False
        self.sign, self.progress = None, 0.0    # sign being held right now
        self.mouse_on = False                   # the hand steers; M or a missing camera allows the mouse
        self.tracker = tracker
        tracker.updated.connect(self.on_hand)
        tracker.failed.connect(self.on_error)
        tracker.start()
        self.last = time.monotonic()
        self.timer = QTimer(self, interval=16)
        self.timer.timeout.connect(self.tick)
        self.timer.start()

    # ---------- control ----------
    def on_hand(self, state, cam):
        self.cam, self.error, self.pinching = cam, "", state.pinching
        self.sign, self.progress = state.pose, state.progress
        if self.mode != "menu":
            if state.present:
                self.robot.command(state.pos, state.pinching)
            elif self.hand_seen:        # only when a hand leaves, so the mouse can still steer
                self.robot.command(None, False)
        elif state.present:
            self.spot = QPointF(state.pos[0] * self.width(), state.pos[1] * self.height())
            if state.event == "down":
                self.choose(self.spot)
        self.hand_seen = state.present
        if state.fired:
            self.on_sign(state.fired)

    def on_error(self, text):
        self.error, self.cam, self.hand_seen, self.pinching = text, None, False, False
        self.sign, self.progress = None, 0.0

    def closeEvent(self, e):
        self.timer.stop()
        self.tracker.stop()
        super().closeEvent(e)

    def _mouse(self, e):
        if self.mode == "menu":
            self.spot = e.position()
            if e.type() == QEvent.MouseButtonPress:
                self.choose(self.spot)
            return
        if not (self.mouse_on or self.error):
            return
        (left, right), (low, high) = self.robot.x_range, self.robot.y_range
        x = (e.position().x() / self._scale() - self._left() - left) / (right - left)
        y = (high - (self._floor() - e.position().y()) / self._scale()) / (high - low)
        self.robot.command((min(max(x, 0), 1), min(max(y, 0), 1)), bool(e.buttons() & Qt.LeftButton))

    mousePressEvent = mouseReleaseEvent = mouseMoveEvent = _mouse

    def _cards(self):
        w, h = 340, 250
        x, y = self.width() / 2, max(self.height() - h - 24, 376)
        return {"tower": QRectF(x - w - 20, y, w, h), "puzzle": QRectF(x + 20, y, w, h)}

    def choose(self, spot):
        for name, card in self._cards().items():
            if card.contains(spot):
                self.open_level(0) if name == "puzzle" else self.open_tower()

    def signs(self):
        """What each sign does right now: {sign: (label, action)}."""
        if self.mode == "menu":
            return {"one": ("Tower drop", self.open_tower), "peace": ("Picture puzzle", lambda: self.open_level(0))}
        out = {"three": ("Restart", self.restart), "rock": ("Menu", self.open_menu)}
        if self.robot.done:
            out["thumb"] = ("Play again" if self.mode == "tower" else "Next level", self.next_round)
        elif self.mode == "puzzle":
            out["fist"] = ("Undo", self.robot.undo)
            out["peace"] = ("Hint", self.toggle_hint)
        return out

    def on_sign(self, sign):
        if sign in self.signs():
            self.signs()[sign][1]()

    def toggle_hint(self):
        self.hint = not self.hint

    def open_menu(self):
        self.mode = "menu"

    def restart(self):
        """From the very beginning: level 1, or a new tower."""
        self.open_tower() if self.mode == "tower" else self.open_level(0)

    def next_round(self):
        if self.mode == "tower":
            self.open_tower()
        else:
            self.open_level((self.robot.level + 1) % len(LEVELS))

    def open_level(self, level):
        self.mode, self.robot, self.hint = "puzzle", PuzzleGame(level), False

    def open_tower(self):
        self.mode, self.robot = "tower", TowerGame()

    def tick(self):
        now = time.monotonic()
        if self.mode != "menu":
            self.robot.step(min(now - self.last, 0.05))
        self.last = now
        self.update()
        if self.mode == "tower":
            self.best = max(self.best, self.robot.score)

    def keyPressEvent(self, e):
        key = e.key()
        if key == Qt.Key_M:
            self.mouse_on = not self.mouse_on
        elif key == Qt.Key_C:
            self.tracker.next_camera()
            self.cam, self.hand_seen = None, False
        elif key == Qt.Key_Escape:
            if self.mode == "menu":
                self.close()
            self.open_menu()
        elif self.mode == "menu":
            if key == Qt.Key_1:
                self.open_tower()
            elif key == Qt.Key_2:
                self.open_level(0)
        elif key == Qt.Key_N:
            self.next_round()
        elif key == Qt.Key_R:
            self.restart()
        elif key == Qt.Key_H:
            self.toggle_hint()
        elif key in (Qt.Key_Z, Qt.Key_Backspace) and self.mode == "puzzle":
            self.robot.undo()

    # ---------- layout ----------
    def _scale(self):
        return min(self.width() / 2.2, (self.height() - 150) / 1.45)

    def _left(self):
        return self.width() / self._scale() / 2 - 0.82      # arm and plate centred together

    def _floor(self):
        return self.height() - 60

    def _pt(self, p):
        return QPointF((p[0] + self._left()) * self._scale(), self._floor() - p[1] * self._scale())

    def _slot_rect(self, zone, col, row, width):
        s = self._scale()
        corner = self._pt((ZONES[zone] + col * CELL, (row + 1) * CELL))
        return QRectF(corner.x(), corner.y(), width * CELL * s, CELL * s)

    # ---------- painting ----------
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#24272d"))
        if self.mode == "menu":
            self._paint_menu(p)
            p.end()
            return
        if self.mode == "tower":
            g = self.robot
            self.scenery.paint(p, self.width(), self._floor(), self._scale(), g.sink + g.view, g.clock + (g.collapsed or 0))
            p.save()
            p.translate(0, g.view * self._scale())      # the camera goes down with a falling tower
            self._paint_tower(p)
            self._paint_arm(p)
            self._paint_praise(p)
            p.restore()
            shade = QColor(20, 22, 26, 190)
            p.fillRect(QRectF(0, self.height() - 38, self.width(), 38), shade)
            p.fillRect(QRectF(0, 0, self.width(), 46), shade)
            p.setPen(Qt.NoPen)
            p.setBrush(shade)
            p.drawRoundedRect(QRectF(self.width() - 206, 54, 198, 144), 8, 8)
            self._paint_news(p)
        else:
            p.fillRect(QRectF(0, self._floor(), self.width(), 60), QColor("#343941"))
            self._paint_plate(p)
            self._paint_bricks(p)
            self._paint_arm(p)
            self._paint_goal(p)
            self._paint_praise(p)
            self._paint_verdict(p)
        self._paint_status(p)
        p.end()

    def _paint_arm(self, p):
        r, s = self.robot, self._scale()
        elbow, tip = map(self._pt, forward(*r.q))
        shoulder = self._pt(SHOULDER)
        p.setPen(QPen(QColor("#5a606b"), 46, Qt.SolidLine, Qt.FlatCap))
        p.drawLine(self._pt((0, 0)), shoulder)
        for start, end, width in ((shoulder, elbow, 24), (elbow, tip + QPointF(0, -0.10 * s), 17)):
            p.setPen(QPen(QColor("#e8eaee"), width, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(start, end)
        p.setPen(QPen(QColor("#ff9500"), 6))
        p.setBrush(QColor("#24272d"))
        p.drawEllipse(shoulder, 15, 15)
        p.drawEllipse(elbow, 11, 11)
        gap = (0.075 if r.closed else 0.12) * s
        p.setPen(QPen(GREEN if r.closed else QColor("#ff9500"), 6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        top = tip + QPointF(0, -0.10 * s)
        p.drawPolyline([tip + QPointF(-gap, 0), top + QPointF(-gap, 0), top + QPointF(gap, 0), tip + QPointF(gap, 0)])
        p.setPen(QPen(QColor(255, 255, 255, 150), 2, Qt.DashLine))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(self._pt(r.target), 16, 16)

    # ---------- menu ----------
    def _paint_menu(self, p):
        self._font(p, 34, True)
        p.setPen(WHITE)
        cards = self._cards()
        top = cards["tower"].top()
        p.drawText(QRectF(0, top - 80, self.width(), 44), Qt.AlignCenter, "Choose a game")
        self._font(p, 17)
        p.drawText(QRectF(0, top - 36, self.width(), 26), Qt.AlignCenter,
                   "Hold up one finger or two fingers to start. You can also point the circle at a game and pinch")
        info = {"tower": ("1 finger: Tower drop", "Build a tower floor by floor. Exactly in line\ngives the most points. A crooked tower falls!"),
                "puzzle": ("2 fingers: Picture puzzle", "Copy the brick picture.\nExact drops give more points.")}
        art = {"tower": "R2 1 0, Y2 1 1, B2 1 2", "puzzle": "O1 0 0, W2 1 0, O1 3 0, O2 0 1, O2 2 1, R2 1 2"}
        for name, card in cards.items():
            on = card.contains(self.spot)
            p.setPen(QPen(WHITE, 3) if on else QPen(LINE, 1))
            p.setBrush(QColor("#4a5160") if on else QColor("#343941"))
            p.drawRoundedRect(card, 8, 8)
            for color, width, col, row in parse(art[name]):
                self._brick(p, QRectF(card.center().x() - 64 + col * 32, card.top() + 122 - (row + 1) * 32,
                                      width * 32, 32), color)
            p.setPen(WHITE)
            self._font(p, 22, True)
            p.drawText(card.adjusted(0, 138, 0, -78), Qt.AlignCenter, info[name][0])
            self._font(p, 15)
            p.drawText(card.adjusted(12, 176, -12, -14), Qt.AlignCenter, info[name][1])
        self._paint_camera(p, QRectF(self.width() / 2 - 160, 16, 320, 240))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(0, 0, 0, 170), 5))
        p.drawEllipse(self.spot, 14, 14)
        p.setPen(QPen(WHITE, 2.5))
        p.drawEllipse(self.spot, 14, 14)

    # ---------- tower ----------
    def _slab(self, p, b, outline=None):
        s = self._scale()
        r = QRectF(0, 0, b.width * s, CELL * s)
        p.save()
        p.translate(self._pt((b.x, b.y)))
        p.rotate(-b.angle)
        r.moveCenter(QPointF(0, 0))
        self._brick(p, r, b.color, outline)
        self._windows(p, r)
        p.restore()

    def _windows(self, p, r):
        """Turns a brick into a floor of a building: a row of lit windows."""
        size, count = r.height() * 0.36, 3
        gap = (r.width() - count * size) / (count + 1)
        p.setPen(QPen(QColor(0, 0, 0, 90), 1.5))
        p.setBrush(QColor("#fff3c4"))
        for i in range(count):
            w = QRectF(r.left() + gap + i * (size + gap), r.center().y() - size * 0.35, size, size)
            p.drawRect(w)
            p.drawLine(QPointF(w.center().x(), w.top()), QPointF(w.center().x(), w.bottom()))

    def _paint_tower(self, p):
        g, s = self.robot, self._scale()
        if g.falling and g.hit == "miss":
            self._slab(p, g.falling)            # behind the ground, so it drops out of sight
        ground = self._pt((0, -g.sink)).y()
        p.fillRect(QRectF(0, ground, self.width(), 2000), QColor("#343941"))
        plate = QPointF(0, 3)
        p.setPen(QPen(GREEN, 6, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(self._pt((g.base_x - WIDTH / 2, -g.sink)) + plate, self._pt((g.base_x + WIDTH / 2, -g.sink)) + plate)
        # The arm stands on a mast that grows with the tower, and the next floor waits on a lift.
        foot = self._pt((0, 0))
        if g.sink > 0:
            p.setPen(QPen(QColor("#5a606b"), 5))
            for side in (-18, 18):
                p.drawLine(QPointF(foot.x() + side, foot.y()), QPointF(foot.x() + side, ground))
            p.setPen(QPen(QColor("#5a606b"), 3))
            step = CELL * s
            for i in range(int((ground - foot.y()) / step) + 1):
                y = ground - i * step
                if y - step > foot.y() - step and y < self.height() + step - g.view * s:
                    p.drawLine(QPointF(foot.x() - 18, y), QPointF(foot.x() + 18, max(y - step, foot.y())))
            p.setPen(QPen(QColor("#5a606b"), 6, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(foot.x(), foot.y() + 4), self._pt((SUPPLY_X + 0.2, 0)) + QPointF(0, 4))
        for b in g.stack:
            y = self._pt((0, b.y)).y() + g.view * s
            if -80 < y < self.height() + 80:
                p.save()
                if g.collapsed is None:
                    p.translate(g.sway_at(b.y) * s, 0)
                self._slab(p, b)
                p.restore()
        if g.falling and g.hit != "miss":
            self._slab(p, g.falling)
        ready = None if g.held or g.done else g.reachable()
        for b in g.blocks:
            if b is not g.held:
                self._slab(p, b, WHITE if b is ready else None)
        if g.held:
            r = QRectF(0, 0, g.held.width * s, CELL * s)
            r.moveCenter(self._pt((g.top_x, g.landing_y)))      # the perfect spot
            exact = abs(g.held.x - g.top_x) <= PERFECT
            p.setPen(QPen(GREEN if exact else WHITE, 2, Qt.DashLine))
            p.setBrush(QColor(255, 255, 255, 20))
            p.drawRect(r)
            p.drawLine(self._pt((g.held.x, g.held.y)), self._pt((g.held.x, g.landing_y)))
            self._slab(p, g.held, GREEN if exact else WHITE)

    def _paint_news(self, p):
        """Banner for a height goal."""
        g, now = self.robot, time.monotonic()
        if g.news is not self.news_seen:
            self.news_seen, self.news_since = g.news, now
        age = now - self.news_since
        if not g.news or age > 3 or g.collapsed is not None:
            return
        name, bonus, extra = g.news
        p.save()
        p.setOpacity(min(1.0, (3 - age) * 2, age * 5 + 0.2))
        box = QRectF(0, 0, 420, 92)
        box.moveCenter(QPointF(self.width() / 2, 104))
        p.setPen(QPen(QColor("#ffd60a"), 2))
        p.setBrush(QColor(20, 22, 26, 225))
        p.drawRoundedRect(box, 8, 8)
        p.setPen(WHITE)
        self._font(p, 26, True)
        p.drawText(box.adjusted(0, 10, 0, -40), Qt.AlignCenter, name)
        self._font(p, 17)
        p.drawText(box.adjusted(0, 52, 0, -10), Qt.AlignCenter, f"+{bonus} points" + ("  and one life back" if extra else ""))
        p.restore()

    def _paint_praise(self, p):
        """Points rising from the brick that was just dropped."""
        g, now = self.robot, time.monotonic()
        if g.praise is not self.praise_seen:
            self.praise_seen, self.praise_since = g.praise, now
        age = now - self.praise_since
        if not g.praise or age > 1.3:
            return
        word, points, x, y = g.praise
        spot = self._pt((x, y)) + QPointF(self._scale() * 0.24, -20 - 45 * age)
        color = QColor("#ffd60a") if word == "Perfect!" else QColor("#ff6b61") if not points else QColor("white")
        color.setAlphaF(min(1.0, (1.3 - age) * 2))
        self._font(p, 26 if word == "Perfect!" else 20, True)
        p.setPen(color)
        p.drawText(spot, f"{word} +{points}" if points else word)

    def _font(self, p, size, bold=False):
        f = self.font()
        f.setPixelSize(size)
        f.setBold(bold)
        p.setFont(f)

    def _brick(self, p, rect, color, outline=None):
        r = rect.adjusted(1.5, 1.5, -1.5, -1.5)
        p.setPen(QPen(outline, 3) if outline else Qt.NoPen)
        p.setBrush(QColor(COLORS[color]))
        p.drawRoundedRect(r, 4, 4)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 60))
        p.drawRect(QRectF(r.left() + 4, r.top() + 4, r.width() - 8, max(2.0, r.height() * 0.12)))

    def _paint_plate(self, p):
        a, b = self._slot_rect("build", 0, 0, 1), self._slot_rect("build", COLUMNS - 1, 0, 1)
        p.setPen(QPen(QColor(255, 255, 255, 22), 1))
        for c in range(COLUMNS + 1):
            x = a.left() + c * a.width()
            p.drawLine(QPointF(x, a.bottom()), QPointF(x, a.bottom() - 5 * a.height()))
        p.setPen(QPen(GREEN, 6, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(a.bottomLeft() + QPointF(0, 3), b.bottomRight() + QPointF(0, 3))
        self._font(p, 15)
        p.setPen(WHITE)
        for zone, label in (("supply", "Your bricks"), ("build", "Build here")):
            left = self._slot_rect(zone, 0, 0, COLUMNS)
            p.drawText(QRectF(left.left(), self._floor() + 8, left.width(), 20), Qt.AlignCenter, label)
        if self.hint:
            shift = self.robot.shift
            p.setBrush(Qt.NoBrush)
            for color, width, col, row in self.robot.goal:
                p.setPen(QPen(QColor(COLORS[color]), 2, Qt.DashLine))
                p.drawRect(self._slot_rect("build", col + shift, row, width).adjusted(4, 4, -4, -4))

    def _paint_bricks(self, p):
        g, s = self.robot, self._scale()
        ready = None if g.held or g.done else g.reachable()
        crossed = g.wrong_bricks() if g.failed else []
        if g.held:
            zone, col, row = g.landing()
            p.setPen(QPen(WHITE, 2, Qt.DashLine))
            p.setBrush(QColor(255, 255, 255, 25))
            p.drawRect(self._slot_rect(zone, col, row, g.held.width).adjusted(2, 2, -2, -2))
        for b in sorted(g.blocks, key=lambda b: b is g.held):
            r = QRectF(0, 0, b.width * CELL * s, CELL * s)
            r.moveCenter(self._pt((b.x, b.y)))
            wrong = b in crossed
            self._brick(p, r, b.color, WHITE if b is g.held or b is ready else RED if wrong else None)
            if wrong:
                c, k = r.center(), r.height() * 0.24
                for width, color in ((9, QColor(20, 22, 26)), (4, WHITE)):
                    p.setPen(QPen(color, width, Qt.SolidLine, Qt.RoundCap))
                    p.drawLine(c + QPointF(-k, -k), c + QPointF(k, k))
                    p.drawLine(c + QPointF(-k, k), c + QPointF(k, -k))

    def _paint_goal(self, p):
        g, cell = self.robot, 27
        build = self._slot_rect("build", 0, 0, COLUMNS)
        panel = QRectF(0, 0, 200, 192)
        panel.moveCenter(QPointF(build.center().x(), 0))
        panel.moveTop(52)
        p.setPen(QPen(LINE, 1))
        p.setBrush(QColor("#1b1d22"))
        p.drawRoundedRect(panel, 8, 8)
        self._font(p, 15, True)
        p.setPen(WHITE)
        p.drawText(QRectF(panel.left(), panel.top() + 8, panel.width(), 20), Qt.AlignCenter, f"Build this: {g.name}")
        span = max(c + w for _, w, c, _ in g.goal)
        first = min(c for _, _, c, _ in g.goal)
        x0 = panel.center().x() - (first + span) / 2 * cell
        for color, width, col, row in g.goal:
            self._brick(p, QRectF(x0 + col * cell, panel.bottom() - 12 - (row + 1) * cell, width * cell, cell), color)

    def _hand_status(self):
        """(text, colour) that says what the computer sees right now."""
        if self.error:
            return self.error + " Trying again. The mouse works meanwhile.", RED
        if self.cam is None:
            return "Starting the camera...", LINE
        if self.tracker.dark:
            return "The camera picture is black. Open its cover or press C for another camera", RED
        if not self.hand_seen:
            return "No hand seen. Hold one hand up", QColor("#ff9500")
        if self.progress > 0.1 and self.sign in self.signs():
            return f"Hold: {self.signs()[self.sign][0]}", GREEN
        return ("Hand: pinching", GREEN) if self.pinching else ("Hand: open", GREEN)

    def _paint_camera(self, p, r):
        """The live picture with the tracked hand, framed in the colour of the hand status."""
        text, color = self._hand_status()
        p.fillRect(r, QColor("#1b1d22"))
        if self.cam is not None:
            p.drawImage(r, self.cam)
        p.setPen(QPen(color, 4))
        p.setBrush(Qt.NoBrush)
        p.drawRect(r)
        if self.progress > 0.1 and self.sign in self.signs():
            p.fillRect(QRectF(r.left(), r.bottom() + 5, r.width() * self.progress, 7), GREEN)
        self._font(p, 15, True)
        flags = Qt.AlignCenter | Qt.TextWordWrap
        if self.cam is None:
            p.setPen(WHITE)
            p.drawText(r.adjusted(12, 8, -12, -8), flags, text)
            return
        need = p.boundingRect(QRectF(0, 0, r.width() - 16, 200), flags, text).height() + 10
        strip = QRectF(r.left() + 2, r.bottom() - need - 2, r.width() - 4, need)
        p.fillRect(strip, QColor(20, 22, 26, 215))
        p.setPen(WHITE)
        p.drawText(strip.adjusted(8, 0, -8, 0), flags, text)

    def _paint_verdict(self, p):
        """The last brick is placed and the picture is not right."""
        g = self.robot
        if not g.failed:
            return
        p.setPen(QPen(RED, 6))
        p.setBrush(Qt.NoBrush)
        p.drawRect(self.rect().adjusted(3, 3, -3, -3))
        count = len(g.wrong_bricks())
        box = QRectF(0, 0, 440, 124)
        box.moveCenter(QPointF(self._pt((0.62, 0)).x(), self.height() * 0.52))
        p.setPen(QPen(RED, 3))
        p.setBrush(QColor(20, 22, 26, 235))
        p.drawRoundedRect(box, 8, 8)
        p.setPen(QColor("#ff6b61"))
        self._font(p, 32, True)
        p.drawText(box.adjusted(0, 10, 0, -64), Qt.AlignCenter, "Wrong picture!")
        p.setPen(WHITE)
        self._font(p, 16)
        p.drawText(box.adjusted(0, 60, 0, -10), Qt.AlignCenter,
                   f"{count} brick{'s are' if count != 1 else ' is'} in the wrong place.\n"
                   "Fist to undo   \u00b7   3 fingers to start again")

    def _paint_status(self, p):
        g, tower = self.robot, self.mode == "tower"
        self._font(p, 16)
        p.setPen(WHITE)
        dot = "   \u00b7   "
        text = dot.join(
            ("Pinch to pick up", "Open to drop", "Line it up or the tower falls", "3 fingers: restart",
             "Index + little finger: menu") if tower else
            ("Pinch to pick up", "Open to drop", "Fist: undo", "2 fingers: hint", "3 fingers: restart",
             "Index + little finger: menu"))
        p.drawText(QRectF(16, 12, self.width() - 32, 34), Qt.AlignCenter | Qt.TextWordWrap, text)
        if tower:
            floors = len(g.stack) if g.collapsed is None else g.height
            goal, name = g.next_goal
            line = (f"Height {floors * METRES} m    Floors {floors}    Lives {g.lives} of {LIVES}    Best {self.best}    "
                    f"Next goal: {name} at {goal * METRES} m")
        else:
            line = (f"Level {g.level + 1} of {len(LEVELS)}    Bricks {g.used} of {len(g.goal)}    "
                    f"Moves {g.moves}    Time {int(g.time) // 60}:{int(g.time) % 60:02d}")
        p.drawText(QPointF(16, self.height() - 14), line)
        self._paint_camera(p, QRectF(16, 54, 224, 168))
        p.setPen(WHITE)
        box = QRectF(self.width() - 176, 52, 160, 100)
        self._font(p, 15)
        p.drawText(QRectF(box.left(), box.top(), box.width(), 20), Qt.AlignRight, "Points")
        self._font(p, 40, True)
        p.drawText(QRectF(box.left() - 80, box.top() + 18, box.width() + 80, 48), Qt.AlignRight, str(g.score))
        if tower and g.stack and g.collapsed is None:
            self._paint_balance(p, g.lean[0], QRectF(box.right() - 160, box.top() + 102, 160, 12))
        if g.streak > 1:
            self._font(p, 16, True)
            p.setPen(QColor("#ffd60a"))
            p.drawText(QRectF(box.left() - 80, box.top() + 70, box.width() + 80, 22), Qt.AlignRight,
                       f"{g.streak} perfect in a row")
        if g.done:
            self._paint_end(p, g, tower)

    def _paint_balance(self, p, stable, bar):
        color = GREEN if stable > 0.5 else QColor("#ffd60a") if stable > 0.25 else QColor("#ff3b30")
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#343941"))
        p.drawRoundedRect(bar, 4, 4)
        p.setBrush(color)
        p.drawRoundedRect(QRectF(bar.left(), bar.top(), max(8.0, bar.width() * stable), bar.height()), 4, 4)
        self._font(p, 15)
        p.setPen(WHITE)
        p.drawText(QRectF(bar.left(), bar.bottom() + 5, bar.width(), 20), Qt.AlignRight,
                   "Balance" if stable > 0.5 else "Wobbling!" if stable > 0.25 else "About to fall!")

    def _paint_end(self, p, g, tower):
        last = not tower and g.level + 1 == len(LEVELS)
        if tower:
            title = "The tower fell!" if g.collapsed is not None else "Game over"
            result = f"{g.score} points, {g.height * METRES} m high, {g.best_streak} perfect in a row"
            again = "Thumbs up to play again"
        else:
            title = "You built them all!" if last else f"Correct! {g.name} finished"
            result = f"{g.score} points, {g.moves} moves, {int(g.time)} seconds"
            again = "Thumbs up to start again" if last else "Thumbs up for the next level"
        box = QRectF(0, 0, 540, 140)
        box.moveCenter(QPointF(self.width() / 2, self.height() * 0.48))
        p.setPen(QPen(GREEN, 3))
        p.setBrush(QColor(20, 22, 26, 240))
        p.drawRoundedRect(box, 8, 8)
        p.setPen(WHITE)
        self._font(p, 28, True)
        p.drawText(box.adjusted(0, 16, 0, -80), Qt.AlignCenter, title)
        self._font(p, 17)
        p.drawText(box.adjusted(16, 62, -16, -12), Qt.AlignCenter, f"{result}\n{again}   \u00b7   Index + little finger for the menu")


def main(camera=0):
    app = QApplication(sys.argv[:1])
    window = GameWindow(Tracker(camera))
    window.showMaximized()
    sys.exit(app.exec())
