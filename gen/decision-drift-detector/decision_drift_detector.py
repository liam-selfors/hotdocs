"""Decision Drift Detector.

Flags live spec files whose `D<N>` citations point at a decision that has
since been superseded by a decision ratified after the citing file's own
last-modified commit (R-DRIFT-001/002), and reports everything affected by
altering a given decision (R-DRIFT-003). Purely diagnostic: reads only,
never writes, no network, no model calls.
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import duckdb

CITATION_RE = re.compile(r"\bD\d+\b")

USAGE = (
    "usage: hotdocs decision-drift [--format=json|text] [--repo-root=<dir>]\n"
    "       hotdocs decision-impact <decision-id> [--format=json|text] [--repo-root=<dir>]"
)

_SUBCOMMANDS = ("decision-drift", "decision-impact")
_FORMATS = ("json", "text")

_DEP_CACHE: dict = {}


class UsageError(Exception):
    """A usage error: not a git repository, unreadable path, missing history."""


# ---------------------------------------------------------------------------
# Dependency loading (R-DRIFT-004)
# ---------------------------------------------------------------------------


def _tool_root() -> Path:
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


def _load_dependency(repo_root, slug: str, module_name: str):
    key = (str(repo_root), module_name)
    if key in _DEP_CACHE:
        return _DEP_CACHE[key]
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    load_name = f"_decision_drift_detector_dep_{module_name}_{len(_DEP_CACHE)}"
    flat = base / f"{module_name}.py"
    if flat.is_file():
        spec = importlib.util.spec_from_file_location(load_name, flat)
    else:
        pkg = base / module_name
        spec = importlib.util.spec_from_file_location(
            load_name, pkg / "__init__.py", submodule_search_locations=[str(pkg)]
        )
    module = importlib.util.module_from_spec(spec)
    sys.modules[load_name] = module
    spec.loader.exec_module(module)
    _DEP_CACHE[key] = module
    return module


def _open_views(repo_root: Path):
    gqe = _load_dependency(repo_root, "graph-query-engine", "graph_query_engine")
    con = duckdb.connect()
    gqe.load_views(con, Path(repo_root))
    return con


# ---------------------------------------------------------------------------
# Git and filesystem helpers
# ---------------------------------------------------------------------------


def _git(repo_root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=str(repo_root), capture_output=True, text=True
    )


def _require_git(repo_root: Path) -> None:
    root = Path(repo_root)
    if not root.is_dir():
        raise UsageError(f"unreadable repo root: {root}")
    result = _git(root, "rev-parse", "--is-inside-work-tree")
    if result.returncode != 0 or result.stdout.strip() != "true":
        raise UsageError(f"not a git repository: {root}")


def _file_commit(repo_root: Path, rel: str) -> str:
    result = _git(repo_root, "log", "-1", "--format=%H", "--", rel)
    commit = result.stdout.strip()
    if result.returncode != 0 or not commit:
        raise UsageError(f"no commit history for cited file: {rel}")
    return commit


def _is_ancestor(repo_root: Path, older: str, newer: str) -> bool:
    return _git(repo_root, "merge-base", "--is-ancestor", older, newer).returncode == 0


def _live_citations(repo_root: Path) -> list:
    """[(relative posix path, [unique D-ids in first-appearance order])]."""
    root = Path(repo_root)
    out = []
    for path in sorted(p for p in (root / "specs").rglob("*.md") if p.is_file()):
        rel = path.relative_to(root).as_posix()
        if rel.startswith("specs/decisions/"):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        cited = list(dict.fromkeys(CITATION_RE.findall(text)))
        out.append((rel, cited))
    return out


def _decision_key(decision_id: str):
    return (len(decision_id), decision_id)


# ---------------------------------------------------------------------------
# Library
# ---------------------------------------------------------------------------


def find_decision_drift(repo_root: Path) -> dict:
    root = Path(repo_root)
    _require_git(root)
    con = _open_views(root)
    superseders: dict = {}
    for source_id, target_id in con.execute(
        "SELECT source_id, target_id FROM edges WHERE edge_type = 'supersedes'"
    ).fetchall():
        superseders.setdefault(target_id, set()).add(source_id)
    ratified = {
        did: commit
        for did, commit in con.execute(
            "SELECT id, last_ratified_commit FROM decision_lineage"
        ).fetchall()
    }
    con.close()

    latest_cache: dict = {}

    def latest_superseder(cited: str):
        if cited in latest_cache:
            return latest_cache[cited]
        seen: set = set()
        stack = [cited]
        while stack:
            current = stack.pop()
            for nxt in superseders.get(current, ()):
                if nxt not in seen and nxt != cited:
                    seen.add(nxt)
                    stack.append(nxt)
        candidates = [d for d in sorted(seen, key=_decision_key) if ratified.get(d)]
        best = None
        for cand in candidates:
            if best is None or (
                ratified[best] != ratified[cand]
                and _is_ancestor(root, ratified[best], ratified[cand])
            ):
                best = cand
        latest_cache[cited] = best
        return best

    entries = []
    for rel, cited_ids in _live_citations(root):
        file_commit = None
        for cited in cited_ids:
            sup = latest_superseder(cited)
            if sup is None:
                continue
            if file_commit is None:
                file_commit = _file_commit(root, rel)
            sup_commit = ratified[sup]
            if _is_ancestor(root, file_commit, sup_commit):
                entries.append(
                    {
                        "file": rel,
                        "cited_decision": cited,
                        "superseded_by": sup,
                        "file_commit": file_commit,
                        "superseder_ratified_commit": sup_commit,
                    }
                )
    return {"entries": entries}


def find_decision_impact(repo_root: Path, decision_id: str) -> dict:
    root = Path(repo_root)
    con = _open_views(root)
    dependents_of: dict = {}
    for source_id, target_id in con.execute(
        "SELECT source_id, target_id FROM edges "
        "WHERE edge_type IN ('supersedes', 'builds_on')"
    ).fetchall():
        dependents_of.setdefault(target_id, set()).add(source_id)
    con.close()

    seen: set = set()
    stack = [decision_id]
    while stack:
        current = stack.pop()
        for dep in dependents_of.get(current, ()):
            if dep not in seen and dep != decision_id:
                seen.add(dep)
                stack.append(dep)

    citing = [rel for rel, cited in _live_citations(root) if decision_id in cited]
    return {
        "decision_id": decision_id,
        "dependent_decisions": sorted(seen, key=_decision_key),
        "citing_files": citing,
    }


# ---------------------------------------------------------------------------
# CLI (R-DRIFT-005)
# ---------------------------------------------------------------------------


def _render_drift(report: dict) -> str:
    entries = report["entries"]
    if not entries:
        return "No decision drift candidates found."
    lines = [f"{len(entries)} decision drift candidate(s):"]
    for e in entries:
        lines.append(
            f"  {e['file']}: cites {e['cited_decision']}, superseded by "
            f"{e['superseded_by']} (file commit {e['file_commit']} predates "
            f"ratification {e['superseder_ratified_commit']})"
        )
    return "\n".join(lines)


def _render_impact(report: dict) -> str:
    lines = [f"Impact of altering {report['decision_id']}:"]
    deps = report["dependent_decisions"]
    lines.append(f"  Dependent decisions ({len(deps)}):")
    lines.extend(f"    {d}" for d in deps)
    files = report["citing_files"]
    lines.append(f"  Citing files ({len(files)}):")
    lines.extend(f"    {f}" for f in files)
    return "\n".join(lines)


def _usage_error(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    subcommand = None
    if args and args[0] in _SUBCOMMANDS:
        subcommand = args.pop(0)

    fmt = "text"
    repo_root = None
    positionals = []
    i = 0
    while i < len(args):
        token = args[i]
        name, eq, value = token.partition("=")
        if name in ("--format", "--repo-root"):
            if not eq:
                if i + 1 >= len(args):
                    return _usage_error(f"{name} requires a value")
                i += 1
                value = args[i]
            if name == "--format":
                if value not in _FORMATS:
                    return _usage_error(f"invalid --format value: {value}")
                fmt = value
            else:
                repo_root = value
        elif token.startswith("-"):
            return _usage_error(f"unknown argument: {token}")
        else:
            positionals.append(token)
        i += 1

    if subcommand is None:
        subcommand = "decision-impact" if positionals else "decision-drift"

    if subcommand == "decision-impact":
        if not positionals:
            return _usage_error("missing <decision-id>")
        if len(positionals) > 1:
            return _usage_error(f"unexpected argument: {positionals[1]}")
    elif positionals:
        return _usage_error(f"unexpected argument: {positionals[0]}")

    if repo_root is None:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True
        )
        if result.returncode != 0:
            return _usage_error("not a git repository")
        repo_root = result.stdout.strip()

    root = Path(repo_root)
    try:
        _require_git(root)
        if subcommand == "decision-drift":
            report = find_decision_drift(root)
            rendered = _render_drift(report)
        else:
            report = find_decision_impact(root, positionals[0])
            rendered = _render_impact(report)
    except UsageError as exc:
        return _usage_error(str(exc))

    if fmt == "json":
        print(json.dumps(report))
    else:
        print(rendered)
    return 0
