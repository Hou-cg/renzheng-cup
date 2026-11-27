"""Deep-merge a JSON payload into a path of the decision log (agent helper).

The skill expects the agent, not the user, to maintain ``state/decision_log.json``.
This helper keeps that maintenance reproducible: it merges a payload into one
sub-tree, preserves everything else, and writes atomically.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path


def deep_merge(dst, src):
    if isinstance(dst, dict) and isinstance(src, dict):
        for key, value in src.items():
            dst[key] = deep_merge(dst.get(key), value) if key in dst else value
        return dst
    return src


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", required=True)
    ap.add_argument("--path", required=True, help="dot path, e.g. stages.0")
    ap.add_argument("--payload", required=True)
    args = ap.parse_args()

    log_path = Path(args.log)
    data = json.loads(log_path.read_text(encoding="utf-8"))
    payload = json.loads(Path(args.payload).read_text(encoding="utf-8"))

    node = data
    if args.path not in (".", "root", ""):
        for part in args.path.split("."):
            node = node.setdefault(part, {})
    deep_merge(node, payload)

    text = json.dumps(data, ensure_ascii=False, indent=2)
    fd, tmp = tempfile.mkstemp(dir=str(log_path.parent), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text + "\n")
    os.replace(tmp, log_path)
    print(f"patched {args.path} -> {log_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
