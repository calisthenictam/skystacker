"""The world behind the tower: city, clouds, sky and stars. Everything depends only on the camera height."""
from __future__ import annotations

import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient

from .puzzle_game import CELL

# Sky colour at the bottom and top of the view, by floor.
SKY = [(0, "#3d6c93", "#2a527c"), (12, "#34699a", "#1f4a7d"), (24, "#2a5590", "#15305f"),
       (36, "#1a3263", "#0c1636"), (48, "#0a1029", "#05070f")]


def _mix(a, b, k):
    a, b = QColor(a), QColor(b)
    return QColor.fromRgbF(*(x + (y - x) * k for x, y in zip(a.getRgbF()[:3], b.getRgbF()[:3])))


def sky_colors(floor):
    if floor >= SKY[-1][0]:
        return QColor(SKY[-1][1]), QColor(SKY[-1][2])
    for (f0, low0, high0), (f1, low1, high1) in zip(SKY, SKY[1:]):
        if floor < f1:
            k = max(0.0, (floor - f0) / (f1 - f0))
            return _mix(low0, low1, k), _mix(high0, high1, k)


class Scenery:
    def __init__(self):
        rng = random.Random(5)
        self.houses = []            # (x, width, height, lit windows), as shares of the view width and metres
        for layer in (0, 1):
            x = -0.02
            while x < 1.02:
                w = rng.uniform(0.045, 0.09)
                self.houses.append((layer, x, w, rng.uniform(0.35, 0.8) + (0.3 if layer == 0 else 0), rng.random()))
                x += w * rng.uniform(0.9, 1.15)
        self.clouds = [(rng.random(), rng.uniform(9, 34) * CELL, rng.uniform(0.7, 1.5), rng.uniform(0.004, 0.012))
                       for _ in range(26)]
        self.stars = [(rng.random(), rng.random(), rng.uniform(0.8, 2.0), rng.random()) for _ in range(150)]

    def paint(self, p, w, floor_y, scale, camera, clock):
        """camera: height of the view above the ground in metres."""
        floor = camera / CELL
        low, high = sky_colors(floor)
        g = QLinearGradient(0, floor_y, 0, 0)
        g.setColorAt(0, low)
        g.setColorAt(1, high)
        p.fillRect(QRectF(0, 0, w, floor_y + 200), g)
        p.setPen(Qt.NoPen)
        self._stars(p, w, floor_y, floor, clock)
        self._city(p, w, floor_y, scale, camera)
        for x, y, size, speed in self.clouds:
            sy = floor_y - (y - camera * 0.8) * scale
            if -80 < sy < floor_y + 140:
                self._cloud(p, ((x + clock * speed) % 1.2 - 0.1) * w, sy, size * scale * 0.09)

    def _stars(self, p, w, h, floor, clock):
        shine = min(max((floor - 26) / 16, 0.0), 1.0)
        if not shine:
            return
        for x, y, r, phase in self.stars:
            p.setBrush(QColor(255, 255, 255, int(shine * (150 + 90 * math.sin(clock * 1.5 + phase * 6.3)))))
            p.drawEllipse(QPointF(x * w, y * (h + 60)), r, r)
        # A planet comes into view high up.
        y = h * (0.62 - 0.4 * min(max((floor - 38) / 30, 0.0), 1.0))
        p.setBrush(QColor(226, 160, 106, int(255 * min(max((floor - 38) / 8, 0.0), 1.0))))
        p.drawEllipse(QPointF(w * 0.24, y), 34, 34)

    def _city(self, p, w, floor_y, scale, camera):
        for layer, x, width, height, lit in self.houses:
            depth = 0.45 if layer == 0 else 0.7         # far houses move less
            base = floor_y + camera * depth * scale
            top = base - height * scale
            if top > floor_y + 80:
                continue
            r = QRectF(x * w, top, width * w, height * scale + 80)
            p.setBrush(QColor("#2b4a69") if layer == 0 else QColor("#213a55"))
            p.drawRect(r)
            p.setBrush(QColor(255, 226, 150, 120))
            step = 17
            for i in range(int(r.width() // step)):
                for j in range(int(height * scale // step)):
                    if (i * 7 + j * 13 + int(lit * 50)) % 5 == 0:
                        p.drawRect(QRectF(r.left() + 6 + i * step, top + 8 + j * step, 5, 7))

    @staticmethod
    def _cloud(p, x, y, r):
        p.setBrush(QColor(235, 243, 250, 70))
        for dx, dy, k in ((-1.5, 0.25, 0.8), (-0.5, -0.2, 1.1), (0.6, -0.05, 1.0), (1.6, 0.3, 0.7)):
            p.drawEllipse(QPointF(x + dx * r, y + dy * r), k * r * 1.2, k * r * 0.8)
