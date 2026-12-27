import argparse

from .window import main

ap = argparse.ArgumentParser(prog="skystacker", description="Brick games played with a robot arm that follows your hand.")
ap.add_argument("--camera", type=int, default=0, help="camera number (0 is the first)")
main(ap.parse_args().camera)
