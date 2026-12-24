"""
Camera-motion compensation, fire tracking, wind estimation and spread prediction.

Everything here works in image space. Angles are clockwise from the top of the frame;
`direction_label` turns them into compass points once the camera heading is known.
Only OpenCV and NumPy are needed, so this module can be tested without the YOLO weights.
"""

import math
from collections import deque
from dataclasses import dataclass, replace
from typing import Any, Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np

EXPANDING_GROWTH_PCT = 10.0  # Area growth over the window that counts as "Expanding"
MIN_SPREAD_MAGNITUDE = 0.1  # px/frame; below this the direction is only box jitter
MIN_FIRE_HISTORY = 4  # Frames needed before box displacement says anything about movement
WIND_SMOOTHING_FRAMES = 15
MAX_MISSED_FRAMES = 10  # A track survives this many frames without a detection

ANALYSIS_WIDTH = 640  # Wider frames are scaled down, so speeds do not depend on the resolution
MIN_BACKGROUND_POINTS = 12
MIN_BACKGROUND_INLIERS = 0.5
MIN_CAMERA_SHIFT = 0.3  # px; smaller shifts are estimation noise on a still camera

IDENTITY = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])

Vector = Tuple[float, float]
Box = Tuple[float, float, float, float]

COMPASS_LABELS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
SCREEN_LABELS = ("UP", "UP-RIGHT", "RIGHT", "DOWN-RIGHT", "DOWN", "DOWN-LEFT", "LEFT", "UP-LEFT")


def direction_label(degrees: float, heading: Optional[float] = None) -> str:
    """Compass point when the camera heading is known, otherwise the direction on screen."""
    labels = SCREEN_LABELS if heading is None else COMPASS_LABELS
    return labels[int(((degrees + (heading or 0.0)) % 360.0) / 45.0 + 0.5) % 8]


def classify_wind_strength(mag: float) -> str:
    if mag < 1.0:
        return "Calm"
    elif mag < 3.0:
        return "Moderate"
    return "Strong"


def box_iou(a: Box, b: Box) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    inter = max(0.0, min(ax2, bx2) - max(ax1, bx1)) * max(0.0, min(ay2, by2) - max(ay1, by1))
    if inter <= 0.0:
        return 0.0
    area_a = max(1.0, (ax2 - ax1) * (ay2 - ay1))
    area_b = max(1.0, (bx2 - bx1) * (by2 - by1))
    return inter / (area_a + area_b - inter)


# --- Camera motion ---------------------------------------------------------------------


def estimate_camera_motion(prev_gray, curr_gray, moving_boxes: Sequence[Box]) -> np.ndarray:
    """
    2x3 transform that maps background points of the previous frame onto the current one.

    Fire and smoke boxes are masked out so that only the scenery is measured. Returns the
    identity (camera treated as still) when the background has too little texture.
    """
    if prev_gray is None or prev_gray.shape != curr_gray.shape:
        return IDENTITY.copy()

    pad = 4
    mask = np.full(prev_gray.shape, 255, dtype=np.uint8)
    for x1, y1, x2, y2 in moving_boxes:
        mask[max(0, int(y1) - pad) : max(0, int(y2) + pad), max(0, int(x1) - pad) : max(0, int(x2) + pad)] = 0

    points = cv2.goodFeaturesToTrack(prev_gray, maxCorners=300, qualityLevel=0.01, minDistance=8, mask=mask)
    if points is None or len(points) < MIN_BACKGROUND_POINTS:
        return IDENTITY.copy()
    moved, status, _ = cv2.calcOpticalFlowPyrLK(prev_gray, curr_gray, points, None, winSize=(21, 21), maxLevel=3)
    if moved is None:
        return IDENTITY.copy()
    ok = status.ravel() == 1
    if int(ok.sum()) < MIN_BACKGROUND_POINTS:
        return IDENTITY.copy()

    matrix, inliers = cv2.estimateAffinePartial2D(
        points[ok], moved[ok], method=cv2.RANSAC, ransacReprojThreshold=1.5
    )
    if matrix is None or inliers is None or float(inliers.mean()) < MIN_BACKGROUND_INLIERS:
        return IDENTITY.copy()

    matrix = matrix.astype(np.float64)
    h, w = curr_gray.shape[:2]
    corners = np.array([[0, 0], [w, 0], [0, h], [w, h]], dtype=np.float64)
    shift = np.abs(corners @ matrix[:, :2].T + matrix[:, 2] - corners).max()
    return matrix if shift >= MIN_CAMERA_SHIFT else IDENTITY.copy()


def is_identity(matrix: np.ndarray) -> bool:
    return bool(np.array_equal(matrix, IDENTITY))


def _transform_point(matrix: np.ndarray, x: float, y: float) -> Vector:
    return (
        float(matrix[0, 0] * x + matrix[0, 1] * y + matrix[0, 2]),
        float(matrix[1, 0] * x + matrix[1, 1] * y + matrix[1, 2]),
    )


