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
flowchart LR
    A[Webcam] --> B[21 hand points<br/>MediaPipe] --> C[Hand signs<br/>geometry and smoothing] --> D[Robot arm<br/>inverse kinematics] --> E[Game<br/>balance, wind, points] --> F[Canvas<br/>and sound]
```

## Skills demonstrated

- **Computer vision:** real-time hand tracking and sign recognition
- **Robotics:** inverse kinematics, joint speed limits, gripper control
- **Game physics:** balance from centres of mass, collapse, wind
- **Audio:** music and effects generated in code, growing with the tower
- **Web development:** no framework, no build step, works on phones, tested

## Built with

JavaScript, HTML Canvas, Web Audio, [MediaPipe](https://ai.google.dev/edge/mediapipe) (WebAssembly), GitHub Pages, and
Claude as AI assistant.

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
