"""Real-camera readiness: password hiding, camera and backend failures, the self-check helpers, the zone picture."""

import base64
import socket
import threading
import time

import httpx
import numpy as np
import pytest

from dempo_ai import events, run
from dempo_ai.camera import CameraError, VideoCamera, redact
from dempo_ai.check import picture_problems, url_problems
from dempo_ai.events import BackendError, BackendSink, PostureEvent, normalise_backend_url


# ---------------------------------------------------------------- passwords never show
@pytest.mark.parametrize(
    "text",
    [
        "Cannot open rtsp://admin:Secret123@192.168.1.20:554/s1 now",
        "rtsp://admin:p@ss/w:rd@10.0.0.5/x",
        "rtsps://user:abc%40def@cam.local/stream",
        "http://u:pw@host/video",
    ],
)
def test_redact_hides_every_password(text):
    out = redact(text)
    assert "Secret123" not in out and "p@ss" not in out and "abc%40def" not in out and ":pw@" not in out and "***@" in out


def test_redact_leaves_other_text_alone():
    assert redact("rtsp://192.168.1.20:554/s1") == "rtsp://192.168.1.20:554/s1"
    assert redact("no address here") == "no address here"


def test_camera_errors_and_label_do_not_leak_the_password():
    camera = VideoCamera("rtsp://admin:Secret123@127.0.0.1:1/s1")
    assert "Secret123" not in camera.label
    with pytest.raises(CameraError) as info:
        list(camera.frames(max_frames=1))
    assert "Secret123" not in str(info.value)


def test_a_silent_camera_times_out_instead_of_hanging(monkeypatch):
    monkeypatch.setattr("dempo_ai.camera.OPEN_TIMEOUT_MS", 1500)
    monkeypatch.setattr("dempo_ai.camera.READ_TIMEOUT_MS", 1500)
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(5)
    port = server.getsockname()[1]
    held = []
    threading.Thread(target=lambda: held.append(server.accept()), daemon=True).start()  # accepts, never answers
    started = time.time()
    with pytest.raises(CameraError):
        list(VideoCamera(f"rtsp://u:pw@127.0.0.1:{port}/s1").frames(max_frames=1))
    assert time.time() - started < 12
    server.close()


# ---------------------------------------------------------------- the server address
def test_backend_url_gets_the_api_path():
    assert normalise_backend_url("https://dempo-api.example.com") == "https://dempo-api.example.com/api/v1"
    assert normalise_backend_url("https://dempo-api.example.com/") == "https://dempo-api.example.com/api/v1"
    assert normalise_backend_url("http://localhost:8000/api/v1") == "http://localhost:8000/api/v1"
    assert normalise_backend_url(" http://10.0.0.2:8000 ") == "http://10.0.0.2:8000/api/v1"


# ---------------------------------------------------------------- the self-check helpers
def levels(problems):
    return {level for level, _, _ in problems}


def test_url_mistakes_are_found():
    assert not levels(url_problems("rtsp://admin:pw@192.168.1.20:554/Streaming/Channels/102")) & {"PROBLEM"}
    assert "PROBLEM" in levels(url_problems("http://192.168.1.20/video"))
    assert "PROBLEM" in levels(url_problems("rtsp://admin:p@ss@192.168.1.20:554/s1"))
    assert "WARN" in levels(url_problems("rtsp://192.168.1.20:554/s1"))


def test_dark_blurred_tiny_and_flat_pictures_are_flagged():
    rng = np.random.default_rng(1)
    good = rng.integers(0, 255, (720, 1280, 3), dtype=np.uint8)
    assert not picture_problems(good)
    assert picture_problems(np.zeros((720, 1280, 3), np.uint8))
    assert picture_problems(good[:100, :100])
    assert picture_problems(np.full((720, 1280, 3), 128, np.uint8))


