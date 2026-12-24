import base64
import time

import cv2
import pytest
from starlette.websockets import WebSocketDisconnect

from app.limits import RateLimiter, SlotCounter


def jpeg(frame):
    return cv2.imencode(".jpg", frame)[1].tobytes()


def ws_message(frame, **params):
    return {"frame": base64.b64encode(jpeg(frame)).decode(), **params}


def clip(video_bytes):
    return {"file": ("clip.mp4", video_bytes, "video/mp4")}


def wait_for_export(client, job_id):
    for _ in range(200):
        status = client.get(f"/api/export/annotated-video/status/{job_id}").json()
        if status["status"] != "processing":
            return status
        time.sleep(0.05)
    raise AssertionError("export did not finish")


def test_photo_has_boxes_but_no_spread(client, frames):
    body = client.post("/api/detect/upload", files={"file": ("a.jpg", jpeg(frames[0]), "image/jpeg")}).json()
    assert [d["classType"] for d in body["detections"]] == ["fire", "smoke"]
    assert all(d["spread"] is None for d in body["detections"])
    assert body["wind"]["known"] is False


@pytest.mark.parametrize("name, kind", [("a.jpg", "image/jpeg"), ("a.mp4", "video/mp4")])
def test_undecodable_uploads_are_rejected(client, name, kind):
    assert client.post("/api/detect/upload", files={"file": (name, b"junk", kind)}).status_code == 400


def test_video_results_are_only_reachable_by_their_id(client, video_bytes):
    body = client.post("/api/detect/upload", files=clip(video_bytes)).json()
    assert body["hasTrackedVideo"] and body["totalEvents"] == 80
    assert client.get(f"/api/export/video/{body['resultId']}").status_code == 200
    log = client.get(f"/api/export/log/{body['resultId']}").text
    assert len(log.strip().splitlines()) == 81
    assert client.get("/api/export/video/unknown").status_code == 404
    assert client.get("/api/export/log/unknown").status_code == 404


def test_export_job_renders_every_frame(client, video_bytes, tmp_path):
    job_id = client.post(
        "/api/export/annotated-video/start", files=clip(video_bytes), data={"heading": "90"}
    ).json()["jobId"]
    assert wait_for_export(client, job_id)["status"] == "done"
    out = tmp_path / "download.mp4"
    out.write_bytes(client.get(f"/api/export/annotated-video/download/{job_id}").content)
    assert int(cv2.VideoCapture(str(out)).get(cv2.CAP_PROP_FRAME_COUNT)) == 40


def test_failed_export_reports_an_error(client):
    job_id = client.post("/api/export/annotated-video/start", files=clip(b"junk")).json()["jobId"]
    assert wait_for_export(client, job_id)["status"] == "error"


def test_expired_results_are_deleted(client, api, video_bytes, monkeypatch):
    result_id = client.post("/api/detect/upload", files=clip(video_bytes)).json()["resultId"]
    path = api.RESULTS[result_id]["path"]
    monkeypatch.setattr(api, "RESULT_TTL_SECONDS", -1)
    api._purge_expired_results()
    assert result_id not in api.RESULTS
    with pytest.raises(FileNotFoundError):
        open(path)


def test_oversized_upload_is_rejected_with_cors_headers(client, api, video_bytes, monkeypatch):
    monkeypatch.setattr(api, "MAX_UPLOAD_BYTES", 100 - 1024 * 1024)
    response = client.post(
        "/api/detect/upload", files=clip(video_bytes), headers={"Origin": "http://localhost:5173"}
    )
    assert response.status_code == 413
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_uploads_are_rate_limited_per_client(client, api, frames, monkeypatch):
    monkeypatch.setattr(api, "upload_limiter", RateLimiter(2, 60))

    def upload(ip):
        files = {"file": ("a.jpg", jpeg(frames[0]), "image/jpeg")}
        return client.post("/api/detect/upload", files=files, headers={"X-Real-IP": ip}).status_code

    assert [upload("1.1.1.1") for _ in range(3)] == [200, 200, 429]
    assert upload("2.2.2.2") == 200


def test_exports_are_refused_when_the_queue_is_full(client, api, video_bytes, monkeypatch):
    monkeypatch.setattr(api, "MAX_PENDING_EXPORTS", 0)
    assert client.post("/api/export/annotated-video/start", files=clip(video_bytes)).status_code == 503


def test_live_session_reports_tracks_wind_and_spread(client, frames):
    with client.websocket_connect("/ws/frame") as ws:
        for frame in frames[:10]:
            ws.send_json(ws_message(frame, windowFrames=10, alpha=0))
            reply = ws.receive_json()
    fire = reply["detections"][0]
    assert fire["id"] == "01"
    assert set(fire["spread"]) == {"degrees", "speedKmh"}
    assert set(reply) >= {"activeHotspots", "totalEvents", "riskLevel", "fps", "wind", "newLogEvent"}


@pytest.mark.parametrize("bad", [{"frame": "eA=="}, {"frame": ""}, {"frame": 5}, {"conf": "high"}, [1]])
def test_live_session_answers_and_survives_bad_messages(client, frames, bad):
    with client.websocket_connect("/ws/frame") as ws:
        ws.send_json(bad)
        assert ws.receive_json()["code"] == "bad_frame"
        ws.send_json(ws_message(frames[0]))
        assert "detections" in ws.receive_json()


def test_log_ids_stay_unique_across_connections(client, frames):
    ids = []
    for _ in range(2):
        with client.websocket_connect("/ws/frame") as ws:
            ws.send_json(ws_message(frames[0]))
            ids.append(ws.receive_json()["newLogEvent"]["id"])
    assert len(set(ids)) == 2


def test_live_session_survives_a_model_failure(client, api, frames):
    with client.websocket_connect("/ws/frame") as ws:
        api._MODEL.fail = True
        ws.send_json(ws_message(frames[0]))
        assert ws.receive_json()["code"] == "inference_failed"
        api._MODEL.fail = False
        ws.send_json(ws_message(frames[0]))
        assert "detections" in ws.receive_json()


def test_live_sessions_are_capped_and_slots_are_returned(client, api, frames, monkeypatch):
    monkeypatch.setattr(api, "live_slots", SlotCounter(total=1, per_client=1))
    with client.websocket_connect("/ws/frame") as ws:
        ws.send_json(ws_message(frames[0]))
        ws.receive_json()
        with client.websocket_connect("/ws/frame") as second:
            assert second.receive_json()["code"] == "busy"
            with pytest.raises(WebSocketDisconnect):
                second.receive_json()
    for _ in range(100):
        if api.live_slots.acquire("probe"):
            break
        time.sleep(0.02)
    else:
        raise AssertionError("slot was not released")
