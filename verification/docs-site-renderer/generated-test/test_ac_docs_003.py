# hotdocs-criterion: sha256:0607e0d3080802f19c7c8ec388698129583061e5d2e6233fc905865827de2173
"""AC-DOCS-003: the dashboard view shows corpus-graph.json's aggregates exactly.

Given corpus-graph.json's aggregates field with known metric values
When render_docs_site runs
Then the dashboard view displays those exact values
"""

import dataclasses
import html
import json
from html.parser import HTMLParser
from pathlib import Path

import docs_site_renderer


@dataclasses.dataclass
class FakeCorpusGraph:
    """Stand-in with CorpusGraph's documented attributes and methods."""

    nodes: dict
    edges: list
    aggregates: dict

    def to_dict(self):
        return {"nodes": self.nodes, "edges": self.edges, "aggregates": self.aggregates}

    def to_json_bytes(self):
        return (
            json.dumps(self.to_dict(), sort_keys=True, indent=2, ensure_ascii=True)
            + "\n"
        ).encode("utf-8")


class _VisibleText(HTMLParser):
    """Collects the text a reader sees: everything outside script/style."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)

    def text(self):
        return " ".join(self.parts)


def _visible_text(page: Path) -> str:
    parser = _VisibleText()
    parser.feed(page.read_text(encoding="utf-8"))
    parser.close()
    return html.unescape(parser.text())


def _graph(aggregates):
    nodes = {
        "P-ALPHA": {"type": "capability"},
        "comp-widget": {
            "type": "component",
            "verification": None,
            "provenance": None,
            "size_status": "ok",
            "sealed": False,
            "pinned_overrides": [],
            "owners": ["pipeline-team"],
            "documents": {"component.md": "# Widget\n\nA widget component.\n"},
        },
        "VAR-WIDGET-URL": {"type": "var"},
    }
    edges = [
        {"from": "comp-widget", "to": "P-ALPHA", "kind": "realizes"},
        {"from": "comp-widget", "to": "VAR-WIDGET-URL", "kind": "uses_var"},
    ]
    return FakeCorpusGraph(nodes=nodes, edges=edges, aggregates=aggregates)


def test_ac_docs_003_dashboard_displays_exact_aggregate_values(tmp_path):
    aggregates = {
        "orphan_capability_rate": 0.375,
        "orphan_component_rate": 0.8125,
        "orphan_var_rate": 0.625,
    }
    graph = _graph(aggregates)
    out_dir = tmp_path / "site"

    result = docs_site_renderer.render_docs_site(graph, out_dir)
    assert result is None

    pages = sorted(out_dir.rglob("*.html"))
    assert pages, "render_docs_site wrote no HTML pages"

    expected = [repr(v) for v in aggregates.values()]  # "0.375", "0.8125", "0.625"

    # The dashboard view is one page that displays every aggregate value as given.
    dashboards = [
        page
        for page in pages
        if all(value in _visible_text(page) for value in expected)
    ]
    assert dashboards, (
        "no rendered page displays all aggregate values "
        + repr(expected)
        + " exactly; pages: "
        + repr([str(p.relative_to(out_dir)) for p in pages])
    )