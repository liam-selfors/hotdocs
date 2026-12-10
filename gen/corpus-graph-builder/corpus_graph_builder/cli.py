"""`hotdocs corpus-graph build [--repo-root=<dir>]`."""

from __future__ import annotations

import sys
from pathlib import Path

from . import build_corpus_graph, write_corpus_graph

USAGE = "usage: hotdocs corpus-graph build [--repo-root=<dir>]"


class _UsageError(Exception):
    pass


def _parse(argv: list) -> Path:
    if not argv or argv[0] != "build":
        raise _UsageError("expected 'build'")
    repo_root = None
    rest = argv[1:]
    i = 0
    while i < len(rest):
        tok = rest[i]
        if tok.startswith("--repo-root="):
            repo_root = tok[len("--repo-root="):]
        elif tok == "--repo-root":
            if i + 1 >= len(rest):
                raise _UsageError("--repo-root requires a value")
            i += 1
            repo_root = rest[i]
        else:
            raise _UsageError(f"unknown argument: {tok}")
        i += 1
    return Path(repo_root) if repo_root is not None else Path.cwd()


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    try:
        repo_root = _parse(list(argv))
    except _UsageError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        print(USAGE, file=sys.stderr)
        return 2
    try:
        graph = build_corpus_graph(repo_root)
        path = write_corpus_graph(graph, repo_root)
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(path)
    return 0
