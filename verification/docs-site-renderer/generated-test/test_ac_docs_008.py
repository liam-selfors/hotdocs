# hotdocs-criterion: sha256:6d9fe3a80f7673fcf4042a0c03364164976095759db463c8a637c32fb3bedc79
"""AC-DOCS-008: every value written into a detail page is HTML-escaped, and a
component node whose verification/provenance are null and whose owners is
empty renders without error (R-DOCS-002)."""

import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

import docs_site_renderer


RAW = "<script>alert(1)</script>"
DOC_TEXT = RAW + " & more"


class FakeCorpusGraph(dict):
    """Stand-in for corpus-graph-builder's CorpusGraph: attributes `nodes`,
    `edges`, `aggregates`, plus `to_dict()` and `to_json_bytes()`; also
    readable as the dict that `to_dict()` returns."""

    def __init__(self, nodes, edges, aggregates):
        super().__init__(nodes=nodes, edges=edges, aggregates=aggregates)
        self.nodes = nodes
        self.edges = edges
        self.aggregates = aggregates

    def to_dict(self):
        return {"nodes": self.nodes, "edges": self.edges, "aggregates": self.aggregates}

    def to_json_bytes(self):
        return (
            json.dumps(self.to_dict(), sort_keys=True, indent=2, ensure_ascii=True) + "\n"
        ).encode("utf-8")


def _graph():
    nodes = {
        "comp-xss": {
            "type": "component",
            "verification": {
                "requirement_results": {"R-XSS-001": "pass"},
                "criteria": [
                    {"id": "AC-XSS-001", "covers": "R-XSS-001", "kind": "generated-test", "result": "pass"}
                ],
            },
            "provenance": {
                "model": "anthropic:claude-opus-5-5",
                "prompt_version": "1",
                "generated_at": "2026-01-01T00:00:00Z",
            },
            "size_status": "ok",
            "sealed": False,
            "pinned_overrides": [],
            "owners": ["pipeline-team"],
            "documents": {"component.md": DOC_TEXT},
        },
        "comp-empty": {
            "type": "component",
            "verification": None,
            "provenance": None,
            "size_status": "unknown",
            "sealed": False,
            "pinned_overrides": [],
            "owners": [],
            "documents": {"component.md": "Plain text."},
        },
    }
    aggregates = {
        "orphan_capability_rate": 0.0,
        "orphan_component_rate": 1.0,
        "orphan_var_rate": 0.0,
    }
    return FakeCorpusGraph(nodes, [], aggregates)


class _NodeLinks(HTMLParser):
    """Maps each `.node` element's `data-id` to the href of the first `a`
    after it (the `a` inside that node's `li`)."""

    def __init__(self):
        super().__init__()
        self.links = {}
        self._current = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        if "node" in classes and a.get("data-id") is not None:
            self._current = a["data-id"]
            return
        if tag == "a" and self._current is not None and a.get("href") is not None:
            self.links.setdefault(self._current, a["href"])
            self._current = None


def _detail_text(out_dir, node_id):
    index = Path(out_dir) / "index.html"
    assert index.is_file(), "index.html was not written"
    parser = _NodeLinks()
    parser.feed(index.read_text(encoding="utf-8"))
    assert node_id in parser.links, "no detail link found for " + repr(node_id)
    href = parser.links[node_id]
    path_part = unquote(urlsplit(href).path)
    target = index if path_part == "" else (index.parent / path_part)
    target = target.resolve()
    assert target.is_file(), "detail page missing: " + repr(str(target))
    return target.read_text(encoding="utf-8")


def test_ac_docs_008_escaped_documents_and_null_fields(tmp_path):
    out_dir = tmp_path / "site"
    out_dir.mkdir()

    # Must not raise, including for the node with null verification/provenance.
    docs_site_renderer.render_docs_site(_graph(), out_dir)

    first = _detail_text(out_dir, "comp-xss")
    assert "&lt;script&gt;" in first
    assert "&amp; more" in first
    assert RAW not in first

    second = _detail_text(out_dir, "comp-empty")
    assert second.strip() != ""