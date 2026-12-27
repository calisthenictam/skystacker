// Connects camera, games and screen.
import { Tracker } from "./tracker.js";
import { LEVELS, PuzzleGame } from "./puzzle.js";
import { TowerGame } from "./tower.js";
import { View } from "./view.js";
import { Sound } from "./sound.js";

const $ = id => document.getElementById(id);
const store = {     // storage can be blocked; the game works without it
  get: () => { try { return +localStorage.getItem("skystacker-best") || 0; } catch { return 0; } },
  set: v => { try { localStorage.setItem("skystacker-best", v); } catch { /* fine */ } },
};

export const app = {
  mode: "menu", game: new PuzzleGame(0), hint: false, best: store.get(), spot: [-100, -100],
  tracker: new Tracker(), useMouse: false, running: false,
  present: false, pinching: false, sign: null, progress: 0,

  openMenu() { app.mode = "menu"; },
  openTower() { app.mode = "tower"; app.game = new TowerGame(); },
  openLevel(level) { app.mode = "puzzle"; app.game = new PuzzleGame(level); app.hint = false; },
  /** From the very beginning: level 1, or a new tower. */
  restart() { app.mode === "tower" ? app.openTower() : app.openLevel(0); },
  next() { app.mode === "tower" ? app.openTower() : app.openLevel((app.game.level + 1) % LEVELS.length); },
  toggleHint() { app.hint = !app.hint; },
  choose(card) { if (card === "tower") app.openTower(); else if (card === "puzzle") app.openLevel(0); },

  /** What each held sign does right now: {sign: [label, action]}. */
  signs() {
    if (app.mode === "menu") return { one: ["Tower drop", app.openTower], peace: ["Picture puzzle", () => app.openLevel(0)] };
    const out = { three: ["Restart", app.restart], rock: ["Menu", app.openMenu] };
    if (app.game.done) out.thumb = [app.mode === "tower" ? "Play again" : "Next level", app.next];
    else if (app.mode === "puzzle") { out.fist = ["Undo", () => app.game.undo()]; out.peace = ["Hint", app.toggleHint]; }
    return out;
  },
  onHand(s) {
    if (app.mode === "menu") {
      if (s.present) {
        app.spot = [s.pos[0] * view.w, s.pos[1] * view.h];
        if (s.event === "down") app.choose(view.cardAt(app.spot));
      }
    } else if (s.present) app.game.command(s.pos, s.pinching);
    else if (app.present) app.game.command(null, false);
    Object.assign(app, { present: s.present, pinching: s.pinching, sign: s.pose, progress: s.progress });
    if (s.fired) app.signs()[s.fired]?.[1]();
  },
};

export const sound = new Sound();
const view = new View($("game"));
addEventListener("resize", () => view.resize());

// ---------- mouse and touch (when the camera is not used) ----------
// Pressing sends the arm to that spot; it grips once it has arrived at a brick. Letting go drops the brick.
let pressed = null;
function pointer(e) {
  if (!app.running) return;
  const at = [e.clientX / view.zoom, e.clientY / view.zoom], start = e.type === "pointerdown";
  if (app.mode === "menu") {
    app.spot = at;
    if (start) app.choose(view.cardAt(at));
    return;
  }
  if (!app.useMouse) return;
  if (start && app.game.done) { app.next(); return; }
  const pos = view.toPlay(e.clientX, e.clientY);
  if (start) { pressed = pos; $("game").setPointerCapture(e.pointerId); }
  else if (e.type === "pointermove") { if (pressed) pressed = pos; else app.game.command(pos, false); }
  else if (pressed) { pressed = null; app.game.command(pos, false); }
}
function carry() {
  const g = app.game, arrived = Math.hypot(g.tip[0] - g.target[0], g.tip[1] - g.target[1]) < 0.05;
  g.command(pressed, !!g.held || (arrived && !!g.reachable()));
}
for (const type of ["pointerdown", "pointermove", "pointerup", "pointercancel"]) $("game").addEventListener(type, pointer);

addEventListener("keydown", e => {
  if (!app.running || e.ctrlKey || e.metaKey) return;
  const k = e.key.toLowerCase();
  if (k === "escape") app.openMenu();
  else if (k === "s") switchSound();
  else if (app.mode === "menu") { if (k === "1") app.openTower(); if (k === "2") app.openLevel(0); }
  else if (k === "n") app.next();
  else if (k === "r") app.restart();
  else if (k === "h") app.toggleHint();
  else if (k === "z" && app.mode === "puzzle") app.game.undo();
});
for (const [id, act] of [["b-menu", () => app.openMenu()], ["b-restart", () => app.restart()],
  ["b-undo", () => app.game.undo?.()], ["b-hint", () => app.toggleHint()]]) $(id).addEventListener("click", act);

// ---------- sound ----------
const label = () => { $("b-sound").textContent = sound.on ? "Sound: on" : "Sound: off"; $("b-sound").setAttribute("aria-pressed", sound.on); };
function switchSound() { sound.toggle(); label(); }
$("b-sound").addEventListener("click", () => { switchSound(); $("b-sound").blur(); });
label();

// ---------- start ----------
function begin(mouse) {
  app.useMouse = mouse;
  app.running = true;
  $("start").hidden = true;
}
$("play-camera").addEventListener("click", async () => {
  sound.start();        // must happen right in the click
  $("play-camera").disabled = $("play-mouse").disabled = true;
  $("message").className = "";
  try {
    await app.tracker.start(text => { $("message").textContent = text + "…"; });
    $("message").textContent = "";
    begin(false);
  } catch (e) {
    app.tracker.stop();
    $("message").className = "error";
    $("message").textContent = e.message;
  }
  $("play-camera").disabled = $("play-mouse").disabled = false;
});
$("play-mouse").addEventListener("click", () => { sound.start(); begin(true); });
app.tracker.onEnded = () => {
  app.running = false;
  app.tracker.stop();
  $("start").hidden = false;
  $("message").className = "error";
  $("message").textContent = "The camera was disconnected. Start it again to go on.";
};

let last = performance.now();
function frame(now) {
  const dt = Math.min((now - last) / 1000, 0.05);
  last = now;
  if (app.running) {
    if (!app.useMouse) { const s = app.tracker.read(now); if (s) app.onHand(s); }
    if (pressed && app.mode !== "menu") carry();
    if (app.mode !== "menu") app.game.step(dt);
    if (app.mode === "tower" && app.game.score > app.best) { app.best = app.game.score; store.set(app.best); }
  }
  if (app.running) sound.update(app.mode, app.game);
  view.paint(app, now / 1000);
  $("b-sound").hidden = !app.running;
  $("buttons").hidden = !app.running || !app.useMouse || app.mode === "menu";
  $("b-undo").hidden = $("b-hint").hidden = app.mode !== "puzzle";
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
