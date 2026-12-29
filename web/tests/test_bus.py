import json
import secrets
import threading

import pytest

from facefinder_web.broker_admin import SERVER_USER
from facefinder_web.bus import Bus
from facefinder_web.db import Database
from facefinder_web.engine import Engine
from facefinder_web.records import Records
from mqtt_helpers import connect, subscribe

pytestmark = pytest.mark.broker


def test_heartbeat_over_broker_gets_ack(broker, config, tmp_path):
    user, pw = f"t-bus-{secrets.token_hex(4)}", secrets.token_urlsafe(12)
    broker.put_user(user, pw, "phone")
    bus = None; phone = None
    try:
        holder = {}
        engine = Engine(None, lambda t, p: bus.publish(t, p), Records(Database(tmp_path / "t.db")), lambda: [user])
        bus = Bus(config.broker.host, config.broker.mqtt_port, SERVER_USER, config.server_mqtt_password, engine.on_message)
        bus.start()
        phone = connect(user, pw)
        got = threading.Event()
        def on_message(_c, _u, m):
            holder["ack"] = json.loads(m.payload); got.set()
        phone.on_message = on_message
        assert subscribe(phone, f"ff/ack/{user}")
        hb = {"device": "d", "seq": 9, "t": 1, "loc": {"lat": 1.0, "lon": 2.0, "acc": None}}
        # the bus connects asynchronously: retry the heartbeat until it is subscribed
        for _ in range(6):
            phone.publish(f"ff/hb/{user}", json.dumps(hb))
            if got.wait(0.5): break
        assert got.is_set() and holder["ack"]["seq"] == 9
    finally:
        if phone: phone.loop_stop(); phone.disconnect()
        if bus: bus.stop()
        broker.delete_user(user)


def test_phone_with_server_client_id_does_not_drop_the_server(broker, config, tmp_path):
    user, pw = f"t-bus-{secrets.token_hex(4)}", secrets.token_urlsafe(12)
    broker.put_user(user, pw, "phone")
    bus = Bus(config.broker.host, config.broker.mqtt_port, SERVER_USER, config.server_mqtt_password, lambda t, p: None)
    import paho.mqtt.client as mqtt, time
    evil = None
    try:
        drops = []
        bus._c.on_disconnect = lambda *a: drops.append(a)
        bus.start()
        for _ in range(50):
            if bus._c.is_connected(): break
            time.sleep(0.1)
        assert bus._c.is_connected()
        evil = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="ff-server")
        evil.username_pw_set(user, pw)
        evil.connect(config.broker.host, config.broker.mqtt_port, keepalive=30)
        evil.loop_start()
        time.sleep(3)
        assert bus._c.is_connected() and not drops  # no knock-off, not even a quick reconnect
    finally:
        if evil: evil.loop_stop(); evil.disconnect()
        bus.stop()
        broker.delete_user(user)
