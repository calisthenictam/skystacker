import pytest

from skystacker import robot_arm as R


@pytest.mark.parametrize("x,y", [(.4, .1), (.8, .9), (1.3, .07), (1.6, .3), (1, 1.3)])
def test_inverse_matches_forward(x, y):
    assert R.forward(*R.inverse(x, y))[1] == pytest.approx((x, y), abs=1e-6)


def test_unreachable_target_is_safe():
    q = R.inverse(9, 9)
    assert R.forward(*q)[1][0] < 2


def test_joint_speed_limit_and_stop_when_hand_is_lost():
    r = R.Robot()
    r.command((1, 1), False)
    before = r.q
    r.step(.01)
    assert max(abs(a - b) for a, b in zip(r.q, before)) <= R.MAX_SPEED * .01 + 1e-9
    r.command(None, False)
    q = r.q
    r.step(.05)
    assert r.q == pytest.approx(q, abs=1e-6)
