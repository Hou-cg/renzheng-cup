"""Bootstrap local Python dependencies without pip.

pip is unusable in this sandbox: it unpacks into a tempfile.mkdtemp() directory
created with mode 0o700, which Windows ACLs make unreadable to the creating
process (WinError 5). This script instead downloads wheels straight from PyPI
and extracts them into a local library directory, so nothing outside the
workspace is modified.

Usage:
    python tools/bootstrap_deps.py --dest .pylibs matplotlib scipy
"""
from __future__ import annotations

import argparse
import json
import os
import re
import ssl
import sys
import urllib.request
import zipfile
from pathlib import Path

PYPI_JSON = "https://pypi.org/pypi/{name}/json"
CTX = ssl._create_unverified_context()
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) dsh-bootstrap"}

# Wheel tags to accept, best first.
TAGS = [
    "cp312-cp312-win_amd64",
    "cp312-abi3-win_amd64",
    "cp311-abi3-win_amd64",
    "py3-none-win_amd64",
    "py3-none-any",
    "py2.py3-none-any",
]

SKIP = {"numpy", "pandas"}  # already available in the runtime


def http_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
        return json.load(r)


def http_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=300, context=CTX) as r:
        return r.read()


def pick_wheel(files: list[dict]) -> dict | None:
    wheels = [f for f in files if f.get("packagetype") == "bdist_wheel"]
    by_tag = {}
    for w in wheels:
        for rank, tag in enumerate(TAGS):
            if w["filename"].endswith(tag + ".whl"):
                by_tag.setdefault(rank, w)
    if not by_tag:
        return None
    return by_tag[min(by_tag)]


def dist_name(req: str) -> str | None:
    """'numpy>=1.23 ; python_version>="3.9"' -> 'numpy'."""
    req = req.split(";", 1)[0].strip()
    if not req or "extra ==" in req:
        return None
    m = re.match(r"([A-Za-z0-9_.\-]+)", req)
    return m.group(1).lower().replace("_", "-") if m else None


def wheel_metadata(zf: zipfile.ZipFile) -> str | None:
    for n in zf.namelist():
        if n.endswith(".dist-info/METADATA"):
            return zf.read(n).decode("utf-8", "replace")
    return None


def requires(metadata: str) -> list[str]:
    out, capturing = [], False
    for line in metadata.splitlines():
        if line.startswith("Requires-Dist:"):
            capturing = True
            out.append(line.split(":", 1)[1].strip())
        elif capturing and line.startswith((" ", "\t")):
            out[-1] += line.strip()
        elif capturing:
            capturing = False
    return out


def version_of(metadata: str) -> str:
    for line in metadata.splitlines():
        if line.startswith("Version:"):
            return line.split(":", 1)[1].strip()
    return "?"


def extract_wheel(path: Path, dest: Path) -> None:
    with zipfile.ZipFile(path) as zf:
        for info in zf.infolist():
            name = info.filename
            if name.endswith("/"):
                continue
            parts = name.split("/")
            # <dist>.data/{purelib,platlib}/... -> dest root
            if len(parts) > 2 and parts[1] in ("purelib", "platlib"):
                target = dest.joinpath(*parts[2:])
            elif len(parts) > 1 and parts[1] == "scripts":
                continue
            else:
                target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as out:
                out.write(src.read())


def installed(dest: Path, name: str) -> bool:
    norm = name.replace("-", "_")
    return (dest / norm).exists() or (dest / (norm + ".py")).exists()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("packages", nargs="*", default=["matplotlib", "scipy"])
    ap.add_argument("--dest", default=".pylibs")
    args = ap.parse_args()

    dest = Path(args.dest).resolve()
    wheel_dir = dest.parent / ".wheels"
    dest.mkdir(parents=True, exist_ok=True)
    wheel_dir.mkdir(parents=True, exist_ok=True)

    pending = [p for p in (args.packages or ["matplotlib", "scipy"]) if p not in SKIP]
    done: list[tuple[str, str, str]] = []
    seen: set[str] = set()

    while pending:
        name = pending.pop(0)
        key = name.lower().replace("_", "-")
        if key in seen:
            continue
        seen.add(key)
        if key in SKIP:
            print(f"[skip] {key}: provided by runtime")
            continue
        try:
            meta = http_json(PYPI_JSON.format(name=key))
        except Exception as exc:  # noqa: BLE001
            print(f"[FAIL] {key}: metadata {exc!r}")
            return 1
        wheel = pick_wheel(meta["urls"])
        if wheel is None:
            print(f"[FAIL] {key}: no compatible wheel (py3.12/win_amd64)")
            return 1
        target = wheel_dir / wheel["filename"]
        if not target.exists():
            blob = http_bytes(wheel["url"])
            target.write_bytes(blob)
        try:
            with zipfile.ZipFile(target) as zf:
                md = wheel_metadata(zf)
                extract_wheel(target, dest)
        except Exception as exc:  # noqa: BLE001
            print(f"[FAIL] {key}: extract {exc!r}")
            return 1
        ver = version_of(md or "")
        done.append((key, ver, wheel["filename"]))
        print(f"[ok] {key} {ver} <- {wheel['filename']}")
        for req in requires(md or ""):
            dep = dist_name(req)
            if dep and dep not in seen and dep not in SKIP and not installed(dest, dep):
                pending.append(dep)

    print("\ninstalled into:", dest)
    for n, v, f in done:
        print(f"  {n:22s} {v:12s} {f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
