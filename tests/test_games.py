import pytest
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from skystacker import puzzle_game as B
from skystacker import tower_game as T
from skystacker.tower_game import TowerGame
from skystacker.window import GameWindow
from skystacker.gestures import GestureEngine
from fakehand import ASPECT, hand


def place(g, b, zone, col):
    """Move a brick with the arm, straight through the rules."""
    def go(x, y, closed):
        (l, r), (lo, hi) = g.x_range, g.y_range
        for _ in range(60):
            g.command(((x - l) / (r - l), (hi - y) / (hi - lo)), closed)
            g.step(1 / 30)
    go(b.x, b.y, False)
    go(b.x, b.y, True)
    assert g.held is b
    x = B.ZONES[zone] + (col + b.width / 2) * B.CELL
    go(x + .03, .85, True)          # a bit off: it must snap
    go(x + .03, .85, False)


@pytest.mark.parametrize("level", range(len(B.LEVELS)))
@pytest.mark.parametrize("seed", range(6))
def test_every_level_can_be_built_without_extra_moves(level, seed):
    g = B.PuzzleGame(level, seed)
    assert not g.done and all(b.zone == "supply" for b in g.blocks)
    todo = list(g.goal)
    while todo:         # row by row, within a row in whatever order the bricks come free
        lowest = min(q[3] for q in todo)
        goal, b = next(
            (q, b) for q in todo if q[3] == lowest for b in g.blocks
            if b.zone == "supply" and (b.color, b.width) == q[:2] and g.is_free(b))
        todo.remove(goal)
        col, row = goal[2:]
        place(g, b, "build", col)
        assert b.slot == ("build", col, row)
    assert g.done and g.moves == len(g.goal)


def test_picture_may_stand_further_right_and_wrong_order_does_not_count():
    g = B.PuzzleGame(0, 1)
    for color in "RYB":
        place(g, next(b for b in g.blocks if b.color == color), "build", 3)
    assert g.done
    g = B.PuzzleGame(0, 1)
    for color in "YRB":
        b = next(b for b in g.blocks if b.color == color)
        if not g.is_free(b):
            place(g, next(o for o in g.blocks if o.zone == "supply" and o.row > b.row and g.is_free(o)), "supply", 2)
        place(g, b, "build", 1)
    assert not g.done and g.correct == 1


def test_covered_brick_cannot_be_taken_and_undo_puts_back():
    g = B.PuzzleGame(0, 1)
    b = next(b for b in g.blocks if g.is_free(b))
    before = b.slot
    place(g, b, "build", 0)
    assert b.slot == ("build", 0, 0) and g.moves == 1
    g.undo()
    assert b.slot == before
    low, high = g.blocks[0], g.blocks[1]
    low.zone = high.zone = "build"; low.col = high.col = 0; low.row, high.row = 0, 1
    assert not g.is_free(low) and g.is_free(high)


def test_play_a_level_by_hand(tmp_path):
    app = QApplication.instance() or QApplication([])
    class T(QObject):
        updated = Signal(object, QImage)
        failed = Signal(str)
        def start(self): pass
        def stop(self): pass
        dark = False
        def next_camera(self): self.switched = True
    w = GameWindow(T(), level=3)
    w.resize(1280, 700)
    w.timer.stop()
    e, t, cam = GestureEngine(), 0.0, QImage(64, 48, QImage.Format_RGB888)
    cam.fill(0x667788)

    def go(pose, seconds, x=1.0, y=.6):
        nonlocal t
        (l, r), (lo, hi) = w.robot.x_range, w.robot.y_range
        for _ in range(round(seconds * 30)):
            t += 1 / 30
            w.tracker.updated.emit(e.update(hand(pose, (x - l) / (r - l), (hi - y) / (hi - lo)), ASPECT, t), cam)
            w.robot.step(1 / 30)

    go("open", .3); go("peace", 1)
    assert w.hint
    g = w.robot
    for i, (color, width, col, row) in enumerate(sorted(g.goal, key=lambda q: q[3])):
        b = next(b for b in g.blocks if b.zone == "supply" and (b.color, b.width) == (color, width) and g.is_free(b))
        go("open", 1.3, b.x, b.y); go("pinch", .4, b.x, b.y)
        x = B.ZONES["build"] + (col + width / 2) * B.CELL
        go("pinch", 1.3, x, .85)
        if i == 4:
            w.grab().save(str(tmp_path / "game.png"))
        go("open", .8, x, .85)
    assert g.done
    w.grab().save(str(tmp_path / "won.png"))
    go("thumb", 1)
    assert w.robot.level == 4 and not w.robot.done


