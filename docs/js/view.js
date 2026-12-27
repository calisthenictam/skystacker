// Draws everything on the canvas. Measures are in "layout pixels"; small screens are scaled down as a whole.
import { CELL, PERFECT, SHOULDER, X_RANGE, Y_RANGE, forward } from "./robot.js";
import { COLORS, COLUMNS, LEVELS, ZONES, parse } from "./puzzle.js";
import { LIVES, METRES, SUPPLY_X, WIDTH } from "./tower.js";
import { ACTIVE_AREA } from "./gestures.js";
import { Scenery } from "./scenery.js";

const GREEN = "#30c759", RED = "#ff3b30", YELLOW = "#ffd60a", WHITE = "#fff", LINE = "#5a606b", PANEL = "rgba(20,22,26,.92)";
const BONES = [[0,1],[1,2],[2,3],[3,4],[0,5],[5,6],[6,7],[7,8],[5,9],[9,10],[10,11],[11,12],[9,13],[13,14],[14,15],[15,16],[13,17],[17,18],[18,19],[19,20],[0,17]];
const clamp = (v, lo, hi) => Math.min(Math.max(v, lo), hi);

export class View {
  constructor(canvas) {
    this.canvas = canvas;
    this.c = canvas.getContext("2d");
    this.scenery = new Scenery();
    this.seen = {};
    this.resize();
  }
  resize() {
    const dpr = Math.min(devicePixelRatio || 1, 2), w = innerWidth, h = innerHeight;
    this.zoom = clamp(Math.min(w / 1100, h / 640), 0.3, 1.5);
    this.canvas.width = w * dpr; this.canvas.height = h * dpr;
    this.w = w / this.zoom; this.h = h / this.zoom;
    this.c.setTransform(dpr * this.zoom, 0, 0, dpr * this.zoom, 0, 0);
  }
  // ---------- layout ----------
  get scale() { return Math.min(this.w / 2.2, (this.h - 150) / 1.45); }
  get left() { return this.w / this.scale / 2 - 0.82; }
  get floor() { return this.h - 60; }
  pt(x, y) { return [(x + this.left) * this.scale, this.floor - y * this.scale]; }
  /** Screen position -> 0..1 across the play area, for mouse and touch. */
  toPlay(px, py) {
    const x = px / this.zoom / this.scale - this.left, y = (this.floor - py / this.zoom) / this.scale;
    return [clamp((x - X_RANGE[0]) / (X_RANGE[1] - X_RANGE[0]), 0, 1), clamp((Y_RANGE[1] - y) / (Y_RANGE[1] - Y_RANGE[0]), 0, 1)];
  }
  slot(zone, col, row, width) {
    const [x, y] = this.pt(ZONES[zone] + col * CELL, (row + 1) * CELL), s = CELL * this.scale;
    return [x, y, width * s, s];
  }
  cards() {
    const w = 340, h = 250, y = Math.max(this.h - h - 24, 360);
    return { tower: [this.w / 2 - w - 20, y, w, h], puzzle: [this.w / 2 + 20, y, w, h] };
  }
  cardAt([x, y]) {
    return Object.entries(this.cards()).find(([, r]) => x >= r[0] && x <= r[0] + r[2] && y >= r[1] && y <= r[1] + r[3])?.[0];
  }
  // ---------- small helpers ----------
  text(s, x, y, size = 16, { bold = false, align = "center", color = WHITE } = {}) {
    const c = this.c;
    c.font = `${bold ? 700 : 400} ${size}px system-ui, "Segoe UI", Roboto, sans-serif`;
    c.textAlign = align; c.textBaseline = "middle"; c.fillStyle = color;
    c.fillText(s, x, y);
  }
  wrap(s, x, y, width, size, opt) {
    this.c.font = `${opt?.bold ? 700 : 400} ${size}px system-ui, "Segoe UI", Roboto, sans-serif`;
    const lines = [""];
    for (const word of s.split(" ")) {
      const longer = (lines[lines.length - 1] + " " + word).trim();
      if (this.c.measureText(longer).width > width) lines.push(word); else lines[lines.length - 1] = longer;
    }
    lines.forEach((l, i) => this.text(l, x, y + (i - (lines.length - 1) / 2) * size * 1.3, size, opt));
    return lines.length;
  }
  box([x, y, w, h], fill, stroke, width = 1, dash = [], radius = 8) {
    const c = this.c;
    c.beginPath(); c.roundRect(x, y, w, h, radius);
    if (fill) { c.fillStyle = fill; c.fill(); }
    if (stroke) { c.strokeStyle = stroke; c.lineWidth = width; c.setLineDash(dash); c.stroke(); c.setLineDash([]); }
  }
  line(points, color, width, dash = []) {
    const c = this.c;
    c.beginPath();
    points.forEach((p, i) => c[i ? "lineTo" : "moveTo"](...p));
    c.strokeStyle = color; c.lineWidth = width; c.lineCap = c.lineJoin = "round"; c.setLineDash(dash); c.stroke(); c.setLineDash([]);
  }
  ring(p, r, color, width, fill, dash = []) {
    const c = this.c;
    c.beginPath(); c.arc(...p, r, 0, 7);
    if (fill) { c.fillStyle = fill; c.fill(); }
    c.strokeStyle = color; c.lineWidth = width; c.setLineDash(dash); c.stroke(); c.setLineDash([]);
  }
  brick([x, y, w, h], color, outline) {
    this.box([x + 1.5, y + 1.5, w - 3, h - 3], COLORS[color], outline, 3, [], 4);
    this.c.fillStyle = "rgba(255,255,255,.24)";
    this.c.fillRect(x + 5.5, y + 5.5, w - 11, Math.max(2, h * 0.12));
  }
  /** Seconds since `value` last changed, to fade messages. */
  age(name, value, now) {
    if (this.seen[name]?.value !== value) this.seen[name] = { value, since: now };
    return now - this.seen[name].since;
  }
  // ---------- the whole picture ----------
  paint(app, now) {
    const c = this.c, g = app.game;
    c.fillStyle = "#24272d";
    c.fillRect(0, 0, this.w, this.h);
    if (app.mode === "menu") { this.menu(app); return; }
    if (app.mode === "tower") {
      this.scenery.paint(c, this.w, this.floor, this.scale, g.sink + g.view, g.clock + (g.collapsed || 0));
      c.save();
      c.translate(0, g.view * this.scale);        // the camera goes down with a falling tower
      this.tower(g); this.arm(g); this.praise(g, now);
      c.restore();
      c.fillStyle = "rgba(20,22,26,.75)";
      c.fillRect(0, this.h - 38, this.w, 38); c.fillRect(0, 0, this.w, 46);
      this.box([this.w - 206, 54, 198, 144], "rgba(20,22,26,.75)");
      this.news(g, now);
    } else {
      c.fillStyle = "#343941"; c.fillRect(0, this.floor, this.w, 60);
      this.plate(app, g); this.bricks(g); this.arm(g); this.goal(g); this.praise(g, now);
      if (g.failed) this.failed(g);
    }
    this.status(app, g);
  }
  arm(g) {
    const [elbow, tip] = forward(...g.q).map(p => this.pt(...p)), shoulder = this.pt(...SHOULDER), s = this.scale;
    const [fx, fy] = this.pt(0, 0), top = tip[1] - 0.1 * s, gap = (g.closed ? 0.075 : 0.12) * s, color = g.closed ? GREEN : "#ff9500";
    this.c.fillStyle = LINE; this.c.fillRect(fx - 23, shoulder[1], 46, fy - shoulder[1]);
    this.line([shoulder, elbow], "#e8eaee", 24);
    this.line([elbow, [tip[0], top]], "#e8eaee", 17);
    this.ring(shoulder, 15, "#ff9500", 6, "#24272d");
    this.ring(elbow, 11, "#ff9500", 6, "#24272d");
    this.line([[tip[0] - gap, tip[1]], [tip[0] - gap, top], [tip[0] + gap, top], [tip[0] + gap, tip[1]]], color, 6);
    this.ring(this.pt(...g.target), 16, "rgba(255,255,255,.6)", 2, null, [5, 4]);
  }
  // ---------- menu ----------
  menu(app) {
    const cards = this.cards(), top = cards.tower[1];
    this.text("SkyStacker", this.w / 2, top - 74, 34, { bold: true });
    this.wrap(app.useMouse ? "Click or tap a game" : "Hold up one finger or two fingers to start. You can also point the circle at a game and pinch",
      this.w / 2, top - 32, this.w - 40, 17);
    const info = { tower: ["1 finger: Tower drop", ["Build a tower floor by floor. Exactly in", "line gives the most points. A crooked", "tower falls!"], "R2 1 0, Y2 1 1, B2 1 2"],
      puzzle: ["2 fingers: Picture puzzle", ["Copy the brick picture with the", "given bricks. Straight drops give", "more points."], "O1 0 0, W2 1 0, O1 3 0, O2 0 1, O2 2 1, R2 1 2"] };
    for (const [name, r] of Object.entries(cards)) {
      const on = this.cardAt(app.spot) === name, [title, lines, art] = info[name];
      this.box(r, on ? "#4a5160" : "#343941", on ? WHITE : LINE, on ? 3 : 1);
      for (const b of parse(art)) this.brick([r[0] + 106 + b.col * 32, r[1] + 114 - (b.row + 1) * 32, b.width * 32, 32], b.color);
      this.text(app.useMouse ? title.split(": ")[1] : title, r[0] + 170, r[1] + 142, 22, { bold: true });
      lines.forEach((l, i) => this.text(l, r[0] + 170, r[1] + 178 + i * 20, 15));
    }
    if (app.useMouse) return;
    this.camera(app, [this.w / 2 - 160, 12, 320, 240]);
    this.ring(app.spot, 14, "rgba(0,0,0,.67)", 5); this.ring(app.spot, 14, WHITE, 2.5);
  }
  // ---------- tower ----------
  slab(b, outline) {
    const c = this.c, s = this.scale, w = b.width * s, h = CELL * s;
    c.save();
    c.translate(...this.pt(b.x, b.y));
    c.rotate(-b.angle * Math.PI / 180);
    this.brick([-w / 2, -h / 2, w, h], b.color, outline);
    const size = h * 0.36, gap = (w - 3 * size) / 4;
    c.fillStyle = "#fff3c4"; c.strokeStyle = "rgba(0,0,0,.35)"; c.lineWidth = 1.5; c.lineCap = "butt";
    for (let i = 0; i < 3; i++) {
      const x = -w / 2 + gap + i * (size + gap), y = -size * 0.35;
      c.beginPath(); c.rect(x, y, size, size); c.fill(); c.moveTo(x + size / 2, y); c.lineTo(x + size / 2, y + size); c.stroke();
    }
    c.restore();
  }
  tower(g) {
    const c = this.c, s = this.scale, ground = this.pt(0, -g.sink)[1], [fx, fy] = this.pt(0, 0);
    if (g.falling && g.hit === "miss") this.slab(g.falling);        // behind the ground, so it drops out of sight
    c.fillStyle = "#343941"; c.fillRect(0, ground, this.w, 2000);
    this.line([-1, 1].map(k => [this.pt(g.baseX + k * WIDTH / 2, 0)[0], ground + 3]), GREEN, 6);
    if (g.sink > 0) {       // the mast grows with the tower, and the next floor waits on a lift
      for (const side of [-18, 18]) this.line([[fx + side, fy], [fx + side, ground]], LINE, 5);
      const step = CELL * s, bottom = this.h - g.view * s + step;
      for (let y = ground; y > fy; y -= step) if (y < bottom) this.line([[fx - 18, y], [fx + 18, Math.max(y - step, fy)]], LINE, 3);
      this.line([[fx, fy + 4], [this.pt(SUPPLY_X + 0.2, 0)[0], fy + 4]], LINE, 6);
    }
    for (const b of g.stack) {
      const y = this.pt(0, b.y)[1] + g.view * s;
      if (y < -80 || y > this.h + 80) continue;
      c.save();
      if (g.collapsed === null) c.translate(g.swayAt(b.y) * s, 0);
      this.slab(b);
      c.restore();
    }
    if (g.falling && g.hit !== "miss") this.slab(g.falling);
    const ready = g.held || g.done ? null : g.reachable();
    for (const b of g.blocks) if (b !== g.held) this.slab(b, b === ready ? WHITE : null);
    if (!g.held) return;
    const [x, y] = this.pt(g.topX, g.landingY), w = g.held.width * s, h = CELL * s;
    const color = Math.abs(g.held.x - g.topX) <= PERFECT ? GREEN : WHITE;
    this.box([x - w / 2, y - h / 2, w, h], "rgba(255,255,255,.08)", color, 2, [6, 4], 2);
    this.line([this.pt(g.held.x, g.held.y), this.pt(g.held.x, g.landingY)], color, 2, [6, 4]);
    this.slab(g.held, color);
  }
  news(g, now) {
    const age = this.age("news", g.news, now);
    if (!g.news || age > 3 || g.collapsed !== null) return;
    this.c.save();
    this.c.globalAlpha = clamp(Math.min((3 - age) * 2, age * 5 + 0.2), 0, 1);
    this.box([this.w / 2 - 210, 58, 420, 92], PANEL, YELLOW, 2);
    this.text(g.news.name, this.w / 2, 90, 26, { bold: true });
    this.text(`+${g.news.bonus} points${g.news.extra ? " and one life back" : ""}`, this.w / 2, 124, 17);
    this.c.restore();
  }
  praise(g, now) {
    const age = this.age("praise", g.praise, now), p = g.praise;
    if (!p || age > 1.3) return;
    const [x, y] = this.pt(p.x, p.y), best = p.word === "Perfect!";
    this.c.save();
    this.c.globalAlpha = clamp((1.3 - age) * 2, 0, 1);
    this.text(p.points ? `${p.word} +${p.points}` : p.word, x + this.scale * 0.24, y - 20 - 45 * age, best ? 26 : 20,
      { bold: true, align: "left", color: best ? YELLOW : p.points ? WHITE : "#ff6b61" });
    this.c.restore();
  }
  // ---------- puzzle ----------
  plate(app, g) {
    const [x, y, s] = this.slot("build", 0, 0, 1);
    for (let i = 0; i <= COLUMNS; i++) this.line([[x + i * s, y + s], [x + i * s, y - 4 * s]], "rgba(255,255,255,.09)", 1);
    this.line([[x, y + s + 3], [x + COLUMNS * s, y + s + 3]], GREEN, 6);
    this.text("Your bricks", this.slot("supply", 0, 0, 1)[0] + COLUMNS * s / 2, this.floor + 18, 15);
    this.text("Build here", x + COLUMNS * s / 2, this.floor + 18, 15);
    if (app.hint) for (const b of g.goal) {
      const r = this.slot("build", b.col + g.shift, b.row, b.width);
      this.box([r[0] + 4, r[1] + 4, r[2] - 8, r[3] - 8], null, COLORS[b.color], 2, [6, 4], 2);
    }
  }
  bricks(g) {
    const s = this.scale, ready = g.held || g.done ? null : g.reachable(), wrong = g.failed ? g.wrongBricks() : [];
    if (g.held) {
      const to = g.landing(), r = this.slot(to.zone, to.col, to.row, g.held.width);
      this.box([r[0] + 2, r[1] + 2, r[2] - 4, r[3] - 4], "rgba(255,255,255,.1)", WHITE, 2, [6, 4], 2);
    }
    for (const b of [...g.blocks.filter(b => b !== g.held), ...(g.held ? [g.held] : [])]) {
      const [x, y] = this.pt(b.x, b.y), w = b.width * CELL * s, h = CELL * s, bad = wrong.includes(b), k = h * 0.24;
      this.brick([x - w / 2, y - h / 2, w, h], b.color, b === g.held || b === ready ? WHITE : bad ? RED : null);
      if (bad) for (const [color, width] of [["#14161a", 9], [WHITE, 4]]) {
        this.line([[x - k, y - k], [x + k, y + k]], color, width); this.line([[x - k, y + k], [x + k, y - k]], color, width);
      }
    }
  }
  goal(g) {
    const [x, , s] = this.slot("build", 0, 0, 1), cx = x + COLUMNS * s / 2, k = 27;
    this.box([cx - 100, 52, 200, 192], "#1b1d22", LINE);
    this.text(`Build this: ${g.name}`, cx, 70, 15, { bold: true });
    const first = Math.min(...g.goal.map(b => b.col)), span = Math.max(...g.goal.map(b => b.col + b.width));
    for (const b of g.goal) this.brick([cx + (b.col - (first + span) / 2) * k, 232 - (b.row + 1) * k, b.width * k, k], b.color);
  }
  failed(g) {
    const n = g.wrongBricks().length, x = this.pt(0.62, 0)[0], y = this.h * 0.52;
    this.box([3, 3, this.w - 6, this.h - 6], null, RED, 6, [], 0);
    this.box([x - 220, y - 62, 440, 124], PANEL, RED, 3);
    this.text("Wrong picture!", x, y - 28, 32, { bold: true, color: "#ff6b61" });
    this.text(`${n} brick${n === 1 ? " is" : "s are"} in the wrong place.`, x, y + 12, 16);
    this.text("Fist to undo   ·   3 fingers to start again", x, y + 36, 16);
  }
  // ---------- status ----------
  status(app, g) {
    const tower = app.mode === "tower";
    const tips = app.useMouse ? ["Hold to carry", "Let go to drop"] : ["Pinch to pick up", "Open to drop"];
    if (tower) tips.push("Line it up or the tower falls");
    if (!app.useMouse) tips.push(...(tower ? [] : ["Fist: undo", "2 fingers: hint"]), "3 fingers: restart", "Index + little finger: menu");
    this.text(tips.join("   ·   "), this.w / 2, 28, 16);
    const time = Math.floor(g.time || 0);
    this.text(tower
      ? `Height ${this.floors(g) * METRES} m     Floors ${this.floors(g)}     Lives ${g.lives} of ${LIVES}     Best ${app.best}     Next goal: ${g.nextGoal[1]} at ${g.nextGoal[0] * METRES} m`
      : `Level ${g.level + 1} of ${LEVELS.length}     Bricks ${g.used} of ${g.goal.length}     Moves ${g.moves}     Time ${Math.floor(time / 60)}:${String(time % 60).padStart(2, "0")}`,
      16, this.h - 19, 16, { align: "left" });
    if (!app.useMouse) this.camera(app, [16, 54, 224, 168]);
    const right = this.w - 16;
    this.text("Points", right, 68, 15, { align: "right" });
    this.text(String(g.score), right, 98, 40, { bold: true, align: "right" });
    if (g.streak > 1) this.text(`${g.streak} perfect in a row`, right, 132, 16, { bold: true, align: "right", color: YELLOW });
    if (tower && g.stack.length && g.collapsed === null) {
      const [stable] = g.lean;
      this.box([right - 160, 154, 160, 12], "#343941", null, 1, [], 4);
      this.box([right - 160, 154, Math.max(8, 160 * stable), 12], stable > 0.5 ? GREEN : stable > 0.25 ? YELLOW : RED, null, 1, [], 4);
      this.text(stable > 0.5 ? "Balance" : stable > 0.25 ? "Wobbling!" : "About to fall!", right, 182, 15, { align: "right" });
    }
    if (g.done) this.end(app, g, tower);
  }
  floors(g) { return g.collapsed === null ? g.stack.length : g.height; }
  end(app, g, tower) {
    const last = !tower && g.level + 1 === LEVELS.length, x = this.w / 2, y = this.h * 0.48;
    const title = tower ? (g.collapsed !== null ? "The tower fell!" : "Game over") : last ? "You built them all!" : `Correct! ${g.name} finished`;
    const result = tower ? `${g.score} points, ${g.height * METRES} m high, ${g.bestStreak} perfect in a row` : `${g.score} points, ${g.moves} moves, ${Math.floor(g.time)} seconds`;
    const next = tower ? "play again" : last ? "start again" : "the next level";
    this.box([x - 280, y - 70, 560, 140], PANEL, GREEN, 3);
    this.text(title, x, y - 36, 28, { bold: true });
    this.text(result, x, y + 8, 17);
    this.text(app.useMouse ? `Tap here to ${tower || last ? next : "open " + next}` : `Thumbs up for ${next === "the next level" ? next : "a new round"}   ·   Index + little finger for the menu`, x, y + 36, 17);
  }
  // ---------- camera picture ----------
  camera(app, [x, y, w, h]) {
    const c = this.c, v = app.tracker.video, hand = app.tracker.hand, action = app.progress > 0.1 && app.signs()[app.sign];
    const [text, color] = !app.present ? ["No hand seen. Hold one hand up", "#ff9500"]
      : [action ? `Hold: ${action[0]}` : app.pinching ? "Hand: pinching" : "Hand: open", GREEN];
    c.fillStyle = "#1b1d22"; c.fillRect(x, y, w, h);
    if (v.readyState >= 2) {
      c.save();
      c.translate(x + w, y); c.scale(-1, 1);
      c.drawImage(v, 0, 0, w, h);
      c.restore();
    }
    const [l, t, r, b] = ACTIVE_AREA;
    c.strokeStyle = "rgba(255,255,255,.45)"; c.lineWidth = 1; c.strokeRect(x + l * w, y + t * h, (r - l) * w, (b - t) * h);
    if (hand) {
      const p = hand.map(q => [x + q[0] * w, y + q[1] * h]);
      for (const [i, j] of BONES) this.line([p[i], p[j]], "#f0f0f0", 2);
      for (const i of [4, 8]) { c.beginPath(); c.arc(...p[i], 5, 0, 7); c.fillStyle = app.pinching ? GREEN : "#ffbe3c"; c.fill(); }
    }
    this.box([x, y, w, h], null, color, 4, [], 0);
    c.fillStyle = "rgba(20,22,26,.84)"; c.fillRect(x + 2, y + h - 30, w - 4, 28);
    this.text(text, x + w / 2, y + h - 15, 14, { bold: true });
    if (action) { c.fillStyle = GREEN; c.fillRect(x, y + h + 5, w * app.progress, 7); }
  }
}
