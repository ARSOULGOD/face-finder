"""Builds each tab page: the shared layout and header around the page's own content (static/pages/)."""
from html import escape
from pathlib import Path
from string import Template

PAGES = Path(__file__).parent / "static" / "pages"

# role -> [(page, tab label, address)]; the first tab is where the role lands
TABS = {
    "admin": [("search", "Search", "/admin/search"), ("alerts", "Alerts", "/admin/alerts"),
              ("phones", "Phones", "/admin/phones"), ("history", "History", "/admin/history"),
              ("users", "Users", "/admin/users"), ("settings", "Settings", "/admin/settings")],
    "phone": [("camera", "Camera", "/phone"), ("help", "Help", "/phone/help")],
}
ROLE_LABEL = {"admin": "Admin", "phone": "User"}
_MQTT = '<script src="/static/vendor/mqtt.min.js"></script>'
_SCRIPTS = {"admin": _MQTT + '<script type="module" src="/static/admin.js"></script>',  # every admin tab
            ("phone", "camera"): _MQTT + '<script type="module" src="/static/phone.js"></script>'}

MARK = ('<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" '
        'aria-hidden="true"><path d="M1.5 5V2.5a1 1 0 0 1 1-1H5M11 1.5h2.5a1 1 0 0 1 1 1V5M14.5 11v2.5a1 1 0 0 1-1 '
        '1H11M5 14.5H2.5a1 1 0 0 1-1-1V11"/><circle cx="8" cy="7" r="2.2"/><path d="M4.6 12.2c.8-1.4 2-2.1 3.4-2.1s2.6'
        '.7 3.4 2.1"/></svg>')


def tab_pages(role: str) -> list[str]:
    return [page for page, _, _ in TABS[role]]


def header(role: str, page: str, username: str) -> str:
    links = "".join(
        f'<a href="{url}" aria-current="page">{label}</a>' if p == page else f'<a href="{url}">{label}</a>'
        for p, label, url in TABS[role])
    return (f'<header class="bar glass">'
            f'<a class="brand" href="{TABS[role][0][2]}"><span class="mark">{MARK}</span>FaceFinder</a>'
            f'<nav class="tabs" aria-label="Pages">{links}</nav>'
            f'<div class="who"><span class="role">{ROLE_LABEL[role]}</span>'
            f'<span class="user">{escape(username)}</span>'
            f'<form method="post" action="/logout"><button id="logout" class="btn ghost" type="submit">Log out</button>'
            f'</form></div></header>')


def render(role: str, page: str, username: str) -> str:
    label = next(label for p, label, _ in TABS[role] if p == page)
    scripts = _SCRIPTS.get((role, page)) or _SCRIPTS.get(role, "")
    return Template((PAGES / "layout.html").read_text()).substitute(
        title=f"{label} · FaceFinder", role=role, page=page, header=header(role, page, username),
        main=(PAGES / role / f"{page}.html").read_text(), scripts=scripts)
