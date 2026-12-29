import re

import pytest

from facefinder_web.settings import Settings, parse_settings, settings_json


def test_settings_partial_update():
    assert parse_settings({"frameMs": 1000}, Settings()) == Settings(frame_ms=1000)


def test_settings_all_keys_and_json():
    s = parse_settings({"frameMs": 200, "hbMs": 10000, "jpegQuality": 0.95, "threshold": 0.3}, Settings())
    assert s == Settings(200, 10000, 0.95, 0.3)
    assert settings_json(s) == {"frameMs": 200, "hbMs": 10000, "jpegQuality": 0.95, "threshold": 0.3}


@pytest.mark.parametrize("data,msg", [
    ({"frameMs": 99}, "Frame interval: 100–10000 ms."),
    ({"hbMs": 300001}, "Heartbeat interval: 10000–300000 ms."),
    ({"jpegQuality": 0.2}, "JPEG quality: 0.30–0.95."),
    ({"threshold": 0.95}, "Threshold: 0.30–0.90."),
    ({"frameMs": "fast"}, "Frame interval: 100–10000 ms."),
    ({"frameMs": True}, "Frame interval: 100–10000 ms."),
    ({"threshold": float("nan")}, "Threshold: 0.30–0.90.")])
def test_settings_out_of_range(data, msg):
    with pytest.raises(ValueError, match=re.escape(msg)):
        parse_settings(data, Settings())


@pytest.mark.parametrize("key", ["threshold", "jpegQuality", "frameMs", "hbMs"])
def test_settings_huge_integer_is_value_error(key):
    with pytest.raises(ValueError):
        parse_settings({key: 10**400}, Settings())