# ---------------------------------------------------------------- the server is down or wrong
def sink_with(handler, retries=2):
    sink = BackendSink("http://test/api/v1", "tok", retries=retries)
    sink.client = httpx.Client(base_url="http://test/api/v1", transport=httpx.MockTransport(handler))
    return sink


def test_wrong_token_and_missing_server_token_give_clear_messages(monkeypatch):
    monkeypatch.setattr(events.time, "sleep", lambda s: None)
    with pytest.raises(BackendError, match="same as AI_SERVICE_TOKEN"):
        sink_with(lambda r: httpx.Response(401)).cameras()
    with pytest.raises(BackendError, match="AI_SERVICE_TOKEN is not set"):
        sink_with(lambda r: httpx.Response(503)).cameras()
    with pytest.raises(BackendError, match="/api/v1"):
        sink_with(lambda r: httpx.Response(404)).cameras()


def test_network_errors_are_retried_and_never_crash(monkeypatch):
    monkeypatch.setattr(events.time, "sleep", lambda s: None)
    calls = []

    def flaky(request):
        calls.append(1)
        if len(calls) < 3:
            raise httpx.ConnectError("down")
        return httpx.Response(200, json=[])

    assert sink_with(flaky).cameras() == []
    assert len(calls) == 3
    code, message = sink_with(lambda r: (_ for _ in ()).throw(httpx.ConnectError("down"))).heartbeat("c", 1, 60.0)
    assert code == 0 and "Cannot reach" in message


def test_unsent_events_are_kept_and_resent(monkeypatch):
    monkeypatch.setattr(events.time, "sleep", lambda s: None)
    up = {"on": False}
    seen = []

    def handler(request):
        if not up["on"]:
            return httpx.Response(503)
        seen.append(len(request.read()))
        return httpx.Response(200, json={"stored": 2, "skipped_no_consent": 0, "skipped_unknown": 0})

    sink = sink_with(handler, retries=0)
    e = PostureEvent.__new__(PostureEvent)
    e.to_dict = lambda: {"x": 1}  # type: ignore[method-assign]
    assert sink.send_batch([e])[0] == 503
    assert len(sink.pending) == 1
    up["on"] = True
    assert sink.send_batch([e])[0] == 200
    assert sink.pending == [] and seen


# ---------------------------------------------------------------- the zone picture
def test_zone_picture_is_a_small_jpeg_even_from_a_4k_camera():
    rng = np.random.default_rng(2)
    big = rng.integers(0, 255, (2160, 3840, 3), dtype=np.uint8)
    data = run.encode_for_upload(big)
    assert data is not None and data.startswith(b"\xff\xd8\xff") and len(data) <= run.MAX_PICTURE_BYTES


def test_zone_picture_is_uploaded_from_the_camera(monkeypatch):
    class Fake:
        def __init__(self, *a, **k):
            pass

        def frames(self, max_frames=None):
            for i in range(3):
                yield type("F", (), {"image": np.full((480, 640, 3), 40 * i, np.uint8)})()

    sent = {}

    class Sink:
        def snapshot(self, camera_id, jpeg):
            sent["id"], sent["jpeg"] = camera_id, jpeg
            return 200, "stored"

    monkeypatch.setattr(run, "VideoCamera", Fake)
    run.send_snapshot({"id": "cam1", "name": "Cam", "stream_url": "rtsp://x"}, Sink())
    assert sent["id"] == "cam1" and sent["jpeg"].startswith(b"\xff\xd8\xff")
    assert base64.b64encode(sent["jpeg"])


def test_a_dead_camera_does_not_crash_the_picture_request(monkeypatch):
    class Dead:
        def __init__(self, *a, **k):
            pass

        def frames(self, max_frames=None):
            raise CameraError("no picture")
            yield

    monkeypatch.setattr(run, "VideoCamera", Dead)
    run.send_snapshot({"id": "c", "name": "Cam", "stream_url": "rtsp://x"}, object())  # no exception
