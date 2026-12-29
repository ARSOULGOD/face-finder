"""Server entry point: python -m facefinder_web [--host H] [--port P] [--data DIR] [--public-url URL]"""
import argparse
import logging
import threading
from pathlib import Path

import uvicorn

from .app import create_app
from .broker_admin import SERVER_USER, BrokerAdmin, sync_broker
from .bus import Bus
from .config import DEFAULT_DATA_DIR, load_or_create
from .db import Database
from .engine import Engine
from .matcher import FaceMatcher
from .records import Records
from .users import UserStore


log = logging.getLogger(__name__)


def main() -> None:
    p = argparse.ArgumentParser(prog="facefinder_web")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8001)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA_DIR)
    p.add_argument("--public-url")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    config = load_or_create(args.data)
    db = Database(config.db_path)
    users, records = UserStore(db), Records(db)
    broker = BrokerAdmin(config.semp_url, config.broker_admin_password)
    sync_broker(broker, users, config.server_mqtt_password)
    matcher = FaceMatcher(config.facenet_path, config.yunet_path)
    bus = Bus(config.mqtt_host, config.mqtt_port, SERVER_USER, config.server_mqtt_password,
              lambda topic, payload: engine.on_message(topic, payload))
    engine = Engine(matcher, bus.publish, records, users.phone_users)
    engine.start()
    bus.start()

    def ticker():
        while not stop.wait(5):
            try:
                engine.tick()
            except Exception:
                log.exception("tick failed")
    stop = threading.Event()
    threading.Thread(target=ticker, daemon=True).start()
    try:
        # one process, one worker: the engine and its state live in this process
        uvicorn.run(create_app(config, users, records, engine, broker, args.public_url),
                    host=args.host, port=args.port, log_level="info")
    finally:
        stop.set()
        bus.stop()


if __name__ == "__main__":
    main()
