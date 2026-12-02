"""Docs Site Renderer: renders corpus-graph.json into a static docs site."""

from __future__ import annotations

import html
import importlib.util
import json
import sys
from pathlib import Path

SIZE_TONES = {"ok": "tone-ok", "over": "tone-fail", "unknown": "tone-neutral"}


def _field(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def _text(value) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, sort_keys=True)


def _absent(value) -> bool:
    return value is None or value == "" or value == [] or value == {}


ABSENT = '<p class="muted">absent</p>'


def _tool_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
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
    asset = Path(__file__).parent.parent / "static" / "app.js"
    return asset.read_text(encoding="utf-8")


def _page(title: str, style: str, body: str) -> str:
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        f"<title>{_esc(title)}</title>\n"
        f"{style}\n"
        "</head>\n"
        "<body>\n"
        f"{body}\n"
        "</body>\n"
        "</html>\n"
    )


def _index_body(nodes, edges, script: str) -> str:
    parts = [
        '<nav><a href="index.html">Graph</a> <a href="dashboard.html">Dashboard</a></nav>',
        "<h1>Corpus graph</h1>",
        '<input id="search" type="search" aria-label="Search nodes">',
        '<svg id="dag"></svg>',
        '<ul id="nodes">',
    ]
    for node_id in sorted(nodes):
        node_type = _field(nodes[node_id], "type")
        parts.append(
            f'<li class="node" data-id="{_esc(node_id)}" data-type="{_esc(node_type)}">'
            f'<a href="nodes/{_esc(node_id)}.html">{_esc(node_id)}</a> '
            f'<span class="muted">{_esc(node_type)}</span></li>'
        )
    parts.append("</ul>")
    parts.append('<ul id="edges">')
    for edge in edges:
        source = _field(edge, "from")
        target = _field(edge, "to")
        kind = _field(edge, "kind")
        parts.append(
            f'<li class="edge" data-from="{_esc(source)}" data-to="{_esc(target)}" '
            f'data-kind="{_esc(kind)}">{_esc(source)} &rarr; {_esc(target)} '
            f'<span class="muted">{_esc(kind)}</span></li>'
        )
    parts.append("</ul>")
    parts.append('<script type="module">' + script + "\ninit(document);\n" + "</script>")
    return "\n".join(parts)


def _documents_section(documents) -> str:
    parts = ["<h2>Documents</h2>"]
    if _absent(documents):
        parts.append(ABSENT)
        return "\n".join(parts)
    for path in sorted(documents):
        parts.append(
            f'<section class="document" data-path="{_esc(path)}">'
            f"<h3>{_esc(path)}</h3><pre>{_esc(documents[path])}</pre></section>"
        )
    return "\n".join(parts)


def _requirements_section(verification) -> str:
    parts = ["<h2>Requirements</h2>"]
    results = _field(verification, "requirement_results") if verification is not None else None
    if _absent(results):
        parts.append(ABSENT)
        return "\n".join(parts)
    parts.append('<ul id="requirements">')
    for rid in sorted(results):
        parts.append(
            f'<li class="requirement" data-id="{_esc(rid)}">'
            f"{_esc(rid)}: {_esc(_text(results[rid]))}</li>"
        )
    parts.append("</ul>")
    return "\n".join(parts)


def _criteria_section(verification) -> str:
    parts = ["<h2>Acceptance criteria</h2>"]
    criteria = _field(verification, "criteria") if verification is not None else None
    if _absent(criteria):
        parts.append(ABSENT)
        return "\n".join(parts)
    groups: dict = {}
    for entry in criteria:
        groups.setdefault(_text(_field(entry, "kind")), []).append(entry)
    for kind, entries in groups.items():
        parts.append(f"<h3>{_esc(kind)}</h3>")
        parts.append(f'<table class="criteria" data-kind="{_esc(kind)}">')
        parts.append("<thead><tr><th>Criterion</th><th>Covers</th><th>Result</th></tr></thead>")
        parts.append("<tbody>")
        for entry in entries:
            cid = _text(_field(entry, "id"))
            parts.append(
                f'<tr class="criterion" data-id="{_esc(cid)}">'
                f"<td>{_esc(cid)}</td>"
                f"<td>{_esc(_text(_field(entry, 'covers')))}</td>"
                f'<td class="result">{_esc(_text(_field(entry, "result")))}</td></tr>'
            )
        parts.append("</tbody></table>")
    return "\n".join(parts)


def _provenance_section(provenance) -> str:
    parts = ["<h2>Provenance</h2>"]
    if _absent(provenance):
        parts.append(ABSENT)
        return "\n".join(parts)
    parts.append('<dl id="provenance">')
    for key in sorted(provenance):
        parts.append(f"<dt>{_esc(key)}</dt><dd>{_esc(_text(provenance[key]))}</dd>")
    parts.append("</dl>")
    return "\n".join(parts)


def _list_items(values) -> str:
    items = "".join(f"<li>{_esc(_text(value))}</li>" for value in values)
    return f"<ul>{items}</ul>"


