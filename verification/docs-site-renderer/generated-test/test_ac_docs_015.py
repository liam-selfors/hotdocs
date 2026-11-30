# hotdocs-criterion: sha256:34104a6bd751f8123acdf1f4ef84c5fd17c8d28b21fd1d1fe0aac9c2e90d2e04
import json
import re
from pathlib import Path

import pytest

import docs_site_renderer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


class CorpusGraph:
    """Stand-in carrying corpus-graph-builder's documented CorpusGraph shape."""

    def __init__(self, nodes, edges, aggregates):
        self.nodes = nodes
        self.edges = edges
        self.aggregates = aggregates

    def to_dict(self):
        return {"nodes": self.nodes, "edges": self.edges, "aggregates": self.aggregates}

    def to_json_bytes(self):
        return (
            json.dumps(self.to_dict(), sort_keys=True, indent=2, ensure_ascii=True) + "\n"
        ).encode("utf-8")


def component_node(slug):
    return {
        "type": "component",
        "verification": None,
        "provenance": None,
        "size_status": "unknown",
        "sealed": False,
        "pinned_overrides": [],
        "owners": ["pipeline-team"],
        "documents": {
            "component.md": "# " + slug + "\n\nA fixture component.\n",
        },
    }


def build_graph():
    nodes = {}
    nodes["P-ALPHA"] = {"type": "capability"}
    nodes["P-BETA"] = {"type": "capability"}
    nodes["comp-alpha"] = component_node("comp-alpha")
    nodes["comp-beta"] = component_node("comp-beta")
    nodes["VAR-X"] = {"type": "var"}
    edges = [
        {"from": "comp-alpha", "to": "P-BETA", "kind": "depends_on"},
        {"from": "comp-beta", "to": "P-ALPHA", "kind": "realizes"},
        {"from": "comp-beta", "to": "VAR-X", "kind": "uses_var"},
    ]
    aggregates = {
        "orphan_capability_rate": 0.5,
        "orphan_component_rate": 0.0,
        "orphan_var_rate": 0.0,
    }
    return CorpusGraph(nodes, edges, aggregates)


RGB_RE = re.compile(
    r"^rgba?\(\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*(?:,\s*[\d.]+\s*)?\)$"
)


def parse_rgb(value):
    m = RGB_RE.match(value.strip())
    assert m is not None, "not an rgb(r, g, b) colour: " + repr(value)
    return tuple(int(round(float(g))) for g in m.groups())


def luminance(rgb):
    chans = []
    for v in rgb:
        c = v / 255
        if c <= 0.04045:
            c = c / 12.92
        else:
            c = ((c + 0.055) / 1.055) ** 2.4
        chans.append(c)
    r, g, b = chans
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la = luminance(a)
    lb = luminance(b)
    lighter = max(la, lb)
    darker = min(la, lb)
    return round((lighter + 0.05) / (darker + 0.05), 2)


EDGE_SELECTORS = [
    "svg#dag line.edge-depends-on",
    "svg#dag line.edge-realizes",
    "svg#dag line.edge-other",
]


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_ac_docs_015_edge_lines_coloured_by_kind_with_contrast(browser, tmp_path, scheme):
    out_dir = tmp_path / "site"
    out_dir.mkdir()
    docs_site_renderer.render_docs_site(build_graph(), out_dir)
    index = out_dir / "index.html"
    assert index.is_file()

    if scheme == "light":
        page = browser.open(index)
    else:
        page = browser.open(index, color_scheme="dark")

    assert page.find(css="svg#dag line").count() == 3

    background = parse_rgb(page.find(css="body").style("background-color"))

    strokes = []
    for selector in EDGE_SELECTORS:
        line = page.find(css=selector)
        assert line.count() == 1, selector
        assert line.attribute("stroke") is None, selector
        stroke_value = line.style("stroke")
        stroke = parse_rgb(stroke_value)
        strokes.append(stroke)
        ratio = contrast(stroke, background)
        assert ratio >= 3, (
            selector + " stroke " + repr(stroke_value) + " has contrast "
            + repr(ratio) + " with background " + repr(background)
        )

    assert len(set(strokes)) == 3, strokes
    assert page.console_errors() == []