def test_points_in_the_puzzle_depend_on_alignment_and_undo_takes_them_back():
    g = B.PuzzleGame(0, 1)
    bricks = [next(b for b in g.blocks if b.color == c) for c in "RYB"]
    def drop(b, off):
        g.held = b
        b.x = B.ZONES["build"] + 2 * B.CELL + off
        g._release()
        return g.praise[:2]
    assert drop(bricks[0], .01) == ("Perfect!", 100)
    assert drop(bricks[1], .0) == ("Perfect!", 150)      # second in a row
    assert drop(bricks[2], .04) == ("Good", 60)
    assert g.score == 310 and g.done
    g = B.PuzzleGame(0, 1)
    b = next(b for b in g.blocks if b.color == "R")
    drop(b, 0)
    g.undo()
    assert g.score == 0


def tower_drop(g, off):
    for _ in range(90):
        g.step(1 / 30)
    g.held = g.blocks[0]
    g.held.x, g.held.y = g.top_x + off, .9
    g._release()
    for _ in range(90):
        g.step(1 / 30)


def test_tower_scoring_lives_and_shrinking():
    g = TowerGame()
    tower_drop(g, .01)
    assert g.score == 100 and g.stack[0].x == T.BASE_X
    tower_drop(g, .0)
    assert g.score == 250 and g.streak == 2
    tower_drop(g, .1)
    assert g.score == 280 and g.streak == 0 and g.praise[0] == "OK"
    for _ in range(7):
        tower_drop(g, 0)
    assert len(g.stack) == 10 and g.blocks[0].width < T.WIDTH
    assert g.landing_y < 5 * B.CELL                      # the top stays within reach
    for left in (2, 1, 0):
        tower_drop(g, .33)                               # beside the tower: costs a life
        assert g.lives == left
    assert g.done and len(g.stack) == 10


def test_tower_by_hand_from_the_menu(tmp_path):
    app = QApplication.instance() or QApplication([])
    class Tr(QObject):
        updated = Signal(object, QImage)
        failed = Signal(str)
        def start(self): pass
        def stop(self): pass
        dark = False
        def next_camera(self): self.switched = True
    w = GameWindow(Tr())
    w.resize(1280, 700)
    w.timer.stop()
    e, t, cam = GestureEngine(), 0.0, QImage(64, 48, QImage.Format_RGB888)
    cam.fill(0x667788)

    def raw(pose, seconds, a):
        nonlocal t
        for _ in range(round(seconds * 30)):
            t += 1 / 30
            w.tracker.updated.emit(e.update(hand(pose, *a), ASPECT, t), cam)
            if w.mode != "menu":
                w.robot.step(1 / 30)

    def go(pose, seconds, x, y):
        (l, r), (lo, hi) = w.robot.x_range, w.robot.y_range
        raw(pose, seconds, ((x - l) / (r - l), (hi - y) / (hi - lo)))

    c = w._cards()["tower"].center()
    a = (c.x() / 1280, c.y() / 700)
    raw("open", .4, a)
    w.grab().save(str(tmp_path / "menu.png"))
    raw("pinch", .3, a)
    assert w.mode == "tower"
    raw("open", .3, a)
    for i, off in enumerate((0, 0, .03, 0, 0, 0)):
        go("open", 1.3, T.SUPPLY_X, B.CELL / 2); go("pinch", .4, T.SUPPLY_X, B.CELL / 2)
        assert w.robot.held
        go("pinch", 1.5, w.robot.top_x + off, .85)
        if i == 5:
            w.grab().save(str(tmp_path / "tower.png"))
        go("open", 1, w.robot.top_x + off, .85)
        if i == 1:
            assert w.robot.score == 250
    assert len(w.robot.stack) == 6 and w.robot.lives == 3
    # A brick that only catches the edge brings everything down.
    go("open", 1.3, T.SUPPLY_X, B.CELL / 2); go("pinch", .4, T.SUPPLY_X, B.CELL / 2)
    x = w.robot.top_x + .17
    go("pinch", 1.5, x, .85); go("open", .9, x, .85)
    assert w.robot.collapsed and not w.robot.done
    w.grab().save(str(tmp_path / "fall.png"))
    go("open", 2, x, .85)
    assert w.robot.done and w.robot.height == 6
    w.grab().save(str(tmp_path / "over.png"))
    raw("thumb", 1, (.5, .5))
    assert w.mode == "tower" and w.robot.score == 0


