"""`hotdocs docs-site build [--repo-root=<dir>] [--out=<dir>]`."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from . import render_docs_site

USAGE = "usage: hotdocs docs-site build [--repo-root=<dir>] [--out=<dir>]"

_FLAGS = ("--repo-root", "--out")


class _UsageError(Exception):
    pass


def _parse(argv: list[str]) -> dict:
    values: dict = {}
    index = 0
    while index < len(argv):
        token = argv[index]
        name, eq, value = token.partition("=")
        if name not in _FLAGS:
            raise _UsageError(f"unknown argument {token}")
        if not eq:
            if index + 1 == len(argv):
                raise _UsageError(f"{name} needs a value")
            index += 1
            value = argv[index]
        values[name] = value
        index += 1
    return values


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    try:
        values = _parse(list(argv))
    except _UsageError as error:
        print(f"usage error: {error}", file=sys.stderr)
        print(USAGE, file=sys.stderr)
        return 2
    repo_root = Path(values.get("--repo-root", "."))
    out_dir = Path(values.get("--out", repo_root / "dist" / "docs-site"))
    path = repo_root / "verification" / "corpus-graph.json"
    if not path.exists():
        print(f"error: {path} is missing; run hotdocs corpus-graph build first", file=sys.stderr)
        return 1
    try:
        graph = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        print(f"error: {path} is not valid JSON: {error}", file=sys.stderr)
        return 1
    render_docs_site(graph, out_dir)
    print(out_dir)
    return 0
