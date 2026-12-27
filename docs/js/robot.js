// A two-joint arm with a gripper, and the points for a drop. No screen, no camera.
export const UPPER = 1.0, FORE = 0.85, SHOULDER = [0, 0.35], MAX_SPEED = 2.5;
export const X_RANGE = [0.3, 1.75], Y_RANGE = [0.06, 1.0];
export const CELL = 0.135, FALL_SPEED = 2.5;
export const PERFECT = 0.02, GOOD = 0.05;

export function forward(q1, q2) {
  const elbow = [SHOULDER[0] + UPPER * Math.cos(q1), SHOULDER[1] + UPPER * Math.sin(q1)];
  return [elbow, [elbow[0] + FORE * Math.cos(q1 + q2), elbow[1] + FORE * Math.sin(q1 + q2)]];
}
/** Gripper position -> joint angles, elbow up. Too far away goes to the nearest reachable point. */
export function inverse(x, y) {
  const dx = x - SHOULDER[0], dy = y - SHOULDER[1];
  const r = Math.min(Math.max(Math.hypot(dx, dy), Math.abs(UPPER - FORE) + 0.02), UPPER + FORE - 0.001);
  const c2 = (r * r - UPPER ** 2 - FORE ** 2) / (2 * UPPER * FORE);
  const q2 = -Math.acos(Math.min(Math.max(c2, -1), 1));
  return [Math.atan2(dy, dx) - Math.atan2(FORE * Math.sin(q2), UPPER + FORE * Math.cos(q2)), q2];
}
/** The better a brick lines up, the more it is worth. Perfect drops in a row are worth more and more. */
export function rate(offset, streak) {
  offset = Math.abs(offset);
  if (offset <= PERFECT) return ["Perfect!", 100 + 50 * Math.min(streak, 8), streak + 1];
  return offset <= GOOD ? ["Good", 60, 0] : ["OK", 30, 0];
}

export class Robot {
  constructor() {
    this.q = inverse(0.8, 0.9); this.target = [0.8, 0.9];
    this.closed = false; this.held = null; this.blocks = []; this.praise = null; this.streak = 0;
  }
  get tip() { return forward(...this.q)[1]; }
  /** pos: 0..1 across the play area, or null when the hand is gone (stop and keep the grip). */
  command(pos, closed) {
    if (!pos) { this.target = this.tip; return; }
    this.target = [X_RANGE[0] + pos[0] * (X_RANGE[1] - X_RANGE[0]), Y_RANGE[1] - pos[1] * (Y_RANGE[1] - Y_RANGE[0])];
    if (closed && !this.closed) this.grab();
    else if (!closed && this.held) this.release();
    this.closed = closed;
  }
  step(dt) {
    const limit = MAX_SPEED * dt, goal = inverse(...this.target);
    this.q = this.q.map((a, i) => a + Math.min(Math.max(goal[i] - a, -limit), limit));
    this.moveBlocks(dt);
  }
}