def test_tower_leaning_to_one_side_collapses_but_a_balanced_one_stands():
    g = TowerGame()
    seen = []
    for _ in range(12):
        tower_drop(g, .08)
        seen.append(g.lean[0])
        if g.collapsed is not None:
            break
    assert 2 < len(seen) < 8 and seen[:-1] == sorted(seen[:-1], reverse=True)       # gets shakier each time
    assert g.done and g.lives == 3
    assert all(s.y > 0 for s in g.stack[-3:]) and max(s.y for s in g.stack) < 3 * B.CELL     # lies on the ground
    g = TowerGame()
    for i in range(12):
        tower_drop(g, .08 if i % 2 else -.08)       # crooked, but left and right even out
    assert g.collapsed is None and len(g.stack) == 12


def test_collapse_waits_before_the_round_ends_and_blocks_grabbing():
    g = TowerGame()
    tower_drop(g, 0); tower_drop(g, 0)
    g.held = g.blocks[0]
    g.held.x, g.held.y = g.top_x + .2, .5
    g._release()
    for _ in range(12):
        g.step(1 / 30)
    assert g.collapsed is not None and not g.done
    g.command((.2, .9), True)
    assert g.held is None


def test_tower_keeps_growing_stays_in_reach_and_reaches_goals():
    g = TowerGame()
    g.lives = 1
    for i in range(60):
        tower_drop(g, 0 if i % 3 else .03)      # wanders a little to the right all the time
        assert g.collapsed is None, i
        assert g.landing_y < 5 * B.CELL and abs(g.top_x - T.BASE_X) < .12
    assert len(g.stack) == 60 and g.goals == 5
    assert g.lives == 3                         # won back at the goals
    assert g.news[0] == "Deeper into space" and g.next_goal[0] == 70
    swings = []
    for _ in range(200):
        g.step(1 / 30)
        swings.append(g.top_x)
    assert .05 < max(swings) - min(swings) < .12        # wind up here
    # Pull it down: every floor ends on the ground, and the camera goes there too.
    g.held = g.blocks[0]
    g.held.x, g.held.y = g.top_x + .14, .9
    g._release()
    for _ in range(240):
        g.step(1 / 30)
    assert g.done and g.height == 60 and g.view == pytest.approx(-g.sink)
    assert max(s.y for s in g.stack) + g.sink < 3 * B.CELL


@pytest.mark.parametrize("floors", [0, 12, 20, 32, 50])
def test_scenery_paints_at_every_height(floors, tmp_path):
    app = QApplication.instance() or QApplication([])
    class Tr(QObject):
        updated = Signal(object, QImage)
        failed = Signal(str)
        def start(self): pass
        def stop(self): pass
        dark = False
        def next_camera(self): self.switched = True
    w = GameWindow(Tr())
    w.resize(1280, 700)
    w.timer.stop()
    w.open_tower()
    for i in range(floors):
        tower_drop(w.robot, .04 if i % 4 == 0 else -.04 if i % 4 == 2 else 0)
    assert len(w.robot.stack) == floors
    w.grab().save(str(tmp_path / f"high{floors}.png"))
    if floors == 20:
        g = w.robot
        g.held = g.blocks[0]; g.held.x, g.held.y = g.top_x + .19, .9; g._release()
        for _ in range(38):
            g.step(1 / 30)
        w.grab().save(str(tmp_path / "bigfall.png"))


def test_puzzle_is_judged_only_after_the_last_brick():
    g = B.PuzzleGame(0, 1)                      # red, yellow, blue from the ground up
    red, yellow, blue = (next(b for b in g.blocks if b.color == c) for c in "RYB")
    def drop(b, col, zone="build"):
        g.held = b
        b.x = B.ZONES[zone] + (col + 1) * B.CELL
        g._release()
    drop(red, 1)
    drop(blue, 1)                               # yellow should be here, but nothing is said yet
    assert not g.failed and g.praise[0] == "Perfect!" and g.used == 2
    drop(yellow, 1)
    assert g.failed and not g.done and len(g.wrong_bricks()) == 2
    g.undo()
    assert not g.failed and g.used == 2
    g.undo()
    drop(yellow, 1); drop(blue, 1)
    assert g.done and not g.failed and g.score == 100 + 100 + 150


