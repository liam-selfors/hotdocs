# hotdocs-criterion: sha256:c7fe289b908e92d69d6ce7774f1c9d9226e2798fa6669bdf08873bcfcbc4bf99
"""AC-DOCS-002: a component's detail view shows every value of its node.

Given a component node whose documents, verification (criteria and
requirement_results), provenance, size_status, sealed, pinned_overrides
and owners each hold a distinctive value, when render_docs_site runs,
then that component's detail view includes every one of those values.
"""

import dataclasses
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

import docs_site_renderer


COMPONENT_ID = "comp-zedthing"


@dataclasses.dataclass
class FakeCorpusGraph:
    """Stand-in with CorpusGraph's documented attributes and methods."""

    nodes: dict
    edges: list
    aggregates: dict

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


DOCUMENTS = {
    "component.md": "# Zedthing\n\nThe zorblaxcomponentbody7731 marker lives here.\n",
    "constraints.md": "# Constraints\n\nThe glimconstraint4410 marker lives here.\n",
    "requirements/R-ZED-001.md": "# R-ZED-001\n\nThe quuxrequirementone2291 marker.\n",
    "requirements/R-ZED-002.md": "# R-ZED-002\n\nThe quuxrequirementtwo8834 marker.\n",
    "interface/library.md": "# Library\n\nThe frobinterface6620 marker lives here.\n",
    "acceptance/AC-ZED-001.md": "# AC-ZED-001\n\nThe plinkacceptance1357 marker.\n",
}

DOCUMENT_MARKERS = [
    "zorblaxcomponentbody7731",
    "glimconstraint4410",
    "quuxrequirementone2291",
    "quuxrequirementtwo8834",
    "frobinterface6620",
    "plinkacceptance1357",
]

VERIFICATION = {
    "requirement_results": {"R-ZED-001": "pass", "R-ZED-002": "fail"},
    "criteria": [
        {"id": "AC-ZED-001", "covers": "R-ZED-001", "kind": "generated-test", "result": "pass"},
        {"id": "AC-ZED-002", "covers": "R-ZED-002", "kind": "compiled", "result": "fail"},
        {"id": "AC-ZED-003", "covers": "R-ZED-002", "kind": "compiled", "result": "skipped"},
    ],
}

PROVENANCE = {
    "model": "anthropic:claude-quuxmodel-9",
    "prompt_version": "promptver-48213",
    "generated_at": "2026-03-14T15:09:26Z",
}

PINNED_OVERRIDES = ["zzpinnedfile5521.py"]
OWNERS = ["owner-plumtree-team", "owner-glimfen-crew"]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


class _TextCollector(HTMLParser):
    """Collects visible text (charrefs unescaped), skipping script/style."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self._skip = 0
        self.spans = []  # (class attr, text) for each <span>
        self._span_stack = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1
        if tag == "span":
            self._span_stack.append([dict(attrs).get("class") or "", []])

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1
        if tag == "span" and self._span_stack:
            cls, texts = self._span_stack.pop()
            self.spans.append((cls, " ".join(texts)))
            if self._span_stack:
                self._span_stack[-1][1].extend(texts)

    def handle_data(self, data):
        if self._skip:
            return
        self.parts.append(data)
        if self._span_stack:
            self._span_stack[-1][1].append(data)

    def text(self):
        return " ".join(self.parts)


class _DetailLinkFinder(HTMLParser):
    """Finds the href of the first <a> inside the element with data-id."""

    def __init__(self, target_id):
        super().__init__(convert_charrefs=True)
        self.target_id = target_id
        self.active = False
        self.href = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if self.href is not None:
            return
        if attrs.get("data-id") == self.target_id:
            self.active = True
            return
        if self.active and tag == "a" and attrs.get("href"):
            self.href = attrs["href"]


def _build_graph():
    node = {
        "type": "component",
        "verification": VERIFICATION,
        "provenance": PROVENANCE,
        "size_status": "over",
        "sealed": True,
        "pinned_overrides": PINNED_OVERRIDES,
        "owners": OWNERS,
        "documents": DOCUMENTS,
    }
    return FakeCorpusGraph(
        nodes={COMPONENT_ID: node},
        edges=[],
        aggregates={
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 1.0,
            "orphan_var_rate": 0.0,
        },
    )


def _detail_page(out_dir):
    index = out_dir / "index.html"
    assert index.is_file(), "index.html was not written"
    finder = _DetailLinkFinder(COMPONENT_ID)
    finder.feed(index.read_text(encoding="utf-8"))
    assert finder.href is not None, "no link to the component's detail page in index.html"
    rel = unquote(urlsplit(finder.href).path)
    page = (index.parent / rel).resolve()
    assert page.is_file(), "detail page not found: " + str(page)
    return page


def test_ac_docs_002_detail_view_shows_every_node_value(tmp_path):
    out_dir = tmp_path / "site"
    docs_site_renderer.render_docs_site(_build_graph(), out_dir)

    page = _detail_page(out_dir)
    collector = _TextCollector()
    collector.feed(page.read_text(encoding="utf-8"))
    text = collector.text()
    lowered = text.lower()

    # documents: rendered content of every spec file
    for marker in DOCUMENT_MARKERS:
        assert marker in text, "document content missing: " + marker

    # verification.requirement_results: each R-id with its live status
    for rid, result in VERIFICATION["requirement_results"].items():
        assert rid in text, "requirement id missing: " + rid
        assert result in lowered, "requirement result missing: " + result

    # verification.criteria: each criterion, its kind and its result
    for crit in VERIFICATION["criteria"]:
        assert field(crit, "id") in text, "criterion id missing: " + crit["id"]
        assert field(crit, "kind") in text, "criterion kind missing: " + crit["kind"]
        assert field(crit, "result") in lowered, "criterion result missing: " + crit["result"]

    # provenance: every value
    for key, value in PROVENANCE.items():
        assert value in text, "provenance value missing: " + key + "=" + value

    # size_status: shown in <span class="size tone-fail"> ("over" -> tone-fail)
    size_spans = [
        (cls, body)
        for cls, body in collector.spans
        if "size" in cls.split()
    ]
    assert len(size_spans) == 1, "expected exactly one size span, got " + repr(size_spans)
    cls, body = size_spans[0]
    assert cls.split() == ["size", "tone-fail"], "size span class: " + repr(cls)
    assert "over" in body.lower(), "size status text missing from span: " + repr(body)

    # sealed and pinned_overrides: exemption status
    assert "sealed" in lowered, "sealed exemption status missing"
    for override in PINNED_OVERRIDES:
        assert override in text, "pinned override missing: " + override

    # owners
    for owner in OWNERS:
        assert owner in text, "owner missing: " + owner