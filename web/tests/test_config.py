from facefinder_web.config import load_or_create


def test_creates_secrets_once(tmp_path):
    a = load_or_create(tmp_path); b = load_or_create(tmp_path)
    assert a == b
    assert a.session_secret != a.server_mqtt_password
    assert all(len(s) >= 32 for s in (a.session_secret, a.server_mqtt_password))
    assert a.db_path == tmp_path / "facefinder.db"


def test_secrets_file_is_private(tmp_path):
    load_or_create(tmp_path)
    assert (tmp_path / "config.json").stat().st_mode & 0o777 == 0o600
