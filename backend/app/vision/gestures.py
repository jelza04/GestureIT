"""Gesture recognition: landmarks -> finger states -> gesture -> action.

MediaPipe gives 21 normalised (x, y) landmarks per hand:
    0 wrist | 1-4 thumb | 5-8 index | 9-12 middle | 13-16 ring | 17-20 pinky
"""
import math
from collections import deque
from dataclasses import dataclass

WRIST, THUMB_IP, THUMB_TIP = 0, 3, 4
INDEX_PIP, INDEX_TIP = 6, 8
MIDDLE_MCP, MIDDLE_PIP, MIDDLE_TIP = 9, 10, 12
RING_PIP, RING_TIP = 14, 16
PINKY_MCP, PINKY_PIP, PINKY_TIP = 17, 18, 20

FINGER_NAMES = ("Thumb", "Index", "Middle", "Ring", "Pinky")

# static gesture -> discrete media action
HOLD_ACTIONS = {"OPEN_PALM": "PLAY_PAUSE", "TWO": "NEXT", "THREE": "PREVIOUS", "FIST": "MUTE"}

GESTURE_DESCRIPTIONS = {
    "OPEN_PALM": "all five fingers extended",
    "FIST": "index, middle, ring and pinky folded",
    "PINCH": "only thumb and index extended (pinch pose)",
    "TWO": "index and middle extended (V sign)",
    "THREE": "index, middle and ring extended",
    "NONE": "finger pattern does not match any defined gesture",
}


@dataclass
class GestureConfig:
    hold_s: float = 0.5           # a static gesture must be held this long
    cooldown_s: float = 1.2       # min gap between discrete commands
    still_tol: float = 0.06       # max wrist drift while "holding" (fraction of frame)
    swipe_window_s: float = 0.5   # a swipe must happen within this window
    swipe_min_dx: float = 0.15    # min horizontal travel for a swipe
    swipe_max_dy: float = 0.15    # max vertical travel for a swipe
    pinch_min: float = 0.20       # pinch ratio mapped to 0 % volume
    pinch_max: float = 1.20       # pinch ratio mapped to 100 % volume
    pinch_settle_s: float = 0.15  # pinch must be stable before volume moves
    vol_alpha: float = 0.35       # EMA smoothing factor for volume


def dist(a, b) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)


def fingers_up(lm) -> list[bool]:
    """[thumb, index, middle, ring, pinky] extended?

    Distance tests (not 'tip.y < pip.y') so tilted hands and both left and
    right hands work: a finger is extended when its tip is farther from the
    wrist than its middle joint (PIP). The thumb is extended when its tip is
    farther from the pinky knuckle than its IP joint.
    """
    thumb = dist(lm[THUMB_TIP], lm[PINKY_MCP]) > dist(lm[THUMB_IP], lm[PINKY_MCP]) * 1.1
    others = [dist(lm[tip], lm[WRIST]) > dist(lm[pip], lm[WRIST]) * 1.1
              for tip, pip in ((INDEX_TIP, INDEX_PIP), (MIDDLE_TIP, MIDDLE_PIP),
                               (RING_TIP, RING_PIP), (PINKY_TIP, PINKY_PIP))]
    return [thumb] + others


def classify(f: list[bool]) -> str:
    t, i, m, r, p = f
    if all(f):
        return "OPEN_PALM"
    if not (i or m or r or p):
        return "FIST"
    if t and i and not (m or r or p):
        return "PINCH"
    if i and m and not (r or p):
        return "TWO"
    if i and m and r and not p:
        return "THREE"
    return "NONE"


def fingers_str(f: list[bool]) -> str:
    return "".join("1" if x else "0" for x in f)


def pinch_volume(lm, cfg: GestureConfig) -> tuple[float, float]:
    """Return (ratio, volume%). Thumb-index gap is divided by hand size
    (wrist -> middle knuckle) so the value does not change with camera distance."""
    hand_size = max(dist(lm[WRIST], lm[MIDDLE_MCP]), 1e-6)
    ratio = dist(lm[THUMB_TIP], lm[INDEX_TIP]) / hand_size
    pct = (ratio - cfg.pinch_min) / (cfg.pinch_max - cfg.pinch_min)
    return ratio, min(max(pct, 0.0), 1.0) * 100


