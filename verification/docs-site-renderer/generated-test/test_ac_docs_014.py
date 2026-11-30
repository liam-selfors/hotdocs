# hotdocs-criterion: sha256:68fc47a3a620d189725cf5357a5d538b6a10db3de9500ee64061f0d8c8f247d5
"""AC-DOCS-014: size element tone classes, tone colours, and body contrast
in light and dark schemes on component detail pages."""

import dataclasses
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

import docs_site_renderer


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


@dataclasses.dataclass
class _LocalCorpusGraph:
    """Stand-in matching corpus-graph-builder's documented CorpusGraph shape."""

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


def _corpus_graph_class():
    """The real CorpusGraph class when loadable, else a same-shaped stand-in."""
    try:
        here = Path(docs_site_renderer.__file__).resolve()
        gen = next(p for p in here.parents if p.name == "gen")
        base = gen / "corpus-graph-builder"
        flat = base / "corpus_graph_builder.py"
        pkg = base / "corpus_graph_builder" / "__init__.py"
        path = flat if flat.is_file() else pkg
        if not path.is_file():
            return _LocalCorpusGraph
        module = load_module(path, "corpus_graph_builder")
        cls = getattr(module, "CorpusGraph", None)
        if cls is None:
            return _LocalCorpusGraph
        return cls
    except Exception:
        return _LocalCorpusGraph


def _component_node(size_status, name):
    return {
        "type": "component",
        "verification": None,
        "provenance": None,
        "size_status": size_status,
        "sealed": False,
        "pinned_overrides": [],
        "owners": ["pipeline-team"],
        "documents": {
            "component.md": "# " + name + "\n\nA test component.\n",
        },
    }


def _build_graph():
    nodes = {
        "P-ALPHA": {"type": "capability"},
        "comp-alpha": _component_node("ok", "comp-alpha"),
        "comp-beta": _component_node("over", "comp-beta"),
    }
    edges = sorted(
        [
            {"from": "comp-alpha", "to": "comp-beta", "kind": "depends_on"},
            {"from": "comp-alpha", "to": "P-ALPHA", "kind": "realizes"},
        ],
        key=lambda e: (e["from"], e["to"], e["kind"]),
    )
    aggregates = {
        "orphan_capability_rate": 0.0,
        "orphan_component_rate": 0.0,
        "orphan_var_rate": 0.0,
    }
    cls = _corpus_graph_class()
    try:
        return cls(nodes=nodes, edges=edges, aggregates=aggregates)
    except Exception:
        return _LocalCorpusGraph(nodes=nodes, edges=edges, aggregates=aggregates)


_RGB_RE = re.compile(
    r"^rgba?\(\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*(?:,\s*[\d.]+\s*)?\)$"
)


def _parse_rgb(value):
    match = _RGB_RE.match(value.strip())
    assert match, "not an rgb() colour: " + repr(value)
    return tuple(int(round(float(g))) for g in match.groups())


def _luminance(rgb):
    channels = []
    for v in rgb:
        c = v / 255
        if c <= 0.04045:
            c = c / 12.92
        else:
            c = ((c + 0.055) / 1.055) ** 2.4
        channels.append(c)
    r, g, b = channels
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a, b):
    la = _luminance(a)
    lb = _luminance(b)
    lighter = max(la, lb)
    darker = min(la, lb)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def test_ac_docs_014(browser, tmp_path):
    graph = _build_graph()
    out_dir = tmp_path / "site"
    docs_site_renderer.render_docs_site(graph, out_dir)

    alpha_path = (out_dir / "nodes" / "comp-alpha.html").resolve()
    beta_path = (out_dir / "nodes" / "comp-beta.html").resolve()
    assert alpha_path.is_file()
    assert beta_path.is_file()

    body_bg = {}

    for scheme in ("light", "dark"):
        alpha = browser.open(alpha_path, color_scheme=scheme)
        beta = browser.open(beta_path, color_scheme=scheme)

        # Exactly one span.size on each page, with the mapped tone class.
        assert alpha.find(css="span.size").count() == 1
        assert beta.find(css="span.size").count() == 1
        alpha_classes = (alpha.find(css="span.size").attribute("class") or "").split()
        beta_classes = (beta.find(css="span.size").attribute("class") or "").split()
        assert "tone-ok" in alpha_classes
        assert "tone-fail" in beta_classes

        # The two tones differ in colour in this scheme.
        alpha_border = alpha.find(css="span.size").style("border-left-color")
        beta_border = beta.find(css="span.size").style("border-left-color")
        assert alpha_border != beta_border

        for key, page in (("comp-alpha", alpha), ("comp-beta", beta)):
            body = page.find(css="body")
            fg = _parse_rgb(body.style("color"))
            bg_raw = body.style("background-color")
            bg = _parse_rgb(bg_raw)
            ratio = _contrast(fg, bg)
            assert ratio >= 4.5, (
                key + " " + scheme + " body contrast " + repr(ratio)
                + " (" + repr(fg) + " on " + repr(bg) + ")"
            )
            body_bg[(key, scheme)] = bg_raw
            assert page.console_errors() == []

    for key in ("comp-alpha", "comp-beta"):
        assert body_bg[(key, "light")] != body_bg[(key, "dark")]