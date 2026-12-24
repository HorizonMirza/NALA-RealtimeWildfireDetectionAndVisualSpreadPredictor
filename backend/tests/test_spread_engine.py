import cv2
import numpy as np
import pytest

from app.spread_engine import (
    Detection,
    SpreadEngine,
    direction_label,
    estimate_camera_motion,
    fuse_spread_vector,
    is_identity,
    vector_to_wind,
)

from .conftest import make_texture

W, H = 640, 360
SMOKE = (60, 60, 260, 220)


def run_scene(camera=(0, 0), smoke=(0, 0), fire=(0, 0), frames=20, scale=1, zoom=0.0, alpha=0.7, window=10):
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
        if zoom:
            m = cv2.getRotationMatrix2D((W / 2, H / 2), 0, 1 + zoom * i)
            frame = cv2.warpAffine(frame, m, (W, H), borderMode=cv2.BORDER_REFLECT)
            boxes = [
                (a * m[0, 0] + m[0, 2], b * m[1, 1] + m[1, 2], c * m[0, 0] + m[0, 2], d * m[1, 1] + m[1, 2])
                for a, b, c, d in boxes
            ]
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
    assert is_identity(result.camera_motion)
    assert result.wind == pytest.approx((2, 0), abs=0.5)


@pytest.mark.parametrize("camera", [(4, 0), (-3, 2), (0, 4)])
def test_camera_pan_is_not_mistaken_for_wind_or_spread(camera):
    result = run_scene(camera=camera)
    assert result.camera_motion[:, 2] == pytest.approx((-camera[0], -camera[1]), abs=0.3)
    assert result.wind is None or np.hypot(*result.wind) < 0.8
    assert fire_of(result).spread is None or np.hypot(*fire_of(result).spread) < 0.6


def test_wind_direction_survives_a_panning_camera():
    # On screen this smoke moves left, because the camera pans right faster than the wind blows
    result = run_scene(camera=(4, 0), smoke=(2, 0))
    assert result.wind == pytest.approx((2, 0), abs=0.7)


def test_fire_movement_survives_a_panning_camera():
    spread = fire_of(run_scene(camera=(4, 0), fire=(0, 2), alpha=0.0)).spread
    assert spread == pytest.approx((0, 2), abs=0.4)


def test_flying_closer_does_not_look_like_an_expanding_fire():
    fire = fire_of(run_scene(zoom=0.02, window=20))
    assert abs(fire.growth_pct) < 10
    assert not fire.expanding


def test_speeds_do_not_depend_on_resolution():
    assert run_scene(smoke=(2, 0), scale=2).wind == pytest.approx(run_scene(smoke=(2, 0)).wind, abs=0.4)


def test_boxes_come_back_in_frame_pixels():
    assert fire_of(run_scene(scale=2)).box == pytest.approx((800, 400, 900, 500))


def test_featureless_background_is_treated_as_a_still_camera():
    blank = np.zeros((H, W), dtype=np.uint8)
    assert is_identity(estimate_camera_motion(blank, blank, []))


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


def test_compass_labels_need_a_heading():
    assert direction_label(90) == "RIGHT"
    assert direction_label(90, heading=0) == "E"
    assert direction_label(90, heading=180) == "W"
    assert direction_label(350, heading=0) == "N"
    assert direction_label(359) == "UP"
