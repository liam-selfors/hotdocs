# hotdocs-criterion: sha256:b579a3ba744917a5942aa07df270141c65a7a97067dc9f6e10bf8537493b85cf
"""AC-DOCS-002: a component's detail view shows every one of its node's values."""

import html.parser
import urllib.parse
from dataclasses import dataclass
from pathlib import Path
import json

import docs_site_renderer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@dataclass
class FakeCorpusGraph:
    """Duck-typed stand-in carrying CorpusGraph's documented attributes."""

    nodes: dict
    edges: list
    aggregates: dict

    def to_dict(self):
        return {"nodes": self.nodes, "edges": self.edges, "aggregates": self.aggregates}

    def to_json_bytes(self):
        return (
            json.dumps(self.to_dict(), sort_keys=True, indent=2, ensure_ascii=True) + "\n"
        ).encode("utf-8")


VOID = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "source", "track", "wbr",
}


class Node:
    def __init__(self, tag, attrs, parent):
        self.tag = tag
        self.attrs = dict(attrs)
        self.parent = parent
        self.children = []

    def classes(self):
        return (self.attrs.get("class") or "").split()

    def text(self):
        parts = []
        for child in self.children:
            if isinstance(child, str):
                parts.append(child)
            else:
                if child.tag in ("script", "style"):
                    continue
                parts.append(child.text())
        return " ".join(parts)

    def iter(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.iter()


class TreeBuilder(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", [], None)
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.cur)
        self.cur.children.append(node)
        if tag not in VOID:
            self.cur = node

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, attrs, self.cur)
        self.cur.children.append(node)

    def handle_endtag(self, tag):
        n = self.cur
        while n is not None and n.tag != tag:
            n = n.parent
        if n is not None and n.parent is not None:
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.children.append(data)


def parse(path):
    builder = TreeBuilder()
    builder.feed(Path(path).read_text(encoding="utf-8"))
    builder.close()
    return builder.root


COMP = "comp-widget"

DOCS = {
    "component.md": "# Widget\n\nZephyrcomponentmarker describes the widget.\n",
    "constraints.md": "# Constraints\n\nQuokkaconstraintmarker applies here.\n",
    "requirements/R-WID-001.md": "# R-WID-001\n\nMarmaladerequirementmarker one.\n",
    "requirements/R-WID-002.md": "# R-WID-002\n\nNebulousrequirementmarker two.\n",
    "interface/library.md": "# Library\n\nXylophoneinterfacemarker signature.\n",
    "acceptance/AC-WID-001.md": "# AC-WID-001\n\nCovers: R-WID-001\n\nTangerineacceptancemarker.\n",
    "acceptance/AC-WID-002.md": "# AC-WID-002\n\nCovers: R-WID-002\n\nVermilionacceptancemarker.\n",
}
DOC_MARKERS = [
    "Zephyrcomponentmarker",
    "Quokkaconstraintmarker",
    "Marmaladerequirementmarker",
    "Nebulousrequirementmarker",
    "Xylophoneinterfacemarker",
    "Tangerineacceptancemarker",
    "Vermilionacceptancemarker",
]

REQUIREMENT_RESULTS = {"R-WID-001": "fail", "R-WID-002": "pass"}
CRITERIA = [
    {"id": "AC-WID-001", "covers": "R-WID-001", "kind": "generated-test", "result": "pass"},
    {"id": "AC-WID-002", "covers": "R-WID-002", "kind": "compiled", "result": "fail"},
    # No acceptance document exists for this one; it must still be shown.
    {"id": "AC-WID-099", "covers": "R-WID-002", "kind": "judge", "result": "skipped"},
]
PROVENANCE = {
    "model": "anthropic:claude-quasar-7731",
    "prompt_version": "pv-orchid-4412",
    "generated_at": "2026-03-04T05:06:07Z",
}
PINNED = ["src/handtuned_kestrel.py"]
OWNERS = ["team-marmoset", "team-ocelot"]


