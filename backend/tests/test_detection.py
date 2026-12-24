import pytest

from app.detection import IouTracker, box_iou, normalize_class, vector_to_wind


@pytest.mark.parametrize(
    "vector, label, degrees",
    [((0, -2), "N", 0), ((2, 0), "E", 90), ((0, 2), "S", 180), ((-2, 0), "W", 270), ((2, -2), "NE", 45)],
)
def test_wind_direction_uses_the_top_of_the_picture_as_north(vector, label, degrees):
    wind = vector_to_wind(*vector)
    assert (wind["directionLabel"], wind["degrees"], wind["known"]) == (label, degrees, True)


@pytest.mark.parametrize("speed, kmh, risk", [(0.5, 3, "MODERATE"), (2, 12, "HIGH"), (5, 30, "EXTREME"), (50, 60, "EXTREME")])
def test_wind_speed_and_risk(speed, kmh, risk):
    wind = vector_to_wind(speed, 0)
    assert (wind["speedKmh"], wind["spreadRisk"]) == (kmh, risk)


def test_unknown_wind():
    assert vector_to_wind(None, None)["known"] is False


def test_class_names():
    assert [normalize_class(n) for n in ("Fire", "flame", "smoke", "other")] == ["fire", "fire", "smoke", "smoke"]


def test_box_iou():
    assert box_iou((0, 0, 10, 10), (0, 0, 10, 10)) == 1.0
    assert box_iou((0, 0, 10, 10), (5, 0, 15, 10)) == pytest.approx(1 / 3)
    assert box_iou((0, 0, 10, 10), (20, 20, 30, 30)) == 0.0


def test_tracker_keeps_ids_while_boxes_overlap():
    tracker = IouTracker()
    ids = []
    for boxes in ([(0, 0, 10, 10), (50, 0, 60, 10)], [(51, 0, 61, 10), (1, 0, 11, 10)], [(200, 0, 210, 10)]):
        tracker.start_frame()
        ids.append([tracker.assign(box) for box in boxes])
    assert ids == [[1, 2], [2, 1], [3]]
