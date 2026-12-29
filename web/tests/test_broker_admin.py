import time

import pytest

from facefinder_web.broker_admin import SERVER_USER
from mqtt_helpers import connect, is_connected_after, subscribe

pytestmark = pytest.mark.broker


def test_setup_twice_is_harmless(broker, config):
    broker.ensure_setup(config.server_mqtt_password); broker.ensure_setup(config.server_mqtt_password)


def test_unknown_login_refused(broker):
    with pytest.raises(Exception): connect("t-nobody", "whatever")


def test_phone_publishes_only_its_own_frames(broker, users, config):
    server = connect(SERVER_USER, config.server_mqtt_password); alice = connect("t-alice", users["t-alice"])
    seen = []
    server.on_message = lambda c, u, m: seen.append(m.topic)
    assert subscribe(server, "ff/frames/#")
    alice.publish("ff/frames/t-alice", b"mine").wait_for_publish(5)
    alice.publish("ff/frames/t-bob", b"forged").wait_for_publish(5)
    time.sleep(1)
    assert seen == ["ff/frames/t-alice"]


def test_phone_hears_only_its_own_topics(broker, users):
    alice = connect("t-alice", users["t-alice"])
    for kind in ("ack", "search", "alert"):
        assert subscribe(alice, f"ff/{kind}/t-alice") and not subscribe(alice, f"ff/{kind}/t-bob")
    assert not subscribe(alice, "ff/frames/#")


def test_only_server_sends_searches(broker, users, config):
    server = connect(SERVER_USER, config.server_mqtt_password); alice = connect("t-alice", users["t-alice"])
    assert subscribe(alice, "ff/search/t-alice")
    got = []
    alice.on_message = lambda c, u, m: got.append(m.payload)
    alice.publish("ff/search/t-alice", b"forged").wait_for_publish(5)
    server.publish("ff/search/t-alice", b"real").wait_for_publish(5)
    time.sleep(1)
    assert got == [b"real"]


def test_admin_reads_only_admin_topics(broker, users):
    boss = connect("t-boss", users["t-boss"])
    assert subscribe(boss, "ff/admin/#") and not subscribe(boss, "ff/frames/#")


def test_removed_user_loses_access(broker, users):            # Review Focus 3
    alice = connect("t-alice", users["t-alice"]); broker.delete_user("t-alice")
    assert not is_connected_after(alice, 5)
    with pytest.raises(Exception): connect("t-alice", users["t-alice"])
