import struct
import threading
import time

import paho.mqtt.client as mqtt


def connect(user, password, host="127.0.0.1", port=1883):
    """Connected paho client, or raises if the broker refuses the login."""
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"t-{user}-{time.time_ns()}")
    c.username_pw_set(user, password)
    ok = threading.Event(); rc = {}
    def on_connect(_c, _u, _f, reason, _p):
        rc["r"] = reason; ok.set()
    c.on_connect = on_connect
    c.connect(host, port, keepalive=30)
    c.loop_start()
    if not ok.wait(10) or rc["r"].is_failure:
        c.loop_stop()
        raise ConnectionError(f"login refused for {user}: {rc.get('r')}")
    return c


def subscribe(client, topic) -> bool:
    got = threading.Event(); res = {}
    def on_subscribe(_c, _u, _mid, reasons, _p):
        res["ok"] = not any(r.is_failure for r in reasons); got.set()
    client.on_subscribe = on_subscribe
    client.subscribe(topic, qos=0)
    return got.wait(10) and res["ok"]


def collect(client, topic, seconds) -> list[bytes]:
    msgs = []
    client.on_message = lambda _c, _u, m: msgs.append(m.payload)
    client.subscribe(topic, qos=0)
    time.sleep(seconds)
    return msgs


def is_connected_after(client, seconds) -> bool:
    time.sleep(seconds)
    return client.is_connected()


def mqtt_connect_packet(client_id, user, password) -> bytes:
    s = lambda t: struct.pack("!H", len(t.encode())) + t.encode()
    body = s("MQTT") + bytes([4, 0xC2]) + struct.pack("!H", 30) + s(client_id) + s(user) + s(password)
    n, rem = len(body), b""
    while True:
        b, n = n % 128, n // 128
        rem += bytes([b | (128 if n else 0)])
        if not n: break
    return bytes([0x10]) + rem + body