def analyze_static(lm, cfg: GestureConfig | None = None) -> dict:
    """Single-image analysis (used by the image-upload feature)."""
    cfg = cfg or GestureConfig()
    f = fingers_up(lm)
    g = classify(f)
    up = [n for n, x in zip(FINGER_NAMES, f) if x] or ["none"]
    result = {"fingers": fingers_str(f), "gesture": g, "action": HOLD_ACTIONS.get(g, "NONE"),
              "value": None}
    if g == "PINCH":
        ratio, vol = pinch_volume(lm, cfg)
        result.update(action="VOLUME", value=round(vol, 1))
        result["explanation"] = (f"Extended fingers: {', '.join(up)} -> {g} ({GESTURE_DESCRIPTIONS[g]}). "
                                 f"Thumb-index gap / hand size = {ratio:.2f}, mapped to volume {vol:.0f}%.")
    else:
        target = HOLD_ACTIONS.get(g)
        result["explanation"] = (f"Extended fingers: {', '.join(up)} -> {g} ({GESTURE_DESCRIPTIONS[g]}). "
                                 + (f"Mapped to action {target}." if target else "No media action is triggered."))
    return result


class GestureEngine:
    """Turns a stream of per-frame landmarks into debounced commands.

    update() returns a list of (action, value, trigger):
        ("PLAY_PAUSE" | "NEXT" | "PREVIOUS" | "MUTE", None, trigger)  discrete
        ("VOLUME", percent, "PINCH")                                    continuous
    """

    def __init__(self, cfg: GestureConfig):
        self.cfg = cfg
        self.candidate = "NONE"
        self.candidate_since = 0.0
        self.fired = False
        self.last_action_t = -1e9
        self.wrist_hist: deque = deque()
        self.volume: float | None = None
        self.gesture = "NONE"
        self.fingers = "00000"
        self.hold_progress = 0.0

    def reset(self):
        # wrist_hist is kept: a fast swipe often blurs the hand for a frame or two, and
        # clearing it here made swipes almost impossible. Old points expire by time anyway.
        self.candidate, self.fired, self.gesture, self.hold_progress = "NONE", False, "NONE", 0.0
        self.fingers = "00000"

    def cooldown_remaining(self, now: float) -> float:
        return max(0.0, self.cfg.cooldown_s - (now - self.last_action_t))

    def _is_still(self) -> bool:
        xs = [x for _, x, _ in self.wrist_hist]
        ys = [y for _, _, y in self.wrist_hist]
        tol = self.cfg.still_tol
        return bool(xs) and (max(xs) - min(xs)) < tol and (max(ys) - min(ys)) < tol

    def update(self, lm, now: float):
        c = self.cfg
        f = fingers_up(lm)
        g = classify(f)
        self.gesture, self.fingers = g, fingers_str(f)

        if g != self.candidate:
            self.candidate, self.candidate_since, self.fired = g, now, False
        held_for = now - self.candidate_since

        w = lm[WRIST]
        self.wrist_hist.append((now, w.x, w.y))
        while self.wrist_hist and now - self.wrist_hist[0][0] > c.swipe_window_s:
            self.wrist_hist.popleft()

        cooled = self.cooldown_remaining(now) == 0

        # 1) swipe - checked first so a moving palm is never read as "held"
        if cooled and len(self.wrist_hist) >= 3 and g != "PINCH":
            dx = w.x - self.wrist_hist[0][1]
            dy = w.y - self.wrist_hist[0][2]
            if abs(dx) > c.swipe_min_dx and abs(dy) < c.swipe_max_dy:
                self.last_action_t, self.fired, self.hold_progress = now, True, 0.0
                self.wrist_hist.clear()
                return [("NEXT", None, "SWIPE_RIGHT") if dx > 0 else ("PREVIOUS", None, "SWIPE_LEFT")]

        # 2) continuous volume
        if g == "PINCH" and held_for >= c.pinch_settle_s:
            _, target = pinch_volume(lm, c)
            self.volume = target if self.volume is None else self.volume + c.vol_alpha * (target - self.volume)
            self.hold_progress = 0.0
            return [("VOLUME", self.volume, "PINCH")]

        # 3) discrete hold gestures (stillness + cooldown)
        if g in HOLD_ACTIONS and not self.fired:
            self.hold_progress = min(held_for / c.hold_s, 1.0)
            if held_for >= c.hold_s and cooled and self._is_still():
                self.fired, self.last_action_t, self.hold_progress = True, now, 0.0
                return [(HOLD_ACTIONS[g], None, g)]
        else:
            self.hold_progress = 0.0
        return []
