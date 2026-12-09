"""Provenance Tracker UI: a static, self-contained corpus-readiness page."""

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


def _load_file(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_dependency(name, slug, repo_root):
    directory = Path(repo_root) / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    return _load_file(name, directory / f"{name}.py")


def _attempts(root, component_id):
    directory = root / ".hotdocs" / "attempts" / component_id
    return [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(directory.glob("*.json"))
    ]


def _component_status(result, records):
    if _get(result, "hit"):
        passed = _get(_get(result, "verification_report"), "overall") == "pass"
        blocked = _get(_get(result, "license_scan"), "blocked")
        return "passing" if passed and not blocked else "failing"
    return "missing" if records else "not-attempted"


def _esc(value):
    return html.escape(str(value), quote=True)


def _node_html(node):
    status = node["status"]
    parts = [
        f'<li class="node status-{status} {_TONES[status]}" '
        f'data-node-id="{_esc(node["id"])}" data-kind="{_esc(node["kind"])}" '
        f'data-status="{status}">',
        f'<span class="node-id">{_esc(node["id"])}</span> '
        f'<span class="muted">{_esc(node["kind"])}</span> '
        f'<span class="node-status">{_LABELS[status]}</span>',
        '<ol class="attempts">',
    ]
    for record in node["attempts"]:
        attempt_id = _esc(record.get("attempt_id"))
        parts.append(f'<li data-attempt-id="{attempt_id}">{attempt_id}</li>')
    parts.append("</ol>")
    if node["retry_feedback"]:
        joined = _esc(",".join(node["retry_feedback"]))
        parts.append(f'<code class="retry-feedback">--retry-feedback={joined}</code>')
    parts.append("</li>")
    return "\n".join(parts)


def _page(snapshot, style, script):
    data = json.dumps(snapshot, sort_keys=True).replace("</", "<\\/")
    lines = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        "<title>Provenance tracker</title>",
        style,
        "</head>",
        "<body>",
        "<h1>Provenance tracker</h1>",
        f'<p class="scope">scope: {_esc(snapshot["scope"])}</p>',
    ]
    if snapshot["changed_ids"] is not None:
        changed = _esc(", ".join(snapshot["changed_ids"]))
        lines.append(f'<p class="changed-ids">changed: {changed}</p>')
    lines.append('<div class="filters">')
    for value, text in _FILTERS:
        lines.append(f'<button type="button" data-filter="{value}">{text}</button>')
    lines.append("</div>")
    lines.append('<ul class="nodes">')
    for node in snapshot["nodes"]:
        lines.append(_node_html(node))
    lines.append("</ul>")
    lines.append(
        f'<script type="application/json" id="tracker-snapshot">{data}</script>'
    )
    lines.append('<script type="module">' + script + "\ninit(document);\n</script>")
    lines.append("</body>")
    lines.append("</html>")
    return "\n".join(lines) + "\n"


def render_tracker_ui(
    out_dir, repo_root, changed_ids=None, model=None, seed=0, llm_backend=None
):
    root = Path(repo_root)
    tracker = _load_dependency("provenance_tracker", "provenance-tracker", repo_root)
    report = tracker.check_readiness(repo_root, changed_ids, model, seed, llm_backend)
    graph_path = root / "verification" / "corpus-graph.json"
    graph = json.loads(graph_path.read_text(encoding="utf-8"))

    nodes = []
    for component_id, result in dict(_get(report, "components")).items():
        records = _attempts(root, component_id)
        status = _component_status(result, records)
        attempts = []
        feedback = []
        if status in ("failing", "missing"):
            attempts = records
            feedback = list(tracker.last_requirement_failures(component_id, repo_root))
        nodes.append({
            "id": component_id,
            "kind": "component",
            "status": status,
            "attempts": attempts,
            "retry_feedback": feedback,
        })
    for capability_id, result in dict(_get(report, "capabilities")).items():
        entry = _get(_get(result, "capability_scenario_report"), capability_id)
        status = "passing" if _get(entry, "overall") == "pass" else "failing"
        nodes.append({
            "id": capability_id,
            "kind": "capability",
            "status": status,
            "attempts": [],
            "retry_feedback": [],
        })
    nodes.sort(key=lambda node: node["id"])
    ids = {node["id"] for node in nodes}
    edges = [
        {"from": edge["from"], "to": edge["to"], "kind": edge["kind"]}
        for edge in graph["edges"]
        if edge["from"] in ids and edge["to"] in ids
    ]

    snapshot = {
        "scope": _get(report, "scope"),
        "changed_ids": changed_ids,
        "ready": _get(report, "ready"),
        "not_ready_reasons": list(_get(report, "not_ready_reasons")),
        "nodes": nodes,
        "edges": edges,
    }

    ui_style = _load_file("ui_style", _tool_root() / "gen" / "ui-style" / "ui_style.py")
    script = (Path(__file__).parent / "static" / "app.js").read_text(encoding="utf-8")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(
        _page(snapshot, ui_style.style_element(), script), encoding="utf-8"
    )
    return snapshot


class _UsageError(Exception):
    pass


def _parse(argv):
    if argv[:3] != ["track", "ui", "build"]:
        raise _UsageError("expected 'track ui build'")
    rest = argv[3:]
    values = {"--changed": [], "--repo-root": ".", "--out": None,
              "--model": None, "--seed": "0"}
    index = 0
    while index < len(rest):
        token = rest[index]
        name, eq, value = token.partition("=")
        if name not in _FLAGS:
            raise _UsageError(f"unknown argument: {token}")
        if not eq:
            index += 1
            if index >= len(rest):
                raise _UsageError(f"{name} requires a value")
            value = rest[index]
        if name == "--changed":
            values["--changed"].extend(value.split(","))
        else:
            values[name] = value
        index += 1
    try:
        values["--seed"] = int(values["--seed"])
    except ValueError:
        raise _UsageError(f"--seed must be an integer: {values['--seed']}")
    return values


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    try:
        values = _parse(list(argv))
    except _UsageError as exc:
        return _usage_error(str(exc))
    repo_root = Path(values["--repo-root"])
    out_dir = values["--out"]
    if out_dir is None:
        out_dir = repo_root / ".hotdocs" / "ui"
    out_dir = Path(out_dir)
    changed = values["--changed"] or None
    try:
        render_tracker_ui(
            out_dir, repo_root, changed, values["--model"], values["--seed"]
        )
    except FileNotFoundError as exc:
        return _usage_error(
            f"missing {exc.filename}; run hotdocs corpus-graph build first"
        )
    except json.JSONDecodeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        return _usage_error(str(exc))
    print(out_dir / "index.html")
    return 0
