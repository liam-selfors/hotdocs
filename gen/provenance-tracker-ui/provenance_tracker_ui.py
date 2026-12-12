"""Provenance Tracker UI: one self-contained page of corpus readiness."""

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

FLAGS = ("--changed", "--repo-root", "--out", "--model", "--seed")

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

FILTERS = ("all", "passing", "failing", "missing", "not-attempted")


def _get(value, key):
    if isinstance(value, dict):
        return value.get(key)
    return getattr(value, key, None)


def _tool_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_tracker(repo_root: Path):
    base = Path(repo_root) / "gen" / "provenance-tracker"
    if not base.is_dir():
        base = _tool_root() / "gen" / "provenance-tracker"
    return _load_module("provenance_tracker", base / "provenance_tracker.py")


def _load_ui_style():
    return _load_module("ui_style", _tool_root() / "gen" / "ui-style" / "ui_style.py")


def _load_attempts(root: Path, component_id: str) -> list:
    directory = root / ".hotdocs" / "attempts" / component_id
    return [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(directory.glob("*.json"))
    ]


def _e(value) -> str:
    return html.escape(str(value), quote=True)


def _node_html(node: dict) -> str:
    status = node["status"]
    parts = [
        f'<li class="node status-{status} {TONES[status]}" '
        f'data-node-id="{_e(node["id"])}" data-kind="{_e(node["kind"])}" '
        f'data-status="{status}">',
        f'<span>{_e(node["id"])}</span> <span class="muted">{_e(node["kind"])}</span> '
        f"<span>{LABELS[status]}</span>",
        "<ol>",
    ]
    for attempt in node["attempts"]:
        parts.append(
            f'<li data-attempt-id="{_e(attempt["attempt_id"])}">'
            f'{_e(attempt["attempt_id"])}</li>'
        )
    parts.append("</ol>")
    if node["retry_feedback"]:
        text = "--retry-feedback=" + ",".join(node["retry_feedback"])
        parts.append(f'<code class="retry-feedback">{_e(text)}</code>')
    parts.append("</li>")
    return "\n".join(parts)


def _page(snapshot: dict, style: str, script: str) -> str:
    data = json.dumps(snapshot, sort_keys=True).replace("</", "<\\/")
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
        f'<p>Scope: <span class="scope">{_e(snapshot["scope"])}</span></p>',
    ]
    if snapshot["changed_ids"] is not None:
        changed = ", ".join(_e(cid) for cid in snapshot["changed_ids"])
        parts.append(f'<p>Changed: <span class="changed-ids">{changed}</span></p>')
    parts.append("<ul>")
    for reason in snapshot["not_ready_reasons"]:
        parts.append(f"<li>{_e(reason)}</li>")
    parts.append("</ul>")
    parts.append("<div>")
    for name in FILTERS:
        parts.append(f'<button type="button" data-filter="{name}">{LABELS.get(name, name)}</button>')
    parts.append("</div>")
    parts.append("<ul>")
    for node in snapshot["nodes"]:
        parts.append(_node_html(node))
    parts.append("</ul>")
    parts.append(f'<script type="application/json" id="tracker-snapshot">{data}</script>')
    parts.append('<script type="module">' + script + "\ninit(document);\n" + "</script>")
    parts.append("</body>")
    parts.append("</html>")
    return "\n".join(parts) + "\n"


def render_tracker_ui(
    out_dir: Path,
    repo_root: Path,
    changed_ids: list[str] | None = None,
    model: str | None = None,
    seed: int = 0,
    llm_backend=None,
) -> dict:
    root = Path(repo_root)
    graph_path = root / "verification" / "corpus-graph.json"
    graph = json.loads(graph_path.read_text(encoding="utf-8"))

    tracker = _load_tracker(root)
    report = tracker.check_readiness(repo_root, changed_ids, model, seed, llm_backend)

    nodes = []
    for component_id, result in _get(report, "components").items():
        attempts = _load_attempts(root, component_id)
        if _get(result, "hit"):
            overall = _get(_get(result, "verification_report"), "overall")
            blocked = _get(_get(result, "license_scan"), "blocked")
            status = "passing" if overall == "pass" and not blocked else "failing"
        else:
            status = "missing" if attempts else "not-attempted"
        feedback = []
        if status in ("failing", "missing"):
            feedback = list(tracker.last_requirement_failures(component_id, repo_root))
        if status == "passing":
            attempts = []
        nodes.append({
            "id": component_id,
            "kind": "component",
            "status": status,
            "attempts": attempts,
            "retry_feedback": feedback,
        })
    for capability_id, result in _get(report, "capabilities").items():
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

    style = _load_ui_style().style_element()
    script = (Path(__file__).parent / "static" / "app.js").read_text(encoding="utf-8")

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_bytes(_page(snapshot, style, script).encode("utf-8"))
    return snapshot


def _usage_error(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if list(argv[:3]) != ["track", "ui", "build"]:
        return _usage_error("expected: track ui build")

    values = {flag: [] for flag in FLAGS}
    i = 3
    while i < len(argv):
        token = argv[i]
        name, eq, value = token.partition("=")
        if name not in FLAGS:
            return _usage_error(f"unknown argument {token}")
        if not eq:
            if i + 1 >= len(argv):
                return _usage_error(f"{name} needs a value")
            i += 1
            value = argv[i]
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
    out_dir = Path(values["--out"][-1]) if values["--out"] else repo_root / ".hotdocs" / "ui"
    model = values["--model"][-1] if values["--model"] else None

    try:
        render_tracker_ui(out_dir, repo_root, changed_ids, model, seed)
    except FileNotFoundError as exc:
        return _usage_error(f"missing {exc.filename}; run hotdocs corpus-graph build first")
    except json.JSONDecodeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        return _usage_error(str(exc))

    print(out_dir / "index.html")
    return 0
