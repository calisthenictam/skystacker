import pytest
from skystacker.gestures import GestureEngine, HandPicker, classify_pose
from fakehand import ASPECT, hand


def run(engine, pose, seconds, t, a=(.5, .5), b=None):
    b, out, n = b or a, [], round(seconds * 30)
    for i in range(n):
        k = (i + 1) / n
        lm = None if pose is None else hand(pose, a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
        t += 1 / 30
        out.append(engine.update(lm, ASPECT, t))
    return out, t


def events(states):
    return [s.event for s in states if s.event]


@pytest.mark.parametrize("pose,want", [("open", None), ("pinch", None), ("point", "one"), ("peace", "peace"), ("three", "three"), ("rock", "rock"),
                                       ("fist", "fist"), ("thumb", "thumb")])
def test_pose(pose, want):
    assert classify_pose([(x * ASPECT, y) for x, y in hand(pose)]) == want


def test_pinch_carry_and_release():
    e = GestureEngine()
    _, t = run(e, "open", .5, 0, (.2, .2))
    a, t = run(e, "pinch", 1, t, (.2, .2), (.8, .7))
    b, t = run(e, "pinch", .4, t, (.8, .7))
    c, t = run(e, "open", .3, t, (.8, .7))
    assert events(a + b + c) == ["down", "up"]
    assert b[-1].pos == pytest.approx((.8, .7), abs=.01)


def test_hold_fires_once_until_let_go():
    e = GestureEngine()
    a, t = run(e, "peace", 3, 0)
    assert [s.fired for s in a if s.fired] == ["peace"]
    _, t = run(e, "open", .5, t)
    b, t = run(e, "peace", 1, t)
    assert [s.fired for s in b if s.fired] == ["peace"]


def test_short_peace_does_not_fire():
    a, _ = run(GestureEngine(), "peace", .4, 0)
    assert not any(s.fired for s in a)


def test_short_dropout_keeps_drag_but_long_loss_ends_it():
    e = GestureEngine()
    _, t = run(e, "pinch", .5, 0)
    a, t = run(e, None, .15, t)
    assert events(a) == [] and a[-1].pinching
    b, t = run(e, None, .5, t)
    assert events(b) == ["up"] and not b[-1].present


def test_closing_into_fist_cancels_instead_of_drawing():
    e = GestureEngine()
    _, t = run(e, "open", .3, 0)
    a, t = run(e, "pinch", .1, t)
    b, t = run(e, "fist", 1, t)
    assert events(a + b) == ["down", "cancel"]
    assert [s.fired for s in b if s.fired] == ["fist"]


def test_picker_stays_with_the_working_hand():
    p, left, right = HandPicker(), hand("open", .1, .9), hand("point", .8, .3)
    assert p.pick([left, right], 0) is right                # the raised one
    assert p.pick([right, left], .1) is right               # order does not matter
    assert p.pick([left], .2) is None                       # brief dropout: do not jump over
    assert p.pick([left, right], .3) is right
    assert p.pick([left], .9) is left                       # really gone: take the other


def test_picker_changes_over_when_the_hand_is_put_down():
    p, up, down = HandPicker(), hand("open", .2, .3), hand("open", .8, .3)
    assert p.pick([down], 0) is down
    low = [(x, y + .55) for x, y in down]
    mid = [(x, y + .28) for x, y in down]
    p.pick([mid], .1)
    got = [p.pick([low, up], .2 + i / 10) for i in range(9)]
    assert got[0] is low and got[-1] is up
