// Picture puzzle: copy the picture with the given bricks. It is judged once the last brick is placed.
import { CELL, FALL_SPEED, Robot, rate } from "./robot.js";

export const COLUMNS = 5, ZONES = { supply: 0.30, build: 1.05 }, MAX_ROWS = 7;
export const COLORS = { R: "#ff3b30", O: "#ff9500", Y: "#ffd60a", G: "#30c759", B: "#0a84ff", W: "#d5dae3" };
// One brick is "colour width column row"; row 0 is the ground. Add your own levels here.
export const LEVELS = [
  ["Tower", "R2 1 0, Y2 1 1, B2 1 2"],
  ["Stairs", "G2 0 0, G1 2 0, Y2 0 1, R1 0 2"],
  ["Gate", "B1 0 0, B1 3 0, B1 0 1, B1 3 1, R2 0 2, R2 2 2, Y2 1 3"],
  ["House", "O1 0 0, W2 1 0, O1 3 0, O2 0 1, O2 2 1, R2 0 2, R2 2 2, R2 1 3"],
  ["Robot", "W1 0 0, W1 3 0, B2 0 1, B2 2 1, Y1 0 2, B2 1 2, Y1 3 2, G2 1 3, R1 1 4"],
];
export const parse = text => text.split(",").map(part => {
  const [kind, col, row] = part.trim().split(" ");
  return { color: kind[0], width: +kind[1], col: +col, row: +row };
});
const overlaps = (b, zone, col, width) => b.zone === zone && b.col < col + width && col < b.col + b.width;
const key = (b, shift = 0) => `${b.color}${b.width} ${b.col + shift} ${b.row}`;
export const home = b => [ZONES[b.zone] + (b.col + b.width / 2) * CELL, (b.row + 0.5) * CELL];

export class PuzzleGame extends Robot {
  constructor(level = 0, random = Math.random) {
    super();
    this.level = level; this.name = LEVELS[level][0]; this.goal = parse(LEVELS[level][1]);
    this.moves = 0; this.time = 0; this.started = false; this.history = []; this.shift = 0;
    // Stack the bricks so that the ones needed first lie on top.
    for (const row of [...new Set(this.goal.map(g => g.row))].sort((a, b) => b - a)) {
      const group = this.goal.filter(g => g.row === row).map(g => [random(), g]).sort((a, b) => a[0] - b[0]);
      for (const [, g] of group) {
        const b = { color: g.color, width: g.width, zone: "supply", col: 0, row: 0, points: 0 };
        let best = Infinity;
        for (let c = 0; c <= COLUMNS - b.width; c++) {
          const h = this.height("supply", c, b.width);
          if (h < best) { best = h; b.col = c; }
        }
        b.row = best;
        [b.x, b.y] = home(b);
        this.blocks.push(b);
      }
    }
  }
  height(zone, col, width) {
    return Math.max(0, ...this.blocks.filter(b => b !== this.held && overlaps(b, zone, col, width)).map(b => b.row + 1));
  }
  isFree(b) { return !this.blocks.some(o => o !== b && o.row > b.row && overlaps(o, b.zone, b.col, b.width)); }
  reachable() {
    const [x, y] = this.tip;
    return this.blocks.filter(b => this.isFree(b) && Math.abs(b.x - x) <= b.width * CELL / 2 + 0.03 && Math.abs(b.y - y) <= 0.11)
      .sort((a, b) => Math.hypot(a.x - x, a.y - y) - Math.hypot(b.x - x, b.y - y))[0] || null;
  }
  /** Where the held brick would land: it snaps to the nearest column. */
  landing() {
    const b = this.held;
    let best = null, gap = Infinity;
    for (const zone in ZONES) for (let col = 0; col <= COLUMNS - b.width; col++) {
      const row = this.height(zone, col, b.width), d = Math.abs(ZONES[zone] + (col + b.width / 2) * CELL - b.x);
      if (row < MAX_ROWS && d < gap) { gap = d; best = { zone, col, row }; }
    }
    return best;
  }
  grab() { if (!this.done) { this.held = this.reachable(); this.started ||= !!this.held; } }
  release() {
    const b = this.held, to = this.landing(), from = { zone: b.zone, col: b.col, row: b.row };
    this.held = null;
    if (to.zone === from.zone && to.col === from.col && to.row === from.row) return;
    this.history.push([b, from, b.points]);
    this.moves++;
    Object.assign(b, to, { points: 0 });
    if (b.zone === "build") {
      const [x, y] = home(b);
      let word;
      [word, b.points, this.streak] = rate(b.x - x, this.streak);
      this.praise = { word, points: b.points, x, y };
    }
    this.shift = this.match()[1];
  }
  undo() {
    if (!this.history.length || this.held || this.done) return;
    const [b, slot, points] = this.history.pop();
    Object.assign(b, slot, { points });
    this.streak = 0;
    this.shift = this.match()[1];
    [b.x, b.y] = home(b);
  }
  moveBlocks(dt) {
    if (this.started && !this.done) this.time += dt;
    for (const b of this.blocks) {
      if (b === this.held) { b.x = this.tip[0]; b.y = Math.max(this.tip[1], CELL / 2); continue; }
      const [x, y] = home(b);
      b.x += (x - b.x) * Math.min(1, 15 * dt);
      b.y = Math.max(b.y - FALL_SPEED * dt, y);
    }
  }
  /** [bricks in the right place, sideways shift]. The picture may stand anywhere on the plate. */
  match() {
    const built = new Set(this.blocks.filter(b => b.zone === "build" && b !== this.held).map(b => key(b)));
    const span = Math.max(...this.goal.map(g => g.col + g.width));
    let best = [-1, 0];
    for (let s = 0; s <= COLUMNS - span; s++) {
      const n = this.goal.filter(g => built.has(key(g, s))).length;
      if (n > best[0] || (n === best[0] && s === this.shift)) best = [n, s];
    }
    return best;
  }
  get used() { return this.blocks.filter(b => b.zone === "build" && b !== this.held).length; }
  get score() { return this.blocks.reduce((n, b) => n + b.points, 0); }
  get done() { return !this.held && this.match()[0] === this.goal.length; }
  get failed() { return !this.held && this.used === this.blocks.length && !this.done; }
  wrongBricks() {
    const fits = new Set(this.goal.map(g => key(g, this.shift)));
    return this.blocks.filter(b => b.zone === "build" && b !== this.held && !fits.has(key(b)));
  }
}
