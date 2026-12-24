import base64
import time

import cv2


def jpeg(frame):
    return cv2.imencode(".jpg", frame)[1].tobytes()


def clip(video_bytes):
    return {"file": ("clip.mp4", video_bytes, "video/mp4")}


def wait_for_export(client, job_id):
    for _ in range(200):
        status = client.get(f"/api/export/annotated-video/status/{job_id}").json()
        if status["status"] != "processing":
            return status
        time.sleep(0.05)
    raise AssertionError("export did not finish")


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok" and body["model_loaded"] is True


def test_photo_upload(client, frames):
    body = client.post("/api/detect/upload", files={"file": ("a.jpg", jpeg(frames[0]), "image/jpeg")}).json()
    assert [(d["id"], d["label"], d["tag"]) for d in body["detections"]] == [("01", "FIRE", "HOTSPOT!"), ("02", "SMOKE", None)]
    assert body["expandingHotspots"] == 1 and body["totalEvents"] == 2
    assert body["wind"] == {"directionLabel": "N", "degrees": 0, "speedKmh": 0, "spreadRisk": "LOW", "known": False}
    assert body["logs"][0]["message"] == "FIRE #01 [90%] DETECTED"


def test_undecodable_photo_is_rejected(client):
    assert client.post("/api/detect/upload", files={"file": ("a.jpg", b"junk", "image/jpeg")}).status_code == 400


def test_video_upload_and_downloads(client, video_bytes):
    assert client.get("/api/export/video").status_code == 404
    body = client.post("/api/detect/upload", files=clip(video_bytes)).json()
    assert body["hasTrackedVideo"] and body["totalEvents"] == 80
    assert client.get("/api/export/video").status_code == 200
    assert len(client.get("/api/export/log").text.strip().splitlines()) == 81


def test_export_job_renders_every_frame(client, video_bytes, tmp_path):
    job_id = client.post("/api/export/annotated-video/start", files=clip(video_bytes)).json()["jobId"]
    assert wait_for_export(client, job_id) == {"status": "done", "progress": 100, "error": None}
    out = tmp_path / "download.mp4"
    out.write_bytes(client.get(f"/api/export/annotated-video/download/{job_id}").content)
    assert int(cv2.VideoCapture(str(out)).get(cv2.CAP_PROP_FRAME_COUNT)) == 40


def test_failed_export_reports_an_error(client):
    job_id = client.post("/api/export/annotated-video/start", files=clip(b"junk")).json()["jobId"]
    assert wait_for_export(client, job_id)["status"] == "error"
    assert client.get(f"/api/export/annotated-video/download/{job_id}").status_code == 404


def test_live_session_reports_fire_smoke_and_wind(client, frames):
    with client.websocket_connect("/ws/frame") as ws:
        for frame in frames[:10]:
            ws.send_json({"frame": base64.b64encode(jpeg(frame)).decode(), "windowFrames": 10})
            reply = ws.receive_json()
    assert [(d["id"], d["classType"]) for d in reply["detections"]] == [("01", "fire"), ("02", "smoke")]
    assert reply["totalEvents"] == 20
    # The picture moves right, so the wind blows towards the east
    assert reply["wind"]["known"] and reply["wind"]["directionLabel"] == "E"
