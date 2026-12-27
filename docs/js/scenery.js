// The world behind the tower: city, clouds, sky and stars, depending only on the camera height.
import { CELL } from "./robot.js";

const SKY = [[0, [61, 108, 147], [42, 82, 124]], [12, [52, 105, 154], [31, 74, 125]], [24, [42, 85, 144], [21, 48, 95]],
  [36, [26, 50, 99], [12, 22, 54]], [48, [10, 16, 41], [5, 7, 15]]];
const clamp = (v, lo = 0, hi = 1) => Math.min(Math.max(v, lo), hi);
const rgb = c => `rgb(${c.map(Math.round)})`;

function seeded(n) {
  return () => { n = (n * 1664525 + 1013904223) >>> 0; return n / 4294967296; };
}
function sky(floor) {
  const i = SKY.findIndex(s => s[0] > floor);
  if (i < 0) return SKY[SKY.length - 1].slice(1);
  const [f0, a0, b0] = SKY[i - 1], [f1, a1, b1] = SKY[i], k = (floor - f0) / (f1 - f0);
  return [a0.map((v, j) => v + (a1[j] - v) * k), b0.map((v, j) => v + (b1[j] - v) * k)];
}

export class Scenery {
  constructor() {
    const r = seeded(5), u = (a, b) => a + r() * (b - a);
    this.houses = [];
    for (const layer of [0, 1]) for (let x = -0.02; x < 1.02;) {
      const w = u(0.045, 0.09);
      this.houses.push({ layer, x, w, h: u(0.35, 0.8) + (layer ? 0 : 0.3), lit: Math.floor(r() * 50) });
      x += w * u(0.9, 1.15);
    }
    this.clouds = Array.from({ length: 26 }, () => ({ x: r(), y: u(9, 34) * CELL, size: u(0.7, 1.5), speed: u(0.004, 0.012) }));
    this.stars = Array.from({ length: 150 }, () => ({ x: r(), y: r(), r: u(0.8, 2), phase: r() * 6.3 }));
  }
  paint(c, w, floorY, scale, camera, clock) {
    const floor = Math.max(0, camera / CELL), [low, high] = sky(floor), g = c.createLinearGradient(0, floorY, 0, 0);
    g.addColorStop(0, rgb(low)); g.addColorStop(1, rgb(high));
    c.fillStyle = g;
    c.fillRect(0, 0, w, floorY + 200);
    const shine = clamp((floor - 26) / 16);
    if (shine) {
      for (const s of this.stars) {
        c.fillStyle = `rgba(255,255,255,${shine * (0.6 + 0.35 * Math.sin(clock * 1.5 + s.phase))})`;
        c.beginPath(); c.arc(s.x * w, s.y * (floorY + 60), s.r, 0, 7); c.fill();
      }
      c.fillStyle = `rgba(226,160,106,${clamp((floor - 38) / 8)})`;
      c.beginPath(); c.arc(w * 0.24, floorY * (0.62 - 0.4 * clamp((floor - 38) / 30)), 34, 0, 7); c.fill();
    }
    for (const h of this.houses) {
      const base = floorY + camera * (h.layer ? 0.7 : 0.45) * scale, top = base - h.h * scale;
      if (top > floorY + 80) continue;
      c.fillStyle = h.layer ? "#213a55" : "#2b4a69";
      c.fillRect(h.x * w, top, h.w * w, h.h * scale + 80);
      c.fillStyle = "rgba(255,226,150,.47)";
      for (let i = 0; i < Math.floor(h.w * w / 17); i++) for (let j = 0; j < Math.floor(h.h * scale / 17); j++)
        if ((i * 7 + j * 13 + h.lit) % 5 === 0) c.fillRect(h.x * w + 6 + i * 17, top + 8 + j * 17, 5, 7);
    }
    c.fillStyle = "rgba(235,243,250,.27)";
    for (const k of this.clouds) {
      const y = floorY - (k.y - camera * 0.8) * scale, x = ((k.x + clock * k.speed) % 1.2 - 0.1) * w, r = k.size * scale * 0.09;
      if (y < -80 || y > floorY + 140) continue;
      for (const [dx, dy, s] of [[-1.5, 0.25, 0.8], [-0.5, -0.2, 1.1], [0.6, -0.05, 1], [1.6, 0.3, 0.7]]) {
        c.beginPath(); c.ellipse(x + dx * r, y + dy * r, s * r * 1.2, s * r * 0.8, 0, 0, 7); c.fill();
      }
    }
  }
}
