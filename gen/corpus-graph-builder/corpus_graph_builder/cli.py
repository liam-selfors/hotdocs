"""`hotdocs corpus-graph build [--repo-root=<dir>]`."""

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
    argv = list(argv)
    if not argv:
        return _usage_error("missing command 'build'")
    if argv[0] != "build":
        return _usage_error(f"unknown command {argv[0]!r}")
    repo_root = "."
    i = 1
    while i < len(argv):
        token = argv[i]
        if token.startswith("--repo-root="):
            repo_root = token[len("--repo-root="):]
        elif token == "--repo-root":
            if i + 1 >= len(argv):
                return _usage_error("--repo-root requires a value")
            i += 1
            repo_root = argv[i]
        else:
            return _usage_error(f"unknown argument {token!r}")
        i += 1

    from . import build_corpus_graph, write_corpus_graph

    try:
        root = Path(repo_root)
        path = write_corpus_graph(build_corpus_graph(root), root)
    except Exception as exc:  # building failed
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(path)
    return 0
