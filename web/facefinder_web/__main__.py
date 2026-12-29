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
from .settings import Settings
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
    b, m = config.broker, config.model  # broker/broker.env and web/model.env
    log.info("broker %s (VPN %s, %s); face model %s", b.host, b.vpn, "encrypted" if b.tls else "plain", m.face_model)
    broker = BrokerAdmin(b.semp_url, b.admin_password, vpn=b.vpn, admin_user=b.admin_user)
    sync_broker(broker, users, config.server_mqtt_password)
    matcher = FaceMatcher(m.face_model, m.detector, normalize=m.normalize, detector_score=m.detector_score)
    bus = Bus(b.host, b.mqtt_port, SERVER_USER, config.server_mqtt_password,
              lambda topic, payload: engine.on_message(topic, payload), tls=b.tls)
    engine = Engine(matcher, bus.publish, records, users.phone_users, settings=Settings(threshold=m.match_threshold))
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
