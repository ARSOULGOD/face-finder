"""The server parts that take their settings from broker.env and model.env."""
from pathlib import Path

import httpx
import numpy as np
import pytest

from facefinder_web.broker_admin import BrokerAdmin
from facefinder_web.bus import Bus
from facefinder_web.db import Database
from facefinder_web.engine import Engine
from facefinder_web.matcher import FaceMatcher, prepare
from facefinder_web.records import Records
from facefinder_web.settings import Settings

ROOT = Path(__file__).resolve().parents[2]
FACENET = ROOT / "app/src/main/assets/facenet_512.tflite"
YUNET = ROOT / "web/models/face_detection_yunet_2023mar.onnx"


def test_bus_turns_on_encryption_when_asked(monkeypatch):
    called = []
    monkeypatch.setattr("paho.mqtt.client.Client.tls_set", lambda self, *a, **k: called.append(True))
    Bus("broker.example.org", 8883, "ff-server", "pw", lambda t, p: None, tls=True)
    Bus("127.0.0.1", 1883, "ff-server", "pw", lambda t, p: None)
    assert called == [True]


def test_broker_admin_uses_the_configured_login_vpn_and_address():
    seen = []

    def answer(request):
        seen.append(request)
        return httpx.Response(200, json={})
    b = BrokerAdmin("https://broker.example.org:943/SEMP/v2/config", "pw", vpn="ff-vpn", admin_user="ops")
    b.http._transport = httpx.MockTransport(answer)
    b.put_user("alice", "secret", "phone")
    r = seen[0]
    assert str(r.url) == "https://broker.example.org:943/SEMP/v2/config/msgVpns/ff-vpn/clientUsernames/alice"
    assert r.headers["authorization"] == httpx.BasicAuth("ops", "pw")._auth_header


def test_engine_default_threshold_comes_from_the_model_settings(tmp_path):
    e = Engine(None, lambda t, p: None, Records(Database(tmp_path / "x.db")), lambda: [],
               settings=Settings(threshold=0.7))
    assert e.settings.threshold == 0.7


def test_prepare_per_image_and_127_5():
    face = np.full((4, 4, 3), 255, np.uint8)
    face[0, 0] = 0
    assert np.allclose(prepare(face, "127.5"), (face.astype(np.float32) - 127.5) / 128)
    std = prepare(face, "per-image")
    assert abs(std.mean()) < 1e-5 and std.dtype == np.float32 and std.shape == (4, 4, 3)


@pytest.mark.skipif(not FACENET.exists(), reason="facenet_512.tflite missing")
def test_matcher_reads_its_sizes_from_the_model_and_takes_the_detector_score():
    m = FaceMatcher(FACENET, YUNET, normalize="per-image", detector_score=0.8)
    assert (m.input_size, m.embedding_size) == ((160, 160), 512)
    assert abs(m._detector.getScoreThreshold() - 0.8) < 1e-6


@pytest.mark.skipif(not FACENET.exists(), reason="facenet_512.tflite missing")
def test_matcher_refuses_a_file_that_is_not_a_face_model(tmp_path):
    bad = tmp_path / "not-a-model.tflite"
    bad.write_bytes(b"nope")
    with pytest.raises(ValueError, match="face model"):
        FaceMatcher(bad, YUNET)
