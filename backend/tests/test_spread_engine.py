import cv2
import pytest

from app.spread_engine import (
    Detection,
    SpreadEngine,
    direction_label,
    fuse_spread_vector,
    vector_to_wind,
)

from .conftest import make_texture

W, H = 640, 360
SMOKE = (60, 60, 260, 220)


def run_scene(camera=(0, 0), smoke=(0, 0), fire=(0, 0), frames=20, scale=1, alpha=0.7, window=10):
    """
    Renders a textured ground seen by a moving camera, with a smoke patch and a fire box that
    move over the ground, and returns the engine's last analysis. Speeds are px/frame on the
    ground; a camera moving right makes everything on screen move left.
    """
    ground, plume = make_texture(seed=1), make_texture(seed=2)
    engine = SpreadEngine()
    result = None
    for i in range(frames):
        cx, cy = 380 + camera[0] * i, 170 + camera[1] * i
        frame = ground[cy : cy + H, cx : cx + W].copy()
        x1, y1, x2, y2 = SMOKE
        ox, oy = x1 - camera[0] * i, y1 - camera[1] * i
        sx, sy = 400 - smoke[0] * i, 200 - smoke[1] * i
        patch = plume[sy : sy + y2 - y1, sx : sx + x2 - x1]
        fx1, fy1, fx2, fy2 = max(0, ox), max(0, oy), min(W, ox + x2 - x1), min(H, oy + y2 - y1)
        frame[fy1:fy2, fx1:fx2] = patch[fy1 - oy : fy2 - oy, fx1 - ox : fx2 - ox]
        fire_x, fire_y = 400 + (fire[0] - camera[0]) * i, 200 + (fire[1] - camera[1]) * i
        boxes = [(fx1, fy1, fx2, fy2), (fire_x, fire_y, fire_x + 50, fire_y + 50)]
        if scale != 1:
            frame = cv2.resize(frame, None, fx=scale, fy=scale)
            boxes = [tuple(v * scale for v in b) for b in boxes]
        dets = [Detection("smoke", boxes[0], 0.8), Detection("fire", boxes[1], 0.9)]
        result = engine.update(frame, dets, window, alpha)
    return result


def fire_of(result):
    return next(d for d in result.detections if d.cls_type == "fire")


def test_static_camera_reports_smoke_drift():
    result = run_scene(smoke=(2, 0))
    assert result.wind == pytest.approx((2, 0), abs=0.5)


def test_camera_movement_counts_as_wind():
    # Wanted behaviour: a camera panning right makes still smoke drift left, and that is reported
    assert run_scene(camera=(4, 0)).wind == pytest.approx((-4, 0), abs=0.7)


def test_speeds_do_not_depend_on_resolution():
    assert run_scene(smoke=(2, 0), scale=2).wind == pytest.approx(run_scene(smoke=(2, 0)).wind, abs=0.4)


def test_boxes_come_back_in_frame_pixels():
    assert fire_of(run_scene(scale=2)).box == pytest.approx((800, 400, 900, 500))


def test_track_survives_a_short_detection_gap():
    engine, frame = SpreadEngine(), make_texture()[:H, :W]
    fire = [Detection("fire", (100, 100, 150, 150), 0.9)]
    first = engine.update(frame, fire, 10, 0.7).detections[0].track_id
    for _ in range(5):
        engine.update(frame, [], 10, 0.7)
    assert engine.update(frame, fire, 10, 0.7).detections[0].track_id == first
    for _ in range(15):
        engine.update(frame, [], 10, 0.7)
    assert engine.update(frame, fire, 10, 0.7).detections[0].track_id != first


def test_alpha_is_the_weight_of_the_wind():
    fire, wind = (-4.0, 0.0), (3.0, 0.0)
    assert fuse_spread_vector(fire, wind, 0.0) == fire
    assert fuse_spread_vector(fire, wind, 1.0) == wind
    assert fuse_spread_vector(fire, wind, 0.7) == pytest.approx((0.9, 0.0))
    assert fuse_spread_vector(fire, None, 0.7) == pytest.approx(fire)
    assert fuse_spread_vector(None, None, 0.7) is None
    assert fuse_spread_vector(None, wind, 0.0) is None


def test_vector_angles_are_clockwise_from_the_top_of_the_frame():
    angles = [vector_to_wind(v)["degrees"] for v in ((0, -2), (2, 0), (0, 2), (-2, 0))]
    assert angles == [0, 90, 180, 270]
    assert vector_to_wind(None)["known"] is False


def test_direction_labels_use_the_top_of_the_picture_as_north():
    assert [direction_label(d) for d in (0, 90, 180, 225, 359)] == ["N", "E", "S", "SW", "N"]
