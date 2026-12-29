from facefinder_web.config import load_or_create
from facefinder_web.db import Database
from facefinder_web.manage import main
from facefinder_web.users import UserStore


def test_manage_creates_admin(tmp_path):
    assert main(["create-user", "boss", "--role", "admin", "--data", str(tmp_path)],
                getpass=lambda _: "secret1") == 0
    user = UserStore(Database(load_or_create(tmp_path).db_path)).get("boss")
    assert user.role == "admin"


def test_manage_mismatch(tmp_path, capsys):
    answers = iter(["secret1", "secret2"])
    assert main(["create-user", "boss", "--role", "admin", "--data", str(tmp_path)],
                getpass=lambda _: next(answers)) == 1
    assert "Passwords don't match." in capsys.readouterr().out


def test_manage_prints_value_error(tmp_path, capsys):
    assert main(["create-user", "Bad Name", "--role", "phone", "--data", str(tmp_path)],
                getpass=lambda _: "secret1") == 1
    assert "Username: lowercase" in capsys.readouterr().out
