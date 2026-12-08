"""Decision Drift Detector.

Flags live spec files citing a decision that has since been superseded by a
decision ratified after the citing file's own last-touching commit
(R-DRIFT-001/002), and reports what altering a decision would affect
(R-DRIFT-003). Purely diagnostic; never a gate.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

__all__ = [
    "UsageError",
    "find_decision_drift",
    "find_decision_impact",
    "main",
]

CITATION_RE = re.compile(r"\bD\d+\b")

_DEP_SLUG = "graph-query-engine"
_DEP_MODULE = "graph_query_engine"

_MODULE_CACHE: dict = {}

_USAGE_DRIFT = "usage: hotdocs decision-drift [--format=json|text] [--repo-root=<dir>]"
_USAGE_IMPACT = (
    "usage: hotdocs decision-impact <decision-id> "
    "[--format=json|text] [--repo-root=<dir>]"
)
_USAGES = {"decision-drift": _USAGE_DRIFT, "decision-impact": _USAGE_IMPACT}


class UsageError(Exception):
    """A usage error: reported by main as exit code 2."""


# ---------------------------------------------------------------------------
# Dependency loading (R-DRIFT-004)
# ---------------------------------------------------------------------------


def _tool_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent
    return Path(__file__).resolve().parent


def _load_graph_query_engine(repo_root):
    key = (str(repo_root), _DEP_MODULE)
    if key in _MODULE_CACHE:
        return _MODULE_CACHE[key]
    dep_dir = Path(repo_root) / "gen" / _DEP_SLUG
    if not dep_dir.is_dir():
        dep_dir = _tool_root() / "gen" / _DEP_SLUG
    flat = dep_dir / f"{_DEP_MODULE}.py"
    digest = hashlib.sha256(str(dep_dir.resolve()).encode("utf-8")).hexdigest()[:16]
    name = f"_decision_drift_dep_{_DEP_MODULE}_{digest}"
    if flat.is_file():
        spec = importlib.util.spec_from_file_location(name, str(flat))
    else:
        pkg_dir = dep_dir / _DEP_MODULE
        spec = importlib.util.spec_from_file_location(
            name,
            str(pkg_dir / "__init__.py"),
            submodule_search_locations=[str(pkg_dir)],
        )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    _MODULE_CACHE[key] = module
    return module


def _dep_attr(obj, name):
    if isinstance(obj, dict):
        return obj[name]
    return getattr(obj, name)


def _open_views(repo_root):
    import duckdb

    gqe = _load_graph_query_engine(repo_root)
    con = duckdb.connect()
    con.execute("INSTALL yaml FROM community")
    con.execute("LOAD yaml")
    _dep_attr(gqe, "load_views")(con, Path(repo_root))
    return con


# ---------------------------------------------------------------------------
# Corpus and git helpers
# ---------------------------------------------------------------------------


def _decision_sort_key(decision_id: str):
    return (int(decision_id[1:]), decision_id)


def _live_citations(repo_root) -> dict:
    """Map each live spec file's repo-relative path to its unique citations."""
    root = Path(repo_root)
    specs = root / "specs"
    decisions = specs / "decisions"
    result = {}
    for path in sorted(specs.rglob("*.md")):
        if decisions in path.parents:
            continue
        text = path.read_text(encoding="utf-8")
        cited = sorted(set(CITATION_RE.findall(text)), key=_decision_sort_key)
        result[path.relative_to(root).as_posix()] = cited
    return result


def _git(repo_root, *args):
    return subprocess.run(
        ["git", *args],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
    )


def _require_git(repo_root) -> None:
    if _git(repo_root, "rev-parse", "--git-dir").returncode != 0:
        raise UsageError(f"not a git repository: {repo_root}")


def _is_ancestor(repo_root, older: str, newer: str) -> bool:
    return _git(repo_root, "merge-base", "--is-ancestor", older, newer).returncode == 0


def _file_commit(repo_root, rel_path: str) -> str:
    commit = _git(repo_root, "log", "-1", "--format=%H", "--", rel_path).stdout.strip()
    if not commit:
        raise UsageError(f"no commit history for cited file: {rel_path}")
    return commit


def _transitive(start: str, reverse_adj: dict) -> set:
    seen = set()
    stack = [start]
    while stack:
        current = stack.pop()
        for nxt in reverse_adj.get(current, ()):
            if nxt not in seen and nxt != start:
                seen.add(nxt)
                stack.append(nxt)
    return seen


def _reverse_adjacency(con, edge_types) -> dict:
    placeholders = ", ".join("?" for _ in edge_types)
    rows = con.execute(
        f"SELECT source_id, target_id FROM edges WHERE edge_type IN ({placeholders})",
        list(edge_types),
    ).fetchall()
    adj: dict = {}
    for source_id, target_id in rows:
        adj.setdefault(target_id, set()).add(source_id)
    return adj


# ---------------------------------------------------------------------------
# Library
# ---------------------------------------------------------------------------


