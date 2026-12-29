from pathlib import Path

import pytest

from facefinder_web.broker_settings import read_broker
from facefinder_web.config import load_or_create
from facefinder_web.envfile import read_env
from facefinder_web.model_settings import read_model

WEB = Path(__file__).resolve().parents[1]
REPO = WEB.parent


def write(path, text):
    path.write_text(text)
    return path


# --- KEY=value files ---

def test_env_file_reads_values_comments_and_quotes(tmp_path):
    f = write(tmp_path / "x.env", "# a comment\n\nA=1\nB = two  # trailing note\nC='quoted value'\nD=\"x#y\"\n")
    assert read_env(f) == {"A": "1", "B": "two", "C": "quoted value", "D": "x#y"}


def test_env_file_bad_line_names_the_line(tmp_path):
    f = write(tmp_path / "x.env", "A=1\nthis is not a setting\n")
    with pytest.raises(ValueError, match="line 2"):
        read_env(f)


# --- broker settings ---

def test_broker_defaults_are_todays_local_broker(tmp_path):
    b = read_broker(write(tmp_path / "broker.env", "BROKER_ADMIN_PASSWORD=pw\n"))
    assert (b.host, b.vpn, b.mqtt_port, b.ws_port, b.semp_port, b.tls, b.admin_user, b.admin_password) == \
        ("127.0.0.1", "default", 1883, 8000, 8080, False, "admin", "pw")
    assert b.semp_url == "http://127.0.0.1:8080/SEMP/v2/config"
    assert b.ws_url == "ws://127.0.0.1:8000"
    assert b.is_local


def test_broker_on_another_machine_with_encryption(tmp_path):
    b = read_broker(write(tmp_path / "broker.env", "BROKER_HOST=broker.example.org\nBROKER_VPN=ff-vpn\n"
                          "BROKER_MQTT_PORT=8883\nBROKER_WS_PORT=443\nBROKER_SEMP_PORT=943\nBROKER_TLS=true\n"
                          "BROKER_ADMIN_USER=ops\nBROKER_ADMIN_PASSWORD=pw\n"))
    assert b.semp_url == "https://broker.example.org:943/SEMP/v2/config"
    assert b.ws_url == "wss://broker.example.org:443"
    assert (b.mqtt_port, b.tls, b.vpn, b.admin_user, b.is_local) == (8883, True, "ff-vpn", "ops", False)


@pytest.mark.parametrize("text,msg", [
    ("", "BROKER_ADMIN_PASSWORD"),
    ("BROKER_ADMIN_PASSWORD=pw\nBROKER_MQTT_PORT=nope\n", "BROKER_MQTT_PORT"),
    ("BROKER_ADMIN_PASSWORD=pw\nBROKER_WS_PORT=70000\n", "BROKER_WS_PORT"),
    ("BROKER_ADMIN_PASSWORD=pw\nBROKER_TLS=maybe\n", "BROKER_TLS"),
])
def test_broker_bad_settings_say_which(tmp_path, text, msg):
    with pytest.raises(ValueError, match=msg):
        read_broker(write(tmp_path / "broker.env", text))


def test_missing_broker_file_says_how_to_get_one(tmp_path):
    with pytest.raises(FileNotFoundError, match="broker.sh"):
        read_broker(tmp_path / "broker.env")


def test_example_broker_file_is_complete():
    keys = read_env(REPO / "broker/broker.example.env")
    assert {"BROKER_HOST", "BROKER_VPN", "BROKER_MQTT_PORT", "BROKER_WS_PORT", "BROKER_SEMP_PORT", "BROKER_TLS",
            "BROKER_ADMIN_USER", "BROKER_ADMIN_PASSWORD", "BROKER_BIND", "BROKER_MAX_CONNECTIONS"} <= keys.keys()


# --- model settings ---

def test_committed_model_file_is_todays_model():
    m = read_model(WEB / "model.env")
    assert m.face_model == REPO / "app/src/main/assets/facenet_512.tflite"
    assert m.detector == WEB / "models/face_detection_yunet_2023mar.onnx"
    assert (m.normalize, m.detector_score, m.match_threshold) == ("per-image", 0.9, 0.5)


def test_model_paths_are_relative_to_the_file(tmp_path):
    m = read_model(write(tmp_path / "model.env", "FACE_MODEL=m/face.tflite\nFACE_NORMALIZE=127.5\n"
                         "DETECTOR=/abs/det.onnx\nDETECTOR_SCORE=0.8\nMATCH_THRESHOLD=0.6\n"))
    assert (m.face_model, m.detector) == (tmp_path / "m/face.tflite", Path("/abs/det.onnx"))
    assert (m.normalize, m.detector_score, m.match_threshold) == ("127.5", 0.8, 0.6)


@pytest.mark.parametrize("line,msg", [("FACE_NORMALIZE=fancy", "FACE_NORMALIZE"),
                                      ("DETECTOR_SCORE=1.5", "DETECTOR_SCORE"),
                                      ("MATCH_THRESHOLD=0.95", "MATCH_THRESHOLD")])
def test_model_bad_settings_say_which(tmp_path, line, msg):
    base = "FACE_MODEL=f.tflite\nDETECTOR=d.onnx\n"
    with pytest.raises(ValueError, match=msg):
        read_model(write(tmp_path / "model.env", base + line + "\n"))


# --- config ---

def test_config_points_at_the_settings_files(tmp_path, monkeypatch):
    monkeypatch.delenv("FF_BROKER_FILE", raising=False); monkeypatch.delenv("FF_MODEL_FILE", raising=False)
    c = load_or_create(tmp_path)
    assert (c.broker_file, c.model_file) == (REPO / "broker/broker.env", WEB / "model.env")
    monkeypatch.setenv("FF_BROKER_FILE", str(tmp_path / "b.env")); monkeypatch.setenv("FF_MODEL_FILE", str(tmp_path / "m.env"))
    c = load_or_create(tmp_path)
    assert (c.broker_file, c.model_file) == (tmp_path / "b.env", tmp_path / "m.env")


def test_config_reads_broker_file_only_when_needed(tmp_path):
    # creating users from the command line must work before the broker file exists
    c = load_or_create(tmp_path, broker_file=tmp_path / "missing.env")
    assert c.db_path == tmp_path / "facefinder.db"
    with pytest.raises(FileNotFoundError):
        c.broker
    write(tmp_path / "b.env", "BROKER_HOST=10.0.0.5\nBROKER_ADMIN_PASSWORD=pw\n")
    assert load_or_create(tmp_path, broker_file=tmp_path / "b.env").broker.host == "10.0.0.5"