def _component_body(node) -> str:
    verification = _field(node, "verification")
    size_status = _field(node, "size_status")
    pinned = _field(node, "pinned_overrides")
    owners = _field(node, "owners")
    sealed = _field(node, "sealed")
    parts = [
        _documents_section(_field(node, "documents")),
        _requirements_section(verification),
        _criteria_section(verification),
        _provenance_section(_field(node, "provenance")),
        "<h2>Size</h2>",
        f'<p><span class="size {SIZE_TONES[size_status]}">{_esc(size_status)}</span></p>',
        "<h2>Exemptions</h2>",
        f'<p id="sealed">Sealed: {"yes" if sealed else "no"}</p>',
        "<h3>Pinned overrides</h3>",
        ABSENT if _absent(pinned) else _list_items(pinned),
        "<h2>Owners</h2>",
        ABSENT if _absent(owners) else _list_items(owners),
    ]
    return "\n".join(parts)


def _detail_body(node_id, node) -> str:
    node_type = _field(node, "type")
    parts = [
        '<nav><a href="../index.html">Graph</a> <a href="../dashboard.html">Dashboard</a></nav>',
        f"<h1>{_esc(node_id)}</h1>",
        f'<p>Type: <span class="muted">{_esc(node_type)}</span></p>',
    ]
    if node_type == "component":
        parts.append(_component_body(node))
    return "\n".join(parts)


def _count_table(table_id: str, label: str, counts: dict) -> str:
    rows = "".join(
        f'<tr data-key="{_esc(key)}"><th>{_esc(key)}</th><td>{_esc(value)}</td></tr>'
        for key, value in counts.items()
    )
    return (
        f'<table id="{table_id}"><thead><tr><th>{_esc(label)}</th><th>Count</th></tr></thead>'
        f"<tbody>{rows}</tbody></table>"
    )


def _dashboard_body(nodes, aggregates) -> str:
    types: dict = {}
    sizes = {"ok": 0, "over": 0, "unknown": 0}
    requirements = {"pass": 0, "fail": 0}
    criteria = {"pass": 0, "fail": 0, "skipped": 0}
    for node_id in sorted(nodes):
        node = nodes[node_id]
        node_type = _field(node, "type")
        types[node_type] = types.get(node_type, 0) + 1
        if node_type != "component":
            continue
        size_status = _field(node, "size_status")
        sizes[size_status] = sizes.get(size_status, 0) + 1
        verification = _field(node, "verification")
        if verification is None:
            continue
        for result in (_field(verification, "requirement_results") or {}).values():
            requirements[result] = requirements.get(result, 0) + 1
        for entry in _field(verification, "criteria") or []:
            result = _field(entry, "result")
            criteria[result] = criteria.get(result, 0) + 1
    aggregate_rows = "".join(
        f'<tr data-key="{_esc(key)}"><th>{_esc(key)}</th><td>{_esc(aggregates[key])}</td></tr>'
        for key in sorted(aggregates or {})
    )
    parts = [
        '<nav><a href="index.html">Graph</a> <a href="dashboard.html">Dashboard</a></nav>',
        "<h1>Corpus health</h1>",
        "<h2>Orphan rates</h2>",
        '<table id="aggregates"><thead><tr><th>Metric</th><th>Value</th></tr></thead>'
        f"<tbody>{aggregate_rows}</tbody></table>",
        "<h2>Nodes by type</h2>",
        _count_table("node-types", "Type", dict(sorted(types.items(), key=lambda kv: str(kv[0])))),
        "<h2>Size-cap distribution</h2>",
        _count_table("size-distribution", "Size status", sizes),
        "<h2>Requirement coverage</h2>",
        _count_table("requirement-coverage", "Result", requirements),
        "<h2>Acceptance criteria results</h2>",
        _count_table("criteria-results", "Result", criteria),
    ]
    return "\n".join(parts)


def render_docs_site(graph, out_dir: Path) -> None:
    out_dir = Path(out_dir)
    nodes = _field(graph, "nodes") or {}
    edges = _field(graph, "edges") or []
    aggregates = _field(graph, "aggregates") or {}
    style = _load_ui_style().style_element()
    script = _read_asset()

    nodes_dir = out_dir / "nodes"
    nodes_dir.mkdir(parents=True, exist_ok=True)

    (out_dir / "index.html").write_text(
        _page("Corpus graph", style, _index_body(nodes, edges, script)), encoding="utf-8"
    )
    for node_id in sorted(nodes):
        (nodes_dir / f"{node_id}.html").write_text(
            _page(node_id, style, _detail_body(node_id, nodes[node_id])), encoding="utf-8"
        )
    (out_dir / "dashboard.html").write_text(
        _page("Corpus health", style, _dashboard_body(nodes, aggregates)), encoding="utf-8"
    )


from .cli import main  # noqa: E402

__all__ = ["render_docs_site", "main"]
