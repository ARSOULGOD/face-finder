import secrets
import time

import pytest
from websockets.protocol import State
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from facefinder_web.app import create_app
from facefinder_web.db import Database
from facefinder_web.engine import Engine
from facefinder_web.records import Records
from facefinder_web.users import UserStore
from mqtt_helpers import mqtt_connect_packet

pytestmark = pytest.mark.broker


@pytest.fixture
def store(tmp_path):
    return UserStore(Database(tmp_path / "t.db"))


@pytest.fixture
def client(config, store, broker):
    records = Records(store.db)
    engine = Engine(None, lambda t, p: None, records, store.phone_users)
    return TestClient(create_app(config, store, records, engine, broker), base_url="https://testserver")


@pytest.fixture
def real_broker_user(store, broker):
    name = "t-proxy-" + secrets.token_hex(3)
    u = store.add(name, "alicepass", "phone")
    broker.put_user(name, u.broker_password, "phone")
    yield u
    broker.delete_user(name)


def _login(client, u):
    client.post("/login", data={"username": u.username, "password": "alicepass"}, follow_redirects=False)
    # the session cookie is Secure and the test client's WebSocket is plain ws, so pass it by hand
    return {"cookie": f"session={client.cookies['session']}"}


def test_proxy_refuses_logged_out(client):
    with pytest.raises(WebSocketDisconnect) as e:
        client.websocket_connect("/mqtt", subprotocols=["mqtt"]).__enter__()
    assert e.value.code == 4401


def test_proxy_reaches_broker(client, real_broker_user):
    u = real_broker_user
    headers = _login(client, u)
    with client.websocket_connect("/mqtt", subprotocols=["mqtt"], headers=headers) as ws:
        ws.send_bytes(mqtt_connect_packet("t-alice-1", u.username, u.broker_password))
        assert ws.receive_bytes() == b"\x20\x02\x00\x00"


def test_proxy_wrong_broker_password(client, real_broker_user):
    u = real_broker_user
    headers = _login(client, u)
    with client.websocket_connect("/mqtt", subprotocols=["mqtt"], headers=headers) as ws:
        ws.send_bytes(mqtt_connect_packet("t-alice-2", u.username, "wrong"))
        assert ws.receive_bytes()[-1] != 0


def test_proxy_deleted_user_refused(client, store, real_broker_user):
    u = real_broker_user
    headers = _login(client, u)
    store.remove(u.username)
    with pytest.raises(WebSocketDisconnect) as e:
        client.websocket_connect("/mqtt", subprotocols=["mqtt"], headers=headers).__enter__()
    assert e.value.code == 4401


def test_proxy_phone_closing_ends_handler_and_upstream(client, real_broker_user, monkeypatch):
    import websockets
    ups = []
    real = websockets.connect

    class Spy:
        def __init__(self, *a, **k):
            self.cm = real(*a, **k)

        async def __aenter__(self):
            up = await self.cm.__aenter__()
            ups.append(up)
            return up

        async def __aexit__(self, *exc):
            return await self.cm.__aexit__(*exc)

    monkeypatch.setattr("facefinder_web.app.websockets.connect", Spy)
    u = real_broker_user
    headers = _login(client, u)
    with client.websocket_connect("/mqtt", subprotocols=["mqtt"], headers=headers) as ws:
        ws.send_bytes(mqtt_connect_packet("t-close-1", u.username, u.broker_password))
        assert ws.receive_bytes() == b"\x20\x02\x00\x00"
    for _ in range(40):  # the handler finishes shortly after the phone side closed
        if ups and ups[0].state is not State.OPEN:
            break
        time.sleep(0.05)
    assert ups and ups[0].state is not State.OPEN
