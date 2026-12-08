"""Provenance tracker UI: one self-contained readiness page, built at build time."""

from __future__ import annotations

import html
import importlib.util
import json
import sys
from collections.abc import Mapping
from pathlib import Path

TONES = {
    "passing": "tone-ok",
    "failing": "tone-fail",
    "missing": "tone-warn",
    "not-attempted": "tone-neutral",
}
LABELS = {
    "passing": "passing",
    "failing": "failing",
    "missing": "missing",
    "not-attempted": "not yet attempted",
}
FILTERS = [
    ("all", "all"),
    ("passing", "passing"),
    ("failing", "failing"),
    ("missing", "missing"),
    ("not-attempted", "not yet attempted"),
]
FLAGS = ("changed", "repo-root", "out", "model", "seed")
USAGE = (
    "usage: hotdocs track ui build [--changed=<id>...] [--repo-root=<dir>] "
    "[--out=<dir>] [--model=<model>] [--seed=<n>]"
)


class _InputError(ValueError):
    """An existing JSON input failed to parse."""


class _UsageError(Exception):
    """A command-line usage error."""


def _get(obj, key):
    if isinstance(obj, Mapping):
        return obj.get(key)
    return getattr(obj, key, None)


def _tool_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent


def _load_module(directory: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, directory / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_dependency(repo_root: Path, slug: str, name: str):
    directory = repo_root / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    return _load_module(directory, name)


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise _InputError(f"{path}: {error}") from error


def _read_attempts(repo_root: Path, component_id: str) -> list:
    directory = repo_root / ".hotdocs" / "attempts" / component_id
    return [_read_json(path) for path in sorted(directory.glob("*.json"))]


def _component_status(result, attempts: list) -> str:
    if _get(result, "hit"):
        passing = _get(_get(result, "verification_report"), "overall") == "pass" and not _get(
            _get(result, "license_scan"), "blocked"
        )
        return "passing" if passing else "failing"
    return "missing" if attempts else "not-attempted"


def _capability_status(capability_id: str, result) -> str:
    overall = _get(_get(_get(result, "capability_scenario_report"), capability_id), "overall")
    return "passing" if overall == "pass" else "failing"


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def _render_node(node: dict) -> str:
    status = node["status"]
    lines = [
        f'<li class="node status-{_esc(status)} {TONES[status]}" data-node-id="{_esc(node["id"])}" '
        f'data-kind="{_esc(node["kind"])}" data-status="{_esc(status)}">',
        f'<code>{_esc(node["id"])}</code> <span class="muted">{_esc(node["kind"])}</span> '
        f"<span>{_esc(LABELS[status])}</span>",
    ]
    if node["retry_feedback"]:
        text = "--retry-feedback=" + ",".join(str(r) for r in node["retry_feedback"])
        lines.append(f'<code class="retry-feedback">{_esc(text)}</code>')
    lines.append("<ol>")
    for attempt in node["attempts"]:
        attempt_id = _get(attempt, "attempt_id")
        lines.append(f'<li data-attempt-id="{_esc(attempt_id)}">{_esc(attempt_id)}</li>')
    lines.append("</ol>")
    lines.append("</li>")
    return "\n".join(lines)


def _render_page(snapshot: dict, style_element: str, script: str) -> str:
    lines = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        "<title>Provenance tracker</title>",
        style_element,
        "</head>",
        "<body>",
        "<h1>Provenance tracker</h1>",
        f'<p>Scope: <strong data-scope="{_esc(snapshot["scope"])}">{_esc(snapshot["scope"])}</strong></p>',
    ]
    if snapshot["changed_ids"] is not None:
        changed = ", ".join(f"<code>{_esc(c)}</code>" for c in snapshot["changed_ids"])
        lines.append(f"<p>Changed: {changed}</p>")
    lines.append("<ul>")
    for reason in snapshot["not_ready_reasons"]:
        lines.append(f"<li>{_esc(reason)}</li>")
    lines.append("</ul>")
    lines.append("<div>")
    for value, label in FILTERS:
        lines.append(f'<button type="button" data-filter="{value}">{label}</button>')
    lines.append("</div>")
    lines.append("<ul>")
    for node in snapshot["nodes"]:
        lines.append(_render_node(node))
    lines.append("</ul>")
    data = json.dumps(snapshot, sort_keys=True, ensure_ascii=False).replace("</", "<\\/")
    lines.append(f'<script type="application/json" id="tracker-snapshot">{data}</script>')
    lines.append('<script type="module">' + script + "\ninit(document);\n" + "</script>")
    lines.append("</body>")
    lines.append("</html>")
    return "\n".join(lines) + "\n"