def _transform_box(matrix: np.ndarray, box: Box) -> Box:
    x1, y1, x2, y2 = box
    corners = [_transform_point(matrix, x, y) for x, y in ((x1, y1), (x2, y1), (x1, y2), (x2, y2))]
    xs, ys = [c[0] for c in corners], [c[1] for c in corners]
    return min(xs), min(ys), max(xs), max(ys)


# --- Wind and spread -------------------------------------------------------------------


def estimate_smoke_wind(prev_gray, curr_gray, smoke_boxes: Sequence[Box]) -> Optional[Vector]:
    """Apparent wind (vx, vy) in px/frame from optical flow inside the smoke boxes."""
    if prev_gray is None or prev_gray.shape != curr_gray.shape or not smoke_boxes:
        return None

    h, w = curr_gray.shape[:2]
    vx_samples, vy_samples = [], []

    for box in smoke_boxes:
        x1, y1, x2, y2 = (int(v) for v in box)
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        if x2 - x1 < 16 or y2 - y1 < 16:
            continue

        flow = cv2.calcOpticalFlowFarneback(
            prev_gray[y1:y2, x1:x2], curr_gray[y1:y2, x1:x2], None, 0.5, 3, 15, 3, 5, 1.2, 0
        )
        # Ignore static background pixels inside the box corners
        moving = np.hypot(flow[..., 0], flow[..., 1]) > 0.5
        if np.any(moving):
            vx_samples.append(float(np.median(flow[..., 0][moving])))
            vy_samples.append(float(np.median(flow[..., 1][moving])))

    if not vx_samples:
        return None
    return float(np.median(vx_samples)), float(np.median(vy_samples))


def fire_velocity(history) -> Optional[Vector]:
    """Mean fire-box displacement (vx, vy) in px/frame over a history of (xc, yc, area, frame)."""
    if len(history) < 2:
        return None
    x0, y0, _, f0 = history[0]
    x1, y1, _, f1 = history[-1]
    return (x1 - x0) / (f1 - f0), (y1 - y0) / (f1 - f0)


def area_growth_percent(history) -> float:
    a0, a1 = history[0][2], history[-1][2]
    return ((a1 - a0) / max(a0, 1.0)) * 100.0


def fuse_spread_vector(fire_vec: Optional[Vector], wind_vec: Optional[Vector], alpha: float) -> Optional[Vector]:
    """
    Blend apparent wind and fire momentum: alpha * wind + (1 - alpha) * fire.

    A source that is not available is left out and the other is used on its own.
    Returns None when no spread direction can be inferred.
    """
    alpha = min(1.0, max(0.0, alpha))
    sources = [(v, k) for v, k in ((wind_vec, alpha), (fire_vec, 1.0 - alpha)) if v is not None and k > 0.0]
    if not sources:
        return None
    total = sum(k for _, k in sources)
    vx = sum(v[0] * k for v, k in sources) / total
    vy = sum(v[1] * k for v, k in sources) / total
    if math.hypot(vx, vy) < MIN_SPREAD_MAGNITUDE:
        return None
    return vx, vy


def vector_to_wind(vec: Optional[Vector]) -> Dict[str, Any]:
    if vec is None:
        return {"degrees": 0, "speedKmh": 0, "spreadRisk": "LOW", "known": False}
    vx, vy = vec
    mag = math.hypot(vx, vy)
    strength = classify_wind_strength(mag)
    return {
        # Image coordinates: +x is right (90°), +y is down (180°), -y is up (0°)
        "degrees": int(round(math.degrees(math.atan2(vy, vx)) + 90.0)) % 360,
        "speedKmh": max(1, min(60, int(round(mag * 6.0)))),
        "spreadRisk": "EXTREME" if strength == "Strong" else "HIGH" if strength == "Moderate" else "MODERATE",
        "known": True,
    }


def vector_to_spread(vec: Optional[Vector]) -> Optional[Dict[str, Any]]:
    """Predicted spread of one fire in the same units as the wind, or None if unknown."""
    if vec is None:
        return None
    wind = vector_to_wind(vec)
    return {"degrees": wind["degrees"], "speedKmh": wind["speedKmh"]}


# --- Per-stream state ------------------------------------------------------------------


@dataclass
class Detection:
    cls_type: str  # "fire" or "smoke"
    box: Box
    score: float
    track_id: Optional[int] = None  # Assigned by the engine unless a tracker already did


@dataclass
class TrackedDetection:
    cls_type: str
    box: Box
    score: float
    track_id: int
    growth_pct: Optional[float] = None  # None until a fire has enough history
    spread: Optional[Vector] = None

    @property
    def expanding(self) -> bool:
        return self.growth_pct is not None and self.growth_pct > EXPANDING_GROWTH_PCT


@dataclass
class _Track:
    cls_type: str
    box: Box
    last_seen: int


