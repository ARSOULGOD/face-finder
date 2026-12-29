"""Solace SEMP v2 setup: per-user ACL profiles and client usernames."""
import httpx

SERVER_USER = "ff-server"
_PHONE_PUB = ["ff/frames/$client-username", "ff/hb/$client-username", "ff/status/$client-username"]
_PHONE_SUB = ["ff/ack/$client-username", "ff/search/$client-username", "ff/alert/$client-username"]


class BrokerAdmin:
    def __init__(self, semp_url: str, admin_password: str, vpn: str = "default", admin_user: str = "admin"):
        self.vpn = vpn
        self.http = httpx.Client(base_url=semp_url, auth=(admin_user, admin_password), timeout=15)

    def _send(self, method, path, body=None, ok_status=()):
        r = self.http.request(method, path, json=body)
        if r.is_success:
            return r
        err = r.json().get("meta", {}).get("error", {}) if r.content else {}
        if err.get("status") in ok_status:
            return r
        raise RuntimeError(f"SEMP {method} {path}: {r.status_code} {err.get('description', r.text)}")

    def _create(self, path, body):
        self._send("POST", path, body, ok_status=("ALREADY_EXISTS",))

    def _acl_profile(self, name, connect, publish, subscribe, pub_exc=(), sub_exc=()):
        base = f"/msgVpns/{self.vpn}/aclProfiles"
        self._create(base, {"aclProfileName": name, "clientConnectDefaultAction": connect,
                            "publishTopicDefaultAction": publish, "subscribeTopicDefaultAction": subscribe})
        for t in pub_exc:
            self._create(f"{base}/{name}/publishTopicExceptions",
                         {"aclProfileName": name, "publishTopicException": t, "publishTopicExceptionSyntax": "mqtt"})
        for t in sub_exc:
            self._create(f"{base}/{name}/subscribeTopicExceptions",
                         {"aclProfileName": name, "subscribeTopicException": t, "subscribeTopicExceptionSyntax": "mqtt"})

    def ensure_setup(self, server_password: str) -> None:
        vpn = f"/msgVpns/{self.vpn}"
        self._send("PATCH", vpn, {"authenticationBasicType": "internal"})
        self._send("PATCH", f"{vpn}/clientUsernames/default", {"enabled": False})
        self._acl_profile("ff-phone", "allow", "disallow", "disallow", _PHONE_PUB, _PHONE_SUB)
        self._acl_profile("ff-admin", "allow", "disallow", "disallow", (), ["ff/admin/#"])
        self._acl_profile("ff-server", "allow", "allow", "allow")
        self.put_user(SERVER_USER, server_password, "server")

    def put_user(self, username: str, password: str, role: str) -> None:
        profile = {"phone": "ff-phone", "admin": "ff-admin", "server": "ff-server"}[role]
        self._send("PUT", f"/msgVpns/{self.vpn}/clientUsernames/{username}",
                   {"clientUsername": username, "password": password, "aclProfileName": profile,
                    "clientProfileName": "default", "enabled": True})

    def delete_user(self, username: str) -> None:
        path = f"/msgVpns/{self.vpn}/clientUsernames/{username}"
        self._send("PATCH", path, {"enabled": False}, ok_status=("NOT_FOUND",))
        self._send("DELETE", path, ok_status=("NOT_FOUND",))


def sync_broker(broker, users, server_password: str) -> None:
    """Make the broker's logins match the user table (run at every start)."""
    broker.ensure_setup(server_password)
    for u in users.all():
        broker.put_user(u.username, u.broker_password, u.role)
