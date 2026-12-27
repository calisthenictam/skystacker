// Music and sounds, made on the spot by the browser. No audio files.
const hz = n => 440 * 2 ** ((n - 69) / 12);     // MIDI note number -> frequency
export const STEP = 60 / 104 / 2;               // one eighth note
// Four bars of eight steps. 0 is a rest.
export const BASS = [36,0,43,0,36,0,43,0, 33,0,40,0,33,0,40,0, 41,0,48,0,41,0,48,0, 43,0,38,0,43,0,47,0];
export const ARP = [60,64,67,72,67,64,67,64, 57,60,64,69,64,60,64,60, 53,57,60,65,60,57,60,57, 55,59,62,67,62,59,62,59];
export const LEAD = [79,0,76,0,79,81,0,76, 72,0,76,0,0,74,72,0, 69,0,72,77,0,76,72,0, 74,0,71,74,79,0,0,0];
const LADDER = [72, 74, 76, 79, 81, 84, 86, 88, 91];    // each perfect drop in a row sounds higher

/** Which sounds a change in the game causes. Kept apart from the audio so it can be tested. */
export class Watcher {
  constructor() { this.last = {}; }
  look(mode, g) {
    const now = { g, mode, held: !!g.held, praise: g.praise, news: g.news || null, fell: (g.collapsed ?? null) !== null,
      done: g.done, failed: !!g.failed, moves: g.history?.length ?? 0 };
    const was = this.last, out = [];
    this.last = now;
    if (was.g !== g || was.mode !== mode) return mode === "menu" ? [] : ["start"];
    if (mode === "menu") return [];
    if (now.held && !was.held) out.push("pick");
    if (!now.held && was.held) out.push("drop");
    if (now.fell && !was.fell) out.push("fall");
    else if (now.praise !== was.praise && now.praise)
      out.push({ "Perfect!": "perfect", Good: "good", OK: "ok", Missed: "miss" }[now.praise.word]);
    if (now.news !== was.news && now.news) out.push("goal");
    if (now.moves < was.moves) out.push("undo");
    if (now.failed && !was.failed) out.push("wrong");
    if (now.done && !was.done) out.push(mode === "puzzle" ? "win" : "over");
    return out.filter(Boolean);
  }
}

/** Loudness of the three music layers: more comes in as the tower or the picture grows. */
export function layers(mode, g) {
  if (mode === "menu") return [0.5, 0, 0];
  if (g.done || (g.collapsed ?? null) !== null) return [0, 0, 0];
  const n = mode === "tower" ? g.stack.length : g.used * 2;
  return [1, n >= 4 ? 1 : 0, n >= 8 ? 1 : 0];
}

