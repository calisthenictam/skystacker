"""Builds believable 21-point hands so the gestures can be tested without a camera."""
from skystacker import config as C

ASPECT = 4 / 3
S = 0.22    # palm length as a share of image height
MCP = {"index": (-.30, -.95), "middle": (-.05, -1.0), "ring": (.18, -.93), "pinky": (.40, -.80)}
SPREAD = {"index": -.18, "middle": .10, "ring": .1, "pinky": .2}


def hand(pose, x=0.5, y=0.5):
    """pose: open, pinch, point, peace, three, rock, thumb, fist.
    x, y: wanted cursor position, 0..1 of the screen."""
    up = {"open": MCP, "pinch": ["middle", "ring", "pinky"], "point": ["index"], "thumb": [], "peace": ["index", "middle"], "three": ["index", "middle", "ring"],
          "rock": ["index", "pinky"], "fist": []}[pose]
    pts = [(0, 0), (-.3, -.2), (-.5, -.45), (-.65, -.7), (-.8, -.9)]
    for name, (mx, my) in MCP.items():
        dx = SPREAD[name]
        if name in up:
            pts += [(mx, my), (mx + dx * .5, my - .45), (mx + dx * .8, my - .7), (mx + dx, my - .95)]
        else:
            pts += [(mx, my), (mx, my - .35), (mx, my - .1), (mx, my + .2)]
    if pose == "pinch":
        pts[6:9] = [(-.42, -1.35), (-.58, -1.35), (-.66, -1.15)]
        pts[3:5] = [(-.6, -.8), (-.68, -1.05)]
    if pose == "thumb":
        pts[3:5] = [(-.45, -1.35), (-.45, -1.8)]
    if pose in ("peace", "fist", "point", "three", "rock"):
        pts[3:5] = [(-.3, -.6), (-.05, -.6)]
    left, top, right, bottom = C.ACTIVE_AREA
    tx, ty = left + x * (right - left), top + y * (bottom - top)
    mx, my = (pts[4][0] + pts[8][0]) / 2, (pts[4][1] + pts[8][1]) / 2
    return [(tx + (a - mx) * S / ASPECT, ty + (b - my) * S) for a, b in pts]
