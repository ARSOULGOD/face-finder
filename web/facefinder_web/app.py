"""The website: login, sessions, role guards and the pages. Later tasks add the MQTT proxy and admin APIs."""
import asyncio
import io
import json
from pathlib import Path

import segno
import websockets
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile, WebSocket
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from . import pages
from .config import Config
from .engine import MAX_PHOTO_BYTES, MAX_PHOTOS, alert_json
from .settings import parse_settings, settings_json
from .users import LoginThrottle, User, UserStore

STATIC = Path(__file__).parent / "static"


def _redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


def _bad(message: str) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=400)


def _image(data: bytes | None) -> Response:
    if data is None:
        raise HTTPException(404)
    return Response(data, media_type="image/jpeg")


def create_app(config: Config, users: UserStore, records, engine, broker,
               public_url: str | None = None, throttle: LoginThrottle | None = None) -> FastAPI:
    throttle = throttle or LoginThrottle()
    # the body is read before any login check, so cap it: five photos plus form overhead
    app = FastAPI(max_body_size=MAX_PHOTOS * MAX_PHOTO_BYTES + 1_000_000)
    app.add_middleware(SessionMiddleware, secret_key=config.session_secret,
                       https_only=True, same_site="strict")
    app.state.config, app.state.users, app.state.records = config, users, records
    app.state.engine, app.state.broker, app.state.public_url = engine, broker, public_url
    app.state.throttle = throttle

    def current_user(request: Request) -> User:
        name = request.session.get("user")
        user = users.get(name) if name else None  # a removed user's session stops working at once
        if user is None:
            if request.url.path.startswith("/api/"):
                raise HTTPException(401)
            raise HTTPException(303, headers={"Location": "/login"})
        return user

    def require(role: str):
        def guard(user: User = Depends(current_user)) -> User:
            if user.role != role:
                raise HTTPException(403)
            return user
        return guard

    app.state.require = require  # for the routes later tasks add

    @app.get("/")
    def root(request: Request):
        name = request.session.get("user")
        user = users.get(name) if name else None
        return _redirect(f"/{user.role}" if user else "/login")

    @app.get("/login")
    def login_page():
        return FileResponse(STATIC / "login.html")

    @app.post("/login")
    def login(request: Request, username: str = Form(""), password: str = Form("")):
        user = None
        if not throttle.blocked(username):
            try:
                user = users.check(username, password)
            except UnicodeEncodeError:  # e.g. lone surrogates: cannot be a right password
                pass
            if user is None and users.get(username):  # only real accounts: keeps throttle memory bounded
                throttle.failed(username)
        if user is None:
            return _redirect("/login?error=1")
        throttle.succeeded(username)
        request.session["user"] = user.username
        return _redirect("/")

    @app.post("/logout")
    def logout(request: Request):
        request.session.clear()
        return _redirect("/login")

    @app.get("/phone")
    def phone_page(user: User = Depends(require("phone"))):
        return HTMLResponse(pages.render("phone", "camera", user.username))

    @app.get("/phone/help")
    def phone_help(user: User = Depends(require("phone"))):
        return HTMLResponse(pages.render("phone", "help", user.username))

    @app.get("/admin")
    def admin_home(user: User = Depends(require("admin"))):
        return _redirect("/admin/search")

    @app.get("/admin/{page}")
    def admin_page(page: str, user: User = Depends(require("admin"))):
        if page not in pages.tab_pages("admin"):
            raise HTTPException(404)
        return HTMLResponse(pages.render("admin", page, user.username))

    @app.get("/api/me")
    def me(user: User = Depends(current_user)):
        return {"username": user.username, "role": user.role, "brokerPassword": user.broker_password}

    admin = Depends(require("admin"))

    @app.get("/api/users", dependencies=[admin])
    def list_users():
        return [{"username": u.username, "role": u.role} for u in users.all()]

    @app.post("/api/users", status_code=201)
    def add_user(body: dict, _: User = admin):
        try:
            u = users.add(str(body.get("username", "")), str(body.get("password", "")), str(body.get("role", "")))
        except ValueError as e:
            return _bad(str(e))
        broker.put_user(u.username, u.broker_password, u.role)
        return Response(status_code=201)

    @app.delete("/api/users/{name}")
    def remove_user(name: str, me: User = admin):
        if name == me.username:
            return _bad("You can't remove yourself.")
        if not users.remove(name):
            raise HTTPException(404)
        broker.delete_user(name)
        s = engine.active
        if s is not None and s.phones is not None and name in s.phones:
            left = [p for p in s.phones if p != name]
            if left:
                engine.set_phones(left)
            else:
                engine.stop_search()  # nobody chosen is left; never widen to all phones
        return Response(status_code=204)

    @app.post("/api/search")
    def start_search(name: str = Form(""), phones: str = Form("all"),
                     photos: list[UploadFile] = File(default=[]), me: User = admin):
        try:
            chosen = None if phones == "all" else json.loads(phones)
            if chosen is not None and (not isinstance(chosen, list) or not all(isinstance(p, str) for p in chosen)):
                raise ValueError
        except ValueError:
            return _bad("Pick at least one phone.")
        if len(photos) > MAX_PHOTOS:
            return _bad("Pick at most 5 photos.")
        raw = [f.file.read(MAX_PHOTO_BYTES + 1) for f in photos]  # stop reading past the limit
        try:
            sid, note = engine.start_search(name, raw, chosen, me.username)
        except ValueError as e:
            return _bad(str(e))
        return {"id": sid, "name": name.strip(), "note": note}

    @app.get("/api/search", dependencies=[admin])
    def current_search():
        s = engine.active
        if s is None:
            return None
        return {"id": s.id, "name": s.name, "phones": s.phones,
                "faces": [f"/api/searches/{s.id}/photos/{i}?kind=face" for i in range(len(s.photos))]}

    @app.put("/api/search/phones", dependencies=[admin])
    def change_phones(body: dict):
        try:
            engine.set_phones(body.get("phones"))
        except ValueError as e:
            return _bad(str(e))
        return {}

    @app.delete("/api/search", status_code=204, dependencies=[admin])
    def stop_search():
        engine.stop_search()

    @app.get("/api/searches", dependencies=[admin])
    def history():
        return records.searches()

    @app.get("/api/searches/{sid}/photos/{i}", dependencies=[admin])
    def search_photo(sid: int, i: int, kind: str = "photo"):
        if kind not in ("photo", "face"):
            raise HTTPException(404)
        return _image(records.photo(sid, i, kind))

    @app.get("/api/searches/{sid}/alerts", dependencies=[admin])
    def search_alerts(sid: int):
        found = [s for s in records.searches() if s["id"] == sid]
        if not found:
            raise HTTPException(404)
        return [alert_json(a, found[0]["name"])[1] for a in records.alerts(sid)]

    @app.delete("/api/searches/{sid}", dependencies=[admin])
    def delete_search(sid: int):
        if engine.active is not None and engine.active.id == sid:
            engine.stop_search()
        if not records.delete_search(sid):
            raise HTTPException(404)
        return Response(status_code=204)

    @app.get("/api/alerts/{aid}/image", dependencies=[admin])
    def alert_image(aid: int):
        return _image(records.alert_image(aid))

    @app.get("/api/phones", dependencies=[admin])
    def phones():
        return engine.phones()

    @app.get("/api/phones/{user}/locations", dependencies=[admin])
    def phone_locations(user: str):
        return records.locations(user)

    @app.delete("/api/phones/{user}/locations", status_code=204, dependencies=[admin])
    def clear_locations(user: str):
        records.clear_locations(user)

    @app.get("/api/settings", dependencies=[admin])
    def get_settings():
        return settings_json(engine.settings)

    @app.put("/api/settings", dependencies=[admin])
    def put_settings(body: dict):
        try:
            new = parse_settings(body, engine.settings)
        except ValueError as e:
            return _bad(str(e))
        engine.set_settings(new)
        return settings_json(new)

    @app.get("/api/link", dependencies=[admin])
    def link():
        return {"url": app.state.public_url}

    @app.get("/api/link/qr.svg", dependencies=[admin])
    def link_qr():
        if not app.state.public_url:
            raise HTTPException(404)
        buf = io.BytesIO()
        segno.make(app.state.public_url).save(buf, kind="svg", scale=4, xmldecl=False)
        return Response(buf.getvalue(), media_type="image/svg+xml")

    @app.websocket("/mqtt")
    async def mqtt_proxy(ws: WebSocket):
        name = ws.session.get("user")
        if not name or users.get(name) is None:
            await ws.close(4401)
            return
        await ws.accept(subprotocol="mqtt")
        try:
            async with websockets.connect(config.broker.ws_url, subprotocols=["mqtt"]) as up:
                async def to_broker():
                    while True:
                        await up.send(await ws.receive_bytes())

                async def to_phone():
                    async for msg in up:
                        await ws.send_bytes(msg if isinstance(msg, bytes) else msg.encode())

                tasks = [asyncio.ensure_future(to_broker()), asyncio.ensure_future(to_phone())]
                _, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for t in pending:
                    t.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)  # a side that ended is not an error
        except (OSError, websockets.WebSocketException):
            pass  # broker unreachable: just drop the phone, it reconnects
        finally:
            try:
                await ws.close()
            except Exception:
                pass  # the phone is already gone

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