export class Sound {
  constructor() {
    this.watcher = new Watcher();
    this.on = true;
    try { this.on = localStorage.getItem("skystacker-sound") !== "off"; } catch { /* fine */ }
  }
  /** Browsers allow sound only after a click, so this is called from the start buttons. */
  start() {
    if (this.ctx) { this.ctx.resume(); return; }
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return;
    const c = this.ctx = new Ctx();
    this.out = c.createGain();
    this.out.gain.value = this.on ? 0.8 : 0;
    const limit = c.createDynamicsCompressor();
    this.out.connect(limit); limit.connect(c.destination);
    this.music = [0.5, 0, 0].map(() => { const g = c.createGain(); g.gain.value = 0; g.connect(this.out); return g; });
    this.noiseData = c.createBuffer(1, c.sampleRate, c.sampleRate);
    const d = this.noiseData.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    this.step = 0;
    this.next = c.currentTime + 0.1;
    document.addEventListener("visibilitychange", () => (document.hidden ? c.suspend() : c.resume()));
  }
  toggle() {
    this.on = !this.on;
    try { localStorage.setItem("skystacker-sound", this.on ? "on" : "off"); } catch { /* fine */ }
    if (this.ctx) this.out.gain.setTargetAtTime(this.on ? 0.8 : 0, this.ctx.currentTime, 0.03);
    return this.on;
  }
  tone(note, at, length, type, loud, to = this.out, slide = 0) {
    const c = this.ctx, o = c.createOscillator(), g = c.createGain();
    o.type = type;
    o.frequency.setValueAtTime(hz(note), at);
    if (slide) o.frequency.exponentialRampToValueAtTime(hz(note + slide), at + length);
    g.gain.setValueAtTime(0, at);
    g.gain.linearRampToValueAtTime(loud, at + 0.008);
    g.gain.exponentialRampToValueAtTime(0.0001, at + length);
    o.connect(g); g.connect(to);
    o.start(at); o.stop(at + length + 0.02);
  }
  noise(at, length, loud, filter, freq, to = this.out) {
    const c = this.ctx, s = c.createBufferSource(), f = c.createBiquadFilter(), g = c.createGain();
    s.buffer = this.noiseData; s.loop = true;
    f.type = filter; f.frequency.value = freq;
    g.gain.setValueAtTime(loud, at);
    g.gain.exponentialRampToValueAtTime(0.0001, at + length);
    s.connect(f); f.connect(g); g.connect(to);
    s.start(at, Math.random() * 0.5); s.stop(at + length + 0.02);
  }
  thud(t, loud = 0.5) { this.tone(45, t, 0.16, "sine", loud, this.out, -14); this.noise(t, 0.07, loud * 0.4, "lowpass", 900); }
  play(name, streak = 0) {
    const t = this.ctx.currentTime + 0.005;
    const run = (notes, gap, length, type, loud) => notes.forEach((n, i) => this.tone(n, t + i * gap, length, type, loud));
    if (name === "start") run([60, 67, 72], 0.08, 0.2, "triangle", 0.25);
    else if (name === "pick") run([72, 79], 0.05, 0.1, "square", 0.07);
    else if (name === "drop") this.tone(76, t, 0.16, "triangle", 0.14, this.out, -14);
    else if (name === "perfect") {
      const n = LADDER[Math.min(Math.max(streak - 1, 0), LADDER.length - 1)];
      this.thud(t); run([n, n + 4, n + 7, n + 12], 0.055, 0.32, "triangle", 0.26);
    } else if (name === "good") { this.thud(t); run([67, 72], 0.07, 0.22, "triangle", 0.22); }
    else if (name === "ok") { this.thud(t); this.tone(60, t + 0.02, 0.18, "triangle", 0.2); }
    else if (name === "miss") run([64, 60, 55], 0.12, 0.22, "triangle", 0.25);
    else if (name === "goal") run([67, 72, 76, 79, 84, 88], 0.09, 0.4, "triangle", 0.26);
    else if (name === "undo") run([67, 62], 0.06, 0.12, "triangle", 0.16);
    else if (name === "wrong") run([58, 57, 56, 51], 0.17, 0.32, "sawtooth", 0.12);
    else if (name === "win") run([60, 64, 67, 72, 76, 79, 84], 0.09, 0.5, "triangle", 0.28);
    else if (name === "over") run([67, 63, 60, 55], 0.2, 0.42, "triangle", 0.22);
    else if (name === "fall") {
      this.noise(t, 1.6, 0.5, "lowpass", 320);
      for (let i = 0; i < 9; i++) this.thud(t + 0.15 + i * 0.13 + Math.random() * 0.05, 0.5 - i * 0.04);
    }
  }
  /** Called for every frame. */
  update(mode, g) {
    const events = this.watcher.look(mode, g);
    if (!this.ctx || this.ctx.state !== "running") return;
    if (this.on) for (const e of events) this.play(e, g.streak);
    const now = this.ctx.currentTime;
    layers(mode, g).forEach((v, i) => this.music[i].gain.setTargetAtTime(v, now, 0.25));
    if (this.next < now - 0.2) this.next = now + 0.05;      // after a pause, do not catch up
    while (this.next < now + 0.2) {
      const i = this.step++ % BASS.length, t = this.next, [soft, beat, lead] = this.music;
      if (BASS[i]) this.tone(BASS[i], t, STEP * 1.7, "triangle", 0.2, soft);
      this.tone(ARP[i], t, STEP * 1.3, "sine", 0.075, soft);
      if (i % 4 === 0) this.tone(48, t, 0.13, "sine", 0.3, beat, -20);
      if (i % 4 === 2) this.noise(t, 0.09, 0.07, "highpass", 1800, beat);
      this.noise(t, 0.03, 0.03, "highpass", 7000, beat);
      if (LEAD[i]) this.tone(LEAD[i], t, STEP * 1.5, "square", 0.032, lead);
      this.next += STEP;
    }
  }
}
