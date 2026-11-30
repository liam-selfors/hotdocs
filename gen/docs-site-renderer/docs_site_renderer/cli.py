"""Command line: hotdocs docs-site build [--repo-root=<dir>] [--out=<dir>]."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from . import render_docs_site

USAGE = "usage: hotdocs docs-site build [--repo-root=<dir>] [--out=<dir>]"


def _usage_error(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    tokens = list(argv)
    values = {"--repo-root": ".", "--out": None}
    index = 0
    while index < len(tokens):
        token = tokens[index]
        name, sep, value = token.partition("=")
        if name not in values:
            return _usage_error(f"unknown argument {token}")
        if not sep:
            if index + 1 >= len(tokens):
                return _usage_error(f"{name} needs a value")
            index += 1
            value = tokens[index]
        values[name] = value
        index += 1

    repo_root = Path(values["--repo-root"])
    out_dir = Path(values["--out"]) if values["--out"] is not None else repo_root / "dist" / "docs-site"
    graph_path = repo_root / "verification" / "corpus-graph.json"
    if not graph_path.is_file():
        print(
            f"error: {graph_path} is missing; run hotdocs corpus-graph build first",
            file=sys.stderr,
        )
        return 1
    try:
        graph = json.loads(graph_path.read_text(encoding="utf-8"))
    except ValueError as exc:
        print(f"error: {graph_path} is not valid JSON: {exc}", file=sys.stderr)
        return 1

    render_docs_site(graph, out_dir)
    print(out_dir)
    return 0
