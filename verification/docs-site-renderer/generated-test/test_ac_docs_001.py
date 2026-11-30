# hotdocs-criterion: sha256:ee81dcb30e6e5cbcfaa3dbcf169c9cb70459ac4c31fbe366cfe25987fa8ad2e8
"""AC-DOCS-001: a corpus-graph with three nodes and two edges renders a DAG
view holding three node elements and two edge elements."""

import dataclasses
import json
from html.parser import HTMLParser
from pathlib import Path

import docs_site_renderer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@dataclasses.dataclass
class CorpusGraph:
    """Stand-in with the documented shape of corpus-graph-builder's CorpusGraph."""

    nodes: dict
    edges: list
    aggregates: dict

    def to_dict(self):
        return {"nodes": self.nodes, "edges": self.edges, "aggregates": self.aggregates}

    def to_json_bytes(self):
        return (
            json.dumps(self.to_dict(), sort_keys=True, indent=2, ensure_ascii=True) + "\n"
        ).encode("utf-8")


def make_graph():
    nodes = {
        "P-X": {"type": "capability"},
        "comp-foo": {
            "type": "component",
            "verification": None,
            "provenance": None,
            "size_status": "unknown",
            "sealed": False,
            "pinned_overrides": [],
            "owners": ["pipeline-team"],
            "documents": {"component.md": "# Foo\n\nA component.\n"},
        },
        "VAR-Y": {"type": "var"},
    }
    edges = [
        {"from": "comp-foo", "to": "P-X", "kind": "realizes"},
        {"from": "comp-foo", "to": "VAR-Y", "kind": "uses_var"},
    ]
    aggregates = {
        "orphan_capability_rate": 0.0,
        "orphan_component_rate": 0.0,
        "orphan_var_rate": 0.0,
    }
    return CorpusGraph(nodes=nodes, edges=edges, aggregates=aggregates)


class DagCollector(HTMLParser):
    """Collects li.node inside ul#nodes and li.edge inside ul#edges."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ul_stack = []
        self.nodes = []
        self.edges = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "ul":
            self.ul_stack.append(attrs.get("id"))
            return
        if tag != "li" or not self.ul_stack:
            return
        classes = (attrs.get("class") or "").split()
        current = self.ul_stack[-1]
        if current == "nodes" and "node" in classes:
            self.nodes.append(attrs)
        elif current == "edges" and "edge" in classes:
            self.edges.append(attrs)

    def handle_endtag(self, tag):
        if tag == "ul" and self.ul_stack:
            self.ul_stack.pop()


def test_ac_docs_001_dag_view_has_three_nodes_and_two_edges(tmp_path):
    out_dir = tmp_path / "site"
    graph = make_graph()

    docs_site_renderer.render_docs_site(graph, out_dir)

    index = Path(out_dir) / "index.html"
    assert index.is_file()
    html = index.read_text(encoding="utf-8")

    collector = DagCollector()
    collector.feed(html)
    collector.close()

    assert len(collector.nodes) == 3
    assert len(collector.edges) == 2

    # One node element per graph node, sorted by id.
    assert [n.get("data-id") for n in collector.nodes] == sorted(["P-X", "comp-foo", "VAR-Y"])
    # One edge element per graph edge, in input order.
    assert [(e.get("data-from"), e.get("data-to"), e.get("data-kind")) for e in collector.edges] == [
        ("comp-foo", "P-X", "realizes"),
        ("comp-foo", "VAR-Y", "uses_var"),
    ]