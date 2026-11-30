# hotdocs-criterion: sha256:b195168e1f5c37b1425918eabbb861a2b36b78c7403e09c9b06773852bdd9a3d
"""AC-DOCS-009: layoutGraph lays out the DAG by column per node type (R-DOCS-008)."""

import docs_site_renderer  # noqa: F401  (module under test, imported as required)


def _node(id_, x, y, label_x, label_y):
    return {"id": id_, "x": x, "y": y, "labelX": label_x, "labelY": label_y}


def _edge(index, from_, to, x1, y1, x2, y2, cls):
    return {
        "index": index,
        "from": from_,
        "to": to,
        "x1": x1,
        "y1": y1,
        "x2": x2,
        "y2": y2,
        "class": cls,
    }


def test_layout_graph_mixed_graph(asset_runner):
    run = asset_runner("static/app.js")
    nodes = [
        {"id": "P-A", "type": "capability"},
        {"id": "VAR-X", "type": "var"},
        {"id": "comp-a", "type": "component"},
        {"id": "P-B", "type": "capability"},
        {"id": "comp-b", "type": "component"},
        {"id": "comp-c", "type": "component"},
        {"id": "zz", "type": "glossary"},
    ]
    edges = [
        {"from": "comp-a", "to": "comp-b", "kind": "depends_on"},
        {"from": "comp-a", "to": "P-A", "kind": "realizes"},
        {"from": "comp-b", "to": "VAR-X", "kind": "uses_var"},
        {"from": "comp-c", "to": "gone", "kind": "depends_on"},
        {"from": "gone", "to": "comp-c", "kind": "realizes"},
        {"from": "zz", "to": "P-B", "kind": "mentions"},
    ]

    result = run("layoutGraph", [nodes, edges])

    expected_nodes = [
        _node("P-A", 120, 30, 132, 34),
        _node("VAR-X", 640, 30, 652, 34),
        _node("comp-a", 380, 30, 392, 34),
        _node("P-B", 120, 70, 132, 74),
        _node("comp-b", 380, 70, 392, 74),
        _node("comp-c", 380, 110, 392, 114),
        _node("zz", 900, 30, 912, 34),
    ]
    expected_edges = [
        _edge(0, "comp-a", "comp-b", 380, 30, 380, 70, "edge-depends-on"),
        _edge(1, "comp-a", "P-A", 380, 30, 120, 30, "edge-realizes"),
        _edge(2, "comp-b", "VAR-X", 380, 70, 640, 30, "edge-other"),
        _edge(5, "zz", "P-B", 900, 30, 120, 70, "edge-other"),
    ]

    assert isinstance(result, dict)
    assert sorted(result.keys()) == ["edges", "height", "nodes", "width"]
    assert result["width"] == 1100
    assert result["height"] == 180
    assert result["nodes"] == expected_nodes
    assert result["edges"] == expected_edges
    assert result == {
        "width": 1100,
        "height": 180,
        "nodes": expected_nodes,
        "edges": expected_edges,
    }


def test_layout_graph_empty(asset_runner):
    run = asset_runner("static/app.js")

    result = run("layoutGraph", [[], []])

    assert result == {"width": 1100, "height": 100, "nodes": [], "edges": []}


def test_layout_graph_single_var_self_edge(asset_runner):
    run = asset_runner("static/app.js")

    result = run(
        "layoutGraph",
        [
            [{"id": "v", "type": "var"}],
            [{"from": "v", "to": "v", "kind": "realizes"}],
        ],
    )

    assert result == {
        "width": 1100,
        "height": 100,
        "nodes": [_node("v", 640, 30, 652, 34)],
        "edges": [_edge(0, "v", "v", 640, 30, 640, 30, "edge-realizes")],
    }