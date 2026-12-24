"""Shared fixtures. The YOLO model is replaced by a stub, so no weights or PyTorch are needed."""

import sys
import types
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


class _Tensor:
    """The few tensor methods the backend calls on Ultralytics results."""

    def __init__(self, data):
        self.data = np.array(data, dtype=float)

    def cpu(self):
        return self

    def numpy(self):
        return self.data

    def int(self):
        return _Tensor(self.data.astype(int))

    def tolist(self):
        return [int(v) for v in self.data]


class _Boxes:
    def __init__(self, step):
        # A fire drifting left by 4 px per frame, next to a smoke column that stays put
        x = 400 - 4 * (step % 60)
        self.xyxy = _Tensor([[x, 200, x + 60, 260], [50, 50, 250, 200]])
        self.xywh = _Tensor([[x + 30, 230, 60, 60], [150, 125, 200, 150]])
        self.conf = _Tensor([0.9, 0.8])
        self.cls = _Tensor([1, 0])
        self.id = _Tensor([1, 2])

    def __len__(self):
        return 2


class StubYOLO:
    names = {0: "smoke", 1: "fire"}

    def __init__(self, _weights=None):
        self.step = 0

    def predict(self, source=None, **_kwargs):
        self.step += 1
        return [types.SimpleNamespace(boxes=_Boxes(self.step), orig_img=source)]

    def track(self, source=None, **_kwargs):
        cap = cv2.VideoCapture(source)
        step = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                return
            yield types.SimpleNamespace(boxes=_Boxes(step), orig_img=frame)
            step += 1


# app.spread_tracker imports YOLO when it is loaded, so the stub has to be there first
sys.modules["ultralytics"] = types.SimpleNamespace(YOLO=StubYOLO)


def make_texture(width=1400, height=700, seed=0):
    """Smooth random texture: enough detail for optical flow to follow."""
    noise = np.random.default_rng(seed).integers(0, 255, (height, width), dtype=np.uint8)
    blurred = cv2.GaussianBlur(noise, (0, 0), 4)
    return cv2.normalize(blurred, None, 0, 255, cv2.NORM_MINMAX)


@pytest.fixture
def frames():
    """40 frames whose whole content moves right by 3 px per frame."""
    texture = cv2.cvtColor(make_texture(), cv2.COLOR_GRAY2BGR)
    return [texture[:360, 500 - 3 * i : 1100 - 3 * i].copy() for i in range(40)]


@pytest.fixture
def video_bytes(frames, tmp_path):
    path = tmp_path / "clip.mp4"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 20, (600, 360))
    for frame in frames:
        writer.write(frame)
    writer.release()
    return path.read_bytes()


@pytest.fixture
def api(monkeypatch, tmp_path):
    """The app module with the stub model and a private output folder."""
    import app.main as main
    import app.spread_tracker as spread_tracker

    monkeypatch.setattr(spread_tracker, "YOLO", StubYOLO)
    monkeypatch.setattr(main, "_MODEL", StubYOLO())
    monkeypatch.setattr(main, "OUTPUTS_DIR", tmp_path)
    monkeypatch.setattr(main, "LAST_TRACKED_VIDEO", tmp_path / "last_tracked.mp4")
    monkeypatch.setattr(main, "RECENT_LOGS", [])
    monkeypatch.setattr(main, "EXPORT_JOBS", {})
    return main


@pytest.fixture
def client(api):
    from fastapi.testclient import TestClient

    with TestClient(api.app) as test_client:
        yield test_client
