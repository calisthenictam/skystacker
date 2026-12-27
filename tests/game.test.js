import test from "node:test";
import assert from "node:assert/strict";
import { CELL, forward, inverse } from "../docs/js/robot.js";
import { LEVELS, PuzzleGame, ZONES } from "../docs/js/puzzle.js";
import { BASE_X, TowerGame } from "../docs/js/tower.js";
import { GestureEngine, classifyPose } from "../docs/js/gestures.js";

const near = (a, b, d = 1e-6) => assert.ok(Math.abs(a - b) <= d, `${a} is not ${b}`);
const wait = (g, s) => { for (let i = 0; i < s * 30; i++) g.step(1 / 30); };
function put(g, b, zone, col, off = 0) { g.held = b; b.x = ZONES[zone] + (col + b.width / 2) * CELL + off; g.release(); wait(g, 1); }
function drop(g, off) { wait(g, 3); g.held = g.blocks[0]; g.held.x = g.topX + off; g.held.y = 0.9; g.release(); wait(g, 3); }

test("inverse kinematics matches forward kinematics", () => {
  for (const [x, y] of [[0.4, 0.1], [0.8, 0.9], [1.3, 0.07], [1.6, 0.3]]) {
    const tip = forward(...inverse(x, y))[1];
    near(tip[0], x); near(tip[1], y);
  }
});

test("every puzzle level can be built without extra moves", () => {
  LEVELS.forEach((_, level) => {
    for (let run = 0; run < 10; run++) {
      const g = new PuzzleGame(level), todo = [...g.goal];
      while (todo.length) {
        const row = Math.min(...todo.map(q => q.row));
        const [q, b] = todo.filter(q => q.row === row).map(q => [q, g.blocks.find(b => b.zone === "supply" && b.color === q.color && b.width === q.width && g.isFree(b))]).find(p => p[1]);
        todo.splice(todo.indexOf(q), 1);
        put(g, b, "build", q.col, 0.03);
        assert.equal(b.row, q.row);
      }
      assert.ok(g.done && !g.failed);
      assert.equal(g.moves, g.goal.length);
    }
  });
});

test("the puzzle is judged only after the last brick", () => {
  const g = new PuzzleGame(0), by = c => g.blocks.find(b => b.color === c);
  put(g, by("R"), "build", 1); put(g, by("B"), "build", 1);
  assert.ok(!g.failed && g.used === 2 && g.score === 250);
  put(g, by("Y"), "build", 1);
  assert.ok(g.failed && !g.done);
  assert.equal(g.wrongBricks().length, 2);
  g.undo(); g.undo();
  assert.ok(!g.failed);
  put(g, by("Y"), "build", 1); put(g, by("B"), "build", 1);
  assert.ok(g.done);
});

test("tower: points, lives and collapse", () => {
  const g = new TowerGame();
  drop(g, 0.01); assert.equal(g.score, 100); near(g.stack[0].x, BASE_X);
  drop(g, 0); assert.equal(g.score, 250);
  drop(g, 0.35); assert.equal(g.lives, 2);
  drop(g, 0.2); assert.ok(g.done && g.collapsed !== null && g.height === 2);
});

test("a one-sided tower falls, a balanced one stands", () => {
  let g = new TowerGame(), n = 0;
  while (g.collapsed === null && n < 12) { drop(g, 0.08); n++; }
  assert.ok(n > 2 && n < 8);
  g = new TowerGame();
  for (let i = 0; i < 12; i++) drop(g, i % 2 ? 0.08 : -0.08);
  assert.equal(g.collapsed, null);
});

test("the tower grows without a limit and stays within reach", () => {
  const g = new TowerGame();
  g.lives = 1;
  for (let i = 0; i < 60; i++) {
    drop(g, i % 3 ? 0 : 0.03);
    assert.equal(g.collapsed, null);
    assert.ok(g.landingY < 5 * CELL && Math.abs(g.topX - BASE_X) < 0.12);
  }
  assert.equal(g.goals, 5); assert.equal(g.lives, 3);
  g.held = g.blocks[0]; g.held.x = g.topX + 0.14; g.release(); wait(g, 8);
  assert.ok(g.done); near(g.view, -g.sink, 0.01);
});

// Made-up hands, so the signs can be tested without a camera.
const S = 0.22, MCP = { index: [-.3, -.95], middle: [-.05, -1], ring: [.18, -.93], pinky: [.4, -.8] };
function hand(name) {
  const up = { open: Object.keys(MCP), one: ["index"], peace: ["index", "middle"], three: ["index", "middle", "ring"], rock: ["index", "pinky"], fist: [], thumb: [], pinch: ["middle", "ring", "pinky"] }[name];
  const p = [[0, 0], [-.3, -.2], [-.5, -.45], [-.65, -.7], [-.8, -.9]], spread = { index: -.18, middle: .1, ring: .1, pinky: .2 };
  for (const [f, [x, y]] of Object.entries(MCP)) p.push(...(up.includes(f)
    ? [[x, y], [x + spread[f] / 2, y - .45], [x + spread[f] * .8, y - .7], [x + spread[f], y - .95]] : [[x, y], [x, y - .35], [x, y - .1], [x, y + .2]]));
  if (name === "pinch") { p.splice(6, 3, [-.42, -1.35], [-.58, -1.35], [-.66, -1.15]); p.splice(3, 2, [-.6, -.8], [-.68, -1.05]); }
  else if (name === "thumb") p.splice(3, 2, [-.45, -1.35], [-.45, -1.8]);
  else if (name !== "open") p.splice(3, 2, [-.3, -.6], [-.05, -.6]);
  return p.map(([x, y]) => [0.5 + x * S * 3 / 4, 0.6 + y * S]);
}
test("signs", () => {
  for (const s of ["one", "peace", "three", "rock", "fist", "thumb"]) assert.equal(classifyPose(hand(s).map(([x, y]) => [x * 4 / 3, y])), s);
  for (const s of ["open", "pinch"]) assert.equal(classifyPose(hand(s).map(([x, y]) => [x * 4 / 3, y])), null);
});
test("a held sign fires once, restart needs longer, and a pinch goes down and up", () => {
  const e = new GestureEngine();
  let t = 0;
  const run = (name, s) => { const out = []; for (let i = 0; i < s * 30; i++) out.push(e.update(hand(name), 4 / 3, t += 1 / 30)); return out; };
  assert.deepEqual(run("one", 2).filter(s => s.fired).map(s => s.fired), ["one"]);
  run("open", .4);
  assert.equal(run("three", .8).filter(s => s.fired).length, 0);
  run("open", .4);
  assert.equal(run("three", 1.2).filter(s => s.fired).length, 1);
  assert.deepEqual([...run("pinch", .5), ...run("open", .5)].filter(s => s.event).map(s => s.event), ["down", "up"]);
});
