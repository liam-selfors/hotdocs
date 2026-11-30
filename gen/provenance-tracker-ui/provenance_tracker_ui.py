"""Provenance Tracker UI: a static, self-contained corpus readiness page."""

from __future__ import annotations

import html
import importlib.util
import json
import sys
from pathlib import Path

USAGE = (
    "usage: hotdocs track ui build [--changed=<id>...] [--repo-root=<dir>] "
    "[--out=<dir>] [--model=<model>] [--seed=<n>]"
)

_TONES = {
    "passing": "tone-ok",
    "failing": "tone-fail",
    "missing": "tone-warn",
    "not-attempted": "tone-neutral",
}

_LABELS = {
    "passing": "passing",
    "failing": "failing",
    "missing": "missing",
    "not-attempted": "not yet attempted",
}

_FILTERS = [
    ("all", "all"),
    ("passing", "passing"),
    ("failing", "failing"),
    ("missing", "missing"),
    ("not-attempted", "not yet attempted"),
]

_FLAGS = ("--changed", "--repo-root", "--out", "--model", "--seed")


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _tool_root():
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_provenance_tracker(repo_root):
    directory = Path(repo_root) / "gen" / "provenance-tracker"
    if not directory.is_dir():
        directory = _tool_root() / "gen" / "provenance-tracker"
    return _load_module("provenance_tracker", directory / "provenance_tracker.py")


def _load_ui_style():
    path = _tool_root() / "gen" / "ui-style" / "ui_style.py"
    return _load_module("ui_style", path)


def _read_attempts(repo_root, component_id):
    directory = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    return [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(directory.glob("*.json"))
    ]


def _component_status(result, attempts):
    if _get(result, "hit"):
        verification = _get(result, "verification_report")
        blocked = _get(_get(result, "license_scan"), "blocked")
        if _get(verification, "overall") == "pass" and not blocked:
            return "passing"
        return "failing"
    if attempts:
        return "missing"
    return "not-attempted"


def _capability_status(capability_id, result):
    report = _get(result, "capability_scenario_report")
    if _get(_get(report, capability_id), "overall") == "pass":
        return "passing"
    return "failing"


def _render_node(node):
    status = node["status"]
    parts = [
        '<li class="node status-%s %s" data-node-id="%s" data-kind="%s" data-status="%s">'
        % (
            status,
            _TONES[status],
            html.escape(node["id"], quote=True),
            node["kind"],
            status,
        ),
        '<span class="node-id">%s</span>' % html.escape(node["id"]),
        '<span class="node-kind muted">%s</span>' % node["kind"],
        '<span class="node-status">%s</span>' % _LABELS[status],
    ]
    for attempt in node["attempts"]:
        attempt_id = str(_get(attempt, "attempt_id"))
        parts.append(
            '<span class="attempt" data-attempt-id="%s">%s</span>'
            % (html.escape(attempt_id, quote=True), html.escape(attempt_id))
        )
    if node["retry_feedback"]:
        text = "--retry-feedback=" + ",".join(node["retry_feedback"])
        parts.append('<code class="retry-feedback">%s</code>' % html.escape(text))
    parts.append("</li>")
    return "".join(parts)


def _render_page(snapshot, style_element, script):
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
        '<p class="scope">Scope: %s</p>' % html.escape(str(snapshot["scope"])),
    ]
    if snapshot["changed_ids"] is not None:
        lines.append(
            '<p class="changed-ids">Changed: %s</p>'
            % html.escape(", ".join(snapshot["changed_ids"]))
        )
    lines.append('<div class="filters">')
    for value, label in _FILTERS:
        lines.append('<button type="button" data-filter="%s">%s</button>' % (value, label))
    lines.append("</div>")
    lines.append('<ul class="nodes">')
    for node in snapshot["nodes"]:
        lines.append(_render_node(node))
    lines.append("</ul>")
    data = json.dumps(snapshot, sort_keys=True).replace("</", "<\\/")
    lines.append(
        '<script type="application/json" id="tracker-snapshot">%s</script>' % data
    )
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
):
    out_dir = Path(out_dir)
    repo_root = Path(repo_root)
    tracker = _load_provenance_tracker(repo_root)
    report = tracker.check_readiness(repo_root, changed_ids, model, seed, llm_backend)

    graph_path = repo_root / "verification" / "corpus-graph.json"
    graph = json.loads(graph_path.read_text(encoding="utf-8"))

    nodes = []
    for component_id, result in (_get(report, "components") or {}).items():
        attempts = _read_attempts(repo_root, component_id)
        status = _component_status(result, attempts)
        retry_feedback = []
        if status in ("failing", "missing"):
            retry_feedback = list(tracker.last_requirement_failures(component_id, repo_root))
        if status == "passing":
            attempts = []
        nodes.append(
            {
                "id": component_id,
                "kind": "component",
                "status": status,
                "attempts": attempts,
                "retry_feedback": retry_feedback,
            }
        )
    for capability_id, result in (_get(report, "capabilities") or {}).items():
        nodes.append(
            {
                "id": capability_id,
                "kind": "capability",
                "status": _capability_status(capability_id, result),
                "attempts": [],
                "retry_feedback": [],
            }
        )
    nodes.sort(key=lambda node: node["id"])
    node_ids = {node["id"] for node in nodes}
    edges = [
        edge
        for edge in _get(graph, "edges")
        if _get(edge, "from") in node_ids and _get(edge, "to") in node_ids
    ]

    snapshot = {
        "scope": _get(report, "scope"),
        "changed_ids": changed_ids,
        "ready": _get(report, "ready"),
        "not_ready_reasons": list(_get(report, "not_ready_reasons")),
        "nodes": nodes,
        "edges": edges,
    }

    style_element = _load_ui_style().style_element()
    script = (Path(__file__).parent / "static" / "app.js").read_text(encoding="utf-8")
    page = _render_page(snapshot, style_element, script)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "index.html").write_text(page, encoding="utf-8")
    return snapshot


def _usage_error(cause):
    print("usage error: %s" % cause, file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    if argv[:3] != ["track", "ui", "build"]:
        return _usage_error("expected: track ui build")
    changed = []
    values = {}
    rest = argv[3:]
    index = 0
    while index < len(rest):
        token = rest[index]
        name, sep, value = token.partition("=")
        if name not in _FLAGS:
            return _usage_error("unknown argument %s" % token)
        if not sep:
            index += 1
            if index >= len(rest):
                return _usage_error("%s needs a value" % name)
            value = rest[index]
        if name == "--changed":
            changed.extend(value.split(","))
        else:
            values[name] = value
        index += 1

    seed = 0
    if "--seed" in values:
        try:
            seed = int(values["--seed"])
        except ValueError:
            return _usage_error("--seed must be an integer: %s" % values["--seed"])
    repo_root = Path(values.get("--repo-root", "."))
    out_dir = Path(values.get("--out", repo_root / ".hotdocs" / "ui"))
    changed_ids = changed or None

    graph_path = repo_root / "verification" / "corpus-graph.json"
    if not graph_path.is_file():
        return _usage_error(
            "missing %s; run hotdocs corpus-graph build first" % graph_path
        )

    try:
        render_tracker_ui(out_dir, repo_root, changed_ids, values.get("--model"), seed)
    except json.JSONDecodeError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1
    except ValueError as exc:
        return _usage_error(str(exc).replace("\n", " "))
    print(out_dir / "index.html")
    return 0
