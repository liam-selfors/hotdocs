# hotdocs-criterion: sha256:b824e3626d7f4d90bd828ea39a0152a10d26b838f17f1dd89de6e40f94e4e1a9
import dataclasses
import importlib.util
import json
import re
import sys
from pathlib import Path

import docs_site_renderer


def load_module(path, module_name, package_dir=None):
    if package_dir is not None:
        spec = importlib.util.spec_from_file_location(
            module_name, path, submodule_search_locations=[str(package_dir)]
        )
    else:
        spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


@dataclasses.dataclass
class _StandInCorpusGraph:
    nodes: dict
    edges: list
    aggregates: dict

    def to_dict(self):
        return {"nodes": self.nodes, "edges": self.edges, "aggregates": self.aggregates}

    def to_json_bytes(self):
        return (
            json.dumps(self.to_dict(), sort_keys=True, indent=2, ensure_ascii=True) + "\n"
        ).encode("utf-8")


def _corpus_graph_class():
    try:
        gen = next(
            p for p in Path(docs_site_renderer.__file__).resolve().parents if p.name == "gen"
        )
    except StopIteration:
        return _StandInCorpusGraph
    base = gen / "corpus-graph-builder"
    flat = base / "corpus_graph_builder.py"
    pkg = base / "corpus_graph_builder" / "__init__.py"
    try:
        if flat.is_file():
            module = load_module(flat, "corpus_graph_builder")
        elif pkg.is_file():
            module = load_module(pkg, "corpus_graph_builder", package_dir=pkg.parent)
        else:
            return _StandInCorpusGraph
        cls = getattr(module, "CorpusGraph")
        return cls
    except Exception:
        return _StandInCorpusGraph


def _component_node(size_status):
    return {
        "type": "component",
        "verification": None,
        "provenance": None,
        "size_status": size_status,
        "sealed": False,
        "pinned_overrides": [],
        "owners": ["pipeline-team"],
        "documents": {},
    }


def _build_graph():
    nodes = {
        "comp-alpha": _component_node("ok"),
        "comp-beta": _component_node("over"),
        "P-ALPHA": {"type": "capability"},
    }
    edges = [
        {"from": "comp-alpha", "to": "P-ALPHA", "kind": "realizes"},
        {"from": "comp-alpha", "to": "comp-beta", "kind": "depends_on"},
    ]
    edges.sort(key=lambda e: (e["from"], e["to"], e["kind"]))
    aggregates = {
        "orphan_capability_rate": 0.0,
        "orphan_component_rate": 0.0,
        "orphan_var_rate": 0.0,
    }
    cls = _corpus_graph_class()
    try:
        return cls(nodes=nodes, edges=edges, aggregates=aggregates)
    except Exception:
        return _StandInCorpusGraph(nodes=nodes, edges=edges, aggregates=aggregates)


_RGB = re.compile(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)")


def _rgb(value):
    m = _RGB.match(value.strip())
    assert m, "not an rgb colour: " + repr(value)
    return tuple(int(m.group(i)) for i in (1, 2, 3))


def _channel(v):
    c = v / 255
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def _luminance(rgb):
    r, g, b = (_channel(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a, b):
    la, lb = _luminance(a), _luminance(b)
    lighter, darker = max(la, lb), min(la, lb)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def test_ac_docs_014_size_tone_contrast_and_dark_mode(browser, tmp_path):
    graph = _build_graph()
    out_dir = tmp_path / "site"
    docs_site_renderer.render_docs_site(graph, out_dir)

    alpha_path = out_dir / "nodes" / "comp-alpha.html"
    beta_path = out_dir / "nodes" / "comp-beta.html"
    assert alpha_path.is_file()
    assert beta_path.is_file()

    expected_tone = {"comp-alpha": "tone-ok", "comp-beta": "tone-fail"}
    paths = {"comp-alpha": alpha_path, "comp-beta": beta_path}

    backgrounds = {}
    for scheme in ("light", "dark"):
        border_colors = {}
        for node_id in ("comp-alpha", "comp-beta"):
            page = browser.open(paths[node_id], color_scheme=scheme)

            sizes = page.find(css="span.size")
            assert sizes.count() == 1, (node_id, scheme)
            classes = (sizes.attribute("class") or "").split()
            assert expected_tone[node_id] in classes, (node_id, scheme, classes)
            assert page.find(css="span.size." + expected_tone[node_id]).count() == 1

            border_colors[node_id] = sizes.style("border-left-color")

            body = page.find(css="body")
            color = _rgb(body.style("color"))
            bg_raw = body.style("background-color")
            bg = _rgb(bg_raw)
            ratio = _contrast(color, bg)
            assert ratio >= 4.5, (node_id, scheme, color, bg, ratio)
            backgrounds[(node_id, scheme)] = bg_raw

            assert page.console_errors() == [], (node_id, scheme)

        assert border_colors["comp-alpha"] != border_colors["comp-beta"], (
            scheme,
            border_colors,
        )

    for node_id in ("comp-alpha", "comp-beta"):
        assert backgrounds[(node_id, "light")] != backgrounds[(node_id, "dark")], node_id