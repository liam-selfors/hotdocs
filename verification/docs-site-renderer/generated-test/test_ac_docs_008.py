# hotdocs-criterion: sha256:e9ae66ada8be0f35ed3cfc00bb2a517c10e5b51495638d6a07fd58bc8d212b2e
"""AC-DOCS-008: every value written into a detail page is HTML-escaped, and a
component node whose verification/provenance are null and owners empty
still renders its detail view without error (R-DOCS-002)."""

import json
from dataclasses import dataclass, field as dc_field
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

import docs_site_renderer


RAW = "<script>alert(1)</script>"
DOC_TEXT = RAW + " & more"

XSS_ID = "comp-xss-target"
BARE_ID = "comp-bare-target"


@dataclass
class FakeCorpusGraph:
    """Stand-in matching corpus-graph-builder's documented CorpusGraph:
    a dataclass with nodes, edges, aggregates, to_dict() and
    to_json_bytes()."""

    nodes: dict = dc_field(default_factory=dict)
    edges: list = dc_field(default_factory=list)
    aggregates: dict = dc_field(default_factory=dict)

    def to_dict(self):
        return {
            "nodes": self.nodes,
            "edges": self.edges,
            "aggregates": self.aggregates,
        }

    def to_json_bytes(self):
        return (
            json.dumps(self.to_dict(), sort_keys=True, indent=2, ensure_ascii=True)
            + "\n"
        ).encode("utf-8")


def _graph():
    nodes = {
        XSS_ID: {
            "type": "component",
            "verification": None,
            "provenance": None,
            "size_status": "ok",
            "sealed": False,
            "pinned_overrides": [],
            "owners": ["pipeline-team"],
            "documents": {"component.md": DOC_TEXT},
        },
        BARE_ID: {
            "type": "component",
            "verification": None,
            "provenance": None,
            "size_status": "unknown",
            "sealed": False,
            "pinned_overrides": [],
            "owners": [],
            "documents": {},
        },
    }
    edges = [{"from": XSS_ID, "to": BARE_ID, "kind": "depends_on"}]
    aggregates = {
        "orphan_capability_rate": 0.0,
        "orphan_component_rate": 0.0,
        "orphan_var_rate": 0.0,
    }
    return FakeCorpusGraph(nodes=nodes, edges=edges, aggregates=aggregates)


class _NodeLinkParser(HTMLParser):
    """Collects, for each element carrying data-id, the href of the first
    <a> inside it (the DAG view's per-node link to its detail page)."""

    def __init__(self):
        super().__init__()
        self.current = None
        self.links = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "data-id" in attrs:
            self.current = attrs["data-id"]
        if tag == "a" and self.current is not None and attrs.get("href"):
            self.links.setdefault(self.current, attrs["href"])

    def handle_endtag(self, tag):
        if tag == "li":
            self.current = None


def _detail_page(out_dir, node_id):
    index = out_dir / "index.html"
    assert index.is_file(), "index.html was not written"
    parser = _NodeLinkParser()
    parser.feed(index.read_text(encoding="utf-8"))
    assert node_id in parser.links, "no link to the detail page of " + node_id
    href = parser.links[node_id]
    path = unquote(urlsplit(href).path)
    page = (index.parent / path).resolve()
    assert page.is_file(), "detail page missing for " + node_id + ": " + str(page)
    return page


def test_ac_docs_008(tmp_path):
    out_dir = tmp_path / "site"
    out_dir.mkdir()

    # Rendering must not raise, even for the node with null/empty fields.
    docs_site_renderer.render_docs_site(_graph(), out_dir)

    xss_page = _detail_page(out_dir, XSS_ID)
    xss_html = xss_page.read_text(encoding="utf-8")
    assert "&lt;script&gt;" in xss_html
    assert "&amp; more" in xss_html
    assert RAW not in xss_html

    bare_page = _detail_page(out_dir, BARE_ID)
    assert bare_page != xss_page
    bare_html = bare_page.read_text(encoding="utf-8")
    assert bare_html.strip() != ""
    assert "Traceback" not in bare_html