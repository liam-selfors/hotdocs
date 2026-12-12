"""Docs Site Renderer: renders corpus-graph.json into a static graph/docs explorer.

A pure presentation layer: every page is a function of the CorpusGraph
alone. The only other files read are this component's own asset
``static/app.js`` and the tool's own ``ui_style`` stylesheet module.
"""

from __future__ import annotations

import html
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

__all__ = ["render_docs_site", "main"]

_ASSET = Path(__file__).parent.parent / "static" / "app.js"

_TONES = {"ok": "tone-ok", "over": "tone-fail", "unknown": "tone-neutral"}

_ABSENT = '<p class="muted">absent</p>'


def _get(obj, key):
    """Read ``key`` from a dict or an attribute-bearing object."""
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _e(value) -> str:
    return html.escape(_text(value), quote=True)


def _text(value) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, sort_keys=True)


def _or_absent(value, render) -> str:
    return render(value) if value else _ABSENT


def _tool_root() -> Path:
    here = Path(__file__).absolute()
    return next(parent.parent for parent in here.parents if parent.name == "gen")


def _load_ui_style():
    path = _tool_root() / "gen" / "ui-style" / "ui_style.py"
    spec = importlib.util.spec_from_file_location("ui_style", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["ui_style"] = module
    spec.loader.exec_module(module)
    return module


def _page(title: str, style: str, nav: str, body: str, script: str = "") -> str:
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{_e(title)}</title>\n"
        f"{style}\n"
        "</head>\n"
        "<body>\n"
        f"{nav}\n"
        "<main>\n"
        f"{body}"
        "</main>\n"
        f"{script}"
        "</body>\n"
        "</html>\n"
    )


def _nav(prefix: str) -> str:
    return (
        f'<nav><a href="{prefix}index.html">Graph</a> '
        f'<a href="{prefix}dashboard.html">Dashboard</a></nav>'
    )


def _table(table_id: str, header: tuple, rows: list) -> str:
    head = "".join(f"<th>{_e(cell)}</th>" for cell in header)
    body = "".join(
        "<tr>" + "".join(f"<td>{_e(cell)}</td>" for cell in row) + "</tr>\n"
        for row in rows
    )
    return f'<table id="{table_id}">\n<tr>{head}</tr>\n{body}</table>\n'


# ---------------------------------------------------------------- index


def _index(graph, style: str, script_text: str) -> str:
    nodes = _get(graph, "nodes")
    edges = _get(graph, "edges")
    node_items = "".join(
        f'<li class="node" data-id="{_e(node_id)}" '
        f'data-type="{_e(_get(nodes[node_id], "type"))}">'
        f'<a href="nodes/{_e(node_id)}.html">{_e(node_id)}</a> '
        f'<span class="muted">{_e(_get(nodes[node_id], "type"))}</span></li>\n'
        for node_id in sorted(nodes)
    )
    edge_items = "".join(
        f'<li class="edge" data-from="{_e(_get(edge, "from"))}" '
        f'data-to="{_e(_get(edge, "to"))}" data-kind="{_e(_get(edge, "kind"))}">'
        f'{_e(_get(edge, "from"))} &rarr; {_e(_get(edge, "to"))} '
        f'<span class="muted">{_e(_get(edge, "kind"))}</span></li>\n'
        for edge in edges
    )
    body = (
        "<h1>Corpus graph</h1>\n"
        '<input id="search" type="search" aria-label="Search nodes by id">\n'
        '<svg id="dag"></svg>\n'
        "<h2>Nodes</h2>\n"
        f'<ul id="nodes">\n{node_items}</ul>\n'
        "<h2>Edges</h2>\n"
        f'<ul id="edges">\n{edge_items}</ul>\n'
    )
    script = '<script type="module">' + script_text + "\ninit(document);\n</script>\n"
    return _page("Corpus graph", style, _nav(""), body, script)


# ---------------------------------------------------------------- detail


def _documents(documents) -> str:
    return "".join(
        f'<section class="document"><h3>{_e(path)}</h3>\n'
        f"<pre>{_e(documents[path])}</pre></section>\n"
        for path in sorted(documents)
    )


def _requirements(results) -> str:
    return _table(
        "requirements",
        ("Requirement", "Status"),
        [(rid, results[rid]) for rid in sorted(results)],
    )


def _criteria(criteria) -> str:
    groups: dict = {}
    for entry in criteria:
        groups.setdefault(_text(_get(entry, "kind")), []).append(entry)
    parts = []
    for kind in sorted(groups):
        rows = "".join(
            f"<tr><td>{_e(_get(entry, 'id'))}</td><td>{_e(_get(entry, 'covers'))}</td>"
            f"<td>{_e(_get(entry, 'result'))}</td></tr>\n"
            for entry in groups[kind]
        )
        parts.append(
            f"<h3>{_e(kind)}</h3>\n"
            f'<table class="criteria" data-kind="{_e(kind)}">\n'
            "<tr><th>Criterion</th><th>Covers</th><th>Result</th></tr>\n"
            f"{rows}</table>\n"
        )
    return "".join(parts)


