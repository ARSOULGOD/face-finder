"""The website: login, sessions, role guards and the pages. Later tasks add the MQTT proxy and admin APIs."""
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .config import Config
from .users import LoginThrottle, User, UserStore

STATIC = Path(__file__).parent / "static"


def _redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


def create_app(config: Config, users: UserStore, records, engine, broker,
               public_url: str | None = None, throttle: LoginThrottle | None = None) -> FastAPI:
    throttle = throttle or LoginThrottle()
    app = FastAPI()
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
        return FileResponse(STATIC / "phone.html")

    @app.get("/admin")
    def admin_page(user: User = Depends(require("admin"))):
        return FileResponse(STATIC / "admin.html")

    @app.get("/api/me")
    def me(user: User = Depends(current_user)):
        return {"username": user.username, "role": user.role, "brokerPassword": user.broker_password}

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
