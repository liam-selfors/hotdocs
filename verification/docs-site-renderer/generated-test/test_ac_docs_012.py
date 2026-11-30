# hotdocs-criterion: sha256:7f48974f8e676adaff05773e578d6c4dca239911df383a10611b1fbd577265d7
"""AC-DOCS-012: typing in the DAG view's search field hides non-matching nodes.

Covers: R-DOCS-009
"""

import json
from dataclasses import dataclass, field as dc_field

import docs_site_renderer


@dataclass
class CorpusGraph:
    """Stand-in matching comp-corpus-graph-builder's documented CorpusGraph:
    a dataclass with attributes nodes, edges and aggregates, a to_dict()
    returning that shape, and to_json_bytes()."""

    nodes: dict
    edges: list
    aggregates: dict = dc_field(default_factory=dict)

    def to_dict(self):
        return {
            "nodes": self.nodes,
            "edges": self.edges,
            "aggregates": self.aggregates,
        }

    def to_json_bytes(self):
        text = json.dumps(self.to_dict(), sort_keys=True, indent=2, ensure_ascii=True)
        return (text + "\n").encode("utf-8")


def _component_node():
    return {
        "type": "component",
        "verification": None,
        "provenance": None,
        "size_status": "unknown",
        "sealed": False,
        "pinned_overrides": [],
        "owners": [],
        "documents": {},
    }


def _graph():
    nodes = {
        "P-ALPHA": {"type": "capability"},
        "comp-alpha": _component_node(),
        "comp-beta": _component_node(),
    }
    edges = [
        {"from": "comp-alpha", "to": "P-ALPHA", "kind": "realizes"},
        {"from": "comp-alpha", "to": "comp-beta", "kind": "depends_on"},
    ]
    aggregates = {
        "orphan_capability_rate": 0.0,
        "orphan_component_rate": 0.0,
        "orphan_var_rate": 0.0,
    }
    return CorpusGraph(nodes=nodes, edges=edges, aggregates=aggregates)


IDS = ["comp-alpha", "comp-beta", "P-ALPHA"]


def _node(page, node_id):
    return page.find(css='li.node[data-id="' + node_id + '"]')


def test_ac_docs_012_search_hides_non_matching_nodes(tmp_path, browser):
    out_dir = tmp_path / "site"
    docs_site_renderer.render_docs_site(_graph(), out_dir)

    page = browser.open(out_dir / "index.html")

    assert page.find(css="li.node").count() == 3

    page.find(css="#search").fill("beta")

    visibility = {node_id: _node(page, node_id).visible() for node_id in IDS}
    assert visibility == {
        "comp-alpha": False,
        "comp-beta": True,
        "P-ALPHA": False,
    }

    page.find(css="#search").fill("")

    visibility = {node_id: _node(page, node_id).visible() for node_id in IDS}
    assert visibility == {
        "comp-alpha": True,
        "comp-beta": True,
        "P-ALPHA": True,
    }

    assert page.console_errors() == []
    assert page.blocked_requests() == []