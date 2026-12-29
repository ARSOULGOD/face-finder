import secrets

import pytest

from facefinder_web.broker_admin import BrokerAdmin
from facefinder_web.config import DEFAULT_DATA_DIR, load_or_create


@pytest.fixture(scope="session")
def config():
    return load_or_create(DEFAULT_DATA_DIR)


@pytest.fixture(scope="session")
def broker(config):
    b = BrokerAdmin(config.semp_url, config.broker_admin_password)
    try:
        b.ensure_setup(config.server_mqtt_password)
    except Exception as e:  # SEMP not answering: skip only for that
        import httpx
        if isinstance(e, httpx.TransportError):
            pytest.skip("broker not running (./broker.sh)")
        raise
    return b


@pytest.fixture
def users(broker):
    pw = {"t-alice": secrets.token_urlsafe(12), "t-bob": secrets.token_urlsafe(12),
          "t-boss": secrets.token_urlsafe(12)}
    for u, p in pw.items():
        broker.put_user(u, p, "admin" if u == "t-boss" else "phone")
    yield pw
    for u in pw:
        broker.delete_user(u)
