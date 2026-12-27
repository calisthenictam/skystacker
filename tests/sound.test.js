import test from "node:test";
import assert from "node:assert/strict";
import { ARP, BASS, LEAD, Watcher, layers } from "../docs/js/sound.js";
import { TowerGame } from "../docs/js/tower.js";

test("sounds follow the game", () => {
  const g = new TowerGame(), w = new Watcher(), heard = [];
  assert.deepEqual(w.look("tower", g), ["start"]);
  const drop = off => {
    for (let i = 0; i < 180; i++) {
      if (i === 90) { g.held = g.blocks[0]; heard.push(...w.look("tower", g)); g.held.x = g.topX + off; g.held.y = 0.9; g.release(); }
      g.step(1 / 30);
      heard.push(...w.look("tower", g));
    }
  };
  drop(0); drop(0.04); drop(0.35);
  assert.deepEqual(heard, ["pick", "drop", "perfect", "pick", "drop", "good", "pick", "drop", "miss"]);
  for (let i = 0; i < 6; i++) drop(0);
  assert.ok(heard.includes("goal"));
  assert.deepEqual(layers("tower", g), [1, 1, 1]);
  heard.length = 0;
  drop(0.2);
  assert.deepEqual(heard, ["pick", "drop", "fall", "over"]);
  assert.deepEqual(layers("tower", g), [0, 0, 0]);
});
test("the music parts have the same length", () => assert.ok(BASS.length === 32 && ARP.length === 32 && LEAD.length === 32));
