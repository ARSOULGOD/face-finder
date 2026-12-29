import secrets

import pytest

from facefinder_web.broker_admin import BrokerAdmin
from facefinder_web.config import DEFAULT_DATA_DIR, load_or_create


@pytest.fixture(scope="session")
def config():
    return load_or_create(DEFAULT_DATA_DIR)


@pytest.fixture(scope="session")
def broker(config):
    s = config.broker
    b = BrokerAdmin(s.semp_url, s.admin_password, vpn=s.vpn, admin_user=s.admin_user)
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


class RecordingBroker:
    """Stands in for BrokerAdmin: records calls as tuples."""

    def __init__(self):
        self.calls = []

    def ensure_setup(self, server_password):
        self.calls.append(("ensure_setup", server_password))

    def put_user(self, name, password, role):
        self.calls.append(("put_user", name, password, role))

    def delete_user(self, name):
        self.calls.append(("delete_user", name))


@pytest.fixture
def recording_broker():
    return RecordingBroker()
