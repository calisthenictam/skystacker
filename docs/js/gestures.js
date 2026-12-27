// Turns 21 hand landmarks into a cursor, a pinch and held signs. Same rules as the desktop version.
export const ACTIVE_AREA = [0.18, 0.15, 0.82, 0.68];   // part of the camera picture that covers the play area
export const PINCH_DOWN = 0.25, PINCH_UP = 0.38, PINCH_FRAMES = 2;
export const HOLD = 0.55, LONG_HOLD = { three: 1.0, rock: 1.0 };
const HOLD_GRACE = 0.15, LOST_GRACE = 0.25, FIST_CANCEL = 0.35, HAND_SWITCH = 0.5;
const MIN_CUTOFF = 1.2, BETA = 6;

const WRIST = 0, THUMB = 4, INDEX_MCP = 5, INDEX = 8, MIDDLE_MCP = 9, PINKY_MCP = 17;
const FINGERS = [["index", 6, 8], ["middle", 10, 12], ["ring", 14, 16], ["pinky", 18, 20]];
const SIGNS = { "index": "one", "index middle": "peace", "index middle ring": "three", "index pinky": "rock" };

const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const clamp = (v, lo, hi) => Math.min(Math.max(v, lo), hi);

export function handSize(p) {
  return Math.max(dist(p[WRIST], p[MIDDLE_MCP]), 1.4 * dist(p[INDEX_MCP], p[PINKY_MCP]), 1e-6);
}
export const pinchRatio = p => dist(p[THUMB], p[INDEX]) / handSize(p);

/** 'one', 'peace', 'three', 'rock', 'thumb', 'fist' or null. Points are [x, y] with equal units. */
export function classifyPose(p) {
  const size = handSize(p), up = [], down = [];
  for (const [name, pip, tip] of FINGERS) {
    const reach = dist(p[tip], p[WRIST]) / Math.max(dist(p[pip], p[WRIST]), 1e-6);
    if (reach > 1.15) up.push(name); else if (reach < 1) down.push(name);
  }
  if (up.length + down.length === 4 && pinchRatio(p) > PINCH_UP && SIGNS[up.join(" ")]) return SIGNS[up.join(" ")];
  if (down.length === 4 && dist(p[INDEX], p[INDEX_MCP]) < 0.45 * size) {
    if (dist(p[THUMB], p[INDEX_MCP]) < 0.6 * size) return "fist";
    const highest = Math.min(...p.filter((_, i) => i !== 3 && i !== 4).map(q => q[1]));
    if (p[THUMB][1] < highest - 0.25 * size) return "thumb";
  }
  return null;
}

/** One Euro filter: steady when slow, quick when fast. */
class OneEuro {
  constructor() { this.x = null; this.dx = 0; }
  next(x, t) {
    if (this.x === null || t <= this.t) { this.x = x; this.t = t; return x; }
    const dt = t - this.t, alpha = c => { const r = 2 * Math.PI * c * dt; return r / (r + 1); };
    this.dx += alpha(1) * ((x - this.x) / dt - this.dx);
    this.x += alpha(MIN_CUTOFF + BETA * Math.abs(this.dx)) * (x - this.x);
    this.t = t;
    return this.x;
  }
}

/** Stays with one hand when two are visible. */
export class HandPicker {
  constructor() { this.spot = null; this.seen = 0; }
  pick(hands, t) {
    if (this.spot && t - this.seen > HAND_SWITCH) this.spot = null;
    if (!hands.length) return null;
    const cost = this.spot ? h => dist(h[MIDDLE_MCP], this.spot) : h => h[INDEX][1];
    const best = hands.reduce((a, b) => (cost(b) < cost(a) ? b : a));
    if (this.spot && cost(best) > 0.3) return null;
    this.spot = best[MIDDLE_MCP];
    this.seen = t;
    return best;
  }
}

export class GestureEngine {
  constructor() { this.pinching = false; this.reset(); }
  reset() {
    this.fx = new OneEuro(); this.fy = new OneEuro();
    this.close = 0; this.pose = null; this.since = this.poseSeen = 0; this.fired = false;
    this.lastSeen = null; this.pos = [0.5, 0.5];
  }
  /** hand: 21 [x, y] in 0..1 of the mirrored picture, or null. t in seconds. */
  update(hand, aspect, t) {
    if (!hand) {
      if (this.lastSeen !== null && t - this.lastSeen <= LOST_GRACE)
        return { present: true, pos: this.pos, pinching: this.pinching, event: null, pose: null, progress: 0, fired: null };
      const state = { present: false, pos: this.pos, pinching: false, event: this.pinching ? "up" : null, pose: null, progress: 0, fired: null };
      this.pinching = false;
      this.reset();
      return state;
    }
    this.lastSeen = t;
    const p = hand.map(([x, y]) => [x * aspect, y]);
    const [l, top, r, b] = ACTIVE_AREA;
    const x = (hand[THUMB][0] + hand[INDEX][0]) / 2, y = (hand[THUMB][1] + hand[INDEX][1]) / 2;
    this.pos = [this.fx.next(clamp((x - l) / (r - l), 0, 1), t), this.fy.next(clamp((y - top) / (b - top), 0, 1), t)];
    const pose = classifyPose(p), event = this.updatePinch(pinchRatio(p), pose, t);
    const [progress, fired] = this.updateHold(this.pinching ? null : pose, t);
    return { present: true, pos: this.pos, pinching: this.pinching, event, pose: this.pose, progress, fired };
  }
  updatePinch(ratio, pose, t) {
    if (this.pinching) {
      if (pose === "fist" && t - this.pinchStart < FIST_CANCEL) { this.pinching = false; return "cancel"; }
      if (ratio > PINCH_UP) { this.pinching = false; return "up"; }
      return null;
    }
    this.close = ratio < PINCH_DOWN && pose !== "fist" ? this.close + 1 : 0;
    if (this.close >= PINCH_FRAMES) { this.close = 0; this.pinching = true; this.pinchStart = t; return "down"; }
    return null;
  }
  updateHold(pose, t) {
    if (pose && pose === this.pose) this.poseSeen = t;
    else if (!this.pose || t - this.poseSeen > HOLD_GRACE || this.pinching) {
      this.pose = pose; this.since = this.poseSeen = t; this.fired = false;
    }
    if (!this.pose || this.fired) return [0, null];
    const progress = Math.min((t - this.since) / (LONG_HOLD[this.pose] || HOLD), 1);
    if (progress >= 1 && pose === this.pose) { this.fired = true; return [1, this.pose]; }
    return [progress, null];
  }
}