@dataclass
class FrameAnalysis:
    detections: List[TrackedDetection]
    wind: Optional[Vector]
    camera_motion: np.ndarray  # Previous -> current frame, at the analysis scale


class SpreadEngine:
    """
    Tracks fires and wind over one video stream, with the camera's own movement removed.

    Boxes go in and come out in frame pixels. Wind and spread vectors are in px/frame of a
    frame scaled down to ANALYSIS_WIDTH.
    """

    def __init__(self) -> None:
        self._prev_gray = None
        self._prev_moving_boxes: List[Box] = []
        self._tracks: Dict[int, _Track] = {}
        self._histories: Dict[int, deque] = {}
        self._wind: deque = deque(maxlen=WIND_SMOOTHING_FRAMES)
        self._next_id = 1
        self._frame = -1

    def update(self, gray, detections: Sequence[Detection], window_frames: int, alpha: float) -> FrameAnalysis:
        self._frame += 1
        h, w = gray.shape[:2]
        scale = min(1.0, ANALYSIS_WIDTH / w)
        if scale < 1.0:
            gray = cv2.resize(gray, (ANALYSIS_WIDTH, max(1, round(h * scale))), interpolation=cv2.INTER_AREA)
            detections = [replace(d, box=tuple(v * scale for v in d.box)) for d in detections]

        motion = estimate_camera_motion(self._prev_gray, gray, self._prev_moving_boxes)
        self._stabilise(motion)

        smoke_boxes = [d.box for d in detections if d.cls_type == "smoke"]
        wind_sample = estimate_smoke_wind(self._aligned_previous(motion), gray, smoke_boxes)
        if wind_sample is not None:
            self._wind.append(wind_sample)
        wind = tuple(float(v) for v in np.mean(self._wind, axis=0)) if self._wind else None

        tracked = self._assign_tracks(detections)
        for det in tracked:
            if det.cls_type == "fire":
                self._update_fire(det, window_frames, wind, alpha)

        self._prev_gray = gray
        self._prev_moving_boxes = [d.box for d in detections]
        for det in tracked:
            det.box = tuple(v / scale for v in det.box)
        return FrameAnalysis(tracked, wind, motion)

    def _stabilise(self, motion: np.ndarray) -> None:
        """Carry stored positions into the current frame's coordinates."""
        if is_identity(motion):
            return
        zoom = abs(float(np.linalg.det(motion[:, :2])))
        for track in self._tracks.values():
            track.box = _transform_box(motion, track.box)
        for tid, history in self._histories.items():
            self._histories[tid] = deque(
                ((*_transform_point(motion, x, y), area * zoom, frame) for x, y, area, frame in history),
                maxlen=history.maxlen,
            )

    def _aligned_previous(self, motion: np.ndarray):
        if self._prev_gray is None or is_identity(motion):
            return self._prev_gray
        h, w = self._prev_gray.shape[:2]
        return cv2.warpAffine(self._prev_gray, motion, (w, h), borderMode=cv2.BORDER_REPLICATE)

    def _assign_tracks(self, detections: Sequence[Detection]) -> List[TrackedDetection]:
        tracked: List[TrackedDetection] = []
        used = {d.track_id for d in detections if d.track_id is not None}
        for det in detections:
            track_id = det.track_id
            if track_id is None:
                best_iou = 0.20
                for prev_id, track in self._tracks.items():
                    if prev_id in used or track.cls_type != det.cls_type:
                        continue
                    overlap = box_iou(det.box, track.box)
                    if overlap > best_iou:
                        best_iou, track_id = overlap, prev_id
            if track_id is None:
                track_id = self._next_id
            self._next_id = max(self._next_id, track_id + 1)
            used.add(track_id)
            self._tracks[track_id] = _Track(det.cls_type, det.box, self._frame)
            tracked.append(TrackedDetection(det.cls_type, det.box, det.score, track_id))
        oldest = self._frame - MAX_MISSED_FRAMES
        self._tracks = {tid: track for tid, track in self._tracks.items() if track.last_seen >= oldest}
        self._histories = {tid: h for tid, h in self._histories.items() if tid in self._tracks}
        return tracked

    def _update_fire(self, det: TrackedDetection, window_frames: int, wind: Optional[Vector], alpha: float) -> None:
        window = max(5, window_frames)
        history = self._histories.get(det.track_id)
        if history is None or history.maxlen != window:
            history = deque(history or (), maxlen=window)
            self._histories[det.track_id] = history
        x1, y1, x2, y2 = det.box
        history.append(((x1 + x2) / 2.0, (y1 + y2) / 2.0, (x2 - x1) * (y2 - y1), self._frame))

        fire_vec = None
        if len(history) >= MIN_FIRE_HISTORY:
            det.growth_pct = area_growth_percent(history)
            fire_vec = fire_velocity(history)
        det.spread = fuse_spread_vector(fire_vec, wind, alpha)
