"""Camera and gesture settings. Game rules are at the top of tower_game.py, puzzle_game.py and scoring.py."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = ROOT / "models" / "hand_landmarker.task"
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
             "hand_landmarker/float16/1/hand_landmarker.task")
MODEL_SHA256 = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"

CAM_WIDTH, CAM_HEIGHT = 640, 480

# Part of the camera image that maps to the whole play area (left, top, right, bottom).
# Smaller area = less arm movement but a more sensitive robot.
ACTIVE_AREA = (0.18, 0.15, 0.82, 0.68)

# Thumb-to-index distance divided by hand size. Two values stop flickering.
PINCH_DOWN = 0.25
PINCH_UP = 0.38
PINCH_FRAMES = 2          # frames needed before a pinch counts

HOLD_SECONDS = 0.55       # how long to hold a sign before it counts
LONG_HOLD = {"three": 1.0, "rock": 1.0}     # restart and menu take longer, so they never happen by accident
HOLD_GRACE = 0.15         # misread frames shorter than this don't reset a hold
LOST_GRACE = 0.25         # hand may vanish this long without dropping a brick
FIST_CANCEL_WINDOW = 0.35 # closing into a fist can look like a pinch at first
HAND_SWITCH = 0.5         # the followed hand must be gone this long before another one takes over

# One Euro filter: lower MIN_CUTOFF = steadier, higher BETA = less lag when fast.
MIN_CUTOFF = 1.2
BETA = 6.0