def render_tracker_ui(
    out_dir: Path,
    repo_root: Path,
    changed_ids: list[str] | None = None,
    model: str | None = None,
    seed: int = 0,
    llm_backend=None,
) -> dict:
    out_dir = Path(out_dir)
    repo_root = Path(repo_root)
    tracker = _load_dependency(repo_root, "provenance-tracker", "provenance_tracker")
    report = tracker.check_readiness(repo_root, changed_ids, model, seed, llm_backend)

    nodes = []
    for component_id, result in _get(report, "components").items():
        attempts = _read_attempts(repo_root, component_id)
        status = _component_status(result, attempts)
        if status in ("failing", "missing"):
            feedback = list(tracker.last_requirement_failures(component_id, repo_root))
        else:
            attempts, feedback = [], []
        nodes.append(
            {"id": component_id, "kind": "component", "status": status,
             "attempts": attempts, "retry_feedback": feedback}
        )
    for capability_id, result in _get(report, "capabilities").items():
        nodes.append(
            {"id": capability_id, "kind": "capability",
             "status": _capability_status(capability_id, result),
             "attempts": [], "retry_feedback": []}
        )
    nodes.sort(key=lambda node: node["id"])

    graph = _read_json(repo_root / "verification" / "corpus-graph.json")
    ids = {node["id"] for node in nodes}
    edges = [edge for edge in graph["edges"] if edge["from"] in ids and edge["to"] in ids]

    snapshot = {
        "scope": _get(report, "scope"),
        "changed_ids": changed_ids,
        "ready": _get(report, "ready"),
        "not_ready_reasons": list(_get(report, "not_ready_reasons")),
        "nodes": nodes,
        "edges": edges,
    }

    ui_style = _load_module(_tool_root() / "gen" / "ui-style", "ui_style")
    script = (Path(__file__).parent / "static" / "app.js").read_text(encoding="utf-8")
    page = _render_page(snapshot, ui_style.style_element(), script)

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "index.html").write_bytes(page.encode("utf-8"))
    return snapshot


def _parse(argv: list) -> dict:
    if argv[:3] != ["track", "ui", "build"]:
        raise _UsageError("expected 'track ui build'")
    options = {"repo-root": ".", "out": None, "model": None, "seed": "0"}
    changed = None
    rest = argv[3:]
    index = 0
    while index < len(rest):
        token = rest[index]
        name, eq, value = token.partition("=")
        if not name.startswith("--") or name[2:] not in FLAGS:
            raise _UsageError(f"unknown argument {token}")
        if not eq:
            index += 1
            if index >= len(rest):
                raise _UsageError(f"{name} needs a value")
            value = rest[index]
        flag = name[2:]
        if flag == "changed":
            changed = (changed or []) + value.split(",")
        else:
            options[flag] = value
        index += 1
    try:
        seed = int(options["seed"])
    except ValueError:
        raise _UsageError(f"--seed must be an integer, got {options['seed']}") from None
    repo_root = Path(options["repo-root"])
    out = Path(options["out"]) if options["out"] is not None else repo_root / ".hotdocs" / "ui"
    return {"changed": changed, "repo_root": repo_root, "out": out,
            "model": options["model"], "seed": seed}


def _usage_error(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    try:
        args = _parse(list(argv))
    except _UsageError as error:
        return _usage_error(str(error))
    graph_path = args["repo_root"] / "verification" / "corpus-graph.json"
    if not graph_path.is_file():
        return _usage_error(f"missing {graph_path}; run hotdocs corpus-graph build first")
    try:
        render_tracker_ui(args["out"], args["repo_root"], args["changed"], args["model"], args["seed"])
    except _InputError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except ValueError as error:
        return _usage_error(str(error))
    print(args["out"] / "index.html")
    return 0