def _provenance(provenance) -> str:
    items = "".join(
        f"<dt>{_e(key)}</dt><dd>{_e(provenance[key])}</dd>\n" for key in sorted(provenance)
    )
    return f'<dl id="provenance">\n{items}</dl>\n'


def _list(list_id: str, items) -> str:
    entries = "".join(f"<li>{_e(item)}</li>\n" for item in items)
    return f'<ul id="{list_id}">\n{entries}</ul>\n'


def _component_body(node) -> str:
    verification = _get(node, "verification")
    size_status = _get(node, "size_status")
    return (
        "<h2>Documents</h2>\n"
        + _or_absent(_get(node, "documents"), _documents)
        + "<h2>Requirements</h2>\n"
        + _or_absent(_get(verification, "requirement_results"), _requirements)
        + "<h2>Acceptance criteria</h2>\n"
        + _or_absent(_get(verification, "criteria"), _criteria)
        + "<h2>Provenance</h2>\n"
        + _or_absent(_get(node, "provenance"), _provenance)
        + "<h2>Size</h2>\n"
        + f'<p>Size: <span class="size {_TONES[size_status]}">{_e(size_status)}</span></p>\n'
        + "<h2>Exemptions</h2>\n"
        + f'<p id="sealed">sealed: {_e(_get(node, "sealed"))}</p>\n'
        + "<h3>Pinned overrides</h3>\n"
        + _or_absent(_get(node, "pinned_overrides"), lambda v: _list("pinned-overrides", v))
        + "<h2>Owners</h2>\n"
        + _or_absent(_get(node, "owners"), lambda v: _list("owners", v))
    )


def _detail(node_id: str, node, style: str) -> str:
    node_type = _get(node, "type")
    body = f"<h1>{_e(node_id)}</h1>\n<p>type: {_e(node_type)}</p>\n"
    if node_type == "component":
        body += _component_body(node)
    return _page(node_id, style, _nav("../"), body)


# ---------------------------------------------------------------- dashboard


def _dashboard(graph, style: str) -> str:
    nodes = _get(graph, "nodes")
    edges = _get(graph, "edges")
    aggregates = _get(graph, "aggregates")
    components = [node for node in nodes.values() if _get(node, "type") == "component"]
    node_types = Counter(_get(node, "type") for node in nodes.values())
    edge_kinds = Counter(_get(edge, "kind") for edge in edges)
    sizes = Counter(_get(node, "size_status") for node in components)
    requirements = Counter(
        status
        for node in components
        for status in (_get(_get(node, "verification"), "requirement_results") or {}).values()
    )
    criteria = Counter(
        _get(entry, "result")
        for node in components
        for entry in (_get(_get(node, "verification"), "criteria") or [])
    )
    body = (
        "<h1>Corpus health</h1>\n"
        "<h2>Orphan rates</h2>\n"
        + _table("aggregates", ("Metric", "Value"),
                 [(key, aggregates[key]) for key in sorted(aggregates)])
        + "<h2>Requirement coverage</h2>\n"
        + _table("requirement-coverage", ("Status", "Requirements"),
                 [("pass", requirements["pass"]), ("fail", requirements["fail"]),
                  ("total", sum(requirements.values()))])
        + "<h2>Acceptance criteria results</h2>\n"
        + _table("criteria-results", ("Result", "Criteria"),
                 [(result, criteria[result]) for result in ("pass", "fail", "skipped")])
        + "<h2>Size-cap distribution</h2>\n"
        + _table("size-distribution", ("Size status", "Components"),
                 [(status, sizes[status]) for status in ("ok", "over", "unknown")])
        + "<h2>Nodes by type</h2>\n"
        + _table("node-counts", ("Type", "Nodes"),
                 [(kind, node_types[kind]) for kind in sorted(node_types)])
        + "<h2>Edges by kind</h2>\n"
        + _table("edge-counts", ("Kind", "Edges"),
                 [(kind, edge_kinds[kind]) for kind in sorted(edge_kinds)])
    )
    return _page("Corpus health", style, _nav(""), body)


# ---------------------------------------------------------------- entry point


def render_docs_site(graph, out_dir: Path) -> None:
    """Render the explorer for ``graph`` into ``out_dir``."""
    out_dir = Path(out_dir)
    style = _load_ui_style().style_element()
    script_text = _ASSET.read_text(encoding="utf-8")
    nodes = _get(graph, "nodes")
    (out_dir / "nodes").mkdir(parents=True, exist_ok=True)
    (out_dir / "index.html").write_text(_index(graph, style, script_text), encoding="utf-8")
    (out_dir / "dashboard.html").write_text(_dashboard(graph, style), encoding="utf-8")
    for node_id in sorted(nodes):
        (out_dir / "nodes" / f"{node_id}.html").write_text(
            _detail(node_id, nodes[node_id], style), encoding="utf-8"
        )


from .cli import main  # noqa: E402  (re-export, cli imports render_docs_site above)
