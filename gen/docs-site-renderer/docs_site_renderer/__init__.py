"""Docs Site Renderer: renders corpus-graph.json into a static explorer site."""

from __future__ import annotations

import html
import importlib.util
import json
import sys
from pathlib import Path

__all__ = ["render_docs_site", "main"]

_TONES = {"ok": "ok", "over": "fail", "unknown": "neutral"}


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def _show(value) -> str:
    if value in (None, "", [], {}):
        return "(absent)"
    if isinstance(value, str):
        return value
    return json.dumps(value, sort_keys=True)


def _entries(value):
    if isinstance(value, dict):
        return list(value.items())
    return [(_get(item, "id"), item) for item in value or []]


def _tool_root() -> Path:
    for parent in Path(__file__).absolute().parents:
        if parent.name == "gen":
            return parent.parent


def _load_ui_style():
    path = _tool_root() / "gen" / "ui-style" / "ui_style.py"
    spec = importlib.util.spec_from_file_location("ui_style", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["ui_style"] = module
    spec.loader.exec_module(module)
    return module


def _read_asset() -> str:
    return (Path(__file__).parent.parent / "static" / "app.js").read_text(encoding="utf-8")


def _page(title: str, style: str, body: str, script: str = "") -> str:
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        f"<title>{_esc(title)}</title>\n"
        f"{style}\n"
        "</head>\n"
        "<body>\n"
        f"{body}"
        f"{script}"
        "</body>\n"
        "</html>\n"
    )


def _index_body(nodes: dict, edges: list) -> str:
    parts = [
        '<nav><a href="index.html">Graph</a> <a href="dashboard.html">Dashboard</a></nav>\n',
        "<h1>Corpus graph</h1>\n",
        '<input id="search" type="search" aria-label="Search nodes">\n',
        '<svg id="dag"></svg>\n',
        '<ul id="nodes">\n',
    ]
    for node_id in sorted(nodes):
        node_type = _get(nodes[node_id], "type")
        parts.append(
            f'<li class="node" data-id="{_esc(node_id)}" data-type="{_esc(node_type)}">'
            f'<a href="nodes/{_esc(node_id)}.html">{_esc(node_id)}</a> '
            f'<span class="muted">{_esc(node_type)}</span></li>\n'
        )
    parts.append("</ul>\n")
    parts.append('<ul id="edges">\n')
    for edge in edges:
        source = _get(edge, "from")
        target = _get(edge, "to")
        kind = _get(edge, "kind")
        parts.append(
            f'<li class="edge" data-from="{_esc(source)}" data-to="{_esc(target)}" '
            f'data-kind="{_esc(kind)}">{_esc(source)} {_esc(kind)} {_esc(target)}</li>\n'
        )
    parts.append("</ul>\n")
    return "".join(parts)


def _list(items) -> str:
    if not items:
        return "<p>(absent)</p>\n"
    return "<ul>\n" + "".join(f"<li>{_esc(_show(item))}</li>\n" for item in items) + "</ul>\n"


