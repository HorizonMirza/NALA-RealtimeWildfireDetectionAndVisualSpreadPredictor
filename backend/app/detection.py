"""Helpers shared by the API and the video export: class names, wind values and box tracking."""

import math
from typing import Any, Dict, Optional, Set

from app.spread_tracker import classify_wind_strength

Box = tuple[float, float, float, float]


def vector_to_wind(vx: Optional[float], vy: Optional[float]) -> Dict[str, Any]:
    if vx is None or vy is None:
        return {
            "directionLabel": "N",
            "degrees": 0,
            "speedKmh": 0,
            "spreadRisk": "LOW",
            "known": False,
        }
    mag = math.hypot(vx, vy)
    # Canvas coords: +x is East (90°), +y is South (180°), -y is North (0°)
    deg = (math.degrees(math.atan2(vy, vx)) + 90.0) % 360.0
    cardinals = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    direction = cardinals[int(round(deg / 45.0)) % 8]
    speed_kmh = max(1, min(60, int(round(mag * 6.0))))
    strength = classify_wind_strength(mag)
    spread_risk = "EXTREME" if strength == "Strong" else "HIGH" if strength == "Moderate" else "MODERATE"
    return {
        "directionLabel": direction,
        "degrees": int(round(deg)),
        "speedKmh": speed_kmh,
        "spreadRisk": spread_risk,
        "known": True,
    }


def normalize_class(raw_name: str) -> str:
    lower = raw_name.strip().lower()
    if "fire" in lower or "flame" in lower:
        return "fire"
    return "smoke"


def box_iou(a: tuple, b: tuple) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter <= 0.0:
        return 0.0
    area_a = max(1.0, (ax2 - ax1) * (ay2 - ay1))
    area_b = max(1.0, (bx2 - bx1) * (by2 - by1))
    return inter / (area_a + area_b - inter)


class IouTracker:
    """Gives boxes a stable ID by matching them to the previous frame."""

    MIN_IOU = 0.20

    def __init__(self):
        self._previous: Dict[int, Box] = {}
        self._current: Dict[int, Box] = {}
        self._used: Set[int] = set()
        self._next_id = 1

    def start_frame(self):
        self._previous, self._current, self._used = self._current, {}, set()

    def assign(self, box: Box) -> int:
        best_id, best_iou = None, self.MIN_IOU
        for track_id, previous_box in self._previous.items():
            if track_id in self._used:
                continue
            overlap = box_iou(box, previous_box)
            if overlap > best_iou:
                best_id, best_iou = track_id, overlap

        if best_id is None:
            best_id = self._next_id
            self._next_id += 1
        else:
            self._used.add(best_id)
        self._current[best_id] = box
        return best_id
