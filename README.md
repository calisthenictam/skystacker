# SkyStacker

**A Tower Bloxx-inspired game you play with your bare hand.**

Play it in the browser: https://skystacker.talalalmeshal.com

## The story

Many of us grew up with one game on a small phone screen: Tower Bloxx. One button, a swinging floor, and that feeling when
it landed exactly on top. Or when the whole tower went down.

I wanted a bit of that childhood back, so I recreated the idea with computer vision. There is no button any more. Your
webcam watches your hand, and a robot arm copies it: pinch to pick up a floor, move it over the tower, open your fingers
to drop it. The tower grows from the city through the clouds into space, and a crooked one still comes crashing down.

I also added a second game, a picture puzzle: copy a brick picture with the bricks you are given, and find out after the
last one whether you got it right.

## Two versions

- **Web:** in `docs/`. Runs in any modern browser, on a computer or a phone held sideways. Mouse and touch work too.
- **Desktop:** in `skystacker/`. A Python program for Windows, macOS and Linux.

Both share the same rules. The camera picture is only used on your own device; it is never sent or saved.

## Start the desktop version (Windows)

1. Install 64-bit Python from python.org and tick "Add python.exe to PATH".
2. Double-click `run.bat`. The first start installs what it needs.

Second webcam: `run.bat --camera 1`. On other systems: `pip install -r requirements.txt`, then `python -m skystacker`.

Hold up one finger for Tower drop or two for the Picture puzzle. The camera picture shows what the computer sees: the
lines are your tracked hand, and the frame is green when a hand is found.

| Camera message | What to do |
|---|---|
| No camera found | Close other camera apps. The game keeps trying by itself |
| The camera picture is black | Open the camera cover, or press C for the next camera |
| No hand seen | Hold one hand up, about 50 cm away, in good light |

## Controls

| Gesture | Mouse or key | What it does |
|---|---|---|
| Move your hand | Move the mouse | Steer the arm |
| Pinch thumb and index | Hold the left button | Pick up a brick and carry it |
| Open your fingers | Let go | Drop it |
| One finger, in the menu | 1 | Start Tower drop |
| Two fingers, in the menu | 2 | Start Picture puzzle |
| Fist | Z | Undo in the puzzle |
| Two fingers | H | Puzzle hint |
| Thumbs up | N | Next level or new round, once it is over |
| Three fingers (about 1 second) | R | Restart from the beginning |
| Index and little finger (about 1 second) | Esc | Menu |
| - | C / M | Next camera / mouse control on or off (desktop) |

The hand is in charge. The mouse only steers after pressing M, or when no camera is found.
Hold a sign for about half a second; a green bar fills up. One hand is enough, left or right. The camera picture never leaves your computer.

## Tower drop

Stack floor on floor. The better a floor lines up with the one below, the more points.

| Drop | Points |
|---|---|
| Perfect | 100, and 50 more for each further perfect drop in a row (up to 500) |
| Good | 60 |
| OK | 30 |
| Beside the tower | Costs one of three lives |
| Only catches the edge | Knocks the whole tower down |

- **Balance:** at every joint, the weight above must stay over the floor below. A leaning tower wobbles, then collapses.
  Drop the next floors towards the other side to save it. Only the top twelve floors count.
- **Height:** there is no limit. Camera and arm climb along, from the city through the clouds into space. Height goals
  give bonus points and bring back a lost life.
- **Wind:** from the ninth floor on the top sways. Floors also get narrower as you go up.

## Picture puzzle

Copy the brick picture at the top with the given bricks. There are five levels, and exact drops earn more points. The
picture is judged once the last brick is placed: "Correct!" or "Wrong picture!", with a cross on every wrong brick. Only bricks with nothing on top can be taken. The picture may stand anywhere on
the plate.

## How it works

    webcam -> hand landmarks -> gestures -> robot arm -> game rules -> window
              tracker.py        gestures.py  robot_arm.py  tower_game.py   window.py
                                                           puzzle_game.py  scenery.py

- **Hand landmarks:** MediaPipe's pretrained network finds 21 points on the hand in each frame.
- **Gestures:** simple geometry on those points, smoothed by a One Euro filter.
- **Inverse kinematics:** turns the hand position into shoulder and elbow angles, with a joint speed limit.
- **Lost hand:** the arm stops where it is and keeps its grip.
- **Rules without screen or camera:** the games can be tested on their own.

It is a 2D simulation with simplified physics, not a controller for real hardware.

## Tuning

- Perfect is too hard: raise `PERFECT` in `skystacker/scoring.py`.
- Too much wind: lower `WIND_MAX` in `skystacker/tower_game.py`.
- Pinch not noticed: raise `PINCH_DOWN` in `skystacker/config.py`. Pinches by accident: lower it.
- Own puzzle levels: add them to `LEVELS` in `skystacker/puzzle_game.py`.
- The web version has the same settings at the top of the files in `docs/js/`.

## Tests

    .venv\Scripts\python -m pip install pytest
    .venv\Scripts\python -m pytest
    npm test

To try the web version locally, run `python -m http.server -d docs` and open http://localhost:8000.

## Skills demonstrated

- **Computer vision:** real-time hand tracking, telling hand signs apart by geometry, following one hand among two
- **Signal processing:** One Euro filter for a steady cursor, hysteresis against flickering pinches
- **Robotics:** inverse and forward kinematics, joint speed limits, gripper control, safe stop when the hand is lost
- **Physics and game design:** balance from centres of mass, collapse, wind, scoring, difficulty
- **Software engineering:** game rules kept apart from camera and screen, threading, automated tests, one design in two languages
- **Web development:** a static site with no build step, camera access with privacy in mind, touch and small screens

## Built with

| Part | Used |
|---|---|
| Hand tracking | Google MediaPipe Hand Landmarker (pretrained model) |
| Desktop | Python, OpenCV, PySide6 (Qt), NumPy |
| Web | JavaScript, HTML Canvas, MediaPipe Tasks for Web (WebAssembly) |
| Tests | pytest, Node.js test runner |
| Hosting | GitHub Pages |
| Development | Built with the help of Claude (AI) |

## Credits

A fan-made tribute inspired by Tower Bloxx (Digital Chocolate, 2005). It is not connected with or endorsed by its makers,
and uses no code, graphics or sounds from the original. MediaPipe and its hand model are from Google (Apache 2.0).
