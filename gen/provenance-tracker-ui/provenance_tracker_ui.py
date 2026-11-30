"""Provenance tracker UI: one self-contained page of corpus readiness."""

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

FILTERS = (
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


def _tool_root() -> Path:
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


def _load(repo_root: Path, slug: str, module_name: str):
    directory = Path(repo_root) / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    spec = importlib.util.spec_from_file_location(module_name, directory / f"{module_name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _read_attempts(repo_root: Path, component_id: str) -> list:
    directory = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    return [json.loads(path.read_text(encoding="utf-8")) for path in sorted(directory.glob("*.json"))]


def _component_node(pt, repo_root: Path, component_id: str, result) -> dict:
    if _get(result, "hit"):
        overall = _get(_get(result, "verification_report"), "overall")
        blocked = _get(_get(result, "license_scan"), "blocked")
        if overall == "pass" and not blocked:
            return {"id": component_id, "kind": "component", "status": "passing",
                    "attempts": [], "retry_feedback": []}
        status = "failing"
        attempts = _read_attempts(repo_root, component_id)
    else:
        attempts = _read_attempts(repo_root, component_id)
        if not attempts:
            return {"id": component_id, "kind": "component", "status": "not-attempted",
                    "attempts": [], "retry_feedback": []}
        status = "missing"
    feedback = list(pt.last_requirement_failures(component_id, repo_root))
    return {"id": component_id, "kind": "component", "status": status,
            "attempts": attempts, "retry_feedback": feedback}


def _capability_node(capability_id: str, result) -> dict:
    entry = _get(_get(result, "capability_scenario_report"), capability_id)
    status = "passing" if _get(entry, "overall") == "pass" else "failing"
    return {"id": capability_id, "kind": "capability", "status": status,
            "attempts": [], "retry_feedback": []}


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def _render_node(node: dict) -> str:
    status = node["status"]
    parts = [
        f'<li class="node status-{_esc(status)} {TONES[status]}" '
        f'data-node-id="{_esc(node["id"])}" data-kind="{_esc(node["kind"])}" '
        f'data-status="{_esc(status)}">',
        f'<span class="node-id">{_esc(node["id"])}</span> ',
        f'<span class="node-kind muted">{_esc(node["kind"])}</span> ',
        f'<span class="node-status">{_esc(LABELS[status])}</span>',
    ]
    if node["attempts"]:
        parts.append('<ol class="attempts">')
        for record in node["attempts"]:
            attempt_id = _esc(_get(record, "attempt_id"))
            parts.append(f'<li data-attempt-id="{attempt_id}">{attempt_id}</li>')
        parts.append("</ol>")
    if node["retry_feedback"]:
        text = "--retry-feedback=" + ",".join(node["retry_feedback"])
        parts.append(f'<code class="retry-feedback">{_esc(text)}</code>')
    parts.append("</li>")
    return "".join(parts)


def _render_page(snapshot: dict, style: str, script: str) -> str:
    data = json.dumps(snapshot, sort_keys=True, ensure_ascii=False).replace("</", "<\\/")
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
        f'<p>Scope: <span class="scope">{_esc(snapshot["scope"])}</span></p>',
    ]
    if snapshot["changed_ids"] is not None:
        changed = ", ".join(_esc(c) for c in snapshot["changed_ids"])
        lines.append(f'<p>Changed: <span class="changed-ids">{changed}</span></p>')
    ready_text = "ready" if snapshot["ready"] else "not ready"
    lines.append(f'<p class="ready">{ready_text}</p>')
    lines.append('<ul class="not-ready-reasons">')
    for reason in snapshot["not_ready_reasons"]:
        lines.append(f"<li>{_esc(reason)}</li>")
    lines.append("</ul>")
    lines.append('<div class="filters">')
    for value, label in FILTERS:
        lines.append(f'<button type="button" data-filter="{value}">{label}</button>')
    lines.append("</div>")
    lines.append('<ul class="nodes">')
    for node in snapshot["nodes"]:
        lines.append(_render_node(node))
    lines.append("</ul>")
    lines.append(f'<script type="application/json" id="tracker-snapshot">{data}</script>')
    lines.append('<script type="module">' + script + "\ninit(document);\n" + "</script>")
    lines.append("</body>")
    lines.append("</html>")
    return "\n".join(lines) + "\n"


def render_tracker_ui(
    out_dir: Path, repo_root: Path, changed_ids: list[str] | None = None,
    model: str | None = None, seed: int = 0, llm_backend=None,
) -> dict:
    repo_root = Path(repo_root)
    out_dir = Path(out_dir)
    pt = _load(repo_root, "provenance-tracker", "provenance_tracker")
    report = pt.check_readiness(repo_root, changed_ids, model, seed, llm_backend)

    graph_path = repo_root / "verification" / "corpus-graph.json"
    graph = json.loads(graph_path.read_text(encoding="utf-8"))

    components = _get(report, "components")
    capabilities = _get(report, "capabilities")
    nodes = [_component_node(pt, repo_root, cid, components[cid]) for cid in components]
    nodes += [_capability_node(pid, capabilities[pid]) for pid in capabilities]
    nodes.sort(key=lambda n: n["id"])
    ids = {n["id"] for n in nodes}
    edges = [e for e in graph["edges"] if e["from"] in ids and e["to"] in ids]

    snapshot = {
        "scope": _get(report, "scope"),
        "changed_ids": changed_ids,
        "ready": _get(report, "ready"),
        "not_ready_reasons": list(_get(report, "not_ready_reasons")),
        "nodes": nodes,
        "edges": edges,
    }

    ui_style = _load(repo_root, "ui-style", "ui_style")
    style = ui_style.style_element()
    script = (Path(__file__).parent / "static" / "app.js").read_text(encoding="utf-8")

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "index.html").write_bytes(_render_page(snapshot, style, script).encode("utf-8"))
    return snapshot


def _usage(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    if argv[:3] != ["track", "ui", "build"]:
        return _usage("expected: track ui build")
    rest = argv[3:]
    values: dict[str, str] = {}
    changed: list[str] | None = None
    i = 0
    while i < len(rest):
        token = rest[i]
        name, sep, value = token.partition("=")
        if name not in FLAGS:
            return _usage(f"unknown argument {token}")
        if not sep:
            if i + 1 >= len(rest):
                return _usage(f"{name} needs a value")
            value = rest[i + 1]
            i += 1
        i += 1
        if name == "--changed":
            changed = [*(changed or []), *value.split(",")]
        else:
            values[name] = value
    try:
        seed = int(values.get("--seed", "0"))
    except ValueError:
        return _usage(f"--seed must be an integer, got {values['--seed']}")
    repo_root = Path(values.get("--repo-root", "."))
    out_dir = Path(values.get("--out", str(repo_root / ".hotdocs" / "ui")))
    graph_path = repo_root / "verification" / "corpus-graph.json"
    if not graph_path.is_file():
        return _usage(f"missing {graph_path}; run hotdocs corpus-graph build first")
    try:
        render_tracker_ui(out_dir, repo_root, changed, values.get("--model"), seed)
    except json.JSONDecodeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        return _usage(" ".join(str(exc).split()))
    print(out_dir / "index.html")
    return 0
