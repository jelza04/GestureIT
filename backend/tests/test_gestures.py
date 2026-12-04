from types import SimpleNamespace as P
from app.vision.gestures import GestureConfig, GestureEngine, classify


def test_v_sign_is_two():
    assert classify([False, True, True, False, False]) == "TWO"


def test_fist_ignores_the_thumb():
    assert classify([True, False, False, False, False]) == "FIST"


def test_open_palm():
    assert classify([True, True, True, True, True]) == "OPEN_PALM"


def fake_open_hand(x):
    """21 landmarks of an open hand whose wrist is at horizontal position x."""
    lm = [P(x=x, y=0.6) for _ in range(21)]
    for tip, joint in ((8, 6), (12, 10), (16, 14), (20, 18)):
        lm[joint] = P(x=x, y=0.45)
        lm[tip] = P(x=x, y=0.30)
    lm[17] = P(x=x + 0.05, y=0.55)
    lm[3] = P(x=x - 0.05, y=0.55)
    lm[4] = P(x=x - 0.10, y=0.50)
    return lm


def test_swipe_right_survives_two_lost_frames():
    engine = GestureEngine(GestureConfig())
    t, fired = 10.0, []
    for x in [0.30, 0.33, 0.36, None, None, 0.45, 0.50]:
        t += 0.04
        if x is None:
            engine.reset()          # hand lost for a frame (motion blur)
            continue
        fired += engine.update(fake_open_hand(x), t)
    assert fired == [("NEXT", None, "SWIPE_RIGHT")]