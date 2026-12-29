"""Reads simple KEY=value settings files (the same files the shell scripts `source`)."""
import re
from pathlib import Path

_LINE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$")


def read_env(path: Path) -> dict[str, str]:
    """KEY=value per line; blank lines and # comments are skipped; a value may be 'quoted' or "quoted"."""
    out = {}
    for n, raw in enumerate(Path(path).read_text().splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        m = _LINE.match(raw)
        if not m:
            raise ValueError(f"{path}, line {n}: expected KEY=value, got {raw.strip()!r}")
        key, value = m.groups()
        if len(value) > 1 and value[0] in "'\"" and value[-1] == value[0]:
            value = value[1:-1]
        else:
            value = re.split(r"\s+#", value, maxsplit=1)[0]
        out[key] = value
    return out