def _component_body(node) -> str:
    parts = []

    owners = _get(node, "owners")
    parts.append("<h2>Owners</h2>\n")
    parts.append(_list(owners))

    size_status = _get(node, "size_status")
    tone = _TONES.get(size_status, "neutral")
    parts.append("<h2>Size</h2>\n")
    parts.append(f'<p><span class="size tone-{tone}">size: {_esc(_show(size_status))}</span></p>\n')

    parts.append("<h2>Exemptions</h2>\n")
    parts.append(f"<p>sealed: {_esc(_show(_get(node, 'sealed')))}</p>\n")
    parts.append("<h3>Pinned overrides</h3>\n")
    parts.append(_list(_get(node, "pinned_overrides")))

    provenance = _get(node, "provenance")
    parts.append("<h2>Provenance</h2>\n")
    if provenance:
        parts.append("<dl>\n")
        for key in sorted(provenance):
            parts.append(f"<dt>{_esc(key)}</dt><dd>{_esc(_show(provenance[key]))}</dd>\n")
        parts.append("</dl>\n")
    else:
        parts.append("<p>(absent)</p>\n")

    verification = _get(node, "verification")
    requirements = _entries(_get(verification, "requirement_results"))
    parts.append("<h2>Requirements</h2>\n")
    if requirements:
        parts.append('<ul class="requirements">\n')
        for req_id, value in requirements:
            status = value if isinstance(value, str) else _get(value, "status")
            parts.append(f"<li>{_esc(_show(req_id))}: {_esc(_show(status))}</li>\n")
        parts.append("</ul>\n")
    else:
        parts.append("<p>(absent)</p>\n")

    criteria = _entries(_get(verification, "criteria"))
    parts.append("<h2>Acceptance criteria</h2>\n")
    if criteria:
        by_kind: dict = {}
        for crit_id, entry in criteria:
            by_kind.setdefault(_show(_get(entry, "kind")), []).append(
                (crit_id, _get(entry, "result"))
            )
        for kind in sorted(by_kind):
            parts.append(f"<h3>{_esc(kind)}</h3>\n<ul>\n")
            for crit_id, result in by_kind[kind]:
                parts.append(f"<li>{_esc(_show(crit_id))}: {_esc(_show(result))}</li>\n")
            parts.append("</ul>\n")
    else:
        parts.append("<p>(absent)</p>\n")

    documents = _get(node, "documents")
    parts.append("<h2>Documents</h2>\n")
    if documents:
        for path in sorted(documents):
            parts.append(f"<h3>{_esc(path)}</h3>\n<pre>{_esc(documents[path])}</pre>\n")
    else:
        parts.append("<p>(absent)</p>\n")

    return "".join(parts)


def _detail_body(node_id: str, node) -> str:
    node_type = _get(node, "type")
    body = (
        '<nav><a href="../index.html">Graph</a> <a href="../dashboard.html">Dashboard</a></nav>\n'
        f"<h1>{_esc(node_id)}</h1>\n"
        f'<p class="muted">{_esc(_show(node_type))}</p>\n'
    )
    if node_type == "component":
        body += _component_body(node)
    return body


def _table(title: str, rows) -> str:
    parts = [f"<h2>{_esc(title)}</h2>\n"]
    if not rows:
        parts.append("<p>(absent)</p>\n")
        return "".join(parts)
    parts.append("<table>\n")
    for key, value in rows:
        parts.append(f"<tr><th>{_esc(key)}</th><td>{_esc(_show(value))}</td></tr>\n")
    parts.append("</table>\n")
    return "".join(parts)


def _tally(values) -> list:
    counts: dict = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return sorted(counts.items())


def _dashboard_body(nodes: dict, edges: list, aggregates) -> str:
    aggregates = aggregates or {}
    components = [node for node in nodes.values() if _get(node, "type") == "component"]
    return (
        '<nav><a href="index.html">Graph</a> <a href="dashboard.html">Dashboard</a></nav>\n'
        "<h1>Corpus health</h1>\n"
        + _table("Aggregates", [(key, aggregates[key]) for key in sorted(aggregates)])
        + _table("Nodes by type", _tally(_show(_get(node, "type")) for node in nodes.values()))
        + _table("Edges by kind", _tally(_show(_get(edge, "kind")) for edge in edges))
        + _table("Size-cap distribution", _tally(_show(_get(node, "size_status")) for node in components))
    )


def render_docs_site(graph, out_dir: Path) -> None:
    out_dir = Path(out_dir)
    nodes = _get(graph, "nodes") or {}
    edges = _get(graph, "edges") or []
    aggregates = _get(graph, "aggregates")

    style = _load_ui_style().style_element()
    asset = _read_asset()

    (out_dir / "nodes").mkdir(parents=True, exist_ok=True)

    script = '<script type="module">' + asset + "\ninit(document);\n" + "</script>\n"
    (out_dir / "index.html").write_text(
        _page("Corpus graph", style, _index_body(nodes, edges), script), encoding="utf-8"
    )
    for node_id, node in nodes.items():
        (out_dir / "nodes" / f"{node_id}.html").write_text(
            _page(node_id, style, _detail_body(node_id, node)), encoding="utf-8"
        )
    (out_dir / "dashboard.html").write_text(
        _page("Corpus health", style, _dashboard_body(nodes, edges, aggregates)), encoding="utf-8"
    )


from .cli import main  # noqa: E402
