// Tower drop: floor on floor. Lined up exactly gives the most points, and a crooked tower falls over.
import { CELL, FALL_SPEED, Robot, rate } from "./robot.js";

export const BASE_X = 1.38, SUPPLY_X = 0.55, WIDTH = 0.30, MIN_WIDTH = 0.18, LIVES = 3, METRES = 3;
const SHRINK_EVERY = 5, SHRINK = 0.9, VISIBLE = 4, SET_AFTER = 12, COLLAPSE = 2.2;
const WIND_FROM = 8, WIND_STEP = 0.003, WIND_MAX = 0.05;
export const GOALS = [[8, "Above the rooftops"], [16, "In the clouds"], [28, "Above the clouds"], [42, "Edge of space"]];
const GOAL_EVERY = 14, GOAL_BONUS = 250, PALETTE = "RYBGO";
const clamp = (v, lo, hi) => Math.min(Math.max(v, lo), hi);

export class TowerGame extends Robot {
  constructor(random = Math.random) {
    super();
    this.random = random;
    this.stack = []; this.lives = LIVES; this.score = 0; this.bestStreak = 0;
    this.sink = 0;            // how far camera and arm have climbed
    this.view = 0;            // camera moving back down during a collapse
    this.baseX = BASE_X; this.clock = 0; this.sway = 0; this.goals = 0; this.news = null;
    this.falling = null; this.hit = "miss"; this.collapsed = null; this.count = 0; this.height = 0;
    this.deal();
  }
  deal() {
    const width = Math.max(WIDTH * SHRINK ** Math.floor(this.stack.length / SHRINK_EVERY), MIN_WIDTH);
    this.blocks = [{ x: SUPPLY_X, y: CELL / 2, width, color: PALETTE[this.count++ % PALETTE.length], angle: 0 }];
  }
  get top() { return this.stack[this.stack.length - 1]; }
  get fallTime() { return COLLAPSE + Math.min(2, this.sink * 0.4); }
  get done() { return this.lives === 0 || (this.collapsed || 0) > this.fallTime; }
  get nextGoal() {
    return GOALS[this.goals] || [GOALS[3][0] + (this.goals - 3) * GOAL_EVERY, "Deeper into space"];
  }
  /** [stability 1..0, direction]. At every joint, the weight above must stay over the contact area. */
  get lean() {
    let worst = 1, side = 0, weight = 0, moment = 0;
    for (let i = this.stack.length - 1; i > Math.max(-1, this.stack.length - 1 - SET_AFTER); i--) {
      const s = this.stack[i], [x, half] = i ? [this.stack[i - 1].x, this.stack[i - 1].width / 2] : [this.baseX, WIDTH / 2];
      weight += s.width; moment += s.width * s.x;
      const left = Math.max(x - half, s.x - s.width / 2), right = Math.min(x + half, s.x + s.width / 2);
      const off = moment / weight - (left + right) / 2, stable = 1 - Math.abs(off) / Math.max((right - left) / 2, 1e-6);
      if (stable < worst) { worst = stable; side = off > 0 ? 1 : -1; }
    }
    return [Math.max(worst, 0), side];
  }
  get topX() { return (this.stack.length ? this.top.x : this.baseX) + this.sway; }
  get landingY() { return (this.stack.length + 0.5) * CELL - this.sink; }
  /** The tower bends: nothing at the bottom of the view, everything at the top. */
  swayAt(y) { return this.sway * clamp(y / this.landingY, 0, 1) ** 1.5; }
  reachable() {
    const [x, y] = this.tip;
    return this.blocks.find(b => Math.abs(b.x - x) <= b.width / 2 + 0.03 && Math.abs(b.y - y) <= 0.11) || null;
  }
  grab() { if (!this.done && this.collapsed === null) this.held = this.reachable(); }
  release() {
    const b = this.held;
    this.held = null;
    if (b.x < (SUPPLY_X + BASE_X) / 2) { b.x = SUPPLY_X; b.y = CELL / 2; return; }     // not over the tower: put it back
    this.blocks = [];
    this.falling = b;
    const below = this.stack.length ? this.top.width : WIDTH, off = Math.abs(b.x - this.topX);
    // Its middle must be above the floor below. If it only catches the edge, it takes the tower with it.
    this.hit = off < below / 2 ? "land" : this.stack.length && off < (below + b.width) / 2 ? "knock" : "miss";
  }
  moveBlocks(dt) {
    if (this.held) {
      const [x, y] = this.tip, over = Math.abs(x - this.topX) < this.held.width;
      this.held.x = x;
      this.held.y = Math.max(y, over ? this.landingY : CELL / 2);
    }
    if (this.collapsed !== null) { this.fallApart(dt); return; }
    this.sink = Math.min(Math.max(0, this.stack.length - VISIBLE) * CELL, this.sink + 0.5 * dt);
    this.clock += dt;
    const wind = Math.min(Math.max(this.stack.length - WIND_FROM, 0) * WIND_STEP, WIND_MAX);
    const shaky = this.stack.length ? Math.max(0, 0.5 - this.lean[0]) * 0.05 : 0;
    this.sway = wind * Math.sin(this.clock * 1.4) + shaky * Math.sin(this.clock * 7);
    if (!this.held && !this.falling && this.stack.length) {      // bring a wandering tower back into reach
      const step = clamp(BASE_X - this.top.x, -0.15 * dt, 0.15 * dt);
      this.baseX += step;
      for (const s of this.stack) s.x += step;
    }
    this.stack.forEach((s, i) => { s.y = (i + 0.5) * CELL - this.sink; });
    if (!this.falling) return;
    this.falling.y -= FALL_SPEED * dt;
    if (this.hit !== "miss" && this.falling.y <= this.landingY) this.hit === "land" ? this.settle() : this.knock();
    else if (this.falling.y < -3 * CELL) this.miss();
  }
  settle() {
    const b = this.falling;
    this.falling = null;
    let word, points;
    [word, points, this.streak] = rate(b.x - this.topX, this.streak);
    if (word === "Perfect!") b.x = this.topX;
    b.x -= this.sway;                       // stored as if the air were still
    this.bestStreak = Math.max(this.bestStreak, this.streak);
    this.score += points;
    b.y = this.landingY;
    this.stack.push(b);
    this.praise = { word, points, x: b.x, y: b.y };
    const [stable, side] = this.lean;
    if (stable <= 0) { this.collapse(side); return; }
    const [floor, name] = this.nextGoal;
    if (this.stack.length >= floor) {
      const extra = this.lives < LIVES, bonus = GOAL_BONUS * ++this.goals;
      this.score += bonus;
      this.lives += extra ? 1 : 0;
      this.news = { name, bonus, extra };
    }
    this.deal();
  }
  knock() {
    const b = this.falling, side = b.x > this.topX ? 1 : -1;
    this.falling = null;
    this.stack.push(b);
    this.collapse(side);
  }
  /** The higher a floor is, the further it is thrown. */
  collapse(side) {
    const spread = (lo, hi) => lo + this.random() * (hi - lo);
    this.collapsed = 0; this.streak = 0; this.blocks = [];
    this.height = this.stack.length - 1;    // the floor that brought it down does not count
    for (const s of this.stack) {
      s.x += this.swayAt(s.y);
      s.vx = side * (0.15 + 0.9 * Math.min(s.y + this.sink, 0.9)) * spread(0.7, 1.3);
      s.vy = spread(0, 0.5);
      s.spin = -side * spread(60, 240);
    }
    this.praise = { word: "It fell!", points: 0, x: this.topX, y: this.top.y };
  }
  fallApart(dt) {
    this.collapsed += dt;
    let top = -Infinity;
    for (const s of this.stack) {
      s.vy -= 4 * dt;
      s.x += s.vx * dt; s.y += s.vy * dt; s.angle += s.spin * dt;
      const a = s.angle * Math.PI / 180;
      const ground = Math.abs(Math.sin(a)) * s.width / 2 + Math.abs(Math.cos(a)) * CELL / 2 - this.sink;
      if (s.y < ground) {
        s.y = ground;
        s.vy = Math.abs(s.vy) > 0.4 ? Math.abs(s.vy) * 0.3 : 0;
        s.vx *= 0.8;
        s.spin = (Math.round(s.angle / 90) * 90 - s.angle) * 8;     // come to rest on a side
      }
      top = Math.max(top, s.y);
    }
    this.view = Math.min(this.view, Math.max(top - 4 * CELL, -this.sink));   // the camera follows the floors down
  }
  miss() {
    const b = this.falling;
    this.falling = null;
    this.lives--; this.streak = 0;
    this.praise = { word: "Missed", points: 0, x: b.x, y: CELL };
    this.height = this.stack.length;
    if (!this.done) this.deal();
  }
}
