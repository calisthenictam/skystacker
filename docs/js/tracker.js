// Webcam and hand tracking. Everything runs in the browser; no picture ever leaves the device.
import { GestureEngine, HandPicker } from "./gestures.js";

const BASE = new URL("../", import.meta.url).href;

export class Tracker {
  constructor() {
    this.video = document.createElement("video");
    this.video.playsInline = this.video.muted = true;
    this.stream = this.landmarker = null;
    this.hand = null;               // landmarks of the followed hand, mirrored
    this.lastFrame = -1;
    this.lastMs = 0;
  }
  /** onStep gets a short text for each stage. */
  async start(onStep = () => {}) {
    if (!navigator.mediaDevices?.getUserMedia) throw new Error("This browser cannot use the camera here. Open the page over https.");
    onStep("Waiting for the camera. Please allow it");
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({ audio: false,
        video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: "user" } });
    } catch (e) {
      throw new Error({ NotAllowedError: "The camera was not allowed. Allow it in the address bar and try again.",
        NotFoundError: "No camera was found.",
        NotReadableError: "Another program is using the camera. Close it and try again." }[e.name] || `The camera did not start (${e.name}).`);
    }
    this.stream.getVideoTracks()[0].addEventListener("ended", () => this.onEnded?.());
    this.video.srcObject = this.stream;
    await this.video.play();
    if (!this.landmarker) {
      onStep("Loading hand tracking (about 20 MB, only the first time)");
      const { HandLandmarker } = await import("../vendor/mediapipe/vision_bundle.mjs");
      const files = { wasmLoaderPath: BASE + "vendor/mediapipe/vision_wasm_internal.js",
                      wasmBinaryPath: BASE + "vendor/mediapipe/vision_wasm_internal.wasm" };
      const phone = matchMedia("(pointer: coarse)").matches;
      const make = delegate => HandLandmarker.createFromOptions(files, {
        baseOptions: { modelAssetPath: BASE + "models/hand_landmarker.task", delegate },
        runningMode: "VIDEO", numHands: phone ? 1 : 2,
        minHandDetectionConfidence: 0.6, minTrackingConfidence: 0.6 });
      try { this.landmarker = await make("GPU"); } catch { this.landmarker = await make("CPU"); }
    }
    this.engine = new GestureEngine();
    this.picker = new HandPicker();
  }
  /** Returns the hand state for a new camera picture, or null if there is none yet. */
  read(now) {
    const v = this.video;
    if (!this.engine || v.readyState < 2 || v.currentTime === this.lastFrame) return null;
    this.lastFrame = v.currentTime;
    this.lastMs = Math.max(this.lastMs + 1, Math.round(now));
    const hands = this.landmarker.detectForVideo(v, this.lastMs).landmarks.map(h => h.map(p => [1 - p.x, p.y]));
    this.hand = this.picker.pick(hands, now / 1000);
    return this.engine.update(this.hand, v.videoWidth / v.videoHeight, now / 1000);
  }
  stop() {
    this.stream?.getTracks().forEach(t => t.stop());
    this.stream = this.engine = this.hand = null;
  }
}