def build_graph():
    nodes = {
        COMP: {
            "type": "component",
            "verification": {
                "requirement_results": dict(REQUIREMENT_RESULTS),
                "criteria": [dict(c) for c in CRITERIA],
            },
            "provenance": dict(PROVENANCE),
            "size_status": "over",
            "sealed": True,
            "pinned_overrides": list(PINNED),
            "owners": list(OWNERS),
            "documents": dict(sorted(DOCS.items())),
        },
        "comp-other": {
            "type": "component",
            "verification": None,
            "provenance": None,
            "size_status": "ok",
            "sealed": False,
            "pinned_overrides": [],
            "owners": ["team-unrelated"],
            "documents": {"component.md": "# Other\n\nUnrelated text.\n"},
        },
        "P-WIDGETRY": {"type": "capability"},
    }
    edges = [
        {"from": COMP, "to": "P-WIDGETRY", "kind": "realizes"},
        {"from": "comp-other", "to": COMP, "kind": "depends_on"},
    ]
    aggregates = {
        "orphan_capability_rate": 0.0,
        "orphan_component_rate": 0.0,
        "orphan_var_rate": 0.0,
    }
    return FakeCorpusGraph(nodes=nodes, edges=edges, aggregates=aggregates)


def detail_page_path(out_dir, node_id):
    index = parse(out_dir / "index.html")
    items = [
        n for n in index.iter()
        if "node" in n.classes() and n.attrs.get("data-id") == node_id
    ]
    assert len(items) == 1, "expected one .node item for " + node_id
    links = [n for n in items[0].iter() if n.tag == "a" and n.attrs.get("href")]
    assert links, "node item for " + node_id + " has no link"
    href = links[0].attrs["href"]
    href = href.split("#", 1)[0].split("?", 1)[0]
    href = urllib.parse.unquote(href)
    if href.startswith("file://"):
        target = Path(urllib.parse.urlparse(href).path)
    else:
        target = (out_dir / href).resolve()
    assert target.is_file(), "detail page missing: " + str(target)
    return target


def has_element(root, must, exclude):
    for node in root.iter():
        if node.tag in ("#root", "html", "body", "script", "style"):
            continue
        t = node.text()
        if all(m in t for m in must) and not any(x in t for x in exclude):
            return True
    return False


def test_ac_docs_002_detail_view_shows_every_value(tmp_path):
    out_dir = tmp_path / "site"
    out_dir.mkdir()
    docs_site_renderer.render_docs_site(build_graph(), out_dir)

    page_path = detail_page_path(out_dir, COMP)
    root = parse(page_path)
    text = root.text()

    # Rendered document content.
    for marker in DOC_MARKERS:
        assert marker in text, "document content missing: " + marker

    # Each R-id with its live status.
    r_ids = list(REQUIREMENT_RESULTS)
    ac_ids = [c["id"] for c in CRITERIA]
    for r_id, status in REQUIREMENT_RESULTS.items():
        assert r_id in text
        others = [r for r in r_ids if r != r_id]
        assert has_element(root, [r_id, status], others), (
            "no element shows " + r_id + " with status " + status
        )

    # Each criterion, by kind, with its id and result.
    for crit in CRITERIA:
        assert crit["id"] in text, "criterion missing: " + crit["id"]
        assert crit["kind"] in text, "kind missing: " + crit["kind"]
        others = [a for a in ac_ids if a != crit["id"]]
        assert has_element(root, [crit["id"], crit["result"]], others), (
            "no row shows " + crit["id"] + " with result " + crit["result"]
        )

    # Provenance.
    for key, value in PROVENANCE.items():
        assert value in text, "provenance value missing: " + key + "=" + value

    # Size: one span.size.tone-<tone>, the page's only tone- element.
    toned = [n for n in root.iter() if any(c.startswith("tone-") for c in n.classes())]
    assert len(toned) == 1, "expected exactly one tone- element, got " + str(len(toned))
    size_el = toned[0]
    assert size_el.tag == "span"
    assert "size" in size_el.classes()
    assert "tone-fail" in size_el.classes()
    assert "over" in size_el.text()

    # Exemptions: sealed and pinned overrides.
    assert "sealed" in text.lower()
    for item in PINNED:
        assert item in text, "pinned override missing: " + item

    # Owners.
    for owner in OWNERS:
        assert owner in text, "owner missing: " + owner

    # Another component's values do not leak into this detail view.
    assert "team-unrelated" not in text