def find_decision_drift(repo_root: Path) -> dict:
    _require_git(repo_root)
    con = _open_views(repo_root)
    superseders = _reverse_adjacency(con, ("supersedes",))
    ratified = {
        row[0]: row[1]
        for row in con.execute(
            "SELECT id, last_ratified_commit FROM decision_lineage"
        ).fetchall()
        if row[1]
    }

    latest_cache: dict = {}

    def latest_superseder(decision_id):
        if decision_id not in latest_cache:
            candidates = sorted(
                (d for d in _transitive(decision_id, superseders) if d in ratified),
                key=_decision_sort_key,
            )
            best = None
            for cand in candidates:
                if best is None or _is_ancestor(repo_root, ratified[best], ratified[cand]):
                    best = cand
            latest_cache[decision_id] = best
        return latest_cache[decision_id]

    entries = []
    for rel_path, cited in _live_citations(repo_root).items():
        for decision_id in cited:
            superseder = latest_superseder(decision_id)
            if superseder is None:
                continue
            file_commit = _file_commit(repo_root, rel_path)
            superseder_commit = ratified[superseder]
            if _is_ancestor(repo_root, file_commit, superseder_commit):
                entries.append(
                    {
                        "file": rel_path,
                        "cited_decision": decision_id,
                        "superseded_by": superseder,
                        "file_commit": file_commit,
                        "superseder_ratified_commit": superseder_commit,
                    }
                )
    return {"entries": entries}


def find_decision_impact(repo_root: Path, decision_id: str) -> dict:
    con = _open_views(repo_root)
    dependents_adj = _reverse_adjacency(con, ("supersedes", "builds_on"))
    dependents = sorted(_transitive(decision_id, dependents_adj), key=_decision_sort_key)
    citing = [
        rel_path
        for rel_path, cited in _live_citations(repo_root).items()
        if decision_id in cited
    ]
    return {
        "decision_id": decision_id,
        "dependent_decisions": dependents,
        "citing_files": citing,
    }


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def _render_drift_text(report: dict) -> str:
    entries = report["entries"]
    if not entries:
        return "No decision drift candidates."
    lines = [f"{len(entries)} decision drift candidate(s):"]
    for e in entries:
        lines.append(
            f"  {e['file']}: cites {e['cited_decision']}, superseded by "
            f"{e['superseded_by']} (file commit {e['file_commit']} predates "
            f"ratification {e['superseder_ratified_commit']})"
        )
    return "\n".join(lines)


def _render_impact_text(report: dict) -> str:
    lines = [f"Impact of altering {report['decision_id']}:"]
    lines.append("Dependent decisions:")
    lines.extend(f"  {d}" for d in report["dependent_decisions"] or ["(none)"])
    lines.append("Citing files:")
    lines.extend(f"  {f}" for f in report["citing_files"] or ["(none)"])
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI (R-DRIFT-005)
# ---------------------------------------------------------------------------


def _usage_error(cause: str, command) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    if command in _USAGES:
        print(_USAGES[command], file=sys.stderr)
    else:
        print(_USAGE_DRIFT, file=sys.stderr)
        print(_USAGE_IMPACT, file=sys.stderr)
    return 2


def _parse(tokens: list, command: str) -> dict:
    opts = {"format": "text", "repo_root": None, "positionals": []}
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        matched = None
        for flag in ("--format", "--repo-root"):
            if tok == flag:
                if i + 1 >= len(tokens):
                    raise UsageError(f"{flag} requires a value")
                matched = (flag, tokens[i + 1])
                i += 1
            elif tok.startswith(flag + "="):
                matched = (flag, tok[len(flag) + 1:])
        if matched is not None:
            flag, value = matched
            if flag == "--format":
                if value not in ("json", "text"):
                    raise UsageError(f"invalid --format value: {value}")
                opts["format"] = value
            else:
                opts["repo_root"] = value
        elif tok.startswith("-"):
            raise UsageError(f"unknown argument: {tok}")
        else:
            opts["positionals"].append(tok)
        i += 1
    allowed = 1 if command == "decision-impact" else 0
    if len(opts["positionals"]) > allowed:
        raise UsageError(f"unexpected argument: {opts['positionals'][allowed]}")
    if command == "decision-impact" and not opts["positionals"]:
        raise UsageError("missing <decision-id>")
    return opts


def _resolve_repo_root(value) -> Path:
    if value is None:
        proc = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True
        )
        if proc.returncode != 0:
            raise UsageError("not a git repository")
        return Path(proc.stdout.strip())
    root = Path(value)
    if not root.is_dir():
        raise UsageError(f"unreadable --repo-root: {value}")
    _require_git(root)
    return root


def main(argv: list | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    command = argv[0] if argv else None
    try:
        if command not in _USAGES:
            raise UsageError(
                "missing subcommand" if command is None else f"unknown subcommand: {command}"
            )
        opts = _parse(argv[1:], command)
        repo_root = _resolve_repo_root(opts["repo_root"])
        if command == "decision-drift":
            report = find_decision_drift(repo_root)
            text = _render_drift_text(report)
        else:
            report = find_decision_impact(repo_root, opts["positionals"][0])
            text = _render_impact_text(report)
    except UsageError as exc:
        return _usage_error(str(exc), command)
    if opts["format"] == "json":
        print(json.dumps(report, indent=2))
    else:
        print(text)
    return 0
