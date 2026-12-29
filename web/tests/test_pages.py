"""The tab pages: one address per tab, a shared header, and each role sees only its own pages."""
import re

import pytest
from fastapi.testclient import TestClient

from facefinder_web.app import create_app
from facefinder_web.config import load_or_create
from facefinder_web.db import Database
from facefinder_web.engine import Engine
from facefinder_web.records import Records
from facefinder_web.users import UserStore

ADMIN_TABS = ["search", "alerts", "phones", "history", "users", "settings"]


@pytest.fixture
def client(tmp_path, recording_broker):
    store = UserStore(Database(tmp_path / "t.db"))
    store.add("boss", "bosspass", "admin")
    store.add("alice", "alicepass", "phone")
    records = Records(store.db)
    engine = Engine(None, lambda t, p: None, records, store.phone_users)
    return TestClient(create_app(load_or_create(tmp_path), store, records, engine, recording_broker),
                      base_url="https://testserver")


def as_user(client, user, password):
    client.post("/login", data={"username": user, "password": password})
    return client


def current_tab(html):
    return re.findall(r'<a href="([^"]+)" aria-current="page"', html)


@pytest.mark.parametrize("tab", ADMIN_TABS)
def test_each_admin_tab_is_its_own_page_with_the_header(client, tab):
    r = as_user(client, "boss", "bosspass").get(f"/admin/{tab}")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    html = r.text
    assert "FaceFinder" in html and '<span class="role">Admin</span>' in html and ">boss<" in html
    assert all(f'href="/admin/{t}"' in html for t in ADMIN_TABS)
    assert current_tab(html) == [f"/admin/{tab}"]
    assert f'data-page="{tab}"' in html
    assert 'action="/logout"' in html


def test_admin_opens_on_search(client):
    r = as_user(client, "boss", "bosspass").get("/admin", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/admin/search"


def test_unknown_admin_tab_is_not_found(client):
    assert as_user(client, "boss", "bosspass").get("/admin/nope").status_code == 404


@pytest.mark.parametrize("url", ["/admin", "/admin/search", "/admin/users"])
def test_phone_users_cannot_open_admin_pages(client, url):
    assert as_user(client, "alice", "alicepass").get(url, follow_redirects=False).status_code == 403


@pytest.mark.parametrize("url", ["/admin/phones", "/phone/help"])
def test_logged_out_pages_go_to_login(client, url):
    r = client.get(url, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"


@pytest.mark.parametrize("url,current", [("/phone", "/phone"), ("/phone/help", "/phone/help")])
def test_phone_pages_have_camera_and_help_tabs(client, url, current):
    html = as_user(client, "alice", "alicepass").get(url).text
    assert '<span class="role">User</span>' in html and ">alice<" in html
    assert 'href="/phone"' in html and 'href="/phone/help"' in html and 'href="/admin/' not in html
    assert current_tab(html) == [current]


def test_camera_page_keeps_the_ids_the_phone_script_uses(client):
    html = as_user(client, "alice", "alicepass").get("/phone").text
    for el in ("video", "start", "search", "status", "error", "found", "foundTitle", "foundDetail", "logout"):
        assert f'id="{el}"' in html, el
    assert "/static/phone.js" in html


def test_admins_cannot_open_phone_pages(client):
    assert as_user(client, "boss", "bosspass").get("/phone/help").status_code == 403


def test_phone_stats_carry_their_status_tone(client):
    html = as_user(client, "boss", "bosspass").get("/admin/phones").text
    tones = re.findall(r'<div class="stat glass" data-tone="(\w+)"><span class="label">([^<]+)</span>', html)
    assert tones == [("ok", "Online"), ("warn", "Lost"), ("off", "Offline"), ("search", "In the current search")]
