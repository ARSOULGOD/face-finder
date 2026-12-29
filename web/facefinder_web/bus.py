"""The server's paho-mqtt connection to the broker."""
from typing import Callable

import secrets

import paho.mqtt.client as mqtt

SUBSCRIPTIONS = ("ff/frames/+", "ff/hb/+", "ff/status/+")


class Bus:
    def __init__(self, host: str, port: int, username: str, password: str,
                 on_message: Callable[[str, bytes], None], tls: bool = False):
        self._host, self._port = host, port
        self._on_message = on_message
        self._c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"ff-server-{secrets.token_hex(4)}")
        self._c.username_pw_set(username, password)
        if tls:  # encrypted MQTT (e.g. port 8883), checked against the system's trusted certificates
            self._c.tls_set()
        self._c.reconnect_delay_set(1, 10)
        self._c.on_connect = self._connected
        self._c.on_message = lambda _c, _u, m: self._on_message(m.topic, bytes(m.payload))

    def _connected(self, client, _userdata, _flags, reason, _props) -> None:
        if not reason.is_failure:  # subscriptions are lost with a clean session, so redo on every connect
            client.subscribe([(t, 0) for t in SUBSCRIPTIONS])

    def start(self) -> None:
        self._c.connect_async(self._host, self._port, keepalive=30)
        self._c.loop_start()

    def publish(self, topic: str, payload: bytes) -> None:
        if self._c.is_connected():  # while disconnected the message is dropped
            self._c.publish(topic, payload, qos=0, retain=False)

    def stop(self) -> None:
        self._c.disconnect()
        self._c.loop_stop()
