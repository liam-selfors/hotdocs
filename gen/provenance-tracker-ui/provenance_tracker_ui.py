"""Provenance Tracker UI: one static, self-contained readiness page."""

import html
import importlib.util
import json
import sys
from pathlib import Path

USAGE = (
    "usage: hotdocs track ui build [--changed=<id>...] [--repo-root=<dir>] "
    "[--out=<dir>] [--model=<model>] [--seed=<n>]"
)

_FLAGS = ("--changed", "--repo-root", "--out", "--model", "--seed")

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

_FILTERS = (
    ("all", "all"),
    ("passing", "passing"),
    ("failing", "failing"),
    ("missing", "missing"),
    ("not-attempted", "not yet attempted"),
)


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _tool_root():
    gen_dir = next(p for p in Path(__file__).resolve().parents if p.name == "gen")
    return gen_dir.parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_provenance_tracker(repo_root):
    directory = Path(repo_root) / "gen" / "provenance-tracker"
    if not directory.is_dir():
        directory = _tool_root() / "gen" / "provenance-tracker"
    return _load("provenance_tracker", directory / "provenance_tracker.py")


def _load_ui_style():
    return _load("ui_style", _tool_root() / "gen" / "ui-style" / "ui_style.py")


def _read_attempts(repo_root, component_id):
    directory = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    return [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(directory.glob("*.json"))
    ]


def _component_node(tracker, repo_root, component_id, result):
    attempts = []
    retry_feedback = []
    if _get(result, "hit"):
        report = _get(result, "verification_report")
        license_scan = _get(result, "license_scan")
        if _get(report, "overall") == "pass" and not _get(license_scan, "blocked"):
            status = "passing"
        else:
            status = "failing"
            attempts = _read_attempts(repo_root, component_id)
    else:
        attempts = _read_attempts(repo_root, component_id)
        status = "missing" if attempts else "not-attempted"
    if status in ("failing", "missing"):
        retry_feedback = list(tracker.last_requirement_failures(component_id, repo_root))
    return {
        "id": component_id,
        "kind": "component",
        "status": status,
        "attempts": attempts,
        "retry_feedback": retry_feedback,
    }


def _capability_node(capability_id, result):
    scenario_report = _get(result, "capability_scenario_report")
    entry = _get(scenario_report, capability_id)
    status = "passing" if _get(entry, "overall") == "pass" else "failing"
    return {
        "id": capability_id,
        "kind": "capability",
        "status": status,
        "attempts": [],
        "retry_feedback": [],
    }


def _esc(value):
    return html.escape(str(value), quote=True)


def _render_node(node):
    status = node["status"]
    lines = [
        f'<li class="node status-{_esc(status)} {_TONES[status]}" '
        f'data-node-id="{_esc(node["id"])}" data-kind="{_esc(node["kind"])}" '
        f'data-status="{_esc(status)}">',
        f'<span class="node-id">{_esc(node["id"])}</span> '
        f'<span class="muted">{_esc(node["kind"])}</span> '
        f'<span class="status">{_esc(_LABELS[status])}</span>',
        '<ol class="attempts">',
    ]
    for record in node["attempts"]:
        attempt_id = _esc(_get(record, "attempt_id"))
        lines.append(f'<li data-attempt-id="{attempt_id}">{attempt_id}</li>')
    lines.append("</ol>")
    if node["retry_feedback"]:
        feedback = "--retry-feedback=" + ",".join(node["retry_feedback"])
        lines.append(f'<code class="retry-feedback">{_esc(feedback)}</code>')
    lines.append("</li>")
    return "\n".join(lines)


def _render_page(snapshot, style, script):
    parts = [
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
        changed = ", ".join(str(c) for c in snapshot["changed_ids"])
        parts.append(f'<p class="changed-ids">changed: {_esc(changed)}</p>')
    parts.append('<div class="filters">')
    for value, label in _FILTERS:
        parts.append(f'<button type="button" data-filter="{value}">{label}</button>')
    parts.append("</div>")
    parts.append('<ul class="nodes">')
    for node in snapshot["nodes"]:
        parts.append(_render_node(node))
    parts.append("</ul>")
    data = json.dumps(snapshot, sort_keys=True, ensure_ascii=True).replace("</", "<\\/")
    parts.append(f'<script type="application/json" id="tracker-snapshot">{data}</script>')
    parts.append('<script type="module">' + script + "\ninit(document);\n</script>")
    parts.append("</body>")
    parts.append("</html>")
    return "\n".join(parts) + "\n"


def render_tracker_ui(
    out_dir, repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,
):
    out_dir = Path(out_dir)
    repo_root = Path(repo_root)
    tracker = _load_provenance_tracker(repo_root)
    report = tracker.check_readiness(repo_root, changed_ids, model, seed, llm_backend)

    graph_path = repo_root / "verification" / "corpus-graph.json"
    graph = json.loads(graph_path.read_text(encoding="utf-8"))

    nodes = []
    components = _get(report, "components") or {}
    for component_id in components:
        nodes.append(
            _component_node(tracker, repo_root, component_id, components[component_id])
        )
    capabilities = _get(report, "capabilities") or {}
    for capability_id in capabilities:
        nodes.append(_capability_node(capability_id, capabilities[capability_id]))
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
        "not_ready_reasons": list(_get(report, "not_ready_reasons") or []),
        "nodes": nodes,
        "edges": edges,
    }

    style = _load_ui_style().style_element()
    script = (Path(__file__).parent / "static" / "app.js").read_text(encoding="utf-8")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "index.html").write_bytes(
        _render_page(snapshot, style, script).encode("utf-8")
    )
    return snapshot


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    args = list(argv)
    if args[:3] != ["track", "ui", "build"]:
        return _usage_error("expected: track ui build")
    values = {flag: [] for flag in _FLAGS}
    rest = args[3:]
    i = 0
    while i < len(rest):
        token = rest[i]
        name, sep, value = token.partition("=")
        if name not in values:
            return _usage_error(f"unknown argument {token}")
        if not sep:
            i += 1
            if i == len(rest):
                return _usage_error(f"{name} needs a value")
            value = rest[i]
        values[name].append(value)
        i += 1

    seed = 0
    if values["--seed"]:
        try:
            seed = int(values["--seed"][-1])
        except ValueError:
            return _usage_error(f"--seed must be an integer: {values['--seed'][-1]}")

    changed_ids = None
    if values["--changed"]:
        changed_ids = [part for value in values["--changed"] for part in value.split(",")]

    repo_root = Path(values["--repo-root"][-1]) if values["--repo-root"] else Path(".")
    out_dir = (
        Path(values["--out"][-1]) if values["--out"] else repo_root / ".hotdocs" / "ui"
    )
    model = values["--model"][-1] if values["--model"] else None

    try:
        render_tracker_ui(out_dir, repo_root, changed_ids, model, seed)
    except FileNotFoundError:
        graph_path = repo_root / "verification" / "corpus-graph.json"
        return _usage_error(
            f"missing {graph_path}; run hotdocs corpus-graph build first"
        )
    except json.JSONDecodeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        return _usage_error(str(exc).replace("\n", " "))
    print(out_dir / "index.html")
    return 0