def test_wrong_message_on_screen(tmp_path):
    app = QApplication.instance() or QApplication([])
    class Tr(QObject):
        updated = Signal(object, QImage)
        failed = Signal(str)
        def start(self): pass
        def stop(self): pass
        dark = False
        def next_camera(self): self.switched = True
    w = GameWindow(Tr(), level=3)
    w.resize(1280, 700)
    w.timer.stop()
    g = w.robot
    def drop(color, width, col):
        g.held = next(b for b in g.blocks if b.zone == "supply" and (b.color, b.width) == (color, width))
        g.held.x = B.ZONES["build"] + (col + width / 2) * B.CELL
        g._release()
        for _ in range(60):
            g.step(1 / 30)
    drop("O", 1, 0); drop("W", 2, 1); drop("O", 1, 3); drop("R", 2, 0)
    assert not g.failed
    w.grab().save(str(tmp_path / "wrong.png"))
    drop("O", 2, 2); drop("O", 2, 0); drop("R", 2, 2); drop("R", 2, 1)
    assert g.failed
    w.grab().save(str(tmp_path / "failed.png"))


def test_hand_is_in_charge_and_status_tells_what_the_camera_sees(tmp_path):
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtTest import QTest
    app = QApplication.instance() or QApplication([])
    class Tr(QObject):
        updated = Signal(object, QImage)
        failed = Signal(str)
        dark = False
        def start(self): pass
        def stop(self): pass
        def next_camera(self): self.switched = True
    tr = Tr()
    w = GameWindow(tr)
    w.resize(1280, 700)
    w.timer.stop()
    w.show()
    cam = QImage(640, 480, QImage.Format_RGB888)
    cam.fill(0x667788)
    assert "Starting" in w._hand_status()[0]
    tr.failed.emit("No camera found.")
    assert "No camera found" in w._hand_status()[0]
    w.grab().save(str(tmp_path / "nocam.png"))
    e = GestureEngine()
    tr.updated.emit(e.update(None, ASPECT, 0), cam)
    assert "No hand" in w._hand_status()[0] and not w.error         # recovered by itself
    tr.updated.emit(e.update(hand("open", .3, .7), ASPECT, .1), cam)
    assert w._hand_status()[0] == "Hand: open"
    w.grab().save(str(tmp_path / "menu2.png"))
    w.open_tower()
    before = w.robot.target
    QTest.mouseMove(w, QPointF(300, 300).toPoint()); QTest.mouseMove(w, QPointF(700, 400).toPoint())
    assert w.robot.target == before                                 # the mouse does not disturb the hand
    tr.updated.emit(e.update(hand("open", .9, .2), ASPECT, .2), cam)
    assert w.robot.target != before
    w.grab().save(str(tmp_path / "play2.png"))
    QTest.keyClick(w, Qt.Key_M); QTest.mouseMove(w, QPointF(500, 350).toPoint())
    assert w.mouse_on
    QTest.keyClick(w, Qt.Key_C)
    assert tr.switched


def test_signs_start_games_restart_and_go_to_the_menu(tmp_path):
    app = QApplication.instance() or QApplication([])
    class Tr(QObject):
        updated = Signal(object, QImage)
        failed = Signal(str)
        dark = False
        def start(self): pass
        def stop(self): pass
    w = GameWindow(Tr())
    w.resize(1280, 700)
    w.timer.stop()
    e, t, cam = GestureEngine(), 0.0, QImage(64, 48, QImage.Format_RGB888)
    cam.fill(0x667788)
    def sign(pose, seconds=1.3):
        nonlocal t
        for name, secs in ((pose, seconds), ("open", .4)):
            for _ in range(round(secs * 30)):
                t += 1 / 30
                w.tracker.updated.emit(e.update(hand(name), ASPECT, t), cam)
    sign("three")
    assert w.mode == "menu"
    sign("point")
    assert w.mode == "tower"
    w.robot.score = 500
    sign("three", .7)
    assert w.robot.score == 500                 # too short: nothing happens
    sign("three")
    assert w.mode == "tower" and w.robot.score == 0
    sign("rock")
    assert w.mode == "menu"
    sign("peace")
    assert w.mode == "puzzle" and w.robot.level == 0 and not w.hint
    sign("peace")
    assert w.hint
    w.open_level(2)
    sign("three")
    assert w.mode == "puzzle" and w.robot.level == 0
    sign("rock")
    assert w.mode == "menu"
