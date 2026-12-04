"""Draws the visual feedback that turns an input frame into an output image."""
import cv2

from .gestures import FINGER_NAMES, INDEX_TIP, THUMB_TIP, WRIST

HAND_CONNECTIONS = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8),
                    (5, 9), (9, 10), (10, 11), (11, 12), (9, 13), (13, 14), (14, 15),
                    (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)]
TIPS = (4, 8, 12, 16, 20)
FONT = cv2.FONT_HERSHEY_SIMPLEX

ACTION_LABELS = {"PLAY_PAUSE": "PLAY / PAUSE", "NEXT": "NEXT TRACK", "PREVIOUS": "PREVIOUS TRACK",
                 "MUTE": "MUTE", "VOLUME": "VOLUME", "NONE": "NO ACTION", "CAPTURE": "CAPTURE"}


def _scale(frame) -> float:
    return max(frame.shape[1] / 960, 0.6)


def draw_hand(frame, lm, label_ids: bool = False):
    """Skeleton + 21 landmark dots. Returns pixel coordinates of the landmarks."""
    h, w = frame.shape[:2]
    s = _scale(frame)
    pts = [(int(p.x * w), int(p.y * h)) for p in lm]
    for a, b in HAND_CONNECTIONS:
        cv2.line(frame, pts[a], pts[b], (230, 230, 230), max(1, int(2 * s)))
    for i, pt in enumerate(pts):
        cv2.circle(frame, pt, int((7 if i in TIPS else 4) * s), (0, 200, 255) if i in TIPS else (255, 120, 0), -1)
        if label_ids:
            cv2.putText(frame, str(i), (pt[0] + 6, pt[1] - 6), FONT, 0.4 * s, (255, 255, 255), 1)
    return pts


def _banner(frame, lines, color=(255, 255, 255)):
    s = _scale(frame)
    h = int((22 + 30 * len(lines)) * s)
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (frame.shape[1], h), (25, 25, 25), -1)
    cv2.addWeighted(overlay, 0.65, frame, 0.35, 0, frame)
    for i, text in enumerate(lines):
        cv2.putText(frame, text, (int(14 * s), int((34 + 30 * i) * s)), FONT, 0.75 * s,
                    color if i == 0 else (210, 210, 210), max(1, int(2 * s)))


def draw_live_hud(frame, engine, volume, last_action, last_action_age, fps, pts, paused_control=False):
    """Overlay for the live webcam stream."""
    h, w = frame.shape[:2]
    _banner(frame, [f"Gesture: {engine.gesture}   Fingers: {engine.fingers}"
                    + ("   [commands OFF]" if paused_control else "")])
    cv2.putText(frame, f"{fps:4.1f} FPS", (w - 140, 34), FONT, 0.7, (180, 180, 180), 2)

    # volume bar
    x0, y0, y1 = w - 50, 90, h - 40
    cv2.rectangle(frame, (x0, y0), (x0 + 25, y1), (90, 90, 90), 2)
    if volume is not None:
        fill = int(y1 - (y1 - y0) * volume / 100)
        cv2.rectangle(frame, (x0 + 3, fill), (x0 + 22, y1 - 3), (0, 220, 120), -1)
        cv2.putText(frame, f"{int(volume)}%", (x0 - 22, y0 - 10), FONT, 0.6, (0, 220, 120), 2)

    if pts and engine.hold_progress > 0:   # hold-progress ring around the wrist
        cv2.ellipse(frame, pts[WRIST], (40, 40), -90, 0, int(360 * engine.hold_progress), (0, 255, 255), 4)
    if pts and engine.gesture == "PINCH":
        cv2.line(frame, pts[THUMB_TIP], pts[INDEX_TIP], (0, 220, 120), 3)

    if last_action and last_action_age < 1.5:
        txt = ACTION_LABELS.get(last_action, last_action)
        (tw, _), _ = cv2.getTextSize(txt, FONT, 1.4, 3)
        cv2.putText(frame, txt, ((w - tw) // 2, h - 40), FONT, 1.4, (0, 255, 255), 3)


def draw_analysis(frame, pts, result):
    """Overlay for an uploaded image: finger states, gesture, mapped action."""
    s = _scale(frame)
    action = ACTION_LABELS.get(result["action"], result["action"])
    line2 = "  ".join(f"{n[0]}:{'UP' if c == '1' else 'down'}" for n, c in zip(FINGER_NAMES, result["fingers"]))
    lines = [f"{result['gesture']}  ->  {action}"
             + (f" {result['value']:.0f}%" if result.get("value") is not None else ""), line2]
    _banner(frame, lines, color=(0, 255, 255))
    if pts and result["gesture"] == "PINCH":
        cv2.line(frame, pts[THUMB_TIP], pts[INDEX_TIP], (0, 220, 120), max(2, int(3 * s)))
    if pts:   # green box around the hand
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        pad = int(20 * s)
        cv2.rectangle(frame, (min(xs) - pad, min(ys) - pad), (max(xs) + pad, max(ys) + pad),
                      (0, 220, 120), max(2, int(2 * s)))


def draw_no_hand(frame):
    _banner(frame, ["NO HAND DETECTED", "Show one hand clearly, well lit, fully inside the frame"],
            color=(80, 80, 255))
