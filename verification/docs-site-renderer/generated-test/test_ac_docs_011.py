# hotdocs-criterion: sha256:7900402997db9913a83f4ecf6cb29ee4916abd211942e86dd09444669111a799
"""AC-DOCS-011: index.html inlines static/app.js once as the page's only script."""

import dataclasses
import json
from html.parser import HTMLParser
from pathlib import Path

import docs_site_renderer


@dataclasses.dataclass
class CorpusGraph:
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
        "comp-foo": {
            "type": "component",
            "verification": None,
            "provenance": None,
            "size_status": "ok",
            "sealed": False,
            "pinned_overrides": [],
            "owners": ["pipeline-team"],
            "documents": {"component.md": "# Foo\n\nThe foo component.\n"},
        },
        "P-FOO": {"type": "capability"},
    }
    edges = [{"from": "comp-foo", "to": "P-FOO", "kind": "realizes"}]
    aggregates = {
        "orphan_capability_rate": 0.0,
        "orphan_component_rate": 0.0,
        "orphan_var_rate": 0.0,
    }
    return CorpusGraph(nodes=nodes, edges=edges, aggregates=aggregates)


class TagCollector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_startendtag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def test_ac_docs_011_index_inlines_app_js_once(tmp_path):
    out_dir = tmp_path / "site"
    out_dir.mkdir()
    graph = make_graph()

    docs_site_renderer.render_docs_site(graph, out_dir)

    index_path = out_dir / "index.html"
    assert index_path.is_file()
    index_html = index_path.read_text(encoding="utf-8")

    # Exactly one script element, as <script type="module">.
    assert index_html.count("<script") == 1
    open_tag = '<script type="module">'
    assert index_html.count(open_tag) == 1
    start = index_html.index(open_tag) + len(open_tag)
    end = index_html.index("</script>", start)
    script_text = index_html[start:end]

    asset_path = (
        Path(docs_site_renderer.__file__).resolve().parent.parent / "static" / "app.js"
    )
    asset_text = asset_path.read_text(encoding="utf-8")
    assert script_text == asset_text + "\ninit(document);\n"

    # Structural elements.
    collector = TagCollector()
    collector.feed(index_html)
    collector.close()
    tags = collector.tags

    assert any(attrs.get("id") == "search" for _, attrs in tags)
    assert any(tag == "svg" and attrs.get("id") == "dag" for tag, attrs in tags)

    node_ids = [
        attrs.get("data-id")
        for tag, attrs in tags
        if tag == "li" and "node" in (attrs.get("class") or "").split()
    ]
    assert node_ids == ["P-FOO", "comp-foo"]

    # No other page carries a script.
    other_pages = [
        p for p in out_dir.rglob("*.html") if p.resolve() != index_path.resolve()
    ]
    for page in other_pages:
        assert "<script" not in page.read_text(encoding="utf-8"), str(page)