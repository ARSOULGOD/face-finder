"""Command line: python -m facefinder_web.manage create-user NAME --role admin|phone [--data DIR]"""
import argparse
import getpass as _getpass
from pathlib import Path

from .config import DEFAULT_DATA_DIR, load_or_create
from .db import Database
from .users import UserStore


def main(argv: list[str], getpass=_getpass.getpass) -> int:
    p = argparse.ArgumentParser(prog="manage")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create-user")
    c.add_argument("name")
    c.add_argument("--role", required=True, choices=["admin", "phone"])
    c.add_argument("--data", type=Path, default=DEFAULT_DATA_DIR)
    args = p.parse_args(argv)
    password = getpass("Password: ")
    if password != getpass("Password again: "):
        print("Passwords don't match.")
        return 1
    try:
        UserStore(Database(load_or_create(args.data).db_path)).add(args.name, password, args.role)
    except ValueError as e:
        print(e)
        return 1
    print(f"Created {args.role} {args.name}.")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main(sys.argv[1:]))
