"""`hotdocs corpus-graph build` command."""

from __future__ import annotations

import sys
from pathlib import Path

USAGE = "usage: hotdocs corpus-graph build [--repo-root=<dir>]"


def _usage_error(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    args = list(argv)
    if not args:
        return _usage_error("missing command 'build'")
    if args[0] != "build":
        return _usage_error(f"unknown command '{args[0]}'")

    repo_root = Path.cwd()
    rest = args[1:]
    i = 0
    while i < len(rest):
        token = rest[i]
        if token.startswith("--repo-root="):
            repo_root = Path(token[len("--repo-root="):])
        elif token == "--repo-root":
            if i + 1 >= len(rest):
                return _usage_error("--repo-root requires a value")
            i += 1
            repo_root = Path(rest[i])
        else:
            return _usage_error(f"unknown argument '{token}'")
        i += 1

    from . import build_corpus_graph, write_corpus_graph

    try:
        graph = build_corpus_graph(repo_root)
        path = write_corpus_graph(graph, repo_root)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(str(path))
    return 0
