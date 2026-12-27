<div align="center">

# SkyStacker

**The tower game from our childhood, played with your bare hand.**

<a href="https://skystacker.talalalmeshal.com"><img src="images/play.svg" alt="Play in your browser" height="52"></a>

<img src="images/demo.gif" alt="A hand steers a robot arm that stacks floors from the city into space, until the tower falls" width="720">

</div>

## The story

Many of us grew up with Tower Bloxx on a tiny phone screen: one button, one swinging floor, and pure joy when it landed
just right. I wanted that feeling back, so I rebuilt the idea with computer vision. Now your webcam watches your hand, and
a robot arm does what it does.

## Two games

| Tower drop | Picture puzzle |
|:---:|:---:|
| <img src="images/space.jpg" alt="A tall tower among the stars" width="400"> | <img src="images/puzzle.jpg" alt="Building a house from bricks" width="400"> |
| Stack floors into space. Line them up for points, or watch it all come down. | Copy the picture with the bricks you get. The last brick shows if you were right. |

## How to play

| | Sign | What it does |
|:---:|---|---|
| <img src="images/hand-open.svg" alt="" width="56"> | Open hand | Move the arm, drop the block |
| <img src="images/hand-pinch.svg" alt="" width="56"> | Pinch | Pick up a block and carry it |
| <img src="images/hand-one.svg" alt="" width="56"> | One finger | Start Tower drop |
| <img src="images/hand-two.svg" alt="" width="56"> | Two fingers | Start Picture puzzle, or get a hint in it |
| <img src="images/hand-fist.svg" alt="" width="56"> | Fist | Undo in the puzzle |
| <img src="images/hand-thumb.svg" alt="" width="56"> | Thumbs up | Next round |
| <img src="images/hand-three.svg" alt="" width="56"> | Three fingers | Restart |
| <img src="images/hand-menu.svg" alt="" width="56"> | Index and little finger | Menu |

No camera? Mouse and touch work too. The camera picture stays on your device.

## How it works

```mermaid
flowchart TD
    A["<b>Webcam picture</b>"] --> B["<b>Hand tracking</b><br/>21 points on one hand"]
    B --> D["<b>Position</b><br/>steadied by a<br/>One Euro filter"]
    B --> E["<b>Pinch</b><br/>thumb and index<br/>close together"]
    B --> F["<b>Hand sign</b><br/>which fingers<br/>are up"]
    D --> G["<b>Robot arm</b><br/>inverse kinematics,<br/>limited joint speed"]
    E --> H["<b>Gripper</b><br/>picks up<br/>or drops"]
    F --> I["<b>Command</b><br/>menu, restart,<br/>undo, hint"]
    G --> J["<b>Game rules</b><br/>landing, balance,<br/>wind, points"]
    H --> J
    I --> J
    J --> K["<b>Picture</b><br/>Canvas"]
    J --> L["<b>Sound</b><br/>Web Audio"]
    K -. "you react" .-> A
```

The hand is read whenever the camera has a new picture. The arm, the game and the drawing update with every screen frame,
so everything moves smoothly even if the camera is slower.

## Technical skills

| Skill | How it is used here |
|---|---|
| **Computer vision** | MediaPipe finds 21 points on the hand in every webcam frame. The model runs in the browser through WebAssembly, on the GPU where possible. |
| **Gesture recognition** | Finger geometry, scaled to the size of the hand, tells eight signs apart. Separate limits for closing and opening keep a pinch from flickering. |
| **Signal processing** | A One Euro filter removes the shaking of the hand without adding noticeable delay. |
| **Robotics** | Inverse kinematics turns the hand position into two joint angles. The joints have a speed limit, and the arm stops when the hand is lost. |
| **Physics simulation** | The centre of mass is checked at every joint of the tower to decide whether it stands, wobbles or falls. |
| **Audio programming** | The Web Audio API synthesises the music and effects live, in layers that follow the height of the tower. |
| **JavaScript** | ES modules without a framework or build step, drawn on HTML Canvas, with the rules kept apart from camera and screen. |
| **Testing** | Automated tests for the kinematics, game rules, hand signs and sounds, using the Node.js test runner. |
| **Deployment** | Git, GitHub Pages, and a custom subdomain with DNS and HTTPS. |

## Built with

| Area | Tools |
|---|---|
| Language | JavaScript (ES modules), HTML, CSS |
| Hand tracking | [MediaPipe Hand Landmarker](https://ai.google.dev/edge/mediapipe) with WebAssembly |
| Camera | MediaDevices API (`getUserMedia`) |
| Graphics | HTML Canvas, SVG |
| Sound | Web Audio API |
| Testing | Node.js test runner |
| Hosting | Git, GitHub Pages, Cloudflare DNS |
| AI assistant | Claude |

<details>
<summary>Run it yourself</summary>

```
git clone https://github.com/calisthenictam/skystacker.git
cd skystacker
npm start
npm test
```

The game is in `docs/`. Rules are in `docs/js/tower.js` and `docs/js/puzzle.js`, where you can also add puzzle levels.

</details>

---

<sub>Made by [Talal Al Meshal](https://talalalmeshal.com). A fan-made tribute inspired by Tower Bloxx (Digital Chocolate,
2005), not connected with its makers. No original code, graphics or sounds are used. Hand model by Google, Apache 2.0.</sub>
